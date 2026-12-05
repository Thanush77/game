'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js');
(async()=>{
 let checks=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);},names=['ntdll.dll','kernelbase.dll','kernel32.dll'],
 modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
 modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[2],'child-main.exe')))});
 for(const useWineGate of [false,true]) {
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:names,useWineGate}).prepare(),m=p.memory,
   s=new T.WindowsScheduler(p,{maximumHandles:4096}),out=0x7300b000n,code=0x79000000n,
   nt=(fn,args)=>p.procedure(p.resolve('ntdll.dll',fn),args),word=()=>new DataView(m.read(out,8).buffer).getBigUint64(0,true),events=[];
  m.map(code,4096,5,[0x31,0xc0,0xc3]);p.scheduler=s;s.running=true;
  s.current={kind:'thread',id:p.threadId,access:0x1fffff,state:'ready',teb:0x72000000n};s.threads.push(s.current);s.publishObject(s.current);
  const initialBytes=m.usage().allocatedWasmBytes;
  for(let i=0;i<128;i++) {
   check(await nt('NtCreateEvent',[out,0x1fffffn,0n,1n,0n])===0n,'Original NT publishes real event above the former64-handle cap');events.push(word());
  }
  check(new Set(events).size===128&&s.objects.size===129&&s.threads.length===1,'All handles are distinct owned event objects');
  check(m.usage().allocatedWasmBytes===initialBytes,'Larger metadata budget does not allocate guest RAM eagerly');
  check(await nt('NtCreateThreadEx',[out,0x1fffffn,0n,(1n<<64n)-1n,code,0n,1n,0n,0n,0n,0n])===0n,'A real worker can start after128 events exist');const worker=word();
  check(s.objects.get(worker)?.kind==='thread'&&s.threads.length===2,'Successful creation has a real private worker context');
  for(const event of [events[0],events[63],events[127]]) {
   check(await nt('NtSetEvent',[event,0n])===0n&&await nt('NtWaitForSingleObject',[event,0n,0n])===0n,'Early and late events retain actual signal/wait semantics');
   check(!s.objects.get(event).signaled,'Synchronization event is consumed by the actual wait');
  }
  while(s.objects.size<4096){check(await nt('NtCreateEvent',[out,0x1fffffn,0n,1n,0n])===0n,'Configured handle capacity can be filled without aliasing');events.push(word());}
  m.writeLoader(out,W.wordBytes(0xabcdn));const serial=s.nextHandle;
  check(await nt('NtCreateEvent',[out,0x1fffffn,0n,1n,0n])===BigInt(W.NT.NO_MEMORY)&&word()===0xabcdn&&s.objects.size===4096&&s.nextHandle===serial,'New resource bound still fails atomically');
  const closed=events.pop();check(await nt('NtClose',[closed])===0n&&!s.objects.has(closed),'Closing an event releases one real table entry');
  check(await nt('NtCreateEvent',[out,0x1fffffn,0n,1n,0n])===0n&&word()!==closed&&!s.objects.has(closed),'Freed capacity can be reused without reviving a stale handle');events.push(word());
  for(const event of events)check(await nt('NtClose',[event])===0n,'Every created event can be closed independently');
  check(s.objects.size===2&&s.objects.get(worker)?.kind==='thread','Event cleanup preserves the real main and worker objects');
  const inventory=s.handleInventory();check(inventory.live===2&&inventory.aliases===0&&inventory.byKind.thread===2&&inventory.activity.peak===4096&&inventory.activity.byKind.event===events.length+1,'Inventory distinguishes real event allocation, closes and independent thread objects');
  check(inventory.activity.published-inventory.activity.closed===inventory.live,'Every live handle is explained by actual creation and close counts');
  s.running=false;p.state='failed';p.close();check(!m.usage().mappedBytes&&!s.objects.size,'Process cleanup releases the worker and all guest mappings');
  const final=s.handleInventory();check(final.live===0&&final.activity.published-final.activity.closed-final.activity.cleanupReleased===0,'Teardown accounts for every remaining handle without fabricating closes');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,maximumHandles:4096,realEventAndThreadObjects:true,eagerGuestRAMIncrease:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
