#!/usr/bin/env python3
"""Build/sign only the isolated ARM64 experiment, preserving HALLOW."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',type=Path,required=True)
    parser.add_argument('--core',type=Path,required=True)
    parser.add_argument('--profile',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();host=args.host.resolve();core=args.core.resolve();out=args.output.resolve()
    report=json.loads((host/'result.json').read_text())
    if not report['passed']:raise RuntimeError('Passed authored host fixture required')
    for name,expected in report['sourceSHA256'].items():
        if sha(ROOT/name)!=expected:raise RuntimeError('Host-qualified source changed: '+name)
    if '#define CONFIG_TCG_INTERPRETER 1' not in (core/'config-host.h').read_text():raise RuntimeError('No-JIT TCI core required')
    config=(core/'CMakeCache.txt').read_text()
    if 'UNICORN_ARCH:STRING=aarch64' not in config or 'CMAKE_SYSTEM_NAME:UNINITIALIZED=iOS' not in config:
        raise RuntimeError('Isolated iOS AArch64 guest core required')
    profile=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(args.profile)],stderr=subprocess.DEVNULL))
    if profile['Entitlements']['application-identifier']!='5D24ZUVL72.local.RuntimeDeviceProbe':raise RuntimeError('Separate diagnostic profile required')
    if profile['ExpirationDate']<=datetime.now(timezone.utc).replace(tzinfo=None):raise RuntimeError('Profile expired')
    identities=subprocess.check_output(['security','find-identity','-v','-p','codesigning'],text=True)
    certificates={hashlib.sha1(c).hexdigest().upper() for c in profile['DeveloperCertificates']}
    identity=next((x for x in re.findall(r'\b[0-9A-F]{40}\b',identities) if x in certificates),None)
    if not identity:raise RuntimeError('Matching signing identity unavailable')
    out.mkdir(parents=True,exist_ok=False);app=out/'Arm64Runtime.app';app.mkdir()
    header=out/'bridge.h';header.write_text('int pc_android_arm64_probe_path(const char *);\nint pc_android_arm64_debugger_state(void);\n')
    sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    source=ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci'
    tracked=[ROOT/'Tests/AndroidArm64RuntimeProbe.c',ROOT/'Tests/AndroidArm64ProbeApp.swift',Path(__file__).resolve()]
    hashes={str(p.relative_to(ROOT)):sha(p) for p in tracked}
    commands=[]
    with (out/'build.log').open('w') as log:
        def run(cmd):
            commands.append(list(map(str,cmd)));subprocess.run(list(map(str,cmd)),cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
        obj=out/'cpu-probe.o'
        run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O3','-Wall','-Wextra','-Werror',
            '-DPC_ANDROID_ARM64_EMBEDDED','-I'+str(source/'include'),'-I'+str(host),'-c',tracked[0],'-o',obj])
        run(['xcrun','swiftc','-target','arm64-apple-ios18.0','-sdk',sdk,'-O','-parse-as-library',
            '-module-cache-path',out/'module-cache','-import-objc-header',header,tracked[1],obj,core/'libunicorn.a',
            '-framework','CoreGraphics','-o',app/'Arm64Runtime'])
        build=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
        (app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'local.RuntimeDeviceProbe',
            'CFBundleExecutable':'Arm64Runtime','CFBundleName':'ARM64 Runtime Experiment','CFBundleDisplayName':'ARM64 Runtime Experiment',
            'CFBundleVersion':build,'CFBundleShortVersionString':'1.0','CFBundlePackageType':'APPL','MinimumOSVersion':'18.0',
            'LSRequiresIPhoneOS':True,'UIDeviceFamily':[1],'UIRequiredDeviceCapabilities':['arm64'],'UIFileSharingEnabled':True,
            'UILaunchScreen':{},'UISupportedInterfaceOrientations':['UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight']}))
        shutil.copyfile(args.profile,app/'embedded.mobileprovision')
        allowed=['application-identifier','com.apple.developer.team-identifier','get-task-allow','keychain-access-groups']
        ent=out/'entitlements.plist';ent.write_bytes(plistlib.dumps({k:v for k,v in profile['Entitlements'].items() if k in allowed}))
        run(['codesign','--force','--sign',identity,'--entitlements',ent,app])
        run(['codesign','--verify','--strict',app])
    for name,expected in hashes.items():
        if sha(ROOT/name)!=expected:raise RuntimeError('Source changed during compilation: '+name)
    manifest={'buildID':build,'bundleIdentifier':'local.RuntimeDeviceProbe','app':str(app),'sources':hashes,
        'coreSHA256':sha(core/'libunicorn.a'),'coreConfigSHA256':sha(core/'config-host.h'),'hostResultSHA256':sha(host/'result.json'),
        'executableSHA256':sha(app/'Arm64Runtime'),'commands':commands,'HALLOWModified':False,'nativeJITSetupRequested':False,
        'physicalIPhoneTested':False,'androidBooted':False,'winlatorExecuted':False,'gameplayQualified':False,'fpsQualified':False}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'buildID':build,'app':str(app),'HALLOWModified':False}))

if __name__=='__main__':main()
