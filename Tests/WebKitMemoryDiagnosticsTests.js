// Diagnostic ownership must not retain guest backing or change VM results.
'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
      W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
      P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js');
(async()=>{
 let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
 const observed=[],d=new E.MemoryDiagnostics({maximumEvents:8,onEvent:event=>{observed.push({...event});event.owner='changed';}}),
       m=new E.GuestMemory(128,{diagnostics:d,owner:'2002:fixture.exe'}),base=0x140000000n;
 check(d.snapshot().backings[0].bytes===131072,'Creation records only actual backing, not the maximum');
 m.map(base,256*1024,3,[42]);
 let s=d.snapshot(),grow=s.events.filter(e=>e.kind.startsWith('grow-'));
 check(grow.length===2&&grow[0].kind==='grow-begin'&&grow[1].kind==='grow-end'&&
       grow[0].oldBytes===131072&&grow[0].targetBytes===327680&&grow[1].newBytes===327680&&
       grow[1].beginSequence===grow[0].sequence&&grow[1].durationMs>=0,'Growth has paired before/after sizes and duration');
 check(s.events.every(e=>e.owner==='2002:fixture.exe'),'Observers cannot mutate the stored events');
 check(m.read(base,3).join(',')==='42,0,0','Telemetry preserves supplied bytes and zero initialization');
 m.unmap(base);check(m.usage().allocatedWasmBytes===327680&&d.snapshot().ownedBackingBytes===327680,
       'Unmapping is not reported as shrinking or reclaiming backing');
 const old=m.memory; m.releaseBacking();s=d.snapshot();
 check(s.backings.length===2&&s.backings[0].owned===false&&s.backings[1].owned===true&&
       s.ownedBackingBytes===131072&&s.backings[0].reachable===true,'Replacement records retired memory still held by the test');
 check(old.buffer.byteLength===327680&&s.physicalReclamationProven===false&&s.processFootprintBytes===null,
       'Ownership retirement never claims resident-memory reclamation');
 for(let i=0;i<12;i++)m.releaseBacking();s=d.snapshot();
 check(s.events.length===8&&s.droppedEvents>0&&s.events.every((e,i,a)=>!i||e.sequence>a[i-1].sequence),
       'Long diagnostics retain a bounded ordered event window');
 const bounded=new E.MemoryDiagnostics({maximumBackings:1}),small=new E.GuestMemory(2,{diagnostics:bounded});
 small.releaseBacking();check(bounded.snapshot().backings.length===1&&!bounded.snapshot().ownershipComplete,
       'Dropped lifetime records are explicit rather than silently complete');
 const throwing=new E.MemoryDiagnostics({onEvent:()=>{throw Error('Observer intentionally failed');}}),
       safe=new E.GuestMemory(8,{diagnostics:throwing});safe.map(base,256*1024,3,[7]);
 check(safe.read(base,2).join(',')==='7,0'&&throwing.snapshot().observerErrors===3,
       'A failed observer does not convert successful growth into a Windows error');
 const failedTrace=new E.MemoryDiagnostics(),failed=new E.GuestMemory(8,{diagnostics:failedTrace}),original=failed.memory.grow;
 failed.memory.grow=()=>{throw RangeError('Injected allocation failure');};
 let rejected=false;try{failed.map(base,256*1024,3,[11]);}catch(_){rejected=true;}
 failed.memory.grow=original;
 check(rejected&&failed.mappings.length===0&&failed.memory.buffer.byteLength===131072&&failedTrace.snapshot().growthFailures===1,
       'Actual growth failure preserves the uncommitted map and unchanged backing');
 check(failedTrace.snapshot().events.at(-1).kind==='grow-failed','Growth failure is distinguished from success');
 let reentrantMemory;const reentrant=new E.MemoryDiagnostics({onEvent:event=>{
   if(event.kind==='grow-begin')reentrantMemory.map(0x20000n,16,3,[99]);}});
 reentrantMemory=new E.GuestMemory(8,{diagnostics:reentrant});reentrantMemory.map(base,256*1024,3,[21]);
 check(reentrantMemory.mappings.length===1&&reentrantMemory.read(base,1)[0]===21&&reentrant.snapshot().observerErrors===1,
       'A reentrant diagnostic mutation cannot invalidate the preflighted allocation');
 const vm=new W.NTVirtualMemory(m),reserved=vm.allocate(0n,1048576n,0x2000,4),before=m.memory.buffer.byteLength;
 check(vm.reservedBytes===1048576&&m.memory.buffer.byteLength===before,'Reservation does not grow Wasm memory');
 // Exercise the actual inventory implementation with shared buffer/cache
 // aliases. This avoids mistaking alias entries for independent allocations.
 const bytes=new Uint8Array(128),region={wasmBytes:512},cache=new Map([['a',region],['b',region]]),
       owner=Object.assign(Object.create(P.WindowsProcess.prototype),{processId:2002n,main:'fixture.exe',state:'prepared',memory:m,vm,
           sources:new Map([['one',bytes]]),modules:new Map([['one',{image:{bytes:bytes.subarray(16,32)}}]]),
           procedureCache:cache,scheduler:{cache}}),inventory=owner.memoryInventory();
 check(inventory.uniqueImageSourceBuffers===1&&inventory.uniqueImageSourceBufferBytes===128&&inventory.sourceBytes===128&&inventory.imageBytes===16,
       'Buffer views count their single backing exactly once');
 check(inventory.cacheAliasEntries===2&&inventory.uniqueCachedRegions===1&&inventory.cachedWasmBytecodeBytes===512,
       'Shared scheduler/procedure caches and entry aliases do not multiply compiled regions');
 check(inventory.nativeCompiledCodeBytes===null&&inventory.processFootprintBytes===null&&inventory.reservedVirtualBytes===1048576,
       'Unknown native code/footprint remains unknown and reservations stay separate');
 check(JSON.parse(JSON.stringify(s)).processFootprintBytes===null,'Diagnostic reports are JSON-safe');
 console.log(JSON.stringify({passed:true,checks,physicalIPhoneTested:false,gtaTested:false,processFootprintMeasured:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
