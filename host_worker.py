"""Native execution: exact argv, no shell expansion, process-group cancellation."""
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import time
import core
import native


def kill_group(proc):
    # Trusted native commands must not daemonize or create independent sessions.
    try: os.killpg(proc.pid,signal.SIGTERM)
    except ProcessLookupError: pass
    try: proc.wait(timeout=2)
    except subprocess.TimeoutExpired: pass
    try: os.killpg(proc.pid,signal.SIGKILL)
    except ProcessLookupError: pass
    proc.wait(timeout=3)


def execute(row,docker_ready,stopping):
    jid=row['id']; r=json.loads(row['spec']); proc=None; result='failed'; code=None; cleaned=False
    try:
        cwd=native.verify(row['project'],r)
        if stopping() or core.status(jid)['cancel_requested']:
            result='cancelled'; return
        # Use the real account HOME so installed and authenticated CLIs behave
        # exactly as they do for the account running the worker. Tunnel process
        # secrets are still not inherited because the environment is rebuilt.
        home=Path.home().resolve()
        prefix=home/'.local'
        env={'HOME':str(home),'TMPDIR':os.environ.get('TMPDIR','/tmp'),
             'PATH':'/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:'+str(prefix/'bin'),
             'LANG':'en_US.UTF-8','USER':os.environ.get('USER',''),'LOGNAME':os.environ.get('LOGNAME',''),
             'SHELL':os.environ.get('SHELL','/bin/zsh'),'PYTHONUSERBASE':str(prefix),
             'NPM_CONFIG_PREFIX':str(prefix),'DOCKER_CONFIG':str(home/'.docker'),'GIT_TERMINAL_PROMPT':'0'}
        proc=subprocess.Popen(r['argv'],cwd=cwd,env=env,shell=False,start_new_session=True,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        start=beat=time.monotonic()
        with selectors.DefaultSelector() as sel:
            sel.register(proc.stdout,selectors.EVENT_READ)
            while True:
                if stopping() or core.status(jid)['cancel_requested']: result='cancelled'; break
                now=time.monotonic()
                if now-start>=r['timeout']: result='timed_out'; break
                if now-beat>=5: core.heartbeat(docker_ready); beat=now
                for k,_ in sel.select(.25):
                    data=os.read(k.fileobj.fileno(),8192)
                    if data: core.append_log(jid,data)
                    else: sel.unregister(k.fileobj)
                if proc.poll() is not None and not sel.get_map():
                    code=proc.returncode; result='succeeded' if code==0 else 'failed'; break
        kill_group(proc); cleaned=True
    except Exception as exc:
        core.append_log(jid,('Native job error: '+type(exc).__name__+'\n').encode())
        result='failed'
    finally:
        if proc is not None:
            try:
                # Also clean the group if execution or logging failed.
                if not cleaned: kill_group(proc)
            except Exception: result='cleanup_pending'
            if proc.stdout: proc.stdout.close()
        core.complete(jid,result,code)
