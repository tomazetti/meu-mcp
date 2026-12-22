import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import core
import worker

class QueueTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{'MCP_LOCAL_HOME':self.tmp.name}); self.env.start()
        self.r={'description':'test','image':'sha256:'+'a'*64,'argv':['/bin/echo','ok'],'timeout':5,'approval_required':True,'workdir':'/tmp'}
        self.cfg={'docker':'/usr/bin/docker','projects':{'demo':{'test':self.r}}}
        self.save()
    def tearDown(self):
        self.env.stop(); self.tmp.cleanup()
    def save(self):
        p=Path(self.tmp.name)/'projects.json'; p.write_text(json.dumps(self.cfg)); p.chmod(0o600)
    def job(self): return core.submit('demo','test')['id']
    def test_jobs_are_automatic(self):
        j=self.job(); self.assertEqual(core.status(j)['state'],'queued'); self.assertEqual(core.claim()['id'],j)
        self.assertIsNone(core.claim()); core.complete(j,'succeeded',0); self.assertEqual(core.status(j)['exit_code'],0)
    def test_revoked_recipe(self):
        j=self.job(); self.r['argv']=['/bin/echo','changed']; self.save()
        with self.assertRaises(ValueError): core.verify_docker('demo','test',json.loads(core.claim()['spec']))
    def test_unknown_recipe(self):
        for p,n in [('demo','/bin/sh'),('../demo','test'),('demo','unknown')]:
            with self.subTest(p=p,n=n),self.assertRaises(ValueError): core.submit(p,n)
    def test_arbitrary_job_id(self):
        for bad in ['../secret','x'*32,"' OR 1=1"]:
            with self.assertRaises(ValueError): core.logs(bad)
    def test_cancel_pending(self):
        j=self.job(); core.cancel(j); self.assertEqual(core.status(j)['state'],'cancelled'); self.assertIsNone(core.claim())
    def test_cancel_running(self):
        j=self.job(); core.claim(); core.cancel(j)
        self.assertTrue(core.status(j)['cancel_requested']); core.complete(j,'succeeded',0); self.assertEqual(core.status(j)['state'],'cancelled')
    def test_logs_bounded(self):
        j=self.job(); core.append_log(j,b'a'*(core.LOG_CAP+1)); core.append_log(j,b'overflow')
        r=core.logs(j,0,100); self.assertEqual(len(r['text']),100); self.assertEqual(r['available_bytes'],core.LOG_CAP); self.assertTrue(r['truncated'])
        with self.assertRaises(ValueError): core.logs(j,0,20000)
    def test_default_queue_capacity(self):
        for _ in range(core.DEFAULT_MAX_ACTIVE): self.job()
        self.assertEqual(core.system_status()['queue'], {'active': 256, 'active_limit': 256})
        with self.assertRaisesRegex(ValueError, 'Queue full: 256/256'):
            self.job()

    def test_terminal_jobs_remain_queryable_without_blocking_new_work(self):
        core.set_queue_limit(1)
        first = None
        for _ in range(505):
            j = self.job()
            self.assertEqual(core.claim()['id'], j)
            if first is None:
                first = j
                core.append_log(j,b'keep me')
            core.complete(j,'succeeded',0)
        self.assertEqual(core.logs(first)['text'], 'keep me')
        self.assertEqual(core.system_status()['jobs'], {'succeeded': 505})
        self.assertEqual(core.system_status()['queue']['active'], 0)
        self.assertEqual(core.status(self.job())['state'], 'queued')

    def test_limit_and_unlimited_mode_preserve_serial_processing(self):
        core.set_queue_limit(1)
        first = self.job()
        self.assertEqual(core.claim()['id'], first)
        with self.assertRaisesRegex(ValueError, 'Queue full: 1/1'):
            self.job()
        core.set_queue_limit(0)
        ids = [self.job() for _ in range(core.DEFAULT_MAX_ACTIVE + 1)]
        self.assertIsNone(core.claim())
        self.assertIsNone(core.system_status()['queue']['active_limit'])
        core.complete(first,'succeeded',0)
        self.assertEqual(core.claim()['id'],ids[0])

    def test_limit_rejects_invalid_values(self):
        for limit in (-1, True, '0', 2**31):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                core.set_queue_limit(limit)
        self.assertEqual(core.system_status()['queue']['active_limit'], core.DEFAULT_MAX_ACTIVE)

    def test_offline_worker_preserves_fifo_for_eligible_jobs(self):
        docker = self.job()
        with patch.object(core.time, 'time', return_value=time.time()):
            a = core.enqueue('host','native',{'kind':'native'})['id']
            b = core.enqueue('host','native',{'kind':'native'})['id']
        self.assertEqual(core.claim(docker_ready=False)['id'],a)
        core.complete(a,'succeeded',0)
        self.assertEqual(core.claim(docker_ready=False)['id'],b)
        core.complete(b,'succeeded',0)
        self.assertIsNone(core.claim(docker_ready=False))
        self.assertEqual(core.claim()['id'],docker)
    def test_automatic_recipe(self):
        self.r['approval_required']=False; self.save(); j=self.job(); self.assertEqual(core.status(j)['state'],'queued')
    def test_image_tag_denied(self):
        self.r['image']='python:latest'; self.save()
        with self.assertRaises(ValueError): core.config()
    def test_public_fields(self):
        p=core.list_projects()['demo']['test']; self.assertNotIn('argv',p); self.assertNotIn('image',p)
        self.assertNotIn('spec',core.status(self.job()))
    def test_heartbeat(self):
        self.assertFalse(core.system_status()['worker_online']); core.heartbeat(True); self.assertTrue(core.system_status()['docker_ready'])
    def test_cleanup_pending_blocks_queue(self):
        j=self.job(); core.claim(); core.complete(j,'cleanup_pending'); k=self.job(); self.assertIsNone(core.claim())
        with patch.object(worker,'cleanup',return_value=True): self.assertTrue(worker.recover('/usr/bin/docker'))
        self.assertEqual(core.status(j)['state'],'interrupted'); self.assertEqual(core.claim()['id'],k)
    def test_docker_flags(self):
        j=self.job(); cmd=worker.build_args('/usr/bin/docker',j,self.r)
        for flag in ('--network=none','--read-only','--cap-drop=ALL','--user=65534:65534','--pull=never','--security-opt=no-new-privileges:true','--log-driver=none'):
            self.assertIn(flag,cmd)
        for flag in ('--privileged','--volume','-v','--mount','--pid=host'):
            self.assertNotIn(flag,cmd)
    def test_no_credentials_in_docker_env(self):
        with patch.dict(os.environ,{'CONTROL_PLANE_API_KEY':'secret','OPENAI_API_KEY':'secret'}):
            self.assertNotIn('CONTROL_PLANE_API_KEY',worker.docker_env()); self.assertNotIn('OPENAI_API_KEY',worker.docker_env())
    def test_audit(self):
        j=self.job(); core.claim(); core.complete(j,'failed',1)
        with core.db() as c: self.assertEqual([r[0] for r in c.execute('SELECT event FROM audit WHERE job_id=? ORDER BY seq',(j,))],['submitted:queued','running','failed'])
    def test_private_config(self):
        (Path(self.tmp.name)/'projects.json').chmod(0o644)
        with self.assertRaises(ValueError): core.config()

if __name__=='__main__': unittest.main()
