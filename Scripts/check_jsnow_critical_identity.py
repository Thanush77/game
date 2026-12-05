#!/usr/bin/env python3
"""Check existing critical-section ownership against real guest thread identity."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--decoder',type=Path,required=True);p.add_argument('--prior-run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Build lane occupied')
    prior=json.loads((a.prior_run/'receipt.json').read_text());old=a.prior_run/'sources/jsnow/Windows/PreparedWin32.c'
    if sha(old)!=prior['sourceSHA256']['jsnow/Windows/PreparedWin32.c']:raise ValueError('Prior actual backend changed')
    before='uint32_t recursion=critical->recursion;uint64_t owner=recursion ? 1 : 0;'
    after='uint32_t recursion=critical->recursion;uint64_t owner=recursion ? jn_prepared_thread_id(cpu) : 0;'
    if old.read_text().count(before)!=1 or old.read_text().replace(before,after)!=(ROOT/'jsnow/Windows/PreparedWin32.c').read_text():raise ValueError('Unexpected backend change')
    if any('CriticalSection'in c['function']for c in prior['result']['apiTrace']):raise ValueError('Actual observed path used the changed service; needs separate replay')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_critical_identity.py','Tests/Fixtures/JsnowCriticalIdentity.c','Tests/PreparedStartupServicesChecks.c','jsnow/Compiler/PreparePE.py','jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedWin32.c']
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n)for n in names},'priorNativeReceiptSHA256':sha(a.prior_run/'receipt.json'),'backendChange':{'before':before,'after':after},'allOtherBackendCodeUnchanged':True,'changedServiceWasReachedByGTA':False,'commands':[],'cases':[],'gameplayQualified':False,'phoneUsed':False}
    for n in names:
        t=out/'sources'/n;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes((ROOT/n).read_bytes())
    (out/'PriorPreparedWin32.c').write_bytes(old.read_bytes())
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW CRITICAL IDENTITY sole sequential lane '+out.name+'\n')
    def run(cmd,name):
        cmd=list(map(str,cmd));proof['commands'].append(cmd);r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=90)
        (out/(name+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout
    try:
        compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        flags=['-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows']
        services=[ROOT/'jsnow/Windows'/n for n in ['PreparedPE.c','PreparedGDI.c','PreparedText.m']]
        fw=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for name,old_backend,bad in [('old-owner',True,False),('current-owner',False,False),('unowned-leave',False,True)]:
            pe=out/(name+'.exe');run([compiler,'-O0','-fno-builtin','-nostdlib','-Wl,--entry,CriticalIdentityMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',*(['-DJN_UNOWNED_LEAVE=1']if bad else []),ROOT/'Tests/Fixtures/JsnowCriticalIdentity.c','-lkernel32','-o',pe],name+'-pe')
            folder=out/(name+'-prepared');prepare(pe,a.decoder.resolve(),folder,backend_imports=True,partial=True)
            exe=out/(name+'-native');run(['xcrun','clang',*flags,folder/'PreparedProgram.c',out/'PriorPreparedWin32.c'if old_backend else ROOT/'jsnow/Windows/PreparedWin32.c',*services,ROOT/'Tests/PreparedStartupServicesChecks.c',*fw,'-o',exe],name+'-build')
            result=json.loads(run([exe],name+'-run'))
            for s in result['sessions']:
                if old_backend:
                    if s['status']or not s['exited']or not s['exitCode']:raise ValueError('Old-owner mismatch did not reproduce')
                elif bad:
                    if s['status']!=9 or s['exited']:raise ValueError('Invalid leave did not remain rejected')
                elif s['status']or not s['exited']or s['exitCode']:raise ValueError('Actual identity/recursive ownership differs')
            proof['cases'].append({'name':name,'inputSHA256':sha(pe),**result})
        if proof['cases'][0]['inputSHA256']!=proof['cases'][1]['inputSHA256']:raise ValueError('Old/new fixture changed')
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()):raise ValueError('Sources changed')
        proof['status']='CRITICAL_SECTION_OWNER_MATCHES_GUEST_IDENTITY_WITH_ORIGINAL_MISMATCH_AND_REJECTION_PROOFS'
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()}
    except BaseException as e:proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW CRITICAL IDENTITY DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'cases':len(proof['cases']),'sessions':2*len(proof['cases'])}))
if __name__=='__main__':main()
