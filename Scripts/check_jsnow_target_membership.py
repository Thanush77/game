#!/usr/bin/env python3
"""Qualify faster target membership against the retained acceptance rule.

This is a small sequential compiler lane. It may coexist with the already
linked startup observer; it never builds another game or drives the phone.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE)
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    manifest_path=BASE/'gta-hash-insert-code-v3/prepared/manifest.json'
    m=json.loads(manifest_path.read_text())
    names=['Scripts/check_jsnow_target_membership.py','Tests/PreparedTargetMembershipChecks.c','Tests/PreparedActualTargetTableChecks.c','Tests/PreparedMemoryProtectionChecks.c']
    names += [str(p.relative_to(ROOT)) for p in (ROOT/'jsnow/Windows').iterdir() if p.suffix in ('.h','.inc') or p.name=='PreparedPE.c']
    names=sorted(names);out.mkdir(exist_ok=False)
    report=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},manifestSHA256=sha(manifest_path),
        commands=[],checks=[],phoneUsed=False,gameplayQualified=False,gameSemanticsChanged=False,
        codeByteAndExecuteGuardsRetained=True,unsortedTablesRetainLinearMembership=True)
    for n in names:
        target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
    def run(cmd,label):
        cmd=list(map(str,cmd));report['commands'].append(cmd)
        r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(r.stdout);(out/(label+'.stderr')).write_text(r.stderr);r.check_returncode();return r.stdout
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW MEMBERSHIP sequential small-core qualification '+out.name+'; existing game observer not replaced\n')
    try:
        rows=['#define RETURN_COUNT '+str(len(m['returnSites'])),'#define CODE_COUNT '+str(len(m['operations']))]
        from jsnow_post_stop_requests import TITLE_IMAGE_BASE,TITLE_ORIGINAL_SHA256
        assert m['inputSHA256']==TITLE_ORIGINAL_SHA256
        report['preparedImageBase']=TITLE_IMAGE_BASE
        for name,values in [('actual_returns',m['returnSites']),('actual_code',[TITLE_IMAGE_BASE+int(n) for n in m['operations']])]:
            rows.append('static const uint64_t '+name+'[]={'+','.join('UINT64_C('+str(x)+')'for x in sorted(values))+'};')
        (out/'ActualTargetTables.h').write_text('\n'.join(rows)+'\n')
        w=out/'sources/jsnow/Windows'
        for level in ['O1','O3']:
            flags=['-std=c11','-'+level,'-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',w,'-I',out]
            for mode in ['sorted','unsorted']:
                binary=out/(mode+'-'+level)
                run(['xcrun','clang',*flags,*(['-DJN_UNSORTED_TARGETS=1']if mode=='unsorted'else[]),out/'sources/Tests/PreparedTargetMembershipChecks.c','-o',binary],mode+'-'+level+'-build')
                value=json.loads(run([binary],mode+'-'+level+'-run'));assert value['actualCoreCases']==12 and value['invalidOrChangedTargetsRejected']==4
                report['checks'].append(dict(optimization=level,mode=mode,**value))
            binary=out/('actual-tables-'+level)
            run(['xcrun','clang',*flags,out/'sources/Tests/PreparedActualTargetTableChecks.c','-o',binary],level+'-tables-build')
            report['checks'].append(dict(optimization=level,**json.loads(run([binary],level+'-tables-run'))))
        binary=out/'memory-regression'
        run(['xcrun','clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',w,
             out/'sources/Tests/PreparedMemoryProtectionChecks.c',w/'PreparedPE.c','-o',binary],'memory-build')
        report['memoryRegression']=json.loads(run([binary],'memory-run'))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',w,'-c',w/'PreparedPE.c','-o',out/'core-arm64.o'],'arm64-build')
        assert all(sha(ROOT/n)==v for n,v in report['sourceSHA256'].items())
        report['status']='TARGET_MEMBERSHIP_ACTUAL_CORE_AND_GTA_TABLE_ORACLES_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:report['failure']=type(e).__name__+': '+str(e);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW MEMBERSHIP DONE '+report['status']+' small compiler lane released\n')
    print(report['status'])
if __name__=='__main__':main()
