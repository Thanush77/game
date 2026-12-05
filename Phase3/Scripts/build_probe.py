#!/usr/bin/env python3
"""Build the original Mac stream measurement client using the sole build lane."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[2]
SOURCES=['Phase3/Tools/StreamProbe.swift','Phase3/Sources/HaloExperiments/InputPacer.swift',
 'Phase3/Sources/HaloExperiments/PixelWitness.swift','PCGameRuntime/Core/Streaming/HallowStreamProtocol.swift']
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
if any(Path(p.strip()).name in {'xcodebuild','swift-frontend','clang','make','cmake'} for p in subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()):
 raise SystemExit('Build lane occupied')
output=args.output.resolve()
if output.exists(): raise SystemExit('Choose a fresh output')
output.parent.mkdir(parents=True,exist_ok=True)
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
hashes={s:digest(ROOT/s) for s in SOURCES}
command=['xcrun','swiftc','-O','-parse-as-library','-num-threads','2',*SOURCES,'-o',str(output)]
with (ROOT/'Reports/local/wine-pipeline.log').open('a') as f:f.write('\nHALO PROBE '+datetime.now(timezone.utc).isoformat()+' Sole two-thread Swift build\n')
with output.with_suffix('.build.log').open('w') as log:code=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=180).returncode
passed=code==0 and all(digest(ROOT/s)==sha for s,sha in hashes.items())
receipt={'buildSucceeded':passed,'sourceSHA256':hashes,'binarySHA256':digest(output) if passed else None}
output.with_suffix('.build.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({'buildSucceeded':passed}))
if not passed:raise SystemExit(1)
