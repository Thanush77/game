#!/usr/bin/env python3
"""Check the specific shared-buffer metadata failure observed during GTA startup."""
import argparse,hashlib,json,subprocess
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    sources=[ROOT/'Tests/JitFreeSharedReservationCapacityTests.c',ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.c',ROOT/'Tests/BlinkUnicornAdapter.c']
    tracked=sources+[ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.h',ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.h',Path(__file__)]
    tracked+=sorted((ROOT/'Tests').glob('Blink*.inc'))+sorted((ROOT/'Tests').glob('Blink*.h'))
    r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':{str(s):sha(s)for s in tracked},
        'gameExecuted':False,'phoneUsed':False,'commands':[],'contracts':[]}
    try:
        for capacity in [256,4096,16384]:
            binary=out/('shared-'+str(capacity))
            command=['xcrun','clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer',
                '-DPC_BLINK_DIRECT_BACKING=1','-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'Tests'),
                '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                '-iquote',str(ROOT/'ThirdParty/downloads/blink-interpreter'),
                '-DPC_JF_RESERVATION_LIMIT='+str(capacity),*map(str,sources),
                str(ROOT/'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'),'-pthread','-lm','-o',str(binary)]
            for cmd,name in [(command,'build-'+str(capacity)+'.log'),([str(binary),str(capacity)],'contract-'+str(capacity)+'.json')]:
                r['commands'].append(cmd)
                result=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=180)
                (out/name).write_text(result.stdout+result.stderr);result.check_returncode()
            r['contracts'].append(json.loads(result.stdout))
        r['changedInputs']=[n for n,h in r['sourceSHA256'].items()if sha(Path(n))!=h]
        if r['changedInputs']:raise RuntimeError('Source changed during check')
        r['status']='PASS_SHARED_RESERVATION_METADATA_COMPONENT_ONLY'
    finally:
        r['completedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({'status':r['status'],'capacities':[v['reservationCapacity']for v in r['contracts']]}))
if __name__=='__main__':main()
