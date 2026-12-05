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
   s=new T.WindowsScheduler(p,{maximumThreads:2}),out=0x7300b000n,code=0x79000000n,blocked=0x76000000n,
   nt=(fn,args)=>p.procedure(p.resolve('ntdll.dll',fn),args),word=a=>new DataView(m.read(a,8).buffer).getBigUint64(0,true),
   create=()=>nt('NtCreateThreadEx',[out,0x1fffffn,0n,(1n<<64n)-1n,code,0n,1n,0n,0n,0n,0n]);
  p.scheduler=s;s.running=true;s.current={kind:'thread',id:p.threadId,access:0x1fffff,state:'ready',teb:0x72000000n};
  s.threads.push(s.current);s.publishObject(s.current);m.map(code,4096,5,[0x31,0xc0,0xc3]);
  m.map(blocked,8192,3,new Uint8Array(8192).fill(0x59));m.writeLoader(out,W.wordBytes(0x1234n));
  const before=m.usage(),serial=s.nextHandle;
  check(await create()===BigInt(W.NT.NO_MEMORY),'Original NT create reports a real address collision');
  const f=s.creationFailures[0];
  check(f.reason==='mapping'&&f.threadCount===1&&f.base==='76000000'&&f.nearbyMappings.some(x=>x.base==='76000000'),'Failure identifies actual occupied address and thread count');
  check(word(out)===0x1234n&&s.nextHandle===serial&&s.threads.length===1&&m.usage().mappedBytes===before.mappedBytes&&m.read(blocked,8192).every(x=>x===0x59),'Failed creation publishes no handle, thread or partial mapping');
  m.unmapRange(blocked,8192);
  check(await create()===0n&&s.threads.length===2,'Removing the collision permits the same requested worker');
  const worker=s.threads[1],handle=word(out);m.writeLoader(out,W.wordBytes(0xabcdn));
  check(await create()===BigInt(W.NT.NO_MEMORY)&&await create()===BigInt(W.NT.NO_MEMORY),'Bounded thread count still returns a real resource failure');
  const limit=s.creationFailures[1];
  check(limit.reason==='thread-count'&&limit.count===2&&limit.maximumThreads===2&&limit.threadCount===2,'Thread-cap failure is distinguished and repeated observations coalesce');
  check(word(out)===0xabcdn&&s.objects.get(handle)===worker,'Failed retries preserve existing worker identity and caller output');
  s.running=false;p.state='failed';p.close();check(!m.usage().mappedBytes,'Original process teardown releases all diagnostic fixture mappings');
 }
 // An authored null write exercises exactly the ordinary CPU-fault route.
 // Observing the failure must neither suppress it nor change its guest state.
 {const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:names}).prepare(),m=p.memory,code=0x79000000n;
  m.map(code,4096,5,[0xc7,4,0x25,0,0,0,0,0,0,0,0]);p.scheduler=new T.WindowsScheduler(p);p.state='running';
  let error;try{await p.scheduler.run(code,[]);}catch(e){error=e;}
  const d=error?.schedulerState,state=m.state();
  check(String(error).includes('CPU stop 4')&&state.rip===code&&state.faultAddress===0n&&state.faultAccess===E.WRITE,'Actual fatal CPU memory fault remains unchanged');
  check(d?.reason==='execution failure'&&d.threads.length===1&&d.threads[0].rip===code.toString(16)&&d.threads[0].teb==='72000000','Fatal failure now carries current thread identity and exact PC');
  check(!p.busy&&!p.scheduler.running&&p.scheduler.current===null,'Fatal observation releases scheduler execution ownership');
  p.state='failed';p.close();check(!m.usage().mappedBytes,'Fatal-path observation does not keep mappings alive');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,faultSuppressed:false,resourceLimitsChanged:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
