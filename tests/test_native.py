import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import core
import native
import worker
import host_worker


class NativeTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.home=Path(self.tmp.name).resolve()
        self.state=self.home/'.mcp-local'
        self.root=self.home/'project'; self.root.mkdir()
        self.env=patch.dict(os.environ,{'HOME':str(self.home),'MCP_LOCAL_HOME':str(self.state),'CONTROL_PLANE_API_KEY':'NOT_FOR_CHILD'})
        self.env.start()
        self.state.mkdir(mode=0o700)
        self.rec={'description':'native smoke','argv':['/bin/echo','HOST_OK'],'cwd':'','timeout':5,'approval_required':True}
        self.w={'root':str(self.root),'write':True,'terminal':True,'recipes':{'test':self.rec}}
        self.cfg={'workspaces':{'project':self.w}}
        self.save()
        (self.root/'demo.txt').write_text('hello\nworld')
        (self.home/'outside.txt').write_text('outside')
    def tearDown(self):
        self.env.stop(); self.tmp.cleanup()
    def save(self):
        p=self.state/'native.json'; p.write_text(json.dumps(self.cfg)); p.chmod(0o600)
    def job(self,argv=None,timeout=5):
        spec=native.spec('project','test') if argv is None else native.spec('project',argv=argv,timeout=timeout)
        return core.enqueue('project','test' if argv is None else 'ad-hoc',spec)['id']
    def run_job(self,j):
        core.approve(j); row=core.claim(False); self.assertEqual(row['id'],j)
        host_worker.execute(row,False,lambda:False)
        return core.status(j)
    def test_file_read_pagination(self):
        r=native.read_file('project','demo.txt',6,5)
        self.assertEqual(r['content'],'world'); self.assertEqual(r['next_offset'],11)
        self.assertEqual(r['sha256'],hashlib.sha256(b'hello\nworld').hexdigest())
    def test_binary_read(self):
        (self.root/'binary.dat').write_bytes(b'\xff\x00\x01')
        self.assertEqual(native.read_file('project','binary.dat',0,3,'base64')['content'],'/wAB')
        with self.assertRaises(ValueError): native.read_file('project','binary.dat')
    def test_path_escape_denied(self):
        for p in ['../outside.txt','/etc/passwd','a/../demo.txt','.git/config','.env','nested/.ssh/id_rsa','private-key.pem','../.mcp-local/native.json']:
            with self.subTest(p=p), self.assertRaises(ValueError): native.read_file('project',p)
    def test_symlinks_denied(self):
        (self.root/'link.txt').symlink_to(self.home/'outside.txt')
        (self.root/'linkdir').symlink_to(self.home,target_is_directory=True)
        for p in ['link.txt','linkdir/outside.txt']:
            with self.subTest(p=p), self.assertRaises(OSError): native.read_file('project',p)
        self.assertEqual([x['name'] for x in native.list_files('project')['entries']],['demo.txt'])
    def test_hardlink_denied(self):
        os.link(self.home/'outside.txt',self.root/'hard.txt')
        with self.assertRaises(ValueError): native.read_file('project','hard.txt')
        with self.assertRaises(ValueError): native.write_file('project','hard.txt','changed','0'*64)
        self.assertEqual((self.home/'outside.txt').read_text(),'outside')
    def test_readonly(self):
        self.w['write']=False; self.save()
        with self.assertRaises(ValueError): native.write_file('project','new.txt','x')
        with self.assertRaises(ValueError): native.mkdir('project','new')
        self.assertEqual(native.read_file('project','demo.txt')['content'],'hello\nworld')
    def test_create_no_clobber_and_hash_replace(self):
        r=native.write_file('project','new.txt','first')
        with self.assertRaises(FileExistsError): native.write_file('project','new.txt','second')
        with self.assertRaises(ValueError): native.write_file('project','new.txt','second','0'*64)
        native.write_file('project','new.txt','second',r['sha256'])
        self.assertEqual((self.root/'new.txt').read_text(),'second')
    def test_directory_and_audit(self):
        native.mkdir('project','sub'); native.write_file('project','sub/a.txt','hello')
        native.list_files('project','sub'); native.read_file('project','sub/a.txt')
        with core.db() as c:
            self.assertEqual([json.loads(r[0])['action'] for r in c.execute('SELECT event FROM audit ORDER BY seq')],['mkdir','write','list','read'])
    def test_size_limit(self):
        (self.root/'large.txt').write_bytes(b'x'*(native.MAX_FILE+1))
        with self.assertRaises(ValueError): native.read_file('project','large.txt')
        with self.assertRaises(ValueError): native.write_file('project','new.txt','x'*(native.MAX_WRITE+1))
    def test_private_config_and_no_home(self):
        p=self.state/'native.json'; p.chmod(0o644)
        with self.assertRaises(ValueError): native.config()
        self.w['root']=str(self.home); self.save()
        with self.assertRaises(ValueError): native.config()
    def test_protected_state(self):
        self.w['root']=str(self.state); self.save()
        with self.assertRaises(ValueError): native.config()
    def test_overlapping_roots(self):
        sub=self.root/'sub'; sub.mkdir()
        self.cfg['workspaces']['other']=dict(self.w,root=str(sub)); self.save()
        with self.assertRaises(ValueError): native.config()
    def test_native_ad_hoc_requires_approval(self):
        j=self.job(['/bin/echo','hello'])
        self.assertEqual(core.status(j)['state'],'pending_approval'); self.assertIsNone(core.claim(False))
        self.assertEqual(self.run_job(j)['state'],'succeeded')
        self.assertIn('hello',core.logs(j)['text'])
    def test_native_command_no_inherited_key(self):
        j=self.job(['/usr/bin/env'])
        self.assertEqual(self.run_job(j)['state'],'succeeded')
        self.assertNotIn('NOT_FOR_CHILD',core.logs(j)['text'])
        self.assertNotIn('CONTROL_PLANE_API_KEY',core.logs(j)['text'])
    def test_native_cwd(self):
        j=self.job(['/bin/pwd']); self.assertEqual(self.run_job(j)['state'],'succeeded')
        self.assertEqual(core.logs(j)['text'].strip(),str(self.root))
    def test_native_timeout(self):
        j=self.job(['/bin/sleep','10'],timeout=1)
        self.assertEqual(self.run_job(j)['state'],'timed_out')
    def test_native_recipe_revocation(self):
        j=self.job(); self.rec['argv']=['/bin/echo','changed']; self.save()
        with self.assertRaises(ValueError): core.approve(j)
    def test_native_terminal_disabled(self):
        self.w['terminal']=False; self.save()
        with self.assertRaises(ValueError): self.job(['/bin/echo','test'])
    def test_auto_native_write_conflict(self):
        self.rec['approval_required']=False; self.save()
        with self.assertRaises(ValueError): native.config()
    def test_auto_native_readonly_recipe(self):
        self.w['write']=False; self.rec['approval_required']=False; self.save()
        j=self.job(); self.assertEqual(core.status(j)['state'],'queued')
        host_worker.execute(core.claim(False),False,lambda:False)
        self.assertEqual(core.status(j)['state'],'succeeded')
        self.assertIn('HOST_OK',core.logs(j)['text'])
    def test_native_restart_blocks(self):
        j=self.job(); core.approve(j); core.claim(False)
        self.assertFalse(worker.recover('/usr/bin/docker'))
        self.assertEqual(core.status(j)['state'],'cleanup_pending'); self.assertIsNone(core.claim(False))
    def test_args_and_timeout(self):
        for argv,timeout in [(['echo','x'],5),(['/bin/echo','a\0b'],5),(['/bin/echo'],0),(['/bin/echo'],3601)]:
            with self.subTest(argv=argv,timeout=timeout), self.assertRaises(ValueError): self.job(argv,timeout)

if __name__=='__main__': unittest.main()
