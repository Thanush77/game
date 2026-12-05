'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
(async()=>{
 let checks=0;const check=(ok,m)=>{checks++;if(!ok)throw Error(m);},throws=f=>{try{f();return false;}catch(_){return true;}},C=W.TranslationCache;
 for(const options of [{maximumRegions:0},{maximumRegions:1.5},{maximumBytecodeBytes:0},{maximumAliases:0},{maximumRegions:65537}])
  check(throws(()=>new C(options)),'Invalid cache budget rejected');
 const prefetchMem=new E.GuestMemory(),base=0x140000000n,ret=0x7fff000000n,stack=0x7000000000n;
 prefetchMem.map(stack,4096,3);prefetchMem.writeLoader(stack+2048n,W.wordBytes(ret));
 const prefetchBytes=Uint8Array.from([0x0f,0x18,0x00,0xc3]);prefetchMem.map(base,4096,7,prefetchBytes);
 const prefetchRegs=Array(16).fill(0n);prefetchRegs[4]=stack+2048n;prefetchRegs[0]=0n;prefetchMem.setState({rip:base,registers:prefetchRegs,flags:0x202});
 const prefetchRunner=new W.RegionRunner(prefetchMem,{returnAddress:ret});
 const prefetchResult=await prefetchRunner.run();
 check(prefetchResult.value===0n&&prefetchResult.retired===2,'PREFETCHNTA [rax] is a legal no-op with no memory dereference');
 const a={wasmBytes:8},b={wasmBytes:9},c={wasmBytes:7},cache=new C({maximumRegions:2});
 cache.set('a',a).set('a2',a).set('b',b);
 check(cache instanceof Map&&cache.size===3&&cache.statistics().retainedRegions===2&&cache.statistics().wasmBytecodeBytes===17,'Bytecode counts unique owned regions instead of aliases');
 cache.set('c',c);check(!cache.has('a')&&!cache.has('a2')&&cache.has('b')&&cache.has('c')&&cache.statistics().evictedRegions===1,'Clock eviction retires every alias of the oldest region');
 cache.set('b',c);check(cache.statistics().retainedRegions===1&&cache.statistics().wasmBytecodeBytes===7,'Alias replacement retires a fully shadowed module');
 check(cache.delete('b')&&cache.hasRegion(c)&&!cache.delete('missing'),'Partial alias deletion preserves surviving owner');
 check(cache.delete('c')&&!cache.hasRegion(c)&&cache.statistics().wasmBytecodeBytes===0,'Last alias deletion releases the region owner');
 const byteLimited=new C({maximumBytecodeBytes:12});byteLimited.set('a',a).set('b',b);
 check(byteLimited.size===1&&byteLimited.get('b')===b&&byteLimited.statistics().wasmBytecodeBytes===9,'Independent bytecode budget evicts whole regions');
 byteLimited.set('b',{wasmBytes:13});check(!byteLimited.size&&byteLimited.statistics().oversizedAliases===1,'An oversized translation executes uncached instead of retaining a stale alias');
 const aliases=new C({maximumAliases:2});aliases.set('x',a).set('y',a).set('z',a);
 check(aliases.size===0&&!aliases.hasRegion(a),'Alias limit never leaves a partial evicted module');
 check(throws(()=>cache.set('bad',{wasmBytes:-1}))&&!cache.size,'Invalid size is rejected before mutation');
 cache.set('a',a);const epoch=cache.retirementEpoch;cache.clear();
 check(!cache.size&&!cache.hasRegion(a)&&cache.statistics().wasmBytecodeBytes===0&&cache.retirementEpoch>epoch,'Clear retires authoritative region ownership');
 // Actual x64 executes through identical cached/evicted paths. No mock CPU.
 const m=new E.GuestMemory(),BASE=0x140000000n,S=0x7000000000n,END=0x7fff000000n,small=new C({maximumRegions:1}),ordinary=new Map();
 m.map(S,4096,3);m.writeLoader(S+2048n,W.wordBytes(END));
 const ips=[];for(let i=0;i<6;i++){const ip=BASE+BigInt(i*8192),bytes=Uint8Array.from([0xb8,40+i,0,0,0,0xc3]);m.map(ip,4096,7,bytes);ips.push(ip);}
 const execute=async(ip,selected)=>{const registers=Array(16).fill(0n);registers[4]=S+2048n;m.setState({rip:ip,registers,flags:0x202});
  const runner=new W.RegionRunner(m,{returnAddress:END});runner.cache=selected;const result=await runner.run();return {value:result.value,retired:result.retired,compilations:runner.compilations};};
 let witness;
 for(const [i,ip]of ips.entries()){
  const baseline=await execute(ip,ordinary),actual=await execute(ip,small);
  check(actual.value===baseline.value&&actual.retired===baseline.retired&&actual.value===BigInt(40+i),'Evicted execution matches original x64 value and exact instruction count');
  check(small.statistics().retainedRegions===1&&small.size<=65536,'Actual module cache stays bounded');
  if(!i)witness=new WeakRef(small.get(String(ip)));
 }
 const replay=await execute(ips[0],small);check(replay.value===40n&&replay.compilations===1,'Cold code recompiles correctly after eviction');
 m.writeLoader(ips[0]+1n,[99]);const changed=await execute(ips[0],small);
 check(changed.value===99n,'Original-byte invalidation still recompiles modified executable bytes');
 m.protect(ips[0],E.READ);check(await execute(ips[0],small).then(()=>false,()=>true),'A cached entry never bypasses revoked execute permission');
 // Several hot phases exercise linked-graph owners under constant eviction.
 const phases=8,count=300,hm=new E.GuestMemory(),jump=(bytes,at,target,base)=>new DataView(bytes.buffer).setInt32(at,Number(target-(base+BigInt(at+4))),true);
 const zero=Uint8Array.from([0x31,0xc0,0xe9,0,0,0,0]);jump(zero,3,BASE+8192n,BASE);hm.map(BASE,4096,7,zero);
 for(let i=0;i<phases;i++){
  const p=BASE+BigInt(i*3+1)*8192n,left=p+8192n,right=left+8192n,next=p+24576n;
  const setup=Uint8Array.from([0xb9,0,0,0,0,0xe9,0,0,0,0]);new DataView(setup.buffer).setUint32(1,count,true);jump(setup,6,left,p);
  const first=Uint8Array.from([0xff,0xc0,0xe9,0,0,0,0]);jump(first,3,right,left);
  const second=Uint8Array.from(i===phases-1?[0xff,0xc0,0xff,0xc9,0x0f,0x85,0,0,0,0,0xc3]:[0xff,0xc0,0xff,0xc9,0x0f,0x85,0,0,0,0,0xe9,0,0,0,0]);jump(second,6,left,right);if(i<phases-1)jump(second,11,next,right);
  for(const [address,bytes]of [[p,setup],[left,first],[right,second]])hm.map(address,4096,7,bytes);
 }
 hm.map(S,4096,3);hm.writeLoader(S+2048n,W.wordBytes(END));const regs=Array(16).fill(0n);regs[4]=S+2048n;hm.setState({rip:BASE,registers:regs});
 const hot=new W.RegionRunner(hm,{returnAddress:END,linkHotRegions:true,budget:100000,timeoutMs:60000});hot.cache=new C({maximumRegions:2});const result=await hot.run();
 check(result.value===BigInt(2*count*phases)&&result.retired===2+phases*(5*count+3),'Hot graph eviction preserves independent arithmetic and every guest instruction');
 check(hot.cache.statistics().retainedRegions<=2&&hot.cache.statistics().evictedRegions>0,'Hot phases evict actual modules within budget');
 check([...hot.liveLinkedGraphs.values(),...hot.recentRegions.keys()].every(r=>hot.cache.hasRegion(r)),'Graph/neighborhood metadata holds no evicted module');
 hot.cache.clear();hot.retireEvictedMetadata();check(!hot.liveLinkedGraphs.size&&!hot.linkedShapes.size&&!hot.linkedGraphShapes.length&&!hot.recentRegions.size,'Clear also retires all graph pool references');
 for(let i=0;i<8;i++){await new Promise(r=>setImmediate(r));global.gc();}
 check(witness.deref()===undefined,'Evicted actual compiled region is no longer strongly reachable');
 console.log(JSON.stringify({passed:true,checks,actualX64Execution:true,gameplayQualified:false,physicalReclamationMeasured:false,cache:small.statistics(),hotCache:hot.cache.statistics()}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
