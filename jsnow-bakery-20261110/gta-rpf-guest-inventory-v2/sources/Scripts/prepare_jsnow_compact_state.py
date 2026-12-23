#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare/check a smaller scalar transaction copy for the local GTA baker.

Only a closed generated function shape is specialized. Code bytes, guards,
budgets, memory accesses and publications are retained verbatim. Unknown
shapes keep the original implementation. No candidate can enter the startup
builder until its differential checks finish; actual core/function proofs
remain mandatory in that builder.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BLOCK=re.compile(r'static __attribute__\(\(noinline\)\) int (block_prepared_[a-z0-9]+)\(JNPreparedCPU \*out\) \{\n.*?\n\}',re.S)
DECL=re.compile(r'    JNPreparedCPU local=\*out,\*s=&local;(uint64_t start=s->ip,next=start\+\d+;int accepted=0;)')
CALLS={'if','separate_view','memory','read32','read64','write32','write64','alu32','alu64','shift32','shift64','condition','UINT64_C'}

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_bytes())


def project(body):
    name=body.split(' int ',1)[1].split('(',1)[0]
    declaration=DECL.search(body)
    calls=set(re.findall(r'\b([A-Za-z_]\w*)\s*\(',body))-{name,'__attribute__','noinline'}
    fields=set(re.findall(r's->([A-Za-z_]\w*)',body))
    # Reject any future local-state use that is not the one declaration. The
    # closed helpers either consume flags or call the context-only memory core.
    if not declaration or calls-CALLS or fields-{'reg','ip','flags','completed'}:
        return body,None
    rest=body[:declaration.start()]+body[declaration.end():]
    if re.search(r'\blocal\b',rest):return body,None
    uses=list(re.finditer(r's->reg\[(\d+)\]',body))
    if len(uses)!=len(re.findall(r's->reg',body)):return body,None
    registers=sorted({int(match[1])for match in uses})
    assert all(0<=index<16 for index in registers)
    replacement=['    JNPreparedCPU local,*s=&local;',
                 '    local.ip=out->ip;local.flags=out->flags;local.completed=0;local.context=out->context;']
    replacement += [f'    local.reg[{index}]=out->reg[{index}];'for index in registers]
    replacement += ['    '+declaration[1]]
    changed=body[:declaration.start()]+'\n'.join(replacement)+body[declaration.end():]
    # Reversibility is an exact structural proof: every other statement stays.
    assert changed.replace('\n'.join(replacement),declaration[0],1)==body
    return changed,dict(function=name,registers=registers)


def prepare(parent,out):
    proof=read(parent/'receipt.json');manifest=read(parent/'prepared/manifest.json')
    assert proof['status']=='LOCAL_GTA_REACHED_CODE_WINDOW_PREPARED_NOT_EXECUTED' and not proof.get('failure')
    assert sha(parent/'prepared/manifest.json')==proof['manifestSHA256']
    for name,digest in proof['artifactSHA256'].items():assert sha(parent/name)==digest,name
    for name,digest in proof['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    core=(ROOT/'jsnow/Windows/PreparedPE.c').read_text()
    memory=core.split('uint8_t *jn_prepared_memory(',1)[1].split('\nint jn_prepared_stop(',1)[0]
    assert set(re.findall(r'cpu->([A-Za-z_]\w*)',memory))=={'context'}
    out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    shutil.copytree(parent/'prepared',out/'prepared')
    checks=out/'checks';checks.mkdir()
    groups=[];all_functions=[];skipped=[]
    for number,path in enumerate(sorted((parent/'prepared').glob('PreparedGroup-*.c'))):
        text=path.read_text()
        assert 'return jn_prepared_memory(state,address,bytes,write);'in text
        matches=list(BLOCK.finditer(text));selected=[]
        for match in matches:
            changed,entry=project(match[0])
            if entry:selected.append((match,changed,entry))
            else:skipped.append(match[1])
        if not selected:continue
        candidate=text
        for match,changed,_ in reversed(selected):candidate=candidate[:match.start()]+changed+candidate[match.end():]
        (out/'prepared'/path.name).write_text(candidate)
        # Test only the changed functions, keeping both complete generated
        # implementations and their original helpers in separate native units.
        prefix=BLOCK.sub('',text.split('\nint prepared_group_',1)[0])
        prefix_fields={}
        for helper in ('alu32','alu64','shift32','shift64'):
            start=re.search(r'\b'+helper+r'\([^\n]*\)\s*\{',prefix)
            assert start,helper
            depth=1;end=start.end()
            while depth:
                if prefix[end]=='{':depth+=1
                elif prefix[end]=='}':depth-=1
                end+=1
            fields=set(re.findall(r'(?:s|state|cpu)->([A-Za-z_]\w*)',prefix[start.end():end]))
            assert fields<={'flags'},(helper,fields)
            prefix_fields[helper]=sorted(fields)
        for kind in ('before','after'):
            bodies=[match[0]if kind=='before'else changed for match,changed,_ in selected]
            # Block names contain RVAs; use actual executable addresses in the
            # test IP to preserve RIP-relative effective address behavior.
            entries=['{UINT64_C(%d),%s}'%(0x140000000+int(entry['function'].split('_')[-1],16),entry['function'])for _,_,entry in selected]
            source=prefix+'\n#include "CompactCases.h"\n'+'\n'.join(bodies)
            source+='\nconst CompactCase compact_'+kind+'_'+str(number)+'[]={'+','.join(entries)+'};\n'
            (checks/f'{kind}-{number}.c').write_text(source)
        groups.append(dict(number=number,count=len(selected),helperFields=prefix_fields))
        all_functions.extend(entry for _,_,entry in selected)
    assert all_functions
    aggregate=(parent/'prepared/PreparedProgram.c').read_text();aggregate_count=0
    def replace(match):
        nonlocal aggregate_count
        changed,entry=project(match[0]);aggregate_count+=entry is not None;return changed
    aggregate=BLOCK.sub(replace,aggregate)
    assert aggregate_count==len(all_functions)
    (out/'prepared/PreparedProgram.c').write_text(aggregate)
    header=['#ifndef JSNOW_COMPACT_CASES_H','#define JSNOW_COMPACT_CASES_H','#include "PreparedPE.h"',
            'typedef struct {uint64_t address;int (*function)(JNPreparedCPU *);} CompactCase;',
            'typedef struct {const CompactCase *before,*after;size_t count;} CompactGroup;']
    definitions=['#include "CompactCases.h"']
    for group in groups:
        for kind in ('before','after'):
            header.append(f'extern const CompactCase compact_{kind}_{group["number"]}[{group["count"]}];')
    header += ['extern const CompactGroup compact_groups[];','extern const unsigned compact_group_count;','#endif']
    definitions += ['const CompactGroup compact_groups[]={'+','.join(
        f'{{compact_before_{group["number"]},compact_after_{group["number"]},{group["count"]}}}'for group in groups)+'};',
        f'const unsigned compact_group_count={len(groups)};']
    (checks/'CompactCases.h').write_text('\n'.join(header)+'\n')
    (checks/'groups.c').write_text('\n'.join(definitions)+'\n')
    manifest['nativeStateProjection']=dict(schema='jsnow.scalar-projection/1',functions=len(all_functions),
        memoryCoreReadsCpuContextOnly=True,helpersReadFlagsOnly=True,unknownShapesRetained=skipped,
        qualificationRequired=True,sourceSHA256=sha(__file__))
    manifest['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
    for name in manifest['translationUnits']:manifest['translationUnits'][name]=sha(out/'prepared'/name)
    (out/'prepared/manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    report={**proof,'status':'COMPACT_STATE_CANDIDATE_PREPARED_NOT_QUALIFIED',
        'preparationParentReceiptSHA256':sha(parent/'receipt.json'),'projectionParentPath':str(parent),
        'manifestSHA256':sha(out/'prepared/manifest.json'),'projectionFunctions':all_functions,
        'projectionGroups':groups,'projectionSkipped':skipped,'sourceSHA256':{**proof['sourceSHA256'],
            str(Path(__file__).resolve().relative_to(ROOT)):sha(__file__),
            'Tests/PreparedCompactStateChecks.c':sha(ROOT/'Tests/PreparedCompactStateChecks.c')}}
    report.pop('artifactSHA256',None)
    store(out,report)


def store(out,report):
    report['artifactSHA256']={str(path.relative_to(out)):sha(path)for path in out.rglob('*')if path.is_file()and path.name!='receipt.json'}
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')


def qualify(out):
    report=read(out/'receipt.json');assert report['status']=='COMPACT_STATE_CANDIDATE_PREPARED_NOT_QUALIFIED'
    for name,digest in report['artifactSHA256'].items():assert sha(out/name)==digest,name
    for name,digest in report['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(line.strip()).name in busy for line in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as stream:stream.write('\nJSNOW compact state candidate sole sequential build lane '+out.name+'\n')
    report['projectionQualification']=dict(status='BUILDING',commands=[],results={})
    try:
        checks=out/'checks'
        for mode,extra in [('sanitized',['-O1','-fsanitize=address,undefined','-fno-sanitize-recover=all']),('optimized',['-O3'])]:
            objects=[]
            for source in sorted(checks.glob('*.c')):
                obj=checks/(mode+'-'+source.stem+'.o')
                command=['xcrun','clang','-std=c11',*extra,'-Wall','-Wextra','-Werror','-I',str(ROOT/'jsnow/Windows'),'-I',str(checks),'-c',str(source),'-o',str(obj)]
                report['projectionQualification']['commands'].append(command)
                subprocess.run(command,cwd=ROOT,check=True,capture_output=True,text=True);objects.append(obj)
            executable=checks/(mode+'-checks')
            command=['xcrun','clang','-std=c11',*extra,'-Wall','-Wextra','-Werror','-I',str(ROOT/'jsnow/Windows'),'-I',str(checks),str(ROOT/'Tests/PreparedCompactStateChecks.c'),*map(str,objects),'-o',str(executable)]
            report['projectionQualification']['commands'].append(command)
            subprocess.run(command,cwd=ROOT,check=True,capture_output=True,text=True)
            result=subprocess.run([str(executable)],cwd=ROOT,check=True,capture_output=True,text=True,timeout=120)
            (checks/(mode+'.stdout')).write_text(result.stdout)
            report['projectionQualification']['results'][mode]=json.loads(result.stdout)
        results=report['projectionQualification']['results'];assert results['sanitized']==results['optimized']
        assert results['sanitized']['cases']==64*len(report['projectionFunctions'])
        report['projectionQualification']['status']='ALL_GENERATED_SCALAR_FUNCTIONS_MATCH_PRIOR_COPY_LAYOUT'
        # This permits only the normal builder, which still performs its actual
        # core/original-function proof before replaying the original entry.
        report['status']='LOCAL_GTA_REACHED_CODE_WINDOW_PREPARED_NOT_EXECUTED'
    except BaseException as error:
        report['projectionQualification']['status']='INCOMPLETE';report['failure']=type(error).__name__+': '+str(error)
        if isinstance(error,subprocess.CalledProcessError):
            (out/'qualification-failure.txt').write_text(str(error.stdout or '')+str(error.stderr or ''))
        raise
    finally:
        store(out,report)
        with lane.open('a')as stream:stream.write('JSNOW compact state candidate DONE '+report['projectionQualification']['status']+' lane released\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--qualify',action='store_true')
    args=parser.parse_args();out=args.output.resolve()
    if args.qualify:
        assert not args.parent;qualify(out)
    else:
        assert args.parent;prepare(args.parent.resolve(),out)
    report=read(out/'receipt.json');print(report['status'])


if __name__=='__main__':main()
