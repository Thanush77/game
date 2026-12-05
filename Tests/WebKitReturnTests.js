'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{const reference=JSON.parse(fs.readFileSync(process.argv[2]));let checks=0;
const check=(ok,label)=>{checks++;if(!ok)throw Error(label);};check(reference.architecture==='x86_64'&&reference.caseCount===128&&reference.cases.length===128,'Complete independent native RET reference');
for(const c of reference.cases)for(const split of [false,true]){
    const m=new E.GuestMemory(),code=0x1000n,stack=0x4000n,target=0x3000n,bytes=[0xc2,c.immediate&255,c.immediate>>8],ret=Uint8Array.from({length:8},(_,i)=>Number(target>>BigInt(i*8)&255n));
    m.map(code,4096,5,bytes);if(split){m.map(stack,4,1,ret.slice(0,4));m.map(stack+4n,4,1,ret.slice(4));}else m.map(stack,8,1,ret);
    const registers=Array.from({length:16},(_,i)=>BigInt(i)*0x123456789abcdefn);registers[4]=stack;
    m.setState({rip:code,registers,flags:c.flags});const region=await E.compile(m,code,bytes);check(region.run(1)===E.STATUS.DISPATCH,'RET dispatches its actual stack target');
    const state=m.state();check(state.rip===target&&state.registers[4]===stack+BigInt(c.stackDelta),'RET immediate matches native stack adjustment');
    check(state.flags===c.afterFlags&&state.retired===1,'RET preserves native flags and retires exactly once');
    check(state.registers.every((v,i)=>i===4||v===registers[i]),'RET preserves all unrelated registers');
}
for(const count of [0,1,7]){const m=new E.GuestMemory(),bytes=[0xc2,32,0],registers=Array(16).fill(0n);registers[4]=0x4000n;
    m.map(0x1000n,4096,5,bytes);if(count)m.map(0x4000n,count,1,Array(count).fill(0));m.setState({rip:0x1000n,registers,flags:0xa97});
    const before=m.state(),r=await E.compile(m,0x1000n,bytes);check(r.run(1)===E.STATUS.MEMORY_FAULT,'Missing return bytes fail before stack adjustment');
    const after=m.state();check(after.rip===before.rip&&after.flags===before.flags&&after.retired===0&&after.registers.every((v,i)=>v===before.registers[i]),'Faulting RET leaves architectural state unchanged');
}
console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:128,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
