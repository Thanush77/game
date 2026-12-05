// Original Wine queries describe empty input ownership even when an owned
// modeled window exists. No native focus, activation or input queue is claimed.
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsWindows.js');
(async()=>{
 let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},read=name=>new Uint8Array(fs.readFileSync(
  'ThirdParty/build/wine-interpreter-x64/dlls/'+name.replace('.dll','')+'/x86_64-windows/'+name)),
  driver=new W.PortableImage(read('win32u.dll')),client=new W.PortableImage(read('user32.dll')).relocated(0x178000000n),
  CODE=0x71000000n,STACK=0x72000000n,DATA=0x73000000n,TEB=0x74000000n,OUT=DATA+0x410n,
  same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
 for(const gate of [false,true]){
  const m=new E.GuestMemory(1024);driver.map(m);client.map(m);
  for(const binding of client.imports())if(['NtUserGetForegroundWindow','NtUserGetGUIThreadInfo','NtUserGetThreadState'].includes(binding.symbol))
   m.writeLoader(client.base+BigInt(binding.iat),W.wordBytes(driver.export(binding.symbol)));
  for(const [address,size] of [[CODE,4096],[STACK,8192],[DATA,8192],[TEB,8192]])
   m.map(address,size,address===CODE?E.READ|E.EXEC:E.READ|E.WRITE,address===CODE?new Uint8Array(size).fill(0xc3):[]);
  const shared=new Uint8Array(8192);shared[0x308]=Number(gate);shared.set(W.wordBytes(CODE+256n),4096);m.map(0x7ffe0000n,8192,E.READ,shared);
  let callbacks=0;
  const original=()=>{throw Error('Fixture has no remaining input service');},p={memory:m,user:{},busy:false,state:'prepared',
   scheduler:{current:{teb:TEB}},service:original,userCallbacks:{stats:()=>({activeDepth:0}),invoke:async(index,input,capacity)=>{
    callbacks++;const output=new Uint8Array(capacity),message=new DataView(input.buffer).getUint32(16,true);
    if(message===0x81)new DataView(output.buffer).setBigUint64(0,1n,true);if(capacity>8)output.set(input.slice(80),8);
    return {status:0,bytes:output};
   }}},service=new U.WindowServices(p),runner=new W.RegionRunner(m,{returnAddress:CODE+0xff0n,wineGate:gate?CODE+256n:null,
    service:g=>p.service(g),budget:10000,timeoutMs:5000}),putError=()=>m.writeLoader(TEB+0x68n,W.wordBytes(0x33445566n).slice(0,4)),
   error=()=>new DataView(m.read(TEB+0x68n,4).buffer).getUint32(0,true),
   invoke=async(address,args=[])=>{
    const registers=Array.from({length:16},(_,i)=>0x123456789abc0000n+BigInt(i)),xmm=new Uint8Array(256).fill(0x59),rsp=STACK+7000n;
    registers[4]=rsp;for(const [i,r] of [1,2,8,9].entries())registers[r]=args[i]??0n;
    m.writeLoader(rsp,W.wordBytes(CODE+0xff0n));for(let i=4;i<args.length;i++)m.writeLoader(rsp+40n+BigInt(i-4)*8n,W.wordBytes(args[i]));
    m.setState({rip:address,registers,xmm,mxcsr:0x9fb2,gsBase:TEB});const result=await runner.run(),after=m.state();
    check(result.returned&&result.hostCalls===1&&after.registers[4]===rsp+8n&&
     [3,5,6,7,12,13,14,15].every(i=>after.registers[i]===registers[i])&&same(after.xmm.slice(96),xmm.slice(96))&&after.mxcsr===0x9fb2,
     'Original query returns through one declared boundary preserving Win64 nonvolatile state');return result.value;
   },call=(name,args)=>invoke(driver.export(name),args),publicCall=(name,args)=>invoke(client.export(name),args),
   reset=size=>{const bytes=new Uint8Array(104).fill(0xa5);new DataView(bytes.buffer).setUint32(16,size,true);m.writeLoader(OUT-16n,bytes);putError();},
   guarded=()=>m.read(OUT-16n,104),empty=()=>{
    const bytes=guarded(),view=new DataView(bytes.buffer);return view.getUint32(16,true)===72&&bytes.slice(20,88).every(v=>v===0)&&
     bytes.slice(0,16).every(v=>v===0xa5)&&bytes.slice(88).every(v=>v===0xa5);
   };
  for(const [name,id,key] of [['NtUserGetForegroundWindow',0x13fa,'getForeground'],['NtUserGetGUIThreadInfo',0x13fb,'guiThread'],
   ['NtUserGetThreadState',0x144e,'getThreadState']]){
   const stub=m.read(driver.export(name),8);check(stub[3]===0xb8&&new DataView(stub.buffer).getUint32(4,true)===id&&U.IDS[key]===id,
    'The supported query uses the exact pinned original syscall '+name);
  }
  for(const [name,publicAPI] of [['NtUserGetForegroundWindow',false],['GetForegroundWindow',true],['GetActiveWindow',true],
   ['GetFocus',true],['GetCapture',true],['GetInputState',true]]){
   putError();check(await (publicAPI?publicCall(name):call(name))===0n&&error()===0x33445566,
    'Empty input query returns exact NULL/FALSE and preserves LastError '+name);
  }
  for(let cls=0;cls<=5;cls++){
   putError();check(await call('NtUserGetThreadState',[BigInt(cls)])===0n&&error()===0x33445566,
    'Supported empty focus/active/capture/IME/input class preserves LastError '+cls);
  }
  for(const [id,publicAPI] of [[0n,false],[1234n,false],[0xdeadbeefn,true],[0x100000001n,true]]){
   reset(72);check(await (publicAPI?publicCall('GetGUIThreadInfo',[id,OUT]):call('NtUserGetGUIThreadInfo',[id,OUT]))===1n&&
    empty()&&error()===0x33445566,'Missing queue returns TRUE with exactly one empty GUITHREADINFO for any DWORD thread ID');
  }
  for(const size of [0,71,73]){
   reset(size);const before=guarded();check(await call('NtUserGetGUIThreadInfo',[0n,OUT])===0n&&error()===87&&same(guarded(),before),
    'Invalid cbSize returns FALSE/87 without writing any output field');
  }
  reset(72);m.protectRange(OUT+24n,8,E.READ);let before=guarded();
  check(await call('NtUserGetGUIThreadInfo',[0n,OUT])===0n&&error()===998&&same(guarded(),before),
   'A read-only interior field preflights the complete buffer before any output publication');m.protectRange(OUT+24n,8,E.READ|E.WRITE);
  const short=0x75000000n,shortBytes=new Uint8Array(71).fill(0xa5);new DataView(shortBytes.buffer).setUint32(0,72,true);
  m.map(short,71,E.READ|E.WRITE,shortBytes);putError();
  check(await call('NtUserGetGUIThreadInfo',[0n,short])===0n&&error()===998&&same(m.read(short,71),shortBytes),
   'A short output returns FALSE/998 and preserves every mapped byte');
  putError();check(await call('NtUserGetGUIThreadInfo',[0n,0n])===0n&&error()===998,'NULL output returns FALSE/998');
  // An owned visible HWND does not establish any focus, activation, capture,
  // IME or foreground input ownership. Callbacks only construct the fixture.
  const definition=new Uint8Array(80),v=new DataView(definition.buffer);v.setUint32(0,80,true);v.setBigUint64(8,CODE,true);m.writeLoader(DATA,definition);
  const descriptor=new Uint8Array(16),d=new DataView(descriptor.buffer);d.setUint16(0,2,true);d.setUint16(2,2,true);d.setBigUint64(8,DATA+256n,true);
  m.writeLoader(DATA+128n,descriptor);m.writeLoader(DATA+256n,[65,0]);
  const atom=await call('NtUserRegisterClassExWOW',[DATA,DATA+128n,0n,0n,0n,0n,0n]);
  d.setUint16(0,0,true);d.setUint16(2,0,true);d.setBigUint64(8,atom,true);m.writeLoader(DATA+128n,descriptor);
  const window=await call('NtUserCreateWindowEx',[0n,DATA+128n,0n,0n,0x10000000n,0n,0n,320n,180n,0n,0n,0n,0n,0n,0n,0n,0n]);
  check(window!==0n&&service.query(window)?.visible,'Modeled callbacks create a real owned visible window record');
  const priorCallbacks=callbacks;putError();reset(72);
  check(await publicCall('GetForegroundWindow')===0n&&await publicCall('GetGUIThreadInfo',[0n,OUT])===1n&&empty()&&error()===0x33445566&&
   callbacks===priorCallbacks&&!service.stats().inputFocusAvailable,'Visible HWND existence neither fabricates foreground input nor emits activation callbacks');
  // The shared I/O preflight also rejects an output overlapping read-only
  // guest storage; it must preserve the separate TEB LastError destination.
  const alias=OUT+8n;m.writeLoader(alias,W.wordBytes(72n).slice(0,4));m.protectRange(alias+40n,4,E.READ);before=guarded();putError();
  check(await call('NtUserGetGUIThreadInfo',[0n,alias])===0n&&error()===998&&same(guarded(),before),
   'An aliased interior buffer cannot publish a prefix before its denied field is checked');m.protectRange(alias+40n,4,E.READ|E.WRITE);
  putError();let rejected=false;
  try{await call('NtUserGetThreadState',[6n]);}catch(cause){rejected=String(cause).includes('Unsupported');}
  check(rejected&&error()===0x33445566,'Other thread-state classes remain explicit unsupported without a fabricated query result');
  check(await call('NtUserDestroyWindow',[window])===1n,'Original window destruction releases the fixture record');
  service.close();check(!service.supports(0x13fa)&&!service.supports(0x13fb)&&!service.supports(0x144e)&&p.service===original&&p.windows===null,
   'Closing the window provider unregisters every new query and restores service ownership');
  rejected=false;try{await call('NtUserGetForegroundWindow');}catch(cause){rejected=String(cause).includes('no remaining input service');}
  check(rejected,'A closed query provider cannot continue serving a successful empty result');
  for(const mapping of [...m.mappings])m.unmap(mapping.base);check(m.usage().mappedBytes===0,'Both original query routes release all fixture mappings');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,originalUSER32:true,emptyForegroundInput:true,
  visibleWindowDoesNotCreateFocus:true,atomicOutputs:true,windowCallbacksModeled:true,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
