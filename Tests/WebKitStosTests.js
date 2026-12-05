'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),fs=require('fs');
const hex=b=>Array.from(b,x=>x.toString(16).padStart(2,'0')).join('');
(async()=>{const ref=JSON.parse(fs.readFileSync(process.argv[2]));let checks=0;
const check=(b,m)=>{checks++;if(!b)throw Error(m);};check(ref.architecture==='x86_64'&&ref.caseCount===80&&ref.cases.length===80,'Complete native string-store reference');
for(const c of ref.cases)for(const alternate of [false,true]){
    const m=new E.GuestMemory(),prefix=c.width===16?(alternate?[...(c.repeat?[0xf3]:[]),0x66]:[0x66,...(c.repeat?[0xf3]:[])]):c.repeat?[0xf3]:[],
        code=[...prefix,...(c.width===64?[0x48]:[]),c.width===8?0xaa:0xab,0x0f,5],length=code.length-2;
    m.map(0x1000n,4096,E.READ|E.EXEC,code);m.map(0x2000n,512,E.READ|E.WRITE,new Uint8Array(512).fill(0x55));
    const g=Array.from({length:16},(_,i)=>0xabba000000000000n+BigInt(i));g[0]=BigInt('0x'+c.value);g[1]=BigInt(c.count);g[7]=0x2100n;
    m.setState({rip:0x1000n,registers:g,flags:c.initialFlags,mxcsr:0x3fa5});const r=await E.compile(m,0x1000n,code);let slices=0,units=0;
    while(m.state().rip===0x1000n){check(++slices<=33,'REP restart has a finite count');check(r.run(1)===E.STATUS.BUDGET,'One bounded string element');units+=m.state().retired;}
    const s=m.state();check(s.rip===0x1000n+BigInt(length)&&s.registers[1]===BigInt(c.remaining)&&s.registers[7]===0x2000n+BigInt(c.offset),'Real RCX/RDI results');
    check(hex(m.read(0x2000n,512))===c.bytes,'Every byte including surrounding sentinels matches Intel');
    check(s.flags===c.flags&&s.mxcsr===0x3fa5&&s.registers.every((v,i)=>i===1||i===7||v===g[i]),'No flags/CSR/other register effects');
    check(units===(c.repeat?Math.max(c.count,1):1),'Exact completed-element work budget');
}
for(const width of [8,16,32,64]){
    const m=new E.GuestMemory(),code=[...(width===16?[0x66]:[]),0xf3,...(width===64?[0x48]:[]),width===8?0xaa:0xab,0x0f,5];
    m.map(0x1000n,4096,5,code);m.map(0x2000n,2*width/8,3);const g=Array(16).fill(0n);g[0]=0x4321n;g[1]=3n;g[7]=0x2000n;
    m.setState({rip:0x1000n,registers:g,flags:0xad7});const r=await E.compile(m,0x1000n,code);
    check(r.run(5)===E.STATUS.MEMORY_FAULT&&m.state().retired===2&&m.state().registers[1]===1n&&m.state().registers[7]===0x2000n+BigInt(2*width/8)&&m.state().rip===0x1000n,'Fault preserves completed prefix and restart state');
    m.setState({rip:0x1000n,registers:[...g.slice(0,1),0n,...g.slice(2)],flags:0xad7});
    check(r.run(1)===E.STATUS.BUDGET&&m.state().registers[1]===0n,'Empty REP completes without destination access');
}
console.log(JSON.stringify({passed:true,checks,referenceCases:80,chargedUnits:'completed REP elements',gameTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
