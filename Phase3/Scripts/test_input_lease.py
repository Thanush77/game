#!/usr/bin/env python3
"""Black-box owned worker control: stale held input must expire with Phase3 on."""
import argparse
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

def run(worker, enabled):
    with tempfile.TemporaryDirectory(prefix='halo-lease-') as directory:
        report=Path(directory)/'host.json'
        environment=dict(os.environ,HALO_PIXEL_WITNESS='1' if enabled else '0')
        process=subprocess.Popen([str(worker.resolve()),'640','30','2',str(report)],env=environment,
            stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        message=dict(kind='input',sequence=1,inputSequence=0,sentAt=1.0,pts=0.0,x=900,y=700,
            width=0,height=0,data='',sps='',pps='',token='')
        body=json.dumps(message).encode()
        try:
            process.stdin.write(struct.pack('>I',len(body))+body);process.stdin.flush()
            # Deliberately keep the transport open with no heartbeat.
            code=process.wait(timeout=15)
            if code: raise RuntimeError('Worker failed')
            return json.loads(report.read_text())
        finally:
            if process.poll() is None: process.kill();process.wait()
            process.stdin.close();process.stderr.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--producer',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    baseline=run(args.producer,False);leased=run(args.producer,True)
    result={'schema':'halo.phase3.input-lease/1','environment':'actual Mac worker; one held input, open pipe, no refresh',
        'baselineMovementSteps':baseline['inputMovementSteps'],'leasedMovementSteps':leased['inputMovementSteps'],
        'leaseSeconds':leased['inputLeaseSeconds'],'hardwareEncoderConfirmed':leased['hardwareEncoderConfirmed'],
        'passed':baseline['inputMovementSteps']>80 and 0<leased['inputMovementSteps']<=60 and leased['failures']==0}
    args.report.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))
    if not result['passed']: raise SystemExit(1)
