// Microsoft documents32 significant HANDLE bits on64-bit Windows:
// https://learn.microsoft.com/en-us/windows/win32/winprog64/interprocess-communication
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
   s=new T.WindowsScheduler(p),out=0x7300b000n,query=out+0x100n,cid=out+0x200n,code=0x79000000n,
   call=(dll,fn,args)=>p.procedure(p.resolve(dll,fn),args),nt=(fn,args)=>call('ntdll.dll',fn,args),word=a=>new DataView(m.read(a,8).buffer).getBigUint64(0,true),
   lower=h=>BigInt.asUintN(32,h),upper=h=>0x5a5a5a5a00000000n|lower(h);
  m.map(code,4096,5,[0x31,0xc0,0xc3]);p.scheduler=s;s.running=true;
  const main={kind:'thread',id:p.threadId,access:0x1fffff,state:'ready',teb:0x72000000n,exitCode:null,startAddress:code};
  s.current=main;s.threads.push(main);s.publishObject(main);
  check(await nt('NtCreateEvent',[out,0x1fffffn,0n,1n,0n])===0n,'Original NT event creation succeeds');const event=word(out);
  check(event===lower(event)&&event>0n,'Published event survives documented32-bit handle storage');
  check(await call('kernel32.dll','SetEvent',[lower(event)])===1n&&await call('kernel32.dll','WaitForSingleObject',[lower(event),0n])===0n,'Original Win32 signal/wait accepts truncated HANDLE');
  check(await nt('NtSetEvent',[upper(event),0n])===0n&&await nt('NtWaitForSingleObject',[lower(event),0n,0n])===0n,'Only documented lower32 handle bits select the actual object');
  check(await call('kernel32.dll','CloseHandle',[lower(event)])===1n&&!s.objects.has(event),'Original Win32 close retires a32-bit-stored handle');
  check(await nt('NtSetEvent',[upper(event),0n])===BigInt(W.NT.INVALID_HANDLE),'Closed handles stay invalid through equivalent encodings');
  check(await nt('NtCreateSemaphore',[out,0x1fffffn,0n,0n,2n])===0n,'Real semaphore publishes');const sem=word(out);
  check(sem===lower(sem)&&await nt('NtReleaseSemaphore',[upper(sem),1n,0n])===0n&&await nt('NtWaitForSingleObject',[lower(sem),0n,0n])===0n,'Semaphore release/wait uses one shared object across handle representations');
  check(await nt('NtClose',[upper(sem)])===0n&&!s.objects.has(sem),'Canonical close removes the real semaphore table entry');
  check(await nt('NtCreateThreadEx',[out,0x1fffffn,0n,(1n<<64n)-1n,code,0n,1n,0n,0n,0n,0n])===0n,'Real worker publishes');const workerHandle=word(out),worker=s.object(workerHandle,'thread');
  check(workerHandle===lower(workerHandle),'Worker handle survives32-bit storage');m.writeLoader(cid,[...W.wordBytes(0n),...W.wordBytes(worker.id)]);
  check(await nt('NtOpenThread',[out,0x40n,0n,cid])===0n,'Query-only alias publishes');const alias=word(out);
  check(await nt('NtQueryInformationThread',[upper(alias),9n,query,8n,0n])===0n&&word(query)===code,'Thread query resolves canonical alias identity');
  check(await nt('NtResumeThread',[upper(alias),0n])===0xc0000022n&&worker.state==='suspended','Canonicalization cannot bypass alias-specific access rights');
  check(await nt('NtClose',[upper(alias)])===0n&&!s.objects.has(alias)&&!s.handleAccess.has(alias)&&s.object(workerHandle)===worker,'Alias close retires its exact rights without closing the underlying worker');
  for(const pseudo of [(1n<<64n)-2n,0xfffffffen])check(await nt('NtQueryInformationThread',[pseudo,0n,query,48n,0n])===0n&&word(query+24n)===main.id,'Current-thread pseudo handle accepts standard32/64 representations');
  check(!s.owns(0x5a100000n)&&!s.owns(0x600000005a100000n),'Foreign namespaces cannot be captured by upper handle bits');
  s.running=false;p.state='failed';p.close();check(!s.objects.size&&!s.handleAccess.size&&!m.usage().mappedBytes,'Equivalent handle encodings leave no aliases or mappings after teardown');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,significantHandleBits:32,aliasRightsPreserved:true,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
