/* Independent native CPL3 POPFQ/POPF flags, stack widths and atomic failures. */
(function(root,factory){const node=typeof module==='object'&&module.exports,
 api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm);
 if(node){module.exports=api;if(require.main===module)api.run(async()=>new Uint8Array(require('fs').readFileSync(process.argv[2])))
  .then(value=>console.log(JSON.stringify(value))).catch(error=>{console.error(error.stack);process.exitCode=1;});}
 else root.PCWebKitPopFlagsTests=api;
})(globalThis,function(E){'use strict';
const CODE=0x1000n,STACK=0x4003n,NEXT=0x8000n,hex=bytes=>Array.from(bytes,byte=>byte.toString(16).padStart(2,'0')).join(''),
 imageBytes=(image,size)=>Uint8Array.from({length:size},(_,index)=>Number((image>>BigInt(index*8))&255n));
async function run(resource){
 const started=performance.now(),ref=JSON.parse(new TextDecoder().decode(await resource('pop-flags-reference.json')));
 let checks=0,executed=0,graphExecuted=0,atomicFaults=0;
 const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  initial=(flags,stack=STACK)=>{
   const registers=Array.from({length:16},(_,i)=>0x123456789abc0000n+BigInt(i));registers[4]=stack;
   return {rip:CODE,registers,flags,mxcsr:0x9fb2,xmm:Uint8Array.from({length:256},(_,i)=>(i*13+71)&255),
    x87:new Uint8Array(E.ABI.x87Bytes).fill(0x39),fsBase:0x66000000n,gsBase:0x67000000n};
  },unrelated=(after,before,delta=0)=>after.registers.every((value,i)=>value===before.registers[i]+(i===4?BigInt(delta):0n))&&
   after.mxcsr===before.mxcsr&&hex(after.xmm)===hex(before.xmm)&&hex(after.x87)===hex(before.x87)&&
   after.fsBase===before.fsBase&&after.gsBase===before.gsBase&&after.segments.every((value,i)=>value===before.segments[i]),
  atomic=(status,expected,after,before,label)=>{
   check(status===expected&&after.retired===0&&after.rip===before.rip,label+' stops without retirement or RIP advance');
   check(after.flags===before.flags&&unrelated(after,before),label+' leaves flags, RSP and every unrelated architectural field unchanged');
   atomicFaults++;
  };
 check(ref.architecture==='x86_64'&&ref.reference==='native CPL3 POPFQ and POPF'&&ref.caseCount===256&&ref.cases.length===256,
  'Complete independent native CPL3 flag-pop reference');
 check(ref.rexOperandStackDelta===8,'Native66+REX.W POPF consumes a qword');
 const forms=[{name:'popfq',width:64,encoding:[0x9d]},
  {name:'rex-popfq',width:64,encoding:[0x48,0x9d]},
  {name:'rex-overrides-66',width:64,encoding:[0x66,0x48,0x9d]},
  {name:'popf16',width:16,encoding:[0x66,0x9d]}];
 for(const form of forms)for(const split of [false,true]){
  const m=new E.GuestMemory(),size=form.width/8;m.map(CODE,4096,E.READ|E.EXEC,form.encoding);
  m.map(STACK,split?size/2:size,E.READ);if(split)m.map(STACK+BigInt(size/2),size/2,E.READ);
  const region=await E.compile(m,CODE,form.encoding);
  for(const [index,c] of ref.cases.entries())if(c.width===form.width){
   const image=imageBytes(BigInt('0x'+c.image),size);m.writeLoader(STACK,image);m.setState(initial(c.beforeFlags));
   const before=m.state(),status=region.run(1),after=m.state(),label=form.name+'/'+split+'/'+index;
   check([E.STATUS.DISPATCH,E.STATUS.BUDGET].includes(status)&&after.retired===1&&after.rip===CODE+BigInt(form.encoding.length),
    'Exactly one flag-pop retires '+label);
   check(after.flags===c.afterFlags,'All restored, fixed and preserved flags match native Intel '+label+
    ': got '+after.flags.toString(16)+' expected '+c.afterFlags.toString(16));
   check(unrelated(after,before,c.stackDelta),'Only RSP changes among integer/vector/control state '+label);
   check(hex(m.read(STACK,size))===hex(image),'Read-only stack image remains unchanged '+label);executed++;
  }
 }
 for(const width of [16,64])for(const fault of ['missing','short','denied','split-denied','lock']){
  const size=width/8,encoding=[...(fault==='lock'?[0xf0]:[]),...(width===16?[0x66]:[]),0x9d],m=new E.GuestMemory();
  m.map(CODE,4096,E.READ|E.EXEC,encoding);
  if(fault!=='missing')m.map(STACK,fault==='short'?size-1:fault==='split-denied'?size/2:size,fault==='denied'?E.WRITE:E.READ,
   imageBytes(0x246n,fault==='short'?size-1:fault==='split-denied'?size/2:size));
  if(fault==='split-denied')m.map(STACK+BigInt(size/2),size/2,E.WRITE);
  m.setState(initial(0x200ed7));const before=m.state(),region=await E.compile(m,CODE,encoding),status=region.run(1),after=m.state();
  atomic(status,fault==='lock'?E.STATUS.UNSUPPORTED:E.STATUS.MEMORY_FAULT,after,before,width+'/'+fault);
  if(fault!=='lock')check(after.faultAccess===E.READ&&after.faultAddress===STACK+BigInt(fault==='short'?size-1:fault==='split-denied'?size/2:0),
   'Stack fault reports the first unavailable byte '+width+'/'+fault);
 }
 // TF, NT and (in qword form) AC require execution semantics that the bounded
 // executor does not claim. Do not enable these dangerous host flags natively.
 for(const width of [16,64])for(const bit of [0x100,0x4000,...(width===64?[0x40000]:[])]){
  const m=new E.GuestMemory(),encoding=[...(width===16?[0x66]:[]),0x9d],image=imageBytes(BigInt(0x246|bit),width/8);
  m.map(CODE,4096,E.READ|E.EXEC,encoding);m.map(STACK,image.length,E.READ,image);m.setState(initial(0x200ad7));
  const before=m.state(),region=await E.compile(m,CODE,encoding);
  atomic(region.run(1),E.STATUS.UNSUPPORTED,m.state(),before,'Unsupported flag setting '+width+'/'+bit.toString(16));
  check(hex(m.read(STACK,image.length))===hex(image),'Unsupported flag setting preserves the complete stack image');
 }
 for(const bit of [0x100,0x4000,0x40000]){
  const m=new E.GuestMemory();m.map(CODE,4096,E.READ|E.EXEC,[0x9d]);m.map(STACK,8,E.READ,imageBytes(0x246n,8));
  m.setState(initial(0x202|bit));const before=m.state(),region=await E.compile(m,CODE,[0x9d]);
  atomic(region.run(1),E.STATUS.UNSUPPORTED,m.state(),before,'Preexisting unsupported execution flag '+bit.toString(16));
 }
 // Budget zero must not read the absent stack or apply a flag/stack update.
 for(const width of [16,64]){
  const m=new E.GuestMemory(),encoding=[...(width===16?[0x66]:[]),0x9d];m.map(CODE,4096,E.READ|E.EXEC,encoding);
  m.setState(initial(0x200ad7));const before=m.state(),region=await E.compile(m,CODE,encoding);
  atomic(region.run(0),E.STATUS.BUDGET,m.state(),before,'Zero budget '+width);
 }
 // These virtual preexisting flags cannot be installed in a native CPL3 host.
 // Check their explicit preservation/clearing contract separately from oracle
 // cases rather than weakening the native reference's independently read flags.
 for(const width of [16,64]){
  const m=new E.GuestMemory(),encoding=[...(width===16?[0x66]:[]),0x9d],flags=0x3b0ed7,
   image=0x1b3000n|0x246n,mask=width===16?0xcd5:0x200cd5;
  m.map(CODE,4096,E.READ|E.EXEC,encoding);m.map(STACK,width/8,E.READ,imageBytes(image,width/8));m.setState(initial(flags));
  const before=m.state(),region=await E.compile(m,CODE,encoding),status=region.run(1),after=m.state(),
   expected=((flags&~(mask|0x10000))|(Number(image)&mask)|2)>>>0;
  check(status===E.STATUS.DISPATCH&&after.retired===1&&after.flags===expected&&unrelated(after,before,width/8),
   'RF clears while preexisting VM/VIF/VIP, IF and IOPL remain intact '+width);
 }
 // POPF may read its own executable bytes; it does not write code or the
 // stack. A later real code edit still invalidates the translated instruction.
 {const m=new E.GuestMemory(),image=imageBytes(0x29dn,8);m.map(CODE,4096,E.READ|E.WRITE|E.EXEC,image);
  m.setState(initial(0x202,CODE));const before=m.state(),region=await E.compile(m,CODE,[0x9d]);
  check(region.run(1)===E.STATUS.DISPATCH&&m.state().flags===0x297&&unrelated(m.state(),before,8)&&
   hex(m.read(CODE,8))===hex(image),'An instruction-overlapping stack image is copied without code mutation or false invalidation');
  m.writeLoader(CODE,[0x90]);m.setState(initial(0x202,CODE));const edited=m.state();
  atomic(region.run(1),E.STATUS.INVALIDATED,m.state(),edited,'Actual self-modification after overlapping stack read');
 }
 // A linked conditional branch must observe the newly popped ZF. Both the
 // taken and fall-through paths preserve the original native flags snapshot.
 for(const width of [16,64]){
  const pop=width===16?[0x66,0x9d]:[0x9d],first=Uint8Array.from([...pop,15,0x84,0,0,0,0]),second=Uint8Array.from([0x90]),
   m=new E.GuestMemory(),size=width/8;new DataView(first.buffer).setInt32(pop.length+2,Number(NEXT-(CODE+BigInt(first.length))),true);
  m.map(CODE,4096,E.READ|E.EXEC,first);m.map(NEXT,4096,E.READ|E.EXEC,second);m.map(STACK,size,E.READ);
  const graph=await E.compileGraph(m,[{base:CODE,bytes:first},{base:NEXT,bytes:second}]);
  check(graph.linkedGraph&&graph.sourceRanges().length===2,'Graph retains the exact POPF and conditional branch sources '+width);
  for(const [index,c] of ref.cases.entries())if(c.width===width){
   m.writeLoader(STACK,imageBytes(BigInt('0x'+c.image),size));m.setState(initial(c.beforeFlags));const before=m.state(),
    status=graph.run(2),after=m.state(),target=c.afterFlags&0x40?NEXT:CODE+BigInt(first.length);
   check([E.STATUS.DISPATCH,E.STATUS.BUDGET].includes(status)&&after.retired===2&&after.rip===target,
    'A linked conditional branch consumes popped ZF exactly '+index);
   check(after.flags===c.afterFlags&&unrelated(after,before,size),'Linked POPF preserves exact native flags and unrelated state '+index);graphExecuted++;
  }
 }
 return {passed:true,checks,nativeReferenceCases:ref.caseCount,executed,graphExecuted,atomicFaults,forms:forms.length,
  userModePrivilegeFlags:true,readOnlyUnalignedStack:true,exactOperandWidths:true,unsupportedTrapFlags:true,
  elapsedMs:performance.now()-started,physicalIPhoneTested:false,gameplayQualified:false};
}return {run};});
