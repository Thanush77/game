#!/usr/bin/env python3
"""Sign a separate Blink/original-Wine real Metal compute-pipeline probe.

Requires genuine host pipeline/lifetime qualification. Does not install,
launch, change the gameplay app, request JIT or prepare an executable pool.
"""
import argparse
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jit-free-compute-20261005'
OUT=BASE/'ios'
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--d3d-diagnostic',action='store_true',help='Original complete AMD64 DXMT device diagnostic; never a rendering/GTA qualification.')
    parser.add_argument('--output',type=Path,help='Save a distinct signed build without replacing prior evidence.')
    parser.add_argument('--host-report',type=Path,default=BASE/'host-compute-result.json',help='Matching sanitized original-wrapper Metal qualification.')
    args=parser.parse_args()
    if args.d3d_diagnostic: OUT=BASE/'ios-d3d'
    if args.output: OUT=args.output.resolve()
    host_path=args.host_report.resolve()
    host=json.loads(host_path.read_text())
    if host.get('passed') is not True or host.get('cpuBackend')!='blink' or host.get('jitEnabled') is not False:
        raise RuntimeError('Passing real-Metal Blink host workload required')
    cases=host.get('cases',[])
    if len(cases)!=3 or any(c.get('passed') is not True or c.get('computeChecks')!=511 or
        c.get('computePipelinesCreated')!=1 or c.get('nativeReferences')!=0 for c in cases):
        raise RuntimeError('All original-wrapper pipeline/lifetime cases must pass')
    for name,digest in host['sourceSHA256'].items():
        if sha(ROOT/name)!=digest: raise RuntimeError('Host source changed: '+name)
    fixture=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-d3d' if args.d3d_diagnostic else BASE/'fixtures/ios'
    expected=json.loads((fixture/'expected.json').read_text())
    if not args.d3d_diagnostic and (expected.get('computePipelineFixture') is not True or expected.get('metalPlatform')!='ios'):
        raise RuntimeError('Original-wrapper iOS Metal fixture required')
    fixture_hashes=expected['sha256'] if args.d3d_diagnostic else expected['binaries']
    for name,digest in fixture_hashes.items():
        if sha(fixture/name)!=digest: raise RuntimeError('Fixture changed: '+name)
    if args.d3d_diagnostic:
        if expected.get('diagnosticOnly') is not True or sha(ROOT/'Tests/Fixtures/JitFreeWineD3DProcess.c')!=expected['sourceSHA256']:
            raise RuntimeError('Original D3D diagnostic source required')
    else:
        for name,digest in expected['sourceSHA256'].items():
            if sha(ROOT/name)!=digest: raise RuntimeError('Fixture source changed: '+name)
    build=ROOT/'ThirdParty/build/blink-interpreter-ios'
    archive=build/'libblink-nojit.a'
    core=ROOT/'ThirdParty/downloads/blink-interpreter'
    audit=json.loads((ROOT/'Reports/local/interpreter-cpu-20261005/ios/build-manifest.json').read_text())
    if sha(archive)!=audit['blinkArchiveSha256'] or '\n#define DISABLE_JIT\n' not in (build/'config.h').read_text():
        raise RuntimeError('Matching interpreter-only ARM core required')
    if subprocess.check_output(['git','-C',str(core),'rev-parse','HEAD'],text=True).strip()!='f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580':
        raise RuntimeError('Pinned original Blink revision required')
    native=json.loads((ROOT/'Reports/wine-ios-native-link.json').read_text())
    native_inputs=[ROOT/name for name in native['appLinkInputs']]
    if native['status']!='LINKED_NOT_EXECUTED' or not native['strictLinkPassed'] or native['missingSymbols'] or sha(native_inputs[0])!=native['combinedSHA256']:
        raise RuntimeError('Complete original native DXMT provider required')
    profile=ROOT/'Reports/local/jit-free-shaders-20261005/ios-current/RuntimeDeviceProbe.app/embedded.mobileprovision'
    signing=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(profile)],stderr=subprocess.DEVNULL))
    expiration=signing['ExpirationDate'].replace(tzinfo=timezone.utc)
    if expiration<=datetime.now(timezone.utc) or signing['Entitlements'].get('application-identifier')!='5D24ZUVL72.local.RuntimeDeviceProbe':
        raise RuntimeError('Valid separate probe profile required')
    ids=subprocess.check_output(['security','find-identity','-v','-p','codesigning'],text=True)
    certs={hashlib.sha1(p).hexdigest().upper() for p in signing['DeveloperCertificates']}
    identity=next((p for p in re.findall(r'\b[0-9A-F]{40}\b',ids) if p in certs),None)
    if not identity: raise RuntimeError('Matching separate probe certificate required')
    OUT.mkdir(parents=True,exist_ok=True);app=OUT/'RuntimeDeviceProbe.app';app.mkdir(exist_ok=True)
    sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    environment=dict(os.environ,CLANG_MODULE_CACHE_PATH=str(OUT/'module-cache'))
    sources=[ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeModuleBridge.c','JitFreeMetalBridge.c',
        'JitFreeGuestMemory.c','JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c',
        'JitFreeWineBridge.c','JitFreeWineClockProvider.c','ExecutionProbe.c','JitFreeMetalProvider.m')]
    sources.append(ROOT/'Tests/BlinkUnicornAdapter.c')
    if args.d3d_diagnostic: sources.append(ROOT/'Tests/JitFreeWineD3DProcessProbe.c')
    core_sources=[] if args.d3d_diagnostic else sorted((ROOT/'PCGameRuntime/Core').rglob('*.swift'))
    swift_sources=[ROOT/'Tests/D3DProcessProbeApp.swift'] if args.d3d_diagnostic else [ROOT/'PCGameRuntime/App'/name for name in
        ('JitFreeWineModuleCheck.swift','JitFreeWineProcessContext.swift','JitFreeWineMetalCheck.swift')]+[ROOT/'Tests/ComputePipelineProbeApp.swift']
    header=OUT/'compute-bridge.h'
    header.write_text('#define PC_JIT_FREE_BRIDGE 1\n#include "ExecutionProbe.h"\n'+
                     ('int pc_d3d_probe(int,char **);\n' if args.d3d_diagnostic else ''))
    objects=[]
    with (OUT/'build.log').open('w') as log:
        def run(command): subprocess.run(list(map(str,command)),check=True,cwd=ROOT,env=environment,stdout=log,stderr=subprocess.STDOUT)
        for source in sources:
            obj=OUT/(source.stem+'.o');extra=[]
            if source.suffix=='.m': extra+=['-fobjc-arc']
            if source.name=='BlinkUnicornAdapter.c': extra+=['-iquote',str(build),'-iquote',str(core)]
            if args.d3d_diagnostic and source.name=='JitFreeModuleBridge.c': extra+=['-DPC_JF_NT_TRACE=1']
            if args.d3d_diagnostic and source.name=='JitFreeMetalBridge.c': extra+=['-DPC_JF_METAL_DIAGNOSTIC_TRACE=1']
            if source.name=='JitFreeWineD3DProcessProbe.c': extra+=['-Dmain=pc_d3d_probe','-DPC_JF_METAL_TEST_PROVIDER=pc_jf_metal_ios_provider','-DPC_JF_METAL_TRACE_FILE=1','-DPC_JF_NT_TRACE_FILE=1']
            run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-Wall','-Wextra','-Werror','-O3',
                '-DPC_JIT_FREE_BRIDGE=1','-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'Tests'),
                '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                *extra,'-c',source,'-o',obj]);objects.append(obj)
        module_dir=OUT/'Modules';module_dir.mkdir(exist_ok=True)
        core_object=OUT/'RuntimeCore.o'
        core_objects=[]
        if core_sources:
            run(['xcrun','swiftc','-target','arm64-apple-ios18.0','-sdk',sdk,'-O','-whole-module-optimization',
                '-parse-as-library','-emit-module','-emit-module-path',module_dir/'RuntimeCore.swiftmodule',
                '-emit-object','-module-name','RuntimeCore',*core_sources,'-o',core_object])
            core_objects=[core_object]
        run(['xcrun','swiftc','-target','arm64-apple-ios18.0','-sdk',sdk,'-O','-parse-as-library','-D','PC_JIT_FREE_BRIDGE',
            '-Xcc','-DPC_JIT_FREE_BRIDGE=1','-Xcc','-I'+str(ROOT/'RuntimeDeviceProbe'),'-I',module_dir,
            '-import-objc-header',header,*swift_sources,*objects,*core_objects,archive,*native_inputs,*native['appLinkFlags'],
            '-Xlinker','-syslibroot','-Xlinker',sdk,'-o',app/'RuntimeDeviceProbe'])
        shutil.copytree(fixture,app/('jit-free-wine-d3d' if args.d3d_diagnostic else 'jit-free-wine-compute'),dirs_exist_ok=True)
        nls=app/'nls';nls.mkdir(exist_ok=True)
        for name in ('locale.nls','sortdefault.nls','l_intl.nls','c_1252.nls','c_437.nls','c_20127.nls','normnfc.nls'):
            shutil.copy2(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'/name,nls/name)
        shutil.copy2(profile,app/'embedded.mobileprovision')
        (app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'local.RuntimeDeviceProbe','CFBundleExecutable':'RuntimeDeviceProbe',
            'CFBundleName':'Direct3D Diagnostic' if args.d3d_diagnostic else 'Blink Metal Test',
            'CFBundleDisplayName':'Direct3D Diagnostic' if args.d3d_diagnostic else 'Blink Metal Test','CFBundlePackageType':'APPL',
            'CFBundleVersion':'1','CFBundleShortVersionString':'0.1','MinimumOSVersion':'18.0','UIDeviceFamily':[1],
            'LSRequiresIPhoneOS':True,'UIRequiredDeviceCapabilities':['arm64'],'UIFileSharingEnabled':True,
            'LSSupportsOpeningDocumentsInPlace':True,'UILaunchScreen':{},
            'UISupportedInterfaceOrientations':['UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight']}))
        entitlements=OUT/'Entitlements.plist';entitlements.write_bytes(plistlib.dumps(signing['Entitlements']))
        run(['codesign','--force','--sign',identity,'--entitlements',entitlements,app])
        run(['codesign','--verify','--strict',app])
    tracked=(sources+core_sources+swift_sources+list((ROOT/'RuntimeDeviceProbe').glob('JitFree*.h'))+
        list((ROOT/'RuntimeDeviceProbe').glob('JitFree*Kernel.inc'))+[ROOT/'RuntimeDeviceProbe/ExecutionProbe.h',ROOT/'Tests/BlinkFloat80.h'])
    manifest={'status':'SIGNED_SEPARATE_D3D_DIAGNOSTIC_NOT_INSTALLED' if args.d3d_diagnostic else 'SIGNED_SEPARATE_COMPUTE_PROBE_NOT_INSTALLED',
        'scope':'Original AMD64 Wine/DXMT full device diagnostic; no rendered pixels' if args.d3d_diagnostic else 'Original Windows wrappers to signed iOS Metal compute pipeline',
        'cpuBackend':'Blink experimental','jitEnabled':False,'gtaVTested':False,'gpuDispatchTested':False,
        'fullWindowsIntegrationQualified':False,'standaloneGta60SecondsQualified':False,'offlineDisconnectedTested':False,
        'executableSha256':sha(app/'RuntimeDeviceProbe'),'hostReportSha256':sha(host_path),
        'fixtureSha256':fixture_hashes,'metalLibrarySha256':expected.get('metalLibrarySHA256'),
        'd3dDiagnosticOnly':args.d3d_diagnostic,
        'depthStencilFactoryEnabled':args.d3d_diagnostic,
        'renderPipelineFactoryEnabled':args.d3d_diagnostic,
        'armCoreSha256':sha(archive),'armConfigSha256':sha(build/'config.h'),
        'sourceSha256':{str(p.relative_to(ROOT)):sha(p) for p in tracked},
        'nativeInputSha256':{str(p.relative_to(ROOT)):sha(p) for p in native_inputs},
        'nlsSha256':{p.name:sha(p) for p in sorted((app/'nls').glob('*.nls'))}}
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Signed separate Blink/original-Wine '+('D3D diagnostic' if args.d3d_diagnostic else 'compute-pipeline probe')+': '+str(app))


if __name__=='__main__': main()
