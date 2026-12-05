#!/usr/bin/env python3
"""Check actual native original-reader units against isolated reference cases."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation',type=Path,required=True)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Build lane occupied')
    observation=args.observation.resolve();prepared=observation/'prepared'
    receipt=json.loads((observation/'receipt.json').read_text());manifest=json.loads((prepared/'manifest.json').read_text())
    reference=json.loads((args.reference/'receipt.json').read_text())
    if reference['status']!='ORIGINAL_READER_TAIL_CROSSING_SENTINEL_AND_INVALID_INPUT_VERIFIED_NOT_GAMEPLAY':raise ValueError('Verified fixture reference required')
    if reference['observationReceiptSHA256']!=sha(observation/'receipt.json'):raise ValueError('Reference observation changed')
    if sha(prepared/'manifest.json')!=receipt['manifestSHA256']:raise ValueError('Manifest changed')
    for n,h in {**manifest['translationUnits'],**manifest['binaryAssets']}.items():
        if sha(prepared/n)!=h:raise ValueError('Prepared asset changed: '+n)
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    tracked=['Tests/PreparedStartupReaderChecks.c','Scripts/check_jsnow_startup_reader.py','jsnow/Windows/PreparedPE.c',
        'jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedAddressSpace.h','jsnow/Windows/PreparedCallbacks.h']
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in tracked},'commands':[],
        'referenceReceiptSHA256':sha(args.reference/'receipt.json'),'observationReceiptSHA256':sha(observation/'receipt.json'),
        'gameSHA256':receipt['gameSHA256'],'phoneUsed':False,'originalGameRun':False,'gameplayQualified':False}
    def byte_array(value,length=None):
        values=list(value)
        if length is not None:values+=([0]*(length-len(values)))
        return '{'+','.join(map(str,values))+'}'
    config=['typedef struct {uint8_t output[4];uint32_t pair[2],consumed;uint64_t cursor;unsigned returned;} Expected;',
        'typedef struct {uint8_t data[4096],table[128];unsigned table_bytes,first_header,first_length,request_bytes,seventh_argument,requests,bad_source,readonly_output;Expected expected[3];} ReaderCase;',
        '#define CASE_COUNT '+str(len(reference['cases'])),'static const ReaderCase cases[]={']
    def encoded(value):
        b=bytearray()
        while value>=128:b.append((value&127)|128);value>>=7
        b.append(value);return b
    for case in reference['cases']:
        data=bytearray(4096);table=bytearray();previous=0;ranges=[bytes.fromhex(h) for h in case['inputRanges']]
        for i,part in enumerate(ranges):
            offset=32+i*64;data[offset:offset+len(part)]=part;table.extend(encoded(offset-previous));table.extend(encoded(len(part)));previous=offset+len(part)
        table.extend(encoded((0xffffffff-previous)&0xffffffff));expected=[]
        for value in case['outputs']:
            expected.append('{'+','.join([byte_array(bytes.fromhex(value['output'])),byte_array(value['descriptor']),str(value['consumed']),f'UINT64_C({int(value["cursor"],16)})',str(int(value['returned']))])+'}')
        config.append('{'+','.join([byte_array(data),byte_array(table),str(len(table)),str(len(encoded(32))+len(encoded(len(ranges[0])))),str(len(ranges[0])),str(case['requestBytes']),str(case['padArgument']),str(len(expected)),str(int(case['name']=='bad-source')),str(int(case['name']=='readonly-output')),'{'+','.join(expected)+'}'])+'},')
    config+=['};'];(out/'reader-cases.h').write_text('\n'.join(config)+'\n')
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW ORIGINAL READER sole sequential clang '+out.name+'\n')
    def run(command,name):
        command=list(map(str,command));proof['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(name+'.log')).write_text(result.stdout+result.stderr);result.check_returncode();return result.stdout
    try:
        for n in tracked:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        flags=['-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',ROOT/'jsnow/Windows','-I',out]
        objects=[]
        for name in manifest['translationUnits']:
            obj=out/(Path(name).stem+'.o');options=flags if Path(name).suffix!='.S' else ['-Wa,-I'+str(prepared)]
            run(['xcrun','clang',*options,'-c',prepared/name,'-o',obj],Path(name).stem);objects.append(obj)
        run(['xcrun','clang',*flags,ROOT/'Tests/PreparedStartupReaderChecks.c',*objects,'-o',out/'reader-checks'],'build')
        proof['result']=json.loads(run([out/'reader-checks'],'run'))
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()):raise ValueError('Sources changed')
        proof['status']='ACTUAL_NATIVE_ORIGINAL_READER_MATCHES_ISOLATED_REFERENCE_NOT_GAMEPLAY'
        proof['artifactSHA256']={n:sha(out/n) for n in ['reader-cases.h','reader-checks','build.log','run.log']}
    except BaseException as error:
        proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW ORIGINAL READER DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'result':proof['result']}))


if __name__=='__main__':main()
