// Context restoration through both original Wine NT routes, plus original
// RtlRestoreContext. A successful continuation transfers control; it is not
// an NTSTATUS success returned to the discarded caller's stack.
'use strict';
const fs=require('fs'),path=require('path'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
 T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js');
(async()=>{
 let checks=0;const failures=[],check=(v,m)=>{checks++;if(!v)failures.push(m);},same=(a,b)=>Array.from(a).join(',')===Array.from(b).join(','),
  selectors=[0x2b,0x33,0x2b,0x2b,0x53,0x2b],xmm=Uint8Array.from({length:256},(_,i)=>(i*29+17)&255),
  restoredXmm=Uint8Array.from({length:256},(_,i)=>(i*71+23)&255),
  offsets=[0x78,0x80,0x88,0x90,0x98,0xa0,0xa8,0xb0,0xb8,0xc0,0xc8,0xd0,0xd8,0xe0,0xe8,0xf0],
  pointer=0x79000000n,argsPointer=pointer+0x1000n,stack=pointer+0x2000n,end=0x71000ff0n,sys=0x71000300n;
 const makeContext=(bits=15)=>{
  const b=new Uint8Array(0x4d0),v=new DataView(b.buffer);v.setUint32(0x30,0x100000|bits,true);v.setUint32(0x34,0x9fc5,true);v.setUint32(0x44,0xad7,true);
  for(const [s,o]of [[1,0x38],[3,0x3a],[0,0x3c],[4,0x3e],[5,0x40],[2,0x42]])v.setUint16(o,selectors[s],true);
  for(let i=0;i<16;i++)v.setBigUint64(offsets[i],0x1234567800000000n+BigInt(i),true);
  v.setBigUint64(0x98,stack+512n,true);v.setBigUint64(0xf8,end,true);v.setUint16(0x100,0x37f,true);v.setUint32(0x118,0x1f80,true);
  // Different top-level / FltSave MXCSR verifies the pinned NtSetContextThread
  // contract: the top-level MxCsr overrides the duplicate FXSAVE image value.
  b.set(restoredXmm,0x1a0);return b;
 };
 for(const useWineGate of [false,true]) {
  const names=['ntdll.dll','kernelbase.dll','kernel32.dll'],modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
  modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[2],'child-main.exe')))});
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:names,useWineGate}).prepare(),m=p.memory;
  // Separate the protected input from the still-readable syscall stack.
  m.map(pointer,4096,3);m.map(argsPointer,4096,3);m.map(stack,8192,3);m.writeLoader(sys,[15,5,0xc3]);
  const gate=useWineGate?0x71000100n:null,
   initial=(number=0x43,context=pointer,argument=0n)=>{
    const r=Array.from({length:16},(_,i)=>0xabcde00000000000n+BigInt(i));r[0]=BigInt(number);r[10]=context;r[2]=argument;r[4]=stack+(gate===null?8n:0n);
    m.writeLoader(r[4],W.wordBytes(end));m.setState({rip:gate===null?sys:gate,registers:r,xmm,flags:0x202,mxcsr:0x1f80,fsBase:0x123000n,gsBase:0x72000000n});
    if(gate===null)m.view.setUint32(E.ABI.status,E.STATUS.HOST_CALL,true);
    return m.state();
   },normalReturn=(s,status=0)=>{
    const r=s.registers.slice();r[0]=BigInt(status);
    if(gate===null){r[1]=sys+2n;r[11]=BigInt(s.flags);}else r[4]+=8n;
    return {registers:r,rip:gate===null?sys+2n:end,flags:s.flags,mxcsr:s.mxcsr,xmm:s.xmm,segments:s.segments,fsBase:s.fsBase,gsBase:s.gsBase};
   },compare=(s,expected,label)=>{
    check(same(s.registers,expected.registers),label+' integer groups');check(s.rip===expected.rip&&s.flags===expected.flags,label+' control group');
    check(s.mxcsr===expected.mxcsr&&same(s.xmm,expected.xmm),label+' floating group');
    check(same(s.segments,expected.segments)&&s.fsBase===expected.fsBase&&s.gsBase===expected.gsBase,label+' selectors and TEB bases');
    check(s.status===E.STATUS.DISPATCH&&!s.faultAccess&&!s.faultAddress,label+' fresh dispatch state');
   };
  for(const number of [0x43,0x75])for(let bits=0;bits<16;bits++) {
   const b=makeContext(bits),v=new DataView(b.buffer);m.writeLoader(pointer,b);const before=initial(number),expected=normalReturn(before);
   if(bits&1){expected.registers[4]=v.getBigUint64(0x98,true);expected.rip=end;expected.flags=0xad7;}
   if(bits&2)for(let i=0;i<16;i++)if(i!==4)expected.registers[i]=v.getBigUint64(offsets[i],true);
   if(bits&8){expected.mxcsr=0x9fc5;expected.xmm=restoredXmm;}
   p.service(gate);compare(m.state(),expected,'Direct original ABI '+number+'/'+bits+'/'+useWineGate);
   check(same(m.read(pointer,b.length),b),'Continuation does not modify its source record');
   m.writeLoader(pointer+0x1a0n,new Uint8Array(256).fill(0xff));
   if(bits&8)check(same(m.state().xmm,restoredXmm),'Restored vector bytes have independent ownership');
  }
  // Normal original PE thunks must not RET through the old call frame after
  // CONTROL restoration, and must not overwrite restored RAX/R10/R11.
  for(const name of ['NtContinue','NtContinueEx','RtlRestoreContext']) {
   const b=makeContext(),v=new DataView(b.buffer),originalRsp=0x7ffff0ffd8n;v.setBigUint64(0x98,originalRsp+8n,true);m.writeLoader(pointer,b);
   const value=await p.procedure(p.resolve('ntdll.dll',name),[pointer,0n]);
   check(value===v.getBigUint64(0x78,true),'Original '+name+' restores RAX instead of returning NTSTATUS');
   check(m.state().registers.every((r,i)=>r===v.getBigUint64(offsets[i],true))&&m.state().rip===end,'Original '+name+' restores all selected GPRs and caller control');
   check(m.state().mxcsr===0x9fc5&&same(m.state().xmm,restoredXmm),'Original '+name+' restores sixteen XMM values and top-level MXCSR');
  }
  // Extended-argument records are read, validated and owned, rather than
  // accidentally treating an on-stack pointer as BOOLEAN true.
  for(let type=0;type<4;type++) {
   const b=makeContext(),k=new Uint8Array(24);new DataView(k.buffer).setUint32(0,type,true);m.writeLoader(pointer,b);m.writeLoader(argsPointer,k);
   initial(0x75,pointer,argsPointer);p.service(gate);check(m.state().rip===end&&m.state().registers[0]===0x1234567800000000n,'Original KCONTINUE_ARGUMENT type '+type);
  }
  // Bad or unsupported records return genuine failure to the original caller.
  // No selected register or memory output is partially published on failure.
  const cases=[
   ['NULL',0x43,0n,0n,W.NT.ACCESS_VIOLATION,null],['missing',0x43,0xdeadbeefn,0n,W.NT.ACCESS_VIOLATION,null],
   ['short',0x43,pointer+0x3c00n,0n,W.NT.ACCESS_VIOLATION,null],['alert',0x43,pointer,1n,W.NT.NOT_SUPPORTED,null],
   ['alert-ex',0x75,pointer,1n,W.NT.NOT_SUPPORTED,null],['missing-ex',0x75,pointer,0xdeadbeefn,W.NT.ACCESS_VIOLATION,null],
   ['architecture',0x43,pointer,0n,W.NT.INVALID_PARAMETER,v=>v.setUint32(0x30,0x40000f,true)],
   ['debug',0x43,pointer,0n,W.NT.NOT_SUPPORTED,v=>v.setUint32(0x30,0x10001f,true)],
   ['xstate',0x43,pointer,0n,W.NT.NOT_SUPPORTED,v=>v.setUint32(0x30,0x10004f,true)],
   ['reserved-flags',0x43,pointer,0n,W.NT.NOT_SUPPORTED,v=>v.setUint32(0x30,0x10002f,true)],
   ['trap',0x43,pointer,0n,W.NT.NOT_SUPPORTED,v=>v.setUint32(0x44,0x302,true)],
   ['privilege',0x43,pointer,0n,W.NT.NOT_SUPPORTED,v=>v.setUint32(0x44,0x3202,true)],
   ['selector',0x43,pointer,0n,W.NT.NOT_SUPPORTED,v=>v.setUint16(0x38,0x23,true)],
   ['mxcsr',0x43,pointer,0n,W.NT.INVALID_PARAMETER,v=>v.setUint32(0x34,0x10000,true)],
   ['x87-control',0x43,pointer,0n,W.NT.NOT_SUPPORTED,v=>v.setUint16(0x100,0x27f,true)],
   ['x87-live',0x43,pointer,0n,W.NT.NOT_SUPPORTED,v=>v.setUint8(0x104,1)],
   ['x87-status',0x43,pointer,0n,W.NT.NOT_SUPPORTED,v=>v.setUint16(0x102,0x20,true)],
   ['x87-pointer',0x43,pointer,0n,W.NT.NOT_SUPPORTED,v=>v.setUint32(0x108,0x1234,true)]
  ];
  for(const [name,number,ptr,arg,status,mutate]of cases) {
   const b=makeContext();if(mutate)mutate(new DataView(b.buffer));m.writeLoader(pointer,b);const before=initial(number,ptr,arg);p.service(gate);
   compare(m.state(),normalReturn(before,status),'Rejected '+name+'/'+useWineGate);check(same(m.read(pointer,b.length),b),'Rejected source bytes stay unchanged '+name);
   const last=p.continuationSnapshot().recent.at(-1);check(!last.restored&&last.status===status&&last.reason,'Explicit continuation rejection diagnostic '+name);
  }
  for(const [field,val]of [[0,4],[4,4],[4,1],[4,2],[8,1],[16,1]]) {
   const k=new Uint8Array(24),v=new DataView(k.buffer);v.setUint32(field,val,true);m.writeLoader(argsPointer,k);m.writeLoader(pointer,makeContext());const before=initial(0x75,pointer,argsPointer);p.service(gate);
   compare(m.state(),normalReturn(before,field===4&&(val===1||val===2)?W.NT.NOT_SUPPORTED:W.NT.INVALID_PARAMETER),'Rejected extended continuation '+field+'/'+val);
  }
  // Snapshot a context that overlaps the old gate return slot. Homing fields
  // are not selected CPU state, so the authentic return slot may live there.
  {const b=makeContext(),before=initial(0x43,stack);new DataView(b.buffer).setBigUint64(0,end,true);m.writeLoader(stack,b);p.service(gate);
   check(m.state().rip===end&&m.state().registers[4]===stack+512n&&m.state().registers[0]===0x1234567800000000n,'Aliased old syscall stack is snapshotted before transfer');}
  m.writeLoader(pointer,makeContext());m.protect(pointer,1);initial();p.service(gate);check(m.state().rip===end,'Read-only CONTEXT source is accepted');m.protect(pointer,3);
  m.writeLoader(pointer,makeContext());m.protect(pointer,2);const denied=initial();p.service(gate);compare(m.state(),normalReturn(denied,W.NT.ACCESS_VIOLATION),'Unreadable record');m.protect(pointer,3);
  // Original NtContinueEx metadata flags do not alter virtual registers.
  {const b=makeContext();new DataView(b.buffer).setUint32(0x30,0x2010000f,true);m.writeLoader(pointer,b);initial();p.service(gate);check(m.state().rip===end,'UNWOUND_TO_CALL metadata is allowed');}
  // An invalid restored RIP is a subsequent instruction-fetch failure, not a
  // fabricated successful return or a swallowed CPU fault.
  {const b=makeContext();new DataView(b.buffer).setBigUint64(0xf8,0xdeadbeefn,true);m.writeLoader(pointer,b);initial();p.service(gate);
   check(m.state().rip===0xdeadbeefn,'The requested instruction pointer is actually restored');let rejected=false;
   try{await new W.RegionRunner(m,{returnAddress:end}).step();}catch(e){rejected=/instruction-fetch fault/.test(String(e));}
   check(rejected,'An unmapped continuation target produces its real fetch failure');}
  // The real game uses this coordinator, which must retain the restored
  // context across dispatch quanta instead of reloading the abandoned caller.
  for(const quantum of [1,16]) {
   const b=makeContext();new DataView(b.buffer).setBigUint64(0x78,0x1234567800000025n,true);m.writeLoader(pointer,b);
   p.state='running';p.scheduler=new T.WindowsScheduler(p,{quantum,budget:10000,timeoutMs:10000});
   const result=await p.scheduler.run(p.resolve('ntdll.dll','NtContinue'),[pointer,0n]);
   check(result.value===37n&&result.threads[0].state==='exited','Original continuation completes through the scheduler at quantum '+quantum);
   check(m.state().rip===end&&m.state().registers[0]===0x1234567800000025n&&same(m.state().xmm,restoredXmm),'Coordinator retains restored live GPR/vector/control state');
   check(!p.busy&&!p.scheduler.running,'Continuation releases scheduler execution ownership');
   p.scheduler.close();p.scheduler=null;p.state='prepared';
  }
  const snapshot=p.continuationSnapshot();check(snapshot.recent.length===4&&snapshot.calls===snapshot.restored+snapshot.failures,'Continuation diagnostics are bounded and fully accounted');
  snapshot.recent[0].rip='corrupt';check(p.continuationSnapshot().recent[0].rip!=='corrupt','Diagnostic snapshots cannot change process-owned history');
  p.close();check(!p.continuationSnapshot().recent.length&&!m.usage().mappedBytes,'Process close releases context diagnostics and backing');
 }
 console.log(JSON.stringify({passed:!failures.length,checks,failures,originalNtRoutes:2,originalExports:['NtContinue','NtContinueEx','RtlRestoreContext'],
  userAPCsImplemented:false,debugRegistersImplemented:false,x87State:'reset only; live x87/MMX rejected',gameplayQualified:false}));if(failures.length)process.exitCode=1;
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
