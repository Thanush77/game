'use strict';
// Execute the same original authored x64 module after
// unrelated address-space edits. No game bytes, native permissions or JIT setup.
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
 const B=0x140000000n,D=0x7000000000n,A=D+0x10000n,C=D+0x30000n,Z=D+0x50000n;
 let checks=0;const check=(ok,s)=>{checks++;if(!ok)throw Error(s);};
 const word=n=>{const b=new Uint8Array(4);new DataView(b.buffer).setUint32(0,n,true);return b;};
 const read=(m,a)=>new DataView(m.read(a,4).buffer).getUint32(0,true);
 const state=(m,ip=B)=>{const r=Array(16).fill(0n);r[3]=A;r[1]=C;r[2]=Z;m.setState({rip:ip,registers:r});};
 const code=Uint8Array.from([0x8b,0x03,0x03,0x01,0x89,0x02,0x0f,0x05]);
 const fixture=async(bytes=code)=>{const m=new E.GuestMemory(64);m.map(B,4096,5,bytes);
  m.map(A,4096,3,word(10));m.map(C,4096,3,word(32));m.map(Z,4096,3);
  return {m,r:await E.compile(m,B,bytes)};};
 const f=await fixture();state(f.m);
 check(f.r.run(10)===E.STATUS.HOST_CALL&&read(f.m,Z)===42,'Initial original x64 result');
 f.m.map(B-8192n,4096,3,[99]);state(f.m);
 check(f.r.run(10)===E.STATUS.INVALIDATED&&f.m.state().retired===0,'Old entry still rejects a changed generation');
 const before=f.m.saveContext();check(f.r.revalidateMappings(),'Unrelated map can retain the actual compiled module');
 const after=f.m.saveContext();check(Buffer.from(before.core).equals(Buffer.from(after.core))&&Buffer.from(before.xmm).equals(Buffer.from(after.xmm)),'Revalidation publishes no architectural state');
 check(f.r.run(10)===E.STATUS.HOST_CALL&&f.m.state().registers[0]===42n&&read(f.m,Z)===42,'Reused original code uses the current sorted memory table');
 check(!f.r.revalidateMappings(),'An unchanged generation needs no refresh');
 for(let i=0;i<40;i++){
  const address=B+BigInt(i+1)*8192n;f.m.map(address,4096,3,[i]);state(f.m);
  check(f.r.run(10)===E.STATUS.INVALIDATED&&f.r.revalidateMappings(),'Each independent mapping refresh remains explicit');
  check(f.r.run(10)===E.STATUS.HOST_CALL&&read(f.m,Z)===42,'All guest arithmetic and stores still execute after refresh');
  f.m.unmap(address);state(f.m);check(f.r.revalidateMappings()&&f.r.run(10)===E.STATUS.HOST_CALL,'Unmap also refreshes without losing code');
 }
 state(f.m);f.m.protectRange(Z,4096,1);check(f.r.revalidateMappings(),'Operand permission edit retains instruction bytes');
 check(f.r.run(10)===E.STATUS.MEMORY_FAULT&&f.m.state().retired===2&&f.m.state().rip===B+4n&&f.m.state().faultAddress===Z,'Warm operand caches cannot bypass revoked write access');
 const g=await fixture(Uint8Array.from([0x8b,0x03,0x03,0x01,0x0f,0x05]));g.m.unmap(Z);state(g.m);
 check(g.r.revalidateMappings()&&g.r.run(10)===E.STATUS.HOST_CALL,'Warm the final operand mapping');
 g.m.unmap(C);state(g.m);check(g.r.revalidateMappings(),'Unrelated operand deletion does not discard code');
 check(g.r.run(10)===E.STATUS.MEMORY_FAULT&&g.m.state().retired===1&&g.m.state().faultAddress===C,'Deleted last table row cannot survive through cached resolve indices');
 g.m.map(D,4096,3,word(1000));g.m.map(C,4096,3,word(7));state(g.m);check(g.r.revalidateMappings(),'Reused guest operand VA resolves the new backing');
 check(g.r.run(10)===E.STATUS.HOST_CALL&&g.m.state().registers[0]===17n,'Remapped operand reads new bytes rather than its retired location');
 const h=await fixture();h.m.protectRange(B,4096,1);state(h.m);
 check(!h.r.revalidateMappings()&&h.r.run(1)===E.STATUS.INVALIDATED,'Instruction execute permission cannot be refreshed away');
 h.m.protectRange(B,4096,5);h.m.writeLoader(B+1n,[0x01]);state(h.m);
 check(!h.r.revalidateMappings()&&h.r.run(1)===E.STATUS.INVALIDATED,'Changed instruction bytes reject source reuse');
 const q=await fixture();q.m.unmap(B);q.m.map(B-16384n,4096,3,code);q.m.map(B,4096,5,code);state(q.m);
 check(!q.r.revalidateMappings()&&q.r.run(1)===E.STATUS.INVALIDATED,'Identical code at a different backing cannot use old fixed validation addresses');
 const p=await fixture();p.m.unmapRange(B+2n,1);state(p.m);
 check(!p.r.revalidateMappings()&&p.r.run(1)===E.STATUS.INVALIDATED,'Instruction-hole preflight returns invalidation without reading through it');
 const interior=await fixture();interior.m.protectRange(B+2n,1,1);state(interior.m);
 check(!interior.r.revalidateMappings()&&interior.r.run(1)===E.STATUS.INVALIDATED,'Contiguous source endpoints cannot authorize a non-executable interior');
 const pending=await fixture();pending.m.map(B-8192n,4096,3);state(pending.m);pending.m.hostPending={};
 let blocked=false;try{pending.r.revalidateMappings();}catch(e){blocked=/waiting for a host reply/.test(e.message);}
 check(blocked,'Pending native writeback prevents mapping adoption');pending.m.hostPending=null;
 check(pending.r.run(1)===E.STATUS.INVALIDATED&&pending.r.revalidateMappings(),'Rejected refresh leaves the old generation intact');
 const split=new E.GuestMemory(64),simple=Uint8Array.from([0xb8,42,0,0,0,0x0f,5]);
 split.map(B,3,5,simple.slice(0,3));split.map(B+3n,4,5,simple.slice(3));const sr=await E.compile(split,B,simple);
 split.map(A,4096,3);split.setState({rip:B});check(sr.revalidateMappings()&&sr.run(10)===E.STATUS.HOST_CALL&&split.state().registers[0]===42n,'Split instruction sources keep full byte and execute checks');
 split.protectRange(B+3n,1,1);split.setState({rip:B});check(!sr.revalidateMappings()&&sr.run(1)===E.STATUS.INVALIDATED,'An interior split source cannot lose execute access unnoticed');
 const gm=new E.GuestMemory(64),left=Uint8Array.from([0xb8,42,0,0,0]),right=Uint8Array.from([0x0f,5]);
 gm.map(B,4096,5,left);gm.map(B+8192n,4096,5,right);const gr=await E.compileGraph(gm,[{base:B,bytes:left},{base:B+8192n,bytes:right}]);
 gm.map(A,4096,3);gm.setState({rip:B});check(gr.revalidateMappings()&&gr.run(1)===E.STATUS.DISPATCH&&gm.state().registers[0]===42n,'Linked graph refresh keeps actual islands and dispatch');
 gm.protectRange(B+8192n,4096,1);gm.setState({rip:B});check(!gr.revalidateMappings()&&gr.run(1)===E.STATUS.INVALIDATED,'Non-current graph island permission remains checked');
 const grow=await fixture();grow.m.memory.grow(0);grow.m.map(Z+0x100000n,512*1024,3);state(grow.m);
 check(grow.r.revalidateMappings()&&grow.r.run(10)===E.STATUS.HOST_CALL,'Imported memory growth reuses the same memory object safely');
 const retired=await fixture();for(const m of [...retired.m.mappings])retired.m.unmap(m.base);retired.m.releaseBacking();retired.m.map(B,4096,5,code);state(retired.m);
 check(!retired.r.revalidateMappings()&&retired.r.run(1)===E.STATUS.INVALIDATED,'A replacement address space never reuses a module importing retired backing');
 console.log(JSON.stringify({passed:true,checks,actualX64Execution:true,phoneMeasured:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
