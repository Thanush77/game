#!/usr/bin/env python3
"""Qualify the bounded x64-to-Wasm backend on authored code in public WKWebView.

Builds only the independent native oracle and an isolated Mac WebKit harness.
Does not edit/replace the gameplay app or perform game/device/JIT operations.
"""
import argparse
import datetime
import hashlib
import json
import os
import plistlib
from pathlib import Path
import shutil
import subprocess
from stage_webkit_windows_fixture import stage, SOURCES as WINDOWS_SOURCES

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path('PCGameRuntime/WebKitGuestEngine/X64Wasm.js')
TEST = Path('Tests/WebKitX64WasmTests.js')
ORACLE = Path('Tests/WebKitX64NativeOracle.c')
LOADER_ORACLE = Path('Tests/WebKitLoaderNativeOracle.inc')
STARTUP_ORACLE = Path('Tests/WebKitStartupNativeOracle.inc')
ATOMIC_ORACLE = Path('Tests/WebKitAtomicNativeOracle.inc')
HARNESS = Path('Tests/WebKitX64WasmProbe.swift')
HOST_SERVICE = Path('Tests/WebKitX64HostService.swift')
WINDOWS = Path('PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js')
PROCESS = Path('PCGameRuntime/WebKitGuestEngine/WindowsProcess.js')
LOADER = Path('PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js')
USER = Path('PCGameRuntime/WebKitGuestEngine/WindowsUser.js')
USER_TEST = Path('Tests/WebKitWindowsUserTests.js')
USER_THREAD_TEST = Path('Tests/WebKitUserThreadLifecycleTests.js')
D3D_DEVICE_TEST = Path('Tests/WebKitD3DDeviceTests.js')
FILE_ATTRIBUTE_TEST = Path('Tests/WebKitFileAttributeTests.js')
APISET_LOOKUP_TEST = Path('Tests/WebKitApiSetModuleLookupTests.js')
LARGE_IMAGE_TEST = Path('Tests/WebKitLargeImageAdmissionTests.js')
LARGE_IMAGE_CONTROLS = Path('Scripts/test_webkit_large_image_controls.py')
MODULE_ADMISSION_TEST = Path('Tests/WebKitModuleAdmissionTests.js')
IMAGE_ROUNDING_TEST = Path('Tests/WebKitImageRoundingTests.js')
SCALAR_TEST = Path('Tests/WebKitScalarFloatTests.js')
SCALAR_ORACLE = Path('Tests/WebKitScalarFloatNativeOracle.c')
THREADS = Path('PCGameRuntime/WebKitGuestEngine/WindowsThreads.js')
IMPORTS = Path('Tests/WebKitX64ClockImports.h')
FILE_HOST = Path('PCGameRuntime/WebKitGuestEngine/NTFileHost.swift')
FILE_TEST = Path('Tests/WebKitNTFileHostTests.swift')
METAL = Path('PCGameRuntime/WebKitGuestEngine/WindowsMetal.js')
METAL_STARTUP = Path('PCGameRuntime/WebKitGuestEngine/WineMetalStartup.js')
METAL_CLEAR = Path('PCGameRuntime/WebKitGuestEngine/WineMetalClear.js')
METAL_TEST = Path('Tests/WebKitWineMetalTests.js')
METAL_BUFFER_TEST = Path('Tests/WebKitMetalBufferHostTests.js')
METAL_HOST = Path('PCGameRuntime/WebKitGuestEngine/MetalHost.m')
METAL_HEADER = Path('PCGameRuntime/WebKitGuestEngine/MetalHost.h')
METAL_BRIDGE = Path('RuntimeDeviceProbe/JitFreeMetalBridge.c')
METAL_PROVIDER = Path('Tests/WebKitMetalPublicProvider.m')
METAL_TOOL = Path('Tests/WebKitMetalHostTool.m')
RENDER_SOURCES=[Path(n) for n in ['PCGameRuntime/WebKitGuestEngine/WindowsRenderCommands.js','PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.c','PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.h','Tests/WebKitMetalCommands.inc','Tests/WebKitRenderSnapshotTests.c','Tests/WebKitRenderSnapshotTests.js','ThirdParty/downloads/madeira/research/dxmt/src/winemetal/winemetal.h']]
SHADERS = Path('PCGameRuntime/WebKitGuestEngine/WindowsShaders.js')
SHADER_SOURCES = [Path(n) for n in ['RuntimeDeviceProbe/JitFreeShaderBridge.c','RuntimeDeviceProbe/JitFreeShaderBridge.h','PCGameRuntime/WebKitGuestEngine/WebKitShaderSnapshots.c','PCGameRuntime/WebKitGuestEngine/WebKitShaderSnapshots.h','PCGameRuntime/WebKitGuestEngine/ShaderHost.m','PCGameRuntime/WebKitGuestEngine/ShaderHost.h','PCGameRuntime/WebKitGuestEngine/ShaderNativeProvider.c','Tests/WebKitShaderHostTool.m','Tests/WebKitShaderHostTests.js','Tests/JitFreeShaderBridgeTests.c','Tests/WebKitShaderSnapshotTests.c']]

METAL_BOUNDARY_TESTS = [Path('Tests')/name for name in
    ['JitFreeMetalAutoreleaseTests.c','JitFreeMetalComputeTests.c','JitFreeMetalRenderPipelineTests.c',
     'JitFreeMetalSamplerTests.c','JitFreeMetalDepthStencilTests.c','JitFreeMetalResourceTests.c',
     'JitFreeMetalCompilerHintTests.c','JitFreeMetalEncoderLabelTests.c','JitFreeMetalBufferTextureTests.c','JitFreeMetalRenderTests.c','JitFreeMetalBlitTests.c','JitFreeMetalLogTests.c','JitFreeMetalWritebackTests.c']]


def clone_resource(source, destination):
    """Copy immutable evidence without duplicating APFS storage blocks."""
    source, destination = Path(source), Path(destination)
    result = subprocess.run(['/bin/cp', '-cp', str(source), str(destination)], capture_output=True)
    if result.returncode:
        with source.open('rb') as reader, destination.open('wb') as writer:
            shutil.copyfileobj(reader, writer)
    if hashlib.sha256(source.read_bytes()).digest() != hashlib.sha256(destination.read_bytes()).digest():
        raise RuntimeError('Qualification resource copy mismatch: '+str(source))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'Reports/local/webkit-translator-20261010/qualified')
    parser.add_argument('--module-cache', type=Path, help='Reuse the macOS SDK cache between isolated qualifications.')
    parser.add_argument('--reuse-cpu-defects',type=Path,
        help='Reuse checked injected-defect evidence only for byte-identical CPU/Windows/test sources; Metal defects always rerun.')
    parser.add_argument('--reuse-native-oracles',type=Path,help='Reuse existing reference tools only with byte-identical oracle source/include hashes; execute them afresh.')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache=args.module_cache.resolve() if args.module_cache else out/'ModuleCache'
    sources = [ENGINE, WINDOWS, PROCESS, LOADER, USER, USER_TEST, USER_THREAD_TEST, D3D_DEVICE_TEST, FILE_ATTRIBUTE_TEST, APISET_LOOKUP_TEST, LARGE_IMAGE_TEST, LARGE_IMAGE_CONTROLS, MODULE_ADMISSION_TEST, IMAGE_ROUNDING_TEST, SCALAR_TEST, SCALAR_ORACLE, THREADS, METAL, METAL_STARTUP, METAL_CLEAR, METAL_TEST, METAL_HOST, METAL_HEADER,
        SHADERS, *SHADER_SOURCES, *RENDER_SOURCES, METAL_BRIDGE, Path('RuntimeDeviceProbe/JitFreeMetalBridge.h'), METAL_PROVIDER, METAL_TOOL, METAL_BUFFER_TEST,
        *METAL_BOUNDARY_TESTS,Path('Tests/JitFreeMetalPresentationTests.c'),Path('Tests/JitFreeMetalSurfaceTests.c'),
        Path('RuntimeDeviceProbe/JitFreeMetalSurfaceProvider.h'),
        TEST, ORACLE, LOADER_ORACLE, STARTUP_ORACLE, ATOMIC_ORACLE, HARNESS, HOST_SERVICE, IMPORTS, FILE_HOST, FILE_TEST,
        *WINDOWS_SOURCES,Path('Scripts/test_webkit_metal_render_controls.py'),Path('Scripts/test_webkit_copied_buffer_controls.py'),
        *[Path('RuntimeDeviceProbe')/name for name in ['JitFreeMetalSurfaces.inc','JitFreeMetalPresentation.inc','JitFreeMetalRender.inc','JitFreeMetalBlit.inc','JitFreeMetalWritebacks.inc']],
        Path(__file__).resolve().relative_to(ROOT)]
    hashes = {str(p): hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in sources}
    report = dict(status='STARTED', startedUTC=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  sources=hashes, physicalIPhoneTested=False, gtaVTested=False,
                  windowsIntegrated=False, gameplayAppChanged=False, nativeExecutableAllocation=False)
    prior=None;prior_dir=None
    if args.reuse_cpu_defects:
        prior_path=args.reuse_cpu_defects.resolve();prior_dir=prior_path.parent
        prior=json.loads(prior_path.read_text())
        if prior.get('status')!='HOST_QUALIFIED':
            # A later harness/graphics failure does not invalidate independently
            # completed CPU controls. Only existing controls with matching
            # source, exact mutation, group, vectors and failures may be reused;
            # missing controls are executed in this new qualification.
            if prior.get('status')!='FAILED' or not prior.get('error') or \
                prior.get('node',{}).get('passed') is not True or not prior.get('negativeControls') or \
                not all(c.get('detected') is True for c in prior['negativeControls']):
                raise RuntimeError('Passing original CPU defect evidence required')
        for path in [ENGINE,WINDOWS,PROCESS,LOADER,USER,USER_TEST,D3D_DEVICE_TEST,FILE_ATTRIBUTE_TEST,APISET_LOOKUP_TEST,LARGE_IMAGE_TEST,MODULE_ADMISSION_TEST,IMAGE_ROUNDING_TEST,SCALAR_TEST,SCALAR_ORACLE,THREADS,TEST,ORACLE,LOADER_ORACLE,STARTUP_ORACLE,ATOMIC_ORACLE,*WINDOWS_SOURCES]:
            if prior['sources'].get(str(path))!=hashes[str(path)]:raise RuntimeError('CPU defect reuse source changed: '+str(path))
        original_metal=prior_dir/'metal.js'
        if not original_metal.is_file():
            # An early control-harness failure may precede resource packaging.
            # This independently executed arithmetic control copied Metal
            # unchanged; its hash must still match the frozen source closure.
            original_metal=prior_dir/'negative-controls'/'wrong-carry'/METAL
        if hashlib.sha256(original_metal.read_bytes()).hexdigest()!=prior['sources'][str(METAL)]:
            raise RuntimeError('Original CPU defect Metal dependency changed')
        report['cpuDefectEvidenceReuse']={'validation':str(prior_path),
            'validationSHA256':hashlib.sha256(prior_path.read_bytes()).hexdigest(),
            'scope':'Unchanged CPU/Windows injected defects only. Current Node/WebKit suites, native oracles and all Metal paths rerun.'}
    def save():
        (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    def device_properties(result):
        actual=result.get('integration',{}).get('deviceMetadata',{});expected=result.get('nativeMetalStats',{}).get('deviceEvidence',{})
        if not expected or any(actual.get(k)!=expected.get(k) for k in ['registryID','workingSet','bc','unified','families','samples','osVersion']):
            raise RuntimeError('Original Windows device properties differ from independent public Metal readback')
    def run(argv, log, timeout=120):
        if Path(argv[0])==out/'webkit-probe':
            # LaunchServices registration is required for reliable AppKit
            # activation; a raw CLI executable can be visible but occluded.
            bundle=out/'WebKitQualification.app';contents=bundle/'Contents';binary=contents/'MacOS/webkit-probe'
            binary.parent.mkdir(parents=True,exist_ok=True);clone_resource(out/'webkit-probe',binary)
            (contents/'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable':'webkit-probe',
                'CFBundleIdentifier':'local.WebKitRuntimeQualification','CFBundleName':'Windows runtime verification',
                'CFBundlePackageType':'APPL','CFBundleVersion':'1','NSPrincipalClass':'NSApplication'}))
            stdout=out/(log+'.stdout');stderr=out/(log+'.stderr')
            result=subprocess.run(['/usr/bin/open','-W','-n','--stdout',str(stdout),'--stderr',str(stderr),
                '-a',str(bundle),'--args',*[str(x) for x in argv[1:]]],capture_output=True,text=True,timeout=timeout)
            (out/log).write_text(result.stdout+result.stderr+(stdout.read_text() if stdout.exists() else '')+(stderr.read_text() if stderr.exists() else ''))
        else:
            result = subprocess.run([str(x) for x in argv], capture_output=True, text=True, timeout=timeout)
            (out/log).write_text(result.stdout+result.stderr)
        result.check_returncode()
        return result
    def qualify(path):
        result = json.loads(path.read_text())
        if result.get('selectedGroup') is not None or result.get('passed') is not True or result.get('nativeReferenceCases') != 2688 or \
           result.get('nativeSIMDReferenceCases') != 6912 or result.get('nativeByteTestReferenceCases') != 128 or result.get('nativeByteUnaryReferenceCases') != 1024 or result.get('abiVersion') != 3 or \
           result.get('nativeStartupReferenceCases') != 4736 or result.get('nativeStartupSIMDReferenceCases') != 576 or result.get('nativeWideReferenceCases') != 512 or result.get('nativeAtomicPairReferenceCases')!=2048 or result.get('nativeHighSignReferenceCases')!=384 or \
           result.get('nativeLoaderReferenceCases') != 2400 or result.get('checks', 0) < 100700 or len(result.get('groups', [])) != 28 or result.get('failures') != [] or \
           result.get('windowsComponent', {}).get('passed') is not True or result.get('windowsFiles', {}).get('passed') is not True or \
           result.get('windowsMemory', {}).get('passed') is not True or result.get('virtualMemory', {}).get('passed') is not True or \
           result.get('windowsProcess', {}).get('passed') is not True or result.get('windowsTLS', {}).get('passed') is not True or \
           result.get('windowsIdentity', {}).get('passed') is not True or result.get('windowsHeap', {}).get('passed') is not True or \
           result.get('loaderInstructions', {}).get('passed') is not True or result.get('windowsNls', {}).get('passed') is not True or \
           result.get('windowsThreads', {}).get('passed') is not True or result.get('windowsWin32Threads', {}).get('passed') is not True or \
           any(result.get(key,{}).get('passed') is not True for key in ['startupCPU','largeMappings','windowsStartup','delayImportMetadata','metalTransfers']):
            raise RuntimeError(f'{path.name} failed qualification')
        if result['windowsProcess'].get('apiSets',{}).get('originalContracts')!=672 or \
            result['windowsProcess'].get('preloadedWine',{}).get('attachCount')!=1 or \
            result['windowsProcess']['preloadedWine'].get('originalForwardedExport') is not True or \
            result['windowsProcess']['preloadedWine'].get('originalThreadCalloutFlags') is not True or \
            result['windowsProcess'].get('virtualUser',{}).get('checks')!=230 or \
            result['windowsProcess']['virtualUser'].get('originalCalls')!=90 or \
            result['windowsProcess'].get('originalUserStartup',{}).get('originalDLLAttach') is not True or \
            result['windowsProcess']['originalUserStartup'].get('registrations')!=1 or \
            result['windowsProcess']['originalUserStartup'].get('adapterLifecycle') is not True or \
            result['windowsProcess']['originalUserStartup'].get('adapterAllocations')!=38 or \
            result['windowsProcess']['originalUserStartup'].get('adapterCloses')!=38 or \
            result['startupCPU'].get('scalar',{}).get('passed') is not True or \
            result['startupCPU']['scalar'].get('nativeCases')!=14336 or \
            result['startupCPU']['scalar'].get('nativeWordShuffleCases')!=512 or \
            result['startupCPU']['scalar'].get('nativeByteMaskCases')!=1024 or \
            result['startupCPU']['scalar'].get('nativePackedPromotionCases')!=512 or \
            result['startupCPU']['scalar'].get('packedPromotionExecutions')!=1536 or \
            result['startupCPU']['scalar'].get('nativePackedViewportCases')!=1536 or \
            result['startupCPU']['scalar'].get('packedViewportExecuted')!=2154 or \
            result['startupCPU']['scalar'].get('packedViewportRejected')!=2454 or \
            result['startupCPU']['scalar'].get('nativePartialMoveCases')!=640 or result['startupCPU']['scalar'].get('nativePackedUnpackCases')!=256 or \
            result['startupCPU'].get('nativeAtomicPairCases')!=2048 or result['startupCPU'].get('atomicUnsharedSingleExecutor') is not True:
            raise RuntimeError(f'{path.name} did not execute original preloaded Wine loader/namespace')
        threads=result['windowsWin32Threads'];metal=result['metalTransfers']
        attributes=result['windowsFiles'].get('attributes',{})
        lookup=result['windowsProcess'].get('canonicalModuleLookup',{})
        admission=result['windowsProcess'].get('largeImageAdmission',{})
        for key,count in [('moduleAdmission',6312),('roundedImageAdmission',61)]:
            component=result['windowsProcess'].get(key,{})
            if component.get('passed') is not True or component.get('checks')!=count or component.get('failures')!=[] or \
                component.get('guestCPUExecuted') is not False or component.get('gpuExecuted') is not False:
                raise RuntimeError(f'{path.name} did not exercise expanded bounded Windows image/module admission: '+key)
        if admission.get('passed') is not True or admission.get('checks')!=80 or \
            len(admission.get('groups',[]))!=6 or admission.get('failures')!=[] or \
            admission.get('defaultMaximumImageBytes')!=16777216 or admission.get('largestExplicitMaximumImageBytes')!=268435456 or \
            any(admission.get(k) is not False for k in ['nativeExecutableAllocation','guestCPUExecuted','graphicsIntegrated','physicalIPhoneTested','gtaVTested','fpsMeasured']):
            raise RuntimeError(f'{path.name} did not execute bounded larger PE admission/backing')
        if any(lookup.get(k)!=v for k,v in {'passed':True,'checks':24,'originalCalls':18,'canonicalLookup':True,
            'baseline':False,'fileRequests':[],'originalNTDLL':True,'originalKernel32':True,
            'originalLoaderRecords':True,'nativeFilesystemWork':False,'graphicsQualified':False,'gtaVTested':False}.items()):
            raise RuntimeError(f'{path.name} did not execute original canonical API-set module lookup')
        if any(attributes.get(k)!=v for k,v in {'passed':True,'checks':87,'originalCalls':74,
            'hostRequests':76,'argumentCount':2,'stackInput':False,'outputBytes':40,
            'originalNTDLL':True,'writeOnlyOutput':True,'atomicFailures':True,'simulatedMetadataHost':True,
            'graphicsQualified':False,'gtaVTested':False}.items()) or len(attributes.get('routes',[]))!=2 or \
            attributes.get('nativeRequests')!=(66 if result['windowsFiles'].get('nativeFileAdapter') else 0) or \
            attributes.get('nativeFileAdapter')!=result['windowsFiles'].get('nativeFileAdapter',False):
            raise RuntimeError(f'{path.name} did not exercise original two-argument file metadata boundary')
        if threads.get('maximumBackedThreadStack')!=0x100000 or threads.get('guardPageStackGrowth') is not False or \
            threads.get('addressWaitAlerts') is not True or threads.get('threadDescriptions') is not True or \
            metal.get('cooperativeListenerLifecycle') is not True or metal.get('nativeEventNotifications') is not False:
            raise RuntimeError(f'{path.name} did not exercise bounded graphics worker services')
        devices=result['windowsProcess'].get('d3dDevices',{})
        if devices.get('passed') is not True or devices.get('checks')!=341 or devices.get('originalCalls')!=154 or \
            devices.get('descriptorBytes')!=64 or devices.get('outputOffset')!=12 or devices.get('outputBytes')!=4 or \
            len(devices.get('routes',[]))!=2 or any(devices.get(k) is not True for k in
                ['fullDWORDHandles','independentAdapterLifetime','writeOnlyOutput','ignoredFlags','atomicFailures']) or \
            any(devices.get(k) is not False for k in ['nativeGPUResources','graphicsQualified','gtaVTested']):
            raise RuntimeError(f'{path.name} did not exercise owned original Wine D3DKMT device handles')
        return result
    save()
    try:
        report['windowsFixtures'] = stage(out)
        if args.reuse_native_oracles:
            evidence=args.reuse_native_oracles.resolve();reference=json.loads(evidence.read_text())
            if reference.get('status')!='HOST_QUALIFIED':raise RuntimeError('Qualified native oracle source provenance required')
            for source in [ORACLE,LOADER_ORACLE,STARTUP_ORACLE,ATOMIC_ORACLE,SCALAR_ORACLE]:
                if reference['sources'].get(str(source))!=hashes[str(source)]:raise RuntimeError('Native oracle source changed: '+str(source))
            report['nativeOracleReuse']={'validation':str(evidence),'validationSHA256':hashlib.sha256(evidence.read_bytes()).hexdigest(),
                'scope':'Unchanged authored native CPU reference tools only; binaries hashed/copied and executed afresh, vectors independently checked below.', 'tools':{}}
            for name in ['native-oracle','scalar-float-oracle']:
                source=evidence.parent/name;clone_resource(source,out/name)
                report['nativeOracleReuse']['tools'][name]=hashlib.sha256(source.read_bytes()).hexdigest()
        else:
            run(['xcrun', 'clang', '-O2', '-mno-red-zone', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', ROOT/ORACLE, '-o', out/'native-oracle'], 'native-build.log')
        native = run([out/'native-oracle'], 'native-execution.log')
        # The oracle must emit exactly the requested independent vectors.
        vectors = json.loads(native.stdout)
        if vectors.get('caseCount') != 2688 or len(vectors.get('cases', [])) != 2688 or \
           vectors.get('simdCaseCount') != 6912 or len(vectors.get('simdCases', [])) != 6912 or \
           vectors.get('byteTestCaseCount') != 128 or len(vectors.get('byteTestCases', [])) != 128 or \
           vectors.get('loaderCaseCount') != 2400 or len(vectors.get('loaderCases', [])) != 2400 or \
           any(vectors.get(count)!=n or len(vectors.get(values,[]))!=n for count,values,n in [
               ('startupCaseCount','startupCases',4736),('startupSIMDCaseCount','startupSIMDCases',576),('wideCaseCount','wideCases',512),('atomicPairCaseCount','atomicPairCases',2048),('highSignCaseCount','highSignCases',384)]) or native.stderr:
            raise RuntimeError('Native reference or sanitizer validation failed')
        (out/'native-vectors.json').write_text(json.dumps(vectors)+'\n')
        if not args.reuse_native_oracles:
            run(['xcrun','clang','-arch','x86_64','-O2','-Wall','-Wextra','-Werror',ROOT/SCALAR_ORACLE,'-o',out/'scalar-float-oracle'],'scalar-float-native-build.log')
        scalar_native=run([out/'scalar-float-oracle'],'scalar-float-native-execution.log')
        scalar_vectors=json.loads(scalar_native.stdout)
        if scalar_vectors.get('caseCount')!=14336 or len(scalar_vectors.get('wordShuffleCases',[]))!=512 or len(scalar_vectors.get('packedPromotionCases',[]))!=512 or len(scalar_vectors.get('packedViewportCases',[]))!=1536 or len(scalar_vectors.get('partialMoveCases',[]))!=640 or len(scalar_vectors.get('packedUnpackCases',[]))!=256:
            raise RuntimeError('Incomplete original native scalar CPU reference')
        (out/'scalar-float-reference.json').write_text(scalar_native.stdout)
        report['windowsFixtures']['fixtures']['scalar-float-reference.json']=hashlib.sha256(scalar_native.stdout.encode()).hexdigest()
        result = run(['node', ROOT/TEST, out/'native-vectors.json', out], 'node-execution.log',timeout=300)
        (out/'node-result.json').write_text(result.stdout)
        report['node'] = qualify(out/'node-result.json')
        run(['python3',ROOT/LARGE_IMAGE_CONTROLS,'--output',out/'large-image-controls'],
            'large-image-controls.log',timeout=120)
        report['largeImageNegativeControls']=json.loads((out/'large-image-controls'/'large-image-negative-controls.json').read_text())
        if report['largeImageNegativeControls'].get('passed') is not True or \
            len(report['largeImageNegativeControls'].get('controls',[]))!=3 or \
            not all(c.get('detected') is True for c in report['largeImageNegativeControls']['controls']):
            raise RuntimeError('Large image admission injected-defect matrix failed')
        lifecycle = run(['node', ROOT/USER_THREAD_TEST], 'user-thread-lifecycle.log')
        report['userThreadLifecycle'] = json.loads(lifecycle.stdout)
        if report['userThreadLifecycle'].get('passed') is not True or \
            report['userThreadLifecycle'].get('checks') != 438 or \
            report['userThreadLifecycle'].get('originalCalls') != 142 or \
            report['userThreadLifecycle'].get('originalAttempts') != 210 or \
            report['userThreadLifecycle'].get('routes') != ['syscall', 'wine-nt'] or \
            any(report['userThreadLifecycle'].get(k) is not True for k in
                ['atomicFailures', 'callerOwnedClientDataPreserved', 'processOwnershipPreserved']) or \
            report['userThreadLifecycle'].get('threadLifecycleOnly') is not True or \
            report['userThreadLifecycle'].get('threadWindowsOrQueues') is not False or \
            report['userThreadLifecycle'].get('graphicsQualified') is not False or \
            report['userThreadLifecycle'].get('gtaVTested') is not False:
            raise RuntimeError('Original Wine USER thread lifecycle regression failed')
        # Negative controls must make the unchanged native-reference tests fail.
        controls = {
            'ignored-bit-mutation': ('if(d.bitMutation) {', 'if(false && d.bitMutation) {'),
            'wrong-carry': ('e.get(4).get(2).op(0x54)', 'e.get(4).get(2).op(0x56)'),
            'truncated-address': ('e.get(0).get(7).op(0x54)', 'e.get(0).op(0xa7, 0xad).get(7).op(0x54)'),
            'stale-code': ('exit(STATUS.INVALIDATED); e.end();', 'e.end();'),
            'wrong-simd-lanes': ('0xfc: 0x6e', '0xfc: 0x71'),
            'unmasked-unsigned-dword-product': ('i%8<4?255:0','255'),
            'wrong-packed-promotion-lane': ('[[A,0],[B,1]]','[[A,0],[A,1]]'),
            'wrong-packed-truncate-sign': ('e.get(M1).i64(0x80000000n).op(0x56,0xad).set(M2);e.i64(0).get(M1).op(0x7d).set(R);',
                'e.get(M1).i64(0x80000000n).op(0x56,0xad).set(M2);e.get(M1).set(R);'),
            'early-packed-sticky-flags': ('const pendingFlag=flag=>e.get(VA).get(VA).simd(0x1b,0).i32(flag).op(0x72).simd(0x1c,0).set(VA);',
                'const pendingFlag=flag=>floatFlag(flag);'),
            'wrong-partial-vector-source-lane': ('sourceLane:store?(high?1:0):register?(high?0:1):0','sourceLane:0'),
            'wrong-thread-segment': ('d.segment === 0x64 ? ABI.fsBase : ABI.gsBase',
                                     'd.segment === 0x64 ? ABI.fsBase : ABI.fsBase'),
            'wrong-host-request-id': ('reply.id !== request.id', 'false'),
            'wrong-indirect-target': ('read(d.src, d, A);\n                    if (d.kind',
                                      'e.i64(0).set(A);\n                    if (d.kind'),
            'wrong-partial-capacity': ('expected.partial ? range.bytes.length > expected.size',
                                       'expected.partial ? false && range.bytes.length > expected.size'),
            'wrong-file-stack-offset': ('wineGate === null ? 40 : 48', 'wineGate === null ? 32 : 40'),
            'wrong-file-attribute-output': ('write(a[1],40,true);', 'write(a[1],32,true);'),
            'dirty-recycled-backing': ('m.linear, m.size).fill(0)', 'm.linear, m.size).fill(0xa5)'),
            'ignored-vm-protection': ('protectRange(base,Number(end-base),protections.get(protection))',
                                     'protectRange(base,Number(end-base),READ|WRITE)'),
            'truncated-scheduler-window': ('{allowTruncatedTail:true}', '{allowTruncatedTail:false}'),
            'ignored-image-relocations': ('copy.view.setBigUint64(target,value,true)', 'copy.view.setBigUint64(target,this.u64(target),true)'),
            'skipped-tls-initialization': ('await this.callbacks(record,1);', '/* omitted TLS callbacks */'),
            'wrong-dll-attach-reason': ('this.dllMain(record,1)', 'this.dllMain(record,0)'),
            'wrong-tls-detach-order': ('await this.callbacks(record,0);await this.dllMain(record,0);',
                                      'await this.dllMain(record,0);await this.callbacks(record,0);'),
            'wrong-call-stack-arguments': ('frame.set(W.wordBytes(args[i]),40+(i-4)*8)', 'frame.set(W.wordBytes(args[i]),32+(i-4)*8)'),
            'missing-process-heap': ('ENV+0x30n,W.wordBytes(heap)', 'ENV+0x30n,W.wordBytes(0n)'),
            'wide-word-store': ('mem(0x3b)', 'mem(0x37)'),
            'wrong-partial-register': ('~mask).op(0x83).get(local)', '0n).op(0x83).get(local)'),
            'wrong-byte-unary-width': ("kind:m.field?'dec':'inc',width:8,dst:byteReg(m.m)", "kind:m.field?'dec':'inc',width:32,dst:byteReg(m.m)"),
            'wrong-packed-unpack-half': ('first=second===0x15?8:0', 'first=0'),
            'skipped-nls-reset': ("await this.procedure(this.resolve('ntdll.dll','RtlResetRtlTranslations'),[info]);", '/* missing NLS reset */'),
            'missing-peb-case-table': ('...W.wordBytes(cases)]', '...W.wordBytes(0n)]'),
            'writable-nls-tables': ('permissions:READ,bytes,owner:this', 'permissions:READ|WRITE,bytes,owner:this'),
            'ignored-nls-code-page': ('word(1)!==id', 'false'),
            'ignored-thread-context': ('this.memory.restoreContext(thread.context);this.switches++', 'this.switches++'),
            'wrong-thread-tls-copy': ('tls.set(r.tls.template,r.tls.offset)', 'tls.set(this.memory.read(0x74000000n+BigInt(r.tls.offset),r.tls.template.length),r.tls.offset)'),
            'missing-auto-reset': ('o.signaled=false', 'o.signaled=true'),
            'partial-wait-all': ('wait.objects.every(ready)', 'wait.objects.some(ready)'),
            'skipped-executable-thread-tls': ('records.push(this.process.modules.get(this.process.main));', '/* omitted executable thread callbacks */'),
            'missing-thread-client-id': ('...W.wordBytes(thread.id)]', '...W.wordBytes(0n)]'),
            'wrong-thread-teb-output': ("output.kind==='teb'?thread.teb:output.value", "output.kind==='teb'?0n:output.value"),
            'ignored-secondary-thread-output': ('this.distinctOutputs(outputs,inputs);return outputs;', 'return outputs;'),
            'missing-thread-activation-stack': ('v.setBigUint64(0x2c8,base+0x4000n,true)', 'v.setBigUint64(0x2c8,0n,true)'),
            'wrong-live-thread-status': ('exited?Number(t.exitCode):0x103', 'exited?Number(t.exitCode):0'),
            'wrong-not-result': ('e.get(A).i64(-1).op(0x85);normalize(d.width)', 'e.get(A).i64(-1).op(0x84);normalize(d.width)'),
            'missing-adc-carry': ('e.get(F).i32(1).op(0x71,0xad,opcode)', 'e.i64(0).op(opcode)'),
            'wrong-movq-high-lane': ('i64(0).simd(0x1e,1).set(XMM(d.dst.reg))','i64(-1).simd(0x1e,1).set(XMM(d.dst.reg))'),
            'truncated-wide-division': ('e.i64(64).set(M0);e.block(\'wide-division\',true)', 'e.i64(63).set(M0);e.block(\'wide-division\',true)'),
            'undersized-mapping-table': ('MAX_MAPS = 1024', 'MAX_MAPS = 64'),
            'ignored-rotate-write-preflight': ('preflightWrite(d.dst,d);\n                    e.get(A).set(R)', '/* omitted rotate output preflight */\n                    e.get(A).set(R)'),
            'wrong-registry-disposition': ('wordBytes(exists?2n:1n)', 'wordBytes(1n)'),
            'ignored-delayed-ordinal': ('if(value&0x7fffffffffff0000n)', 'if(false && (value&0x7fffffffffff0000n))'),
            'wrong-metal-output-offset': ('[4,[8,0,8]]', '[4,[8,1,8]]'),
            'missing-interior-region-cache': ('for(const address of region.entryPoints)', 'for(const address of region.entryPoints.slice(0,1))'),
            'stale-interior-region-alias': ('for(const [entry,cached] of this.cache)if(cached===region)this.cache.delete(entry);', 'this.cache.delete(key);'),
            'missing-api-set-map': ('if(this.apiSet)u64(env,0x68,API_SET);','/* omitted namespace publication */'),
            'overlapping-loader-record-arena': ('(this.maximumModules>8?0x10000:0x5000)','0x5000'),
            'wrong-core-attached-state': ('record===this.ntdll?0x80000:0','record.name===p.main?0x80000:0'),
            'ignored-canonical-module-path': ('this.modulePaths.get(record.name)||', ''),
            'unvalidated-user-callback': ('cell(memory,callback,1,E.EXEC)', 'cell(memory,callback,1,E.READ)'),
            'repeat-user-startup': ('if(!own.session){own.session=session;own.initializations++;}', 'own.session=session;own.initializations++;'),
            'wrong-user-dpi-query': ('?own.display.dpi:0', '?96:0'),
            'wrong-user-module-identity': ('a[1]===this.userBase?', 'a[1]===this.userBase+1n?'),
            'missing-procedure-cache': ('runner.cache=this.procedureCache;', '/* omitted procedure reuse */'),
            'wrong-scalar-conversion-exponent': ('i64(bias-1)', 'i64(bias)'),
            'missing-scalar-conversion-precision': ('i32(0x20).op(0x72).mem(0x36,ABI.mxcsr)', 'i32(0).op(0x72).mem(0x36,ABI.mxcsr)'),
            'wrong-byte-sign-mask': ('src:m.m,simd:0x64', 'src:m.m,simd:0xa4'),
            'wrong-word-shuffle-half': ('(high?4:0)+((imm', '(high?0:4)+((imm'),
            'ignored-original-thread-callout-flags': ('this.process.wineLoader?this.process.wineLoader.threadModules(reason)', 'false?this.process.wineLoader.threadModules(reason)'),
            'wrong-atomic-pair-comparison': ('get(M1).op(0x51,0x71).set(PC)', 'get(M1).op(0x51,0x72).set(PC)'),
            'missing-atomic-pair-write-preflight': ('i32(d.width/8).i32(READ|WRITE).call(1)', 'i32(d.width/8).i32(READ).call(1)'),
            'wrong-atomic-pair-preserved-flags': ('e.get(F).i32(~0x40).op(0x71).get(PC)', 'e.get(F).i32(~0x8d5).op(0x71).get(PC)'),
            'wrong-adapter-output-width': ('const handle=0x50440000+nextAdapter,bytes=new Uint8Array(4);', 'const handle=0x50440000+nextAdapter,bytes=new Uint8Array(8);'),
            'missing-adapter-output-preflight': ('cell(this.memory,args[0]+8n,4,E.WRITE);', 'cell(this.memory,args[0]+8n,4,E.READ);'),
            'accepted-retired-adapter-handle': ('if(!own.adapters.has(handle))result=W.NT.INVALID_PARAMETER;', 'if(false)result=W.NT.INVALID_PARAMETER;'),
            'device-output-preflight': ('cell(this.memory,args[0]+12n,4,E.WRITE);', ''),
            'device-adapter-ownership': ('if(!own.adapters.has(adapter))result=W.NT.INVALID_PARAMETER;', 'if(false)result=W.NT.INVALID_PARAMETER;'),
            'device-adapter-lifetime': ('own.adapters.delete(handle);own.adapterCloses++;', 'own.adapters.delete(handle);own.devices.clear();own.adapterCloses++;'),
            'device-stale-handle-reuse': ('const handle=0xd3d00000+nextDevice,bytes=new Uint8Array(4);', 'const handle=0xd3d00001,bytes=new Uint8Array(4);'),
            'ignored-requested-stack-size': ('round(Math.max(65536,Number(a[8]),Number(a[9])))', '65536'),
            'wrong-worker-stack-pointer': ('rsp=thread.stack+BigInt(thread.stackBytes)-40n', 'rsp=thread.stack+65536n-40n'),
            'dropped-retained-thread-alert': ('if(!target)return 0xc000000b;\n                target.alerted=true;return 0;', 'if(!target)return 0xc000000b;\n                target.alerted=false;return 0;'),
            'partial-bulk-thread-alert': ('if(!target)return 0xc000000b;targets.push(target);', 'if(!target)return 0xc000000b;target.alerted=true;targets.push(target);'),
            'ignored-thread-name-validation': ('if(length%2 || length>maximum)return NT.INVALID_PARAMETER;', 'if(false)return NT.INVALID_PARAMETER;'),
            'unparked-metal-listener': ("park.state='waiting';return {schedulerAction:'blocked'};", "park.state='ready';return {schedulerAction:'blocked'};"),
            'unwoken-metal-listener': ("{t.wait=null;t.state='ready';}", "{t.wait=null;t.state='waiting';}"),
            'undersized-metal-bulk-channel': ('maximumTransferBytes:16*1024*1024+64', 'maximumTransferBytes:65536'),
            'expanded-default-host-channel': ('maximumTransferBytes=65536', 'maximumTransferBytes=16*1024*1024+64'),
            'rejected-pause-prefix': ('!(prefix===0xf3 && op===0x90 && !rex)', 'true'),
            'undersized-expanded-module-arena': ('0x10000+maximumModules*0x300','0x10000+32*0x300'),
            'uncapped-module-sources': ('if(sourceBytes>maximumSourceBytes)','if(false)'),
            'retained-closed-module-sources': ('this.sources.clear();this.modules.clear();','/* retained closed sources */'),
            'wrong-rounded-image-extent': ('roundImageExtent?round(this.size):this.size','this.size'),
            'wrong-high-sign-extension': ('e.get(REG(0)).i64(64-d.width).op(0x86).i64(63).op(0x87).set(R);', 'e.get(REG(0)).i64(64-d.width).op(0x86).i64(62).op(0x87).set(R);'),
        }
        control_groups = {
            'ignored-bit-mutation': 'native Wine loader instruction semantics and exact memory faults',
            'wrong-carry': 'native arithmetic and flags, exact resume',
            'wrong-byte-unary-width': 'native arithmetic and flags, exact resume',
            'wrong-packed-unpack-half': 'original Wine startup CPU operations against native x64',
            'truncated-address': '64-bit addressing, REX, SIB, RIP and immediate forms',
            'stale-code': 'self modification, unsupported code and unmapped access',
            'wrong-simd-lanes': 'SSE2 integer operations against native x64',
            'unmasked-unsigned-dword-product': 'SSE2 integer operations against native x64',
            'wrong-packed-promotion-lane': 'original Wine startup CPU operations against native x64',
            'wrong-packed-truncate-sign': 'original Wine startup CPU operations against native x64',
            'early-packed-sticky-flags': 'original Wine startup CPU operations against native x64',
            'wrong-partial-vector-source-lane': 'original Wine startup CPU operations against native x64',
            'wrong-thread-segment': 'thread contexts, FS/GS and exact state restoration',
            'wrong-host-request-id': 'async native host boundary, rejection and atomic completion',
            'wrong-indirect-target': 'stack, call/return and pop rsp ordering',
            'wrong-partial-capacity': 'async native host boundary, rejection and atomic completion',
            'wrong-file-stack-offset': 'Windows PE reads real sandbox files through Wine entry points',
            'wrong-file-attribute-output': 'Windows PE reads real sandbox files through Wine entry points',
            'dirty-recycled-backing': 'Windows virtual memory: sparse reservations, page rights and backing reuse',
            'ignored-vm-protection': 'Windows virtual memory: sparse reservations, page rights and backing reuse',
            'truncated-scheduler-window': 'self modification, unsupported code and unmapped access',
            'ignored-image-relocations': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'skipped-tls-initialization': 'relocated static TLS template, zero fill and process callbacks',
            'wrong-dll-attach-reason': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'wrong-tls-detach-order': 'relocated static TLS template, zero fill and process callbacks',
            'wrong-call-stack-arguments': 'unmodified Wine process heap allocation, resize and cleanup',
            'missing-process-heap': 'original Wine identity APIs and atomic process startup failures',
            'wide-word-store': 'native arithmetic and flags, exact resume',
            'wrong-partial-register': 'native Wine loader instruction semantics and exact memory faults',
            'skipped-nls-reset': 'original Wine NLS initialization, Unicode casing and code-page conversion',
            'missing-peb-case-table': 'original Wine NLS initialization, Unicode casing and code-page conversion',
            'writable-nls-tables': 'original Wine NLS initialization, Unicode casing and code-page conversion',
            'ignored-nls-code-page': 'original Wine NLS initialization, Unicode casing and code-page conversion',
            'ignored-thread-context': 'original Wine NT threads, event waits and private CPU/TLS contexts',
            'wrong-thread-tls-copy': 'original Wine NT threads, event waits and private CPU/TLS contexts',
            'missing-auto-reset': 'original Wine NT threads, event waits and private CPU/TLS contexts',
            'partial-wait-all': 'original Wine NT threads, event waits and private CPU/TLS contexts',
            'skipped-executable-thread-tls': 'original Wine NT threads, event waits and private CPU/TLS contexts',
            'missing-thread-client-id': 'original Wine Win32 and RTL thread creation, attributes and query services',
            'wrong-thread-teb-output': 'original Wine Win32 and RTL thread creation, attributes and query services',
            'ignored-secondary-thread-output': 'original Wine Win32 and RTL thread creation, attributes and query services',
            'missing-thread-activation-stack': 'original Wine Win32 and RTL thread creation, attributes and query services',
            'wrong-live-thread-status': 'original Wine Win32 and RTL thread creation, attributes and query services',
            'wrong-not-result': 'native Wine loader instruction semantics and exact memory faults',
            'missing-adc-carry': 'original Wine startup CPU operations against native x64',
            'wrong-movq-high-lane': 'original Wine startup CPU operations against native x64',
            'truncated-wide-division': 'original Wine startup CPU operations against native x64',
            'undersized-mapping-table': 'large sorted mapping table and exact permissions',
            'ignored-rotate-write-preflight': 'original Wine startup CPU operations against native x64',
            'wrong-registry-disposition': 'checked startup identity registry and NLS services',
            'ignored-delayed-ordinal': 'original CRT delayed-import metadata remains bounded and unmodified',
            'wrong-metal-output-offset': 'Metal transfer preflight and atomic copied-data replies',
            'missing-interior-region-cache': 'self modification, unsupported code and unmapped access',
            'stale-interior-region-alias': 'self modification, unsupported code and unmapped access',
            'missing-api-set-map': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'overlapping-loader-record-arena': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'wrong-core-attached-state': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'ignored-canonical-module-path': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'unvalidated-user-callback': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'repeat-user-startup': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'wrong-user-dpi-query': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'wrong-user-module-identity': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'missing-procedure-cache': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'wrong-scalar-conversion-exponent': 'original Wine startup CPU operations against native x64',
            'missing-scalar-conversion-precision': 'original Wine startup CPU operations against native x64',
            'wrong-byte-sign-mask': 'original Wine startup CPU operations against native x64',
            'wrong-word-shuffle-half': 'original Wine startup CPU operations against native x64',
            'ignored-original-thread-callout-flags': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'wrong-atomic-pair-comparison': 'original Wine startup CPU operations against native x64',
            'missing-atomic-pair-write-preflight': 'original Wine startup CPU operations against native x64',
            'wrong-atomic-pair-preserved-flags': 'original Wine startup CPU operations against native x64',
            'wrong-adapter-output-width': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'missing-adapter-output-preflight': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'accepted-retired-adapter-handle': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'device-output-preflight': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'device-adapter-ownership': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'device-adapter-lifetime': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'device-stale-handle-reuse': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'ignored-requested-stack-size': 'original Wine Win32 and RTL thread creation, attributes and query services',
            'wrong-worker-stack-pointer': 'original Wine Win32 and RTL thread creation, attributes and query services',
            'dropped-retained-thread-alert': 'original Wine Win32 and RTL thread creation, attributes and query services',
            'partial-bulk-thread-alert': 'original Wine Win32 and RTL thread creation, attributes and query services',
            'ignored-thread-name-validation': 'original Wine Win32 and RTL thread creation, attributes and query services',
            'unparked-metal-listener': 'Metal transfer preflight and atomic copied-data replies',
            'unwoken-metal-listener': 'Metal transfer preflight and atomic copied-data replies',
            'undersized-metal-bulk-channel': 'Metal transfer preflight and atomic copied-data replies',
            'expanded-default-host-channel': 'Metal transfer preflight and atomic copied-data replies',
            'rejected-pause-prefix': 'native Wine loader instruction semantics and exact memory faults',
            'undersized-expanded-module-arena': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'uncapped-module-sources': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'retained-closed-module-sources': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'wrong-rounded-image-extent': 'PE process dependency linking, relocated DLL initialization and cleanup',
            'wrong-high-sign-extension': 'original Wine startup CPU operations against native x64',
        }
        if controls.keys()!=control_groups.keys():raise RuntimeError('Missing required injected-defect component mapping')
        report['negativeControls'] = []
        for label, (before, after) in controls.items():
            source = USER if label in ['unvalidated-user-callback','repeat-user-startup','wrong-user-dpi-query','wrong-adapter-output-width','missing-adapter-output-preflight','accepted-retired-adapter-handle',
                'device-output-preflight','device-adapter-ownership','device-adapter-lifetime','device-stale-handle-reuse'] else LOADER if label in ['wrong-core-attached-state','ignored-canonical-module-path'] else THREADS if label in ['ignored-original-thread-callout-flags','ignored-thread-context','wrong-thread-tls-copy','missing-auto-reset','partial-wait-all','skipped-executable-thread-tls',
                'missing-thread-client-id','wrong-thread-teb-output','ignored-secondary-thread-output','missing-thread-activation-stack','wrong-live-thread-status',
                'ignored-requested-stack-size','wrong-worker-stack-pointer','dropped-retained-thread-alert','partial-bulk-thread-alert','ignored-thread-name-validation'] else PROCESS if label in ['undersized-expanded-module-arena','uncapped-module-sources','retained-closed-module-sources','skipped-tls-initialization','wrong-dll-attach-reason','wrong-tls-detach-order','wrong-call-stack-arguments','missing-process-heap',
                'skipped-nls-reset','missing-peb-case-table','writable-nls-tables','ignored-nls-code-page','missing-api-set-map','overlapping-loader-record-arena','wrong-user-module-identity','missing-procedure-cache'] else \
                WINDOWS if label in ['wrong-rounded-image-extent','wrong-file-stack-offset','wrong-file-attribute-output', 'ignored-vm-protection', 'truncated-scheduler-window','ignored-image-relocations',
                    'wrong-registry-disposition','ignored-delayed-ordinal','missing-interior-region-cache','stale-interior-region-alias'] else METAL if label in ['wrong-metal-output-offset','unparked-metal-listener','unwoken-metal-listener','undersized-metal-bulk-channel'] else ENGINE
            text = (ROOT/source).read_text()
            if text.count(before) != 1:
                raise RuntimeError(f'Negative control {label} no longer matches one site')
            if prior and source!=METAL and any(c['name']==label for c in prior['negativeControls']):
                previous=next((c for c in prior['negativeControls'] if c['name']==label),None)
                if previous.get('detected') is not True or previous.get('selectedGroup')!=control_groups[label]:raise RuntimeError('Invalid CPU defect evidence: '+label)
                artifact=Path(previous['evidence']).resolve() if previous.get('reused') is True else prior_dir/'negative-controls'/label
                if not artifact.is_relative_to(ROOT/'Reports/local') or artifact.name!=label or artifact.parent.name!='negative-controls':
                    raise RuntimeError('Invalid CPU defect artifact provenance: '+label)
                dependency=original_metal
                if previous.get('reused') is True:
                    origin=artifact.parent.parent
                    origin_report=json.loads((origin/'validation.json').read_text())
                    dependency=origin/'metal.js'
                    if not dependency.is_file():dependency=origin/'negative-controls'/'wrong-carry'/METAL
                    if hashlib.sha256(dependency.read_bytes()).hexdigest()!=origin_report['sources'][str(METAL)]:
                        raise RuntimeError('Original reused CPU defect Metal dependency changed: '+label)
                for path in [ENGINE,WINDOWS,PROCESS,LOADER,USER,USER_TEST,D3D_DEVICE_TEST,FILE_ATTRIBUTE_TEST,APISET_LOOKUP_TEST,LARGE_IMAGE_TEST,MODULE_ADMISSION_TEST,IMAGE_ROUNDING_TEST,SCALAR_TEST,SCALAR_ORACLE,THREADS,TEST,METAL]:
                    expected=(ROOT/path).read_text() if path!=METAL else dependency.read_text()
                    if path==source:expected=expected.replace(before,after)
                    if (artifact/path).read_text()!=expected:raise RuntimeError('CPU defect artifact changed: '+label+' '+str(path))
                failed=json.loads((artifact/'result.json').read_text())
                if failed.get('passed') is not False or failed.get('failures')!=previous['failures'] or not failed['failures'] or \
                    json.loads((prior_dir/'native-vectors.json').read_text())!=vectors or \
                    json.loads((prior_dir/'scalar-float-reference.json').read_text())!=scalar_vectors:
                    raise RuntimeError('CPU defect result/vector evidence changed: '+label)
                report['negativeControls'].append({**previous,'reused':True,'evidence':str(artifact)})
                continue
            target = out/'negative-controls'/label
            (target/ENGINE).parent.mkdir(parents=True, exist_ok=True)
            (target/TEST).parent.mkdir(parents=True, exist_ok=True)
            clone_resource(ROOT/ENGINE, target/ENGINE)
            clone_resource(ROOT/TEST, target/TEST)
            clone_resource(ROOT/WINDOWS, target/WINDOWS)
            clone_resource(ROOT/PROCESS, target/PROCESS)
            clone_resource(ROOT/LOADER, target/LOADER)
            clone_resource(ROOT/USER, target/USER)
            clone_resource(ROOT/USER_TEST, target/USER_TEST)
            clone_resource(ROOT/D3D_DEVICE_TEST, target/D3D_DEVICE_TEST)
            clone_resource(ROOT/FILE_ATTRIBUTE_TEST, target/FILE_ATTRIBUTE_TEST)
            clone_resource(ROOT/APISET_LOOKUP_TEST, target/APISET_LOOKUP_TEST)
            clone_resource(ROOT/LARGE_IMAGE_TEST, target/LARGE_IMAGE_TEST)
            clone_resource(ROOT/MODULE_ADMISSION_TEST,target/MODULE_ADMISSION_TEST)
            clone_resource(ROOT/IMAGE_ROUNDING_TEST,target/IMAGE_ROUNDING_TEST)
            clone_resource(ROOT/SCALAR_TEST, target/SCALAR_TEST)
            clone_resource(ROOT/SCALAR_ORACLE, target/SCALAR_ORACLE)
            clone_resource(ROOT/THREADS, target/THREADS)
            clone_resource(ROOT/METAL, target/METAL)
            (target/source).write_text(text.replace(before, after))
            result = subprocess.run(['node', str(target/TEST), str(out/'native-vectors.json'), str(out)],
                                    capture_output=True, text=True, timeout=150 if label=='wrong-user-module-identity' else 60,env={**os.environ,'PC_TEST_GROUP':control_groups[label]})
            (target/'result.json').write_text(result.stdout)
            (target/'stderr.log').write_text(result.stderr)
            failed = json.loads(result.stdout)
            if result.returncode != 1 or failed.get('passed') is not False or not failed.get('failures') or \
                failed.get('selectedGroup')!=control_groups[label] or not any(f.get('group')==control_groups[label] for f in failed['failures']):
                raise RuntimeError(f'Negative control {label} did not detect the defect')
            report['negativeControls'].append(dict(name=label, detected=True, selectedGroup=control_groups[label], failures=failed['failures']))
        run(['xcrun', 'swiftc', '-parse-as-library', '-O', '-sanitize=address', '-module-cache-path', cache,
             ROOT/FILE_HOST, ROOT/FILE_TEST, '-o', out/'native-file-tests'], 'native-file-build.log')
        native_files = run([out/'native-file-tests'], 'native-file-execution.log')
        report['nativeFiles'] = json.loads(native_files.stdout)
        if report['nativeFiles'].get('passed') is not True or report['nativeFiles'].get('checks') != 582 or \
           report['nativeFiles'].get('liveHandles') != 0 or native_files.stderr:
            raise RuntimeError('Native file capability/position/lifecycle validation failed')
        shader_objects=[]
        for source in [Path('RuntimeDeviceProbe/JitFreeShaderBridge.c'),Path('PCGameRuntime/WebKitGuestEngine/WebKitShaderSnapshots.c'),
                       Path('PCGameRuntime/WebKitGuestEngine/ShaderHost.m'),Path('PCGameRuntime/WebKitGuestEngine/ShaderNativeProvider.c')]:
            obj=out/(source.stem+'.o');shader_objects.append(obj)
            run(['xcrun','clang','-std=gnu2x','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-I',ROOT/'RuntimeDeviceProbe','-I',ROOT/'PCGameRuntime/WebKitGuestEngine','-c',ROOT/source,'-o',obj],source.stem+'-build.log')
        run(['xcrun','clang','-std=gnu2x','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
            '-I',ROOT/'RuntimeDeviceProbe','-I',ROOT/'PCGameRuntime/WebKitGuestEngine','-I',ROOT/'Tests',
            '-I',ROOT/'ThirdParty/downloads/madeira/research/dxmt/src/winemetal','-I',ROOT/'ThirdParty/downloads/madeira/research/dxmt/src/airconv',
            ROOT/'Tests/WebKitShaderHostTool.m',*shader_objects,'-framework','Foundation','-o',out/'shader-host'],'shader-host-build.log')
        run(['node',ROOT/'Tests/WebKitShaderHostTests.js',out/'shader-host',out/'native-shader-result.json'],'native-shader-execution.log')
        report['nativeShaderTransport']=json.loads((out/'native-shader-result.json').read_text())
        t=report['nativeShaderTransport']
        if t.get('passed') is not True or t.get('checks')!=121 or t.get('realShaderTranslationTested') is not False or \
            t.get('nativeHostExit')!=0 or t.get('nativeSanitizerOutput') or \
            t.get('nativeCleanup',{}).get('nativeObjects')!=0 or t['nativeCleanup'].get('cleanupStatus')!=0 or \
            t['nativeCleanup'].get('provider')!='instrumented ABI test double':
            raise RuntimeError('Actual copied shader ownership transport failed')
        run(['xcrun','clang','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
             ROOT/'Tests/WebKitRenderSnapshotTests.c',ROOT/'PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.c',
             '-o',out/'render-snapshots-test'],'render-snapshots-build.log')
        snapshot_result=run([out/'render-snapshots-test'],'render-snapshots-result.json')
        report['renderSnapshots']=json.loads(snapshot_result.stdout)
        run(['node',ROOT/'Tests/WebKitRenderSnapshotTests.js',out/'render-snapshots-result.json'],'render-snapshots-js.log')
        metal_objects=[]
        for source in [METAL_HOST,METAL_BRIDGE,METAL_PROVIDER,Path('PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.c')]:
            obj=out/(source.stem+'.o');metal_objects.append(obj)
            run(['xcrun','clang','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',ROOT/'RuntimeDeviceProbe',
                 '-DPC_JF_METAL_GAME_TEXTURES=1','-DPC_JF_METAL_GAME_RENDER=1','-c',ROOT/source,'-o',obj],source.stem+'-build.log')
        report['nativeMetalBoundaries']={}
        for source in METAL_BOUNDARY_TESTS:
            executable=out/source.stem
            run(['xcrun','clang','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                 '-I',ROOT/'RuntimeDeviceProbe','-I',ROOT/'Tests',ROOT/source,
                 *([] if source.name in ['JitFreeMetalBufferTextureTests.c','JitFreeMetalRenderTests.c','JitFreeMetalBlitTests.c','JitFreeMetalLogTests.c','JitFreeMetalWritebackTests.c'] else [out/'JitFreeMetalBridge.o']),'-o',executable],
                 source.stem+'-build.log')
            boundary=run([executable],source.stem+'-execution.log')
            evidence=json.loads(boundary.stdout)
            if evidence.get('passed') is not True or evidence.get('checks',0)<=0 or \
                evidence.get('gtaVTested') is not False or boundary.stderr:
                raise RuntimeError('Native Metal ABI/ownership boundary failed: '+source.stem)
            report['nativeMetalBoundaries'][source.stem]=evidence
        run(['xcrun','clang','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',ROOT/'RuntimeDeviceProbe',
             ROOT/METAL_TOOL,*metal_objects,'-framework','Foundation','-framework','Metal','-o',out/'metal-host'], 'metal-tool-build.log')
        run(['node',ROOT/METAL_BUFFER_TEST,out/'metal-host',out/'native-metal-buffer-result.json'],'native-metal-buffer-execution.log')
        report['nativeMetalBuffers']=json.loads((out/'native-metal-buffer-result.json').read_text())
        buffers=report['nativeMetalBuffers']
        if buffers.get('passed') is not True or buffers.get('checks',0)<65 or buffers.get('gtaVTested') is not False or buffers.get('renderedFrame') is not False or \
            buffers.get('nativeHostExit')!=0 or buffers.get('nativeSanitizerOutput') or \
            buffers.get('nativeFinalStats',{}).get('nativeReferences')!=0 or buffers['nativeFinalStats'].get('cleanupFailures')!=0:
            raise RuntimeError('Actual Metal copied-buffer ownership/coherence failed')
        run(['python3',ROOT/'Scripts/test_webkit_copied_buffer_controls.py','--qualification',out],'buffer-negative-controls.log')
        report['bufferNegativeControls']=json.loads((out/'buffer-negative-controls.json').read_text())
        if len(report['bufferNegativeControls'])!=3 or any(c.get('detected') is not True for c in report['bufferNegativeControls']):
            raise RuntimeError('Missing copied-buffer defect detection')
        run(['node',ROOT/METAL_TEST,out,out/'metal-host',out/'native-metal-result.json'],'native-metal-execution.log')
        report['nativeMetal']=json.loads((out/'native-metal-result.json').read_text())
        if report['nativeMetal'].get('passed') is not True or report['nativeMetal'].get('checks')!=78:
            raise RuntimeError('Original Wine/DXMT native Metal integration failed')
        native_stats=report['nativeMetal'].get('nativeMetalStats',{})
        if report['nativeMetal'].get('nativeHostExit')!=0 or report['nativeMetal'].get('nativeSanitizerOutput') or \
            any(native_stats.get(k)!=0 for k in ['liveHandles','nativeReferences','libraryDataBytes','providerFailures','cleanupFailures',
                'nativeLibraryErrors','nativeComputePipelineErrors','bufferDataBytes','rejectedHandles','rejectedCodes','rejectedPointers']) or \
            any(native_stats.get(k)!=v for k,v in {'libraryCreateCalls':2,'functionCreateCalls':3,'dispatchDataCalls':3,
                'queueCreateCalls':3,'commandBufferCalls':3,'commitCalls':3,'lastCommandBufferStatus':4,
                'poolsCreated':2,'poolsDrained':2,'computePipelineCreateCalls':1,'sharedEventCreateCalls':1,
                'sharedEventValueCalls':2,'signalEventCalls':1,'textureCreateCalls':1,'renderEncoderCalls':1,
                'endEncodingCalls':1,'clearReadbackCalls':1,'clearReadbackFailures':0,
                'samplerCreateCalls':1,'depthStencilCreateCalls':1,'bufferCreateCalls':1,
                'bufferUploadedBytes':65536,'bufferUploadCalls':1,'compilerHintCalls':1}.items()) or \
            report['nativeMetal'].get('integration',{}).get('computePipelineCreated') is not True or \
            report['nativeMetal'].get('integration',{}).get('threadOwnedPools') is not True or \
            report['nativeMetal'].get('integration',{}).get('gpuEventValue')!=7 or \
            report['nativeMetal'].get('integration',{}).get('startupResourceFactories') is not True or \
            report['nativeMetal'].get('integration',{}).get('mutableBufferSynchronization') is not False:
            raise RuntimeError('Original Wine/DXMT native compute/pool/shared-event ownership failed')
        device_properties(report['nativeMetal'])
        run(['python3',ROOT/'Scripts/test_webkit_metal_render_controls.py','--qualification',out],
            'graphics-negative-controls.log',timeout=240)
        report['graphicsNegativeControls']=json.loads((out/'graphics-negative-controls.json').read_text())
        if len(report['graphicsNegativeControls'])!=10 or not all(c.get('detected') is True for c in report['graphicsNegativeControls']):
            raise RuntimeError('Graphics injected-defect matrix failed')
        run(['xcrun', 'clang', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
             '-c', out/'wine-clock.c', '-o', out/'wine-clock.o'], 'wine-clock-build.log')
        resource = subprocess.check_output(['xcrun', 'clang', '--print-resource-dir'], text=True).strip()
        sanitizer = Path(resource)/'lib/darwin/libclang_rt.ubsan_osx_dynamic.dylib'
        run(['xcrun', 'swiftc', '-parse-as-library', '-O', '-sanitize=address', '-module-cache-path', cache,
             '-import-objc-header', ROOT/IMPORTS, ROOT/HARNESS, ROOT/HOST_SERVICE, ROOT/FILE_HOST, out/'wine-clock.o',*metal_objects,*shader_objects,sanitizer,
             '-Xlinker', '-rpath', '-Xlinker', sanitizer.parent,
             '-framework', 'AppKit', '-framework', 'WebKit','-framework','Metal', '-o', out/'webkit-probe'], 'webkit-build.log')
        clone_resource(ROOT/ENGINE, out/'engine.js')
        clone_resource(ROOT/WINDOWS, out/'windows.js')
        clone_resource(ROOT/PROCESS, out/'process.js')
        clone_resource(ROOT/LOADER,out/'loader.js')
        clone_resource(ROOT/USER,out/'user.js');clone_resource(ROOT/USER_TEST,out/'user-tests.js')
        clone_resource(ROOT/D3D_DEVICE_TEST,out/'d3d-device-tests.js');clone_resource(ROOT/FILE_ATTRIBUTE_TEST,out/'file-attribute-tests.js');clone_resource(ROOT/APISET_LOOKUP_TEST,out/'apiset-lookup-tests.js')
        clone_resource(ROOT/LARGE_IMAGE_TEST,out/'large-image-tests.js')
        clone_resource(ROOT/MODULE_ADMISSION_TEST,out/'module-admission-tests.js')
        clone_resource(ROOT/IMAGE_ROUNDING_TEST,out/'image-rounding-tests.js')
        clone_resource(ROOT/SCALAR_TEST,out/'scalar-tests.js')
        clone_resource(ROOT/THREADS, out/'threads.js')
        clone_resource(ROOT/METAL,out/'metal.js')
        clone_resource(ROOT/'PCGameRuntime/WebKitGuestEngine/WindowsRenderCommands.js',out/'commands.js')
        clone_resource(ROOT/TEST, out/'tests.js')
        (out/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>x64 Wasm qualification</title>'
            '<script>const PC_NATIVE_VECTORS='+json.dumps(vectors)+';</script>'
            '<script src="engine.js"></script><script src="windows.js"></script><script src="threads.js"></script><script src="process.js"></script><script src="loader.js"></script><script src="user.js"></script><script src="user-tests.js"></script><script src="d3d-device-tests.js"></script><script src="file-attribute-tests.js"></script><script src="apiset-lookup-tests.js"></script><script src="large-image-tests.js"></script><script src="module-admission-tests.js"></script><script src="image-rounding-tests.js"></script><script src="scalar-tests.js"></script><script src="metal.js"></script><script src="tests.js"></script>')
        run([out/'webkit-probe', out, out/'webkit-result.json'], 'webkit-execution.log',timeout=200)
        first=json.loads((out/'webkit-result.json').read_text())
        if first.get('passed') is False and first.get('error')=='Probe timeout' and \
            first.get('hostApplicationActive') is False and first.get('hostWindowUnoccluded') is False:
            # A suspended WebKit page is a failed observation, not CPU/GPU
            # evidence. Preserve it and rerun the identical frozen executable.
            clone_resource(out/'webkit-result.json',out/'webkit-focus-timeout.json')
            report['webkitFocusRetry']={'originalFailure':str(out/'webkit-focus-timeout.json'),
                'originalFailureSHA256':hashlib.sha256((out/'webkit-focus-timeout.json').read_bytes()).hexdigest(),
                'executableSHA256':hashlib.sha256((out/'webkit-probe').read_bytes()).hexdigest()}
            run([out/'webkit-probe',out,out/'webkit-result.json'],'webkit-focus-retry.log',timeout=200)
            if hashlib.sha256((out/'webkit-probe').read_bytes()).hexdigest()!=report['webkitFocusRetry']['executableSHA256']:
                raise RuntimeError('WebKit executable changed during foreground retry')
        if 'runtime error:' in (out/'webkit-execution.log').read_text() or 'ERROR: AddressSanitizer' in (out/'webkit-execution.log').read_text():
            raise RuntimeError('Native Windows boundary sanitizer failure')
        report['webkit'] = qualify(out/'webkit-result.json')
        if report['webkit'].get('nativeHostBoundaryTested') is not True or \
           report['webkit'].get('nativeHostServiceCalls') != 125 or \
           report['webkit'].get('nativeHostServiceHandled') != 124 or report['webkit'].get('nativeHostServiceRejected') != 1 or \
           report['webkit'].get('ntClockRequests') != 29 or report['webkit'].get('ntCounterCalls') != 15 or \
           report['webkit'].get('ntSystemTimeCalls') != 12 or report['webkit']['windowsComponent'].get('nativeWineClocks') is not True or \
           report['webkit']['windowsMemory'].get('nativeWineClocks') is not True or \
           report['webkit']['windowsFiles'].get('nativeFileAdapter') is not True or report['webkit'].get('ntFileRequests') != 28+report['webkit']['windowsFiles']['attributes']['nativeRequests'] or \
           report['webkit'].get('ntFileOpens') != 4 or report['webkit'].get('ntFileReads') != 12 or report['webkit'].get('ntFileCloses') != 4 or \
           report['webkit'].get('ntFileBytes') != 36 or report['webkit'].get('ntFileLiveHandles') != 0:
            raise RuntimeError('Actual asynchronous native service/rejection path was not qualified')
        graphics=out/'graphics';graphics.mkdir()
        for name in [*report['windowsFixtures']['fixtures'],'engine.js','windows.js','threads.js','process.js','metal.js']:
            clone_resource(out/name,graphics/name)
        clone_resource(ROOT/METAL_CLEAR,graphics/'clear.js');clone_resource(ROOT/METAL_STARTUP,graphics/'startup.js');clone_resource(ROOT/METAL_TEST,graphics/'graphics-tests.js')
        (graphics/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>Wine DXMT integration</title>'
            '<script src="engine.js"></script><script src="windows.js"></script><script src="threads.js"></script><script src="process.js"></script>'
            '<script src="metal.js"></script><script src="clear.js"></script><script src="startup.js"></script><script src="graphics-tests.js"></script>')
        run([out/'webkit-probe',graphics,out/'webkit-metal-result.json'],'webkit-metal-execution.log',timeout=200)
        report['webkitMetal']=json.loads((out/'webkit-metal-result.json').read_text());g=report['webkitMetal'];s=g.get('nativeMetalStats',{})
        if g.get('passed') is not True or g.get('checks')!=72 or g.get('nativeHostServiceRejected')!=36 or \
            g.get('bulkShaderTransfer')!={'bytes':131072,'nativeOwnedStorage':True} or \
            g.get('integration',{}).get('gpuCommandStatus')!=4 or \
            g.get('integration',{}).get('computePipelineCreated') is not True or \
            g.get('integration',{}).get('threadOwnedPools') is not True or g.get('integration',{}).get('gpuEventValue')!=7 or \
            g.get('integration',{}).get('startupResourceFactories') is not True or \
            g.get('integration',{}).get('mutableBufferSynchronization') is not False or \
            s.get('clearEvidence',{})!={'status':0,'width':16,'height':16,'rgbaBytes':1024,'redPixels':256,'nativeReadback':True} or \
            any(s.get(k)!=0 for k in ['liveHandles','nativeReferences','libraryDataBytes','providerFailures','cleanupFailures',
                'nativeLibraryErrors','nativeComputePipelineErrors','bufferDataBytes','rejectedHandles','rejectedCodes','rejectedPointers']) or \
            any(s.get(k)!=v for k,v in {'libraryCreateCalls':2,'functionCreateCalls':3,'dispatchDataCalls':3,
                'queueCreateCalls':3,'commandBufferCalls':3,'commitCalls':3,'lastCommandBufferStatus':4,
                'poolsCreated':2,'poolsDrained':2,'computePipelineCreateCalls':1,'sharedEventCreateCalls':1,
                'sharedEventValueCalls':2,'signalEventCalls':1,
                'textureCreateCalls':1,'renderEncoderCalls':1,'endEncodingCalls':1,'clearReadbackCalls':1,'clearReadbackFailures':0,
                'samplerCreateCalls':1,'depthStencilCreateCalls':1,'bufferCreateCalls':1,
                'bufferUploadedBytes':65536,'bufferUploadCalls':1,'compilerHintCalls':1}.items()) or \
            'runtime error:' in (out/'webkit-metal-execution.log').read_text() or 'ERROR: AddressSanitizer' in (out/'webkit-metal-execution.log').read_text():
            raise RuntimeError('Actual public WebKit Wine/CRT/DXMT GPU integration not qualified')
        device_properties(g)
        if any(hashlib.sha256((ROOT/p).read_bytes()).hexdigest() != hashes[str(p)] for p in sources):
            raise RuntimeError('Source changed during qualification')
        report['status'] = 'HOST_QUALIFIED'
        save()
        print(json.dumps(dict(status=report['status'], checks=report['webkit']['checks'],
            nativeReferenceCases=2688,nativeSIMDReferenceCases=6912,nativeLoaderReferenceCases=2400,negativeControls=len(controls),
            benchmark=report['webkit']['benchmarks'], physicalIPhoneTested=False, gtaVTested=False), indent=2))
    except Exception as error:
        report.update(status='FAILED', error=str(error)); save(); raise


if __name__ == '__main__':
    main()
