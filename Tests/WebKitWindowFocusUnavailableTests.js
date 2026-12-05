// SPDX-License-Identifier: GPL-2.0-or-later
// Original Win32u wrappers; modeled window callbacks only construct fixture
// records. This explicitly tests unavailable focus, not input or activation.
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
 U=require('../PCGameRuntime/WebKitGuestEngine/WindowsWindows.js');
(async()=>{
 let checks=0;const check=(ok,s)=>{checks++;if(!ok)throw Error(s);},read=n=>new Uint8Array(fs.readFileSync(
  'ThirdParty/build/wine-interpreter-x64/dlls/'+n.replace('.dll','')+'/x86_64-windows/'+n)),
  driver=new W.PortableImage(read('win32u.dll')),client=new W.PortableImage(read('user32.dll')).relocated(0x178000000n),
  code=0x71000000n,stack=0x72000000n,data=0x73000000n,teb=0x74000000n;
 for(const gate of [false,true]){
  const m=new E.GuestMemory(1024);driver.map(m);client.map(m);
  for(const b of client.imports())if(b.symbol==='NtUserSetFocus')m.writeLoader(client.base+BigInt(b.iat),W.wordBytes(driver.export(b.symbol)));
  m.map(code,4096,5,new Uint8Array(4096).fill(0xc3));m.map(stack,8192,3);m.map(data,8192,3);m.map(teb,8192,3);
  const shared=new Uint8Array(8192);shared[0x308]=Number(gate);shared.set(W.wordBytes(code+256n),4096);m.map(0x7ffe0000n,8192,1,shared);
  let fixtureCallbacks=0;
  const p={memory:m,user:{},busy:false,state:'prepared',scheduler:{current:{teb}},service:()=>{throw Error('Unexpected fixture service');},
   userCallbacks:{stats:()=>({activeDepth:0}),invoke:async(index,data,capacity)=>{
    fixtureCallbacks++;const bytes=new Uint8Array(capacity),message=new DataView(data.buffer).getUint32(16,true);
    if(message===0x81)new DataView(bytes.buffer).setBigUint64(0,1n,true);
    if(capacity>8)bytes.set(data.slice(80),8);return {status:0,bytes};
   }}},service=new U.WindowServices(p),
   runner=new W.RegionRunner(m,{returnAddress:code+0xff0n,wineGate:gate?code+256n:null,
    service:g=>p.service(g),budget:10000,timeoutMs:5000}),
   putError=()=>m.writeLoader(teb+0x68n,W.wordBytes(0x33445566n).slice(0,4)),
   error=()=>new DataView(m.read(teb+0x68n,4).buffer).getUint32(0,true),
   invoke=async(address,args)=>{const registers=Array(16).fill(0n);registers[4]=stack+7000n;
    for(const [i,r]of [1,2,8,9].entries())registers[r]=args[i]??0n;m.writeLoader(registers[4],W.wordBytes(code+0xff0n));
    for(let i=4;i<args.length;i++)m.writeLoader(registers[4]+40n+8n*BigInt(i-4),W.wordBytes(args[i]));
    m.setState({rip:address,registers,gsBase:teb});const result=await runner.run();
    check(result.returned&&result.hostCalls===1,'Original wrapper returns through the declared Win32u boundary');return result.value;},
   call=(n,args)=>invoke(driver.export(n),args);
  const stub=m.read(driver.export('NtUserSetFocus'),8);
  check(stub[3]===0xb8&&new DataView(stub.buffer).getUint32(4,true)===U.IDS.setFocus,'Pinned original focus selector');
  const definition=new Uint8Array(80),v=new DataView(definition.buffer);v.setUint32(0,80,true);v.setBigUint64(8,code,true);m.writeLoader(data,definition);
  const desc=new Uint8Array(16),d=new DataView(desc.buffer);d.setUint16(0,2,true);d.setUint16(2,2,true);d.setBigUint64(8,data+256n,true);
  m.writeLoader(data+128n,desc);m.writeLoader(data+256n,[65,0]);
  const atom=await call('NtUserRegisterClassExWOW',[data,data+128n,0n,0n,0n,0n,0n]);check(atom>=0xc001n,'Fixture class registered');
  d.setUint16(0,0,true);d.setUint16(2,0,true);d.setBigUint64(8,atom,true);m.writeLoader(data+128n,desc);
  const create=style=>call('NtUserCreateWindowEx',[0n,data+128n,0n,0n,BigInt(style),0n,0n,320n,180n,0n,0n,0n,0n,0n,0n,0n,0n]);
  const regular=await create(0),disabled=await create(0x08000000),minimized=await create(0x20000000);
  check(regular!==0n&&disabled!==0n&&minimized!==0n,'Modeled callbacks construct owned top-level window records');
  check(!service.canRetireThread({teb,state:'exited'})&&service.canRetireThread({teb:teb+4096n,state:'exited'}),
   'An ended worker with live HWNDs cannot pass its TEB ownership to a successor');
  const selectors=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/include/ntuser.h','utf8')
   .split('NtUserCallHwnd_ActivateOtherWindow,')[1].split('};')[0].match(/NtUserCallHwnd_\w+/g);
  check(selectors[6]==='NtUserCallHwnd_GetWindowInputContext','Selector7 is pinned to the original Wine input-context query');
  for(const handle of [regular,disabled,minimized]){
   putError();check(await call('NtUserCallHwnd',[handle,7n])===0n&&error()===0x33445566,
    'An owned window with no associated IME context returns NULL and preserves LastError');
  }
  putError();check(await call('NtUserCallHwnd',[0xdeadbeefn,7n])===0n&&error()===1400,
   'An input-context query for an unknown HWND returns NULL/ERROR_INVALID_WINDOW_HANDLE');
  const before=fixtureCallbacks;
  for(const handle of [0n,disabled,minimized]){putError();check(await call('NtUserSetFocus',[handle])===0n&&error()===0x33445566,'NULL or disabled/minimized window retains no-focus outcome and LastError');}
  for(const address of [driver.export('NtUserSetFocus'),client.export('SetFocus')]){
   putError();check(await invoke(address,[regular])===0n&&error()===120,'Unavailable input focus returns NULL/ERROR_CALL_NOT_IMPLEMENTED through original API');
  }
  putError();check(await call('NtUserSetFocus',[0xdeadbeefn])===0n&&error()===1400,'Unknown window fails as an invalid window');
  p.scheduler.current={teb:teb+4096n};putError();
  check(await call('NtUserSetFocus',[regular])===0n&&error()===5,'Foreign-thread window is rejected');p.scheduler.current={teb};
  check(fixtureCallbacks===before&&service.stats().focusRejections===2&&!service.stats().inputFocusAvailable,'Focus failure creates no focus/activation callbacks or availability claim');
  check(service.query(regular)?.handle===regular,'Focus failure preserves the owned window');
  for(const handle of [regular,disabled,minimized])check(await call('NtUserDestroyWindow',[handle])!==0n,'Original destruction releases the owned HWND before slot retirement');
  check(service.canRetireThread({teb,state:'exited'})&&!service.canRetireThread({teb,state:'ready'}),
   'Slot retirement requires completed execution and no remaining windows');
  service.close();check(!service.supports(U.IDS.setFocus)&&p.windows===null,'Focus route closes with its provider');
  for(const a of [...m.mappings])m.unmap(a.base);check(!m.usage().mappedBytes,'Fixture mappings retired');
 }
 console.log(JSON.stringify({passed:true,checks,originalWin32u:true,originalUSER32:true,
  windowCreationCallbacksModeled:true,inputFocusAvailable:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
