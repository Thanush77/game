// Original pinned USER32/Win32u double-click timing query. The configured
// Wine default is metadata, not a mouse-input or focus provider.
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js');
(async()=>{
 let checks=0,originalCalls=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  source=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/sysparams.c','utf8'),
  table=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/win32syscalls.h','utf8'),
  spec=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/user32/user32.spec','utf8'),
  read=name=>new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/'+name.replace('.dll','')+'/x86_64-windows/'+name)),
  driver=new W.PortableImage(read('win32u.dll')),client=new W.PortableImage(read('user32.dll')).relocated(0x178000000n),
  CODE=0x71000000n,STACK=0x72000000n,TEB=0x73000000n,same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
 check(/UINT_ENTRY\(\s*DOUBLECLICKTIME,\s*500,\s*MOUSE_KEY,\s*"DoubleClickSpeed"\s*\)/.test(source),
  'Pinned Wine registry entry configures the 500ms default');
 check(/UINT WINAPI NtUserGetDoubleClickTime\(void\)[\s\S]*?get_entry\(\s*&entry_DOUBLECLICKTIME,\s*0,\s*&time\s*\);\s*if\s*\(!time\)\s*time\s*=\s*500;\s*return time;/.test(source),
  'Pinned original getter returns the stored default with a 500ms zero fallback');
 check(/SYSCALL_ENTRY\(\s*0x13f5,\s*NtUserGetDoubleClickTime,\s*0\s*\)/.test(table)&&
  /GetDoubleClickTime\(\)\s+NtUserGetDoubleClickTime/.test(spec),'Pinned syscall table and public USER32 export declare a zero-argument query');
 check(U.IDS.getDoubleClickTime===0x13f5&&U.supports(0x13f5),'Virtual USER declares the exact pinned syscall selector');
 for(const wineGate of [false,true]){
  const m=new E.GuestMemory(1024);driver.map(m);client.map(m);
  const bindings=client.imports().filter(binding=>binding.symbol==='NtUserGetDoubleClickTime');
  check(bindings.length===1,'Original USER32 query has one declared Win32u import');
  m.writeLoader(client.base+BigInt(bindings[0].iat),W.wordBytes(driver.export('NtUserGetDoubleClickTime')));
  m.map(CODE,4096,E.READ|E.EXEC,new Uint8Array(4096).fill(0xc3));m.map(STACK,8192,E.READ|E.WRITE);
  m.map(TEB,8192,E.READ|E.WRITE,new Uint8Array(8192).fill(0x59));
  const shared=new Uint8Array(8192);shared[0x308]=Number(wineGate);shared.set(W.wordBytes(CODE+256n),4096);m.map(0x7ffe0000n,8192,E.READ,shared);
  const service=new U.UserServices(m,{user32Base:client.base}),runner=new W.RegionRunner(m,{returnAddress:CODE+0xff0n,
   wineGate:wineGate?CODE+256n:null,service:gate=>service.call(gate),budget:1000,timeoutMs:5000}),
   stub=m.read(driver.export('NtUserGetDoubleClickTime'),8);
  check(stub[0]===0x4c&&stub[3]===0xb8&&new DataView(stub.buffer).getUint32(4,true)===0x13f5,
   'The real pinned Win32u executable loads the expected syscall number');
  const invoke=async(address,stale)=>{
   const registers=Array.from({length:16},(_,i)=>0x123456789abc0000n+BigInt(i)),rsp=STACK+7000n,
    xmm=Uint8Array.from({length:256},(_,i)=>(i*13+61)&255);
   registers[4]=rsp;for(const r of [1,2,8,9,10])registers[r]=stale;
   m.writeLoader(rsp,W.wordBytes(CODE+0xff0n));m.setState({rip:address,registers,xmm,mxcsr:0x9fb2,gsBase:TEB});
   const before=m.read(TEB,8192),result=await runner.run(),after=m.state();originalCalls++;
   check(result.returned&&result.hostCalls===1&&result.value===500n&&after.registers[4]===rsp+8n,
    'Original zero-argument query returns exactly500 through its declared NT boundary');
   check([3,5,6,7,12,13,14,15].every(i=>after.registers[i]===registers[i])&&same(after.xmm.slice(96),xmm.slice(96))&&
    after.mxcsr===0x9fb2&&same(m.read(TEB,8192),before),'The query preserves nonvolatile registers, vectors, floating controls and the complete TEB including LastError');
  };
  for(const address of [driver.export('NtUserGetDoubleClickTime'),client.export('GetDoubleClickTime')])
   for(const stale of [0n,0xdeadbeefn,0xffffffffffffffffn])await invoke(address,stale);
  // A read-only LastError cell still permits this successful metadata query;
  // no stale argument is treated as a pointer or output destination.
  m.protect(TEB,E.READ);await invoke(client.export('GetDoubleClickTime'),0xffffffffffffffffn);
  const beforeClose=service.stats();service.close();
  check(!service.supports(0x13f5)&&service.stats().closed,'Closing the provider unregisters the timing query');
  let rejected=false;try{await invoke(driver.export('NtUserGetDoubleClickTime'),0n);}catch(cause){rejected=String(cause).includes('closed');}
  check(rejected&&service.stats().calls===beforeClose.calls,'A closed provider rejects the original query without recording a fabricated result');
  for(const mapping of [...m.mappings])m.unmap(mapping.base);check(m.usage().mappedBytes===0,'Fixture cleanup releases original modules and query memory');
 }
 console.log(JSON.stringify({passed:true,checks,originalCalls,originalNtRoutes:2,originalUSER32:true,doubleClickTimeMs:500,
  zeroArgumentABI:true,lastErrorPreserved:true,mouseInputProvided:false,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
