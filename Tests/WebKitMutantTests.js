'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),B=require('../PCGameRuntime/WebKitGuestEngine/WindowsBootstrapEvents.js');
(async()=>{
 let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
 for(const useWineGate of [false,true]){
  const dir='PCGameRuntime/Fixtures/jit-free-wine-process',names=['process-main.exe','ntdll.dll','kernel32.dll','kernelbase.dll'],
   modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(path.join(dir,name)))})),
   p=new P.WindowsProcess({modules,main:names[0],preinitialized:names.slice(1),useWineGate}).prepare(),m=p.memory,
   s=new T.WindowsScheduler(p),a=0x73008000n,oa=a+128n,info=a+256n,ret=info+32n;
  p.scheduler=s;const boot=new B.BootstrapEvents(p,s),old=p.service.bind(p);
  p.service=gate=>boot.supports(Number(m.state().registers[0]&0xffffffffn))?boot.call(gate):old(gate);
  const call=(name,args)=>p.procedure(p.resolve('ntdll.dll',name),args),
   word=at=>new DataView(m.read(at,8).buffer).getBigUint64(0,true),put=(at,n)=>m.writeLoader(at,W.wordBytes(n)),
   count=()=>new DataView(m.read(info,4).buffer).getInt32(0,true),query=h=>call('NtQueryMutant',[h,0n,info,8n,ret]),
   wait=h=>call('NtWaitForSingleObject',[h,0n,a+64n]),release=h=>call('NtReleaseMutant',[h,info]),
   create=(owned=0n,access=0x1f0001n,attrs=0n,output=a)=>call('NtCreateMutant',[output,access,attrs,owned]);
  put(a,0xfeedn);put(a+64n,0n);m.writeLoader(info,new Uint8Array(40).fill(0xa5));
  check(await create(0xabcdef00000001n,0x1234001f0001n)===0n,'Original NT creates an initially owned mutex during DLL bootstrap with ABI padding');
  const h=word(a),o=s.objects.get(h);check(o.kind==='mutant'&&o.owner===p.threadId&&o.count===1&&s.ownedMutants.has(o),'Bootstrap owns a real scheduler mutex');
  check(await query(h)===0n&&count()===0&&m.read(info+4n,2).join(',')==='1,0'&&word(ret)===0xa5a5a5a500000008n,'Original query returns recursion/ownership and exact ULONG length');
  check(m.read(info+6n,2).every(v=>v===0xa5),'Query preserves structure padding');
  check(await release(h)===0n&&count()===0&&o.owner===null&&!s.ownedMutants.has(o),'Bootstrap release returns previous count and relinquishes ownership');
  check(await release(h)===0xc0000046n&&count()===1,'Unowned release returns MUTANT_NOT_OWNED and original previous count');
  const win32=await p.procedure(p.resolve('kernel32.dll','CreateMutexW'),[0n,1n,0n]);
  check(win32!==0n&&s.objects.get(win32)?.owner===p.threadId,'Original Win32 CreateMutexW uses the same real bootstrap ownership');
  check(await p.procedure(p.resolve('kernel32.dll','ReleaseMutex'),[win32])===1n&&s.objects.get(win32).owner===null,'Original Win32 ReleaseMutex relinquishes ownership');
  check(await call('NtClose',[win32])===0n,'Win32 mutex has ordinary owned handle cleanup');
  const main={id:p.threadId,kind:'thread',access:0x1fffff,state:'ready',teb:0x72000000n,tasks:[],wait:null,suspendCount:0};
  const worker={id:p.threadId+1n,kind:'thread',access:0x1fffff,state:'ready',teb:0x76000000n,tasks:[],wait:null,suspendCount:0};
  s.running=true;s.current=main;s.threads.push(main,worker);
  check(await wait(h)===0n&&o.owner===main.id&&o.count===1,'A real original NT wait acquires an unowned mutex');
  check(await wait(h)===0n&&o.count===2,'Recursive owner wait never blocks');
  check(await query(h)===0n&&count()===-1&&m.read(info+4n,1)[0]===1,'Recursive query reports 1 minus acquisition count');
  s.current=worker;check(await wait(h)===0x102n&&o.count===2,'Another thread times out without acquiring or consuming the mutex');
  check(await release(h)===0xc0000046n&&count()===-1&&o.count===2,'A non-owner cannot release another thread mutex');
  check(await query(h)===0n&&m.read(info+4n,1)[0]===0,'Query reports ownership for the actual caller');
  s.current=main;check(await release(h)===0n&&count()===-1&&o.count===1,'Recursive release preserves the remaining acquisition');
  check(await call('NtReleaseMutant',[h,0xdeadbeefn])===BigInt(W.NT.ACCESS_VIOLATION)&&o.count===1,'Invalid previous-count output cannot release ownership');
  check(await release(h)===0n&&o.count===0&&o.owner===null,'Last release makes the mutex available');
  // Wait-all must not acquire the mutex when a different object is unsignaled.
  check(await call('NtCreateEvent',[a+8n,0x1f0003n,0n,0n,0n])===0n,'Real manual event accompanies wait-all');
  const event=word(a+8n);put(a+32n,h);put(a+40n,event);
  check(await call('NtWaitForMultipleObjects',[2n,a+32n,0n,0n,a+64n])===0x102n&&o.owner===null,'Timed out wait-all consumes no partial mutex ownership');
  check(await call('NtSetEvent',[event,0n])===0n&&await call('NtWaitForMultipleObjects',[2n,a+32n,0n,0n,a+64n])===0n&&o.owner===main.id,'Ready wait-all acquires the real mutex atomically');
  // Actual original NT blocking path retains the boundary and the waiter ID.
  s.current=worker;check(await wait(h)===0x102n&&worker.state==='ready','Zero-timeout waits never suspend the caller');
  const blocked=await call('NtWaitForSingleObject',[h,0n,0n]).then(()=>null,error=>error);
  check(blocked?.message==='Blocked/exited guest requires a thread scheduler'&&worker.state==='waiting'&&worker.wait.threadId===worker.id,
   'An original indefinite NT wait genuinely suspends with its exact caller identity');
  worker.context=m.saveContext();check(s.readyWait(worker.wait)===null,'A blocked waiter cannot acquire a live foreign owner');
  s.finishThread(main,0n);check(o.owner===null&&o.abandoned&&o.count===0&&!s.ownedMutants.has(o),'Thread exit abandons every recursive ownership');
  s.current=main;s.completeWaits();m.restoreContext(worker.context);
  check(worker.state==='ready'&&worker.wait===null&&m.state().registers[0]===0x80n&&o.owner===worker.id&&!o.abandoned&&o.count===1,
   'Completion returns abandoned status and ownership to the waiting thread, not the scheduler current thread');s.current=worker;
  check(await query(h)===0n&&count()===0&&m.read(info+4n,2).join(',')==='1,0','Acquired abandoned mutex queries as owned and no longer abandoned');
  check(await release(h)===0n&&await wait(h)===0n,'Abandoned status is consumed once');
  o.count=0x7fffffff;check(await wait(h)===0xc0000191n&&o.count===0x7fffffff,'Recursion overflow returns a precise failure without mutation');o.count=1;
  check(await call('NtQueryMutant',[h,9n,info,8n,ret])===BigInt(W.NT.INVALID_INFO_CLASS),'Unsupported query class fails explicitly');
  check(await call('NtQueryMutant',[h,0n,info,7n,ret])===BigInt(W.NT.INFO_LENGTH),'Incorrect basic-information size fails');
  const before=m.read(info,40);check(await call('NtQueryMutant',[h,0n,info,8n,info+1n])===BigInt(W.NT.INVALID_PARAMETER)&&m.read(info,40).every((v,i)=>v===before[i]),'Overlapping query outputs fail before either write');
  check(await call('NtReleaseMutant',[event,info])===0xc0000024n,'An event cannot masquerade as a mutex');
  put(a+16n,0xfeedn);check(await create(0n,0x1f0003n,0n,a+16n)===BigInt(W.NT.NOT_SUPPORTED)&&word(a+16n)===0xfeedn,'Unsupported access publishes no substitute handle');
  check(await create(0n,0n,0n,a+16n)===0n,'Restricted mutex records only requested access');const restricted=word(a+16n);
  check(await query(restricted)===0xc0000022n&&await wait(restricted)===0xc0000022n,'Query and wait enforce their separate granted rights');
  const attr=new Uint8Array(48),av=new DataView(attr.buffer);av.setUint32(0,48,true);av.setUint32(24,0x80,true);m.writeLoader(oa,attr);
  check(await create(0n,0x1f0001n,oa,a+24n)===0n,'Anonymous OBJ_OPENIF from CreateMutexW is accepted');const anonymous=word(a+24n);
  av.setBigUint64(16,oa+48n,true);m.writeLoader(oa,attr);put(a+24n,0xfeedn);
  check(await create(0n,0x1f0001n,oa,a+24n)===BigInt(W.NT.NOT_SUPPORTED)&&word(a+24n)===0xfeedn,'Named-object namespace remains explicitly unsupported');
  const oldMaximum=s.maximumHandles,oldSerial=s.nextHandle,oldOwned=s.ownedMutants.size;s.maximumHandles=s.objects.size;put(a+24n,0xfeedn);
  check(await create(1n,0x1f0001n,0n,a+24n)===BigInt(W.NT.NO_MEMORY)&&word(a+24n)===0xfeedn&&s.nextHandle===oldSerial&&s.ownedMutants.size===oldOwned,
   'Handle-cap failure publishes no ownership or partial output');s.maximumHandles=oldMaximum;
  // Close does not release a mutex still owned by a live thread. The thread
  // owns that kernel object independently of its user-visible handle.
  check(await call('NtClose',[h])===0n&&!s.objects.has(h)&&s.ownedMutants.has(o),'Closing the last handle preserves live thread ownership');
  check(await query(h)===BigInt(W.NT.INVALID_HANDLE),'Closed mutex handles are stale');s.finishThread(worker,0n);
  check(!s.ownedMutants.has(o)&&o.abandoned&&o.owner===null,'Exit retires a closed owned mutex without retaining its owner');
  for(const handle of [event,restricted,anonymous])check(await call('NtClose',[handle])===0n,'Remaining owned handles close normally');
  s.running=false;s.current=null;p.close();check(!s.objects.size&&!s.ownedMutants.size&&!m.usage().mappedBytes,'Forced cleanup releases mutex objects and guest mappings');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,anonymousMutants:true,recursiveOwnership:true,abandonedWaits:true,namedMutants:false,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
