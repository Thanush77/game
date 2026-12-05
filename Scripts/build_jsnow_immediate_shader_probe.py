#!/usr/bin/env python3
"""Build a separate bounded immediate-constant candidate using verified DXMT objects.

First relink each old wrapper byte-exactly to the sealed compiler binary. This
checks object reuse rather than assuming unrecorded old objects are unchanged.
Does not enable the candidate in production or qualify shader semantics.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args()
    busy={'make','cmake','clang','clang++','ld','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()),'Sole build/run lane occupied'
    parent=a.parent.resolve();old=json.loads((parent/'receipt.json').read_bytes())
    assert old['status']=='MAC_OFFLINE_DXBC_CANDIDATE_COMPILERS_BUILT_NOT_GAMEPLAY'
    for name,digest in old['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for name,digest in old['binarySHA256'].items():assert sha(parent/name)==digest,name
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    names=['Scripts/build_jsnow_immediate_shader_probe.py','jsnow/Bakery/ShaderImmediateResourceBake.cpp']
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        parentReceiptSHA256=sha(parent/'receipt.json'),sourceSHA256={**old['sourceSHA256'],**{n:sha(ROOT/n) for n in names}},
        immediateConstantCandidate=True,commands=[],inputObjectSHA256={},oldCompilerReproduced={},binarySHA256={},
        productionRecipeEnabled=False,shaderSemanticsQualified=False,phoneUsed=False,gameExecuted=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW RESOURCE SHADER CANDIDATE sole sequential build '+out.name+'\n')
    def run(command,name,timeout=120):
        report['commands'].append(command)
        with (out/(name+'.stdout')).open('w') as so,(out/(name+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
    try:
        for target in ('ios','macos'):
            binary=parent/('shader-bake-'+target)
            old_link=next(cmd for cmd in old['commands'] if cmd[-1]==str(binary) and '-o' in cmd)
            for arg in old_link:
                if arg.endswith(('.o','.a')):report['inputObjectSHA256'][arg]=sha(arg)
            # The linker-generated ad-hoc signature includes the output's
            # basename. Preserve it for a meaningful byte-exact relink check.
            reproduced=out/('reproduced-'+target);reproduced.mkdir()
            reproduced_binary=reproduced/binary.name
            reproduce=old_link.copy();reproduce[-1]=str(reproduced_binary)
            run(reproduce,'reproduce-'+target)
            assert sha(reproduced_binary)==old['binarySHA256'][binary.name], 'Old compiler relink differs: '+target
            report['oldCompilerReproduced'][target]=True
            original_object=parent/('wrapper-'+target+'.o')
            compile=next(cmd for cmd in old['commands'] if '-c' in cmd and cmd[-1]==str(original_object)).copy()
            compile[compile.index('-c')+1]=str(ROOT/'jsnow/Bakery/ShaderImmediateResourceBake.cpp')
            compile[compile.index('-MF')+1]=str(out/('wrapper-'+target+'.d'))
            obj=out/('wrapper-'+target+'.o');compile[-1]=str(obj)
            run(compile,'wrapper-'+target)
            link=[str(obj) if arg==str(original_object) else arg for arg in old_link]
            link[-1]=str(out/('resource-bake-'+target));run(link,'link-'+target)
            report['binarySHA256']['resource-bake-'+target]=sha(out/('resource-bake-'+target))
        for name,digest in report['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
        for name,digest in report['inputObjectSHA256'].items():assert sha(name)==digest,name
        report['status']='SEPARATE_SM40_RESOURCE_CANDIDATE_COMPILERS_BUILT_OLD_OBJECTS_RELINK_VERIFIED_NOT_RENDERED'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW RESOURCE SHADER CANDIDATE DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],oldCompilerReproduced=report['oldCompilerReproduced'])))


if __name__=='__main__':main()
