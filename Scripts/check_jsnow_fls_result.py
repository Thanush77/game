#!/usr/bin/env python3
"""Assess actual GTA export lookups separately from FLS API invocation."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
def check(path,current=False):
    r=load(path)
    if r.get('failure'):raise ValueError('Failed input '+str(path))
    for n,h in r.get('sourceSHA256',{}).items():
        if sha(path.parent/'sources'/n)!=h or (current and sha(ROOT/n)!=h):raise ValueError('Source changed '+n)
    for n,h in r.get('artifactsSHA256',{}).items():
        if sha(path.parent/n)!=h:raise ValueError('Artifact changed '+n)
    for n,h in r.get('reusedTranslationObjectsSHA256',{}).items():
        if sha(Path(n))!=h:raise ValueError('Reused object changed '+n)
    return r
def observed_name(call):
    s=call['inputString'];raw=bytes.fromhex(s['hex'])
    if s['unitBytes']!=1 or not s['terminated'] or s['inaccessible'] or s['truncated'] or s['ordinal'] or raw[-1:]!=b'\0':
        raise ValueError('Incomplete actual export argument')
    return raw[:-1].decode('ascii')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['prior','current','fls-checks','module-checks','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();old=check(a.prior);now=check(a.current,True);fls=check(a.fls_checks,True);module=check(a.module_checks,True)
    if now.get('flsChecksReceiptSHA256')!=sha(a.fls_checks) or now.get('builtinModuleChecksReceiptSHA256')!=sha(a.module_checks):
        raise ValueError('Actual replay does not pin these component checks')
    if fls['status']!='NULL_CALLBACK_FLS_STORAGE_LIFECYCLE_EXHAUSTION_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY' or module.get('builtinExportCount')!=31:
        raise ValueError('Wrong FLS/module qualification')
    before,after=old['result'],now['result']
    if load(a.current.parent/'reentry.log')!=after:raise ValueError('Actual raw result differs')
    if old['gameSHA256']!=now['gameSHA256'] or sha(ROOT/'Reports/local/gta-readiness/GTA5.exe')!=now['gameSHA256']:
        raise ValueError('Original executable changed')
    if old['manifestSHA256']!=now['manifestSHA256'] or before['instructionCeiling']!=after['instructionCeiling'] or old['profileDeadlineSeconds']!=now['profileDeadlineSeconds']:
        raise ValueError('Prepared program or limits changed')
    if not now['all41NativeBaselineStatesAndAPIsMatch'] or not now['correctedEntryFirstWriteMeaningfulStateMatches'] or after['targetInstructions']!=before['targetInstructions']:
        raise ValueError('Verified prefix changed')
    if any(now[n] for n in ['gameFilePatched','guestCheckpointRestored','originalGuestInstructionsSkipped']) or after['interpreterInstructions']:
        raise ValueError('Original execution contract changed')
    if len(after['apiTrace'])!=38 or after['apiCalls']!=38 or after['apiTraceTruncated']:
        raise ValueError('Unexpected or incomplete actual export sequence')
    for b,c in zip(before['apiTrace'][:33],after['apiTrace'][:33]):
        if any(b[n]!=c[n] for n in ['ip','function','library','handled']):raise ValueError('Earlier API control path changed')
    image=(a.module_checks.parent/'kernel32-jsnow.dll').read_bytes()
    functions,names,ordinals=struct.unpack_from('<III',image,0x2000+28);count=struct.unpack_from('<I',image,0x2000+24)[0]
    exports={}
    for i in range(count):
        name=struct.unpack_from('<I',image,names+i*4)[0];end=image.index(b'\0',name)
        index=struct.unpack_from('<H',image,ordinals+i*2)[0];rva=struct.unpack_from('<I',image,functions+index*4)[0]
        exports[image[name:end].decode('ascii')]=0x76000000+rva
    wanted=['FlsAlloc','FlsFree','FlsGetValue','FlsSetValue'];actual=after['apiTrace'][33:37]
    if [observed_name(c) for c in actual]!=wanted:raise ValueError('Wrong actual FLS export names')
    for c in actual:
        if c['function']!='GetProcAddress' or not c['handled'] or int(c['raxAfter'],16)!=exports[observed_name(c)] or c['arguments'][0]!='0x76000000' or c['lastErrorBefore']!=c['lastErrorAfter']:
            raise ValueError('FLS lookup did not return its qualified module entry')
    rejected=after['apiTrace'][-1];next_name=observed_name(rejected)
    if rejected['function']!='GetProcAddress' or rejected['handled'] or after['status']!=9 or rejected['raxBefore']!=rejected['raxAfter'] or rejected['lastErrorBefore']!=rejected['lastErrorAfter']:
        raise ValueError('Next unknown feature did not stop conservatively')
    if any(c['function'] in wanted for c in after['apiTrace']):raise ValueError('Assessment must be revised if FLS itself executes')
    final=after['sliceSamples'][-1]
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    source=Path(__file__).resolve();(out/source.name).write_bytes(source.read_bytes())
    proof={'status':'ACTUAL_ORIGINAL_FOUR_FLS_EXPORTS_RESOLVE_TO_IMPLEMENTED_ENTRIES_NEXT_REQUEST_CAPTURED_NOT_GAMEPLAY',
           'assessmentSourceSHA256':sha(source),'priorReceiptSHA256':sha(a.prior),'currentReceiptSHA256':sha(a.current),
           'flsChecksReceiptSHA256':sha(a.fls_checks),'moduleChecksReceiptSHA256':sha(a.module_checks),
           'observedLookups':actual,'nextActualLookup':rejected,'nextRequestedExport':next_name,
           'nativeCounter':after['nativeInstructions'],'nativeCounterDelta':after['nativeInstructions']-before['nativeInstructions'],
           'postRewriteCounter':now['postEntryNativeInstructions'],'apiAttempts':after['apiCalls'],'handledServices':sum(bool(c['handled']) for c in after['apiTrace']),
           'finalPC':after['resumeAddress'],'finalStatus':after['status'],'finalRegisters':final['registers'],'finalFlags':final['flags'],
           'finalStack':final['stackMemory'],'flsAPIActuallyInvokedInGTA':False,'flsStorageIndependentlyComponentQualified':True,
           'allActualReturnedAddressesMatchParsedQualifiedModule':True,'limitsUnchanged':True,
           'windowsStartupOrAPIOracle':False,'startupComplete':False,'graphicsInitialized':False,'gameplayQualified':False,
           'phoneRuntimeUsed':False,'fpsQualified':False,'longSessionHeatQualified':False}
    (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({k:proof[k] for k in ['status','nextRequestedExport','nativeCounter','apiAttempts','handledServices']}))
if __name__=='__main__':main()
