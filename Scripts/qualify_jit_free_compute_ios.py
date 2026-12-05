#!/usr/bin/env python3
"""Qualify real iPhone compute-pipeline creation; never infer GTA or dispatch."""
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'Reports/local/jit-free-compute-20261005/ios'
PINS={
    'ntdll.dll':'2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',
    'kernelbase.dll':'acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129',
    'kernel32.dll':'9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5',
    'ucrtbase.dll':'045b3fb34e8293e40b9dc7dcd48c39cfebfb52345c0bb98239085fa97598aa52',
    'winemetal.dll':'57ad153bddba19a7afbcafb3ae0771db6266876fa72e9182c35d2873036cf2f1',
    'metal-compute.exe':'ecd823897893ceb9f3c10624d514c55a9cb1c46c235e8958a967619ddcad0825'}
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    names=('device-result.json','manifest.json','install.json','launch.json','launch-witness.json')
    report,manifest,install,launch,witness=[json.loads((OUT/name).read_text()) for name in names]
    failures=[]
    def check(ok,label):
        if not ok: failures.append(label)
    def identity(path,digest,label): check(path.is_file() and sha(path)==digest,label)
    check(report.get('passed') is True and report.get('status')=='PASS — original Wine/DXMT Metal compute pipeline creation only', 'actual pipeline success')
    check(report.get('scope')=='PHYSICAL IPHONE TEST' and report.get('hardwareModel')=='iPhone18,2', 'expected physical iPhone')
    check(report.get('cpuBackend')==manifest.get('cpuBackend')=='Blink experimental', 'Blink backend')
    for key in ('debuggerState','debuggerStateAfter'):
        check(type(report.get(key)) is int and report[key]==0,key)
    for key in ('jitEnabled','gtaVTested','fullWindowsIntegrationQualified','standaloneGta60SecondsQualified','offlineDisconnectedTested'):
        check(report.get(key) is False and manifest.get(key) is False,key+' stays false')
    for key in ('independentGTAStartupTested','debuggerPreparationRequested','hostExecutableAllocationRequested','networkRequested'):
        check(report.get(key) is False,key+' stays false')
    metal=report.get('wineMetal',{})
    for key in ('passed','originalWineDXMTWrappersExecuted','nativeMetalEnumerationIntegrated',
                'nativeLibraryLoadingTested','nativeComputePipelineCreationTested'):
        check(metal.get(key) is True,'original native evidence: '+key)
    check(metal.get('nativeProvider')=='signed original DXMT iOS table','genuine signed native provider')
    for key in ('hostExecutableAllocationRequested','direct3DIntegrated','graphicsRenderingTested',
                'windowsThreadsIntegrated','gtaVTested','independentGTAStartupTested','ucrtDelayImportsResolved',
                'nativeCommandSubmissionTested','gpuDispatchTested'):
        check(metal.get(key) is False,'workload limit: '+key)
    check(metal.get('moduleSHA256')==manifest.get('fixtureSha256')==PINS,'independent module/fixture pins')
    app=OUT/'RuntimeDeviceProbe.app'
    identity(app/'RuntimeDeviceProbe',manifest.get('executableSha256'),'signed executable identity')
    for name,digest in PINS.items():
        identity(app/'jit-free-wine-compute'/name,digest,'packaged original fixture: '+name)
    identity(OUT.parent/'host-compute-result.json',manifest.get('hostReportSha256'),'host result identity')
    for name,digest in manifest.get('sourceSha256',{}).items():identity(ROOT/name,digest,'compiled source: '+name)
    for name,digest in manifest.get('nativeInputSha256',{}).items():identity(ROOT/name,digest,'signed native input: '+name)
    identity(ROOT/'ThirdParty/build/blink-interpreter-ios/libblink-nojit.a',manifest.get('armCoreSha256'),'no-JIT ARM core identity')
    identity(ROOT/'ThirdParty/build/blink-interpreter-ios/config.h',manifest.get('armConfigSha256'),'ARM core config identity')
    check('\n#define DISABLE_JIT\n' in (ROOT/'ThirdParty/build/blink-interpreter-ios/config.h').read_text(),'JIT compiled out')
    check(len(manifest.get('nlsSha256',{}))==7,'exact NLS resource count')
    for name,digest in manifest.get('nlsSha256',{}).items():identity(app/'nls'/name,digest,'NLS resource: '+name)
    try:
        recorded=datetime.fromisoformat(report['recordedAt'].replace('Z','+00:00'))
        requested=datetime.fromisoformat(witness['requestedAt'].replace('Z','+00:00'))
        check(recorded>=requested,'report after explicit launch request')
        check(bool(report.get('runID')) and report['runID']!=witness.get('previousRunID'),'fresh run ID')
        check(launch['info']['outcome']=='success' and launch['result']['launchOptions']['startStopped'] is False and
              launch['result']['launchOptions']['terminateExistingInstances'] is True,'ordinary fresh launch')
        check(install['info']['outcome']=='success' and install['result']['deviceIdentifier']==launch['result']['deviceIdentifier'],'same-device successful install')
        installed=install['result']['installedApplications']
        check(len(installed)==1 and installed[0]['bundleID']=='local.RuntimeDeviceProbe','separate probe installed')
        check('local.RuntimeDeviceProbe' in launch['info']['arguments'],'separate probe launched')
        paths=[Path(p) for p in install['info']['arguments'] if p.endswith('/RuntimeDeviceProbe.app')]
        check(len(paths)==1 and (paths[0] if paths[0].is_absolute() else ROOT/paths[0]).resolve()==app,'verified product installed')
    except (KeyError,TypeError,ValueError):check(False,'valid install/launch witness')
    cases=metal.get('cases',[])
    check(type(cases) is list and len(cases)==3,'three original-wrapper load addresses')
    fields={'adapterStatus':0,'engineError':0,'returnValue':0,'failedModule':0xffffffff,'bootstrapValue':0,
        'mappedModules':6,'bootstrapCalls':1,'dllAttachCalls':5,'dllDetachCalls':5,'unixLibraryBindings':3,
        'unixLibraryCalls':25,'nativeCalls':31,'metalChecks':31,'metalQueryChecks':15,'shaderChecks':63,'shaderError':0,
        'computeChecks':511,'computeError':0,'computePipelinesCreated':1,'nativeComputePipelineErrors':0,
        'dispatchDataCalls':1,'librariesCreated':1,'functionsCreated':2,'nativeLibraryErrors':0,
        'libraryDataBytesAfterCleanup':0,'providerFailures':0,'cleanupFailures':0,'nativeReferences':0,'liveHandles':0,
        'faultInstructionPointer':0,'faultAddress':0,'queueChecks':0,'queuePolls':0,'queueStatus':0,
        'queueCreateCalls':0,'commandBufferCalls':0,'commitCalls':0,'statusCalls':0,'queueBudgetFailures':0}
    for index,(case,bases) in enumerate(zip(cases,((0x140000000,0x190000000),(0x150000000,0x190000000),(0x190000000,0x200000000)))):
        prefix='case '+str(index)+': '
        for key,wanted in dict(fields,mainLoadBase=bases[0],metalLoadBase=bases[1]).items():
            check(type(case.get(key)) is int and case[key]==wanted,prefix+key)
        for key in ('passed','returned','libraryLoadingTested','computePipelineCreationTested'):
            check(case.get(key) is True,prefix+key)
        check(case.get('queueSubmissionTested') is False,prefix+'no submission')
        check(case.get('moduleOrder')==list(PINS),prefix+'module order')
        handle=case.get('computePipelineHandle')
        check(type(handle) is int and handle>>56==0x4d,prefix+'opaque pipeline identity')
        ms=case.get('prepareAndRunMilliseconds')
        check(type(ms) in (int,float) and math.isfinite(ms) and 0<ms<60000,prefix+'bounded positive component time')
    qualification={'status':'PHYSICAL_COMPUTE_PIPELINE_PASS_ONLY' if not failures else 'UNQUALIFIED','passed':not failures,
        'scope':'Original Windows wrapper, Blink and signed Metal pipeline creation/lifetime only',
        'hardwareModel':report.get('hardwareModel'),'osVersion':report.get('osVersion'),'runID':report.get('runID'),
        'caseMilliseconds':[case.get('prepareAndRunMilliseconds') for case in cases],
        'debuggerBefore':report.get('debuggerState'),'debuggerAfter':report.get('debuggerStateAfter'),
        'gpuDispatchTested':False,'gtaVTested':False,'fullWindowsIntegrationQualified':False,
        'standaloneGta60SecondsQualified':False,'offlineDisconnectedTested':False,'failures':failures,
        'limitations':['USB-connected ordinary launch with no debugger/RX preparation',
            'Real shader pipeline creation and ownership, no GPU dispatch or rendered pixels',
            'Original Windows initialization still reports unsupported NT/Unix services',
            'No GTA startup, full graphics/display or 60-second gameplay qualification'],
        'evidenceSha256':{name:sha(OUT/name) for name in names},'qualifiedAt':datetime.now(timezone.utc).isoformat()}
    (OUT/'qualification.json').write_text(json.dumps(qualification,indent=2)+'\n')
    print(json.dumps({k:qualification[k] for k in ('status','passed','caseMilliseconds','failures')},indent=2))
    if failures:raise SystemExit(1)


if __name__=='__main__': main()
