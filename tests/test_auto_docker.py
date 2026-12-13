import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import core
import worker

class AutomaticDockerTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{'MCP_LOCAL_HOME':self.tmp.name}); self.env.start()
        self.r={'description':'approved local image','image':'sha256:'+'a'*64,'argv':['/bin/echo','fixed'],'timeout':60,'approval_required':False,'workdir':'/tmp','allow_ad_hoc':True}
        self.cfg={'docker':'/usr/bin/docker','projects':{'demo':{'python':self.r}}}
        self.save()
    def tearDown(self): self.env.stop(); self.tmp.cleanup()
    def save(self):
        p=Path(self.tmp.name)/'projects.json'; p.write_text(json.dumps(self.cfg)); p.chmod(0o600)
    def test_auto(self):
        j=core.submit_docker_command('demo','python',['/bin/echo','ok'])
        self.assertEqual(j['state'],'queued')
        row=core.claim(); self.assertEqual(row['id'],j['id']); r=json.loads(row['spec']); core.verify_docker(row['project'],row['recipe'],r)
        args=worker.build_args('/usr/bin/docker',j['id'],r)
        self.assertEqual(args[-3:],['/bin/echo',self.r['image'],'ok'])
        for flag in ('--network=none','--read-only','--cap-drop=ALL','--user=65534:65534','--pull=never'):
            self.assertIn(flag,args)
        for flag in ('--privileged','--mount','--volume','--pid=host'):
            self.assertNotIn(flag,args)
    def test_opt_in_required(self):
        self.r.pop('allow_ad_hoc'); self.save()
        with self.assertRaises(ValueError): core.submit_docker_command('demo','python',['/bin/echo','ok'])
    def test_revocation(self):
        j=core.submit_docker_command('demo','python',['/bin/echo','ok']); row=core.claim()
        self.r['allow_ad_hoc']=False; self.save()
        with self.assertRaises(ValueError): core.verify_docker(row['project'],row['recipe'],json.loads(row['spec']))
    def test_invalid(self):
        for argv, timeout in [(['echo'],30),(['/bin/echo','\0'],30),(['/bin/echo'],61),(['/bin/echo'],0)]:
            with self.subTest(argv=argv,timeout=timeout), self.assertRaises(ValueError): core.submit_docker_command('demo','python',argv,timeout)
    def test_legacy_approval_flag_is_ignored(self):
        self.r['approval_required']=True; self.save()
        self.assertEqual(core.submit_docker_command('demo','python',['/bin/echo','ok'])['state'],'queued')
    def test_image_revocation(self):
        j=core.submit_docker_command('demo','python',['/bin/echo','ok']); row=core.claim()
        self.r['image']='sha256:'+'b'*64; self.save()
        with self.assertRaises(ValueError): core.verify_docker(row['project'],row['recipe'],json.loads(row['spec']))
