"""HTTPS CONNECT proxy with locally approved allowlist or public DNS policy."""
import ipaddress
import re
import select
import socket
import socketserver
import sys
import threading

DEFAULT_HOSTS = [
    'api.github.com', 'codeload.github.com', 'files.pythonhosted.org',
    'github.com', 'nodejs.org', 'objects.githubusercontent.com',
    'pypi.org', 'raw.githubusercontent.com', 'registry.npmjs.org',
    'release-assets.githubusercontent.com',
]
HOST = re.compile(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$')
FORBIDDEN_SUFFIXES = ('.localhost','.local','.internal','.test','.invalid','.example','.onion','.lan','.home','.corp')


def validate_hosts(hosts):
    if not isinstance(hosts,list) or not 1<=len(hosts)<=32:
        raise ValueError('Expected 1 to 32 approved HTTPS hostnames')
    if any(not isinstance(h,str) or not HOST.fullmatch(h) or h.endswith(FORBIDDEN_SUFFIXES) for h in hosts):
        raise ValueError('Use exact public DNS names, not IPs, wildcards, local names or URLs')
    if len(set(hosts))!=len(hosts):
        raise ValueError('Duplicate egress host')


def validate_policy(hosts):
    # The wildcard is valid only as a standalone, explicitly configured policy.
    if hosts == ['*']:
        return
    validate_hosts(hosts)


def allowed_host(host, allowed):
    return bool(HOST.fullmatch(host)) and not host.endswith(FORBIDDEN_SUFFIXES) and ('*' in allowed or host in allowed)


def public_ip(address):
    ip=ipaddress.IPv4Address(address)
    return ip.is_global and not any((ip.is_multicast,ip.is_reserved,ip.is_loopback,ip.is_link_local,ip.is_unspecified))


def resolve(host):
    # Check every result and connect to the checked numeric address.
    answers=socket.getaddrinfo(host,443,socket.AF_INET,socket.SOCK_STREAM)
    if not answers or any(not public_ip(a[4][0]) for a in answers):
        raise ValueError('Non-public or missing IPv4 resolution')
    return list(dict.fromkeys(a[4] for a in answers))


class ProxyHandler(socketserver.StreamRequestHandler):
    rbufsize=0
    wbufsize=0

    def reply(self,status):
        self.request.sendall(('HTTP/1.1 '+status+'\r\nConnection: close\r\n\r\n').encode('ascii'))

    def handle(self):
        self.request.settimeout(12)
        upstream=None
        try:
            line=self.rfile.readline(8193)
            m=re.fullmatch(rb'CONNECT ([a-zA-Z0-9.-]+):443 HTTP/1\.[01]\r\n',line)
            if not m:
                self.reply('403 Forbidden')
                return
            total=len(line)
            while True:
                header=self.rfile.readline(8193)
                total+=len(header)
                if total>16384 or not header or not header.endswith(b'\r\n'):
                    self.reply('400 Bad Request')
                    return
                if header==b'\r\n':
                    break
            host=m[1].decode('ascii').lower()
            if not allowed_host(host,self.server.allowed):
                self.reply('403 Forbidden')
                return
            try:
                addresses=resolve(host)
            except (ValueError,OSError):
                self.reply('403 Forbidden')
                return
            for address in addresses:
                candidate=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
                candidate.settimeout(10)
                try:
                    candidate.connect(address)
                    upstream=candidate
                    break
                except OSError:
                    candidate.close()
            if upstream is None:
                self.reply('502 Bad Gateway')
                return
            self.request.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n')
            self.request.settimeout(30)
            upstream.settimeout(30)
            peers={self.request:upstream,upstream:self.request}
            while True:
                ready,_,_=select.select(list(peers),[],[],60)
                if not ready:
                    return
                for source in ready:
                    data=source.recv(65536)
                    if not data:
                        return
                    peers[source].sendall(data)
        except (OSError,ValueError):
            return
        finally:
            if upstream is not None:
                upstream.close()


class ProxyServer(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True

    def __init__(self,address,hosts):
        validate_policy(hosts)
        self.allowed=frozenset(hosts)
        self.slots=threading.BoundedSemaphore(12)
        super().__init__(address,ProxyHandler)

    def process_request(self,request,address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request,address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self,request,address):
        try:
            super().process_request_thread(request,address)
        finally:
            self.slots.release()

    def handle_error(self,request,address):
        # Do not log remote request contents.
        pass


if __name__=='__main__':
    with ProxyServer(('0.0.0.0',3128),sys.argv[1:]) as server:
        server.serve_forever()
