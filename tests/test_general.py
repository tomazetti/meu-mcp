import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import core
import ctl
import native
import worker


class GeneralTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.home=Path(self.tmp.name).resolve()
        self.state=self.home/'.mcp-local'; self.state.mkdir(mode=0o700)
        self.root=self.home/'MCP-Local-Work'; self.root.mkdir(mode=0o700)
        self.env=patch.dict(os.environ,{'HOME':str(self.home),'MCP_LOCAL_HOME':str(self.state)}); self.env.start()
        self.r={'description':'general dev','image':'sha256:'+'a'*64,'argv':['/usr/local/bin/python','-c','print("ok")'],'timeout':1800,'approval_required':False,'workdir':'/workspace','allow_ad_hoc':True,'persistent_workspace':'general'}
        self.ncfg={'workspaces':{'general':{'root':str(self.root),'write':True,'terminal':False,'recipes':{}}}}
        self.cfg={'docker':'/usr/bin/docker','projects':{'general':{'development':self.r}}}
        self.save()
    def tearDown(self): self.env.stop(); self.tmp.cleanup()
    def save(self):
        for n,c in [('native.json',self.ncfg),('projects.json',self.cfg)]:
            p=self.state/n; p.write_text(json.dumps(c)); p.chmod(0o600)
    def submit(self): return core.submit_docker_command('general','development',['/usr/local/bin/python','-c','print(1)'],90)
    def test_general_submission(self):
        j=self.submit(); self.assertEqual(j['state'],'queued'); row=core.claim()
        r=json.loads(row['spec']); self.assertEqual(r['persistent_workspace'],'general')
        core.verify_docker(row['project'],row['recipe'],r)
        self.assertEqual(core.general_root(),self.root)
    def test_general_flags(self):
        j=self.submit(); r=json.loads(core.claim()['spec'])
        with patch.object(core,'general_root',return_value=self.root), patch.object(worker.os,'getuid',return_value=501),patch.object(worker.os,'getgid',return_value=20):
            args=worker.build_args('/usr/bin/docker',j['id'],r)
        self.assertEqual(args.count('--mount'),1)
        self.assertEqual(args[args.index('--mount')+1],f'type=bind,source={self.root},target=/workspace,bind-recursive=disabled')
        for flag in ('--read-only','--network=none','--cap-drop=ALL','--user=501:20','--pull=never'):
            self.assertIn(flag,args)
        for flag in ('--privileged','--volume','--pid=host','--user=0:0'):
            self.assertNotIn(flag,args)
    def test_general_no_caller_mount(self):
        self.r['persistent_workspace']='other'; self.save()
        with self.assertRaises(ValueError): self.submit()
    def test_general_only_fixed_template(self):
        self.cfg['projects']['other']=self.cfg['projects'].pop('general'); self.save()
        with self.assertRaises(ValueError): core.config()
    def test_general_reject_other_root(self):
        other=self.home/'elsewhere'; other.mkdir(mode=0o700)
        self.ncfg['workspaces']['general']['root']=str(other); self.save()
        with self.assertRaises(ValueError): self.submit()
    def test_general_reject_public_permissions(self):
        self.root.chmod(0o755)
        with self.assertRaises(ValueError): self.submit()
    def test_general_reject_symlink(self):
        self.root.rmdir(); other=self.home/'elsewhere'; other.mkdir(mode=0o700); self.root.symlink_to(other,target_is_directory=True)
        with self.assertRaises(ValueError): self.submit()
    def test_general_revocation_before_execution(self):
        j=self.submit(); row=core.claim()
        self.ncfg['workspaces'].pop('general'); self.save()
        with self.assertRaises(ValueError): core.verify_docker(row['project'],row['recipe'],json.loads(row['spec']))
    def test_native_execution_not_enabled(self):
        with self.assertRaises(ValueError): native.spec('general',argv=['/bin/echo','ok'])
        self.ncfg['workspaces']['general']['terminal']=True; self.save()
        with self.assertRaises(ValueError): self.submit()
    def test_workspace_exchange(self):
        native.mkdir('general','repo-a'); native.mkdir('general','repo-b')
        native.write_file('general','repo-a/test.py','print(1)\n')
        self.assertEqual((self.root/'repo-a'/'test.py').read_text(),'print(1)\n')
        self.assertEqual(native.read_file('general','repo-a/test.py')['content'],'print(1)\n')
        with self.assertRaises(ValueError): native.read_file('general','../outside')
    def test_list_projects_metadata(self):
        r=core.list_projects()['general']['development']; self.assertEqual(r['persistent_workspace'],'general'); self.assertFalse(r['network']); self.assertFalse(r['approval_required']); self.assertNotIn('root',r)
    def test_local_opt_in_required(self):
        with self.assertRaises(SystemExit): ctl.init_general(confirmed=False)
    def test_old_job_state_preserved(self):
        # A native approval is not silently upgraded to queued.
        j=core.enqueue('local-demo','ad-hoc',{'kind':'native','approval_required':True})
        self.submit(); self.assertEqual(core.status(j['id'])['state'],'pending_approval')
        self.assertEqual(core.system_status()['version'],'0.6.0')


class AgentTest(unittest.TestCase):
    def test_install_already_loaded_is_idempotent(self):
        with patch.object(ctl.sys,'platform','darwin'), patch.object(ctl.subprocess,'run',return_value=subprocess.CompletedProcess([],0)) as run:
            ctl.agent('install','worker')
        self.assertEqual(run.call_count,1)
    def test_stop_waits_for_unload(self):
        # loaded(), bootout(), first poll loaded(), next poll unloaded(), final check unloaded()
        results=[subprocess.CompletedProcess([],code) for code in (0,0,0,1,1)]
        with patch.object(ctl.sys,'platform','darwin'),patch.object(ctl.subprocess,'run',side_effect=results) as run,patch.object(ctl.time,'sleep'):
            ctl.agent('stop','worker')
        self.assertEqual(run.call_count,5)
        self.assertIn('bootout',run.call_args_list[1].args[0])
    def test_stop_absent(self):
        with patch.object(ctl.sys,'platform','darwin'), patch.object(ctl.subprocess,'run',return_value=subprocess.CompletedProcess([],1)) as run:
            ctl.agent('stop','worker')
        self.assertEqual(run.call_count,1)
