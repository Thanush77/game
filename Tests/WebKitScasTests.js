'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),fs=require('fs'),hex=b=>Array.from(b,v=>v.toString(16).padStart(2,'0')).join('');
(async()=>{let checks=0;const check=(b,m)=>{checks++;if(!b)throw Error(m);},ref=JSON.parse(fs.readFileSync(process.argv[2]));
check(ref.architecture==='x86_64'&&ref.caseCount===360&&ref.cases.length===360,'Complete independent native Intel SCAS reference');
for(const c of ref.cases)for(const alternate of [false,true]){
 const m=new E.GuestMemory(),rep=c.repeat===2?[0xf2]:c.repeat===1?[0xf3]:[],prefix=c.width===16?(alternate?[...rep,0x66]:[0x66,...rep]):rep,
    code=[...prefix,...(c.width===64?[0x48]:[]),c.width===8?0xae:0xaf,0x0f,5],length=code.length-2,
    bytes=Uint8Array.from(c.bytes.match(/../g),s=>parseInt(s,16)),g=Array.from({length:16},(_,i)=>0xabba000000000000n+BigInt(i));
 m.map(0x1000n,4096,E.READ|E.EXEC,code);m.map(0x2000n,512,E.READ,bytes);g[0]=BigInt('0x'+c.value);g[1]=BigInt(c.count);g[7]=0x2100n;
 m.setState({rip:0x1000n,registers:g,flags:c.initialFlags,mxcsr:0x3fa5});const region=await E.compile(m,0x1000n,code);let slices=0,units=0;
 while(m.state().rip===0x1000n){check(++slices<=33,'REP compare has bounded progress');const status=region.run(1);
    check(status===E.STATUS.BUDGET,'Exactly one string comparison per budget unit: '+JSON.stringify({width:c.width,repeat:c.repeat,direction:c.direction,count:c.count,alternate,status,rip:String(m.state().rip)}));units+=m.state().retired;}
 const s=m.state();check(s.rip===0x1000n+BigInt(length)&&s.registers[1]===BigInt(c.remaining)&&s.registers[7]===0x2000n+BigInt(c.offset),'Count, direction and termination match Intel');
 check(s.flags===c.flags&&s.mxcsr===0x3fa5,'All arithmetic/DF and unchanged MXCSR match Intel');
 check(s.registers.every((v,i)=>i===1||i===7||v===g[i])&&hex(m.read(0x2000n,512))===c.bytes,'Accumulator, other registers and read-only scan memory are preserved');
 check(units===(c.repeat?Math.max(c.count-c.remaining,1):1),'Completed comparisons have exact restartable work accounting');
}
for(const width of [8,16,32,64]){
 const m=new E.GuestMemory(),code=[...(width===16?[0x66]:[]),0xf2,...(width===64?[0x48]:[]),width===8?0xae:0xaf,0x0f,5],g=Array(16).fill(0n);
 m.map(0x1000n,4096,5,code);m.map(0x2000n,2*width/8,E.READ);g[0]=0x12345678a1b2c3d4n;g[1]=3n;g[7]=0x2000n;
 m.setState({rip:0x1000n,registers:g,flags:0xad7});const region=await E.compile(m,0x1000n,code);
 check(region.run(5)===E.STATUS.MEMORY_FAULT&&m.state().retired===2&&m.state().registers[1]===1n&&m.state().registers[7]===0x2000n+BigInt(2*width/8)&&m.state().rip===0x1000n,'Fault retains completed comparisons and the exact next-element restart state');
 const empty=g.slice();empty[1]=0n;empty[7]=0xdead0000n;m.setState({rip:0x1000n,registers:empty,flags:0xad7});
 check(region.run(1)===E.STATUS.BUDGET&&m.state().flags===0xad7&&m.state().registers[7]===empty[7]&&m.state().registers[1]===0n,'Zero-count REP performs no read and leaves flags and pointer intact');
}
console.log(JSON.stringify({passed:true,checks,referenceCases:360,chargedUnits:'completed comparisons',gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
