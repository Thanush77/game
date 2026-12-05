#!/usr/bin/env python3
"""Build pinned Unicorn TCI for the isolated iPhone probe; never signs/installs."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PIN = 'e3f075a62742913bb734a55a474aec65c9e5745e'
repo = ROOT / 'ThirdParty/downloads/unicorn-tci-current'
source = repo / 'unicorn-engine-sys-tci'
build = ROOT / 'ThirdParty/build/unicorn-tci-current-ios'
patch = ROOT / 'ThirdParty/patches/unicorn-tci-ios-configure.patch'
cmake = ROOT / '.venv/bin/cmake'
def capture(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()
assert capture('git', '-C', str(repo), 'rev-parse', 'HEAD') == PIN
diff = subprocess.check_output(['git','-C',str(repo),'diff','--','unicorn-engine-sys-tci/CMakeLists.txt'])
if not diff:
    subprocess.run(['git','-C',str(repo),'apply',str(patch)],check=True)
else:
    assert diff == patch.read_bytes(), 'Unexpected local CMake changes; preserve and review.'
changed = capture('git','-C',str(repo),'diff','--name-only').splitlines()
assert changed == ['unicorn-engine-sys-tci/CMakeLists.txt'], changed
build.parent.mkdir(parents=True,exist_ok=True)
wrapper=build.parent/'unicorn-tci-current-ios-clang'
wrapper.write_text('#!/bin/sh\nexec /usr/bin/xcrun --sdk iphoneos clang -target arm64-apple-ios17.0 "$@"\n')
wrapper.chmod(0o755)
env=dict(os.environ,ARCHFLAGS='-arch arm64')
subprocess.run([str(cmake),'-S',str(source),'-B',str(build),
    '-DCMAKE_BUILD_TYPE=Release','-DCMAKE_SYSTEM_NAME=iOS','-DCMAKE_OSX_SYSROOT=iphoneos',
    '-DCMAKE_OSX_ARCHITECTURES=arm64','-DCMAKE_OSX_DEPLOYMENT_TARGET=17.0',
    '-DCMAKE_C_COMPILER='+str(wrapper),'-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY',
    '-DUNICORN_QEMU_CPU=aarch64','-DUNICORN_ARCH=x86','-DUNICORN_INTERPRETER=ON',
    '-DUNICORN_BUILD_TESTS=OFF','-DUNICORN_INSTALL=OFF','-DBUILD_SHARED_LIBS=OFF'],
    check=True,env=env)
assert '#define CONFIG_TCG_INTERPRETER 1' in (build/'config-host.h').read_text()
assert '#define HOST_AARCH64 1' in (build/'config-host.h').read_text()
subprocess.run([str(cmake),'--build',str(build),'--parallel','2'],check=True,env=env)
archive=build/'libunicorn.a'
assert capture('xcrun','lipo','-archs',str(archive))=='arm64'
report={'scope':'iOS ARM64 interpreter library compilation only','commit':PIN,
        'engine':'Unicorn TCI','passed':True,'guestArchitecture':'x86-64',
        'archiveSHA256':hashlib.sha256(archive.read_bytes()).hexdigest(),
        'patchSHA256':hashlib.sha256(patch.read_bytes()).hexdigest(),
        'windowsCompatibility':'Not provided by CPU engine','gameExecutionTested':False}
(ROOT/'Reports/unicorn-tci-ios-build.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
