#!/usr/bin/env python3
"""Verify original GTA's handled module lookup and next actual export request."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
def checked(path,current=False):
    r=load(path)
    if r.get('failure'):raise ValueError('Failed input '+str(path))
    for n,h in r.get('sourceSHA256',{}).items():
        if sha(path.parent/'sources'/n)!=h or (current and sha(ROOT/n)!=h):raise ValueError('Source changed '+n)
    for n,h in r.get('artifactsSHA256',{}).items():
        if sha(path.parent/n)!=h:raise ValueError('Artifact changed '+n)
    for n,h in r.get('reusedTranslationObjectsSHA256',{}).items():
        if sha(Path(n))!=h:raise ValueError('Reused prepared object changed '+n)
    return r
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['prior','current','module-checks','preparation','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();old=checked(a.prior);now=checked(a.current,True);module=checked(a.module_checks,True)
    if now.get('builtinModuleChecksReceiptSHA256')!=sha(a.module_checks) or module['status']!='OWNED_MAPPED_KERNEL32_AND_IAT_INDEPENDENT_NATIVE_EXPORTS_VERIFIED_NOT_COMPLETE_LOADER_OR_GAMEPLAY':
        raise ValueError('Matching qualified builtin module required')
    before,after=old['result'],now['result']
    if load(a.current.parent/'reentry.log')!=after:raise ValueError('Actual raw output differs')
    if old['gameSHA256']!=now['gameSHA256'] or now['gameSHA256']!=sha(ROOT/'Reports/local/gta-readiness/GTA5.exe'):
        raise ValueError('Original executable changed')
    if old['manifestSHA256']!=now['manifestSHA256'] or before['instructionCeiling']!=after['instructionCeiling'] or old['profileDeadlineSeconds']!=now['profileDeadlineSeconds']:
        raise ValueError('Prepared instructions or safety limits changed')
    if not now['all41NativeBaselineStatesAndAPIsMatch'] or not now['correctedEntryFirstWriteMeaningfulStateMatches'] or before['targetInstructions']!=after['targetInstructions']:
        raise ValueError('Verified original prefix changed')
    if any(now[n] for n in ['gameFilePatched','guestCheckpointRestored','originalGuestInstructionsSkipped']) or after['interpreterInstructions']:
        raise ValueError('Original execution contract changed')
    if len(after['apiTrace'])!=34 or after['apiCalls']!=34 or after['apiTraceTruncated']:
        raise ValueError('Unexpected or incomplete API sequence')
    for b,c in zip(before['apiTrace'][:32],after['apiTrace'][:32]):
        if any(b[n]!=c[n] for n in ['ip','function','library','handled']):raise ValueError('Earlier API control path changed')
    prior=before['apiTrace'][-1];resolved,lookup=after['apiTrace'][-2:]
    if prior['function']!='GetModuleHandleW' or not prior.get('invocationWithheld') or resolved['ip']!=prior['ip'] or resolved['function']!='GetModuleHandleW':
        raise ValueError('Wrong prior or current module request')
    if resolved.get('invocationWithheld') or not resolved['handled'] or resolved['raxAfter']!='0x76000000' or resolved['inputString']!=prior['inputString']:
        raise ValueError('Actual module lookup did not pass with exact same argument')
    if resolved['lastErrorBefore']!=resolved['lastErrorAfter']:raise ValueError('Module getter changed LastError')
    name=lookup['inputString'];feature=bytes.fromhex(name['hex']).decode('ascii')
    if lookup['function']!='GetProcAddress' or lookup['ip']!='0x141816a68' or lookup['handled'] or lookup['arguments'][0]!='0x76000000':
        raise ValueError('Unexpected next actual lookup')
    if name['unitBytes']!=1 or not name['terminated'] or name['inaccessible'] or name['truncated'] or name['ordinal'] or not feature.endswith('\0'):
        raise ValueError('Incomplete actual export name')
    if lookup['raxBefore']!=lookup['raxAfter'] or lookup['lastErrorBefore']!=lookup['lastErrorAfter'] or after['status']!=9:
        raise ValueError('Unknown export did not stop conservatively')
    if after['nativeInstructions']-before['nativeInstructions']!=4 or after['resumeAddress']!='0x141816a68':
        raise ValueError('Unexpected native transition')
    prep=load(a.preparation);mp=a.preparation.parent/'prepared/manifest.json';manifest=load(mp)
    if sha(a.preparation)!=now['preparedVersionReceiptSHA256'] or sha(mp)!=now['manifestSHA256'] or prep['manifestSHA256']!=sha(mp):
        raise ValueError('Prepared evidence changed')
    for n,h in {**manifest['translationUnits'],**manifest['binaryAssets']}.items():
        if sha(mp.parent/n)!=h:raise ValueError('Prepared input changed '+n)
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_64,UC_HOOK_CODE,__version__
    import unicorn.x86_const as x
    regs=[x.UC_X86_REG_RAX,x.UC_X86_REG_RCX,x.UC_X86_REG_RDX,x.UC_X86_REG_RBX,
          x.UC_X86_REG_RSP,x.UC_X86_REG_RBP,x.UC_X86_REG_RSI,x.UC_X86_REG_RDI,
          *[getattr(x,'UC_X86_REG_R'+str(n)) for n in range(8,16)]]
    previous=before['sliceSamples'][-1];actual=after['sliceSamples'][-1]
    live=before['finalCodeObservation']['imageProbes'][7];code=bytes.fromhex(live['hex']);base=int(live['address'],16)
    if not live['readable'] or base!=0x141816a55 or code[6:25]!=bytes.fromhex('488d154e2f3900488bc8488bd8ff15c6da0b00'):
        raise ValueError('Missing previously captured local x64 prefix')
    op=manifest['operations'][str(0x1816a68)];iat=0x140000000+op['importSlot'];gate=0x7fff00000000+manifest['imports'][str(op['importSlot'])]['function']
    cpu=Uc(UC_ARCH_X86,UC_MODE_64);cpu.mem_map(base&~4095,4096);cpu.mem_write(base,code)
    cpu.mem_map(0x70000000,0x10000);stack=previous['stackMemory'];cpu.mem_write(int(stack['address'],16),bytes.fromhex(stack['hex']))
    cpu.mem_map(iat&~4095,4096);cpu.mem_write(iat,struct.pack('<Q',gate));cpu.mem_map(gate&~4095,4096)
    values=[int(v,16) for v in previous['registers']]
    # Condition on the real, independently component-qualified API return and
    # its normal call-frame removal. This is NOT an independent Windows oracle
    # or state injected into the full original GTA replay.
    values[0]=int(resolved['raxAfter'],16);values[4]+=8
    for reg,value in zip(regs,values):cpu.reg_write(reg,value)
    cpu.reg_write(x.UC_X86_REG_EFLAGS,previous['flags']);seen=[]
    def hook(engine,address,size,user):
        if address==gate:engine.emu_stop();return
        seen.append(address)
    cpu.hook_add(UC_HOOK_CODE,hook);cpu.emu_start(base+6,0,count=5)
    if len(seen)!=4 or [cpu.reg_read(reg) for reg in regs]!=[int(v,16) for v in actual['registers']] or cpu.reg_read(x.UC_X86_REG_EFLAGS)!=actual['flags']:
        raise ValueError('Independent local register/flag transition differs')
    stack=actual['stackMemory'];offset=cpu.reg_read(x.UC_X86_REG_RSP)-int(stack['address'],16)
    if offset<0 or bytes(cpu.mem_read(cpu.reg_read(x.UC_X86_REG_RSP),8))!=bytes.fromhex(stack['hex'])[offset:offset+8]:
        raise ValueError('Independent CALL stack write differs')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    source=Path(__file__).resolve();(out/source.name).write_bytes(source.read_bytes())
    proof={'status':'ACTUAL_ORIGINAL_KERNEL32_LOOKUP_PASSES_AND_NEXT_EXPORT_REQUEST_CAPTURED_NOT_GAMEPLAY',
           'assessmentSourceSHA256':sha(source),'priorReceiptSHA256':sha(a.prior),'currentReceiptSHA256':sha(a.current),
           'moduleChecksReceiptSHA256':sha(a.module_checks),'preparedVersionReceiptSHA256':sha(a.preparation),
           'moduleCall':resolved,'nextExportCall':lookup,'requestedExport':feature[:-1],
           'nativeCounter':after['nativeInstructions'],'nativeCounterDelta':4,'apiAttempts':34,'handledServices':33,
           'finalPC':after['resumeAddress'],'finalStatus':after['status'],'unchangedSafetyLimits':True,
           'localIndependentCPUCheck':{'engine':'Unicorn','version':__version__,'instructions':4,
               'all16RegistersAndFlagsMatch':True,'newCallStackBytesMatch':8,
               'conditionedOnQualifiedActualModuleAPIReturn':True,'windowsOrFullStartupOracle':False},
           'startupComplete':False,'graphicsInitialized':False,'gameplayQualified':False,
           'phoneRuntimeUsed':False,'fpsQualified':False,'longSessionHeatQualified':False}
    (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({k:proof[k] for k in ['status','requestedExport','nativeCounter','apiAttempts','handledServices']}))
if __name__=='__main__':main()
