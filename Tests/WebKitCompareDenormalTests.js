'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
 const reference=JSON.parse(fs.readFileSync('Reports/local/webkit-compare-denormal-20261017/reference.json')),
  B=0x1000n,D=0x180000003n;let checks=0;
 const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},hex=b=>Buffer.from(b).toString('hex'),
  word=text=>{const b=new Uint8Array(8);new DataView(b.buffer).setBigUint64(0,BigInt('0x'+text),true);return b;};
 check(reference.architecture==='x86_64'&&reference.caseCount===4096&&reference.cases.length===4096,'Complete independent native comparison matrix');
 for(const width of [32,64])for(const ordered of [0,1])for(const form of ['register','high','memory','split','memory-rdx']){
  const dst=form==='high'?15:0,src=form==='high'?8:1,mem=!['register','high'].includes(form),base=form==='memory-rdx'?2:0,
   code=[...(width===64?[0x66]:[]),...(form==='high'?[0x45]:[]),15,ordered?0x2f:0x2e,mem?base:0xc0|((dst&7)<<3)|(src&7)],
   m=new E.GuestMemory();m.map(B,4096,5,code);
  if(mem){m.map(D,form==='split'?2:width/8,1);if(form==='split')m.map(D+2n,width/8-2,1);}
  const region=await E.compile(m,B,code);
  for(const c of reference.cases.filter(c=>c.width===width&&c.ordered===ordered)){
   const registers=Array.from({length:16},(_,i)=>0x1234567800000000n+BigInt(i)),xmm=Uint8Array.from({length:256},(_,i)=>i*11&255);
   xmm.set(word(c.a).slice(0,width/8),dst*16);
   if(mem){registers[base]=D;m.writeLoader(D,word(c.b).slice(0,width/8));}else xmm.set(word(c.b).slice(0,width/8),src*16);
   m.setState({rip:B,registers,xmm,flags:c.initialFlags,mxcsr:c.initialCSR});const status=region.run(1),s=m.state();
   check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===B+BigInt(code.length),'Original SSE compare retires exactly once');
   check(s.flags===c.flags&&s.mxcsr===c.csr,'Intel flags/DAZ/FTZ/NaN-DE priority '+width+'/'+ordered+'/'+c.a+'/'+c.b+'/'+c.initialCSR.toString(16)+' '+s.mxcsr+'/'+c.csr);
   check(hex(s.xmm)===hex(xmm)&&s.registers.every((v,i)=>v===registers[i]),'Compare preserves every vector/integer register');
  }
 }
 console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:4096,comparisonSubnormalsSupported:true,
  unmaskedExceptionsSupported:false,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
