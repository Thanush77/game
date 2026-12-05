"""Require the profile flag to reach clang, then apply the established state checks."""
from pathlib import Path
from compare_jsnow_vm_profile_progress import compare_prefix as prior_prefix

def compare_prefix(*args):
    after=args[5]
    command=next(c for c in after['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
    assert command[:2]==['xcrun','clang']
    assert '-DJN_PREPARED_MAC_STARTUP_VM_2G=1'in command
    assert command.index('-DJN_PREPARED_MAC_STARTUP_VM_2G=1')>1
    return prior_prefix(*args)
