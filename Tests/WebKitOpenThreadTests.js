// Exercise original Wine NT and Win32 stubs against real scheduler objects.
'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js');
(async()=>{
 let checks=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);};
 for(const wineGate of [false,true]){
  const names=['ntdll.dll','kernelbase.dll','kernel32.dll'],modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
  modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[2],'child-main.exe')))});
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:names,useWineGate:wineGate}).prepare(),m=p.memory,
   s=new T.WindowsScheduler(p),a=0x7300b000n,oa=a+0x80n,cid=a+0x100n,out=a+0x200n,name=a+0x300n,string=a+0x340n,code=0x79000000n,
   put=(address,n)=>m.writeLoader(address,W.wordBytes(BigInt(n))),word=address=>new DataView(m.read(address,8).buffer).getBigUint64(0,true),
   call=(dll,fn,args)=>p.procedure(p.resolve(dll,fn),args),nt=(fn,args)=>call('ntdll.dll',fn,args),
   attributes=(flags=0)=>{const b=new Uint8Array(48),v=new DataView(b.buffer);v.setUint32(0,48,true);v.setUint32(24,flags,true);m.writeLoader(oa,b);},
   identify=id=>m.writeLoader(cid,[...W.wordBytes(0n),...W.wordBytes(id)]),
   open=(rights=0x40n,destination=a,object=oa,id=cid)=>nt('NtOpenThread',[destination,rights,object,id]);
  m.map(code,4096,E.READ|E.EXEC,[0x31,0xc0,0xc3]);p.scheduler=s;s.running=true;
  const main={kind:'thread',id:p.threadId,access:0x1fffff,state:'ready',suspendCount:0,teb:0x72000000n,exitCode:null,startAddress:code};
  s.current=main;s.threads.push(main);s.publishObject(main);attributes();
  check(await nt('NtCreateThreadEx',[a,0x1fffffn,oa,(1n<<64n)-1n,code,0n,1n,0n,0n,0n,0n])===0n,'Original create stub publishes a real suspended worker');
  const primary=word(a),worker=s.object(primary,'thread'),primaryCount=s.objects.size;identify(worker.id);
  check(await open()===0n,'NtOpenThread resolves an existing scheduler thread');const queryHandle=word(a);
  check(queryHandle!==primary&&s.object(queryHandle)===worker&&worker.handle===primary&&s.objects.size===primaryCount+1,'Alias identity shares thread state without changing the primary handle');
  check(await nt('NtQueryInformationThread',[queryHandle,9n,out,8n,0n])===0n&&word(out)===code,'Query alias exposes the real start address');
  check(await nt('NtResumeThread',[queryHandle,0n])===0xc0000022n&&worker.state==='suspended'&&worker.suspendCount===1,'Query-only alias cannot resume or change its thread');
  check(await open(2n)===0n,'Independent resume-only alias opens');const resumeHandle=word(a);
  check(await nt('NtQueryInformationThread',[resumeHandle,9n,out,8n,0n])===0xc0000022n,'Resume alias cannot inherit query rights from its target');
  check(await nt('NtResumeThread',[resumeHandle,out])===0n&&word(out)%0x100000000n===1n&&worker.state==='ready'&&worker.suspendCount===0,'Resuming through an alias changes the same underlying worker');
  check(await nt('NtClose',[resumeHandle])===0n&&!s.objects.has(resumeHandle)&&!s.handleAccess.has(resumeHandle)&&s.object(primary)===worker,'Closing an alias retires its rights and preserves the primary thread');
  identify(worker.id);attributes(2);
  const win=await call('kernel32.dll','OpenThread',[0x400n,1n,worker.id]);
  check(win!==0n&&s.object(win)===worker&&s.grantedAccess(win,worker)===0x400,'Original Win32 OpenThread supports inherit and exact requested limited-set rights');
  const label=Uint8Array.from(Buffer.from('Video worker','utf16le')),descriptor=new Uint8Array(16),dv=new DataView(descriptor.buffer);
  m.writeLoader(name,label);dv.setUint16(0,label.length,true);dv.setUint16(2,label.length,true);dv.setBigUint64(8,name,true);m.writeLoader(string,descriptor);
  check(await nt('NtSetInformationThread',[queryHandle,38n,string,16n])===0xc0000022n&&worker.name===undefined,'A query alias cannot change the shared thread name');
  check(await nt('NtSetInformationThread',[win,38n,string,16n])===0n&&worker.name==='Video worker','Limited-set alias updates the actual shared thread');
  identify(worker.id|(0xabcden<<32n));attributes();check(await open()===0n&&s.object(word(a))===worker,'Pinned Wine truncates CLIENT_ID thread to DWORD');await nt('NtClose',[word(a)]);
  identify(main.id);check(await open()===0n&&s.object(word(a))===main,'Main thread can also be opened by its real ID');await nt('NtClose',[word(a)]);
  identify(0x7fffffffn);put(a,0xa5a5a5a5a5a5a5a5n);const count=s.objects.size;
  check(await open()===0xc000000bn&&word(a)===0n&&s.objects.size===count,'Unknown thread ID returns INVALID_CID and a null handle');
  identify(worker.id);
  for(const [destination,object,id,rights,status] of [[0xdeadbeefn,oa,cid,0x40n,W.NT.ACCESS_VIOLATION],[a,oa,0xdeadbeefn,0x40n,W.NT.ACCESS_VIOLATION],[cid,oa,cid,0x40n,W.NT.INVALID_PARAMETER],[oa,oa,cid,0x40n,W.NT.INVALID_PARAMETER],[a,oa,cid,0x80000000n,W.NT.NOT_SUPPORTED]]){
   put(a,0xa5a5a5a5a5a5a5a5n);const before=m.read(cid,16),n=s.objects.size,serial=s.nextHandle;
   check(await open(rights,destination,object,id)===BigInt(status)&&word(a)===0xa5a5a5a5a5a5a5a5n&&s.objects.size===n&&s.nextHandle===serial&&m.read(cid,16).every((b,i)=>b===before[i]),'Invalid metadata/output does not publish a handle or change input bytes');
  }
  const oldNext=s.nextHandle;s.nextHandle=0x60100000n;check(await open()===BigInt(W.NT.NO_MEMORY)&&word(a)===0n&&s.objects.size===count,'Exhausted handle arena returns null without publishing an alias');s.nextHandle=oldNext;
  check(await open(0x100000n)===0n,'Synchronization-only alias opens');const waitHandle=word(a);s.finishThread(worker,42n);
  check(await nt('NtWaitForSingleObject',[waitHandle,0n,0n])===0n,'Alias observes actual worker termination');
  check(await nt('NtQueryInformationThread',[queryHandle,0n,out,48n,0n])===0n&&Number(word(out)&0xffffffffn)===42,'Existing query alias observes shared exit status');
  check(await nt('NtClose',[primary])===0n&&s.object(queryHandle)===worker,'Closing primary handle leaves independently opened aliases valid');
  for(const h of [queryHandle,win,waitHandle])check(await nt('NtClose',[h])===0n,'Every remaining worker alias closes independently');
  s.running=false;p.state='failed';p.close();check(s.objects.size===0&&s.handleAccess.size===0&&m.usage().mappedBytes===0,'Process cleanup retires every alias and memory mapping');
 }
 console.log(JSON.stringify({passed:true,checks,originalWineNtAndWin32:true,realSharedThreadIdentity:true,perHandleAccess:true,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
