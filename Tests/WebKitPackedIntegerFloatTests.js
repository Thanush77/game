'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
 const ref=JSON.parse(fs.readFileSync(process.argv[2]));let checks=0;
 const check=(ok,m)=>{checks++;if(!ok)throw Error(m);},bytes=s=>Uint8Array.from(s.match(/../g),v=>parseInt(v,16)),
   hex=b=>Array.from(b,v=>v.toString(16).padStart(2,'0')).join(''),code=0x1000n,data=0x4000n;
 check(ref.architecture==='x86_64'&&ref.reference==='native CVTDQ2PS'&&ref.caseCount===512&&ref.cases.length===512,'Complete independent Intel packed conversion reference');
 for(const form of [0,1,2,3]){
  const dst=form>=2?15:0,src=form===1?0:form===2?8:1,memory=form===3,base=9,
   rm=memory?base:src,rex=0x40|(dst>=8?4:0)|(rm>=8?1:0),
   encoding=[...(rex===0x40?[]:[rex]),15,91,(memory?0:192)|((dst&7)<<3)|(rm&7)],m=new E.GuestMemory();
  m.map(code,4096,5,encoding);if(memory)m.map(data,16,1);
  const region=await E.compile(m,code,encoding);
  for(const c of ref.cases){
   const registers=Array.from({length:16},(_,i)=>0xdead123400000000n+BigInt(i)),xmm=Uint8Array.from({length:256},(_,i)=>(i*13+19)&255),input=bytes(c.input);
   if(memory){registers[base]=data;m.writeLoader(data,input);}else xmm.set(input,src*16);
   m.setState({rip:code,registers,xmm,flags:0xad7,mxcsr:c.initialCSR});const before=m.state(),expected=before.xmm.slice();expected.set(bytes(c.output),dst*16);
   const status=region.run(1),after=m.state();
   check([E.STATUS.DISPATCH,E.STATUS.BUDGET].includes(status)&&after.retired===1&&after.rip===code+BigInt(encoding.length),'CVTDQ2PS retires precisely once');
   check(hex(after.xmm)===hex(expected),'Every XMM byte, including aliases and high registers, matches Intel');
   check(after.mxcsr===c.csr,'All rounding modes and sticky precision match Intel');
   check(after.flags===before.flags&&after.registers.every((v,i)=>v===registers[i]),'All integer registers and flags remain unchanged');
  }
 }
 for(const length of [15,16])for(const precisionMasked of [false,true]){
  const m=new E.GuestMemory(),encoding=[15,91,0],registers=Array(16).fill(0n);registers[0]=data;
  m.map(code,4096,5,encoding);m.map(data,length,1);const xmm=new Uint8Array(256).fill(0x7c),csr=precisionMasked?0x1f85:0xf85;
  m.setState({rip:code,registers,xmm,flags:0xad7,mxcsr:csr});const region=await E.compile(m,code,encoding),status=region.run(1),after=m.state();
  if(length<16||!precisionMasked)check(status===(length<16?E.STATUS.MEMORY_FAULT:E.STATUS.UNSUPPORTED)&&after.retired===0&&after.rip===code&&hex(after.xmm)===hex(xmm)&&after.mxcsr===csr&&after.flags===0xad7,'Memory faults and unsupported exception delivery preserve exact architectural state');
  else check(status===E.STATUS.DISPATCH&&after.retired===1,'The exact 16-byte memory extent succeeds without overread');
 }
 console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:512,gtaTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
