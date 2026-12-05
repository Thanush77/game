/* Exact legacy CVTPD2PS bits, sticky flags and instruction-atomic failures
 * against an independent native Intel oracle, including linked compilation. */
(function(root,factory){const node=typeof module==='object'&&module.exports,
 api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm);
 if(node){module.exports=api;if(require.main===module)api.run(async()=>new Uint8Array(require('fs').readFileSync(process.argv[2])))
  .then(result=>console.log(JSON.stringify(result))).catch(error=>{console.error(error.stack);process.exitCode=1;});}
 else root.PCWebKitPackedNarrowTests=api;
})(globalThis,function(E){'use strict';
const CODE=0x1000n,DATA=0x4000n,NEXT=0x8000n,bytes=text=>Uint8Array.from(text.match(/../g),part=>parseInt(part,16)),
 hex=value=>Array.from(value,byte=>byte.toString(16).padStart(2,'0')).join('');
async function run(resource){
 const started=performance.now(),ref=JSON.parse(new TextDecoder().decode(await resource('packed-narrow-reference.json')));
 let checks=0,executed=0,graphExecuted=0,atomicFaults=0;
 const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  unchanged=(after,before)=>after.flags===before.flags&&after.registers.every((value,index)=>value===before.registers[index])&&
   after.fsBase===before.fsBase&&after.gsBase===before.gsBase&&after.segments.every((value,index)=>value===before.segments[index])&&
   hex(after.x87)===hex(before.x87),
  initial=(mxcsr,input,src=1,address=DATA)=>{
   const registers=Array.from({length:16},(_,index)=>0x1234abcde0000000n+BigInt(index)),
    xmm=Uint8Array.from({length:256},(_,index)=>(index*19+43)&255),x87=new Uint8Array(E.ABI.x87Bytes).fill(0x5d);
   registers[0]=address;registers[9]=address;xmm.set(input,src*16);
   return {rip:CODE,registers,xmm,x87,flags:0xad7,mxcsr,fsBase:0x65000000n,gsBase:0x66000000n};
  },
  atomic=(status,expected,after,before,label)=>{
   check(status===expected&&after.retired===0&&after.rip===before.rip,label+' stops before retiring or advancing RIP');
   check(unchanged(after,before)&&hex(after.xmm)===hex(before.xmm)&&after.mxcsr===before.mxcsr,
    label+' preserves all integer, vector, x87, segment and MXCSR state');atomicFaults++;
  };
 check(ref.architecture==='x86_64'&&ref.reference==='native CVTPD2PS'&&ref.caseCount===2048&&ref.cases.length===2048,
  'Complete deterministic native Intel packed narrowing reference');
 check(ref.memoryProbe.alignedExit===0&&[107,111,207,211].includes(ref.memoryProbe.unalignedExit),
  'The independent native child probe confirms legacy 16-byte memory alignment');
 check(new Set(ref.cases.map(c=>(c.initialCSR>>>13)&3)).size===4&&
  new Set(ref.cases.map(c=>c.initialCSR&0x8040)).size===4,'The oracle spans all rounding, DAZ and FTZ modes');
 const forms=[
  {name:'register',dst:0,src:1,encoding:[0x66,15,0x5a,0xc1]},
  {name:'physical-alias',dst:0,src:0,encoding:[0x66,15,0x5a,0xc0]},
  {name:'rex-register',dst:15,src:8,encoding:[0x66,0x45,15,0x5a,0xf8]},
  {name:'rex-alias',dst:15,src:15,encoding:[0x66,0x45,15,0x5a,0xff]},
  {name:'rex-w-ignored',dst:15,src:8,encoding:[0x66,0x4d,15,0x5a,0xf8]},
  {name:'memory128',dst:0,src:1,memory:true,encoding:[0x66,15,0x5a,0]},
  {name:'rex-memory128',dst:15,src:1,memory:true,encoding:[0x66,0x45,15,0x5a,0x39]},
  {name:'split-memory128',dst:0,src:1,memory:true,split:true,encoding:[0x66,15,0x5a,0]},
  {name:'rip-memory128',dst:0,src:1,memory:true,encoding:[0x66,15,0x5a,5,0xf8,0x2f,0,0]}
 ];
 for(const form of forms){
  const m=new E.GuestMemory();m.map(CODE,4096,E.READ|E.EXEC,form.encoding);
  if(form.memory){m.map(DATA,form.split?8:16,E.READ);if(form.split)m.map(DATA+8n,8,E.READ);}
  const region=await E.compile(m,CODE,form.encoding);
  for(const [index,c] of ref.cases.entries()){
   const input=bytes(c.input);if(form.memory)m.writeLoader(DATA,input);m.setState(initial(c.initialCSR,input,form.src));
   const before=m.state(),expected=before.xmm.slice();expected.set(bytes(c.output),form.dst*16);
   const status=region.run(1),after=m.state(),label=form.name+'/'+index+'/'+c.tag;
   check([E.STATUS.DISPATCH,E.STATUS.BUDGET].includes(status)&&after.retired===1&&after.rip===CODE+BigInt(form.encoding.length),
    'One exact CVTPD2PS instruction retires '+label);
   check(hex(after.xmm)===hex(expected),'Native output bits and every other vector byte '+label+
    ': got '+hex(after.xmm.slice(form.dst*16,form.dst*16+16))+' expected '+c.output);
   check(after.mxcsr===c.csr,'Native rounding, DAZ/FTZ and sticky MXCSR '+label+
    ': got '+after.mxcsr.toString(16)+' expected '+c.csr.toString(16));
   check(unchanged(after,before),'Integer, flags, segment and x87 state preserved '+label);
   if(form.memory)check(hex(m.read(DATA,16))===c.input,'The complete source memory remains unchanged '+label);
   executed++;
  }
 }
 // Missing/short/denied and unaligned operands must not publish a partial first
 // lane. Exact 16-byte reads also work across distinct readable mappings.
 for(const fault of ['missing','short','denied','split-denied','alignment','lock','repeated-prefix']){
  const encoding=[...(fault==='lock'?[0xf0]:fault==='repeated-prefix'?[0xf2,0x66,0xf3]:[]),0x66,15,0x5a,0],
   m=new E.GuestMemory(),address=DATA+(fault==='alignment'?1n:0n);
  m.map(CODE,4096,E.READ|E.EXEC,encoding);
  if(fault!=='missing')m.map(address,fault==='short'?15:fault==='split-denied'?8:16,fault==='denied'?E.WRITE:E.READ);
  if(fault==='split-denied')m.map(address+8n,8,0);
  m.setState(initial(0x9fb2,new Uint8Array(16),1,address));const before=m.state(),region=await E.compile(m,CODE,encoding),
   status=region.run(1),after=m.state(),expected=['lock','repeated-prefix'].includes(fault)?E.STATUS.UNSUPPORTED:
    fault==='alignment'?E.STATUS.ALIGNMENT_FAULT:E.STATUS.MEMORY_FAULT;
  atomic(status,expected,after,before,fault);
  if(expected===E.STATUS.MEMORY_FAULT)check(after.faultAccess===E.READ&&after.faultAddress===address+BigInt(fault==='short'?15:fault==='split-denied'?8:0),
   'A missing source byte reports its exact read fault address '+fault);
 }
 // Unmasked exceptions need real exception delivery. Exercise late-lane
 // failure after an exact first lane, preserving the entire destination.
 for(const [tag,exception] of [['snan-payload',1],['double-min-subnormal',2],['double-max-finite',8],
  ['half-min-subnormal',16],['float-min-subnormal',16],['one-point-one',32]]){
  const c=ref.cases.find(row=>row.tag===tag&&(row.initialCSR&0xffc0)===0x1f80),trigger=bytes(c.input),input=new Uint8Array(16);
  new DataView(input.buffer).setBigUint64(0,0x3ff0000000000000n,true);input.set(trigger.slice(0,8),8);
  for(const memory of [false,true]){
   const encoding=[0x66,15,0x5a,memory?0:0xc1],m=new E.GuestMemory();m.map(CODE,4096,E.READ|E.EXEC,encoding);
   if(memory)m.map(DATA,16,E.READ,input);
   const csr=(0x1f80&~(exception<<7))|4;m.setState(initial(csr,input));const before=m.state(),region=await E.compile(m,CODE,encoding);
   atomic(region.run(1),E.STATUS.UNSUPPORTED,m.state(),before,'Unmasked '+tag+'/'+(memory?'m128':'xmm'));
  }
 }
 // Budget zero never reads its absent operand or changes architectural state.
 {const m=new E.GuestMemory(),encoding=[0x66,15,0x5a,0];m.map(CODE,4096,E.READ|E.EXEC,encoding);
  m.setState(initial(0x9fb2,new Uint8Array(16)));const before=m.state(),region=await E.compile(m,CODE,encoding);
  atomic(region.run(0),E.STATUS.BUDGET,m.state(),before,'Zero budget with an unmapped source');}
 // Two independently located blocks execute the observed alias and a high-XMM
 // conversion in one linked graph. Native expectations remain independent of
 // the compiler's instruction emitter and source/destination alias choices.
 {const first=Uint8Array.from([0x66,15,0x5a,0xc0,0xe9,0,0,0,0]),second=Uint8Array.from([0x66,0x45,15,0x5a,0xf8]),
   m=new E.GuestMemory();new DataView(first.buffer).setInt32(5,Number(NEXT-(CODE+9n)),true);
  m.map(CODE,4096,E.READ|E.EXEC,first);m.map(NEXT,4096,E.READ|E.EXEC,second);
  const graph=await E.compileGraph(m,[{base:CODE,bytes:first},{base:NEXT,bytes:second}]);
  check(graph.linkedGraph&&graph.sourceRanges().length===2,'Linked compilation retains both exact executable spans');
  for(const [index,c] of ref.cases.entries())if(index%16===0||c.tag.includes('min-normal')||c.tag.includes('nan')){
   const input=bytes(c.input),state=initial(c.initialCSR,input,0);state.xmm.set(input,8*16);m.setState(state);
   const before=m.state(),expected=before.xmm.slice();expected.set(bytes(c.output),0);expected.set(bytes(c.output),15*16);
   const status=graph.run(3),after=m.state();
   check([E.STATUS.DISPATCH,E.STATUS.BUDGET].includes(status)&&after.retired===3&&after.rip===NEXT+BigInt(second.length),
    'Linked conversion and jump retire exactly three instructions '+index);
   check(hex(after.xmm)===hex(expected)&&after.mxcsr===c.csr&&unchanged(after,before),
    'Linked alias/high-register native result and complete preserved state '+index);graphExecuted++;
  }
 }
 return {passed:true,checks,nativeReferenceCases:ref.caseCount,executed,graphExecuted,atomicFaults,forms:forms.length,
  allRoundingModes:true,DAZ:true,FTZ:true,nativeAlignmentProbe:true,exactNaNPayloads:true,elapsedMs:performance.now()-started,
  physicalIPhoneTested:false,gameplayQualified:false};
}return {run};});
