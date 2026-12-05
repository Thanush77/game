'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
 const ref=JSON.parse(fs.readFileSync('Reports/local/webkit-arithmetic32-20261017/reference.json')),
  B=0x1000n,D=0x180000000n;let checks=0;
 const check=(ok,m)=>{checks++;if(!ok)throw Error(m);},bytes=s=>Uint8Array.from(Buffer.from(s,'hex')),
  hex=b=>Buffer.from(b).toString('hex');
 check(ref.architecture==='x86_64'&&ref.caseCount===34880&&ref.cases.length===34880,'Independent complete native matrix');
 for(const op of ['add','subtract','multiply','divide'])for(const scalar of [0,1])for(const form of ['register','high','memory','split','rip']) {
  const dst=form==='high'?15:0,src=form==='high'?8:1,mem=!['register','high'].includes(form),
   code=[...(scalar?[0xf3]:[]),...(form==='high'?[0x45]:[]),15,({add:0x58,subtract:0x5c,multiply:0x59,divide:0x5e})[op],
    form==='rip'?5:mem?0:0xc0|((dst&7)<<3)|(src&7)];
  if(form==='rip') {
   // Use a nearby source for signed disp32, keeping other forms above 4 GiB.
   const target=0x4000n,relative=Number(target-B-BigInt(code.length+4));
   code.push(relative&255,relative>>>8&255,relative>>>16&255,relative>>>24&255);
  }
  const data=form==='rip'?0x4000n:D,n=scalar?4:16,m=new E.GuestMemory();m.map(B,4096,5,code);
  if(mem) {
   const first=form==='split'?n/2:n;m.map(data,first,1);
   if(first<n)m.map(data+BigInt(first),n-first,1);
  }
  const r=await E.compile(m,B,code);
  for(const [index,c] of ref.cases.entries())if(c.op===op&&c.scalar===scalar) {
   const registers=Array.from({length:16},(_,i)=>0x2345678900000000n+BigInt(i)),
    xmm=Uint8Array.from({length:256},(_,i)=>(i*13+19)&255),a=bytes(c.a),b=bytes(c.b),expected=xmm.slice();
   xmm.set(a,dst*16);if(mem){registers[0]=data;m.writeLoader(data,b.slice(0,n));}else xmm.set(b,src*16);
   expected.set(xmm);expected.set(bytes(c.output),dst*16);
   m.setState({rip:B,registers,xmm,flags:0xad7,mxcsr:c.initialCSR});const status=r.run(1),s=m.state(),label=op+'/'+scalar+'/'+form+'/'+index;
   check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===B+BigInt(code.length),'Exact retirement '+label);
   check(hex(s.xmm)===hex(expected),'Native multiplication vector '+label+' got '+hex(s.xmm.slice(dst*16,dst*16+16))+' expected '+c.output);
   check(s.mxcsr===c.csr,'Native multiplication status '+label+' got '+s.mxcsr.toString(16)+' expected '+c.csr.toString(16));
   check(s.flags===0xad7&&s.registers.every((v,i)=>v===registers[i]),'Integer state unchanged '+label);
   if(mem)check(hex(m.read(data,n))===hex(b.slice(0,n)),'Read-only source unchanged '+label);
  }
 }
 const exact=ref.cases.find(c=>c.op==='multiply'&&c.scalar===0&&c.initialCSR===0x9fa2&&c.a==='0080c94300009c43000000000000803f'&&c.b==='0a0010000a0010000a0010000a001000');
 check(!!exact,'Native vector for the physically captured register inputs');
 const m=new E.GuestMemory(),code=[15,0x59,0xd0],xmm=Uint8Array.from({length:256},(_,i)=>i*17&255),
  registers=Array.from({length:16},(_,i)=>0x7891234567000000n+BigInt(i));
 m.map(B,4096,5,code);xmm.set(bytes(exact.a),32);xmm.set(bytes(exact.b),0);
 m.setState({rip:B,registers,xmm,mxcsr:exact.initialCSR,flags:0xad7});const r=await E.compile(m,B,code),expected=xmm.slice();
 expected.set(bytes(exact.output),32);
 check(r.run(1)===E.STATUS.DISPATCH,'Exact observed MULPS xmm2,xmm0 retires');
 check(hex(m.state().xmm)===hex(expected)&&m.state().mxcsr===exact.csr,'Captured viewport operands and native FTZ result/status');
 {
  const c=ref.cases.find(c=>c.op==='add'&&!c.scalar&&c.initialCSR===0x9fb2&&
   c.a==='7e80490362001c030000000000000000'&&c.b==='00000000b0801c830000000000000000');
  check(!!c,'Native vector for captured ADDPS inputs');
  const m=new E.GuestMemory(),code=[15,0x58,0xd0],xmm=new Uint8Array(256).fill(0x37),registers=Array(16).fill(0x1234567800000000n);
  m.map(B,4096,5,code);xmm.set(bytes(c.a),32);xmm.set(bytes(c.b));m.setState({rip:B,registers,xmm,mxcsr:c.initialCSR,flags:0xad7});
  const expected=xmm.slice();expected.set(bytes(c.output),32);const r=await E.compile(m,B,code);
  check(r.run(1)===E.STATUS.DISPATCH,'Exact observed ADDPS xmm2,xmm0 retires');
  check(hex(m.state().xmm)===hex(expected)&&m.state().mxcsr===c.csr,'Captured ADDPS result and native FTZ flags');
 }
 for(const scalar of [0,1])for(const opcode of [0x58,0x5c,0x59,0x5e])
 for(const fault of ['unmasked','round-down','round-up','round-zero','missing','short','denied','split-denied','lock']) {
  const code=[...(fault==='lock'?[0xf0]:[]),...(scalar?[0xf3]:[]),15,opcode,0],n=scalar?4:16,
   mxcsr=({unmasked:0x1f00,'round-down':0x3f80,'round-up':0x5f80,'round-zero':0x7f80})[fault]||0x1f80,
   m=new E.GuestMemory(),xmm=new Uint8Array(256).fill(0x3f),registers=Array(16).fill(0n);registers[0]=D;
  m.map(B,4096,5,code);
  if(fault!=='missing')m.map(D,fault==='short'?n-1:fault==='split-denied'?n/2:n,fault==='denied'?E.WRITE:E.READ);
  if(fault==='split-denied')m.map(D+BigInt(n/2),n/2,0);
  m.setState({rip:B,registers,xmm,mxcsr,flags:0xad7});const r=await E.compile(m,B,code),status=r.run(1),s=m.state();
  const memoryFault=['missing','short','denied','split-denied'].includes(fault);
  check(status===(memoryFault?E.STATUS.MEMORY_FAULT:E.STATUS.UNSUPPORTED)&&!s.retired&&s.rip===B,'Exact rejection '+scalar+'/'+opcode+'/'+fault);
  check(hex(s.xmm)===hex(xmm)&&s.mxcsr===mxcsr&&s.flags===0xad7&&s.registers.every((v,i)=>v===registers[i]),'Rejected arithmetic has no partial state');
 }
 console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:34880,maskedNearestEvenArithmetic32:true,
  capturedGTARegisterOperands:true,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
