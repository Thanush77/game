// Recycle bounded worker storage through original Wine NT calls while keeping
// terminated thread objects, handles and waits distinct from their successors.
'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js'),
 D=require('../PCGameRuntime/WebKitGuestEngine/WindowsDisplay.js');
(async()=>{
 let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},round=n=>Math.ceil(n/4096)*4096,
  fixture=process.argv[2]||'Reports/local/webkit-translator-20261013/gta-startup-v1/child-fixture-v1',workersPerRoute=40;
 for(const useWineGate of [false,true]){
  const names=['ntdll.dll','kernelbase.dll','kernel32.dll'],modules=names.map(name=>({name,
   bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
  modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(fixture,'child-main.exe')))});
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:names,useWineGate}).prepare(),m=p.memory,
   s=new T.WindowsScheduler(p,{maximumThreads:2}),out=0x7300b000n,oa=out+0x80n,cid=out+0x100n,query=out+0x200n,
   code=0x79000000n,nt=(name,args)=>p.procedure(p.resolve('ntdll.dll',name),args),
   word=address=>new DataView(m.read(address,8).buffer).getBigUint64(0,true),
   put=(address,value)=>m.writeLoader(address,W.wordBytes(value)),
   create=(destination=out,object=0n,list=0n)=>nt('NtCreateThreadEx',[destination,0x1fffffn,object,(1n<<64n)-1n,code,0n,1n,0n,0n,0n,list]),
   rememberHandle=handle=>{check(!handles.has(handle),'Published thread handles never reuse a previous primary or alias');handles.add(handle);},
   open=async id=>{m.writeLoader(cid,[...W.wordBytes(0n),...W.wordBytes(id)]);const status=await nt('NtOpenThread',[out,0x100040n,oa,cid]);
    if(status===0n)rememberHandle(word(out));return status;},
   queryExit=async handle=>{check(await nt('NtQueryInformationThread',[handle,0n,query,48n,0n])===0n,
    'Original NT query accepts the retained thread handle');return word(query)&0xffffffffn;};
  const objectAttributes=new Uint8Array(48);new DataView(objectAttributes.buffer).setUint32(0,48,true);m.writeLoader(oa,objectAttributes);
  // The authored worker returns its actual TEB thread ID. Original service DLL
  // executable bytes remain unchanged under both supported NT boundaries.
  m.map(code,4096,E.READ|E.EXEC,[0x65,0x48,0x8b,4,0x25,0x48,0,0,0,0xc3]);
  const tlsRecords=p.order.filter(r=>r.tls),tlsOffset=round(tlsRecords.reduce((n,r)=>Math.max(n,r.tls.offset+r.tls.size),0)),
   tlsIndex=tlsRecords.reduce((n,r)=>Math.max(n,r.tls.index+1),0),template=Uint8Array.from([0x31,0x72,0xa6]),
   authoredTLS={name:'authored-reuse-tls.dll',preinitialized:true,tls:{offset:tlsOffset,size:4096,index:tlsIndex,template,callbacks:[]}};
  p.order.push(authoredTLS);
  const main={kind:'thread',id:p.threadId,access:0x1fffff,state:'ready',suspendCount:0,teb:0x72000000n,
   exitCode:null,startAddress:code};
  p.scheduler=s;s.running=true;s.current=main;s.threads.push(main);s.publishObject(main);
  const ids=new Set(),handles=new Set([main.handle]);let previous=null,teb=null,warm=null,mappingCount=null;
  const assertTerminal=async record=>{
   check(record.thread.state==='exited'&&record.thread.id===record.id&&record.thread.exitCode===record.exitCode,
    'Reusing storage preserves the old terminal object and exact exit code');
   check(await nt('NtWaitForSingleObject',[record.alias,0n,0n])===0n&&await queryExit(record.primary)===record.exitCode,
    'Old synchronization alias and primary query retain terminal semantics');
   check(await open(record.id)===0n&&s.object(word(out))===record.thread,
    'Original OpenThread finds the retired ID through its retained handles');
   check(await nt('NtClose',[word(out)])===0n,'A new alias for the terminal object closes independently');
   check(await nt('NtClose',[record.primary])===0n&&s.object(record.alias)===record.thread&&
    await queryExit(record.alias)===record.exitCode,'Closing the old primary preserves its remaining alias');
   check(await nt('NtClose',[record.alias])===0n,'The last old alias closes normally');
   check(await open(record.id)===0xc000000bn&&word(out)===0n,
    'A replaced ID becomes INVALID_CID after its final old handle closes');
  };
  const failedCreate=async(label,worker,status=BigInt(W.NT.NO_MEMORY),action=create,destination=out)=>{
   put(destination,0x123456789abcdef0n);
   const usage=JSON.stringify(m.usage()),maps=m.mappings.map(x=>({...x})),threads=s.threads.slice(),objects=s.objects.size,
    serial=s.nextHandle,tebBytes=m.read(worker.teb,8192),stackBytes=m.read(worker.stack,worker.stackBytes),tlsBytes=m.read(worker.teb+0x6000n+BigInt(tlsOffset),4096);
   check(await action()===status&&word(destination)===0x123456789abcdef0n,label+' returns failure without publishing an output');
   check(JSON.stringify(m.usage())===usage&&s.nextHandle===serial&&s.objects.size===objects&&
    s.threads.length===threads.length&&threads.every((t,i)=>s.threads[i]===t)&&m.mappings.length===maps.length&&
    maps.every((x,i)=>['base','size','linear','permissions','owner'].every(k=>m.mappings[i][k]===x[k])),
    label+' preserves mapping ownership, backing usage, scheduler slots and handles');
   check(m.read(worker.teb,8192).every((b,i)=>b===tebBytes[i])&&m.read(worker.stack,worker.stackBytes).every((b,i)=>b===stackBytes[i])&&
    m.read(worker.teb+0x6000n+BigInt(tlsOffset),4096).every((b,i)=>b===tlsBytes[i]),
    label+' preserves the existing worker bytes');
  };
  for(let index=0;index<workersPerRoute;index++){
   check(await create()===0n,'Original NtCreateThreadEx creates sequential worker '+index);
   const primary=word(out),thread=s.object(primary,'thread'),id=thread.id,tlsAddress=thread.teb+0x6000n+BigInt(tlsOffset);
   check(!ids.has(id)&&!handles.has(primary)&&id>main.id&&id<=0xffffffffn&&(!previous||id>previous.id),
    'Every successor receives a monotonically unique DWORD ID and handle');ids.add(id);rememberHandle(primary);
   if(teb===null)teb=thread.teb;
   check(s.threads.length===2&&s.threads[0]===main&&s.threads[1]===thread&&thread.teb===teb,
    'The worker reuses one bounded slot while preserving the main thread');
   check(thread.state==='suspended'&&thread.suspendCount===1&&word(thread.teb+0x30n)===teb&&word(thread.teb+0x48n)===id&&
    word(thread.teb+0x58n)===teb+0x5000n,'The successor owns a fresh suspended TEB identity and TLS vector');
   check(word(teb+0x5000n+BigInt(tlsIndex)*8n)===tlsAddress&&m.read(tlsAddress,4096).every((b,i)=>b===(template[i]||0))&&
    m.read(thread.stack,128).every(b=>b===0)&&word(teb+0x1480n)===0n&&word(teb+0x1758n)===0n,
    'Reused TLS, stack, dynamic TLS and COM state are freshly initialized');
   if(previous){
    check(!s.threads.includes(previous.thread)&&!m.mappings.some(x=>x.owner===previous.thread)&&
     m.mappings.filter(x=>x.owner===thread).length===6,'Only the old worker-owned mappings are retired');
    await assertTerminal(previous);
   }
   const usage=m.usage();if(!warm){warm=usage;mappingCount=m.mappings.length;}
   check(usage.allocatedWasmBytes===warm.allocatedWasmBytes&&usage.backingHighWater===warm.backingHighWater&&
    usage.mappedBytes===warm.mappedBytes&&m.mappings.length===mappingCount,'Repeated worker churn reuses backing without growing the mapping table');
   if(index===0)await failedCreate('A fully active pool',thread);
   const parent=m.saveContext();m.restoreContext(thread.context);s.current=thread;
   const result=await new W.RegionRunner(m,{returnAddress:0x71000ff0n,wineGate:useWineGate?0x71000100n:null,
    service:g=>p.service(g),budget:1000,timeoutMs:5000}).run();m.restoreContext(parent);s.current=main;
   check(result.returned&&result.value===id,'The actual successor executes with its own GS thread ID');
   m.writeLoader(thread.stack,new Uint8Array(128).fill(0x59));m.writeLoader(tlsAddress+32n,new Uint8Array(64).fill(0xa7));
   put(teb+0x1480n,0x1111222233334444n);put(teb+0x1758n,0x5555666677778888n);
   check(await open(id)===0n,'A live worker opens with independent query and synchronization rights');const alias=word(out);
   check(alias!==primary&&s.object(alias)===thread&&thread.handle===primary,'The alias shares the old object without replacing its primary handle');
   const exitCode=BigInt(0x200+index);check(await nt('NtTerminateThread',[primary,exitCode])===0n&&thread.state==='exited',
    'Original NtTerminateThread completes the worker before its slot can be recycled');
   previous={primary,alias,thread,id,exitCode};
  }
  const oldOutput=previous.thread.stack+2048n,oldAttributes=previous.thread.stack+512n,oldList=previous.thread.stack+1024n;
  await failedCreate('An output within the replacement slot',previous.thread,BigInt(W.NT.NO_MEMORY),()=>create(oldOutput),oldOutput);
  m.writeLoader(oldAttributes,objectAttributes);
  await failedCreate('Input attributes within the replacement slot',previous.thread,BigInt(W.NT.NO_MEMORY),()=>create(out,oldAttributes));
  put(oldList,8n);
  await failedCreate('An input attribute list within the replacement slot',previous.thread,BigInt(W.NT.NO_MEMORY),()=>create(out,0n,oldList));
  // Failed replacement must preserve the complete terminal worker, even when
  // the prospective layout changes or a foreign mapping occupies its gap.
  authoredTLS.tls.size=Number(s.threadStride);
  await failedCreate('An oversized replacement TLS layout',previous.thread);authoredTLS.tls.size=4096;
  const tlsExtent=round(tlsOffset+4096),foreign=teb+0x6000n+BigInt(tlsExtent)+4096n,foreignOwner={kind:'foreign-test'};
  m.map(foreign,4096,E.READ|E.WRITE,new Uint8Array(4096).fill(0xc3),foreignOwner);authoredTLS.tls.size=4096+0x3000;
  await failedCreate('A replacement colliding with a foreign mapping',previous.thread);
  check(m.read(foreign,4096).every(b=>b===0xc3)&&m.mappings.find(x=>x.base===foreign)?.owner===foreignOwner,
   'A failed replacement preserves foreign mapping bytes and ownership');
  authoredTLS.tls.size=4096;m.unmap(foreign);
  check(await create()===0n,'A valid retry still recycles the same worker slot after failed replacements');
  const final=s.object(word(out),'thread');rememberHandle(final.handle);check(final.teb===teb&&final.id>previous.id&&s.threads.length===2,
   'Failed replacements neither lose the reusable slot nor reuse a prior ID');await assertTerminal(previous);
  check(ids.size===workersPerRoute,'More than32 sequential workers retain distinct identities in a capacity2 pool');
  // Use the original Win32u wrappers and the real ownership providers. No
  // successful native APIs or lifecycle callbacks are substituted by the test.
  const driver=new W.PortableImage(new Uint8Array(fs.readFileSync(
   'ThirdParty/build/wine-interpreter-x64/dlls/win32u/x86_64-windows/win32u.dll')));driver.map(m);
  p.user=new U.UserServices(m,{user32Base:code});
  const workerCall=async(thread,name,args)=>{
   const saved=m.saveContext(),resident=s.current,registers=Array(16).fill(0n),rsp=thread.stack+BigInt(thread.stackBytes)-40n;
   registers[4]=rsp;for(const [i,r] of [1,2,8,9].entries())registers[r]=args[i]||0n;
   m.writeLoader(rsp,W.wordBytes(0x71000ff0n));m.setState({rip:driver.export(name),registers,gsBase:thread.teb});s.current=thread;
   try{const result=await new W.RegionRunner(m,{returnAddress:0x71000ff0n,wineGate:useWineGate?0x71000100n:null,
     service:g=>p.service(g),budget:1000,timeoutMs:5000}).run();
    check(result.returned&&result.hostCalls===1,'Original Win32u '+name+' returns through its declared boundary');return result.value;
   }finally{m.restoreContext(saved);s.current=resident;}
  };
  check(await workerCall(final,'NtUserCallNoParam',[7n])===0n,'Original USER exit marks a real worker lifecycle record');
  check(await nt('NtTerminateThread',[final.handle,71n])===0n&&!p.user.canRetireThread(final),
   'An exited worker with an undetached USER record remains ineligible');
  await failedCreate('A worker retaining undetached USER lifecycle',final);
  check(await workerCall(final,'NtUserCallNoParam',[8n])===0n&&p.user.canRetireThread(final),
   'Completing original USER detach makes its terminal ownership eligible');
  check(await create()===0n,'A detached USER worker can be recycled');const successor=s.object(word(out),'thread');rememberHandle(successor.handle);
  check(successor.teb===final.teb&&successor.id>final.id&&p.user.stats().threads.length===0&&p.user.stats().threadDisposals===1&&
   await queryExit(final.handle)===71n,'Recycling retires only the old USER lifecycle while retaining its thread exit metadata');
  check(await workerCall(successor,'NtUserCallNoParam',[7n])===0n&&await workerCall(successor,'NtUserCallNoParam',[8n])===0n&&
   p.user.stats().threads[0].threadId===successor.id.toString(16).padStart(16,'0'),
   'The new ID can enter and detach USER at the same TEB without inheriting the old record');
  const display=new D.DisplayServices(p),dc=await workerCall(successor,'NtUserGetDC',[0n]);
  check(dc>0n&&display.contexts.get(dc)?.leaseTEB===successor.teb,'Original GetDC creates an actual worker-owned common DC lease');
  check(await nt('NtTerminateThread',[successor.handle,72n])===0n&&!display.canRetireThread(successor),
   'An exited worker retaining a common DC lease remains ineligible');
  await failedCreate('A worker retaining an owned common DC lease',successor);
  check(await workerCall(successor,'NtUserReleaseDC',[0n,dc])===1n&&!display.contexts.has(dc)&&display.canRetireThread(successor),
   'Original ReleaseDC releases the precise lease before reuse becomes eligible');
  check(await create()===0n,'Releasing the old DC permits worker reuse');const afterDC=s.object(word(out),'thread');rememberHandle(afterDC.handle);
  check(afterDC.id>successor.id&&afterDC.teb===teb&&await queryExit(successor.handle)===72n,
   'DC cleanup preserves old terminal metadata and gives its successor a fresh identity');
  s.running=false;s.current=null;p.state='failed';p.close();
  check(m.usage().mappedBytes===0&&s.objects.size===0&&s.threads.length===0,'Process teardown releases reused storage and all retained handles');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,workersPerRoute,capacity:2,retainedTerminalHandles:true,
  boundedBackingReuse:true,atomicReplacementFailures:true,protectedCallerRanges:true,ownedUserAndDCGuards:true,
  nativeParallelism:false,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
