// Original pinned Win32u wrappers on a desktop without a hook/input backend.
// Failure semantics only: this does not qualify hook registration or delivery.
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js');
async function run() {
 let checks=0;const failures=[],check=(ok,message)=>{checks++;if(!ok)failures.push(message);},
  image=new W.PortableImage(new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/win32u/x86_64-windows/win32u.dll'))),
  names=new Map([[U.IDS.setWindowsHook,'NtUserSetWindowsHookEx'],[U.IDS.unhookWindowsHook,'NtUserUnhookWindowsHook'],
   [U.IDS.unhookWindowsHookEx,'NtUserUnhookWindowsHookEx']]),CODE=0x71000000n,STACK=0x72000000n,TEB=0x73000000n;
 function environment(wineGate) {
  const memory=new E.GuestMemory(256),code=new Uint8Array(4096).fill(0xc3);image.map(memory);
  memory.map(CODE,4096,E.READ|E.EXEC,code);memory.map(STACK,65536,E.READ|E.WRITE);memory.map(TEB,4096,E.READ|E.WRITE);
  const shared=new Uint8Array(8192);shared[0x308]=wineGate?1:0;shared.set(W.wordBytes(CODE+0x100n),0x1000);
  memory.map(0x7ffe0000n,8192,E.READ,shared);
  const service=new U.UserServices(memory,{user32Base:0x50000000n}),runner=new W.RegionRunner(memory,
   {returnAddress:CODE+0xff0n,wineGate:wineGate?CODE+0x100n:null,service:gate=>service.call(gate),budget:1000,timeoutMs:5000});
  const putError=n=>memory.writeLoader(TEB+0x68n,W.wordBytes(BigInt(n)).slice(0,4)),
   getError=()=>new DataView(memory.read(TEB+0x68n,4).buffer).getUint32(0,true),
   invoke=async(number,args)=>{
    const registers=Array(16).fill(0n),rsp=STACK+65000n;registers[4]=rsp;
    for(const [i,r] of [1,2,8,9].entries())registers[r]=args[i]||0n;
    memory.writeLoader(rsp,W.wordBytes(CODE+0xff0n));
    for(let i=4;i<args.length;i++)memory.writeLoader(rsp+40n+BigInt((i-4)*8),W.wordBytes(args[i]));
    memory.setState({rip:image.export(names.get(number)),registers,gsBase:TEB});return runner.run();
   };
  return {memory,service,invoke,putError,getError};
 }
 for(const [id,name] of names) {
  const raw=image.raw(Number(image.export(name)-image.base),8);
  check(new DataView(image.bytes.buffer,image.bytes.byteOffset+raw+4,4).getUint32(0,true)===id,'Pinned selector '+name);
 }
 const cases=[],validation=new Map([
  [-2,[1428,1426,1426]],[-1,[1428,120,120]],
  [0,[5,5,1429]],[1,[5,5,1429]],
  [2,[1428,120,120]],[3,[1428,120,120]],[4,[1428,120,120]],
  [5,[1428,120,120]],[6,[1428,120,120]],[7,[1428,120,1429]],
  [8,[1428,120,120]],[9,[1428,120,120]],[10,[1428,120,120]],
  [11,[1428,120,120]],[12,[1428,120,120]],
  [13,[120,120,1429]],[14,[120,120,1429]],[15,[1428,1426,1426]]]);
 // Cover real validation order, 32-bit INT/DWORD arguments, ANSI/Unicode,
 // global/thread-local restrictions, and unimplemented valid registrations.
 for(const id of [-2,-1,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15])
  for(const tid of [0,5678])for(const instance of [0n,0x50000000n])for(const proc of [0n,CODE+0x200n])
   for(const ansi of [0n,1n]) {
    const expected=proc?validation.get(id)[tid?2:instance?1:0]:1427;
    cases.push({id,tid,instance,proc,ansi,expected});
   }
 for(const wineGate of [false,true]) {
  const e=environment(wineGate),before=e.memory.usage().mappedBytes;
  for(const c of cases) {
   const label=JSON.stringify({route:wineGate?'wine-nt':'syscall',id:c.id,tid:c.tid,instance:String(c.instance),proc:String(c.proc),ansi:String(c.ansi)});
   try {
    e.putError(0xa5a5);const r=await e.invoke(U.IDS.setWindowsHook,[c.instance,0xfffffffffffffff0n,BigInt(c.tid)|(1n<<40n),
     BigInt.asUintN(64,BigInt(c.id))|(1n<<40n),c.proc,c.ansi]);
    check(r.returned&&r.value===0n,'Original wrapper returns actual NULL failure '+label);
    check(e.getError()===c.expected,'Specific LastError '+label);
    check(e.memory.usage().mappedBytes===before&&!e.service.stats().hooks.owned,'No handle, callback or mapping fabricated '+label);
   } catch(error) {failures.push(label+': '+error.stack);}
  }
  for(const handle of [0n,1n,0x60000004n,0xffffffffffffffffn]) {
   try {
    e.putError(77);const r=await e.invoke(U.IDS.unhookWindowsHookEx,[handle]);
    check(r.returned&&r.value===0n&&e.getError()===1404,'Unhook absent/stale/foreign handle fails without ownership');
   } catch(error) {failures.push(String(error.stack));}
  }
  for(const id of [-1,3,13,99]) {
   try {
    const r=await e.invoke(U.IDS.unhookWindowsHook,[BigInt.asUintN(64,BigInt(id)),CODE]);
    check(r.returned&&r.value===0n&&e.getError()===1404,'Legacy unhook never claims to remove an unregistered procedure');
   } catch(error) {failures.push(String(error.stack));}
  }
  check(e.service.stats().hooks.rejectedCalls===cases.length+8,'Every rejected request is accounted for');
  e.service.close();check(!e.service.supports(U.IDS.setWindowsHook),'Closed provider rejects registration');
 }
 for(const wineGate of [false,true]) {
  const e=environment(wineGate);e.memory.protect(TEB,E.READ);let fault=false;
  try {await e.invoke(U.IDS.setWindowsHook,[0n,0n,0n,13n,CODE,0n]);}catch(_){fault=true;}
  check(fault&&!e.service.stats().calls&&!e.service.stats().hooks.rejectedCalls,'LastError fault is atomic; no fabricated Win32 failure');e.service.close();
 }
 return {passed:!failures.length,checks,failures,casesPerRoute:cases.length,originalNtRoutes:2,
  hookRegistrationImplemented:false,hookDeliveryImplemented:false,gameplayQualified:false};
}
if(require.main===module)run().then(r=>{console.log(JSON.stringify(r));if(!r.passed)process.exitCode=1;})
 .catch(e=>{console.error(e.stack);process.exitCode=1;});
module.exports={run};
