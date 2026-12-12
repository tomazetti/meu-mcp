"""Real development-image integration: arbitrary public HTTPS and PostgreSQL 17 as host UID."""
import json
import os
from pathlib import Path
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
    image=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}','meu-mcp-development:ci'],text=True).strip()
    docker=subprocess.check_output(['which','docker'],text=True).strip()
    base={'description':'offline','image':image,'argv':['/usr/local/bin/python','-c','print(1)'],
          'timeout':1800,'approval_required':False,'workdir':'/workspace','allow_ad_hoc':True,'persistent_workspace':'general'}
    for name,data in [('projects.json',{'docker':docker,'projects':{'general':{'development':base}}}),
                      ('native.json',{'workspaces':{'general':{'root':str(root),'write':True,'terminal':False,'recipes':{}}}})]:
        p=state/name; p.write_text(json.dumps(data)); p.chmod(0o600)
    with patch.dict(os.environ,{'HOME':str(home),'MCP_LOCAL_HOME':str(state)}):
        ctl.enable_online(True,True,public_https=True)
        code="""
import urllib.request, urllib.error, os, pwd, subprocess, tempfile, pathlib
assert os.getuid()!=0
print('UID_OK',os.getuid(),pwd.getpwuid(os.getuid()).pw_name)
with urllib.request.urlopen('https://www.python.org/',timeout=20) as r:
    assert r.status==200
for url in ('https://127.0.0.1/','https://host.docker.internal/'):
    try:
        urllib.request.urlopen(url,timeout=5)
    except (urllib.error.URLError,OSError):
        pass
    else:
        raise AssertionError('Non-public destination reached')
print('PUBLIC_HTTPS_OK')
with tempfile.TemporaryDirectory(prefix='pg-smoke-',dir='/workspace') as folder:
    d=pathlib.Path(folder); data=d/'data'; sock=d/'sock'; sock.mkdir()
    def run(*args,**kwargs):
        return subprocess.run(args,check=True,text=True,timeout=40,**kwargs)
    run('initdb','-D',str(data),'-U','mcp_test','--auth-local=trust','--auth-host=scram-sha-256','--locale=C.UTF-8')
    try:
        run('pg_ctl','-D',str(data),'-l',str(d/'postgres.log'),'-o',f"-h '' -k {sock} -p 55432 -c shared_buffers=16MB -c max_connections=10",'-w','start')
        version=run('psql','-h',str(sock),'-p','55432','-U','mcp_test','-d','postgres','-Atc','SHOW server_version_num',stdout=subprocess.PIPE).stdout.strip()
        assert 170000<=int(version)<180000,version
        result=run('psql','-h',str(sock),'-p','55432','-U','mcp_test','-d','postgres','-Atc','SELECT 42',stdout=subprocess.PIPE).stdout.strip()
        assert result=='42',result
        print('POSTGRES_17_OK',version)
    finally:
        subprocess.run(['pg_ctl','-D',str(data),'-m','fast','-w','stop'],timeout=40)
"""
        job=core.submit_docker_command('general','development-online',['/usr/local/bin/python','-c',code],180)
        worker.execute(docker,core.claim())
        result=core.status(job['id']); log=core.logs(job['id'],limit=16384)['text']
        print(result,log)
        assert result['state']=='succeeded' and 'POSTGRES_17_OK' in log and 'PUBLIC_HTTPS_OK' in log
