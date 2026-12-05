'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{const ref=JSON.parse(fs.readFileSync(process.argv[2]));let checks=0;const check=(b,s)=>{checks++;if(!b)throw Error(s);};
check(ref.architecture==='x86_64'&&ref.caseCount===640&&ref.cases.length===640,'Independent Intel LEA reference');
for(const c of ref.cases)for(const code of [0x1000n,0x180001000n]){
    const bytes=Array.from(Buffer.from(c.bytes,'hex')),m=new E.GuestMemory(),registers=Array.from({length:16},(_,i)=>0xcde0000000000000n+BigInt(i)),
        hex=s=>BigInt('0x'+s),next=code+BigInt(bytes.length);
    registers[0]=hex(c.initial);registers[1]=registers[8]=hex(c.base);registers[2]=registers[9]=hex(c.index);
    m.map(code,4096,5,bytes);m.setState({rip:code,registers,flags:c.flags,gsBase:0xfeed000000000000n});
    const region=await E.compile(m,code,bytes),status=region.run(1),s=m.state(),expected=c.relative?
        BigInt.asUintN(32,hex(c.result)-BigInt.asUintN(32,hex(c.nativeNextIP))+next):hex(c.result);
    check([E.STATUS.BUDGET,E.STATUS.DISPATCH].includes(status)&&s.retired===1&&s.rip===next,'Native-reference LEA retires exactly once');
    check(s.registers[0]===expected,'LEA native result '+c.bytes+' '+c.base+' '+c.index+' '+s.registers[0].toString(16)+' vs '+expected.toString(16));
    check(s.registers.slice(1).every((v,i)=>v===registers[i+1])&&(s.flags&0x8d5)===(c.afterFlags&0x8d5)&&s.flags===c.flags,
        'LEA preserves flags and other registers, even with unmapped high source addresses');
}
for(const bytes of [[0x67,0x8b,1],[0x67,0x8d,0xc1],[0x67,0x67,0x8d,1]]){
    const m=new E.GuestMemory();m.map(0x1000n,4096,5,bytes);m.setState({rip:0x1000n});let rejected=false;
    try{const region=await E.compile(m,0x1000n,bytes);rejected=region.run(1)===E.STATUS.UNSUPPORTED;}catch(_){rejected=true;}
    check(rejected&&m.state().retired===0&&m.state().rip===0x1000n,'Unsupported/invalid override stays explicit');
}
console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:640,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
