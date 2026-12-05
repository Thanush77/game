#!/usr/bin/env python3
"""Package the host-qualified normal Wine process test for the iPhone."""
import argparse,hashlib,json,os,plistlib,re,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--host-dir',type=Path,default=ROOT/'Reports/local/wine-fresh-20261005/tls-owner')
parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/wine-fresh-20261005/ios')
modes=parser.add_mutually_exclusive_group()
modes.add_argument('--render',action='store_true',help='Package original Wine normal-loader GPU clear, not Direct3D or GTA.')
modes.add_argument('--window',action='store_true',help='Package original USER lifecycle only; no displayed window, GDI or GTA.')
args=parser.parse_args();report_name='window-result.json' if args.window else 'result.json'
report=json.loads((args.host_dir/report_name).read_text())
digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
if report.get('passed') is not True:raise RuntimeError('Passing normal loader host report required')
if args.window:
    folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-window'
    expected=json.loads((folder/'expected.json').read_text())
    qualified=report.get('originalDllSHA256',{})
    if qualified!=expected['sha256'] or any(digest(folder/name)!=sha for name,sha in qualified.items()):
        raise RuntimeError('Window workload differs from host qualification')
    fields={('checks' if k=='WindowProcessChecks' else k):v for k,v in expected['success'].items()
            if k.startswith('WindowProcess') or k=='returnValue'}
    if report.get('executable')!='window-main.exe' or any(report.get(k)!=v for k,v in fields.items()) or \
       report.get('windowDisplayPresented') is not False or report.get('outstandingUserWindows')!=0 or \
       report.get('outstandingUserClasses')!=0 or not report.get('userCallbacksCompleted') or not report.get('userCallbackMaxDepth'):
        raise RuntimeError('Original USER lifecycle/callback/cleanup qualification required')
    for k in ('CallbackKernel.inc','Win32Kernel.inc','Win32KernelTypes.h'):
        if 'RuntimeDeviceProbe/JitFree'+k not in report.get('sourceSHA256',{}):
            raise RuntimeError('Missing included kernel provenance: '+k)
if args.render:
    if report.get('executable')!='render-main.exe' or report.get('renderedPixelsVerified') is not True or \
       report.get('lastCommandStatus')!=4 or report.get('checks')!=255 or report.get('returnValue')!=0 or \
       report.get('metalReferencesAfterCleanup')!=0 or report.get('metalCleanupFailures')!=0:
        raise RuntimeError('Genuine completed original Wine render-clear host qualification required')
    qualified=report.get('originalDllSHA256',{})
    folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-render'
    staged=json.loads((folder/'expected.json').read_text()).get('sha256',{})
    if len(qualified)!=7 or staged!=qualified or any(digest(folder/name)!=sha for name,sha in qualified.items()):
        raise RuntimeError('Render fixture/DLLs differ from the qualified host workload')
for name,sha in report['sourceSHA256'].items():
    if digest(ROOT/name)!=sha:raise RuntimeError('Host source changed: '+name)
engine=ROOT/'ThirdParty/build/unicorn-tci-current-ios'
audit=json.loads((ROOT/'Reports/unicorn-tci-ios-build.json').read_text())
if digest(engine/'libunicorn.a')!=audit['archiveSHA256'] or '#define CONFIG_TCG_INTERPRETER 1' not in (engine/'config-host.h').read_text():
    raise RuntimeError('Reviewed interpreter-only archive required')
profile=ROOT/'Reports/local/jit-free-metal-20261004/ios-queue/RuntimeDeviceProbe.app/embedded.mobileprovision'
profile_data=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(profile)],stderr=subprocess.DEVNULL))
entitlements=profile_data['Entitlements']
if entitlements.get('application-identifier')!='5D24ZUVL72.local.RuntimeDeviceProbe':raise RuntimeError('Separate probe profile required')
identities=subprocess.check_output(['security','find-identity','-v','-p','codesigning'],text=True)
certificate_hashes={hashlib.sha1(item).hexdigest().upper() for item in profile_data['DeveloperCertificates']}
identity=next((sha for sha in re.findall(r'\b[0-9A-F]{40}\b',identities) if sha in certificate_hashes),None)
if not identity:raise RuntimeError('Matching probe signing identity unavailable')
out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
app=out/'RuntimeDeviceProbe.app';app.mkdir(exist_ok=True)
sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
environment=dict(os.environ,SDKROOT=sdk,CLANG_MODULE_CACHE_PATH=str(out/'module-cache'));objects=[]
native_inputs=[];frameworks=['-framework','UIKit','-framework','CoreGraphics'];swift_extra=[]
if args.window:swift_extra=['-D','PC_JF_WINDOW_PROBE']
if args.render:
    native=json.loads((ROOT/'Reports/wine-ios-native-link.json').read_text())
    if native['status']!='LINKED_NOT_EXECUTED' or not native['strictLinkPassed'] or native['missingSymbols']:
        raise RuntimeError('Original native DXMT link must remain complete')
    native_inputs=[ROOT/path for path in native['appLinkInputs']]
    if digest(native_inputs[0])!=native['combinedSHA256']:raise RuntimeError('Original signed-provider object changed')
    frameworks=native['appLinkFlags'];swift_extra=['-D','PC_JF_RENDER_PROBE']
with (out/'build.log').open('w') as log:
    def run(command):subprocess.run(list(map(str,command)),cwd=ROOT,env=environment,stdout=log,stderr=subprocess.STDOUT,check=True)
    sources=[ROOT/name for name in report['sourceSHA256'] if name.endswith('.c') and '/Fixtures/' not in name]
    if args.render:
        # Original native Wine clock exports live in the combined object.
        sources=[s for s in sources if s.name!='JitFreeNativeClock.c']
        sources.append(ROOT/'RuntimeDeviceProbe/JitFreeMetalProvider.m')
    sources.append(ROOT/'RuntimeDeviceProbe/ExecutionProbe.c')
    for source in sources:
        obj=out/(source.stem+'.o');extra=['-Dmain=pc_wine_fresh_probe'] if source.name=='JitFreeWineFreshProcessProbe.c' else []
        if args.render:extra += ['-DPC_JF_METAL_PROBE=1','-DPC_JF_METAL_TEST_PROVIDER=pc_jf_metal_ios_provider']
        if source.suffix=='.m':extra += ['-fobjc-arc']
        run(['xcrun','clang','-target','arm64-apple-ios18.0' if args.render else 'arm64-apple-ios17.0','-isysroot',sdk,'-std=c11','-Wall','-Wextra','-Werror','-O2',
            '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
            *extra,'-c',source,'-o',obj]);objects.append(obj)
    run(['xcrun','swiftc','-target','arm64-apple-ios18.0' if args.render else 'arm64-apple-ios17.0','-sdk',sdk,'-O','-parse-as-library',*swift_extra,
        '-Xcc','-I'+str(ROOT/'RuntimeDeviceProbe'),'-import-objc-header',ROOT/'Tests/JitFreeWineFreshProbeBridge.h',
        ROOT/'Tests/WineFreshProcessProbeApp.swift',*objects,engine/'libunicorn.a',*native_inputs,*frameworks,
        '-Xlinker','-syslibroot','-Xlinker',sdk,'-o',app/'RuntimeDeviceProbe'])
    fixture='jit-free-wine-window' if args.window else 'jit-free-wine-render' if args.render else 'jit-free-wine-fresh'
    shutil.copytree(ROOT/'PCGameRuntime/Fixtures'/fixture,app/fixture,dirs_exist_ok=True)
    if (args.render or args.window) and any(digest(app/fixture/name)!=sha for name,sha in qualified.items()):
        raise RuntimeError('Staged fixture differs from the qualified workload')
    nls=app/'nls';nls.mkdir(exist_ok=True)
    for name in ('locale.nls','sortdefault.nls','l_intl.nls','c_1252.nls','c_437.nls','c_20127.nls','normnfc.nls'):
        shutil.copy2(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'/name,nls/name)
    shutil.copy2(profile,app/'embedded.mobileprovision')
    (app/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier='local.RuntimeDeviceProbe',CFBundleExecutable='RuntimeDeviceProbe',
        CFBundleName='Wine Process Test',CFBundleDisplayName='Wine Process Test',CFBundlePackageType='APPL',CFBundleVersion='1',
        CFBundleShortVersionString='0.1',MinimumOSVersion='18.0' if args.render else '17.0',UIDeviceFamily=[1],LSRequiresIPhoneOS=True,
        UIRequiredDeviceCapabilities=['arm64'],UIFileSharingEnabled=True,LSSupportsOpeningDocumentsInPlace=True,UILaunchScreen={},
        UISupportedInterfaceOrientations=['UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight'])))
    permitted=('application-identifier','com.apple.developer.team-identifier','keychain-access-groups','get-task-allow')
    signing=out/'signing.entitlements';signing.write_bytes(plistlib.dumps({k:entitlements[k] for k in permitted if k in entitlements}))
    run(['codesign','--force','--sign',identity,'--entitlements',signing,app]);run(['codesign','--verify','--deep','--strict',app])
(out/'build.json').write_text(json.dumps(dict(status='SIGNED_PROBE_NOT_INSTALLED',bundleID='local.RuntimeDeviceProbe',
    executableSHA256=digest(app/'RuntimeDeviceProbe'),TCIArchiveSHA256=digest(engine/'libunicorn.a'),sourceSHA256=report['sourceSHA256'],
    debuggerPreparationRequested=False,hostExecutableAllocationRequested=False,mainGameplayAppUpdated=False,gtaVTested=False,
    qualifiedHostReport=str(args.host_dir/report_name)),indent=2)+'\n')
manifest=json.loads((out/'build.json').read_text())
manifest.update(renderClearOnly=args.render,headlessWindowLifecycleOnly=args.window,windowDisplayPresented=False,physicalIPhoneTested=False,
    actualCompilationSHA256={str(p.relative_to(ROOT)):digest(p) for p in sources+
        [ROOT/'Tests/WineFreshProcessProbeApp.swift',ROOT/'Tests/JitFreeWineFreshProbeBridge.h',Path(__file__)]},
    nativeInputSHA256={str(p.relative_to(ROOT)):digest(p) for p in native_inputs})
(out/'build.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Signed original Wine normal-process test; physical test pending.')
