"""Opt-in Docker Engine 28+ integration smoke using only public package services."""
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
from unittest.mock import patch
import core
import ctl
import worker

with tempfile.TemporaryDirectory() as temp:
    home=Path(temp).resolve()
    state=home/'.mcp-local'; state.mkdir(mode=0o700)
    root=home/'MCP-Local-Work'; root.mkdir(mode=0o700)
    image=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}','python:3.12-slim'],text=True).strip()
    docker=subprocess.check_output(['which','docker'],text=True).strip()
    public_ip=socket.getaddrinfo('pypi.org',443,socket.AF_INET,socket.SOCK_STREAM)[0][4][0]
    base={'description':'offline','image':image,'argv':['/usr/local/bin/python','-c','print(1)'],
          'timeout':1800,'approval_required':False,'workdir':'/workspace',
          'allow_ad_hoc':True,'persistent_workspace':'general'}
    for name,data in [('projects.json',{'docker':docker,'projects':{'general':{'development':base}}}),
                      ('native.json',{'workspaces':{'general':{'root':str(root),'write':True,'terminal':False,'recipes':{}}}})]:
        p=state/name; p.write_text(json.dumps(data)); p.chmod(0o600)
    with patch.dict(os.environ,{'HOME':str(home),'MCP_LOCAL_HOME':str(state)}):
        ctl.enable_online(True,True)
        code="""
import socket, sys, urllib.request, urllib.error, subprocess
from pathlib import Path
for url in ('https://pypi.org/simple/packaging/','https://registry.npmjs.org/-/ping','https://github.com/'):
    with urllib.request.urlopen(url,timeout=15) as r:
        assert r.status==200
        print('HTTPS_OK',url)
try:
    urllib.request.urlopen('https://example.org/',timeout=8)
except urllib.error.URLError as exc:
    assert '403' in str(exc),str(exc)
else:
    raise AssertionError('Unapproved host reached')
try:
    socket.create_connection((sys.argv[1],443),3).close()
except OSError:
    print('DIRECT_EGRESS_BLOCKED')
else:
    raise AssertionError('Direct external connection succeeded')
subprocess.run([sys.executable,'-m','pip','--disable-pip-version-check','--no-input','install','--no-deps','--no-cache-dir','--target','/workspace/pkgs','packaging==25.0'],check=True,timeout=60)
assert Path('/workspace/pkgs/packaging/__init__.py').is_file()
print('ONLINE_INTEGRATION_OK')
"""
        job=core.submit_docker_command('general','development-online',['/usr/local/bin/python','-c',code,public_ip],180)
        worker.execute(docker,core.claim())
        result=core.status(job['id']); log=core.logs(job['id'],limit=16384)['text']
        print(result,log)
        assert result['state']=='succeeded' and 'ONLINE_INTEGRATION_OK' in log
        assert (root/'pkgs'/'packaging'/'__init__.py').is_file()
        # A second offline job can use installed dependencies in the same workspace.
        job=core.submit_docker_command('general','development',['/usr/local/bin/python','-c','import sys; sys.path.insert(0,"/workspace/pkgs"); import packaging; print(packaging.__version__)'],30)
        worker.execute(docker,core.claim())
        assert core.status(job['id'])['state']=='succeeded'
        assert '25.0' in core.logs(job['id'])['text']
