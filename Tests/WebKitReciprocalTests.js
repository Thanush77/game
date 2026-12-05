// Intel SDM RCPPS/SS specify error bounds, not an exact finite seed.
// https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2b-manual.pdf
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
 const ref=JSON.parse(fs.readFileSync(process.argv[2])),B=0x1000n,D=0x180000000n;let checks=0,maxRelativeError=0,normalLanes=0,specialLanes=0,flushedLanes=0;
 const check=(v,m)=>{checks++;if(!v)throw Error(m);},hex=b=>Buffer.from(b).toString('hex'),bytes=s=>Uint8Array.from(Buffer.from(s,'hex'));
 check(ref.architecture==='x86_64'&&ref.reference==='native RCPPS RCPSS'&&ref.cases.length===8192&&ref.caseCount===8192,'Complete native approximation reference');
 for(const scalar of [false,true])for(const form of ['low','high','alias','memory','split']){
  const dst=form==='low'?0:15,src=form==='alias'?dst:form==='low'?1:8,mem=['memory','split'].includes(form),rm=mem?9:src,
   rex=0x40|(dst>=8?4:0)|(rm>=8?1:0),code=[...(scalar?[0xf3]:[]),...(rex===0x40?[]:[rex]),15,0x53,(mem?0:0xc0)|((dst&7)<<3)|(rm&7)],m=new E.GuestMemory(),length=scalar?4:16;
  m.map(B,4096,5,code);if(mem){m.map(D,form==='split'?3:length,1);if(form==='split')m.map(D+3n,length-3,1);}
  const r=await E.compile(m,B,code);
  for(const c of ref.cases.filter(c=>c.scalar===scalar)){
   const input=bytes(c.input),native=bytes(c.output),iv=new DataView(input.buffer),nv=new DataView(native.buffer),regs=Array.from({length:16},(_,i)=>0xabcdef1234000000n+BigInt(i)),xmm=Uint8Array.from({length:256},(_,i)=>(i*17+91)&255);
   if(mem){m.writeLoader(D,input.slice(0,length));regs[9]=D;}else xmm.set(input,src*16);
   m.setState({rip:B,registers:regs,xmm,mxcsr:c.initialCSR,flags:0xad7});const status=r.run(1),s=m.state(),out=s.xmm.slice(dst*16,dst*16+16),ov=new DataView(out.buffer),expected=xmm.slice();expected.set(out,dst*16);
   check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===B+BigInt(code.length),'RCP retires exactly once');
   for(let lane=0;lane<(scalar?1:4);lane++){
    const bits=iv.getUint32(4*lane,true),exponent=bits&0x7f800000,positiveNormal=exponent!==0&&exponent!==0x7f800000;
    if(positiveNormal){const exact=1/iv.getFloat32(4*lane,true),got=ov.getFloat32(4*lane,true),nativeValue=nv.getFloat32(4*lane,true),limit=1.5*2**-12,minimum=2**-126;
     const valid=value=>Number.isFinite(value)&&(value===0?((Object.is(value,-0))===(exact<0)&&Math.abs(exact)*(1-limit)<minimum):((value<0)===(exact<0)&&Math.abs(value)>=minimum&&Math.abs(value-exact)/Math.abs(exact)<=limit));
     check(valid(got)&&valid(nativeValue),'Implementation and Intel meet reciprocal bounds, with architecturally allowed tiny-result flush');
     if(got===0)flushedLanes++;else maxRelativeError=Math.max(maxRelativeError,Math.abs(got-exact)/Math.abs(exact));normalLanes++;
    }else{check(ov.getUint32(4*lane,true)===nv.getUint32(4*lane,true),'Special value sign, payload and quieting match Intel exactly');specialLanes++;}
   }
   check(s.mxcsr===c.initialCSR&&c.csr===c.initialCSR,'All rounding, mask, DAZ/FTZ and sticky flag modes stay unchanged');
   check(hex(s.xmm)===hex(expected)&&(!scalar||hex(out.slice(4))===hex(xmm.slice(dst*16+4,dst*16+16))),'Only destination lanes change, with scalar upper96 preserved');
   check(s.flags===0xad7&&s.registers.every((x,i)=>x===regs[i]),'Integer state stays unchanged');
  }
 }
 for(const scalar of [false,true])for(const failure of ['unmapped','short','denied','unaligned','lock','bad-prefix','truncated']){
  const invalid=['lock','bad-prefix','truncated'].includes(failure),code=[...(failure==='lock'?[0xf0]:[]),...(failure==='bad-prefix'?[0x66]:scalar?[0xf3]:[]),15,0x53,...(failure==='truncated'?[]:[0])],length=scalar?4:16,m=new E.GuestMemory(),xmm=new Uint8Array(256).fill(0x4d),regs=Array(16).fill(0n),addr=D+(failure==='unaligned'?1n:0n);
  m.map(B,4096,5,code);if(failure!=='unmapped')m.map(addr,failure==='short'?length-1:length,failure==='denied'?E.WRITE:E.READ);regs[0]=addr;
  m.setState({rip:B,registers:regs,xmm,mxcsr:0x807f,flags:0xad7});const r=await E.compile(m,B,code),status=r.run(1),s=m.state();
  if(failure==='unaligned'&&scalar)check(status===E.STATUS.DISPATCH&&s.retired===1,'Scalar m32 permits unaligned input');
  else{check(status===(invalid?E.STATUS.UNSUPPORTED:failure==='unaligned'?E.STATUS.ALIGNMENT_FAULT:E.STATUS.MEMORY_FAULT)&&s.retired===0&&s.rip===B,'Encoding and memory failures are precise');check(hex(s.xmm)===hex(xmm)&&s.mxcsr===0x807f&&s.flags===0xad7&&s.registers.every((v,i)=>v===regs[i]),'Failed RCP preserves complete register and MXCSR state');}
 }
 {
  const m=new E.GuestMemory(),code=[15,0x53,0xc8,15,0x59,0xc1,15,0x5c,0xd0,15,0x59,0xd1,15,0x58,0xd1],x=new Uint8Array(256),v=new DataView(x.buffer),a=3;
  for(let i=0;i<4;i++){v.setFloat32(i*4,a,true);v.setFloat32(32+i*4,1,true);}
  m.map(B,4096,5,code);m.setState({rip:B,xmm:x,mxcsr:0x1fa0});const r=await E.compile(m,B,code);
  check(r.run(0)===E.STATUS.BUDGET&&m.state().retired===0&&hex(m.state().xmm)===hex(x),'Zero budget cannot execute RCP or following code');
  const status=r.run(5),s=m.state(),d=new DataView(s.xmm.buffer),estimate=Math.fround(1/a),expected=Math.fround(Math.fround(Math.fround(1-Math.fround(a*estimate))*estimate)+estimate);
  check(status===E.STATUS.DISPATCH&&s.retired===5&&s.rip===B+15n&&[32,36,40,44].every(i=>d.getFloat32(i,true)===expected),'Observed reciprocal and Newton arithmetic execute original RCP/MUL/SUB/ADD together');
 }
 console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:8192,normalLanes,specialLanes,flushedLanes,maxRelativeError,architecturalRelativeErrorLimit:1.5*2**-12,normalResultsBitExactToIntel:false,allMxcsrModes:true,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
