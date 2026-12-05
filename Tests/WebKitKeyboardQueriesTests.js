// Original USER32/Win32u keyboard metadata and an empty owned key-state
// snapshot. No keyboard events, character translation or focus is fabricated.
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsWindows.js');
(async()=>{
 let checks=0,originalCalls=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  read=name=>new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/'+name.replace('.dll','')+'/x86_64-windows/'+name)),
  driver=new W.PortableImage(read('win32u.dll')),client=new W.PortableImage(read('user32.dll')).relocated(0x178000000n),
  names=[['NtUserGetKeyboardLayout','GetKeyboardLayout',0x1411],['NtUserGetKeyboardLayoutList','GetKeyboardLayoutList',0x1412],
   ['NtUserGetKeyboardLayoutName','GetKeyboardLayoutNameW',0x1413],['NtUserGetKeyState','GetKeyState',0x1410],
   ['NtUserGetKeyboardState','GetKeyboardState',0x1414],['NtUserGetAsyncKeyState','GetAsyncKeyState',0x13d0]],
  CODE=0x71000000n,STACK=0x72000000n,DATA=0x73000000n,TEB=0x74000000n,OUT=DATA+0x410n,HKL=0x04090409n,
  expectedName=Uint8Array.from(Buffer.from('00000409\0','utf16le')),same=(a,b)=>a.length===b.length&&a.every((value,i)=>value===b[i]);
 const source=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/input.c','utf8');
 check(source.includes('NtQueryDefaultLocale( TRUE, &layout );')&&source.includes('layout = MAKELONG( layout, layout );'),
  'Pinned Wine fallback derives the HKL from the configured user locale');
 check(source.includes('if (HIWORD( id ) == LOWORD( id )) id = LOWORD( id );')&&source.includes('snprintf( buffer, sizeof(buffer), "%08X", id );'),
  'The original layout-name fallback formats the repeated locale as an eight-digit uppercase KLID');
 check(source.includes('if (status) memset( state, 0, 256 );')&&source.includes('state[i] &= 0x81;'),
  'The pinned missing-input-queue keyboard snapshot is empty and has256 key bytes');
 for(const gate of [false,true]){
  const m=new E.GuestMemory(1024);driver.map(m);client.map(m);
  for(const binding of client.imports())if(names.some(([name])=>name===binding.symbol))
   m.writeLoader(client.base+BigInt(binding.iat),W.wordBytes(driver.export(binding.symbol)));
  m.map(CODE,4096,E.READ|E.EXEC,new Uint8Array(4096).fill(0xc3));m.map(STACK,8192,E.READ|E.WRITE);
  m.map(DATA,8192,E.READ|E.WRITE);m.map(TEB,8192,E.READ|E.WRITE);
  const shared=new Uint8Array(8192);shared[0x308]=Number(gate);shared.set(W.wordBytes(CODE+256n),4096);m.map(0x7ffe0000n,8192,E.READ,shared);
  const original=()=>{throw Error('No remaining keyboard-query provider');},startup=new W.NTStartupServices(m),
   p={memory:m,startup,user:{},busy:false,state:'prepared',service:original,userCallbacks:{stats:()=>({activeDepth:0})}},
   service=new U.WindowServices(p),runner=new W.RegionRunner(m,{returnAddress:CODE+0xff0n,wineGate:gate?CODE+256n:null,
    service:g=>p.service(g),budget:10000,timeoutMs:5000}),
   put32=(at,value)=>m.writeLoader(at,W.wordBytes(BigInt(value)).slice(0,4)),
   putError=()=>put32(TEB+0x68n,0x33445566),error=()=>new DataView(m.read(TEB+0x68n,4).buffer).getUint32(0,true),
   invoke=async(address,args)=>{
    const regs=Array.from({length:16},(_,i)=>0x123456789abc0000n+BigInt(i)),rsp=STACK+7000n,
     xmm=Uint8Array.from({length:256},(_,i)=>(i*17+31)&255);
    regs[4]=rsp;for(const [i,r] of [1,2,8,9].entries())regs[r]=args[i]??0n;
    m.writeLoader(rsp,W.wordBytes(CODE+0xff0n));m.setState({rip:address,registers:regs,xmm,mxcsr:0x9fb2,gsBase:TEB});
    const result=await runner.run(),after=m.state();originalCalls++;
    check(result.returned&&result.hostCalls===1&&after.registers[4]===rsp+8n&&
     [3,5,6,7,12,13,14,15].every(i=>after.registers[i]===regs[i])&&same(after.xmm.slice(96),xmm.slice(96))&&after.mxcsr===0x9fb2,
     'Original keyboard query preserves the complete Win64 nonvolatile state');return result.value;
   },call=(name,args,publicAPI=false)=>invoke((publicAPI?client:driver).export(name),args),
   reset=()=>{m.writeLoader(OUT-16n,new Uint8Array(288).fill(0xa5));putError();},
   guards=(size,expected)=>{const bytes=m.read(OUT-16n,288);return bytes.slice(0,16).every(x=>x===0xa5)&&
    same(bytes.slice(16,16+size),expected)&&bytes.slice(16+size).every(x=>x===0xa5);};
  check(startup.locale===0x409,'The owned NT startup locale is configured US English');
  for(const [name,,id] of names){const stub=m.read(driver.export(name),8);
   check(stub[3]===0xb8&&new DataView(stub.buffer).getUint32(4,true)===id&&Object.values(U.IDS).includes(id),
    'Exact pinned original keyboard syscall '+name);}
  for(const publicAPI of [false,true])for(const id of [0n,1234n,0xdeadbeefn,0xffffffffffffffffn]){
   putError();check(await call(publicAPI?'GetKeyboardLayout':'NtUserGetKeyboardLayout',[id],publicAPI)===HKL&&error()===0x33445566,
    'Configured locale HKL is returned for current, default and foreign DWORD thread IDs');
  }
  for(const publicAPI of [false,true]){
   reset();check(await call(publicAPI?'GetKeyboardLayoutList':'NtUserGetKeyboardLayoutList',[0n,0xdeadbeefn],publicAPI)===1n&&
    error()===0x33445566&&m.read(OUT-16n,288).every(x=>x===0xa5),'Zero-capacity layout negotiation does not dereference its output pointer');
   reset();check(await call(publicAPI?'GetKeyboardLayoutList':'NtUserGetKeyboardLayoutList',[10n,0n],publicAPI)===1n&&error()===0x33445566,
    'NULL-array layout negotiation returns the single configured layout');
   reset();check(await call(publicAPI?'GetKeyboardLayoutList':'NtUserGetKeyboardLayoutList',[4n,OUT],publicAPI)===1n&&
    guards(8,W.wordBytes(HKL))&&error()===0x33445566,'A larger layout capacity writes exactly one64-bit HKL and preserves its neighbors');
   reset();check(await call(publicAPI?'GetKeyboardLayoutList':'NtUserGetKeyboardLayoutList',[0xffffffffffffffffn,OUT],publicAPI)===1n&&
    guards(8,W.wordBytes(HKL))&&error()===0x33445566,'Pinned fallback writes its first layout even for a negative INT capacity');
   reset();check(await call(publicAPI?'GetKeyboardLayoutNameW':'NtUserGetKeyboardLayoutName',[OUT],publicAPI)===1n&&
    guards(18,expectedName)&&error()===0x33445566,'Original layout name returns exactly nine UTF16 code units including the terminator');
   reset();check(await call(publicAPI?'GetKeyboardState':'NtUserGetKeyboardState',[OUT],publicAPI)===1n&&
    guards(256,new Uint8Array(256))&&error()===0x33445566,'Original keyboard state returns256 unpressed and untoggled key bytes only');
  }
  for(const key of [-1n,0n,1n,16n,65n,255n,256n,0x100000041n]){
   putError();check(await call('GetKeyState',[BigInt.asUintN(64,key)],true)===0n&&error()===0x33445566,
    'No queued keyboard input means no key pressed or toggle set for signed/high-bit virtual key values');
  }
  for(const key of [0n,16n,65n,0xffffffffffffffffn]){
   putError();check(await call('GetAsyncKeyState',[key],true)===0n&&error()===0x33445566,
    'An absent async input provider reports no current or recent key presses');
  }
  reset();check(await call('NtUserGetKeyboardState',[OUT])===1n,'The initial copied empty keyboard snapshot succeeds');
  const snapshot=m.read(OUT,256);check(await call('NtUserGetKeyboardState',[OUT])===1n&&same(m.read(OUT,256),snapshot),
   'Repeated snapshots are independent copies with no input-provider side effects');
  startup.locale=0x40c;reset();check(await call('NtUserGetKeyboardLayout',[0n])===0x040c040cn&&
   await call('NtUserGetKeyboardLayoutList',[1n,OUT])===1n&&guards(8,W.wordBytes(0x040c040cn)),
   'Layout metadata follows the existing configured NT locale rather than a fixed US-only magic handle');
  reset();check(await call('NtUserGetKeyboardLayoutName',[OUT])===1n&&guards(18,Uint8Array.from(Buffer.from('0000040C\0','utf16le'))),
   'Configured locale metadata formats the original uppercase Unicode KLID');startup.locale=0x409;
  for(const [name,args] of [['NtUserGetKeyboardLayoutName',[0n]],['NtUserGetKeyboardState',[0n]],['NtUserGetKeyboardLayoutList',[1n,0xdeadbeefn]]]){
   reset();const before=m.read(OUT-16n,288);check(await call(name,args)===0n&&error()===998&&same(m.read(OUT-16n,288),before),
    'Invalid keyboard output is a BOOL/count failure with NOACCESS and no unrelated writes');
  }
  for(const [name,size] of [['NtUserGetKeyboardLayoutList',8],['NtUserGetKeyboardLayoutName',18],['NtUserGetKeyboardState',256]]){
   const short=0x75000000n,initial=new Uint8Array(size-1).fill(0x59);m.map(short,size-1,E.READ|E.WRITE,initial);putError();
   check(await call(name,name.endsWith('List')?[1n,short]:[short])===0n&&error()===998&&same(m.read(short,size-1),initial),
    'A short keyboard output preflights its full extent before publishing any prefix '+name);m.unmap(short);
   reset();m.protectRange(OUT+BigInt(size-1),1,E.READ);const before=m.read(OUT-16n,288);
   check(await call(name,name.endsWith('List')?[1n,OUT]:[OUT])===0n&&error()===998&&same(m.read(OUT-16n,288),before),
    'A denied final keyboard-output byte leaves the complete guarded buffer unchanged '+name);
   m.protectRange(OUT+BigInt(size-1),1,E.READ|E.WRITE);
  }
  // A shifted/aliased snapshot still requires every output byte writable.
  reset();m.protectRange(OUT+32n,4,E.READ);const aliased=m.read(OUT-16n,288);
  check(await call('NtUserGetKeyboardState',[OUT+8n])===0n&&error()===998&&same(m.read(OUT-16n,288),aliased),
   'An aliased snapshot cannot publish preceding key bytes before detecting a denied interior range');m.protectRange(OUT+32n,4,E.READ|E.WRITE);
  check(service.stats().keyboard.inputAvailable===false,'Keyboard diagnostics explicitly retain the absent-input-provider state');
  service.close();check(names.every(([, ,id])=>!service.supports(id))&&p.windows===null&&p.service===original,
   'Provider close unregisters every keyboard metadata query');
  let rejected=false;try{await call('NtUserGetKeyboardLayout',[0n]);}catch(cause){rejected=String(cause).includes('No remaining');}
  check(rejected,'Closed ownership cannot continue returning successful keyboard metadata');
  for(const mapping of [...m.mappings])m.unmap(mapping.base);check(m.usage().mappedBytes===0,'Both original keyboard routes release all fixture storage');
 }
 console.log(JSON.stringify({passed:true,checks,originalCalls,originalNtRoutes:2,originalUSER32:true,locale:0x409,keyboardLayout:'04090409',
  keyboardLayoutName:'00000409',copiedKeyStateBytes:256,keyEventsProvided:false,characterTranslationProvided:false,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
