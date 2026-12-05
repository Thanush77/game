// Original x64 arithmetic across many consecutive hot phases, with exact
// counts and bounded admission. No game-specific branch or API shortcuts.
'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
const originalCompileGraph=E.compileGraph,weakGraphs=[];
E.compileGraph=async(...args)=>{const graph=await originalCompileGraph(...args);weakGraphs.push(new WeakRef(graph));return graph;};
let retainedRunner;
(async()=>{
 const results=[];let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
 for(const phases of [24,68,160]){
 const B=0x140000000n,S=0x7000000000n,END=0x7fff000000n,count=1500,m=new E.GuestMemory(),entry=[];
 const jump=(bytes,at,target,base)=>new DataView(bytes.buffer).setInt32(at,Number(target-(base+BigInt(at+4))),true);
 const zero=Uint8Array.from([0x31,0xc0,0xe9,0,0,0,0]);jump(zero,3,B+8192n,B);m.map(B,4096,7,zero);
 for(let i=0;i<phases;i++){
  const p=B+BigInt(i*3+1)*8192n,a=p+8192n,b=a+8192n,next=p+24576n;
  const setup=Uint8Array.from([0xb9,0,0,0,0,0xe9,0,0,0,0]);new DataView(setup.buffer).setUint32(1,count,true);jump(setup,6,a,p);
  const first=Uint8Array.from([0xff,0xc0,0xe9,0,0,0,0]);jump(first,3,b,a);
  const second=Uint8Array.from(i===phases-1?[0xff,0xc0,0xff,0xc9,0x0f,0x85,0,0,0,0,0xc3]:[0xff,0xc0,0xff,0xc9,0x0f,0x85,0,0,0,0,0xe9,0,0,0,0]);jump(second,6,a,b);if(i<phases-1)jump(second,11,next,b);
  for(const [address,bytes] of [[p,setup],[a,first],[b,second]])m.map(address,4096,7,bytes);entry.push(a,b);
 }
 m.map(S,4096,3);const word=new Uint8Array(8);new DataView(word.buffer).setBigUint64(0,END,true);m.writeLoader(S+2048n,word);const regs=Array(16).fill(0n);regs[4]=S+2048n;m.setState({rip:B,registers:regs});
 const runner=new W.RegionRunner(m,{returnAddress:END,budget:2000000,timeoutMs:60000,linkHotRegions:true}),r=await runner.run();
 check(r.value===BigInt(2*count*phases)&&r.retired===2+phases*(5*count+3),'Changing hot phases preserve independent arithmetic and exact instruction count');
 const covered=entry.filter(a=>runner.cache.get(String(a))?.linkedGraph).length;
 if(phases===24)check(runner.linkedGraphs>16&&covered===entry.length,'All later hot phases are promoted after the previous lifetime cap');
 else {check(runner.linkedGraphs===phases&&runner.liveLinkedGraphs.size<=64&&runner.linkedGraphShapes.length===runner.liveLinkedGraphs.size&&runner.linkedShapes.size===runner.liveLinkedGraphs.size,'Later phases continue optimizing with at most64 live graphs and bounded metadata');check(runner.retiredLinkedGraphs===phases-runner.liveLinkedGraphs.size,'Retirement count is exact');check(new Set([...runner.cache.values()].filter(r=>r.linkedGraph)).size<=64,'All aliases of retired graphs removed from cache');}
 check(runner.linkedGraphShapes.every(s=>s.sources.length<=32&&s.sources.reduce((n,r)=>n+r.bytes,0)<=8192),'Every graph retains its original per-graph memory bounds');
 retainedRunner=runner;results.push({phases,count,value:String(r.value),retired:r.retired,elapsedMs:r.elapsedMs,slices:r.slices,linkedGraphs:runner.linkedGraphs,hotEntriesCovered:covered,hotEntries:entry.length});
 }
 for(let i=0;i<12;i++){await new Promise(r=>setImmediate(r));global.gc();}
 const dead=weakGraphs.slice(0,24).filter(w=>w.deref()===undefined).length;
 check(dead===24,'Retired graph modules are no longer strongly reachable');
 check(retainedRunner.liveLinkedGraphs.size<=64&&retainedRunner.linkedGraphShapes.length===retainedRunner.liveLinkedGraphs.size,'Keep the latest64 live graphs and bounded metadata reachable during collection');
 const survivor=retainedRunner.liveLinkedGraphs.values().next().value,entries=survivor.entryPoints.filter(a=>retainedRunner.cache.get(String(a))===survivor);
 check(entries.length>0,'Surviving graph aliases remain usable');
 retainedRunner.memory.view.setBigUint64(E.ABI.rip,entries[0],true);
 check(survivor.run(0)===E.STATUS.BUDGET,'Surviving graph preserves zero-budget execution after old code collection');
 retainedRunner.memory.writeLoader(entries[0],[0x90]);
 const beforeLive=retainedRunner.liveLinkedGraphs.size,r=await retainedRunner.step(1);
 check(r.invalidations===1&&r.retired===0&&retainedRunner.liveLinkedGraphs.size===beforeLive-1,'Invalidated graph retires all pool ownership without executing stale bytes');
 check(![...retainedRunner.cache.values()].includes(survivor),'Every invalidated graph alias is removed');
 console.log(JSON.stringify({passed:true,checks,results,expiredFirstGraphs:dead,hostWeakCollectionOnly:true,physicalMemoryReclamationProven:false,gtaTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
