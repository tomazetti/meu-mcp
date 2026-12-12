"""Single local worker; Docker jobs have no network; general jobs may mount only the dedicated workspace."""
import fcntl
import json
import os
import selectors
import signal
import subprocess
import time
import core
import host_worker

STOP=False


def stop(*_):
    global STOP
    STOP=True


def docker_env():
    # Never pass tunnel credentials or arbitrary caller environment to subprocesses.
    return {'HOME':str(core.Path.home()),'PATH':'/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin','DOCKER_CONFIG':str(core.Path.home()/'.docker')}


def docker_cmd(docker, *args):
    return subprocess.run([docker,*args],env=docker_env(),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=15,check=False)


def name(jid):
    if not core.ID.fullmatch(jid): raise ValueError('Invalid job id')
    return 'mcp-local-'+jid


def build_args(docker,jid,r):
    args=[docker,'create','--name',name(jid),'--label','mcp-local.managed=1','--pull=never','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges:true','--pids-limit=128','--memory=1g','--memory-swap=1g','--cpus=1.5','--ulimit','nofile=1024:1024','--log-driver=none','--tmpfs','/tmp:rw,nosuid,nodev,size=256m,mode=1777','--env','HOME=/tmp']
    if r.get('persistent_workspace'):
        if r['persistent_workspace']!='general' or r['workdir']!='/workspace': raise ValueError('Invalid persistent workspace')
        root=core.general_root()
        uid,gid=os.getuid(),os.getgid()
        if uid==0: raise ValueError('Do not run the general worker as root')
        args.extend([f'--user={uid}:{gid}','--mount',f'type=bind,source={root},target=/workspace,bind-recursive=disabled'])
    else:
        args.append('--user=65534:65534')
    return args+['--workdir',r['workdir'],'--entrypoint',r['argv'][0],r['image'],*r['argv'][1:]]


def cleanup(docker,jid):
    try:
        n=name(jid)
        docker_cmd(docker,'rm','-f','-v',n)
        q=docker_cmd(docker,'container','ls','-a','--filter','name=^/'+n+'$','--format','{{.Names}}')
        return q.returncode==0 and n not in q.stdout.decode(errors='replace').splitlines()
    except (OSError,subprocess.TimeoutExpired):
        return False


def recover(docker):
    with core.db() as c:
        rows=[dict(r) for r in c.execute("SELECT id,spec,state FROM jobs WHERE state IN ('running','cleanup_pending')")]
    for row in rows:
        jid=row['id']
        if json.loads(row['spec']).get('kind')=='native':
            # Cannot prove the process group is gone after a crash. Fail closed.
            if row['state']!='cleanup_pending': core.complete(jid,'cleanup_pending')
            return False
        if cleanup(docker,jid):
            core.complete(jid,'interrupted')
        else:
            core.complete(jid,'cleanup_pending')
            return False
    return True


def is_cancelled(jid):
    return core.status(jid)['cancel_requested']


def execute(docker,row):
    jid=row['id']; r=json.loads(row['spec']); state='failed'; code=None; proc=None
    try:
        try: core.verify_docker(row['project'],row['recipe'],r)
        except ValueError:
            core.append_log(jid,b'Recipe or template changed or revoked; execution refused.\n')
            return
        if STOP or is_cancelled(jid):
            state='cancelled'; return
        inspected=docker_cmd(docker,'image','inspect','--format','{{json .Config.Volumes}}',r['image'])
        if inspected.returncode!=0 or json.loads(inspected.stdout) not in (None,{}):
            core.append_log(jid,b'Local image unavailable or declares volumes; execution refused.\n'); return
        created=subprocess.run(build_args(docker,jid,r),env=docker_env(),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=15)
        if created.returncode!=0:
            core.append_log(jid,b'Docker container creation failed. Consult local Docker diagnostics.\n'); return
        if STOP or is_cancelled(jid):
            state='cancelled'; return
        proc=subprocess.Popen([docker,'start','-a',name(jid)],env=docker_env(),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        start=time.monotonic(); beat=start
        with selectors.DefaultSelector() as sel:
            sel.register(proc.stdout,selectors.EVENT_READ)
            while True:
                if STOP or is_cancelled(jid): state='cancelled'; break
                if time.monotonic()-start>=r['timeout']: state='timed_out'; break
                if time.monotonic()-beat>=5:
                    core.heartbeat(True); beat=time.monotonic()
                for key,_ in sel.select(timeout=0.25):
                    chunk=os.read(key.fileobj.fileno(),8192)
                    if chunk: core.append_log(jid,chunk)
                    else: sel.unregister(key.fileobj)
                if proc.poll() is not None and not sel.get_map():
                    check=docker_cmd(docker,'container','inspect','--format','{{json .State}}',name(jid))
                    if check.returncode==0:
                        info=json.loads(check.stdout)
                        if not info['Running'] and info['Status']=='exited':
                            code=int(info['ExitCode']); state='succeeded' if code==0 and proc.returncode==0 else 'failed'
                    break
    except Exception as exc:
        # Avoid leaking host paths, config details or credentials in remote logs.
        core.append_log(jid,('Worker failure: '+type(exc).__name__+'\n').encode())
    finally:
        clean=cleanup(docker,jid)
        if proc is not None:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=3)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait()
            if proc.stdout: proc.stdout.close()
        if not clean: state='cleanup_pending'
        core.complete(jid,state,code)


def main():
    signal.signal(signal.SIGTERM,stop); signal.signal(signal.SIGINT,stop)
    with open(core.home()/'worker.lock','a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise SystemExit('Another worker is running')
        while not STOP:
            try:
                d=core.config()['docker']
                try: ready=docker_cmd(d,'info','--format','{{.ServerVersion}}').returncode==0
                except (OSError,subprocess.TimeoutExpired): ready=False
                core.heartbeat(ready)
                if recover(d):
                    row=core.claim(docker_ready=ready)
                    if row:
                        if json.loads(row['spec']).get('kind')=='native':
                            host_worker.execute(row,ready,lambda:STOP)
                        else: execute(d,row)
                        continue
            except Exception as exc:
                core.heartbeat(False)
                print('Worker error:',type(exc).__name__,flush=True)
            time.sleep(2)

if __name__=='__main__': main()
