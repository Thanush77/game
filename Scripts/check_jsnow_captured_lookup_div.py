#!/usr/bin/env python3
"""Compare the actual stopped GTA division input against Intel, without GTA execution."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE)
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    analysis_path=BASE/'hash-lookup-division-investigation-v1.json'
    analysis=json.loads(analysis_path.read_text())
    capture=BASE/'gta-conditional-unlock-startup-v1/receipt.json'
    assert sha(capture)==analysis['captureReceiptSHA256']
    raw=json.loads(capture.read_text())['result']
    assert raw['sliceSamples'][-1]==analysis['finalCPUSnapshot']
    manifest_path=BASE/'gta-hash-lookup-code-v2/prepared/manifest.json'
    manifest=json.loads(manifest_path.read_text())
    emission=manifest['operations'][str(analysis['rva'])]['special']
    assert emission==analysis['existingEmission']
    out.mkdir(exist_ok=False)
    names=['Scripts/check_jsnow_captured_lookup_div.py','Tests/PreparedLookupCapturedDivChecks.c','jsnow/Windows/PreparedPE.h']
    report=dict(status='INCOMPLETE',analysisSHA256=sha(analysis_path),captureReceiptSHA256=sha(capture),
        manifestSHA256=sha(manifest_path),sourceSHA256={n:sha(ROOT/n)for n in names},
        commands=[],checks=[],phoneUsed=False,gameExecuted=False,actualMXCSRUnknown=True)
    for name in names:
        target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
    try:
        snap=analysis['finalCPUSnapshot']
        byte_array=lambda text:'{'+','.join(str(x)for x in bytes.fromhex(text))+'}'
        (out/'CapturedLookupInputs.h').write_text('static const uint64_t captured_reg[16]={'+','.join(x+'ULL'for x in snap['registers'])+'};\nstatic const uint32_t captured_flags='+str(snap['flags'])+';\nstatic const uint8_t captured_xmm[16][16]={'+','.join(byte_array(x)for x in snap['xmm'])+'};\n')
        (out/'DivECXForms.inc').write_text('int jn_div_ecx_emitted(JNPreparedCPU *cpu){\n'+'\n'.join(emission)+'\nreturn 1;\n}\n')
        for level in ['O1','O3']:
            binary=out/('captured-'+level)
            commands=[['xcrun','clang','-std=c11','-'+level,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',str(out/'sources/jsnow/Windows'),'-I',str(out),str(out/'sources/Tests/PreparedLookupCapturedDivChecks.c'),'-o',str(binary)],[str(binary)]]
            for index,cmd in enumerate(commands):
                report['commands'].append(cmd)
                result=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
                (out/(level+'-'+str(index)+'.stdout')).write_text(result.stdout)
                (out/(level+'-'+str(index)+'.stderr')).write_text(result.stderr)
                result.check_returncode()
            check=json.loads(result.stdout);assert check['capturedIntelCases']==4 and not check['gameplay']
            report['checks'].append(dict(optimization=level,**check))
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='ACTUAL_CAPTURED_DIV_INPUT_INTEL_QUALIFIED_NOT_WHOLE_LOOKUP_OR_GAMEPLAY'
    except BaseException as exc:report['failure']=type(exc).__name__+': '+str(exc);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'])

if __name__=='__main__':main()
