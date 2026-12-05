#!/usr/bin/env python3
"""Compare source-bound original startup controls and validate added call observations."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
ROOT=Path(__file__).resolve().parents[1]

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
def check(path,current=False):
    proof=load(path)
    if proof.get('failure') or proof['status']=='INCOMPLETE':raise ValueError('Incomplete proof: '+str(path))
    for name,digest in proof['sourceSHA256'].items():
        archived=path.parent/'sources'/name
        if archived.exists() and sha(archived)!=digest:raise ValueError('Archived source changed: '+name)
        if current and sha(ROOT/name)!=digest:raise ValueError('Current source changed: '+name)
    for name,digest in proof.get('artifactsSHA256',{}).items():
        if sha(path.parent/name)!=digest:raise ValueError('Artifact changed: '+name)
    return proof

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['prior','current','module-checks','observer-checks','native-checks','schema-checks','output']:
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    prior=check(args.prior);current=check(args.current,True)
    module=check(args.module_checks,True);observer=check(args.observer_checks,True)
    native=check(args.native_checks,True);schema=check(args.schema_checks,True)
    old,new=prior['result'],current['result']
    if (current['gameSHA256']!=prior['gameSHA256'] or current['manifestSHA256']!=prior['manifestSHA256'] or
        current['profileDeadlineSeconds']!=prior['profileDeadlineSeconds'] or load(args.current.parent/'reentry.log')!=new):
        raise ValueError('Original input, preparation, deadline or raw result changed')
    for name in ['status','nativeInstructions','interpreterInstructions','apiCalls','resumeAddress','instructionCeiling','targetInstructions']:
        if old[name]!=new[name]:raise ValueError('Original startup control changed: '+name)
    if (new['status']!=9 or new['resumeAddress']!='0x141816c2a' or new['apiTraceTruncated'] or
        not current['all41NativeBaselineStatesAndAPIsMatch'] or not current['correctedEntryFirstWriteMeaningfulStateMatches'] or
        any(current[k] for k in ['gameFilePatched','guestCheckpointRestored','originalGuestInstructionsSkipped'])):
        raise ValueError('Unexpected startup boundary/qualification')
    if current['observerChecksReceiptSHA256']!=sha(args.observer_checks):raise ValueError('Observer proof not pinned')
    for name in ['jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h']:
        if current['sourceSHA256'][name]!=prior['sourceSHA256'][name]:raise ValueError('Production runtime changed: '+name)
    prepared=ROOT/'Reports/local/jsnow-m6-20261105/gta-reentry-code-version-v11/prepared'
    if sha(prepared/'manifest.json')!=current['manifestSHA256']:raise ValueError('Prepared manifest changed')
    manifest=load(prepared/'manifest.json');imports={v['function']:v for v in manifest['imports'].values()}
    trace=new['apiTrace'];readable=0;unavailable=0
    if len(trace)!=new['apiCalls'] or len(trace)!=len(old['apiTrace']):raise ValueError('Incomplete call sequence')
    for previous,call in zip(old['apiTrace'],trace):
        for field in ['ip','library','function','handled','inputString','lastErrorBefore','lastErrorAfter','lastErrorBeforeReadable','lastErrorAfterReadable']:
            if previous.get(field)!=call.get(field):raise ValueError('Prior API control/name/error changed: '+field)
        number=int(call['target'],16)-0x7fff00000000;entry=imports.get(number)
        if (call['nameSource']!='import' or call['nativeLookupCall'] or call['nativeModule']!='0x0' or
            not entry or call['function']!=entry['name'] or call['library']!=entry['library']):
            raise ValueError('Unexpected body invocation or incorrect target provenance')
        rsp=int(call['stackPointer'],16);slots=call['stackArgumentSlots']
        if len(slots)!=2:raise ValueError('Missing candidate stack slots')
        for position,slot in zip([5,6],slots):
            if slot['position']!=position or slot['overflow'] or int(slot['address'],16)!=rsp+8*position:
                raise ValueError('Incorrect backend-entry stack-slot address')
            if slot['readable']:
                if not isinstance(slot['value'],str) or not 0<=int(slot['value'],16)<=0xffffffffffffffff:raise ValueError('Invalid readable slot')
                readable+=1
            else:
                if slot['value'] is not None:raise ValueError('Unavailable slot fabricated a value')
                unavailable+=1
    image=(args.module_checks.parent/'kernel32-jsnow.dll').read_bytes()
    functions,names,ordinals=struct.unpack_from('<III',image,0x2000+28);count=struct.unpack_from('<I',image,0x2000+24)[0]
    exports={}
    for i in range(count):
        start=struct.unpack_from('<I',image,names+4*i)[0];end=image.index(b'\0',start)
        ordinal=struct.unpack_from('<H',image,ordinals+2*i)[0]
        exports[image[start:end].decode('ascii')]=0x76000000+struct.unpack_from('<I',image,functions+4*ordinal)[0]
    lookups=0
    for call in trace:
        if call['function']=='GetProcAddress' and call['handled']:
            name=bytes.fromhex(call['inputString']['hex'])[:-1].decode('ascii')
            if int(call['raxAfter'],16)!=exports[name]:raise ValueError('Handled lookup return differs from module')
            lookups+=1
    last=trace[-1];name=bytes.fromhex(last['inputString']['hex'])
    if name!=b'FreeLibraryWhenCallbackReturns\0' or last['handled'] or last['raxBefore']!=last['raxAfter']:
        raise ValueError('Wrong actual callback-release lookup boundary')
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    columns=['call','ip','target','nameSource','library','function','arguments','stackPointer','stackArgumentSlots','handled','raxBefore','raxAfter','inputString']
    table=out/'actual-api-trace.tsv';table.write_text('\t'.join(columns)+'\n'+''.join('\t'.join(json.dumps(c.get(k),separators=(',',':')) for k in columns)+'\n' for c in trace))
    source=Path(__file__).resolve();(out/source.name).write_bytes(source.read_bytes())
    result={'status':'READ_ONLY_NATIVE_CALL_AND_STACK_OBSERVATION_PRESERVES_ORIGINAL_STARTUP_BOUNDARY_NOT_FURTHER_GAMEPLAY',
            'sourceSHA256':{str(source.relative_to(ROOT)):sha(source)},'currentReceiptSHA256':sha(args.current),'priorReceiptSHA256':sha(args.prior),
            'observerReceiptSHA256':sha(args.observer_checks),'nativeChecksReceiptSHA256':sha(args.native_checks),'schemaChecksReceiptSHA256':sha(args.schema_checks),
            'moduleReceiptSHA256':sha(args.module_checks),'apiTraceTSVSHA256':sha(table),'apiCalls':len(trace),'handledServices':sum(bool(c['handled']) for c in trace),
            'nativeCounter':new['nativeInstructions'],'nativeCounterDelta':new['nativeInstructions']-old['nativeInstructions'],
            'candidateStackSlotsReadable':readable,'candidateStackSlotsUnavailable':unavailable,'handledExportLookupsChecked':lookups,
            'nextRequestedExport':name[:-1].decode('ascii'),'finalPC':new['resumeAddress'],
            'finalRegisterFieldsEqualPrior':[a==b for a,b in zip(new['sliceSamples'][-1]['registers'],old['sliceSamples'][-1]['registers'])],
            'finalFlagsEqualPrior':new['sliceSamples'][-1]['flags']==old['sliceSamples'][-1]['flags'],
            'productionRuntimeUnchanged':True,'limitsUnchanged':True,'furtherStartupProgress':False,'newGTAFunctionBodyInvoked':False,
            'wholeCPUOrWindowsOracle':False,'gameplayQualified':False,'phoneGameRun':False,'fpsQualified':False,'longSessionHeatQualified':False}
    (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['status','apiCalls','candidateStackSlotsReadable','candidateStackSlotsUnavailable','nextRequestedExport']}))

if __name__=='__main__':main()
