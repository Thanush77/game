#!/usr/bin/env python3
"""Compare original startup instructions with an independent, API-conditioned CPU.

Uses existing local Unicorn only as a diagnostic oracle, not the product runtime.
No claim of independent Windows loading, API semantics, full traces or gameplay.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Build lane occupied')
    import unicorn
    package=Path(unicorn.__file__).parent
    observation=args.observation.resolve();receipt=json.loads((observation/'receipt.json').read_text())
    if receipt['status']!='ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED':raise ValueError('Complete original observation required')
    prepared=observation/'prepared';manifest=json.loads((prepared/'manifest.json').read_text())
    if sha(prepared/'manifest.json')!=receipt['manifestSHA256']:raise ValueError('Manifest changed')
    for name,digest in {**manifest['translationUnits'],**manifest['binaryAssets']}.items():
        if sha(prepared/name)!=digest:raise ValueError('Prepared asset changed: '+name)
    result=receipt['result'];calls=result['apiTrace'];samples=result['sliceSamples'];image_bytes=manifest['imageBytes']
    if result['apiTraceTruncated'] or len(calls)!=result['apiCalls'] or not samples:raise ValueError('Complete API/snapshot data required')
    if not 1<=result['instructionCeiling']<=64000000 or samples[-1]['instructions']!=result['instructionCeiling']:raise ValueError('Bounded complete budget observation required')
    if manifest['tls']['callbacks']:raise ValueError('TLS callback replay is not implemented')
    for call in calls:
        if call['function'] not in {'GetSystemInfo','VirtualQuery','VirtualProtect'} or not call['handled']:raise ValueError('Only observed handled query/protect profile supported')
        if not call['lastErrorBeforeReadable'] or not call['lastErrorAfterReadable']:raise ValueError('Readable error cells required')
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Tests/PreparedStartupReference.c','Scripts/check_jsnow_startup_reference.py']
    dylib=package/'lib/libunicorn.2.dylib';headers=package/'include/unicorn'
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in names},'commands':[],
        'observationReceiptSHA256':sha(observation/'receipt.json'),'manifestSHA256':receipt['manifestSHA256'],
        'gameSHA256':receipt['gameSHA256'],'engine':'Unicorn','engineVersion':unicorn.__version__,
        'librarySHA256':sha(dylib),'headerSHA256':{p.name:sha(p) for p in headers.glob('*.h')},
        'independentWindowsAPIs':False,'independentWindowsLoader':False,'phoneUsed':False,'gameplayQualified':False}
    def u(value):return 'UINT64_C('+str(int(value,16) if isinstance(value,str) else value)+')'
    def array(values):return '{'+','.join(u(v) for v in values)+'}'
    def window(value):
        data=bytes.fromhex(value['hex'])
        if value['bytes']>384 or (value['readable'] and value['bytes']!=len(data)):raise ValueError('Invalid window')
        return '{'+','.join([u(value['address']),str(value['bytes']),str(int(value['readable'])),'{'+(','.join(map(str,data)) or '0')+'}'])+'}'
    imports=manifest['imports']
    def target(call):
        found={0x7fff00000000+entry['function'] for entry in imports.values() if entry['name']==call['function'] and entry['library']==call['library']}
        if len(found)!=1:raise ValueError('Ambiguous API gateway')
        return found.pop()
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW STARTUP CPU REFERENCE sole sequential clang '+out.name+'\n')
    def run(command,name,timeout=45):
        command=list(map(str,command));proof['commands'].append(command)
        p=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
        (out/(name+'.log')).write_text(p.stdout+p.stderr);p.check_returncode();return p.stdout
    try:
        for name in names:
            copy=out/'sources'/name;copy.parent.mkdir(parents=True,exist_ok=True);copy.write_bytes((ROOT/name).read_bytes())
        generated=(prepared/'PreparedProgram.c').read_text()
        match=re.search(r'const JNPreparedSection jn_prepared_sections\[\]=\{(.*?)\};',generated)
        if not match:raise ValueError('Sealed section declarations unavailable')
        sections=json.loads('['+match[1].replace('{','[').replace('}',']')+']')
        config=[f'#define IMAGE_BASE {u(0x140000000)}',f'#define IMAGE_BYTES {image_bytes}',f'#define MAPPED_BYTES {(image_bytes+4095)&~4095}',
            f'#define ENTRY_ADDRESS {u(0x140000000+manifest["entryRVA"])}',f'#define INSTRUCTION_CEILING {u(result["instructionCeiling"])}',
            f'#define SAMPLE_COUNT {len(samples)}',f'#define CALL_COUNT {len(calls)}',f'#define IMPORT_COUNT {len(imports)}',f'#define SECTION_COUNT {len(sections)}',
            f'#define TLS_TEMPLATE {manifest["tls"]["templateRVA"]}',f'#define TLS_BYTES {manifest["tls"]["bytes"]}',f'#define TLS_INDEX {manifest["tls"]["indexRVA"]}']
        config+=['static const Section sections[]={'+','.join('{'+','.join(map(str,s))+'}' for s in sections)+'};',
            'static const Import imports[]={'+','.join('{'+str(rva)+','+str(entry['function'])+'}' for rva,entry in imports.items())+'};']
        config+=['static const Sample samples[]={'+','.join('{'+','.join([u(s['instructions']),u(s['apiCalls']),u(s['ip']),array(s['registers']),str(s['flags']),window(s['stackMemory']),'{'+','.join(window(w) for w in s['imageProbes'])+'}'])+'}' for s in samples)+'};']
        config+=['static const Call calls[]={'+','.join('{'+','.join([u(target(c)),u(c['ip']),array(c['arguments']),u(c['raxBefore']),u(c['raxAfter']),str(c['lastErrorBefore']),str(c['lastErrorAfter']),str(int(c['function']=='VirtualProtect')),window(c['outputBefore']),window(c['outputAfter'])])+'}' for c in calls)+'};']
        (out/'reference-config.h').write_text('\n'.join(config)+'\n')
        run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',package/'include','-I',out,
            ROOT/'Tests/PreparedStartupReference.c',dylib,'-Wl,-rpath,'+str(dylib.parent),'-o',out/'reference'],'build')
        negative=json.loads(run([out/'reference',prepared/'PreparedImage.bin','negative-sample'],'negative'))
        if negative['failure']!='register-difference' or negative['instructions']!=samples[0]['instructions'] or negative['finished']:raise ValueError('Expected-state mismatch detector did not reject')
        proof['negativeMismatchRejected']=True
        proof['result']=json.loads(run([out/'reference',prepared/'PreparedImage.bin'],'reference'))
        r=proof['result']
        proof['status']='CONDITIONED_CPU_SNAPSHOTS_MATCH_NOT_WINDOWS_OR_GAMEPLAY' if r['finished'] and not r['failure'] and not r['emulatorError'] and r['matchedSnapshots']==len(samples) else 'CONDITIONED_CPU_REFERENCE_STOPPED_FOR_INVESTIGATION'
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()) or sha(dylib)!=proof['librarySHA256']:raise ValueError('Source/library changed')
        proof['artifactSHA256']={name:sha(out/name) for name in ['reference-config.h','reference','build.log','negative.log','reference.log']}
    except BaseException as error:
        proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW STARTUP CPU REFERENCE DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'result':proof['result']}))


if __name__=='__main__':main()
