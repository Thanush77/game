'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{const ref=JSON.parse(fs.readFileSync(process.argv[2]));let checks=0;const check=(b,s)=>{checks++;if(!b)throw Error(s);};
check(ref.architecture==='x86_64'&&ref.caseCount===240&&ref.cases.length===240,'Independent Intel memory bit-test reference');
for(const c of ref.cases)for(const ripRelative of [false,true]){
 const m=new E.GuestMemory(),code=0x1000n,data=0x4000n,bytes=[...(c.width===16?[0x66]:c.width===64?[0x48]:[]),15,186,ripRelative?0x25:0x23],
     input=Uint8Array.from({length:8},(_,i)=>Number(BigInt('0x'+c.value)>>BigInt(i*8)&255n));
 if(ripRelative){const displacement=Number(data-code-BigInt(bytes.length+5));bytes.push(...Array.from({length:4},(_,i)=>displacement>>i*8&255));}bytes.push(c.immediate);
 m.map(code,4096,5,bytes);m.map(data,8,1,input);const registers=Array.from({length:16},(_,i)=>0xabc0000000000000n+BigInt(i));registers[3]=data;
 m.setState({rip:code,registers,flags:0xa96});const region=await E.compile(m,code,bytes);check([E.STATUS.BUDGET,E.STATUS.DISPATCH].includes(region.run(1)),'Memory BT executes exactly once');
 const s=m.state();check((s.flags&1)===c.carry&&s.rip===code+BigInt(bytes.length)&&s.retired===1,'Memory BT uses the native operand-width immediate bit index');
 check(s.registers.every((v,i)=>v===registers[i])&&m.read(data,8).every((v,i)=>v===input[i]),'BT leaves every register and all memory unchanged');
}
for(const width of [16,32,64]){
 const m=new E.GuestMemory(),code=0x1000n,data=0x4000n,bytes=[...(width===16?[0x66]:width===64?[0x48]:[]),15,186,0x23,1],regs=Array(16).fill(0n);regs[3]=data;
 m.map(code,4096,5,bytes);m.map(data,width/8-1,1);m.setState({rip:code,registers:regs,flags:0xa97});const region=await E.compile(m,code,bytes);
 check(region.run(1)===E.STATUS.MEMORY_FAULT&&m.state().flags===0xa97&&m.state().rip===code&&m.state().retired===0,'Truncated memory BT faults before changing flags or retiring');
}
console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:240,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
