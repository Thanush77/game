#!/usr/bin/env python3
"""Compare checked operand cache sizes on an authored workload, sequentially."""
import argparse, hashlib, json, statistics, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args(); out = a.output.resolve(); out.mkdir(parents=True, exist_ok=False)
sources = [ROOT/'Tests/BlinkOperandCacheTests.c', ROOT/'Tests/BlinkUnicornAdapter.c']
common = ['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror',
          '-I'+str(ROOT/'Tests'), '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
          '-iquote',str(ROOT/'ThirdParty/downloads/blink-interpreter')]
archive = ROOT/'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'
results = {}
for name,flags in [('four',['-O3','-DPC_BLINK_INTEGER_PAGE_CACHE=4']), ('sixty-four',['-O3']),
                   ('sanitized',['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
    command = common+flags+list(map(str,sources))+[str(archive),'-pthread','-lm','-o',str(out/name)]
    (out/(name+'-command.json')).write_text(json.dumps(command,indent=2)+'\n')
    with (out/(name+'-build.log')).open('w') as log:
        subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
    result = subprocess.run([str(out/name)],text=True,capture_output=True,timeout=120)
    (out/(name+'-execution.log')).write_text(result.stdout+result.stderr)
    result.check_returncode(); results[name] = json.loads(result.stdout)
    assert results[name]['passed']
ratio = statistics.median(results['four']['seconds']) / statistics.median(results['sixty-four']['seconds'])
report = {'passed':True,'scope':'Host correctness and synthetic timing; no iPhone/GTA claim',
          'speedupOnAuthoredWorkload':ratio, 'results':results,
          'sourceSHA256':{str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sources}}
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'passed':True,'speedupOnAuthoredWorkload':ratio,'samples':{k:v['seconds'] for k,v in results.items()}}))
