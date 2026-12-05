#!/usr/bin/env python3
"""Apply only the recorded patch to the pinned native Wine candidate sources."""
from pathlib import Path
import hashlib
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / 'ThirdParty/downloads/madeira'
PIN = '8c050d03f4d89096e1e2e2c8bb44479fffd86619'

def git(*args):
    return subprocess.check_output(['git', '-C', str(CANDIDATE), *args])

if git('rev-parse', 'HEAD').decode().strip() != PIN:
    raise SystemExit('Unexpected candidate commit; refusing to apply the native patch.')
for name, scope in [('wine-ios-native-bridge.patch', 'build/ntdll-unix'),
                    ('wineserver-ios-source-build.patch', 'build/wineserver')]:
    patch = ROOT / 'ThirdParty/patches' / name
    expected = patch.read_bytes()
    actual = git('diff', '--', scope)
    if actual and actual != expected:
        raise SystemExit('Unrecorded edits in ' + scope + '; preserving them without changes.')
    if not actual:
        git('apply', '--check', str(patch))
        git('apply', str(patch))
    if git('diff', '--', scope) != expected:
        raise SystemExit('Applied diff differs from the recorded patch.')
    print('Pinned patch verified: ' + name + ' ' + hashlib.sha256(expected).hexdigest())

# The platform guards belong to the pinned Wine submodule, not its parent.
wine = CANDIDATE / 'wine'
def wine_git(*args):
    return subprocess.check_output(['git', '-C', str(wine), *args])

if wine_git('rev-parse', 'HEAD').decode().strip() != '723d1bf5132768276cea9bc35ab59c83557bb5fb':
    raise SystemExit('Unexpected Wine commit; refusing the system platform patch.')
patch = ROOT / 'ThirdParty/patches/wine-ios-system-platform.patch'
expected = patch.read_bytes()
scope = 'dlls/ntdll/unix/system.c'
actual = wine_git('diff', 'HEAD', '--', scope)
if actual and actual != expected:
    raise SystemExit('Unrecorded edits in ' + scope + '; preserving them without changes.')
if not actual:
    wine_git('apply', '--check', str(patch))
    wine_git('apply', str(patch))
if wine_git('diff', 'HEAD', '--', scope) != expected:
    raise SystemExit('Applied system diff differs from the recorded patch.')
print('Pinned patch verified: ' + patch.name + ' ' + hashlib.sha256(expected).hexdigest())
