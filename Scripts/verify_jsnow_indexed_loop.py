#!/usr/bin/env python3
"""Check real indexed native CPU execution against scalar CPU and authored C."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler-build',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();r=json.loads(a.compiler_build.read_text())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    generated=a.compiler_build.resolve().parent/'generated/SignedBlocks.c'
    if not r['buildSucceeded'] or sha(generated)!=r['generatedSourceSHA256']:raise ValueError('Registry mismatch')
    sources=[ROOT/n for n in ('jsnow/Tests/IndexedLoopChecks.c','Tests/BlinkUnicornAdapter.c','jsnow/CPU/Precompiled/CompiledBlocks.c')]
    inputs=dict(r['sourcesSHA256']);inputs.update({str(p.relative_to(ROOT)):sha(p) for p in sources+[generated,Path(__file__).resolve(),a.compiler_build.resolve()]})
    for n,h in inputs.items():
        if sha(ROOT/n)!=h:raise ValueError('Compiler input changed: '+n)
    command=['xcrun','clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-omit-frame-pointer','-DPC_BLINK_AOT_BLOCKS=1','-DPC_JSNOW_SIGNED_BLOCKS=1',
        '-I'+str(ROOT/'Tests'),'-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        '-iquote',str(ROOT/'ThirdParty/downloads/blink-interpreter'),*map(str,sources),str(generated),
        str(ROOT/'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'),'-pthread','-lm','-o',str(out/'indexed-checks')]
    (out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
    built=subprocess.run(command,capture_output=True,text=True,timeout=180)
    (out/'build.log').write_text(built.stdout+built.stderr);built.check_returncode()
    executed=subprocess.run([str(out/'indexed-checks')],capture_output=True,text=True,timeout=120)
    (out/'execution.log').write_text(executed.stdout+executed.stderr);executed.check_returncode()
    result=json.loads(executed.stdout);result.update(scope=__doc__,sourcesSHA256=inputs,phoneUsed=False)
    result['changedInputs']=[n for n,h in inputs.items() if sha(ROOT/n)!=h]
    result['passed']=result['passed'] and not result['changedInputs']
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(executed.stdout.strip())
    if not result['passed']:raise SystemExit(1)
if __name__=='__main__':main()
