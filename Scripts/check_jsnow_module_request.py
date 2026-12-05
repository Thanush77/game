#!/usr/bin/env python3
"""Assess the original named-module boundary and independently check its prefix.

Unicorn checks only the four observed x64 instructions immediately before the
withheld import. It is not an independent Windows startup or API oracle.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
def verify_receipt(path,current=False):
    r=load(path)
    if r.get('failure'):raise ValueError('Failed receipt: '+str(path))
    for n,h in r.get('sourceSHA256',{}).items():
        if sha(path.parent/'sources'/n)!=h or (current and sha(ROOT/n)!=h):
            raise ValueError('Source changed: '+n)
    for n,h in r.get('artifactsSHA256',{}).items():
        if sha(path.parent/n)!=h:raise ValueError('Artifact changed: '+n)
    return r
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['prior','current','preparation','observer-checks','output']:
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    old=verify_receipt(a.prior);now=verify_receipt(a.current,True)
    observer=verify_receipt(a.observer_checks,True);preparation=load(a.preparation)
    if now['status']!='ACTUAL_ORIGINAL_NAMED_MODULE_REQUEST_CAPTURED_BEFORE_UNQUALIFIED_SERVICE_NOT_GAMEPLAY':
        raise ValueError('Not the explicit diagnostic admission boundary')
    if now['preparedVersionReceiptSHA256']!=sha(a.preparation) or now['observerChecksReceiptSHA256']!=sha(a.observer_checks):
        raise ValueError('Mismatched preparation/observer')
    if not observer['result']['moduleAdmissionBarrier'] or not observer['result']['boundedInputStrings']:
        raise ValueError('Unqualified observation')
    before,after=old['result'],now['result']
    if load(a.current.parent/'reentry.log')!=after:raise ValueError('Raw result changed')
    if now['gameSHA256']!=old['gameSHA256'] or sha(ROOT/'Reports/local/gta-readiness/GTA5.exe')!=now['gameSHA256']:
        raise ValueError('Original executable changed')
    if before['resumeAddress']!='0x141816a48' or before['status']!=10 or after['resumeAddress']!='0x141816a55' or after['status']!=9:
        raise ValueError('Unexpected original boundary')
    if before['instructionCeiling']!=after['instructionCeiling'] or old['profileDeadlineSeconds']!=now['profileDeadlineSeconds']:
        raise ValueError('Safety limits changed')
    if any(now[n] for n in ['gameFilePatched','guestCheckpointRestored','originalGuestInstructionsSkipped']):
        raise ValueError('Original execution constraints changed')
    if not now['all41NativeBaselineStatesAndAPIsMatch'] or not now['correctedEntryFirstWriteMeaningfulStateMatches']:
        raise ValueError('Original qualified prefix changed')
    # The previous stop already charged one budget unit before its stale-code
    # guard rejected an unprepared placeholder. Four now-observed x64 operations
    # replace that counted attempt, so the counter delta is THREE, not four.
    if before['targetInstructions']!=after['targetInstructions'] or after['interpreterInstructions'] or after['nativeInstructions']-before['nativeInstructions']!=3:
        raise ValueError('Expected four local x64 instructions replacing one charged guard attempt')
    if after['apiTraceTruncated'] or len(after['apiTrace'])!=33 or after['apiCalls']!=33:
        raise ValueError('Incomplete actual API trace')
    for b,c in zip(before['apiTrace'],after['apiTrace'][:32]):
        # Real clocks and per-process pointer secrets deliberately vary. This
        # comparison claims only the same call sites/order/handled state.
        if any(b[n]!=c[n] for n in ['ip','library','function','handled']):
            raise ValueError('Prior API control path changed')
    call=after['apiTrace'][-1];s=call['inputString']
    if call['function']!='GetModuleHandleW' or not call.get('invocationWithheld') or call['handled'] or call['raxBefore']!=call['raxAfter']:
        raise ValueError('Withheld service was mistaken for an actual invocation')
    if s['unitBytes']!=2 or not s['terminated'] or any(s[n] for n in ['inaccessible','truncated','nullPointer','ordinal']):
        raise ValueError('Incomplete observed UTF-16 argument')
    raw=bytes.fromhex(s['hex']);module=raw.decode('utf-16-le')
    if len(raw)!=s['bytes'] or not module.endswith('\0') or '\0' in module[:-1]:raise ValueError('Malformed exact argument')
    manifest_path=a.preparation.parent/'prepared/manifest.json';manifest=load(manifest_path)
    if sha(manifest_path)!=now['manifestSHA256'] or preparation['manifestSHA256']!=now['manifestSHA256']:
        raise ValueError('Manifest changed')
    for n,h in {**manifest['translationUnits'],**manifest['binaryAssets']}.items():
        if sha(manifest_path.parent/n)!=h:raise ValueError('Prepared file changed: '+n)
    # Use the *previously captured live* bytes. These are not decrypted model
    # substitutions, and Unicorn never runs the original large startup phase.
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_64,UC_HOOK_CODE,__version__
    import unicorn.x86_const as x
    regs=[x.UC_X86_REG_RAX,x.UC_X86_REG_RCX,x.UC_X86_REG_RDX,x.UC_X86_REG_RBX,
          x.UC_X86_REG_RSP,x.UC_X86_REG_RBP,x.UC_X86_REG_RSI,x.UC_X86_REG_RDI,
          *[getattr(x,'UC_X86_REG_R'+str(n)) for n in range(8,16)]]
    prior_state=before['sliceSamples'][-1];actual=after['sliceSamples'][-1]
    captured=before['finalCodeObservation']['imageProbes'][7]
    if captured['address']!=before['resumeAddress'] or not captured['readable']:raise ValueError('Missing prior live code')
    code=bytes.fromhex(captured['hex']);start=int(captured['address'],16)
    if code[:19]!=bytes.fromhex('40534883ec20488d0d3b2f3900ff15f1d80b00'):raise ValueError('Unexpected four-instruction prefix')
    module_call_rva=int(call['ip'],16)-0x140000000
    operation=manifest['operations'][str(module_call_rva)]
    imported=manifest['imports'][str(operation['importSlot'])]
    gate=0x7fff00000000+imported['function'];iat=0x140000000+operation['importSlot']
    cpu=Uc(UC_ARCH_X86,UC_MODE_64);cpu.mem_map(start&~4095,4096);cpu.mem_write(start,code)
    cpu.mem_map(0x70000000,0x10000)
    stack=prior_state['stackMemory'];cpu.mem_write(int(stack['address'],16),bytes.fromhex(stack['hex']))
    cpu.mem_map(iat&~4095,4096);cpu.mem_write(iat,struct.pack('<Q',gate));cpu.mem_map(gate&~4095,4096)
    values=[int(v,16) for v in prior_state['registers']]
    # This process has its own EncodePointer secret. Condition only RAX on the
    # actual preceding EncodePointer result rather than using another process's
    # random value; no guest state is injected into the real native GTA run.
    values[0]=int(after['apiTrace'][31]['raxAfter'],16)
    for reg,value in zip(regs,values):cpu.reg_write(reg,value)
    cpu.reg_write(x.UC_X86_REG_EFLAGS,prior_state['flags'])
    seen=[]
    def hook(engine,address,size,user):
        if address==gate:engine.emu_stop();return
        seen.append(address)
    cpu.hook_add(UC_HOOK_CODE,hook);cpu.emu_start(start,0,count=5)
    expected=[cpu.reg_read(r) for r in regs];got=[int(v,16) for v in actual['registers']]
    if len(seen)!=4 or expected!=got or cpu.reg_read(x.UC_X86_REG_EFLAGS)!=actual['flags']:
        raise ValueError('Four-instruction x64 prefix differs from independent execution')
    current_stack=actual['stackMemory'];addr=int(current_stack['address'],16);stack_data=bytes.fromhex(current_stack['hex'])
    writes=[(values[4]-8,8),(expected[4],8)]
    for address,size in writes:
        offset=address-addr
        if offset<0 or offset+size>len(stack_data) or bytes(cpu.mem_read(address,size))!=stack_data[offset:offset+size]:
            raise ValueError('Independent stack write differs')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    source=Path(__file__).resolve();(out/source.name).write_bytes(source.read_bytes())
    proof={'status':'ACTUAL_GTA_NAMED_MODULE_ARGUMENT_AND_LOCAL_X64_PREFIX_VERIFIED_NOT_LOADER_OR_GAMEPLAY',
           'sourceSHA256':sha(source),'priorReceiptSHA256':sha(a.prior),'currentReceiptSHA256':sha(a.current),
           'preparationReceiptSHA256':sha(a.preparation),'observerReceiptSHA256':sha(a.observer_checks),
           'moduleName':module[:-1],'observedCall':call,'nativeCounterDelta':3,'independentLocalX64Instructions':4,
           'priorFailedGuardAlreadyChargedOneBudgetUnit':True,
           'nativeInstructions':after['nativeInstructions'],'apiAttempts':33,'handledAPIs':32,
           'nativeFinalPC':after['resumeAddress'],'diagnosticBarrierNotAMissingAPIVerdict':True,
           'independentLocalCPUCheck':{'engine':'Unicorn','version':__version__,'instructionAddresses':[hex(a) for a in seen],
               'conditionalState':'prior captured state with this process actual preceding encoded RAX',
               'all16RegistersMatch':True,'flagsMatch':True,'twoNewStackWritesMatch':True,
               'comparedStackWriteBytes':16,'untouchedStackComparedAcrossProcesses':False,'apiNotExecuted':True},
           'priorCallSiteOrderAndHandledStateMatch':True,'nondeterministicClockAndPointerBitsCompared':False,
           'safetyLimitsUnchanged':True,'windowsStartupOrAPIOracle':False,'startupComplete':False,
           'graphicsInitialized':False,'gameplayQualified':False,'phoneUsed':False,'fpsQualified':False,'longSessionHeatQualified':False}
    (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({k:proof[k] for k in ['status','moduleName','nativeInstructions','apiAttempts','handledAPIs']}))
if __name__=='__main__':main()
