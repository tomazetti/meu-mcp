import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch
import core
import ctl
import egress_proxy
import worker


class EgressTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.home=Path(self.tmp.name).resolve()
        self.state=self.home/'.mcp-local'; self.state.mkdir(mode=0o700)
        self.root=self.home/'MCP-Local-Work'; self.root.mkdir(mode=0o700)
        self.env=patch.dict(os.environ,{'HOME':str(self.home),'MCP_LOCAL_HOME':str(self.state)})
        self.env.start()
        self.base={'description':'offline','image':'sha256:'+'a'*64,
                   'argv':['/usr/local/bin/python','-c','print(1)'],'timeout':1800,
                   'approval_required':False,'workdir':'/workspace','allow_ad_hoc':True,
                   'persistent_workspace':'general'}
        self.cfg={'docker':'/usr/bin/docker','projects':{'general':{'development':self.base}}}
        self.save()
        p=self.state/'native.json'
        p.write_text(json.dumps({'workspaces':{'general':{'root':str(self.root),'write':True,'terminal':False,'recipes':{}}}}))
        p.chmod(0o600)
    def tearDown(self):
        self.env.stop(); self.tmp.cleanup()
    def save(self):
        p=self.state/'projects.json'; p.write_text(json.dumps(self.cfg)); p.chmod(0o600)
    def enable(self):
        with patch.object(ctl.os,'getuid',return_value=self.state.stat().st_uid):
            if self.state.stat().st_uid==0:
                # CI normally runs as a non-root operator.
                self.skipTest('Local opt-in requires a non-root operator')
            return ctl.enable_online(True,True)
    def spec(self):
        return core.docker_command_spec('general','development-online',['/bin/echo','ok'],30)
    def test_opt_in(self):
        with self.assertRaises(SystemExit): ctl.enable_online(True,False)
        with self.assertRaises(SystemExit): ctl.enable_online(False,True)
        with self.assertRaises(ValueError): self.spec()
    def test_online_shared_workspace(self):
        result=self.enable()
        self.assertEqual(result['development-online']['network'],'https_proxy')
        self.assertEqual(result['development-online']['persistent_workspace'],'general')
        self.assertFalse(result['development']['network'])
        self.assertEqual(core.recipe('general','development-online')['image'],self.base['image'])
        spec=self.spec()
        self.assertEqual(spec['persistent_workspace'],'general')
        self.assertEqual(spec['egress_hosts'],egress_proxy.DEFAULT_HOSTS)
        job=core.submit_docker_command('general','development-online',['/bin/echo','ok'],30)
        self.assertEqual(job['state'],'queued')
        row=core.claim()
        core.verify_docker(row['project'],row['recipe'],json.loads(row['spec']))
    def test_public_https_requires_explicit_opt_in(self):
        self.enable()
        self.assertEqual(core.list_projects()['general']['development-online']['egress_policy'],'allowlist')
        old=self.spec()
        ctl.enable_online(True,True,public_https=True)
        online=core.list_projects()['general']['development-online']
        self.assertEqual(online['egress_policy'],'public_https')
        self.assertEqual(online['egress_hosts'],['*'])
        self.assertEqual(self.spec()['egress_hosts'],['*'])
        with self.assertRaises(ValueError):
            core.verify_docker('general','development-online',old)
        with self.assertRaises(ValueError):
            ctl.enable_online(True,True,hosts=['github.com'],public_https=True)
        with self.assertRaises(ValueError):
            ctl.enable_online(True,True,hosts=['*'])
        ctl.disable_online()
        with self.assertRaises(ValueError): self.spec()
    def test_revoke_and_reenable(self):
        self.enable(); spec=self.spec(); ctl.disable_online()
        with self.assertRaises(ValueError): core.verify_docker('general','development-online',spec)
        self.enable()
        with self.assertRaises(ValueError): core.verify_docker('general','development-online',spec)
    def test_no_network_for_arbitrary_recipe(self):
        self.base['egress_hosts']=['github.com']
        self.base['egress_generation']='a'*32
        self.save()
        with self.assertRaises(ValueError): core.config()
    def test_reject_unapproved_image(self):
        self.enable()
        self.cfg=core.config()
        self.cfg['projects']['general']['development-online']['image']='sha256:'+'b'*64
        self.save()
        with self.assertRaises(ValueError): core.config()
    def test_job_and_proxy_args(self):
        self.enable(); spec=self.spec(); jid='a'*32
        proxy,internal,external=worker.online_names(jid)
        with patch.object(worker.os,'getuid',return_value=501),patch.object(worker.os,'getgid',return_value=20),patch.object(core,'general_root',return_value=self.root):
            args=worker.build_args('/usr/bin/docker',jid,spec)
            side=worker.proxy_args('/usr/bin/docker',jid,spec)
        for flag in ('--network='+internal,'--dns=127.0.0.1','--read-only','--cap-drop=ALL','--user=501:20'):
            self.assertIn(flag,args)
        self.assertIn('HTTPS_PROXY=http://'+proxy+':3128',args)
        self.assertEqual(args.count('--mount'),1)
        self.assertIn('--network='+external,side)
        self.assertIn('--user=65534:65534',side)
        self.assertIn('net.ipv4.ip_forward=0',side)
        self.assertIn('HTTPS_PROXY=',side)
        for flag in ('--mount','--volume','--privileged','--network=host','--publish','-p'):
            self.assertNotIn(flag,side)
    def test_prepare_online_failure_closed(self):
        self.enable(); spec=self.spec()
        with patch.object(worker,'is_cancelled',return_value=False),patch.object(worker,'docker_cmd',return_value=subprocess.CompletedProcess([],1)) as call:
            self.assertFalse(worker.prepare_online('/usr/bin/docker','a'*32,spec))
        self.assertEqual(call.call_count,1)
        self.assertIn('com.docker.network.bridge.gateway_mode_ipv4=isolated',call.call_args.args)
    def test_cleanup_removes_networks(self):
        jid='a'*32; proxy,internal,external=worker.online_names(jid)
        with patch.object(worker,'docker_cmd',return_value=subprocess.CompletedProcess([],0,b'')) as call:
            self.assertTrue(worker.cleanup('/usr/bin/docker',jid,online=True))
        commands=[x.args[1:] for x in call.call_args_list]
        self.assertIn(('rm','-f','-v',proxy),commands)
        self.assertIn(('network','rm',internal),commands)
        self.assertIn(('network','rm',external),commands)


class ProxyPolicyTest(unittest.TestCase):
    def test_validate_names(self):
        egress_proxy.validate_hosts(egress_proxy.DEFAULT_HOSTS)
        for host in ('localhost','host.docker.internal','127.0.0.1','10.0.0.1','*.github.com','https://github.com','github.com:443'):
            with self.subTest(host=host),self.assertRaises(ValueError):
                egress_proxy.validate_hosts([host])
    def test_public_policy(self):
        egress_proxy.validate_policy(['*'])
        self.assertTrue(egress_proxy.allowed_host('www.python.org',frozenset(['*'])))
        self.assertFalse(egress_proxy.allowed_host('www.python.org',frozenset(['github.com'])))
        for host in ('localhost','host.docker.internal','127.0.0.1','10.1.2.3','foo.local','bad..com'):
            self.assertFalse(egress_proxy.allowed_host(host,frozenset(['*'])))
        with self.assertRaises(ValueError): egress_proxy.validate_policy(['*','github.com'])
    def test_public_ip(self):
        self.assertTrue(egress_proxy.public_ip('8.8.8.8'))
        for ip in ('127.0.0.1','10.0.0.1','169.254.169.254','192.168.1.1','172.16.0.1','100.64.0.1','224.0.0.1','0.0.0.0'):
            with self.subTest(ip=ip):
                self.assertFalse(egress_proxy.public_ip(ip))
    def test_reject_private_dns_answer(self):
        answers=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('8.8.8.8',443)),
                 (socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',443))]
        with patch.object(egress_proxy.socket,'getaddrinfo',return_value=answers),self.assertRaises(ValueError):
            egress_proxy.resolve('github.com')
    def test_proxy_rejects_denied_requests(self):
        with egress_proxy.ProxyServer(('127.0.0.1',0),['github.com']) as proxy:
            thread=threading.Thread(target=proxy.serve_forever,daemon=True); thread.start()
            try:
                with patch.object(egress_proxy,'resolve') as resolve:
                    for line in ('CONNECT example.org:443 HTTP/1.1','CONNECT github.com:80 HTTP/1.1','CONNECT 127.0.0.1:443 HTTP/1.1','GET http://github.com/ HTTP/1.1'):
                        with socket.create_connection(proxy.server_address,2) as client:
                            client.sendall((line+'\r\n\r\n').encode())
                            self.assertIn(b'403 Forbidden',client.recv(1024))
                    resolve.assert_not_called()
            finally:
                proxy.shutdown(); thread.join(2)
