#!/usr/bin/env python3
"""Qualify process-secret pointer encoding against SDK-built owned Windows code."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['decoder','prior-run','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Build lane occupied')
    prior=json.loads((a.prior_run/'receipt.json').read_text());old=a.prior_run/'sources/jsnow/Windows/PreparedWin32.c'
    if prior.get('failure') or sha(old)!=prior['sourceSHA256']['jsnow/Windows/PreparedWin32.c']:raise ValueError('Prior source-bound observation required')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_pointer_encoding.py','Tests/Fixtures/JsnowPointerEncoding.c','Tests/PreparedPointerEncodingChecks.c','jsnow/Compiler/PreparePE.py',
           *['jsnow/Windows/'+n for n in ['PreparedPE.c','PreparedPE.h','PreparedWin32.c','PreparedWin32.h','PreparedAddressSpace.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m']]]
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n)for n in names},'priorNativeReceiptSHA256':sha(a.prior_run/'receipt.json'),
           'commands':[],'cases':[],'phoneUsed':False,'gameplayQualified':False,'windowsBitRepresentationClaimed':False,
           'contract':'stable per-process secret obfuscation; reversible over all 64-bit guest pointer bits; no dereference or pointer validation; not an authentication/encryption boundary',
           'references':['https://learn.microsoft.com/en-us/previous-versions/bb432254(v=vs.85)','https://learn.microsoft.com/en-us/previous-versions/bb432242(v=vs.85)']}
    for n in names:
        t=out/'sources'/n;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes((ROOT/n).read_bytes())
    (out/'PriorPreparedWin32.c').write_bytes(old.read_bytes())
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW POINTER ENCODING sole sequential lane '+out.name+'\n')
    def run(cmd,name):
        cmd=list(map(str,cmd));proof['commands'].append(cmd);r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=90)
        (out/(name+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout
    try:
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        pe=out/'pointer.exe';run([cc,'-O0','-fno-builtin','-nostdlib','-Wl,--entry,PointerEncodingMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',ROOT/'Tests/Fixtures/JsnowPointerEncoding.c','-lkernel32','-o',pe],'pe')
        prepared=out/'prepared';prepare(pe,a.decoder.resolve(),prepared,backend_imports=True,partial=True)
        flags=['-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows']
        services=[ROOT/'jsnow/Windows'/n for n in ['PreparedPE.c','PreparedGDI.c','PreparedText.m']]
        fw=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for name,backend,expected in [('old-unsupported',out/'PriorPreparedWin32.c',9),('current',ROOT/'jsnow/Windows/PreparedWin32.c',0)]:
            exe=out/(name+'-native');run(['xcrun','clang',*flags,prepared/'PreparedProgram.c',*services,backend,ROOT/'Tests/PreparedPointerEncodingChecks.c',*fw,'-o',exe],name+'-build')
            result=json.loads(run([exe],name+'-run'))
            for s in result['sessions']:
                if s['status']!=expected or bool(s['exited'])!=(expected==0) or s['interpreted'] or (not expected and (s['exitCode'] or s['outputBytes']!=16)):raise ValueError('Pointer encoding fixture differs: '+name+': '+str(s))
            proof['cases'].append({'name':name,**result})
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()):raise ValueError('Encoding source changed')
        proof['inputSHA256']=sha(pe);proof['manifestSHA256']=sha(prepared/'manifest.json')
        proof['status']='PROCESS_SECRET_POINTER_ENCODING_ROUNDTRIP_AND_GUEST_MEMORY_VERIFIED_NOT_GAMEPLAY'
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()}
    except BaseException as e:proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW POINTER ENCODING DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'cases':len(proof['cases'])}))
if __name__=='__main__':main()
