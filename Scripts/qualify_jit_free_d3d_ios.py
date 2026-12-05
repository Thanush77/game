#!/usr/bin/env python3
"""Validate a physical original-DXMT device test without qualifying rendering.

Unsupported graphics operations remain visible. Even a completed device test
does not establish GTA, a rendered frame, offline launch or full Direct3D.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PINNED={
    'd3d-main.exe':'7b4572c510c3d6711cc186365346043005f8dcee98dd46361c61952d86d93c0f',
    'windows/system32/d3d11.dll':'9ce817e8c7a2ccb5ffc38e1682c676522c8de3681895696419ec581262430ac1',
    'windows/system32/dxgi.dll':'0a2cb7b46f69c3c845bd0d2e84b8a48fb634b3c1010014f3b52034ddfb9b4654',
    'windows/system32/ntdll.dll':'2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',
}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def last_segment(path,marker):
    text=path.read_text()
    if marker not in text:raise ValueError('Missing trace start: '+path.name)
    return text.rsplit(marker,1)[1]
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    args=parser.parse_args();folder=args.folder.resolve();failures=[]
    def require(value,message):
        if not value:failures.append(message)
    report=json.loads((folder/'device-result.json').read_text())
    manifest=json.loads((folder/'manifest.json').read_text())
    launch=json.loads((folder/'launch.json').read_text())
    install=json.loads((folder/'install.json').read_text())
    witness=json.loads((folder/'launch-witness.json').read_text())
    require(launch['info']['outcome']=='success' and install['info']['outcome']=='success','Install/launch failed')
    require(launch['result']['launchOptions'].get('startStopped') is False,'Stopped/debug launch')
    require(report.get('scope')=='PHYSICAL IPHONE TEST' and report.get('hardwareModel')=='iPhone18,2','Unexpected physical target')
    require(report.get('debuggerState')==0 and report.get('debuggerStateAfter')==0,'Debugger present')
    require(manifest.get('jitEnabled') is False and report.get('jitEnabled') is False,'JIT enabled')
    for key in ('debuggerPreparationRequested','hostExecutableAllocationRequested','networkRequested',
                'gtaVTested','fullDirect3DQualified','renderedPixelsVerified','fullWindowsIntegrationQualified',
                'standaloneGta60SecondsQualified','offlineDisconnectedTested'):
        require(report.get(key) is False,'Incorrect scope: '+key)
    started=datetime.fromisoformat(witness['beforeLaunchUTC'])
    recorded=datetime.fromisoformat(report['recordedAt'].replace('Z','+00:00'))
    require(0<(recorded-started).total_seconds()<120,'Stale result')
    require(bool(report.get('runID')) and report.get('diagnosticCompleted') is True and report.get('deviceFixtureChecksPassed') is True,'Device test incomplete')
    require(sha(folder/'RuntimeDeviceProbe.app/RuntimeDeviceProbe')==manifest['executableSha256'],'Changed signed executable')
    require(report.get('moduleSHA256')==manifest['fixtureSha256'],'Different loaded modules')
    fixture=folder/'RuntimeDeviceProbe.app/jit-free-wine-d3d'
    for name,digest in manifest['fixtureSha256'].items():require(sha(fixture/name)==digest,'Changed fixture: '+name)
    for name,digest in PINNED.items():require(manifest['fixtureSha256'].get(name)==digest,'Unpinned original binary: '+name)
    for name,digest in manifest['sourceSha256'].items():
        snapshot=folder/'source-snapshot'/name
        require(snapshot.exists() and sha(snapshot)==digest,'Missing compiled-source snapshot: '+name)
    require(sha(ROOT/'ThirdParty/build/blink-interpreter-ios/libblink-nojit.a')==manifest['armCoreSha256'],'Changed ARM interpreter')
    config=ROOT/'ThirdParty/build/blink-interpreter-ios/config.h'
    require(sha(config)==manifest['armConfigSha256'] and '\n#define DISABLE_JIT\n' in config.read_text(),'JIT configuration differs')
    for name,digest in manifest['nativeInputSha256'].items():require(sha(ROOT/name)==digest,'Changed signed native input: '+name)
    d=report['diagnostic']
    exact={'adapterStatus':0,'engineError':0,'returned':1,'returnValue':0,'D3DProcessStage':5,
           'D3DProcessChecks':31,'D3DProcessHRESULT':0,'D3DProcessFeatureLevel':0xa000,
           'imagesMapped':13,'metalLibrariesCreated':1,'metalFunctionsCreated':34,
           'metalComputePipelinesCreated':16,'metalComputePipelineErrors':0,'metalLibraryErrors':0,
           'metalProviderFailures':0,'metalBudgetFailures':0,'metalCleanupFailures':0,
           'metalReferencesAfterCleanup':0,'metalLibraryDataBytesAfterCleanup':0}
    for name,value in exact.items():require(d.get(name)==value,'Unexpected device witness: '+name)
    if manifest.get('depthStencilFactoryEnabled') is True:
        require(d.get('metalDepthStencilStatesCreated')==5,'Original five depth/stencil factories incomplete')
    if manifest.get('renderPipelineFactoryEnabled') is True:
        require(d.get('metalRenderPipelinesCreated')==4 and d.get('metalRenderPipelineErrors')==0,
                'Original four render pipeline factories incomplete')
    metal=last_segment(folder/'device-metaltrace.log','begin original Wine/DXMT native-provider diagnostic')
    factories=re.findall(r'^after sequence=\d+ code=29 status=0 durationUs=\d+ errorNonzero=0 resultNonzero=1$',metal,re.M)
    require(len(factories)==16 and 'end diagnostic cleanup code=0' in metal,'Native pipeline factories did not complete')
    if manifest.get('depthStencilFactoryEnabled') is True:
        depth_factories=re.findall(r'^after sequence=\d+ code=20 status=0 durationUs=\d+ resultNonzero=1$',metal,re.M)
        require(len(depth_factories)==5,'Native depth/stencil factories did not complete')
    if manifest.get('renderPipelineFactoryEnabled') is True:
        render_factories=re.findall(r'^after sequence=\d+ code=34 status=0 durationUs=\d+ errorNonzero=0 resultNonzero=1$',metal,re.M)
        require(len(render_factories)==4,'Native render pipeline factories did not complete')
    nt=last_segment(folder/'device-nttrace.log','begin original Wine/DXMT NT diagnostic')
    require('nt-budget' not in nt and re.search(r'\[interpreted-nt\] 64\([^\n]+\) -> 0',nt),'Bulk wake or shutdown did not complete')
    require('end original Wine/DXMT NT diagnostic code=0' in nt,'NT trace incomplete')
    names=('device-result.json','manifest.json','launch.json','install.json','launch-witness.json','device-metaltrace.log','device-nttrace.log')
    result={'status':'PHYSICAL_ORIGINAL_DXMT_DEVICE_AND_PIPELINES_ONLY' if not failures else 'UNQUALIFIED',
            'deviceAndPipelineTestPassed':not failures,'runID':report['runID'],'runMilliseconds':report['runMilliseconds'],
            'computePipelinesCreated':d.get('metalComputePipelinesCreated'),
            'depthStencilStatesCreated':d.get('metalDepthStencilStatesCreated',0),
            'renderPipelinesCreated':d.get('metalRenderPipelinesCreated',0),
            'remainingUnsupportedMetalCalls':d.get('metalUnsupportedCalls'),'remainingRejectedMetalHandles':d.get('metalRejectedHandles'),
            'remainingUnimplementedNtCalls':d.get('ntUnimplementedCalls'),
            'gtaVTested':False,'fullDirect3DQualified':False,'renderedPixelsVerified':False,
            'fullWindowsIntegrationQualified':False,'standaloneGta60SecondsQualified':False,'offlineDisconnectedTested':False,
            'evidenceSHA256':{name:sha(folder/name) for name in names},'failures':failures}
    (folder/'qualification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('status','runMilliseconds','computePipelinesCreated','failures')},indent=2))
    if failures:raise SystemExit(1)
if __name__=='__main__':main()
