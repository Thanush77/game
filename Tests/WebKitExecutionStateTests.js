// Original ntdll and kernel32 exports, compared with the pinned C implementation.
'use strict';
const fs=require('fs'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
(async()=>{
 let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},
  root='PCGameRuntime/Fixtures/jit-free-wine-process/',names=['process-main.exe','ntdll.dll','kernelbase.dll','kernel32.dll'],
  modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))})),
  reference=JSON.parse(fs.readFileSync('Reports/local/webkit-execution-state-20261017/reference.json')),
  create=wineGate=>new P.WindowsProcess({modules,main:names[0],preinitialized:names.slice(1),useWineGate:wineGate}).prepare();
 for(const wineGate of [false,true])for(const publicWrapper of [false,true]){
  const p=create(wineGate),m=p.memory,at=0x79000000n;
  m.map(at,4096,3);m.map(at+4096n,4096,3);
  m.map(at+8192n,4096,1);m.map(at+12288n,4096,3);
  const get32=a=>new DataView(m.read(a,4).buffer).getUint32(0,true),
   put32=(a,n)=>m.writeLoader(a,W.wordBytes(BigInt(n)).slice(0,4)),
   nt=(flags,output)=>p.procedure(p.resolve('ntdll.dll','NtSetThreadExecutionState'),[flags,output]),
   api=flags=>p.procedure(p.resolve('kernel32.dll','SetThreadExecutionState'),[flags]),
   lastError=0x72000068n,sentinel=0x55667788;
  check(get32(at)===0,'Fresh guest output starts clear');put32(lastError,sentinel);
  for(const [index,r]of reference.cases.entries()){
   // High bits are intentionally nonzero: EXECUTION_STATE is a Windows ULONG.
   const flags=BigInt(r.flags)|(0x5a5a5a5an<<32n),output=at+BigInt(index%2?4094:5);
   put32(output,0xa5a5a5a5);
   const actual=publicWrapper?await api(flags):await nt(flags,output);
   check(actual===BigInt(publicWrapper?r.previous:r.status),'Original export agrees with pinned C sequence '+index);
   if(!publicWrapper)check(get32(output)===r.previous,'Complete ULONG previous-state output '+index);
   check(get32(lastError)===sentinel,'Advisory NT/public call preserves LastError');
  }
  // Verify the initial state belongs to a process, not the JS module singleton.
  const other=create(wineGate),otherAt=0x79000000n;other.memory.map(otherAt,4096,3);
  check(await other.procedure(other.resolve('ntdll.dll','NtSetThreadExecutionState'),[0x80000002n,otherAt])===0n,
   'Second original process can set its own advisory state');
  check(new DataView(other.memory.read(otherAt,4).buffer).getUint32(0,true)===7,'Fresh process starts at pinned Wine value7');
  other.close();check(other.memory.usage().mappedBytes===0,'Second process releases guest memory');
  // Establish known state, then verify bad destinations have no side effects.
  check(await nt(0x80000002n,at)===0n,'Establish persistent display request');
  for(const output of [0n,at+8192n,at+8190n,at+16382n,0xffffffffffffffffn]){
   m.writeLoader(at+8188n,[0x11,0x22,0x33,0x44]);
   check(await nt(0x80000001n,output)===BigInt(W.NT.ACCESS_VIOLATION),'Invalid/readonly/cross-page/wrapping output rejected');
   check(m.read(at+8188n,4).join(',')==='17,34,51,68','Rejected output has no partial write');
   check(await nt(0x80000002n,at)===0n&&get32(at)===0x80000002,'Rejected request leaves state unchanged');
  }
  check(await nt(1n,at)===0n&&get32(at)===0x80000002,'Transient request reports existing persistent state');
  check(await nt(0x80000000n,at)===0n&&get32(at)===0x80000002,'Continuous-only request clears persistent requirements');
  check(await nt(0n,at)===0n&&get32(at)===0x80000000,'Zero request does not clear continuous state');
  check(get32(lastError)===sentinel,'Pointer rejection does not overwrite Win32 LastError');
  p.close();check(m.usage().mappedBytes===0,'Owned process and advisory state can be retired');
 }
 console.log(JSON.stringify({passed:true,checks,referenceCases:reference.cases.length,originalNTAndKernel32:true,
  bothGates:true,scope:'Pinned Wine advisory stub only; no native power or background execution grant',gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
