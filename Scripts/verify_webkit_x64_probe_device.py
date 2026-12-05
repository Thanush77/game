#!/usr/bin/env python3
"""Verify physical probe evidence against exact host/build/source hashes.

Read-only except device-validation.json in the supplied probe directory.
Never installs, launches, attaches a debugger, or claims GTA qualification.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe',type=Path,required=True)
    parser.add_argument('--host-validation',type=Path,required=True)
    args=parser.parse_args();out=args.probe.resolve();host=args.host_validation.resolve()
    manifest=json.loads((out/'manifest.json').read_text());validation=json.loads(host.read_text())
    result=json.loads((out/'device-result.json').read_text());reference=validation['webkit']
    def require(condition,label):
        if not condition:raise RuntimeError('Physical qualification failed: '+label)
    require(manifest['status']=='SIGNED_PROBE_READY' and validation['status']=='HOST_QUALIFIED','passing frozen build/host result')
    shader=validation.get('nativeShaderTransport',{})
    require(shader.get('passed') is True and shader.get('checks')==121 and shader.get('nativeHostExit')==0 and shader.get('realShaderTranslationTested') is False and \
        shader.get('nativeCleanup',{}).get('nativeObjects')==0 and shader['nativeCleanup'].get('cleanupStatus')==0,'actual copied shader ownership transport (instrumented provider)')
    lifecycle=validation.get('userThreadLifecycle',{})
    require(all(lifecycle.get(k)==v for k,v in {'passed':True,'checks':438,
        'originalCalls':142,'originalAttempts':210,'routes':['syscall','wine-nt'],
        'threadLifecycleOnly':True,'threadWindowsOrQueues':False,'atomicFailures':True,
        'callerOwnedClientDataPreserved':True,'processOwnershipPreserved':True,
        'graphicsQualified':False,'gtaVTested':False}.items()),
        'original Wine USER thread lifecycle and owned atomic cleanup')
    require(result.get('passed') is True and result.get('failures')==[] and result.get('physicalIPhoneTested') is True,'physical checks')
    require(result.get('appState')==0 and result.get('thermalState')==0,'foreground and nominal thermal state')
    require(result.get('probeBuild')==manifest['probeBuild'],'current probe build')
    require(result.get('engineSHA256')==manifest['engineSHA256'],'engine identity')
    require(sha(host)==result.get('hostValidationSHA256')==manifest['hostValidationSHA256'],'host qualification identity')
    for name,digest in validation['sources'].items():require(sha(ROOT/name)==digest,'unchanged source '+name)
    for name,digest in manifest.get('diagnosticSources',{}).items():require(sha(ROOT/name)==digest,'unchanged diagnostic source '+name)
    for key,name in [('builderSHA256','Scripts/build_webkit_x64_probe_ios.py'),
        ('deviceHarnessSHA256','Tests/WebKitX64WasmDeviceApp.swift'),('nativeHostServiceSHA256','Tests/WebKitX64HostService.swift'),
        ('nativeFileHostSHA256','PCGameRuntime/WebKitGuestEngine/NTFileHost.swift')]:require(sha(ROOT/name)==manifest[key],name)
    app=Path(manifest['app']);require(sha(app/'RuntimeDeviceProbe')==manifest['executableSHA256'],'signed executable')
    for name,digest in manifest['resources'].items():require(sha(app/'X64WasmProbe'/name)==digest,'packaged resource '+name)
    require(sha(host.parent/'wine-clock.c')==manifest['nativeWineClockSourceSHA256'],'native clock implementation')
    for name in ['checks','abiVersion','nativeReferenceCases','nativeSIMDReferenceCases','nativeByteTestReferenceCases','nativeByteUnaryReferenceCases','nativeLoaderReferenceCases',
        'nativeStartupReferenceCases','nativeStartupSIMDReferenceCases','nativeWideReferenceCases','nativeAtomicPairReferenceCases','nativeHighSignReferenceCases',
        'nativeHostBoundaryTested','nativeHostServiceCalls','nativeHostServiceHandled','nativeHostServiceRejected',
        'ntClockRequests','ntCounterCalls','ntSystemTimeCalls','ntFileRequests','ntFileOpens','ntFileReads',
        'ntFileCloses','ntFileBytes','ntFileLiveHandles']:
        require(result.get(name)==reference.get(name),name)
    require(result['checks']>=100700 and len(result['groups'])==28 and result['ntFileLiveHandles']==0,'complete combined suite')
    admission=result['windowsProcess'].get('largeImageAdmission',{})
    for key,count in [('moduleAdmission',6312),('roundedImageAdmission',61)]:
        component=result['windowsProcess'].get(key,{})
        require(component==reference['windowsProcess'].get(key) and component.get('passed') is True and
            component.get('checks')==count and component.get('failures')==[] and
            component.get('guestCPUExecuted') is False and component.get('gpuExecuted') is False,
            'same bounded module/rounded image admission: '+key)
    require(admission==reference['windowsProcess'].get('largeImageAdmission') and
        admission.get('passed') is True and admission.get('checks')==80 and admission.get('failures')==[] and
        admission.get('defaultMaximumImageBytes')==16777216 and admission.get('largestExplicitMaximumImageBytes')==268435456 and
        all(admission.get(k) is False for k in ['nativeExecutableAllocation','guestCPUExecuted','graphicsIntegrated','physicalIPhoneTested','gtaVTested','fpsMeasured']),
        'same bounded authored larger-image admission and independent process backing budget')
    controls=validation.get('largeImageNegativeControls',{})
    require(controls.get('passed') is True and len(controls.get('controls',[]))==3 and
        all(c.get('detected') is True for c in controls['controls']),'larger-image admission injected-defect coverage')
    attributes=result['windowsFiles'].get('attributes',{})
    require(all(attributes.get(k)==v for k,v in {'passed':True,'checks':87,'originalCalls':74,
        'hostRequests':76,'nativeRequests':66,'argumentCount':2,'stackInput':False,'outputBytes':40,
        'originalNTDLL':True,'writeOnlyOutput':True,'atomicFailures':True,'nativeFileAdapter':True,
        'simulatedMetadataHost':True,'graphicsQualified':False,'gtaVTested':False}.items()) and
        len(attributes.get('routes',[]))==2 and result['ntFileRequests']==94,
        'original file metadata and real native transport with explicit mixed fixture scope')
    require(validation.get('nativeFiles',{}).get('checks')==582 and
        validation['nativeFiles'].get('liveHandles')==0,'independent native filesystem attributes and descriptor lifetime')
    require([(g['name'],g['checks']) for g in result['groups']]==[(g['name'],g['checks']) for g in reference['groups']],
        'same checked test groups')
    for name in ['windowsComponent','windowsFiles','windowsMemory','virtualMemory','windowsProcess','windowsTLS','windowsIdentity','windowsHeap','loaderInstructions','windowsNls','windowsThreads','windowsWin32Threads',
        'startupCPU','largeMappings','windowsStartup','delayImportMetadata','metalTransfers']:
        require(result.get(name,{}).get('passed') is True,name)
    for name in ['windowsMemory','windowsProcess','windowsTLS','windowsHeap']:
        for execution in result[name]['executions']:
            require(execution.get('returned',execution.get('exited')) is True and
                execution.get('value',execution.get('exitCode'))=='0','successful component execution '+name)
    require(result['windowsIdentity']['execution']['exitCode']=='0','original Wine identity API program')
    require(result['windowsNls']['execution']['exitCode']=='0' and result['windowsNls'].get('originalWineCode') is True and
        result['windowsNls'].get('originalWineTables') is True and result['windowsNls'].get('codePageCharacters')==512 and
        result['windowsNls'].get('caseCharacters')==reference['windowsNls']['caseCharacters'], 'original Wine NLS and independent reference coverage')
    threads=result['windowsThreads']
    require(threads.get('originalNTDLL') is True and threads.get('cooperativeOnly') is True and
        threads.get('privateTEBAndTLS') is True and threads.get('executableTlsLifecycle') is True and threads.get('nativeParallelism') is False and
        threads.get('wineUserThreadStart') is False and threads.get('fullWineLoader') is False and
        threads.get('graphicsIntegrated') is False,'explicit cooperative-thread scope')
    require(len(threads['executions'])==8,'both original NT routes and all scheduler fixtures')
    for execution in threads['executions']:
        e=execution['execution'];expected='77' if execution['fixture']=='exit-thread.exe' else '42'
        require(execution['exitCode']=='0' and e['value']=='0' and len(e['threads'])==2 and
            all(t['state']=='exited' for t in e['threads']) and e['threads'][1]['exitCode']==expected and
            e['switches']>8 and e['idleSleeps']>0,'original worker execution, wait and exit status')
    win32=result['windowsWin32Threads']
    require(all(win32.get(key) is True for key in ['originalWineCode','anonymousObjects','clientIdAndTebOutputs',
        'threadQueries','privateEmptyActivationStacks','cooperativeOnly','addressWaitAlerts','threadDescriptions']) and
        win32.get('maximumBackedThreadStack')==0x100000 and win32.get('guardPageStackGrowth') is False and
        all(win32.get(key) is False for key in ['fullWineLoader','wineUserThreadStart','nativeParallelism','graphicsIntegrated','gtaVTested']),
        'original Win32 wrappers with explicit cooperative/preinitialized scope')
    require(len(win32['executions'])==10,'Win32/RTL normal and suspended start under both original NT routes')
    limits=win32.get('executionLimits',[])
    require(len(limits)==2 and {x.get('reason') for x in limits}=={'instruction budget','wall-clock deadline'} and
        all(x.get('threads') and x.get('elapsedMs')>=0 and x.get('compilations',0)>0 for x in limits),
        'original instruction and wall-clock execution safeguards')
    for execution in win32['executions']:
        e=execution['execution']
        require(execution['exitCode']=='0' and e['value']=='0' and len(e['threads'])==2 and
            all(t['state']=='exited' for t in e['threads']) and e['threads'][1]['exitCode']=='42' and e['idleSleeps']>0,
            'original Win32/RTL worker result and termination')
    require(result.get('gtaVTested') is False and result['windowsProcess']['wineLoaderInitialization'] is False,'bounded scope retained')
    process=result['windowsProcess'];loader=process.get('preloadedWine',{});user=process.get('originalUserStartup',{})
    lookup=process.get('canonicalModuleLookup',{})
    require(all(lookup.get(k)==v for k,v in {'passed':True,'checks':24,'originalCalls':18,
        'canonicalLookup':True,'baseline':False,'fileRequests':[],'originalNTDLL':True,'originalKernel32':True,
        'originalLoaderRecords':True,'nativeFilesystemWork':False,'graphicsQualified':False,'gtaVTested':False}.items()),
        'original API-set and case-insensitive canonical module identities without filesystem fallback')
    require(process.get('apiSets',{}).get('originalContracts')==672 and loader.get('attachCount')==1 and
        all(loader.get(k) is True for k in ['originalModuleAllocator','originalDependencyGraph','originalDLLAttach',
            'originalModuleLookup','originalForwardedExport','originalThreadCalloutFlags','checkedProcedureCache']) and loader.get('fullDynamicLoader') is False,
        'original Wine preloaded records, API namespace, attach and forwarded module lookup')
    require(all(user.get(k) is True for k in ['passed','originalDLLAttach','originalUserCallbacks',
        'originalWin32uBinding','originalImm32Load','cyclicGDIUserImports']) and user.get('registrations')==1 and
        user.get('adapterLifecycle') is True and user.get('adapterAllocations')==38 and user.get('adapterCloses')==38 and
        user.get('windowRendering') is False and process.get('virtualUser',{}).get('checks')==230 and
        process['virtualUser'].get('originalCalls')==90,'original USER32/GDI/IMM32 initialization and bounded USER service checks')
    devices=process.get('d3dDevices',{})
    require(devices.get('passed') is True and devices.get('checks')==341 and devices.get('originalCalls')==154 and
        devices.get('descriptorBytes')==64 and devices.get('outputOffset')==12 and devices.get('outputBytes')==4 and
        len(devices.get('routes',[]))==2 and all(devices.get(k) is True for k in
            ['fullDWORDHandles','independentAdapterLifetime','writeOnlyOutput','ignoredFlags','atomicFailures']) and
        all(devices.get(k) is False for k in ['nativeGPUResources','graphicsQualified','gtaVTested']),
        'original Wine D3DKMT device handles, ownership, preflight and explicit non-GPU scope')
    scalar=result.get('startupCPU',{}).get('scalar',{})
    require(scalar.get('passed') is True and scalar.get('nativeCases')==14336 and scalar.get('nativeWordShuffleCases')==512 and
        scalar.get('nativeByteMaskCases')==1024 and scalar.get('nativePackedPromotionCases')==512 and
        scalar.get('packedPromotionExecutions')==1536 and scalar.get('nativePackedViewportCases')==1536 and
        scalar.get('packedViewportExecuted')==2154 and scalar.get('packedViewportRejected')==2454 and scalar.get('nativePartialMoveCases')==640 and scalar.get('nativePackedUnpackCases')==256 and
        all(scalar.get(k)==reference['startupCPU']['scalar'].get(k) for k in
            ['checks','executedCases','explicitlyRejectedCases','byOperation','compiledForms']), 'native scalar floating-point and SIMD reference counts')
    require(result.get('nativeHighSignReferenceCases')==384 and result['startupCPU'].get('nativeHighSignCases')==384,'independent native CWD/CDQ/CQO reference coverage')
    require(result.get('nativeAtomicPairReferenceCases')==2048 and result['startupCPU'].get('atomicUnsharedSingleExecutor') is True,'native atomic pair reference and single executor')
    require(result['metalTransfers'].get('cooperativeListenerLifecycle') is True and
        result['metalTransfers'].get('nativeEventNotifications') is False,'bounded listener lifecycle and explicit notification scope')
    require(result.get('nativeByteUnaryReferenceCases')==1024,'exhaustive native byte INC/DEC and carry reference coverage')
    require(all(c.get('detected') is True for c in validation['negativeControls']) and len(validation['negativeControls'])==93 and
        any(c.get('name')=='wrong-byte-unary-width' and c.get('selectedGroup')=='native arithmetic and flags, exact resume'
            for c in validation['negativeControls']) and
        all(any(c.get('name')==label and c.get('selectedGroup')=='original Wine startup CPU operations against native x64'
            for c in validation['negativeControls']) for label in ['wrong-packed-truncate-sign','early-packed-sticky-flags','wrong-partial-vector-source-lane','wrong-packed-unpack-half']) and
        any(c.get('name')=='wrong-packed-promotion-lane' and c.get('selectedGroup')=='original Wine startup CPU operations against native x64'
            for c in validation['negativeControls']) and
        any(c.get('name')=='unmasked-unsigned-dword-product' and c.get('selectedGroup')=='SSE2 integer operations against native x64'
            for c in validation['negativeControls']),
        'all required negative controls detected')
    require(validation.get('nativeMetal',{}).get('passed') is True and validation['nativeMetal'].get('checks')==78,
        'complete native original compute/pool/shared-event suite')
    boundaries=validation.get('nativeMetalBoundaries',{})
    require(set(boundaries)=={'JitFreeMetalAutoreleaseTests','JitFreeMetalComputeTests','JitFreeMetalRenderPipelineTests',
        'JitFreeMetalSamplerTests','JitFreeMetalDepthStencilTests','JitFreeMetalResourceTests','JitFreeMetalCompilerHintTests',
        'JitFreeMetalBufferTextureTests','JitFreeMetalRenderTests','JitFreeMetalBlitTests','JitFreeMetalLogTests','JitFreeMetalWritebackTests'} and
        all(r.get('passed') is True and r.get('checks',0)>0 and r.get('gtaVTested') is False for r in boundaries.values()),
        'independent native pool/compute/render ABI and ownership boundaries')
    require(len(validation.get('graphicsNegativeControls',[]))==10 and
        all(c.get('detected') is True for c in validation['graphicsNegativeControls']),
        'all render transfer, permission and GPU color defects detected')
    subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True,capture_output=True)
    graphics=json.loads((out/'device-metal-result.json').read_text());g=validation['webkitMetal'];s=graphics.get('nativeMetalStats',{})
    require(graphics.get('passed') is True and graphics.get('checks')==g['checks'] and graphics.get('physicalIPhoneTested') is True and
        graphics.get('probeBuild')==manifest['probeBuild'] and graphics.get('appState')==0 and graphics.get('thermalState')==0 and
        graphics.get('engineSHA256')==manifest['engineSHA256'] and graphics.get('hostValidationSHA256')==manifest['hostValidationSHA256'] and
        graphics.get('checks')==72 and graphics.get('nativeHostServiceRejected')==36 and graphics.get('gtaVTested') is False and
        graphics.get('bulkShaderTransfer')=={'bytes':131072,'nativeOwnedStorage':True} and
        graphics.get('integration',{}).get('computePipelineCreated') is True and
        graphics.get('integration',{}).get('threadOwnedPools') is True and graphics.get('integration',{}).get('gpuEventValue')==7 and
        graphics.get('integration',{}).get('startupResourceFactories') is True and
        graphics.get('integration',{}).get('mutableBufferSynchronization') is False and
        graphics.get('integration',{}).get('gpuCommandStatus')==4 and graphics.get('integration',{}).get('renderedFrame') is False,
        'physical original Wine CRT/DXMT GPU completion witness')
    require(graphics['integration']['stages']==g['integration']['stages'],'same original initialization and GPU stages')
    require(all(s.get(k)==0 for k in ['liveHandles','nativeReferences','libraryDataBytes','providerFailures','cleanupFailures',
        'nativeLibraryErrors','nativeComputePipelineErrors','bufferDataBytes','rejectedHandles','rejectedCodes','rejectedPointers']) and
        all(s.get(k)==v for k,v in {'libraryCreateCalls':2,'functionCreateCalls':3,'dispatchDataCalls':3,
            'queueCreateCalls':3,'commandBufferCalls':3,'commitCalls':3,'lastCommandBufferStatus':4,
            'poolsCreated':2,'poolsDrained':2,'computePipelineCreateCalls':1,'sharedEventCreateCalls':1,
            'sharedEventValueCalls':2,'signalEventCalls':1,
            'textureCreateCalls':1,'renderEncoderCalls':1,'endEncodingCalls':1,'clearReadbackCalls':1,'clearReadbackFailures':0,
            'samplerCreateCalls':1,'depthStencilCreateCalls':1,'bufferCreateCalls':1,
            'bufferUploadedBytes':65536,'bufferUploadCalls':1,'compilerHintCalls':1}.items()),'real factories, GPU completion and zero leases')
    require(s.get('clearEvidence',{})=={'status':0,'width':16,'height':16,'rgbaBytes':1024,'redPixels':256,'nativeReadback':True},
        'independent native GPU readback: all 256 RGBA pixels')
    actual=graphics['integration'].get('deviceMetadata',{});expected=s.get('deviceEvidence',{})
    require(expected and all(actual.get(k)==expected.get(k) for k in ['registryID','workingSet','bc','unified','families','samples','osVersion']),
        'original Windows device queries equal independent physical Metal readback')
    require(sha(app/'X64WasmProbe/graphics/metal-shader.exe')==manifest['iosShaderWitnessSHA256'],'pinned platform-specific iOS shader witness')
    report=dict(status='PHYSICAL_ORIGINAL_WINE_METAL_COMPONENT_QUALIFIED',validatedUTC=datetime.now(timezone.utc).isoformat(),
        verifierSHA256=sha(Path(__file__).resolve()),probeBuild=manifest['probeBuild'],checks=result['checks'],groups=len(result['groups']),
        nativeReferenceVectors=sum(result[k] for k in ['nativeReferenceCases','nativeSIMDReferenceCases','nativeByteTestReferenceCases','nativeByteUnaryReferenceCases','nativeLoaderReferenceCases',
            'nativeStartupReferenceCases','nativeStartupSIMDReferenceCases','nativeWideReferenceCases','nativeAtomicPairReferenceCases','nativeHighSignReferenceCases']),
        nativeFileChecks=validation['nativeFiles']['checks'],negativeControls=len(validation['negativeControls']),
        hostMetalBoundaries=boundaries,
        graphicsNegativeControls=validation['graphicsNegativeControls'],
        strictSignatureVerified=True,allSourceResourceExecutableHashesMatched=True,deviceReportSHA256=sha(out/'device-result.json'),
        deviceMetalReportSHA256=sha(out/'device-metal-result.json'),originalWineMetal=graphics['integration'],
        nativeMetalStats=s,iosShaderWitnessSHA256=manifest['iosShaderWitnessSHA256'],
        foregroundAppState=result['appState'],thermalState=result['thermalState'],harnessSeconds=result['harnessSeconds'],
        windowsProcess=result['windowsProcess'],windowsTLS=result['windowsTLS'],windowsIdentity=result['windowsIdentity'],windowsHeap=result['windowsHeap'],windowsNls=result['windowsNls'],windowsThreads=threads,windowsWin32Threads=win32,
        runnerAttachedDebugger=False,gameplayAppChanged=False,gameFilesChanged=False,wineLoaderInitialization=False,
        fullWindowsLoader=False,graphicsIntegrated=False,gtaVTested=False,unpluggedColdRelaunchTested=False,distributionSigningQualified=False)
    (out/'device-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['status','probeBuild','checks','groups','negativeControls','allSourceResourceExecutableHashesMatched']},indent=2))


if __name__=='__main__':main()
