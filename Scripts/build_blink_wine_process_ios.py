#!/usr/bin/env python3
"""Package the host-tested Blink/Wine process experiment in a separate probe.

Does not install or launch. Uses the existing separate probe development profile,
not the production gameplay bundle. No debugger, VPN, JIT or network preparation.
"""
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'Reports/local/blink-wine-process-20261005/ios'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    host=ROOT/'Reports/local/blink-wine-process-20261005/host/integration.json'
    tested=json.loads(host.read_text())
    if tested.get('passed') is not True or tested.get('backend')!='blink':raise RuntimeError('Passing Blink process tests required')
    for name,digest in tested['sourceSha256'].items():
        if sha(ROOT/name)!=digest:raise RuntimeError('Host-qualified source changed: '+name)
    core=ROOT/'ThirdParty/downloads/blink-interpreter'
    build=ROOT/'ThirdParty/build/blink-interpreter-ios'
    archive=build/'libblink-nojit.a'
    core_manifest=json.loads((ROOT/'Reports/local/interpreter-cpu-20261005/ios/build-manifest.json').read_text())
    if sha(archive)!=core_manifest['blinkArchiveSha256'] or '\n#define DISABLE_JIT\n' not in (build/'config.h').read_text():
        raise RuntimeError('Matching previously built interpreter-only ARM core required')
    if subprocess.check_output(['git','-C',str(core),'rev-parse','HEAD'],text=True).strip()!=tested['blinkRevision']:
        raise RuntimeError('Changed upstream source revision')
    OUT.mkdir(parents=True,exist_ok=True)
    app=OUT/'RuntimeDeviceProbe.app';app.mkdir(exist_ok=True)
    profile=ROOT/'Reports/local/jit-free-shaders-20261005/ios-current/RuntimeDeviceProbe.app/embedded.mobileprovision'
    signing=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(profile)]))
    if signing['Entitlements'].get('application-identifier')!='5D24ZUVL72.local.RuntimeDeviceProbe':
        raise RuntimeError('Separate probe profile required')
    public_ids=subprocess.check_output(['security','find-identity','-v','-p','codesigning'],text=True)
    matches={hashlib.sha1(cert).hexdigest().upper() for cert in signing['DeveloperCertificates']}
    identity=next((s for s in re.findall(r'\b[0-9A-F]{40}\b',public_ids) if s in matches),None)
    if not identity:raise RuntimeError('Matching probe certificate unavailable')
    sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    env=dict(os.environ,CLANG_MODULE_CACHE_PATH=str(OUT/'module-cache'))
    sources=[ROOT/name for name in tested['sourceSha256'] if name.endswith('.c') and
             name!='Tests/BlinkAdapterBoundaryTests.c']
    sources.append(ROOT/'RuntimeDeviceProbe/ExecutionProbe.c')
    ui=ROOT/'Tests/WineFreshProcessProbeApp.swift'
    text=ui.read_text().replace('"Original Wine normal process initialization test"',
        '"Blink CPU with original Wine; Windows test programs only"')
    text=text.replace('"scope":"PHYSICAL IPHONE TEST",',
        '"scope":"PHYSICAL IPHONE TEST","cpuBackend":"Blink experimental",\n'+
        '                    "fullWindowsIntegrationQualified":false,"standaloneGta60SecondsQualified":false,')
    swift=OUT/'BlinkWineProcessProbeApp.swift';swift.write_text(text)
    objects=[]
    with (OUT/'build.log').open('w') as log:
        def run(cmd):subprocess.run(list(map(str,cmd)),check=True,stdout=log,stderr=subprocess.STDOUT,env=env)
        for source in sources:
            obj=OUT/(source.stem+'.o')
            args=['-Dmain=pc_wine_fresh_probe'] if source.name=='JitFreeWineFreshProcessProbe.c' else []
            if source.name=='BlinkUnicornAdapter.c':args+=['-iquote',str(build),'-iquote',str(core)]
            run(['xcrun','clang','-target','arm64-apple-ios17.0','-isysroot',sdk,'-std=c11','-Wall','-Wextra','-Werror','-O3',
                '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'Tests'),
                '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                *args,'-c',source,'-o',obj]);objects.append(obj)
        run(['xcrun','swiftc','-target','arm64-apple-ios17.0','-sdk',sdk,'-O','-parse-as-library',
            '-Xcc','-I'+str(ROOT/'RuntimeDeviceProbe'),'-import-objc-header',ROOT/'Tests/JitFreeWineFreshProbeBridge.h',
            swift,*objects,archive,'-framework','UIKit','-framework','CoreGraphics',
            '-Xlinker','-syslibroot','-Xlinker',sdk,'-o',app/'RuntimeDeviceProbe'])
        folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-fresh'
        shutil.copytree(folder,app/folder.name,dirs_exist_ok=True)
        for name,digest in tested['originalDllAndFixtureSha256'].items():
            if sha(app/folder.name/name)!=digest:raise RuntimeError('Changed original fixture: '+name)
        nls=app/'nls';nls.mkdir(exist_ok=True)
        for name in ('locale.nls','sortdefault.nls','l_intl.nls','c_1252.nls','c_437.nls','c_20127.nls','normnfc.nls'):
            shutil.copyfile(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'/name,nls/name)
        shutil.copyfile(profile,app/'embedded.mobileprovision')
        (app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'local.RuntimeDeviceProbe',
            'CFBundleExecutable':'RuntimeDeviceProbe','CFBundleName':'Blink Windows Test','CFBundleDisplayName':'Blink Windows Test',
            'CFBundlePackageType':'APPL','CFBundleVersion':'1','CFBundleShortVersionString':'0.1','MinimumOSVersion':'17.0',
            'UIDeviceFamily':[1],'LSRequiresIPhoneOS':True,'UIRequiredDeviceCapabilities':['arm64'],
            'UIFileSharingEnabled':True,'LSSupportsOpeningDocumentsInPlace':True,'UILaunchScreen':{},
            'UISupportedInterfaceOrientations':['UIInterfaceOrientationPortrait','UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight']}))
        entitlements=OUT/'Entitlements.plist';entitlements.write_bytes(plistlib.dumps(signing['Entitlements']))
        run(['codesign','--force','--sign',identity,'--entitlements',entitlements,app])
        run(['codesign','--verify','--strict',app])
    manifest={'scope':'SEPARATE BLINK ORIGINAL WINE PROCESS PROBE',
        'cpuBackend':'Blink experimental','jitEnabled':False,'blinkRevision':tested['blinkRevision'],
        'hostReportSha256':sha(host),'hostQualifiedSourceSha256':tested['sourceSha256'],
        'armCoreSha256':sha(archive),'armConfigSha256':sha(build/'config.h'),
        'executableSha256':sha(app/'RuntimeDeviceProbe'),'fixtureSha256':tested['originalDllAndFixtureSha256'],
        'nlsSha256':{p.name:sha(p) for p in sorted((app/'nls').glob('*.nls'))},
        'buildOnlySourceSha256':{name:sha(ROOT/name) for name in
            ('RuntimeDeviceProbe/ExecutionProbe.c','Tests/JitFreeWineFreshProbeBridge.h')},
        'generatedSwiftSha256':sha(swift),'originalSwiftSha256':sha(ui),
        'gtaVTested':False,'standaloneGta60SecondsQualified':False,'fullWindowsIntegrationQualified':False,
        'installedOnDevice':False}
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Separate Blink/Wine process probe signed: '+str(app))

if __name__=='__main__':main()
