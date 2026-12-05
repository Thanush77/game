#!/usr/bin/env python3
"""Reproduce missing entry homes, then verify the Win64 caller layout and bounds."""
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
    p.add_argument('--decoder',type=Path,required=True)
    p.add_argument('--prior-run',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Build lane occupied')
    prior=json.loads((a.prior_run/'receipt.json').read_text())
    core='jsnow/Windows/PreparedPE.c';old_core=a.prior_run/'sources'/core
    if sha(old_core)!=prior['sourceSHA256'][core] or prior['result']['resumeAddress']!='0x1417f7d60' or prior['result']['status']!=3:raise ValueError('Actual prior stack boundary required')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=[core,'jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedAddressSpace.h',
        'Tests/Fixtures/JsnowEntryHomes.c','Tests/PreparedEntryHomesChecks.c','Tests/PreparedMemoryProtectionChecks.c','Scripts/check_jsnow_entry_homes.py']
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n)for n in names},'priorActualRunSHA256':sha(a.prior_run/'receipt.json'),
        'priorCoreSHA256':sha(old_core),'commands':[],'cases':[],'gameUsedInFixtures':False,'phoneUsed':False,'gameplayQualified':False,
        'initialStackABI':'return address plus 32 caller-home bytes; initial RSP is stack top minus 40; original stack bounds unchanged'}
    for n in names:
        t=out/'sources'/n;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes((ROOT/n).read_bytes())
    (out/'PriorPreparedPE.c').write_bytes(old_core.read_bytes())
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW ENTRY HOMES sole sequential lane '+out.name+'\n')
    def run(cmd,name):
        cmd=list(map(str,cmd));proof['commands'].append(cmd)
        r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=90)
        (out/(name+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout
    try:
        compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        flags=['-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows']
        services=[ROOT/'jsnow/Windows'/n for n in ['PreparedWin32.c','PreparedGDI.c','PreparedText.m']]
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for name,old,above,expected in [('old-homes',True,False,3),('fixed-homes',False,False,0),('above-homes',False,True,3)]:
            pe=out/(name+'.exe')
            run([compiler,'-O0','-fno-builtin','-nostdlib','-Wl,--entry,EntryHomesMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',
                *(['-DJN_ABOVE_HOME=1']if above else []),ROOT/'Tests/Fixtures/JsnowEntryHomes.c','-lkernel32','-o',pe],name+'-pe')
            folder=out/(name+'-prepared');prepare(pe,a.decoder.resolve(),folder,backend_imports=True,partial=True)
            exe=out/(name+'-native')
            run(['xcrun','clang',*flags,folder/'PreparedProgram.c',out/'PriorPreparedPE.c'if old else ROOT/core,*services,
                ROOT/'Tests/PreparedEntryHomesChecks.c',*frameworks,'-o',exe],name+'-build')
            result=json.loads(run([exe],name+'-run'))
            if result['status']!=expected or result['initialRSP']!=('0x7000fff8'if old else'0x7000ffd8') or bool(result['exited'])!=(expected==0):raise ValueError('Entry-home result differs: '+name)
            proof['cases'].append({'name':name,'inputSHA256':sha(pe),**result})
        guards=out/'guards'
        run(['xcrun','clang',*flags,ROOT/'Tests/PreparedMemoryProtectionChecks.c',ROOT/core,'-o',guards],'guards-build')
        proof['guards']=json.loads(run([guards],'guards-run'))
        if not all(proof['guards'][n]for n in ['permissionChangesReal','reservedGapAtomicity','nxEnforced','staleCodeRejected','sessionIsolation']):raise ValueError('Guard regression')
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()):raise ValueError('Entry sources changed')
        proof['status']='ENTRY_CALLER_HOMES_CORRECT_WITH_ORIGINAL_FAILURE_AND_BOUNDS_REJECTIONS_NOT_GAMEPLAY'
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()}
    except BaseException as e:
        proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW ENTRY HOMES DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'cases':proof['cases']}))
if __name__=='__main__':main()
