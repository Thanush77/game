'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),fs=require('fs');
(async()=>{const reference=JSON.parse(fs.readFileSync(process.argv[2]));let checks=0;const check=(b,m)=>{checks++;if(!b)throw Error(m);};
check(reference.architecture==='x86_64'&&reference.caseCount===32&&reference.cases.length===32,'Independent native Intel immediate-PUSH matrix');
for(const c of reference.cases)for(const offset of [64,65]){
 const immediate=Array.from({length:c.immediateBits/8},(_,i)=>c.immediate>>>8*i&255),code=[...(c.width===16?[0x66]:[]),c.immediateBits===8?0x6a:0x68,...immediate,0x0f,5],
    m=new E.GuestMemory(),g=Array.from({length:16},(_,i)=>0xabcdef0000000000n+BigInt(i));g[4]=0x2000n+BigInt(offset);
 m.map(0x1000n,4096,E.READ|E.EXEC,code);m.map(0x2000n,128,E.READ|E.WRITE,new Uint8Array(128).fill(0x55));
 m.setState({rip:0x1000n,registers:g,flags:c.flags,mxcsr:0x3fa5});const region=await E.compile(m,0x1000n,code);
 check(region.run(1)===E.STATUS.BUDGET,'One immediate PUSH consumes one instruction');const s=m.state();
 check(s.rip===0x1000n+BigInt(code.length-2)&&s.registers[4]===g[4]+BigInt(c.stackDelta),'PUSH length and stack decrement match native Intel');
 const stored=m.read(s.registers[4],c.width/8);let value=0n;for(let i=0;i<stored.length;i++)value|=BigInt(stored[i])<<BigInt(i*8);
 check(value===BigInt('0x'+c.value),'Immediate is correctly sign-extended to its stack operand width');
 check(s.flags===c.afterFlags&&s.mxcsr===0x3fa5&&s.registers.every((v,i)=>i===4||v===g[i]),'Flags, MXCSR and all non-stack registers remain unchanged');
 check(m.read(0x2000n,128).every((b,i)=>i>=offset-c.width/8&&i<offset||b===0x55),'No surrounding stack bytes are touched');
}
for(const code of [[0x6a,0x10],[0x68,0xff,0xff,0xff,0xff],[0x66,0x6a,0x80],[0x66,0x68,0xff,0xff]]){
 const m=new E.GuestMemory(),g=Array(16).fill(0n);g[4]=0x2004n;m.map(0x1000n,4096,5,[...code,0x0f,5]);m.map(0x2000n,4,E.READ,new Uint8Array(4).fill(0x55));
 m.setState({rip:0x1000n,registers:g,flags:0xad7});const region=await E.compile(m,0x1000n,[...code,0x0f,5]);
 check(region.run(1)===E.STATUS.MEMORY_FAULT&&m.state().registers[4]===g[4]&&m.state().rip===0x1000n&&m.state().retired===0&&m.state().flags===0xad7,'Faulting stack write preserves original RSP, flags and instruction restart');
 check(m.read(0x2000n,4).every(b=>b===0x55),'Faulting PUSH writes no partial accessible bytes');
}
console.log(JSON.stringify({passed:true,checks,referenceCases:32,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
