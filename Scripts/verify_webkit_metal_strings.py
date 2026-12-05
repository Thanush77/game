#!/usr/bin/env python3
"""Verify the bounded native string delta, separately from game qualification."""
import argparse, hashlib, json, subprocess
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DELTA={'PCGameRuntime/WebKitGuestEngine/MetalHost.m','RuntimeDeviceProbe/JitFreeMetalBridge.c',
       'RuntimeDeviceProbe/JitFreeMetalBridge.h','Tests/WebKitMetalPublicProvider.m'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify(folder, file_evidence=None, guest_evidence=None):
    folder=Path(folder).resolve();m=json.loads((folder/'manifest.json').read_text())
    host=json.loads((folder/'host-validation.json').read_text());r=json.loads((folder/'device-result.json').read_text())
    def require(v,label):
        if not v:raise RuntimeError('Metal string qualification: '+label)
    require(m.get('status')=='SIGNED_METAL_STRING_QUALIFICATION_READY' and set(m['nativeDelta'])==DELTA,'bounded delta identity')
    require(host.get('status')=='HOST_ORIGINAL_METAL_STRINGS_CHECKED' and sha(folder/'host-validation.json')==m['hostValidationSHA256'],'host source evidence')
    file_override=None
    # The physical native producer evidence remains pinned to its original
    # JS consumer. Later guest-only changes require their own current combined
    # evidence; they do not turn this component into a new physical GPU test.
    guest_override={}
    if guest_evidence:
        g=json.loads(Path(guest_evidence).read_text())
        require(g.get('status')=='CURRENT_GAME_CPU_SUBSET_CHECKED','current guest regression evidence')
        for name,h in g['sources'].items():require(sha(ROOT/name)==h,'current guest evidence source '+name)
        for name,h in m['sources'].items():
            if name.startswith('PCGameRuntime/WebKitGuestEngine/') and name.endswith('.js') and sha(ROOT/name)!=h:
                require(g['sources'].get(name)==sha(ROOT/name),'current checked guest consumer '+name)
                require(sha(folder/'frozen-sources'/name)==h,'preserved original physical guest consumer '+name)
                guest_override[name]=True
    file_source='PCGameRuntime/WebKitGuestEngine/NTFileHost.swift'
    if file_evidence and sha(ROOT/file_source)!=m['sources'][file_source]:
        e=json.loads(Path(file_evidence).read_text())
        require(e.get('status')=='CURRENT_READONLY_FILE_PROVIDER_CHECKED' and e.get('sourceSHA256')==sha(ROOT/file_source),'separate current file-provider evidence')
        for entry in e['artifacts']:require(sha(entry['path'])==entry['sha256'],'separate file artifact')
        result=json.loads(Path(e['resultPath']).read_text())
        require(result.get('passed') is True and result.get('checks',0)>=678 and result.get('liveHandles')==0,'separate native file checks')
        require(sha(folder/'frozen-sources'/file_source)==m['sources'][file_source],'preserved original physical file source')
        file_override=sha(file_evidence)
    for name,h in m['sources'].items():
        require(host['sources'].get(name)==h,'physical host source '+name)
        require((name==file_source and file_override) or guest_override.get(name) or sha(ROOT/name)==h,'current source '+name)
    for test in host['boundaries'].values():require(test.get('passed') and test.get('checks',0)>0,'native ABI/ownership boundary')
    for test in [host['strings'],host['buffers']]:
        require(test.get('passed') and test.get('nativeHostExit')==0 and not test.get('nativeSanitizerOutput'),'public native host execution')
        require(test['nativeFinalStats'].get('nativeReferences')==0 and test['nativeFinalStats'].get('cleanupFailures')==0,'host cleanup')
    require(r.get('probeBuild')==m['probeBuild'] and r.get('physicalIPhoneTested') is True,'current physical build')
    require(r.get('passed') is True and r.get('failures')==[] and r.get('checks',0)>10000 and
            r.get('originalExportsExecuted') is True and r.get('reference')=='independent public Foundation getCString','original exports against native reference')
    require(not r.get('foregroundInterrupted') and r.get('appState')==0,'uninterrupted foreground result')
    require(r.get('gtaVTested') is False and r.get('renderedFrame') is False and r.get('fpsQualified') is False,'component scope')
    stats=r['nativeMetalStats']
    require(r.get('realNativeName')==stats.get('deviceEvidence',{}).get('name'),'independent actual GPU identity')
    for n in ['nativeReferences','liveHandles','cleanupFailures','providerFailures','rejectedCodes','rejectedPointers']:
        require(stats.get(n)==0,'physical native ownership/status '+n)
    app=Path(m['app'])
    require(sha(app/'RuntimeDeviceProbe')==m['executableSHA256'],'signed executable')
    for name,h in m['resources'].items():require(sha(app/'StringProbe'/name)==h,'resource '+name)
    for entry in m['nativeObjects'].values():require(sha(entry['path'])==entry['sha256'],'qualified native object')
    subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True,capture_output=True)
    return {'status':'PHYSICAL_ORIGINAL_METAL_STRING_DELTA_QUALIFIED','verifiedUTC':datetime.now(timezone.utc).isoformat(),
     'probeBuild':m['probeBuild'],'sources':m['sources'],'nativeDelta':sorted(DELTA),'nativeObjects':m['nativeObjects'],
     'deviceResultSHA256':sha(folder/'device-result.json'),'manifestSHA256':sha(folder/'manifest.json'),
     'hostValidationSHA256':m['hostValidationSHA256'],'physicalChecks':r['checks'],'realNativeName':r['realNativeName'],
     'componentOnly':True,'rendererMatrixRerun':False,'gtaVTested':False,'fpsQualified':False,'unpluggedColdLaunchQualified':False}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--probe',type=Path,required=True)
    p.add_argument('--file-evidence',type=Path,help='Separately checked file-provider delta; native Metal producers must stay exact')
    a=p.parse_args()
    report=verify(a.probe,file_evidence=a.file_evidence)
    # Preserve the original physical qualification when only verifying its
    # compatibility with a later, independently checked file provider.
    if not a.file_evidence:(a.probe/'physical-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ['sources','nativeObjects']},indent=2))
if __name__=='__main__':main()
