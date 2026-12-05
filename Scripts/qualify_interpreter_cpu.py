#!/usr/bin/env python3
"""Qualify the isolated physical CPU benchmark, never GTA or offline startup."""
import hashlib
import json
import math
import statistics
import zlib
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'Reports/local/interpreter-cpu-20261005/ios'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    report=json.loads((OUT/'device-comparison.json').read_text())
    manifest=json.loads((OUT/'build-manifest.json').read_text())
    launch=json.loads((OUT/'launch.json').read_text())
    witness=json.loads((OUT/'launch-witness.json').read_text())
    failures=[]
    def check(ok,label):
        if not ok:failures.append(label)
    check(report.get('scope')=='PHYSICAL IPHONE CPU LEAF FUNCTIONS ONLY','physical CPU scope')
    check(report.get('hardwareModel')=='iPhone18,2','expected iPhone hardware')
    check(report.get('passed') is True,'reported CPU correctness')
    check(type(report.get('exitCode')) is int and report['exitCode']==0,'zero exit status')
    for field in ('debuggerBefore','debuggerAfter'):
        check(type(report.get(field)) is int and report[field]==0,field)
    for field in ('jitEnabled','networkRequested','debuggerPreparationRequested',
                  'hostExecutableAllocationRequested','gtaVTested',
                  'standaloneGta60SecondsQualified','fullWindowsIntegrationQualified','offlineDisconnectedTested'):
        check(report.get(field) is False,field+' must remain false')
    check(manifest.get('blinkRevision')=='f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580','upstream source pin')
    check('\n#define DISABLE_JIT\n' in manifest.get('blinkConfig',''),'JIT compiled out')
    app=OUT/'product/InterpreterCpuProbe.app'
    check(sha(app/'InterpreterCpuProbe')==manifest.get('executableSha256'),'built executable identity')
    check(sha(app/'ntdll.dll')==manifest.get('ntdllSha256')==
          '2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b','original bundled NTDLL identity')
    for path,digest in manifest.get('sources',{}).items():
        check(sha(ROOT/path)==digest,'current source identity: '+path)
    try:
        when=datetime.fromisoformat(report['recordedAt'].replace('Z','+00:00'))
        # Capture before the launch: report generation can precede devicectl's
        # completion, and a file's mtime is not a valid launch-start timestamp.
        started=datetime.fromisoformat(witness['requestedAt'].replace('Z','+00:00'))
        check(when>=started,'report freshness after explicit launch request')
        check(report['runID']!=witness['previousRunID'],'fresh report runID')
        check(launch['info']['outcome']=='success' and
              launch['result']['launchOptions']['startStopped'] is False,'ordinary successful launch')
    except (KeyError,ValueError,TypeError):check(False,'launch/report timestamp')
    # Independent expected values from a different CRC implementation.
    data=bytearray();random=0x13579bdf
    for _ in range(262144):
        random^=(random<<13)&0xffffffff;random^=random>>17;random^=(random<<5)&0xffffffff
        random&=0xffffffff;data.append(random&255)
    cases=report.get('cases',[]);seen=set()
    check(type(cases) is list and len(cases)==18,'exactly 18 cases')
    for c in cases:
        key=(c.get('function'),c.get('bytes'),c.get('repeat'))
        check(key not in seen,'no duplicate case');seen.add(key)
        valid=key[0] in ('RtlComputeCrc32','RtlCompareMemory') and key[1] in (4096,65536,262144) and key[2] in (0,1,2)
        check(valid,'known case')
        if not valid:continue
        expected=zlib.crc32(data[:key[1]]) if key[0]=='RtlComputeCrc32' else key[1]
        check(c.get('expected')==expected,'independent expected value')
        for backend in ('blink','tci'):
            r=c.get(backend,{})
            check(r.get('passed') is True and r.get('result')==expected and r.get('fault')==0,backend+' correct return')
            ms=r.get('milliseconds')
            check(type(ms) in (int,float) and math.isfinite(ms) and 0<ms<10000,backend+' bounded positive time')
    groups=[]
    for name in ('RtlComputeCrc32','RtlCompareMemory'):
        for size in (4096,65536,262144):
            group=[c for c in cases if c.get('function')==name and c.get('bytes')==size]
            if len(group)!=3:continue
            t=statistics.median(c['tci']['milliseconds'] for c in group)
            b=statistics.median(c['blink']['milliseconds'] for c in group)
            groups.append({'function':name,'bytes':size,'samples':3,
                'tciMedianMilliseconds':t,'blinkMedianMilliseconds':b,'tciOverBlinkTotalTime':t/b})
    qualification={'status':'PHYSICAL_CPU_LEAF_PASS_ONLY' if not failures else 'CPU_COMPARISON_UNQUALIFIED',
        'passed':not failures,'scope':report['scope'],'hardwareModel':report['hardwareModel'],
        'osVersion':report['osVersion'],'runID':report['runID'],'recordedAt':report['recordedAt'],
        'gtaVTested':False,'standaloneGta60SecondsQualified':False,'fullWindowsIntegrationQualified':False,
        'offlineDisconnectedTested':False,'groups':groups,'failures':failures,
        'limitations':['Two integer leaf functions, not full Windows/D3D/GTA startup or gameplay',
            'Fresh VM initialization, copy and call are timed; host code/data/allocator remain warm',
            'No arbitrary x87/context or concurrent Windows-thread compatibility qualification'],
        'evidenceSha256':{p.name:sha(p) for p in (OUT/'device-comparison.json',OUT/'launch.json',OUT/'build-manifest.json')},
        'qualifiedAt':datetime.now(timezone.utc).isoformat()}
    (OUT/'qualification.json').write_text(json.dumps(qualification,indent=2)+'\n')
    print(json.dumps({k:qualification[k] for k in ('status','passed','groups','failures')},indent=2))
    if failures:raise SystemExit(1)

if __name__=='__main__':main()
