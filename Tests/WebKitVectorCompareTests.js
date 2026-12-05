'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
 const ref=JSON.parse(fs.readFileSync('Reports/local/webkit-vector-compare-20261017/reference.json')),
  B=0x1000n,D=0x180000000n;let checks=0;
 const check=(v,m)=>{checks++;if(!v)throw Error(m);},bytes=s=>Uint8Array.from(Buffer.from(s,'hex')),hex=b=>Buffer.from(b).toString('hex');
 check(ref.architecture==='x86_64'&&ref.caseCount===32768&&ref.cases.length===32768,'Independent native comparison family');
 for(const width of [32,64])for(const scalar of [0,1])for(const form of ['register','high','memory','split','rip']) {
  const dst=form==='high'?15:0,src=form==='high'?8:1,mem=!['register','high'].includes(form),
   data=form==='rip'?0x8000n:D+(scalar?3n:0n),n=scalar?width/8:16,m=new E.GuestMemory(),plans=new Map(),all=new Uint8Array(4096);
  for(const high of [0,8,128,248])for(let pred=0;pred<8;pred++) {
   const imm=high|pred,address=B+BigInt(plans.size*16),code=[...(scalar?[width===32?0xf3:0xf2]:width===64?[0x66]:[]),
    ...(form==='high'?[0x45]:[]),15,0xc2,form==='rip'?5:mem?0:0xc0|((dst&7)<<3)|(src&7)];
   if(form==='rip'){const rel=Number(data-address-BigInt(code.length+5));code.push(rel&255,rel>>>8&255,rel>>>16&255,rel>>>24&255);}
   code.push(imm);all.set(code,Number(address-B));plans.set(imm,{address,code});
  }
  m.map(B,4096,5,all);if(mem){const first=form==='split'?n/2:n;m.map(data,first,1);if(first<n)m.map(data+BigInt(first),n-first,1);}
  for(const p of plans.values())p.r=await E.compile(m,p.address,p.code);
  for(const [index,c] of ref.cases.entries())if(c.width===width&&c.scalar===scalar) {
   const p=plans.get(c.imm),regs=Array.from({length:16},(_,i)=>0x1234567800000000n+BigInt(i)),xmm=Uint8Array.from({length:256},(_,i)=>i*17&255),
    a=bytes(c.a),b=bytes(c.b);xmm.set(a,dst*16);if(mem){regs[0]=data;m.writeLoader(data,b.slice(0,n));}else xmm.set(b,src*16);
   const expected=xmm.slice();expected.set(bytes(c.output),dst*16);
   m.setState({rip:p.address,registers:regs,xmm,mxcsr:c.initialCSR,flags:c.initialFlags});const status=p.r.run(1),s=m.state(),label=width+'/'+scalar+'/'+form+'/'+index;
   check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===p.address+BigInt(p.code.length),'Exact compare retirement '+label);
   check(hex(s.xmm)===hex(expected),'Native mask and scalar upper lanes '+label);
   check(s.mxcsr===c.csr&&s.flags===c.flags,'Native predicate exception/control/EFLAGS '+label+' '+s.mxcsr.toString(16)+'/'+c.csr.toString(16));
   check(s.registers.every((v,i)=>v===regs[i]),'GPRs preserved '+label);
   if(mem)check(hex(m.read(data,n))===hex(b.slice(0,n)),'Read-only source preserved '+label);
  }
 }
 const m=new E.GuestMemory(),code=[0xf3,15,0xc2,0xd4,0],xmm=new Uint8Array(256);new DataView(xmm.buffer).setUint32(32,0x3f800000,true);
 m.map(B,4096,5,code);m.setState({rip:B,xmm,mxcsr:0x9fb2,flags:0xad7});const r=await E.compile(m,B,code);
 check(r.run(0)===E.STATUS.BUDGET&&hex(m.state().xmm)===hex(xmm)&&m.state().mxcsr===0x9fb2,'Zero budget does not execute comparison');
 check(r.run(1)===E.STATUS.DISPATCH,'Captured DXMT CMPSS xmm2,xmm4,0 retires');
 check(m.state().xmm.every(b=>b===0)&&m.state().mxcsr===0x9fb2&&m.state().flags===0xad7,'Captured 1.0==0.0 mask and sticky flags');
 for(const width of [32,64])for(const scalar of [0,1])
 for(const fault of ['unmasked-invalid','unmasked-denormal','missing','short','denied','split-denied','lock',...(!scalar?['alignment']:[])]) {
  const code=[...(fault==='lock'?[0xf0]:[]),...(scalar?[width===32?0xf3:0xf2]:width===64?[0x66]:[]),15,0xc2,0,7],
   n=scalar?width/8:16,data=D+(fault==='alignment'?1n:0n),mxcsr=fault==='unmasked-invalid'?0x1f00:fault==='unmasked-denormal'?0x1e80:0x1f80,
   m=new E.GuestMemory(),xmm=new Uint8Array(256).fill(0x3f),regs=Array(16).fill(0n);regs[0]=data;
  m.map(B,4096,5,code);if(fault!=='missing')m.map(data,fault==='short'?n-1:fault==='split-denied'?n/2:n,fault==='denied'?E.WRITE:E.READ);
  if(fault==='split-denied')m.map(data+BigInt(n/2),n/2,0);
  m.setState({rip:B,xmm,registers:regs,mxcsr,flags:0xad7});const r=await E.compile(m,B,code),status=r.run(1),s=m.state(),
   expected=fault==='alignment'?E.STATUS.ALIGNMENT_FAULT:['lock','unmasked-invalid','unmasked-denormal'].includes(fault)?E.STATUS.UNSUPPORTED:E.STATUS.MEMORY_FAULT;
  check(status===expected&&!s.retired&&s.rip===B,'Precise comparison rejection '+width+'/'+scalar+'/'+fault);
  check(hex(s.xmm)===hex(xmm)&&s.mxcsr===mxcsr&&s.flags===0xad7&&s.registers.every((v,i)=>v===regs[i]),'Rejected compare preserves architectural state');
 }
 console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:32768,predicates:8,forms:['CMPPS','CMPPD','CMPSS','CMPSD'],
  noExternalJITActivation:true,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
