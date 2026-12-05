// Pinned Wine fallback only. No actual cursor/input transport is modeled as working.
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js');
(async()=>{
 let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},
  read=name=>new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/'+name+'/x86_64-windows/'+name+'.dll')),
  driver=new W.PortableImage(read('win32u')),client=new W.PortableImage(read('user32')).relocated(0x178000000n),
  reference=JSON.parse(fs.readFileSync('Reports/local/webkit-cursor-info-20261017/reference.json')),
  code=0x71000000n,stack=0x72000000n,data=0x73000000n,teb=0x74000000n;
 check(client.imports().some(b=>b.library==='win32u.dll'&&b.symbol==='NtUserGetCursorInfo'),'Original USER32 has the real Win32u cursor-info import');
 check(client.imports().some(b=>b.library==='win32u.dll'&&b.symbol==='NtUserGetCursorPos'),'Original USER32 has the real Win32u cursor-position import');
 check(reference.nullResult===0&&!reference.nullInputCalls&&!reference.nullPositionCalls,'Original C NULL query touches no transport');
 for(const wineGate of [false,true]){
  const m=new E.GuestMemory(1024);driver.map(m);client.map(m);
  for(const b of client.imports())if(b.symbol==='NtUserGetCursorInfo')m.writeLoader(client.base+BigInt(b.iat),W.wordBytes(driver.export(b.symbol)));
  m.map(code,4096,5,new Uint8Array(4096).fill(0xc3));m.map(stack,8192,3);
  m.map(data,4096,3);m.map(data+4096n,4096,3);m.map(teb,8192,3);
  const shared=new Uint8Array(8192);shared[0x308]=Number(wineGate);shared.set(W.wordBytes(code+256n),4096);m.map(0x7ffe0000n,8192,1,shared);
  const service=new U.UserServices(m,{user32Base:client.base}),runner=new W.RegionRunner(m,{returnAddress:code+0xff0n,
   wineGate:wineGate?code+256n:null,service:g=>service.call(g),budget:10000,timeoutMs:5000}),
   error=()=>new DataView(m.read(teb+0x68n,4).buffer).getUint32(0,true),
   resetError=()=>m.writeLoader(teb+0x68n,W.wordBytes(0x33445566n).slice(0,4)),
   invoke=async(output,address=driver.export('NtUserGetCursorInfo'))=>{
    const registers=Array(16).fill(0n);registers[4]=stack+7000n;registers[1]=output;
    m.writeLoader(registers[4],W.wordBytes(code+0xff0n));m.setState({rip:address,registers,gsBase:teb});
    const result=await runner.run();check(result.returned&&result.hostCalls===1,'Original Win32u stub returns through real boundary');return result.value;
   };
  for(const r of reference.cases)for(const offset of [1,4084]){
   const output=data+BigInt(offset),before=new Uint8Array(32).fill(r.fill);new DataView(before.buffer).setUint32(0,r.size,true);
   m.writeLoader(output,before);resetError();
   check(await invoke(output,offset===1?driver.export('NtUserGetCursorInfo'):client.export('GetCursorInfo'))===BigInt(r.result),'Original NT/public BOOL matches unchanged original C fallback');
   const after=m.read(output,32);
   check(after.slice(0,24).every((b,i)=>b===r.bytes[i]),'Exact CURSORINFO writes, including ignored cbSize and unchanged coordinates');
   check(after.slice(24).every(b=>b===r.fill)&&error()===0x33445566,'Guard bytes and LastError preserved');
   check(r.inputCalls===1&&r.positionCalls===1,'Oracle explicitly exercises unavailable input and position dependencies');
  }
  resetError();check(await invoke(0n)===0n&&error()===0x33445566,'NULL matches pinned fallback without LastError changes');
  for(const output of [data,0n,0xdeadbeefn]){
   const before=new Uint8Array(8).fill(0x6d);m.writeLoader(data,before);resetError();
   check(await invoke(output,driver.export('NtUserGetCursorPos'))===0n&&error()===0x33445566,
    'Unavailable original cursor position returns FALSE without changing LastError');
   check(m.read(data,8).every((b,i)=>b===before[i]),'Unavailable original cursor position leaves POINT memory untouched');
  }
  // Only flags and handle are writable outputs in this absent-position mode.
  m.writeLoader(data,new Uint8Array(24).fill(0xa5));m.protectRange(data,4,1);m.protectRange(data+16n,8,1);
  check(await invoke(data)===1n&&m.read(data,4).every(b=>b===0xa5)&&m.read(data+16n,8).every(b=>b===0xa5),
   'Read-only cbSize and coordinates need no access or writes');
  m.protectRange(data,24,3);
  for(const output of [data,data+8180n,0xffffffffffffffffn]){
   m.writeLoader(data,new Uint8Array(24).fill(0xa5));
   if(output===data)m.protectRange(data+12n,4,1);
   resetError();check(await invoke(output)===0n&&error()===998,'Bad cursor output returns BOOL false, never positive NTSTATUS');
   check(m.read(data,24).every(b=>b===0xa5),'Output denied before any partial mutation');
   if(output===data)m.protectRange(data+12n,4,3);
  }
  const stats=service.stats();check(!stats.cursor.inputAvailable&&!stats.cursor.positionAvailable&&stats.cursor.infoFallbacks===25,
   'Diagnostics identify fallback-only results, not available input');
  service.close();check(service.stats().closed,'Provider lifecycle closes');
  for(const mapping of [...m.mappings])m.unmap(mapping.base);check(!m.usage().mappedBytes,'Guest mappings retired');
 }
 console.log(JSON.stringify({passed:true,checks,originalWin32u:true,originalUSER32:true,
  inputAvailable:false,positionAvailable:false,originalCFallbackReference:true,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
