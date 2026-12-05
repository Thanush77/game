#!/usr/bin/env python3
"""Reuse owned, previously qualified EXE/DLL fixtures with the new real core."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
OLD=ROOT/'Reports/local/jsnow-m6-20261105/multi-image-v6'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,required=True)
    out=ap.parse_args().output.resolve();out.relative_to(BASE)
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    old=json.loads((OLD/'receipt.json').read_text())
    assert old['status']=='FIXED_BASE_EXE_AND_TWO_DLLS_SHARED_PROCESS_GUARDED_CALLS_VERIFIED_NOT_AUTOMATIC_LOADER_OR_GTA'
    name='Tests/PreparedMultiImageChecks.c';original=(ROOT/name).read_text();assert sha(ROOT/name)==old['sourceSHA256'][name]
    before='''static void map(JNPreparedSession *s,const JNPreparedImageProgram *p) {
    assert(!jn_prepared_image_map(s,p,p->original,p->original_bytes));
}'''
    after='''static void map(JNPreparedSession *s,const JNPreparedImageProgram *p) {
#ifdef JN_REVERSE_LIBRARY_RETURNS
    static JNPreparedImageProgram reversed[2];static uint64_t returns[2][4];
    unsigned which=p->base==jn_leaf_program.base ? 0:1;
    assert(p->base==jn_leaf_program.base || p->base==jn_upper_program.base);assert(p->return_count==4);
    reversed[which]=*p;
    for(size_t i=0;i<4;i++)returns[which][i]=p->return_sites[3-i];
    reversed[which].return_sites=returns[which];p=reversed+which;
#endif
    assert(!jn_prepared_image_map(s,p,p->original,p->original_bytes));
    JNPreparedMappedImage *mapped=library_at(&s->cpu,p->base);assert(mapped && mapped->program==p);
#ifdef JN_REVERSE_LIBRARY_RETURNS
    assert(!mapped->returns_sorted);
#else
    assert(mapped->returns_sorted);
#endif
}'''
    assert original.count(before)==1
    derived=original.replace(before,after);assert derived.replace(after,before)==original
    names=[str(p.relative_to(ROOT))for p in (ROOT/'jsnow/Windows').iterdir()if p.suffix in ['.h','.inc','.c','.m']]
    names += ['Scripts/check_jsnow_target_membership_images.py',name]
    out.mkdir(exist_ok=False)
    report=dict(status='INCOMPLETE',previousQualificationSHA256=sha(OLD/'receipt.json'),sourceSHA256={n:sha(ROOT/n)for n in names},
        commands=[],runs=[],fixtureOnlyReturnTableOrderChanged=True,gameExecuted=False,phoneUsed=False)
    for n in names:
        dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
    test=out/'sources'/name;test.write_text(derived);report['derivedFixtureSHA256']=sha(test)
    def run(cmd,label):
        cmd=list(map(str,cmd));report['commands'].append(cmd)
        r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(r.stdout);(out/(label+'.stderr')).write_text(r.stderr);r.check_returncode();return r.stdout
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW MEMBERSHIP IMAGE sequential small fixture lane '+out.name+'\n')
    try:
        fixtures={};report['legacyDescriptorTailDerivations']=[]
        for label in ['leaf','upper','root']:
            source=OLD/(label+'-prepared');dest=out/'fixtures'/(label+'-prepared');dest.parent.mkdir(exist_ok=True)
            subprocess.run(['cp','-pcR',source,dest],check=True)
            for path in source.glob('*.c'):
                assert sha(path)==old['artifactsSHA256'][str(path.relative_to(OLD))]
                target=dest/path.name;fixtures[str(path)]=str(target)
                marker='jn_'+label+'_execute};'
                text=target.read_text()
                if marker in text:
                    assert label!='root' and text.count(marker)==1
                    # Old version1 descriptors predate the optional TLS tail.
                    # Make its existing C zero-initialization explicit; retain
                    # all fixture instructions and data, with -Werror enabled.
                    target.write_text(text.replace(marker,'jn_'+label+'_execute,{0}};'))
                    report['legacyDescriptorTailDerivations'].append(dict(source=str(path),originalSHA256=sha(path),derivedSHA256=sha(target)))
        assert {Path(x['source']).relative_to(OLD).as_posix()for x in report['legacyDescriptorTailDerivations']}=={
            'leaf-prepared/PreparedProgram.c','leaf-prepared/PreparedEntry.c','upper-prepared/PreparedProgram.c'}
        graphics={}
        for source in ['PreparedGDI.c','PreparedText.m']:
            rel='jsnow/Windows/'+source;assert sha(ROOT/rel)==old['sourceSHA256'][rel]
            target=out/(Path(source).stem+'.o');graphics[str(OLD/target.name)]=str(target)
            run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-sanitize-recover=undefined','-fno-omit-frame-pointer','-I',out/'sources/jsnow/Windows',
                '-c',out/'sources'/rel,'-o',target],source+'-build')
        for level in ['O1','O3']:
            baseline=next(v for v in old['runs']if v['optimization']==level)
            template=next(c for c in old['commands']if str(ROOT/name)in c and '-'+level in c)
            for order in ['sorted','reversed']:
                command=[]
                for arg in template:
                    if arg==str(ROOT/name):arg=str(test)
                    elif arg==str(ROOT/'jsnow/Windows'):arg=str(out/'sources/jsnow/Windows')
                    elif arg==str(OLD/('check-'+level)):arg=str(out/(order+'-'+level))
                    elif arg in graphics:arg=graphics[arg]
                    elif arg in fixtures:arg=fixtures[arg]
                    elif arg.endswith(('.c','.o'))and str(OLD)in arg:
                        path=Path(arg);assert sha(path)==old['artifactsSHA256'][str(path.relative_to(OLD))]
                    command.append(arg)
                if order=='reversed':command[2:2]=['-DJN_REVERSE_LIBRARY_RETURNS=1']
                run(command,order+'-'+level+'-build')
                got=json.loads(run([out/(order+'-'+level)],order+'-'+level+'-run'))
                assert got=={k:v for k,v in baseline.items()if k!='optimization'}
                report['runs'].append(dict(order=order,optimization=level,**got))
        assert all(sha(ROOT/n)==v for n,v in report['sourceSHA256'].items())
        report['status']='TARGET_MEMBERSHIP_REAL_EXE_TWO_DLLS_SORTED_AND_REVERSED_RETURNS_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:report['failure']=type(e).__name__+': '+str(e);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW MEMBERSHIP IMAGE DONE '+report['status']+' small compiler lane released\n')
    print(report['status'])
if __name__=='__main__':main()
