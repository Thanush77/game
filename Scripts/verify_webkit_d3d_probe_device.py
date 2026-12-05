#!/usr/bin/env python3
"""Verify the original D3D11 constructor and teardown on the physical probe.

This component does not draw a frame, launch GTA, measure FPS, or prove an
unplugged cold launch. Accepts separately recorded identical CPU/GPU evidence.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe',type=Path,required=True)
    parser.add_argument('--host-validation',type=Path,required=True)
    args=parser.parse_args();out=args.probe.resolve()
    manifest=json.loads((out/'manifest.json').read_text())
    host=json.loads(args.host_validation.read_text())
    result=json.loads((out/'device-d3d-result.json').read_text())
    def require(ok,label):
        if not ok:raise RuntimeError('D3D component verification failed: '+label)
    require(manifest['status']=='SIGNED_PROBE_READY' and host['status']=='HOST_QUALIFIED','qualified source/build')
    require(result.get('passed') is True and result.get('realD3DDeviceCreated') is True and
        result.get('physicalIPhoneTested') is True and result.get('gtaVTested') is False and
        result.get('renderedFrame') is False and result.get('clientResult')=='0','actual diagnostic result and scope')
    require(result.get('probeBuild')==manifest['probeBuild'] and
        result.get('engineSHA256')==manifest['engineSHA256'] and
        result.get('hostValidationSHA256')==manifest['hostValidationSHA256']==sha(args.host_validation),'current build/source identity')
    require(result.get('appState')==0 and result.get('thermalState')==0,'foreground/nominal thermals')
    app=Path(manifest['app'])
    require(sha(app/'RuntimeDeviceProbe')==manifest['executableSHA256'],'signed executable bytes')
    for source,digest in {**host['sources'],**manifest['diagnosticSources']}.items():
        require(sha(ROOT/source)==digest,'frozen source '+source)
    for resource,digest in manifest['resources'].items():
        require(sha(app/'X64WasmProbe'/resource)==digest,'frozen resource '+resource)
    require(sha(ROOT/'Scripts/build_webkit_x64_probe_ios.py')==manifest['builderSHA256'],'frozen builder')
    subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True,capture_output=True)
    client=result['originalClient']
    require(all(client.get(k)==v for k,v in {'Stage':5,'Checks':31,'HRESULT':0,'FeatureLevel':0xa000}.items()) and
        all(int(client[k],16)>0 for k in ['Factory','Device','Context']),'original factory/device/context/HRESULT')
    execution=result['execution'];threads=execution['threads']
    require(execution['value']=='0' and len(threads)==6 and
        all(t['state']=='exited' and t['exitCode']=='0' for t in threads),'all original guest threads terminated')
    user=result['virtualUser'];closed=result['closedVirtualUser']
    require(user['threadExitCalls']==user['threadDetachCalls']==user['threadExitMarks']==user['threadDetaches']==5 and
        user['adapterAllocations']==user['adapterCloses']==user['deviceAllocations']==user['deviceDestroys']==1 and
        not user['adapters'] and not user['devices'] and
        all(t['detached'] and not t['exiting'] for t in user['threads']),'original owned USER cleanup')
    require(closed['closed'] and not closed['threads'] and not closed['devices'] and not closed['adapters'] and
        closed['threadDisposals']==5 and result['closedMemory']['mappedBytes']==0,'process lifetime cleanup')
    native=result['nativeMetalStats']
    require(all(native.get(k)==0 for k in ['liveHandles','nativeReferences','libraryDataBytes','bufferDataBytes',
        'cleanupFailures','providerFailures','rejectedCodes','rejectedPointers','nativeLibraryErrors',
        'nativeComputePipelineErrors']),'native resource cleanup and actual provider success')
    require(all(native.get(k)==v for k,v in {'libraryCreateCalls':1,'functionCreateCalls':34,
        'computePipelineCreateCalls':16,'samplerCreateCalls':1,'bufferCreateCalls':1,'sharedEventCreateCalls':2}.items()),
        'actual original graphics factory workload')
    require(result['nativeHostServiceRejected']==0 and result['nativeHostServiceHandled']==result['nativeHostServiceCalls'],
        'all declared native messages completed')
    report={'status':'PHYSICAL_ORIGINAL_D3D_DEVICE_AND_TEARDOWN_QUALIFIED',
        'verifiedUTC':datetime.now(timezone.utc).isoformat(),'probeBuild':manifest['probeBuild'],
        'elapsedSeconds':result['harnessSeconds'],'physicalIPhoneTested':True,'actualDeviceAndContext':True,
        'allSixThreadsExited':True,'nativeResourcesRemaining':0,'sourceResourceExecutableHashesMatched':True,
        'hostInitialTimeoutPreserved':bool(host.get('hostRetry')),
        'evidenceSHA256':sha(out/'device-d3d-result.json'),'renderedFrame':False,'gtaVTested':False,
        'fpsQualified':False,'unpluggedColdLaunchQualified':False}
    (out/'d3d-device-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
