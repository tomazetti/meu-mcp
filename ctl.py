"""Local operator CLI. Approval and configuration are deliberately not MCP tools."""
import argparse
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import core
import worker
import native
import native_dev
import egress_proxy

ROOT=Path(__file__).resolve().parent


def init_demo():
    target=core.home()/'projects.json'
    if target.exists():
        core.config(); print('Existing private configuration retained.'); return
    docker=shutil.which('docker')
    if not docker: raise SystemExit('Docker CLI not found. Start Docker Desktop first.')
    result=worker.docker_cmd(docker,'image','inspect','--format','{{.Id}}','python:3.12-slim')
    image=result.stdout.decode().strip()
    if result.returncode!=0 or not core.IMAGE.fullmatch(image):
        raise SystemExit('Run docker pull python:3.12-slim locally, review the image, then retry.')
    data={'docker':str(Path(docker).absolute()),'projects':{'demo':{'python_smoke':{'description':'Print Python version and a harmless success marker','image':image,'argv':['/usr/local/bin/python','-c','import sys; print(sys.version); print("MCP_LOCAL_OK")'],'workdir':'/tmp','timeout':30,'approval_required':False}}}}
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f: json.dump(data,f,indent=2); f.write('\n')
    print('Created private demo config:',target)


def atomic_private_json(target,data):
    fd,temp=tempfile.mkstemp(prefix='.config-',dir=target.parent)
    try:
        with os.fdopen(fd,'w') as f:
            json.dump(data,f,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(temp,target)
    finally:
        if os.path.exists(temp): os.unlink(temp)


def init_general(image=None, confirmed=False):
    if not confirmed:
        raise SystemExit('Verify the MCP plugin is restricted to your own access, then pass --confirm-private-plugin locally.')
    if os.getuid()==0: raise SystemExit('Do not run as root or with sudo.')
    cfg=core.config(); ncfg=native.config()
    if image is None:
        image=cfg['projects'].get('general',{}).get('development',{}).get('image') or core.recipe('demo','python_smoke')['image']
    if not core.IMAGE.fullmatch(image): raise ValueError('Use a reviewed immutable local image ID (sha256:...)')
    checked=worker.docker_cmd(cfg['docker'],'image','inspect','--format','{{json .Config.Volumes}}',image)
    if checked.returncode!=0 or json.loads(checked.stdout) not in (None,{}):
        raise ValueError('Local image missing or declares volumes')
    root=Path.home().resolve()/'MCP-Local-Work'
    w={'root':str(root),'write':True,'terminal':False,'recipes':{}}
    existing=ncfg['workspaces'].get('general')
    if existing is not None and existing!=w: raise ValueError('Existing general workspace differs; review locally')
    if root.is_symlink(): raise ValueError('Refusing a symlinked workspace')
    if root.exists():
        if not root.is_dir() or root.stat().st_uid!=os.getuid() or root.stat().st_mode & 0o077: raise ValueError('Existing workspace must be a private owned directory (0700)')
        if existing is None and any(root.iterdir()): raise ValueError('First-time workspace must be empty; stage reviewed data after setup')
    else: root.mkdir(mode=0o700)
    existing_templates=cfg['projects'].get('general',{})
    if set(existing_templates)-{'development','development-online'} or ('development' in existing_templates and existing_templates['development'].get('persistent_workspace')!='general'):
        raise ValueError('Existing general project conflicts; review locally')
    # Only this fixed template may attach the general staging directory.
    cfg['projects']['general']={'development':{'description':'General cross-project development, persistent /workspace, offline','image':image,'argv':['/usr/local/bin/python','-c','print("MCP_LOCAL_GENERAL_READY")'],'workdir':'/workspace','timeout':1800,'approval_required':False,'allow_ad_hoc':True,'persistent_workspace':'general'}}
    if 'development-online' in existing_templates:
        cfg['projects']['general']['development-online']={**existing_templates['development-online'],'image':image}
    ncfg['workspaces']['general']=w
    paths=[core.home()/'native.json',core.home()/'projects.json']
    old=[p.read_bytes() if p.exists() else None for p in paths]
    try:
        atomic_private_json(paths[0],ncfg)
        atomic_private_json(paths[1],cfg)
        core.config(); core.general_root()
    except BaseException:
        for path,data in zip(paths,old):
            if data is None: path.unlink(missing_ok=True)
            else: atomic_private_json(path,json.loads(data))
        raise
    return {'enabled':True,'project':'general','template':'development','workspace':'general','container_path':'/workspace','approval_required':False,'network':False,'host_directory':str(root)}


def enable_online(private_confirmed=False,shared_confirmed=False,hosts=None,public_https=False):
    if not private_confirmed or not shared_confirmed:
        raise SystemExit('Confirm exclusive plugin access and that the shared workspace contains no secrets or sensitive data.')
    if os.getuid()==0:
        raise SystemExit('Do not run as root or with sudo.')
    cfg=core.config()
    core.general_root()
    base=core.recipe('general','development')
    if public_https:
        if hosts is not None:
            raise ValueError('Public HTTPS and an explicit hostname list are mutually exclusive')
        hosts=['*']
    else:
        if hosts is None:
            hosts=list(egress_proxy.DEFAULT_HOSTS)
        egress_proxy.validate_hosts(hosts)
    # Scope the only network-enabled template to the same approved image and workspace.
    cfg['projects']['general']['development-online']={**base,
        'description':'General development, shared /workspace, public HTTPS CONNECT' if public_https else 'General development, shared /workspace, allowlisted HTTPS CONNECT',
        'egress_hosts':hosts,'egress_generation':uuid.uuid4().hex}
    target=core.home()/'projects.json'
    old=json.loads(target.read_text())
    try:
        atomic_private_json(target,cfg)
        core.config()
    except BaseException:
        atomic_private_json(target,old)
        raise
    return core.list_projects()['general']


def disable_online():
    cfg=core.config()
    cfg['projects'].get('general',{}).pop('development-online',None)
    atomic_private_json(core.home()/'projects.json',cfg)
    return {'enabled':False,'notice':'Queued online jobs fail revalidation. Cancel and inspect running jobs separately.'}


def verify_online():
    base=core.recipe('general','development-online')
    # Probe only a public, locally allowed endpoint with a small request.
    targets={'pypi.org':'https://pypi.org/simple/pip/',
             'registry.npmjs.org':'https://registry.npmjs.org/-/ping',
             'github.com':'https://github.com/'}
    if base['egress_hosts']==['*']:
        urls=list(targets.values())+['https://www.python.org/']
    else:
        urls=[url for host,url in targets.items() if host in base['egress_hosts']]
    if not urls:
        raise ValueError('Verification requires at least one of pypi.org, registry.npmjs.org or github.com')
    code=('import urllib.request, urllib.error; urls='+repr(urls)+'\n'
          'for url in urls:\n'
          '    with urllib.request.urlopen(url, timeout=15) as response:\n'
          '        assert response.status==200; response.read(1); print("HTTPS_OK", url)\n'
          'print("MEU_MCP_ONLINE_OK")')
    job=core.submit_docker_command('general','development-online',['/usr/local/bin/python','-c',code],120)
    deadline=time.monotonic()+180
    while time.monotonic()<deadline:
        result=core.status(job['id'])
        if result['state'] in core.FINAL:
            log=core.logs(job['id'])
            if result['state']!='succeeded' or result['exit_code']!=0 or 'MEU_MCP_ONLINE_OK' not in log['text']:
                raise RuntimeError('Online smoke failed; inspect job '+job['id'])
            return {'passed':True,'job_id':job['id'],'marker':'MEU_MCP_ONLINE_OK','log':log['text']}
        if result['state'] in ('pending_approval','cleanup_pending'):
            raise RuntimeError('Unexpected state for job '+job['id'])
        time.sleep(.5)
    raise RuntimeError('Online smoke not finished; inspect job '+job['id'])


def init_native_development(private_confirmed=False,dedicated_confirmed=False):
    if not private_confirmed or not dedicated_confirmed:
        raise SystemExit('Confirm exclusive plugin access and a separate standard meumcp account with no sudo access, personal data or credentials.')
    uid=native_dev.require_development_account()
    marker=native_dev.profile_path()
    if marker.exists() or marker.is_symlink():
        native_dev.profile()
        return {'enabled':True,'workspace':native_dev.WORKSPACE,'approval_required':False}
    cfg=native.config()
    expected=native_dev.expected_workspace()
    existing=cfg['workspaces'].get(native_dev.WORKSPACE)
    if existing is not None and existing!=expected: raise ValueError('Existing development workspace conflicts')
    root=native_dev.root()
    if root.exists() or root.is_symlink():
        native_dev.private_directory(root)
        if existing is None and any(root.iterdir()):
            raise ValueError('Use an empty dedicated workspace for first activation')
    else: root.mkdir(mode=0o700)
    runtime=root/'.runtime-home'
    if not runtime.exists() and not runtime.is_symlink(): runtime.mkdir(mode=0o700)
    native_dev.private_directory(runtime)
    target=core.home()/'native.json'
    old=target.read_bytes() if target.exists() else None
    cfg['workspaces'][native_dev.WORKSPACE]=expected
    try:
        atomic_private_json(target,cfg)
        native.config()
        atomic_private_json(marker,{'account':native_dev.ACCOUNT,'uid':uid,'activation':uuid.uuid4().hex})
        native_dev.profile()
    except BaseException:
        marker.unlink(missing_ok=True)
        if old is None: target.unlink(missing_ok=True)
        else: atomic_private_json(target,json.loads(old))
        raise
    return {'enabled':True,'workspace':native_dev.WORKSPACE,'approval_required':False}


def revoke_native_development():
    native_dev.profile_path().unlink(missing_ok=True)
    return {'enabled':False,'notice':'Queued automatic jobs will fail revalidation. Cancel and inspect any running jobs separately.'}


def verify_native_development():
    job=core.enqueue(native_dev.WORKSPACE,'development',native_dev.spec(['/bin/echo','MEU_MCP_NATIVE_OK'],timeout=30))
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        result=core.status(job['id'])
        if result['state'] in core.FINAL:
            logs=core.logs(job['id'])
            if result['state']!='succeeded' or result['exit_code']!=0 or 'MEU_MCP_NATIVE_OK' not in logs['text']:
                raise RuntimeError('Native development smoke failed: '+job['id'])
            return {'passed':True,'job_id':job['id'],'marker':'MEU_MCP_NATIVE_OK'}
        if result['state'] in ('pending_approval','cleanup_pending'):
            raise RuntimeError('Unexpected state for job '+job['id'])
        time.sleep(.5)
    raise RuntimeError('Native development smoke not finished; inspect job '+job['id'])


def verify_general():
    root=core.general_root()
    token='mcp-general-smoke-'+uuid.uuid4().hex+'.txt'
    marker='MCP_LOCAL_GENERAL_PERSISTENCE_OK'
    def run(code):
        job=core.submit_docker_command('general','development',['/usr/local/bin/python','-c',code],30)
        deadline=time.monotonic()+90
        while time.monotonic()<deadline:
            state=core.status(job['id'])
            if state['state'] in core.FINAL:
                if state['state']!='succeeded' or state['exit_code']!=0:
                    raise RuntimeError('General smoke failed; inspect job '+job['id'])
                return state
            if state['state'] in ('pending_approval','cleanup_pending'): raise RuntimeError('Unexpected state for job '+job['id'])
            time.sleep(.5)
        raise RuntimeError('General smoke not finished; inspect job '+job['id'])
    first=run(f'from pathlib import Path; p=Path({token!r}); p.open("x").write({marker!r}); print("WRITE_OK")')
    r=native.read_file('general',token)
    if r['content']!=marker: raise RuntimeError('Host file exchange verification failed')
    second=run(f'from pathlib import Path; p=Path({token!r}); assert p.read_text()=={marker!r}; p.unlink(); print({marker!r})')
    if (root/token).exists(): raise RuntimeError('Smoke cleanup failed')
    return {'passed':True,'write_job':first['id'],'read_job':second['id'],'marker':marker}


def agent(action,service):
    if sys.platform!='darwin': raise SystemExit('LaunchAgents require macOS.')
    label='com.mcp-local.'+service
    domain='gui/'+str(os.getuid())
    pl=Path.home()/'Library/LaunchAgents'/ (label+'.plist')
    target=domain+'/'+label
    def loaded():
        return subprocess.run(['/bin/launchctl','print',target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    if action=='stop':
        if not loaded(): return
        subprocess.run(['/bin/launchctl','bootout',target],check=False)
        deadline=time.monotonic()+30
        while loaded() and time.monotonic()<deadline: time.sleep(.5)
        if loaded(): raise SystemExit('LaunchAgent did not unload; refusing to replace a running service.')
        return
    if action=='restart':
        agent('stop',service)
        agent('install',service)
        return
    if action=='status':
        subprocess.run(['/bin/launchctl','print',domain+'/'+label],check=True); return
    if loaded():
        print('LaunchAgent already loaded. Use agent restart to reload its configuration.'); return
    pl.parent.mkdir(parents=True,exist_ok=True)
    args=[sys.executable,str(ROOT/'worker.py')] if service=='worker' else [str(ROOT/'tunnel.sh'),'run']
    data={'Label':label,'ProgramArguments':args,'WorkingDirectory':str(ROOT),'RunAtLoad':True,'KeepAlive':True,'ThrottleInterval':10,'EnvironmentVariables':{'MCP_LOCAL_HOME':str(core.home()),'PATH':'/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin'},'StandardOutPath':str(core.home()/(service+'.stdout.log')),'StandardErrorPath':str(core.home()/(service+'.stderr.log'))}
    if pl.is_symlink(): raise SystemExit('Refusing symlinked LaunchAgent.')
    with pl.open('wb') as f: plistlib.dump(data,f)
    pl.chmod(0o600)
    subprocess.run(['/bin/launchctl','bootstrap',domain,str(pl)],check=True)
    print('LaunchAgent loaded; verify with agent status and system status.')


def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True)
    for n in ('init-demo','init-native-demo','status','projects','workspaces','jobs','audit','validate-config'): sub.add_parser(n)
    s=sub.add_parser('init-general'); s.add_argument('--image'); s.add_argument('--confirm-private-plugin',action='store_true')
    sub.add_parser('verify-general')
    s=sub.add_parser('enable-online')
    s.add_argument('--confirm-private-plugin',action='store_true')
    s.add_argument('--confirm-shared-workspace',action='store_true')
    modes=s.add_mutually_exclusive_group()
    modes.add_argument('--allow-host',action='append')
    modes.add_argument('--public-https',action='store_true')
    sub.add_parser('disable-online')
    sub.add_parser('verify-online')
    s=sub.add_parser('init-native-development')
    s.add_argument('--confirm-private-plugin',action='store_true')
    s.add_argument('--confirm-dedicated-account',action='store_true')
    sub.add_parser('revoke-native-development')
    sub.add_parser('verify-native-development')
    s=sub.add_parser('enable-docker-commands'); s.add_argument('project'); s.add_argument('recipe')
    s=sub.add_parser('submit'); s.add_argument('project'); s.add_argument('recipe')
    for n in ('approve','cancel','show','logs','inspect','ack-native-cleanup'):
        s=sub.add_parser(n); s.add_argument('id')
    s=sub.add_parser('prune'); s.add_argument('--days',type=int,default=30)
    s=sub.add_parser('agent'); s.add_argument('action',choices=['install','stop','status','restart']); s.add_argument('service',choices=['worker','tunnel'])
    a=p.parse_args(); out=None
    if a.cmd=='init-demo': init_demo()
    elif a.cmd=='init-native-demo': native.init_demo(); out=native.list_workspaces()
    elif a.cmd=='init-general': out=init_general(a.image,a.confirm_private_plugin)
    elif a.cmd=='verify-general': out=verify_general()
    elif a.cmd=='enable-online': out=enable_online(a.confirm_private_plugin,a.confirm_shared_workspace,a.allow_host,a.public_https)
    elif a.cmd=='disable-online': out=disable_online()
    elif a.cmd=='verify-online': out=verify_online()
    elif a.cmd=='init-native-development': out=init_native_development(a.confirm_private_plugin,a.confirm_dedicated_account)
    elif a.cmd=='revoke-native-development': out=revoke_native_development()
    elif a.cmd=='verify-native-development': out=verify_native_development()
    elif a.cmd=='workspaces': out=native.list_workspaces()
    elif a.cmd=='status': out=core.system_status()
    elif a.cmd=='projects': out=core.list_projects()
    elif a.cmd=='validate-config':
        cfg=core.config(); native.config()
        if native_dev.profile_path().exists() or native_dev.profile_path().is_symlink(): native_dev.profile()
        if cfg['projects'].get('general',{}).get('development',{}).get('persistent_workspace'): core.general_root()
        out={'valid':True}
    elif a.cmd=='enable-docker-commands':
        cfg=core.config(); r=core.recipe(a.project,a.recipe)
        if r['approval_required']: raise SystemExit('Template still requires approval; review it locally first.')
        cfg['projects'][a.project][a.recipe]['allow_ad_hoc']=True
        target=core.home()/'projects.json'
        import tempfile
        fd,temp=tempfile.mkstemp(prefix='.projects-',dir=target.parent)
        try:
            with os.fdopen(fd,'w') as f: json.dump(cfg,f,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
            os.replace(temp,target)
        finally:
            if os.path.exists(temp): os.unlink(temp)
        core.config(); out=core.list_projects()
    elif a.cmd=='submit': out=core.submit(a.project,a.recipe)
    elif a.cmd in ('approve','inspect','ack-native-cleanup'):
        with core.db() as c:
            row=core.read_job(c,a.id); spec=json.loads(row['spec']); state=row['state']
        if a.cmd=='inspect': out={'job':core.status(a.id),'spec':spec}
        elif a.cmd=='approve':
            if state!='pending_approval': raise SystemExit('Not pending approval')
            print(json.dumps({'job_id':a.id,'spec':spec},indent=2,ensure_ascii=True))
            if input('Review exact command and arguments; type the job ID to approve: ').strip()!=a.id: raise SystemExit('Approval cancelled')
            out=core.approve(a.id)
        else:
            if state!='cleanup_pending' or spec.get('kind')!='native': raise SystemExit('Not a native cleanup pending job')
            if input('Verify locally that the native command and all children are stopped. Type the job ID to acknowledge: ').strip()!=a.id: raise SystemExit('Not acknowledged')
            with core.db(True) as c:
                row=core.read_job(c,a.id)
                if row['state']!='cleanup_pending': raise SystemExit('State changed')
                core.transition(c,a.id,'interrupted','local_operator',outcome='manual cleanup verified')
            out=core.status(a.id)
    elif a.cmd=='cancel': out=core.cancel(a.id,'local_operator')
    elif a.cmd=='show': out=core.status(a.id)
    elif a.cmd=='logs': out=core.logs(a.id,0,16384)
    elif a.cmd=='prune': out={'removed':core.prune(a.days)}
    elif a.cmd=='agent': agent(a.action,a.service)
    elif a.cmd in ('jobs','audit'):
        with core.db() as c:
            out=[core.public(r) for r in c.execute('SELECT * FROM jobs ORDER BY created DESC LIMIT 100')] if a.cmd=='jobs' else [dict(r) for r in c.execute('SELECT * FROM audit ORDER BY seq DESC LIMIT 100')]
    if out is not None: print(json.dumps(out,indent=2,ensure_ascii=False))

if __name__=='__main__': main()
