import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import core
import ctl
import host_worker
import native
import native_dev


class NativeDevelopmentTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.home=Path(self.temp.name).resolve()
        self.env=patch.dict(os.environ,{'HOME':str(self.home),'MCP_LOCAL_HOME':str(self.home/'.state'),'CONTROL_PLANE_API_KEY':'NOT_FOR_CHILD'})
        self.env.start()
        self.account=patch.object(native_dev,'require_development_account',return_value=os.getuid())
        self.account.start()
    def tearDown(self):
        self.account.stop()
        self.env.stop()
        self.temp.cleanup()
    def enable(self):
        return ctl.init_native_development(True,True)
    def test_requires_explicit_local_opt_in(self):
        with self.assertRaises(SystemExit): ctl.init_native_development(False,True)
        with self.assertRaises(SystemExit): ctl.init_native_development(True,False)
        with self.assertRaises(ValueError): native_dev.spec(['/bin/echo','x'])
    def test_refuses_personal_or_admin_account(self):
        self.account.stop()
        try:
            with patch.object(native_dev.sys,'platform','linux'):
                with self.assertRaises(ValueError): native_dev.require_development_account()
        finally: self.account.start()
    def test_queue_automatic_only_in_dedicated_workspace(self):
        self.enable()
        meta=native.list_workspaces()[native_dev.WORKSPACE]
        self.assertTrue(meta['development_commands_enabled'])
        self.assertFalse(meta['terminal_enabled'])
        with self.assertRaises(ValueError): native.spec(native_dev.WORKSPACE,argv=['/bin/echo','x'])
        job=core.enqueue(native_dev.WORKSPACE,'development',native_dev.spec(['/bin/echo','MEU_MCP_NATIVE_OK'],timeout=5))
        self.assertEqual(job['state'],'queued')
        row=core.claim(False)
        host_worker.execute(row,False,lambda:False)
        self.assertEqual(core.status(job['id'])['state'],'succeeded')
        self.assertEqual(core.status(job['id'])['exit_code'],0)
        self.assertIn('MEU_MCP_NATIVE_OK',core.logs(job['id'])['text'])
    def test_persistent_package_home_and_no_inherited_secret(self):
        self.enable()
        marker="from pathlib import Path; import os; assert 'CONTROL_PLANE_API_KEY' not in os.environ; (Path.home()/'marker').write_text('ok')"
        check="from pathlib import Path; assert (Path.home()/'marker').read_text()=='ok'"
        for script in (marker,check):
            job=core.enqueue(native_dev.WORKSPACE,'development',native_dev.spec([sys.executable,'-c',script],timeout=10))
            host_worker.execute(core.claim(False),False,lambda:False)
            self.assertEqual(core.status(job['id'])['state'],'succeeded')
    def test_old_pending_job_unchanged(self):
        jid=core.enqueue('legacy','ad-hoc',{'kind':'native','approval_required':True})['id']
        self.enable()
        self.assertEqual(core.status(jid)['state'],'pending_approval')
    def test_revocation_invalidates_queued_job(self):
        self.enable()
        old=native_dev.spec(['/bin/echo','x'])
        ctl.revoke_native_development()
        self.assertFalse(native.list_workspaces()[native_dev.WORKSPACE]['development_commands_enabled'])
        with self.assertRaises(ValueError): native.verify(native_dev.WORKSPACE,old)
        self.enable()
        with self.assertRaises(ValueError): native.verify(native_dev.WORKSPACE,old)
    def test_activation_idempotent(self):
        self.enable()
        old=native_dev.profile()['activation']
        self.enable()
        self.assertEqual(native_dev.profile()['activation'],old)
    def test_wrong_workspace_and_symlink(self):
        self.enable()
        spec=native_dev.spec(['/bin/echo','x'])
        with self.assertRaises(ValueError): native.verify('wrong',spec)
        runtime=native_dev.root()/'.runtime-home'
        runtime.rmdir()
        runtime.symlink_to(self.home)
        self.assertFalse(native_dev.enabled())
    def test_bad_marker_permissions(self):
        self.enable()
        native_dev.profile_path().chmod(0o644)
        self.assertFalse(native_dev.enabled())
    def test_account_changed(self):
        self.enable()
        with patch.object(native_dev,'require_development_account',side_effect=ValueError('not dedicated')):
            self.assertFalse(native_dev.enabled())
            with self.assertRaises(ValueError): native_dev.spec(['/bin/echo','x'])
