"""Native execution: exact argv, no shell expansion, process-group cancellation."""
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import tempfile
import time
import core
import native
import native_dev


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
        # No inherited tunnel key, user shell environment or actual HOME. This
        # is hygiene only; a native process still has the macOS account's access.
        with tempfile.TemporaryDirectory(prefix='native-',dir=core.home()) as temp:
            env={'HOME':temp,'TMPDIR':temp,'PATH':'/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin','LANG':'en_US.UTF-8','GIT_TERMINAL_PROMPT':'0'}
            if 'development_activation' in r:
                home=native_dev.runtime_home(r)
                prefix=home/'.local'
                env.update(HOME=str(home),PYTHONUSERBASE=str(prefix),NPM_CONFIG_PREFIX=str(prefix),
                           DOCKER_CONFIG=str(home/'.docker'),PATH=env['PATH']+':'+str(prefix/'bin'))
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
            kill_group(proc)
            cleaned=True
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
