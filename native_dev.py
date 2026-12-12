"""Optional automatic native development, only in a separate standard macOS account.

The account is the security boundary, not cwd, HOME, or this module.
The local operator must isolate it from personal files, credentials and sudo.
"""
import grp
import json
import os
from pathlib import Path
import pwd
import sys
import core
import native

ACCOUNT = 'meumcp'
WORKSPACE = 'native-development'
DIRECTORY = 'Meu-MCP-Native-Work'


def require_development_account():
    uid = os.getuid()
    if sys.platform != 'darwin' or uid < 501 or uid != os.geteuid():
        raise ValueError('Native development requires a dedicated standard macOS account')
    account = pwd.getpwuid(uid)
    if account.pw_name != ACCOUNT or Path(account.pw_dir).resolve() != Path.home().resolve():
        raise ValueError('Use the separate macOS account meumcp, not the personal account')
    groups = set(os.getgrouplist(account.pw_name, account.pw_gid)) | set(os.getgroups()) | {os.getegid()}
    if any(grp.getgrnam(name).gr_gid in groups for name in ('admin', 'wheel')):
        raise ValueError('The development account must not have administrative group membership')
    return uid


def profile_path():
    return core.home() / 'native-development.json'


def root():
    return Path.home().resolve() / DIRECTORY


def expected_workspace():
    return {'root':str(root()), 'write':True, 'terminal':False, 'recipes':{}}


def private_directory(path):
    if path.is_symlink() or not path.is_dir() or path.resolve() != path or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise ValueError('Development directory must be private, real and owned by the dedicated account')
    return path


def profile():
    uid = require_development_account()
    p = profile_path()
    if p.is_symlink() or not p.is_file() or p.stat().st_uid != uid or p.stat().st_mode & 0o077:
        raise ValueError('Native development is not locally activated')
    data = json.loads(p.read_text())
    if not isinstance(data, dict) or set(data) != {'account','uid','activation'} or data['account'] != ACCOUNT or type(data['uid']) is not int or data['uid'] != uid or not isinstance(data['activation'], str) or not core.ID.fullmatch(data['activation']):
        raise ValueError('Invalid native development activation')
    if native.workspace(WORKSPACE) != expected_workspace():
        raise ValueError('Native development workspace changed')
    private_directory(root())
    private_directory(root()/'.runtime-home')
    return data


def enabled():
    try:
        profile()
        return True
    except (ValueError, OSError, KeyError, TypeError):
        return False


def spec(argv, cwd='', timeout=300):
    activation = profile()['activation']
    native.validate_argv(argv, timeout)
    native.parts(cwd, True)
    return {'kind':'native','root':str(root()),'recipe':None,
            'description':'Automatic development in the dedicated macOS account',
            'argv':argv,'cwd':cwd,'timeout':timeout,'approval_required':False,
            'development_activation':activation}


def runtime_home(job):
    if profile()['activation'] != job.get('development_activation'):
        raise ValueError('Native development authorization changed')
    return private_directory(root()/'.runtime-home')
