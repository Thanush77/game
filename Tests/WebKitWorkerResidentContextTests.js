// Actual authored AMD64 workers call the original Wine NT wrappers. Optional
// frozen scheduler input compares context bytes and copy counts before/after.
'use strict';
const fs=require('fs'),path=require('path'),Module=require('module'),
 E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
 P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js');
(async()=>{
 let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  fixture=process.argv[2]||'Reports/local/webkit-translator-20261013/gta-startup-v1/child-fixture-v1',
  baselinePath=process.argv[3],modules=['ntdll.dll','kernelbase.dll','kernel32.dll'].map(name=>({name,
   bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
 modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(fixture,'child-main.exe')))});
 const BASE=0x79000000n,WORK=BASE+4096n,OUT=0x7300b000n,
  comparable=context=>{const c=context.core.slice(),v=new DataView(c.buffer);v.setUint32(E.ABI.retired,0,true);
   return [...c,...context.xmm,...context.x87];};
 class Code {
  constructor(){this.bytes=[];}
  emit(...bytes){this.bytes.push(...bytes);return this;}
  mov(reg,value){return this.emit(reg>=8?0x49:0x48,0xb8+(reg&7),...W.wordBytes(value));}
  load(reg,address){this.mov(0,address);return this.emit(0x48,0x8b,reg<<3);}
  store(address,reg=0){this.mov(11,address);return this.emit(0x49,0x89,(reg<<3)|3);}
  loop(count){this.emit(0xb9,...W.wordBytes(BigInt(count)).slice(0,4),0x31,0xc0,
   0x83,0xc0,7,0xff,0xc9,0x75,0xf9);return this;}
  call(target,args){
   for(let i=4;i<args.length;i++)this.mov(0,args[i]).emit(0x48,0x89,0x44,0x24,32+(i-4)*8);
   [1,2,8,9].forEach((reg,i)=>this.mov(reg,args[i]||0n));
   return this.mov(0,target).emit(0xff,0xd0);
  }
 }
 async function execute(api,{workers=1,event=false,fault=false,iterations=4000,quantum=64,budget=1000000,retainedSlot=false,useWineGate=true}={}){
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:['ntdll.dll','kernelbase.dll','kernel32.dll'],useWineGate}).prepare(),
   m=p.memory,s=new api.WindowsScheduler(p,{maximumThreads:8,quantum,budget,timeoutMs:30000}),
   nt=name=>p.resolve('ntdll.dll',name),main=new Code().emit(0x48,0x81,0xec,0x88,0,0,0),
   worker=new Code().emit(0x53,0x48,0x83,0xec,0x20,0x48,0x89,0xcb),
   workerInstructions=3*iterations+2;
  p.scheduler=s;p.state='running';
  if(event)main.call(nt('NtCreateEvent'),[OUT+0x40n,0x1f0003n,0n,0n,0n]);
  for(let i=0;i<workers;i++)main.call(nt('NtCreateThreadEx'),[OUT+BigInt(i*8),0x1fffffn,0n,(1n<<64n)-1n,
   WORK,OUT+0x100n+BigInt(i*8),0n,0n,0n,0n,0n]);
  if(event){
   main.load(1,OUT+0x40n).mov(2,0n).mov(8,0n).mov(0,nt('NtWaitForSingleObject')).emit(0xff,0xd0);
   main.loop(17).store(OUT+0x60n);
  }
  for(let i=0;i<workers;i++)main.load(1,OUT+BigInt(i*8)).mov(2,0n).mov(8,0n)
   .mov(0,nt('NtWaitForSingleObject')).emit(0xff,0xd0);
  main.emit(0xb8,42,0,0,0,0x48,0x81,0xc4,0x88,0,0,0,0xc3);
  worker.loop(iterations).emit(0x48,0x89,0x03);
  if(event)worker.load(1,OUT+0x40n).mov(2,0n).mov(0,nt('NtSetEvent')).emit(0xff,0xd0).loop(iterations);
  if(fault)worker.emit(0xc7,4,0x25,0,0,0,0,0,0,0,0);
  worker.emit(0xb8,77,0,0,0,0x48,0x83,0xc4,0x20,0x5b,0xc3);
  m.map(BASE,4096,E.READ|E.EXEC,main.bytes);m.map(WORK,4096,E.READ|E.EXEC,worker.bytes);
  if(retainedSlot)s.threads.push({kind:'thread',id:99n,state:'exited',exitCode:0n,tasks:[]});
  let saves=0,restores=0,resumedWhileResident=0,unchangedWaitPolls=0,
   save=m.saveContext.bind(m),restore=m.restoreContext.bind(m),complete=s.completeWaits.bind(s);
  m.saveContext=()=>{saves++;return save();};m.restoreContext=c=>{restores++;return restore(c);};
  // Observe actual wait completion without changing selection or guest state.
  s.completeWaits=before=>{const count=s.threads.filter(t=>t.state==='waiting').length;
   const result=complete(before&&(()=>{resumedWhileResident++;before();}));
   if(count&&s.threads.filter(t=>t.state==='waiting').length===count)unchangedWaitPolls++;return result;};
  let result,error;const start=performance.now();
  try{result=await s.run(BASE,[]);}catch(e){error=e;}
  const elapsedMs=performance.now()-start,state=m.state(),contexts=s.threads.filter(t=>t.context).map(t=>({
   id:String(t.id),state:t.state,phase:t.phase,exitCode:String(t.exitCode),bytes:comparable(t.context)})),
   output=Array.from(m.read(OUT+0x100n,workers*8)),
   answer={result,error,elapsedMs,saves,restores,resumedWhileResident,unchangedWaitPolls,contexts,output,
    retired:s.retired,workerInstructions,faultState:{rip:state.rip.toString(16),address:state.faultAddress.toString(16),access:state.faultAccess},
    calls:s.calls.map(c=>({...c})),retainedContextQuanta:result?.retainedContextQuanta||0};
  check(!p.busy&&!s.running&&s.current===null,'Execution always releases scheduler ownership');
  if(fault){
   check(String(error).includes('CPU stop 4'),'Worker null store remains a CPU memory fault');
   const failed=error.schedulerState.threads.find(t=>t.rip===state.rip.toString(16));
   check(state.rip>=WORK&&state.rip<WORK+4096n&&state.faultAddress===0n&&state.faultAccess===E.WRITE,
    'Fault retains exact worker PC, access and destination');
   check(failed?.teb!=='72000000'&&failed?.phase==='entry'&&error.schedulerState.threads.some(t=>t.state==='waiting'),
    'Fault diagnostics identify worker while main remains parked');
   check(contexts.find(t=>t.id===failed.id).bytes.join(',')===comparable(m.saveContext()).join(','),
    'Faulting worker snapshot contains the actual live CPU');
  }else if(error){
   check(error.schedulerState?.reason==='instruction budget','Budget remains an independent fatal boundary');
   check(error.schedulerState.retired===budget&&error.schedulerState.threads.every(t=>t.rip!==null),
    'Budget materializes every resident context at its exact retirement count');
  }else{
   check(result.value===42n&&contexts.every(t=>t.state==='exited'),'Original NT creation/join completes all workers');
   check(result.threads.filter(t=>t.id!=='99'&&t.id!=='1002').every(t=>t.exitCode==='77'),
    'Each worker returns its own unmodified exit value');
   for(let i=0;i<workers;i++)check(new DataView(Uint8Array.from(output).buffer).getBigUint64(i*8,true)===BigInt(iterations*7),
    'Worker accumulator survives region boundaries and context switches');
   check(result.ntCalls.some(c=>c.number===4&&c.status===null),'Main actually blocks through original Wine NT wait');
   if(event){check(new DataView(m.read(OUT+0x60n,8).buffer).getBigUint64(0,true)===119n,
     'Resumed main executes its own arithmetic without inheriting worker registers');
    if(api===T)check(resumedWhileResident>0,'A real completed wait invokes the materialization boundary');}
  }
  p.state=error?'failed':'exited';p.close();check(!m.usage().mappedBytes,'Teardown releases all guest mappings');return answer;
 }
 const cases=[{workers:1,iterations:6000},{workers:1,event:true,iterations:2000},
  {workers:2,event:true,iterations:2000,quantum:16},{workers:1,retainedSlot:true,iterations:2000},
  {workers:1,fault:true,iterations:2000},{workers:1,iterations:10000,budget:6000}];
 let baseline=null;
 if(baselinePath){const filename=path.resolve('PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),loaded=new Module(filename,module);
  loaded.filename=filename;loaded.paths=module.paths;loaded._compile(fs.readFileSync(baselinePath,'utf8'),filename);baseline=loaded.exports;}
 const results=[];
 for(const useWineGate of [false,true])for(const options of cases){
  const current=await execute(T,{...options,useWineGate});
  if(options.iterations===6000)check(current.retainedContextQuanta>100&&current.unchangedWaitPolls>100,
   'A sole worker retains live CPU while its main thread stays asleep');
  if(baseline){const old=await execute(baseline,{...options,useWineGate});
   check(JSON.stringify(current.contexts)===JSON.stringify(old.contexts)&&current.retired===old.retired&&
    JSON.stringify(current.output)===JSON.stringify(old.output),'Frozen/current paths preserve exact final CPU, output and instruction retirement');
   check(JSON.stringify(current.calls)===JSON.stringify(old.calls),'Frozen/current paths preserve original NT service order and results');
   if(options.iterations===6000)check(current.saves<old.saves/4&&current.restores<old.restores/4,
    'Resident worker eliminates repeated save/restore operations');
   results.push({options:{...options,useWineGate},before:{saves:old.saves,restores:old.restores,elapsedMs:old.elapsedMs},
    after:{saves:current.saves,restores:current.restores,elapsedMs:current.elapsedMs},retired:current.retired});
  }
 }
 console.log(JSON.stringify({passed:true,checks,actualX64Execution:true,originalWineNtWrappers:true,
  benchmarkScope:'Node host only; context-copy reduction is deterministic, elapsed times include compilation',
  baseline:baselinePath||null,results,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
