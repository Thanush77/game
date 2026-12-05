/* Virtual timestamp instruction: exact bits, live clock reads, compiled-code
 * lifetime and original Windows feature reporting. This is not a benchmark. */
'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js');
(async()=>{
 let checks=0,executed=0,clockReads=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  CODE=0x1000n,NEXT=0x4000n,encoding=[15,0x31],same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]),
  initial=()=>({rip:CODE,registers:Array.from({length:16},(_,i)=>0xfedcba9876540000n+BigInt(i)),flags:0x200ed7,
   mxcsr:0x9fb2,xmm:Uint8Array.from({length:256},(_,i)=>(i*17+39)&255),x87:new Uint8Array(E.ABI.x87Bytes).fill(0x59),
   fsBase:0x65000000n,gsBase:0x66000000n}),
  preserved=(a,b,changed=[0,2])=>a.registers.every((v,i)=>changed.includes(i)||v===b.registers[i])&&a.flags===b.flags&&
   a.mxcsr===b.mxcsr&&same(a.xmm,b.xmm)&&same(a.x87,b.x87)&&a.fsBase===b.fsBase&&a.gsBase===b.gsBase&&same(a.segments,b.segments),
  result=(s,value)=>s.registers[0]===(value&0xffffffffn)&&s.registers[2]===((value>>32n)&0xffffffffn),
  vectors=[0n,1n,0xfffffffen,0xffffffffn,0x100000000n,0x100000001n,0x1234567887654321n,
   0x7fffffffffffffffn,0x8000000000000000n,0xffffffff00000000n,0xfffffffffffffffen,0xffffffffffffffffn];
 // Override only this authored memory's clock. Every execution passes through
 // the actual Wasm import, with no global clock or compiler monkey-patching.
 {const m=new E.GuestMemory();m.map(CODE,4096,E.READ|E.EXEC,encoding);let ticks=0n,reads=0;
  const imported=m.timestampImport,descriptor=Object.getOwnPropertyDescriptor(m,'timestampImport');
  check(typeof imported==='function'&&!descriptor.enumerable&&!descriptor.writable&&!descriptor.configurable,
   'One immutable non-enumerable clock import belongs to the guest memory');
  m.readTimestamp=()=>{reads++;clockReads++;return ticks;};const region=await E.compile(m,CODE,encoding);
  check(reads===0,'Compiling RDTSC does not read or freeze the timestamp');
  for(const value of vectors){ticks=value;m.setState(initial());const before=m.state(),previous=reads,status=region.run(1),after=m.state();
   check(status===E.STATUS.DISPATCH&&after.retired===1&&after.rip===CODE+2n,'RDTSC retires exactly one two-byte instruction');
   check(reads===previous+1&&result(after,value),'One actual clock read splits into zero-extended EDX:EAX '+value.toString(16));
   check(preserved(after,before),'RDTSC preserves flags and all other architectural state');executed++;
  }
  m.setState(initial());const before=m.state(),readsBefore=reads;
  check(region.run(0)===E.STATUS.BUDGET&&reads===readsBefore,'Zero budget performs no clock read');
  check(m.state().retired===0&&m.state().rip===CODE&&preserved(m.state(),before,[]),'Zero budget preserves the complete guest state');
  // Import lookup must remain tied to the same memory even if its clock method
  // is replaced after compilation, rather than retaining an old sampled value.
  m.readTimestamp=()=>{reads++;clockReads++;return 0x89abcdef01234567n;};m.setState(initial());
  check(region.run(1)===E.STATUS.DISPATCH&&result(m.state(),0x89abcdef01234567n),'An existing region reads its memory clock at execution time');
  m.unmap(CODE);m.releaseBacking();m.map(CODE,4096,E.READ|E.EXEC,encoding);m.setState(initial());
  const retiredReads=reads,retiredState=m.state();
  check(region.run(1)===E.STATUS.INVALIDATED&&reads===retiredReads,'A retired backing invalidates its old region without reading the clock');
  check(m.state().retired===0&&m.state().rip===CODE&&preserved(m.state(),retiredState,[]),'Invalidation leaves the guest state intact');
  const fresh=await E.compile(m,CODE,encoding);
  check(fresh.run(1)===E.STATUS.DISPATCH&&result(m.state(),0x89abcdef01234567n),'Recompiling against the new backing binds a valid live clock import');
  check(m.timestampImport===imported,'The same import identity survives compilation and backing replacement');
 }
 // A real compiled loop reaches the same RDTSC instruction repeatedly. The
 // final value must come from the last iteration, including budgeted resumes.
 for(const sliced of [false,true]){
  const m=new E.GuestMemory(),loop=[15,0x31,0xff,0xc9,0x75,0xfa];let reads=0;
  m.map(CODE,4096,E.READ|E.EXEC,loop);m.readTimestamp=()=>{clockReads++;return 0xabcdef0000000000n+BigInt(++reads);};
  const region=await E.compile(m,CODE,loop),state=initial();state.registers[1]=5n;m.setState(state);
  let retired=0;if(sliced){for(let i=0;i<15;i++){region.run(1);retired+=m.state().retired;}}
  else{region.run(15);retired=m.state().retired;}
  check(reads===5&&retired===15&&m.state().rip===CODE+6n,'The compiled loop reads the timestamp once per actual iteration');
  check(result(m.state(),0xabcdef0000000005n)&&m.state().registers[1]===0n,'The loop publishes the fifth live clock result and exact loop count');
  check(m.state().mxcsr===state.mxcsr&&same(m.state().xmm,state.xmm)&&same(m.state().x87,state.x87),
   'Loop execution preserves vector and floating-point control state');executed+=5;
 }
 // Separate memories must retain separate clocks despite sharing imported
 // function indices and using the same guest addresses and code bytes.
 {const a=new E.GuestMemory(),b=new E.GuestMemory();let left=0,right=0;
  for(const m of [a,b])m.map(CODE,4096,E.READ|E.EXEC,encoding);
  a.readTimestamp=()=>{clockReads++;left++;return 7n;};b.readTimestamp=()=>{clockReads++;right++;return 0x100000009n;};
  check(a.timestampImport!==b.timestampImport,'Independent address spaces own independent import closures');
  const ra=await E.compile(a,CODE,encoding),rb=await E.compile(b,CODE,encoding);
  for(let i=0;i<4;i++){a.setState(initial());b.setState(initial());ra.run(1);rb.run(1);
   check(result(a.state(),7n)&&result(b.state(),0x100000009n)&&left===i+1&&right===i+1,'Timestamp imports remain bound to their owning guest memory');}
 }
 // A linked graph crosses islands and reads a fresh timestamp in each one.
 {const first=Uint8Array.from([15,0x31,0xe9,0,0,0,0]),second=Uint8Array.from(encoding),m=new E.GuestMemory();let reads=0;
  new DataView(first.buffer).setInt32(3,Number(NEXT-(CODE+7n)),true);
  m.map(CODE,4096,E.READ|E.EXEC,first);m.map(NEXT,4096,E.READ|E.EXEC,second);
  m.readTimestamp=()=>{clockReads++;return 0x1234567800000000n+BigInt(++reads);};
  const graph=await E.compileGraph(m,[{base:CODE,bytes:first},{base:NEXT,bytes:second}]);
  check(graph.linkedGraph&&reads===0,'Linked graph compilation does not read the timestamp');
  for(let i=0;i<6;i++){m.setState(initial());const before=m.state(),previous=reads,status=graph.run(3),after=m.state();
   check([E.STATUS.DISPATCH,E.STATUS.BUDGET].includes(status)&&after.retired===3&&after.rip===NEXT+2n,'Linked RDTSC/jump/RDTSC retires exactly three instructions');
   check(reads===previous+2&&result(after,0x1234567800000000n+BigInt(reads)),'Each linked timestamp instruction performs a fresh clock read');
   check(preserved(after,before),'Linked timestamp execution preserves every unrelated architectural field');executed+=2;
  }
  m.writeLoader(NEXT,[0x90]);m.setState(initial());const previous=reads,before=m.state();
  check(graph.run(3)===E.STATUS.INVALIDATED&&reads===previous&&preserved(m.state(),before,[]),'An edited graph is invalidated before any timestamp read');
 }
 // LOCK RDTSC is invalid. Neither zero budget nor invalid-prefix execution
 // may read the clock or publish a partial register update.
 {const m=new E.GuestMemory();let reads=0;m.map(CODE,4096,E.READ|E.EXEC,[0xf0,15,0x31]);
  m.readTimestamp=()=>{reads++;return 1n;};const region=await E.compile(m,CODE,[0xf0,15,0x31]);m.setState(initial());const before=m.state();
  check(region.run(1)===E.STATUS.UNSUPPORTED&&reads===0&&m.state().retired===0&&m.state().rip===CODE,
   'LOCK RDTSC stops before retirement or any timestamp read');
  check(preserved(m.state(),before,[]),'LOCK RDTSC preserves the complete guest architectural state');
 }
 // The production clock uses actual monotonic performance.now() in 100ns
 // units. Bracket each read, then wait real time; do not assert CPU speed.
 {const m=new E.GuestMemory(),frequency=m.cpuModel.timestampFrequencyHz,bracket=()=>{
   const low=BigInt(Math.floor(performance.now()*10000)),ticks=m.readTimestamp(),high=BigInt(Math.floor(performance.now()*10000));
   check(ticks>=low&&ticks<=high,'Default virtual timestamp falls inside the real monotonic 10MHz bracket');return ticks;};
  check(frequency===10000000&&m.cpuModel.simultaneousExecutors===1,'The model exposes virtual timestamp units and one executor');
  const first=bracket();await new Promise(resolve=>setTimeout(resolve,20));const second=bracket();
  check(second>first&&second-first>=10000n,'The production virtual timestamp advances after a real timed wait');
 }
 // Advertise only implemented timestamp instructions in both CPU profiles.
 for(const options of [{},{cpuVendor:'GenuineIntel',processorCount:6}]){
  const m=new E.GuestMemory(32,options),code=[15,0xa2];m.map(CODE,4096,E.READ|E.EXEC,code);const region=await E.compile(m,CODE,code),
   query=leaf=>{const state=initial();state.registers[0]=leaf;m.setState(state);check(region.run(1)===E.STATUS.DISPATCH,'Compiled CPUID returns normally');return m.state();};
  check((query(1n).registers[2]&16n)!==0n,'CPUID leaf1 EDX advertises implemented RDTSC');
  check((query(0x80000001n).registers[2]&(1n<<27n))===0n,'CPUID does not advertise unimplemented RDTSCP');
 }
 const fixture=process.argv[2]||'Reports/local/webkit-translator-20261013/gta-startup-v1/child-fixture-v1';
 for(const useWineGate of [false,true]){
  const libraries=['ntdll.dll','kernelbase.dll','kernel32.dll'],modules=libraries.map(name=>({name,
   bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
  modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(fixture,'child-main.exe')))});
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:libraries,useWineGate,cpuVendor:'GenuineIntel',processorCount:6}).prepare(),
   m=p.memory,out=0x7300d000n,call=(dll,name,args)=>p.procedure(p.resolve(dll,name),args);
  try{
   check(await call('ntdll.dll','NtQuerySystemInformation',[1n,out,12n,0n])===0n,'Original NT SystemProcessorInformation succeeds through each boundary');
   check((new DataView(m.read(out,12).buffer).getUint32(8,true)&2)!==0,'Original NT CPU feature mask includes KF_RDTSC');
   check(m.read(0x7ffe027cn,1)[0]===1,'KUSER_SHARED_DATA advertises PF_RDTSC_INSTRUCTION_AVAILABLE');
   check(await call('kernel32.dll','IsProcessorFeaturePresent',[8n])===1n,'Original Win32 IsProcessorFeaturePresent confirms implemented RDTSC');
   check(new DataView(m.read(0x7ffe0300n,8).buffer).getBigUint64(0,true)===10000000n&&m.cpuModel.timestampFrequencyHz===10000000,
    'Shared performance-counter frequency and virtual TSC units agree');
  }finally{if(!p.busy)p.close();}
  check(m.usage().mappedBytes===0,'Original Windows feature-query fixtures release all backing');
 }
 console.log(JSON.stringify({passed:true,checks,executed,clockReads,exactU64SplitVectors:vectors.length,originalNtRoutes:2,
  virtualTimestampFrequencyHz:10000000,simultaneousExecutors:1,clockSpeedQualified:false,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
