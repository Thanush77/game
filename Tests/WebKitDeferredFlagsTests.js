'use strict';
const path=require('path'),eager=require(path.resolve(process.argv[2])),
    candidate=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    let checks=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);},B=0x4000n,D=0x100000n,
        hex=x=>Buffer.from(x).toString('hex');
    const programs=[
        [0x83,0xc0,1,0x83,0xf0,0x55,0x83,0xc0,7,0x83,0xd0,0,15,5],
        [0x83,0xe8,1,0x89,0xc2,0x83,0xf0,0x55,0xff,0xc2,0x83,0xd8,0,15,5],
        [0x83,0xc0,1,0x83,0xe8,7,0x83,0xf0,0x55,0x8b,0x03,15,5],
        [0x83,0xc0,1,0x83,0xe8,7,0x83,0x03,7,15,5],
        [0x83,0xc0,1,0x83,0xf0,0x55,15,0x0b],
        [0x83,0xc0,1,0x83,0xf0,0x55,0xc6,0x03,0x90,15,5]
    ];
    for(let cc=0;cc<16;cc++)programs.push([0x83,0xc0,1,0x83,0xe8,7,0x70+cc,3,0x83,0xc2,1,15,5]);
    async function prepare(E,code,i){
        const m=new E.GuestMemory();m.map(B,4096,7,code);m.map(D,16,1,[0x13,0x37,0x45,0x67]);
        const regs=Array.from({length:16},(_,j)=>BigInt((i*3571+j*7)>>>0));regs[0]=[0n,0xffffffffn,0x7fffffffn,0x80000000n][i%4];
        regs[3]=i%3===0?D:i%3===1?D+0x1000n:B+BigInt(code.length-1);
        m.setState({rip:B,registers:regs,flags:0xad7|(i%2?0x400:0),mxcsr:0x3fa5});
        return{m,r:await E.compile(m,B,code)};
    }
    for(const [index,code] of programs.entries())for(const quantum of [0,1,2,3,5,9,2000])for(let seed=0;seed<6;seed++){
        const a=await prepare(eager,code,index+seed),b=await prepare(candidate,code,index+seed);
        for(let step=0;step<32;step++){
            const as=a.r.run(quantum),bs=b.r.run(quantum),x=a.m.state(),y=b.m.state();
            check(as===bs&&x.rip===y.rip&&x.flags===y.flags&&x.retired===y.retired&&x.faultAddress===y.faultAddress&&x.faultAccess===y.faultAccess&&x.mxcsr===y.mxcsr,
                'Deferred flags preserve all exit and restart state '+index+'/'+quantum+'/'+seed+'/'+step);
            check(x.registers.every((v,i)=>v===y.registers[i])&&hex(x.xmm)===hex(y.xmm)&&hex(a.m.read(B,code.length))===hex(b.m.read(B,code.length)),
                'Deferred flag operands survive clobbers, carry users and memory effects');
            if(quantum===0||![eager.STATUS.DISPATCH,eager.STATUS.BUDGET].includes(as))break;
            if(step===31)throw Error('Bounded authored program did not terminate');
        }
    }
    const code=[0xb9,0x40,0x42,0x0f,0,0x31,0xc0,0x83,0xc0,1,0x83,0xc2,7,0x83,0xf2,0x55,0x83,0xee,3,0x83,0xef,5,0x83,0xe9,1,0x75,0xec,15,5],samples=[],
        engines=[['eager',eager],['deferred',candidate]],prepared=[];
    for(const [label,E] of engines)prepared.push({label,E,p:await prepare(E,code,0),times:[],final:null});
    // Alternate order and discard warmup; each run executes seven million
    // original guest instructions. No workload or output is substituted.
    for(let trial=0;trial<9;trial++)for(const slot of trial%2?[1,0]:[0,1]){
        const item=prepared[slot],{label,E,p}=item;
        p.m.setState({rip:B});const start=performance.now();let steps=0,status,retired=0;
        do{status=p.r.run(2000);retired+=p.m.view.getUint32(E.ABI.retired,true);if(++steps>5000)throw Error('Authored loop did not terminate');}while([E.STATUS.DISPATCH,E.STATUS.BUDGET].includes(status));
        const elapsed=performance.now()-start;if(trial>=4)item.times.push(elapsed);
        check(status===E.STATUS.HOST_CALL&&p.m.state().registers[0]===1000000n&&retired===7000002,'Same authored arithmetic work completes');
        item.final=p.m.state().registers.map(String);
    }
    for(const {label,times,final} of prepared){const sorted=times.slice().sort((a,b)=>a-b);samples.push({label,timesMs:times,medianMs:sorted[2],final});}
    check(samples[0].final.join(',')===samples[1].final.join(','),'Performance comparison returns identical architectural values');
    console.log(JSON.stringify({passed:true,checks,samples,speedup:samples[0].medianMs/samples[1].medianMs,guestInstructionsPerSample:7000002,alternatingOrder:true,gameplayQualified:false,physicalIPhoneTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
