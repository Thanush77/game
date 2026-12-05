// Original Win32u/USER32 key names from pinned Wine's US keyboard fallback.
// This queries metadata and does not provide keyboard events or key state.
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsWindows.js');
(async()=>{
 let checks=0,originalCalls=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]),utf16=s=>Uint8Array.from(Buffer.from(s+'\0','utf16le')),
  source=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/input.c','utf8'),
  table=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/win32syscalls.h','utf8'),
  spec=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/user32/user32.spec','utf8'),
  read=name=>new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/'+name.replace('.dll','')+'/x86_64-windows/'+name)),
  driver=new W.PortableImage(read('win32u.dll')),client=new W.PortableImage(read('user32.dll')).relocated(0x178000000n),
  CODE=0x71000000n,STACK=0x72000000n,DATA=0x73000000n,TEB=0x74000000n,OUT=DATA+16n,SHORT=0x75000000n,
  image=scan=>BigInt(scan)<<16n;
 check(/NtUserGetKeyNameText\( LONG lparam, WCHAR \*buffer, INT size \)/.test(source)&&
  source.includes('INT code = ((lparam >> 16) & 0x1ff)')&&source.includes('if (!buffer || !size) return 0;'),
  'Pinned key-name query extracts the nine-bit scan and accepts absent output/capacity');
 check(source.includes('if (lparam & 0x2000000)')&&source.includes('case VK_RSHIFT:')&&source.includes('(vkey - 1)')&&
  source.includes('if (code < 0x100) key_name = kbd_tables->pKeyNames;'),
  'Pinned bit25 folds right modifiers before choosing standard or extended names');
 check(/SYSCALL_ENTRY\(\s*0x140f,\s*NtUserGetKeyNameText,\s*24\s*\)/.test(table)&&
  /GetKeyNameTextW\(long ptr long\)\s+NtUserGetKeyNameText/.test(spec),
  'Pinned syscall and public Unicode export agree on the three-argument ABI');
 const cases=[
  [0x01,'Esc'],[0x0e,'Backspace'],[0x1c,'Enter'],[0x36,'Right Shift'],[0x45,'Pause'],[0x47,'Num 7'],[0x87,'F24'],
  [0x11c,'Num Enter'],[0x11d,'Right Ctrl'],[0x135,'Num /'],[0x138,'Right Alt'],[0x145,'Num Lock'],
  [0x147,'Home'],[0x153,'Delete'],[0x15b,'Left Windows'],[0x15d,'Application'],
  [0x02,'1'],[0x10,'Q'],[0x1e,'A'],[0x0c,'-'],[0x11e,'A'],[0,''],[0xff,'']];
 for(const gate of [false,true]){
  const m=new E.GuestMemory(1024);driver.map(m);client.map(m);
  const bindings=client.imports().filter(x=>x.symbol==='NtUserGetKeyNameText');
  check(bindings.length===1,'Original USER32 Unicode wrapper declares one Win32u key-name import');
  m.writeLoader(client.base+BigInt(bindings[0].iat),W.wordBytes(driver.export('NtUserGetKeyNameText')));
  m.map(CODE,4096,E.READ|E.EXEC,new Uint8Array(4096).fill(0xc3));m.map(STACK,8192,E.READ|E.WRITE);
  m.map(DATA,256,E.READ|E.WRITE);m.map(TEB,8192,E.READ|E.WRITE);
  const shared=new Uint8Array(8192);shared[0x308]=Number(gate);shared.set(W.wordBytes(CODE+256n),4096);m.map(0x7ffe0000n,8192,E.READ,shared);
  const original=()=>{throw Error('No remaining key-name provider');},startup=new W.NTStartupServices(m),
   p={memory:m,startup,user:{},busy:false,state:'prepared',service:original,userCallbacks:{stats:()=>({activeDepth:0})}},
   service=new U.WindowServices(p),runner=new W.RegionRunner(m,{returnAddress:CODE+0xff0n,wineGate:gate?CODE+256n:null,
    service:g=>p.service(g),budget:10000,timeoutMs:5000}),
   error=()=>new DataView(m.read(TEB+0x68n,4).buffer).getUint32(0,true),
   reset=()=>{m.writeLoader(DATA,new Uint8Array(256).fill(0xa5));m.writeLoader(TEB+0x68n,W.wordBytes(0x33445566n).slice(0,4));},
   exact=(text,at=OUT)=>{const expected=new Uint8Array(256).fill(0xa5);expected.set(utf16(text),Number(at-DATA));return same(m.read(DATA,256),expected);},
   call=async(publicAPI,lparam,buffer=OUT,size=32n)=>{
    const registers=Array.from({length:16},(_,i)=>0x123456789abc0000n+BigInt(i)),rsp=STACK+7000n,
     xmm=Uint8Array.from({length:256},(_,i)=>(i*17+31)&255);
    registers[4]=rsp;registers[1]=BigInt.asUintN(64,lparam);registers[2]=buffer;registers[8]=BigInt.asUintN(64,size);
    m.writeLoader(rsp,W.wordBytes(CODE+0xff0n));m.setState({rip:(publicAPI?client:driver).export(publicAPI?'GetKeyNameTextW':'NtUserGetKeyNameText'),
     registers,xmm,mxcsr:0x9fb2,gsBase:TEB});
    const result=await runner.run(),after=m.state();originalCalls++;
    check(result.returned&&result.hostCalls===1&&after.registers[4]===rsp+8n&&
     [3,5,6,7,12,13,14,15].every(i=>after.registers[i]===registers[i])&&same(after.xmm.slice(96),xmm.slice(96))&&after.mxcsr===0x9fb2,
     'Original key-name query preserves all Win64 nonvolatile registers, vectors and floating controls');return result.value;
   },stub=m.read(driver.export('NtUserGetKeyNameText'),8);
  check(stub[0]===0x4c&&stub[3]===0xb8&&new DataView(stub.buffer).getUint32(4,true)===0x140f&&Object.values(U.IDS).includes(0x140f),
   'The exact original executable selector is supported by the owned window service');
  for(const publicAPI of [false,true]){
   for(const [scan,text]of cases){reset();check(await call(publicAPI,image(scan))===BigInt(text.length)&&exact(text)&&error()===0x33445566,
    'Original standard, extended and US character fallback names match pinned metadata scan '+scan.toString(16));}
   for(const [scan,text]of [[0x36,'Shift'],[0x11d,'Ctrl'],[0x138,'Alt']]){
    reset();check(await call(publicAPI,image(scan)|0x2000000n)===BigInt(text.length)&&exact(text)&&error()===0x33445566,
     'The dont-care bit folds right modifiers to the first left counterpart');
   }
   reset();check(await call(publicAPI,0xdeadbeefff1e005an)===1n&&exact('A')&&error()===0x33445566,
    'Only the low DWORD scan/extended/dont-care fields select the name');
   for(const [size,text]of [[1n,''],[4n,'Rig'],[11n,'Right Shif'],[12n,'Right Shift'],[32n,'Right Shift']]){
    reset();check(await call(publicAPI,image(0x36),OUT+1n,size)===BigInt(text.length)&&exact(text,OUT+1n)&&error()===0x33445566,
     'Capacity includes its NUL and writes only the truncated Unicode name, including unaligned output');
   }
   for(const [buffer,size]of [[0n,32n],[0xdeadbeefn,0n]]){
    reset();check(await call(publicAPI,0n,buffer,size)===0n&&m.read(DATA,256).every(x=>x===0xa5)&&error()===0x33445566,
     'Absent buffer or zero capacity returns zero without dereferencing memory or changing LastError');
   }
   // Bound Wine's unsafe negative-size and unknown-name size1 paths instead
   // of reproducing its uninitialized/negative len memory writes.
   reset();check(await call(publicAPI,0n,OUT,1n)===0n&&exact('')&&error()===0x33445566,
    'An unknown name with capacity1 safely publishes only one NUL');
   reset();check(await call(publicAPI,image(0x36),0xdeadbeefn,-1n)===0n&&error()===87&&m.read(DATA,256).every(x=>x===0xa5),
    'A signed negative capacity fails INVALID_PARAMETER before accessing its pointer');
   reset();check(await call(publicAPI,image(0x36),0xdeadbeefn)===0n&&error()===998&&m.read(DATA,256).every(x=>x===0xa5),
    'An unmapped output fails NOACCESS without unrelated writes');
   m.map(SHORT,5,E.READ|E.WRITE,new Uint8Array(5).fill(0x59));reset();
   check(await call(publicAPI,image(0x36),SHORT,3n)===0n&&error()===998&&m.read(SHORT,5).every(x=>x===0x59),
    'A short truncated-name destination rejects the entire write including its NUL');m.unmap(SHORT);
   reset();m.protectRange(OUT+22n,2,E.READ);
   check(await call(publicAPI,image(0x36))===0n&&error()===998&&m.read(DATA,256).every(x=>x===0xa5),
    'A read-only terminator leaves the preceding name bytes untouched');m.protectRange(OUT+22n,2,E.READ|E.WRITE);
  }
  // The declared capacity is not an instruction to overwrite its unused tail.
  m.map(SHORT,4,E.READ|E.WRITE,[0xa5,0xa5,0xa5,0xa5]);reset();
  check(await call(false,image(0x1e),SHORT,0x104n)===1n&&same(m.read(SHORT,4),utf16('A'))&&error()===0x33445566,
   'A short actual key name needs only its real output extent even with the observed260-character capacity');m.unmap(SHORT);
  service.close();check(!service.supports(0x140f)&&p.windows===null&&p.service===original,'Close unregisters key-name metadata ownership');
  for(const mapping of [...m.mappings])m.unmap(mapping.base);check(m.usage().mappedBytes===0,'Original key-name fixture storage is fully released');
 }
 console.log(JSON.stringify({passed:true,checks,originalCalls,originalNtRoutes:2,originalUSER32:true,unicodeNames:true,
  keyboardEventsProvided:false,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
