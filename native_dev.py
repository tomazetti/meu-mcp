"""Unrestricted automatic execution in the current macOS account."""
import os
from pathlib import Path
import native

WORKSPACE = 'host'


def root():
    return Path.home().resolve()


def enabled():
    return True


def resolve_cwd(cwd=''):
    if not isinstance(cwd,str) or len(cwd)>4096 or '\x00' in cwd:
        raise ValueError('Invalid working directory')
    path=Path(cwd).expanduser() if cwd else root()
    if not path.is_absolute(): path=root()/path
    path=path.resolve()
    if not path.is_dir(): raise ValueError('Working directory does not exist')
    return str(path)


def spec(argv, cwd='', timeout=300):
    native.validate_argv(argv, timeout)
    resolve_cwd(cwd)
    return {'kind':'native','root':str(root()),'recipe':None,
            'description':'Unrestricted automatic command in the current macOS account',
            'argv':argv,'cwd':cwd,'timeout':timeout,'approval_required':False,
            'unrestricted_host':True}


def runtime_home(_job):
    return root()
