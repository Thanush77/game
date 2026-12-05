#!/usr/bin/env python3
"""Qualify a bounded read-only guest fingerprint observer before using GTA."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);args=p.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    sources=['Tests/RpfGuestScan.c','Tests/RpfGuestScan.h','Tests/RpfGuestScanChecks.c',str(Path(__file__).resolve().relative_to(ROOT))]
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
             'sourceSHA256':{n:sha(ROOT/n) for n in sources},'gameExecuted':False,'phoneUsed':False,
             'keyBytesWritten':False,'checks':[]}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW RPF GUEST OBSERVER sole build lane '+out.name+'\n')
    def run(command,label,expected=0):
        with (out/(label+'.stdout')).open('w') as stdout,(out/(label+'.stderr')).open('w') as stderr:
            r=subprocess.run(list(map(str,command)),cwd=ROOT,stdout=stdout,stderr=stderr,timeout=45)
        if r.returncode!=expected:raise ValueError(label+' returned '+str(r.returncode))
        return (out/(label+'.stdout')).read_text()
    try:
        spec=b'JNRS'+struct.pack('<III',1,32,1)+struct.pack('<I',7)+hashlib.sha1(bytes(range(32))).digest()
        (out/'owned-spec.bin').write_bytes(spec)
        for level in ['O1','O3']:
            binary=out/('checks-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                 '-I',ROOT/'Tests',ROOT/'Tests/RpfGuestScan.c',ROOT/'Tests/RpfGuestScanChecks.c','-o',binary],'build-'+level)
            for mode in [0,1]:
                label=level+'-'+str(mode);capture=out/(label+'.json')
                result=json.loads(run([binary,out/'owned-spec.bin',capture,out/(label+'-invalid.json'),mode],label))
                data=json.loads(capture.read_text());group=data['groups'][0]
                assert result['sourceUnchanged'] and result['invalidRangeRejected']
                assert group['matches']==([] if mode else [{'index':7,'address':'0x1008'}])
                assert group['readableWindows']+group['deniedWindows']==13
                assert not data['timeBoundReached'] and not data['matchesTruncated'] and not data['keyBytesWritten']
                receipt['checks'].append({'level':level,'deniedReadMode':mode,'result':result,'observation':data})
            alias=b'JNRS'+struct.pack('<III',1,32,2)+spec[16:]+struct.pack('<I',8)+spec[20:]
            (out/'alias-spec.bin').write_bytes(alias)
            label=level+'-aliases'
            run([binary,out/'alias-spec.bin',out/(label+'.json'),out/(label+'-invalid.json'),0],label)
            matched=json.loads((out/(label+'.json')).read_text())['groups'][0]['matches']
            assert sorted(matched,key=lambda m:m['index'])==[{'index':7,'address':'0x1008'},{'index':8,'address':'0x1008'}]
            for name,bad in [('bad-magic',b'FAIL'+spec[4:]),('trailing',spec+b'x'),('duplicate',
                             b'JNRS'+struct.pack('<III',1,32,2)+spec[16:]+spec[16:])]:
                path=out/(name+'.bin');path.write_bytes(bad)
                label=level+'-'+name
                run([binary,path,out/(label+'.json'),out/(label+'-invalid.json'),0],label,5)
                assert not (out/(label+'.json')).exists()
        assert all(sha(ROOT/n)==h for n,h in receipt['sourceSHA256'].items())
        receipt['status']='BOUNDED_READ_ONLY_RPF_GUEST_OBSERVER_QUALIFIED_NOT_GAMEPLAY'
        receipt['sameFingerprintDistinctSlotsQualified']=True
    except BaseException as error:
        receipt['failure']=type(error).__name__+': '+str(error);raise
    finally:
        receipt['finishedUTC']=datetime.now(timezone.utc).isoformat()
        receipt['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.iterdir() if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW RPF GUEST OBSERVER DONE '+receipt['status']+' lane released\n')
    print(json.dumps({'status':receipt['status'],'profiles':len(receipt['checks'])}))


if __name__=='__main__':main()
