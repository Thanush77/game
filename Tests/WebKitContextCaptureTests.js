// Independent Intel instruction results and the unmodified Wine capture routine.
'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
(async()=>{
 const ref=JSON.parse(fs.readFileSync(process.argv[2])),B=0x1000n,D=0x180000000n,STACK=D+0x1000n;
 let checks=0;const failures=[],check=(v,m)=>{checks++;if(!v)failures.push(m);},same=(a,b)=>Array.from(a).join(',')===Array.from(b).join(','),
  regs=()=>Array.from({length:16},(_,i)=>0xabcdef1200000000n+BigInt(i)),
  xmm=Uint8Array.from({length:256},(_,i)=>(i*29+19)&255),selectors=[0x2b,0x33,0x2b,0x2b,0x53,0x2b],
  word=(n,size=8)=>{const b=new Uint8Array(size);for(let i=0;i<size;i++){b[i]=Number(BigInt(n)>>BigInt(i*8)&255n);}return b;},
  value=(m,a,n=8)=>{let v=0n;const b=m.read(a,n);for(let i=n-1;i>=0;i--)v=v*256n+BigInt(b[i]);return v;},
  setup=(code,permissions=5)=>{const m=new E.GuestMemory();m.map(B,4096,permissions,code);return m;},
  unchanged=(s,r)=>same(s.registers,r)&&same(s.xmm,xmm)&&s.flags===0xad7&&s.mxcsr===0x9fc5&&same(s.segments,selectors);
 check(ref.architecture==='x86_64'&&ref.flags.length===256&&ref.fxsave.length===8&&ref.popMemory.length===6,'Complete native context reference');
 // PUSHFQ and PUSHFW: the stack image and unmodified flags come from Intel.
 for(const narrow of [false,true]) {
  const code=narrow?[0x66,0x9c]:[0x9c],m=setup(code);m.map(STACK,4096,3);
  const compiled=await E.compile(m,B,code),r=regs(),n=narrow?2:8;r[4]=STACK+1024n;
  for(const f of ref.flags) {
   m.writeLoader(r[4]-8n,new Uint8Array(16).fill(0xa5));m.setState({rip:B,registers:r,flags:f.input,xmm});
   const result=compiled.run(1),s=m.state();
   check(result===E.STATUS.DISPATCH&&s.retired===1&&s.rip===B+BigInt(code.length),'Flag push retires exactly once');
   check(s.flags===f.after&&value(m,r[4]-BigInt(n),n)===(BigInt(f.image)&(narrow?65535n:0xffffffffffffffffn)),'Native pushed flag image and unchanged flags');
   check(s.registers[4]===r[4]-BigInt(n)&&s.registers.every((v,i)=>i===4||v===r[i])&&same(s.xmm,xmm),'Flag push changes only stack pointer and destination');
   check(m.read(r[4],8).every(b=>b===0xa5),'Flag push does not overwrite stack suffix');
  }
  m.setState({rip:B,registers:r,flags:0x30202});compiled.run(1);
  check(value(m,r[4]-BigInt(n),n)===0x202n&&m.state().flags===0x30202,'VM/RF are cleared only in saved image');
 }
 // Six explicit virtual selectors; they are distinct from FS/GS address bases.
 for(let selector=0;selector<6;selector++)for(const form of ['mem','reg16','reg32','reg64','high','fs','gs','rip']) {
  const field=selector<<3,code=form==='mem'?[0x8c,field]:form==='reg16'?[0x66,0x8c,0xc0|field]:
   form==='reg32'?[0x8c,0xc0|field]:form==='reg64'?[0x48,0x8c,0xc0|field]:
   form==='high'?[0x45,0x8c,0xc0|field]:form==='rip'?[0x8c,field|5,0xfa,0x5f,0,0]:
   [form==='fs'?0x64:0x65,0x8c,field],m=setup(code),target=form==='rip'?0x7000n:D+3n,r=regs(),
   virtual=[0x1203,0x2303,0x3403,0x4503,0x5603,0x6703],memory=['mem','fs','gs','rip'].includes(form);
  if(memory){m.map(target,8,3,new Uint8Array(8).fill(0xa5));r[0]=target-(form==='fs'||form==='gs'?0x100000000n:0n);}
  m.setState({rip:B,registers:r,flags:0xad7,xmm,segments:virtual,fsBase:0x100000000n,gsBase:0x100000000n});
  const status=(await E.compile(m,B,code)).run(1),s=m.state(),dest=form==='high'?8:0;
  check(status===E.STATUS.DISPATCH&&s.retired===1,'Selector read executes '+selector+'/'+form);
  check(memory?value(m,target,2)===BigInt(virtual[selector])&&m.read(target+2n,6).every(v=>v===0xa5):
   s.registers[dest]===(form==='reg16'?(r[dest]&~65535n)|BigInt(virtual[selector]):BigInt(virtual[selector])), 'Exact selector value and destination width');
  check(s.flags===0xad7&&same(s.xmm,xmm)&&same(s.segments,virtual)&&s.registers.every((v,i)=>!memory&&i===dest||v===r[i]),'Selector read preserves all other state');
 }
 // POP destination addressing uses the incremented RSP, measured on Intel.
 for(const f of ref.popMemory) {
  const code=[...(f.wide?[]:[0x66]),0x8f,0x44,0x24,f.displacement&255],m=setup(code),r=regs(),initial=new Uint8Array(96).fill(0xa5);
  initial.set(word(0xfedcba9876543210n),32);m.map(STACK,96,3,initial);r[4]=STACK+32n;
  m.setState({rip:B,registers:r,flags:0xad7,xmm});const status=(await E.compile(m,B,code)).run(1),s=m.state();
  check(status===E.STATUS.DISPATCH&&s.retired===1,'Native POP memory form completes');
  check(same(m.read(STACK,96),f.image)&&s.registers[4]===STACK+BigInt(f.stackOffset),'Exact native stack-relative POP image and postincrement');
  check(s.flags===0xad7&&same(s.xmm,xmm)&&s.registers.every((v,i)=>i===4||v===r[i]),'POP memory preserves unrelated CPU state');
 }
 for(const narrow of [false,true])for(const form of ['base','high','fs','gs','rip','rax','rsp']) {
  const prefix=narrow?[0x66]:[],code=[...(form==='fs'?[0x64]:form==='gs'?[0x65]:[]),...prefix,...(form==='high'?[0x41]:[]),0x8f,
   ...(['rax','rsp'].includes(form)?[form==='rax'?0xc0:0xc4]:form==='rip'?[5,(narrow?0xf9:0xfa),0x5f,0,0]:form==='high'?[0x45,0]:[0])],
   m=setup(code),r=regs(),target=form==='rip'?0x7000n:D,n=narrow?2:8,input=0xfedcba9876543210n;
  m.map(STACK,64,3);m.writeLoader(STACK,word(input));r[4]=STACK;r[form==='high'?13:0]=target-(['fs','gs'].includes(form)?0x100000000n:0n);
  if(!['rax','rsp'].includes(form))m.map(target,16,3,new Uint8Array(16).fill(0xa5));
  m.setState({rip:B,registers:r,flags:0xad7,xmm,fsBase:0x100000000n,gsBase:0x100000000n});
  const status=(await E.compile(m,B,code)).run(1),s=m.state(),popped=narrow?input&65535n:input;
  check(status===E.STATUS.DISPATCH&&s.retired===1,'POP destination '+narrow+'/'+form);
  check(form==='rsp'?s.registers[4]===(narrow?((STACK+2n)&~65535n)|popped:popped):s.registers[4]===STACK+BigInt(n),'POP stack update ordering');
  check(form==='rax'?s.registers[0]===(narrow?(r[0]&~65535n)|popped:popped):form==='rsp'||value(m,target,n)===popped,'POP exact destination value');
  check(s.flags===0xad7&&same(s.xmm,xmm),'POP preserves flags and vectors');
 }
 // FXSAVE compares architectural state. Empty x87 payload/reserved fields are
 // unspecified by Intel, so they are deliberately excluded from bit equality.
 for(const f of ref.fxsave)for(const form of ['base','high','stack','split','fs','rip']) {
  const target=form==='rip'?0x7000n:D,code=[...(form==='fs'?[0x64]:[]),...(f.wide||form==='high'?[0x40|(f.wide?8:0)|(form==='high'?1:0)]:[]),15,0xae,
   ...(form==='high'?[0x45,0]:form==='stack'?[0x44,0x24,0x40]:form==='rip'?[5,...word(target-B-BigInt(f.wide?8:7),4)]:[0])],m=setup(code),r=regs();
  if(form==='split'){m.map(target,197,3,new Uint8Array(197).fill(0xa5));m.map(target+197n,315,3,new Uint8Array(315).fill(0xa5));}
  else m.map(target,512,3,new Uint8Array(512).fill(0xa5));
  r[form==='high'?13:form==='stack'?4:0]=target-(form==='stack'?64n:form==='fs'?0x100000000n:0n);
  m.setState({rip:B,registers:r,flags:0xad7,xmm:Uint8Array.from(f.xmm),mxcsr:f.mxcsr,segments:selectors,fsBase:0x100000000n});
  const status=(await E.compile(m,B,code)).run(1),s=m.state(),image=m.read(target,512),defined=[0,1,2,3,4,6,7,...Array.from({length:24},(_,i)=>i+8),...Array.from({length:256},(_,i)=>i+160)];
  check(status===E.STATUS.DISPATCH&&s.retired===1,'FXSAVE completes '+f.wide+'/'+form);
  check(defined.every(i=>image[i]===f.image[i]),'FXSAVE defined reset-x87, MXCSR and sixteen XMM fields match native Intel');
  check(image.slice(416).every(v=>v===0xa5),'FXSAVE leaves reserved/software-owned tail intact');
  check(same(s.registers,r)&&same(s.xmm,f.xmm)&&s.flags===0xad7&&s.mxcsr===f.mxcsr&&same(s.segments,selectors),'FXSAVE has no CPU-state side effects');
 }
 // Faults, malformed encodings and instruction budgets must not publish a
 // partial stack update, selector, or 416-byte context image.
 for(const kind of ['push','pop','selector','fxsave'])for(const fault of ['missing','short','denied','split-denied','lock','repeat','invalid','truncated','budget','alignment']) {
  if(fault==='alignment'&&kind!=='fxsave')continue;
  let code=kind==='push'?[0x9c]:kind==='pop'?[0x8f,0]:kind==='selector'?[0x8c,0x08]:[15,0xae,0];
  if(fault==='lock'||fault==='repeat')code=[fault==='lock'?0xf0:0xf3,...code];
  if(fault==='invalid')code=kind==='selector'?[0x8c,0x30]:kind==='pop'?[0x8f,0x08]:kind==='fxsave'?[15,0xae,0xc0]:[0xf0,0x9c];
  if(fault==='truncated')code=kind==='push'?[0x66]:code.slice(0,-1);
  const m=setup(code),r=regs(),n=kind==='fxsave'?416:kind==='selector'?2:8;
  r[0]=D+(fault==='alignment'?1n:0n);r[4]=kind==='push'?D+8n:STACK;
  if(kind==='pop'){m.map(STACK,8,3,word(0x123456789abcdef0n));}
  if(fault!=='missing') {
   const size=fault==='short'?n-1:fault==='split-denied'?n-1:n+(fault==='alignment'?16:0);
   m.map(D,size,fault==='denied'?1:3,new Uint8Array(size).fill(0xa5));
   if(fault==='split-denied')m.map(D+BigInt(size),1,1,[0xa5]);
  }
  m.setState({rip:B,registers:r,xmm,flags:0xad7,mxcsr:0x9fc5,segments:selectors});
  const before=fault==='missing'?null:m.read(D,fault==='short'?n-1:n,0),status=(await E.compile(m,B,code)).run(fault==='budget'?0:1),s=m.state(),
   expected=fault==='budget'?E.STATUS.BUDGET:fault==='alignment'?E.STATUS.ALIGNMENT_FAULT:['lock','repeat','invalid','truncated'].includes(fault)?E.STATUS.UNSUPPORTED:E.STATUS.MEMORY_FAULT;
  check(status===expected&&!s.retired&&s.rip===B,'Exact context rejection '+kind+'/'+fault+' status='+status);
  check(unchanged(s,r),'Context fault preserves all CPU state '+kind+'/'+fault);
  if(before)check(same(m.read(D,before.length,0),before),'Context fault has no partial memory writes '+kind+'/'+fault);
 }
 // Unreadable POP source faults before a writable destination or RSP changes.
 for(const source of ['absent','short','denied']) {
  const code=[0x8f,0],m=setup(code),r=regs();m.map(D,8,3,new Uint8Array(8).fill(0xa5));r[0]=D;r[4]=STACK;
  if(source!=='absent')m.map(STACK,source==='short'?7:8,source==='denied'?2:3);
  m.setState({rip:B,registers:r,xmm,flags:0xad7,mxcsr:0x9fc5,segments:selectors});
  check((await E.compile(m,B,code)).run(1)===E.STATUS.MEMORY_FAULT&&unchanged(m.state(),r)&&m.read(D,8).every(v=>v===0xa5),'POP source failure is atomic '+source);
 }
 for(const [code,dest,rsp]of [[[0x9c],B,B+8n],[[0x8f,0],B,STACK],[[0x8c,0],B,STACK],[[15,0xae,0],B,STACK]]) {
  const m=setup(code,7),r=regs();m.map(STACK,8,3,word(0x123456789abcdef0n));r[0]=dest;r[4]=rsp;
  m.setState({rip:B,registers:r});const status=(await E.compile(m,B,code)).run(1);
  check(status===E.STATUS.INVALIDATED&&m.state().retired===1&&m.state().rip===B+BigInt(code.length),'Completed context store invalidates overwritten code');
 }
 // Serialized selectors belong to each CPU context, including thread swaps.
 {const m=new E.GuestMemory(),r=regs();m.setState({registers:r,segments:selectors});const first=m.saveContext();
  m.setState({segments:ref.segments});const second=m.saveContext();m.restoreContext(first);check(same(m.state().segments,selectors),'Private virtual selectors restore');
  m.restoreContext(second);check(same(m.state().segments,ref.segments),'Second context selectors restore without leakage');
  first.core[E.ABI.segments]^=255;check(same(m.state().segments,ref.segments),'Saved selector byte ownership is independent');
  for(const invalid of [[],[1,2,3,4,5,-1],[1,2,3,4,5,65536]]){let rejected=false;try{m.setState({segments:invalid});}catch(_){rejected=true;}check(rejected,'Invalid selector state rejected');}}
 // Execute the whole original routine against its actual Windows CONTEXT ABI.
 for(const useWineGate of [false,true]) {
  const names=['ntdll.dll','kernelbase.dll','kernel32.dll'],modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
  modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[3],'child-main.exe')))});
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:names,useWineGate}).prepare(),m=p.memory,out=0x79000000n,stack=0x7a000000n,end=0x71000ff0n,r=regs();
  m.map(out,4096,3,new Uint8Array(4096).fill(0xa5));m.map(stack,8192,3);r[4]=stack+8184n;r[1]=out;m.writeLoader(r[4],word(end));
  m.setState({rip:p.resolve('ntdll.dll','RtlCaptureContext'),registers:r,xmm,flags:0xad7,mxcsr:0x9fc5,segments:selectors});
  const result=await new W.RegionRunner(m,{returnAddress:end,wineGate:useWineGate?0x71000100n:null,service:g=>p.service(g),budget:1000}).run(),
   b=m.read(out,0x500),v=new DataView(b.buffer),offsets=[0x78,0x80,0x88,0x90,0x98,0xa0,0xa8,0xb0,0xb8,0xc0,0xc8,0xd0,0xd8,0xe0,0xe8,0xf0];
  check(result.returned&&m.state().rip===end,'Original RtlCaptureContext returns normally');
  check(v.getUint32(0x30,true)===0x10000f&&v.getUint32(0x34,true)===0x9fc5,'Original CONTEXT flags and MXCSR fields');
  check([1,3,0,4,5,2].every((s,i)=>v.getUint16(0x38+i*2,true)===selectors[s]),'Original CONTEXT selector ordering');
  check(v.getUint32(0x44,true)===0xad7&&v.getBigUint64(0xf8,true)===end,'Original CONTEXT EFlags and caller return address');
  check(offsets.every((o,i)=>v.getBigUint64(o,true)===r[i]+(i===4?8n:0n)),'Original CONTEXT all sixteen integer registers, including caller RSP');
  check(v.getUint16(0x100,true)===0x37f&&v.getUint32(0x118,true)===0x9fc5&&same(b.slice(0x1a0,0x2a0),xmm),'Original CONTEXT complete supported floating state');
  check(b.slice(0x100+464,0x300).every(v=>v===0xa5),'Original capture preserves software-owned FXSAVE tail');
  p.close();check(!m.usage().mappedBytes,'Original context fixture releases its mappings');
 }
 console.log(JSON.stringify({passed:!failures.length,checks,failures,nativeFlagCases:256,nativeFxsaveCases:8,nativePopMemoryCases:6,
  originalWineRoutines:2,virtualX87State:'reset; x87/MMX execution and FXRSTOR unsupported',gameplayQualified:false}));if(failures.length)process.exitCode=1;
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
