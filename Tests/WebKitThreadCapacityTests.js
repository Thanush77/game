// Real original NT workers, private TEB/stack execution, and bounded metadata.
'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js');
(async()=>{
 let checks=0;const failures=[],check=(v,m)=>{checks++;if(!v)failures.push(m);},names=['ntdll.dll','kernelbase.dll','kernel32.dll'],
  modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
 modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[2],'child-main.exe')))});
 for(const useWineGate of [false,true])for(const capacity of [8,16,32]) {
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:names,useWineGate}).prepare(),m=p.memory,
   initial=m.usage(),s=new T.WindowsScheduler(p,{maximumThreads:capacity}),out=0x7300b000n,code=0x7e100000n,
   nt=(name,args)=>p.procedure(p.resolve('ntdll.dll',name),args),word=()=>new DataView(m.read(out,8).buffer).getBigUint64(0,true),workers=[];
  check(m.usage().allocatedWasmBytes===initial.allocatedWasmBytes,'Thread capacity does not allocate guest stacks eagerly');
  p.scheduler=s;s.running=true;s.current={kind:'thread',id:p.threadId,access:0x1fffff,state:'ready',teb:0x72000000n};
  s.threads.push(s.current);s.publishObject(s.current);const main=s.current;
  // GS:[48] is the real worker's TEB thread ID, not an immediate expected ID.
  m.map(code,4096,5,[0x65,0x48,0x8b,4,0x25,0x48,0,0,0,0xc3]);
  const create=(stackBytes=0)=>nt('NtCreateThreadEx',[out,0x1fffffn,0n,(1n<<64n)-1n,code,0n,1n,0n,BigInt(stackBytes),0n,0n]);
  if(capacity===32) {
   const before=m.usage(),serial=s.nextHandle; m.writeLoader(out,W.wordBytes(0x1234n));
   p.order.push({name:'authored-oversized-tls.dll',tls:{offset:0,size:0x400000,index:0,template:new Uint8Array(1)}});
   check(await create()===BigInt(W.NT.NO_MEMORY),'TLS cannot overlap the bounded worker stack or adjacent slot');p.order.pop();
   check(s.creationFailures.at(-1).reason==='thread-layout'&&s.nextHandle===serial&&word()===0x1234n&&m.usage().mappedBytes===before.mappedBytes,'Oversized layout fails before publishing memory or a handle');
  }
  for(let i=1;i<capacity;i++) {
   check(await create(i===1?0x100000:65536)===0n,'Original NT worker '+i+'/'+capacity+' creates successfully');
   const t=s.objects.get(word());workers.push(t);
   check(t.kind==='thread'&&t.state==='suspended'&&t.suspendCount===1&&t.stackBytes===(i===1?0x100000:65536),'Published worker owns the requested suspended stack');
   check(t.teb>=0x76000000n&&t.stack+BigInt(t.stackBytes)<=0x7e000000n&&t.stack>t.teb+0x7000n,'Worker stays inside the existing reserved arena');
   const v=new DataView(m.read(t.teb,0x1800).buffer);
   check(v.getBigUint64(0x30,true)===t.teb&&v.getBigUint64(0x48,true)===t.id&&v.getBigUint64(0x1260,true)===t.teb+0x1268n,'Private TEB identity and Unicode scratch pointers');
   m.writeLoader(t.teb+0x1268n,[i]);
  }
  check(new Set(workers.map(t=>t.teb)).size===capacity-1&&new Set(workers.map(t=>t.id)).size===capacity-1,'Every worker has a distinct TEB and thread ID');
  check(workers.every((t,i)=>m.read(t.teb+0x1268n,1)[0]===i+1),'Filling the pool does not alias earlier workers');
  const usage=m.usage(),serial=s.nextHandle;m.writeLoader(out,W.wordBytes(0xabcdn));
  check(await create()===BigInt(W.NT.NO_MEMORY)&&word()===0xabcdn&&s.nextHandle===serial&&s.threads.length===capacity,'The configured cap remains a real atomic resource failure');
  check(m.usage().mappedBytes===usage.mappedBytes&&s.creationFailures.at(-1).reason==='thread-count','Capacity failure creates no partial stack/mappings');
  for(const t of workers) {
   check(await nt('NtResumeThread',[t.handle,0n])===0n&&t.state==='ready','Original NT resumes the owned suspended worker');
   const parent=m.saveContext();m.restoreContext(t.context);s.current=t;
   const result=await new W.RegionRunner(m,{returnAddress:0x71000ff0n,wineGate:useWineGate?0x71000100n:null,service:g=>p.service(g),budget:1000}).run();
   check(result.returned&&result.value===t.id,'Actual worker code reads its own thread ID through GS');
   m.restoreContext(parent);s.current=main;
   check(await nt('NtTerminateThread',[t.handle,37n])===0n&&await nt('NtWaitForSingleObject',[t.handle,0n,0n])===0n,'Real thread exit satisfies its original NT wait');
   check(await nt('NtClose',[t.handle])===0n&&!s.objects.has(t.handle),'Thread handle closes without altering other thread objects');
  }
  check(s.objects.size===1&&workers.every(t=>t.state==='exited'&&t.exitCode===37n),'Worker lifecycle leaves only the real main handle');
  s.running=false;p.state='failed';p.close();check(!m.usage().mappedBytes&&!s.objects.size,'Process close releases every worker mapping and context');
 }
 // Full1536-entry table stays below dataStart and clear of all CPU state.
 {const m=new E.GuestMemory(),base=0x1000n,data=0x180000000n,xmm=new Uint8Array(256).fill(0x59),code=[0x48,0x8b,0,0x0f,5];
  const fence=new Uint8Array(m.memory.buffer,57344,8192);fence.fill(0xa5);m.map(base,4096,5,code);
  m.mapMany(Array.from({length:1535},(_,i)=>({address:data+BigInt(i*4096),size:8,permissions:3,bytes:W.wordBytes(BigInt(i))})));
  const r=Array(16).fill(0n);r[0]=data+1534n*4096n;m.setState({rip:base,registers:r,xmm});
  check(m.mappings.length===1536&&new Uint8Array(m.memory.buffer,57344,8192).every(v=>v===0xa5),'Maximum metadata does not overwrite its boundary fence');
  const region=await E.compile(m,base,code);check(region.run(1)===E.STATUS.BUDGET&&m.state().registers[0]===1534n&&m.state().xmm.every(v=>v===0x59),'Last mapping executes through real Wasm lookup without corrupting vector state');
  const before=m.usage(),generation=m.generation;let rejected=false;try{m.map(data+0x1000000n,8,3);}catch(_){rejected=true;}
  check(rejected&&generation===m.generation&&JSON.stringify(before)===JSON.stringify(m.usage()),'Mapping bound remains atomic after thread-capacity expansion');
 }
 console.log(JSON.stringify({passed:!failures.length,checks,failures,originalNtRoutes:2,threadCapacities:[8,16,32],threadArenaBytes:134217728,
  mappingCapacity:1536,nativeParallelism:false,eagerGuestStackAllocation:false,gameplayQualified:false}));if(failures.length)process.exitCode=1;
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
