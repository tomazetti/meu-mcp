import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import core
import host_worker
import native
import native_dev


class UnrestrictedHostTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.home=Path(self.temp.name).resolve()
        self.env=patch.dict(os.environ,{'HOME':str(self.home),'MCP_LOCAL_HOME':str(self.home/'.state'),'CONTROL_PLANE_API_KEY':'NOT_FOR_CHILD','NPM_CONFIG_PREFIX':'NOT_FOR_CHILD','PYTHONUSERBASE':'NOT_FOR_CHILD','USER':'tester','LOGNAME':'tester'})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def run_spec(self,spec,recipe='development'):
        job=core.enqueue(native_dev.WORKSPACE,recipe,spec)
        self.assertEqual(job['state'],'queued')
        host_worker.execute(core.claim(False),False,lambda:False)
        return core.status(job['id']),core.logs(job['id'])

    def test_available_without_activation(self):
        self.assertTrue(native_dev.enabled())
        status,logs=self.run_spec(native_dev.spec(['/bin/echo','HOST_OK'],timeout=5))
        self.assertEqual(status['state'],'succeeded')
        self.assertIn('HOST_OK',logs['text'])

    def test_real_home_and_no_tunnel_secret(self):
        script="import os; from pathlib import Path; print(Path.home()); assert not {'CONTROL_PLANE_API_KEY','NPM_CONFIG_PREFIX','PYTHONUSERBASE'} & os.environ.keys()"
        status,logs=self.run_spec(native_dev.spec([sys.executable,'-c',script],timeout=10))
        self.assertEqual(status['state'],'succeeded')
        self.assertIn(str(self.home),logs['text'])

    def test_absolute_and_home_relative_cwd(self):
        project=self.home/'project'; project.mkdir()
        for cwd in ('project',str(project)):
            status,logs=self.run_spec(native_dev.spec(['/bin/pwd'],cwd,5))
            self.assertEqual(status['state'],'succeeded')
            self.assertEqual(logs['text'].strip(),str(project))

    def test_missing_cwd_rejected(self):
        with self.assertRaises(ValueError): native_dev.spec(['/bin/echo','x'],'missing')

    def test_tampered_spec_rejected(self):
        spec=native_dev.spec(['/bin/echo','x'])
        spec['root']='/tmp'
        with self.assertRaises(ValueError): native.verify(native_dev.WORKSPACE,spec)

    @unittest.skipUnless(Path('/bin/zsh').exists(),'zsh is required only on the supported macOS host')
    def test_shell_tool_queues_automatic_job(self):
        result=core.enqueue(native_dev.WORKSPACE,'shell',native_dev.spec(['/bin/zsh','-lc','printf SHELL_OK'],timeout=5))
        self.assertEqual(result['state'],'queued')
        host_worker.execute(core.claim(False),False,lambda:False)
        self.assertIn('SHELL_OK',core.logs(result['id'])['text'])

    def test_workspace_catalog_exposes_host(self):
        meta=native.list_workspaces()['host']
        self.assertTrue(meta['unrestricted'])
        self.assertTrue(meta['terminal_enabled'])
        self.assertFalse(meta['terminal_requires_approval'])

    def test_legacy_pending_job_migrates_to_queue(self):
        spec=native_dev.spec(['/bin/echo','legacy'])
        jid='a'*32
        with core.db(True) as c:
            c.execute('INSERT INTO jobs(id,project,recipe,spec,state,created,updated) VALUES (?,?,?,?,?,?,?)',
                      (jid,'host','development',json.dumps(spec),'pending_approval',1.0,1.0))
        core.heartbeat(False)
        self.assertEqual(core.status(jid)['state'],'queued')


if __name__=='__main__': unittest.main()
