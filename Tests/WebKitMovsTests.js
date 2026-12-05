'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    const ref=JSON.parse(fs.readFileSync(process.argv[2])),B=0x1000n,D=0x180000000n;
    let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},hex=x=>Buffer.from(x).toString('hex');
    check(ref.architecture==='x86_64'&&ref.reference==='native MOVS REP MOVS'&&ref.caseCount===480&&ref.cases.length===480,'Independent native MOVS reference is complete');
    const plans=new Map();
    for(const c of ref.cases)for(const alternate of [false,true]) {
        const key=[c.width,c.repeat,alternate].join('/');let p=plans.get(key);
        if(!p) {
            const prefix=c.width===16?(alternate?[...(c.repeat?[0xf3]:[]),0x66]:[0x66,...(c.repeat?[0xf3]:[])]):c.repeat?[0xf3]:[],
                code=[...prefix,...(c.width===64?[0x48]:[]),c.width===8?0xa4:0xa5,15,5],m=new E.GuestMemory();
            m.map(B,4096,5,code);m.map(D,1024,3);p={m,r:await E.compile(m,B,code),length:code.length-2};plans.set(key,p);
        }
        const {m,r,length}=p,input=Uint8Array.from({length:1024},(_,i)=>(i*13+17)&255),registers=Array.from({length:16},(_,i)=>0xdead123400000000n+BigInt(i)),
            xmm=Uint8Array.from({length:256},(_,i)=>(i*7+13)&255);
        registers[1]=BigInt(c.count);registers[6]=D+384n;registers[7]=D+384n+BigInt(c.overlap);
        m.writeLoader(D,input);m.setState({rip:B,registers,xmm,flags:c.initialFlags,mxcsr:0x3fa5});let slices=0,units=0;
        check(r.run(0)===E.STATUS.BUDGET&&!m.state().retired&&hex(m.read(D,1024))===hex(input),'Zero budget performs no copy');
        while(m.state().rip===B) {
            check(++slices<=31,'Repeated copy remains bounded by the input count');
            check(r.run(1)===E.STATUS.BUDGET,'Every completed element obeys its quantum');units+=m.state().retired;
        }
        const s=m.state();
        check(s.rip===B+BigInt(length)&&s.registers[1]===BigInt(c.remaining)&&s.registers[6]===D+BigInt(c.sourceOffset)&&s.registers[7]===D+BigInt(c.destinationOffset),'Exact Intel count and pointer results');
        check(hex(m.read(D,1024))===c.bytes,'Every byte including overlap propagation and surrounding sentinels agrees with Intel');
        check(s.flags===c.flags&&s.mxcsr===0x3fa5&&hex(s.xmm)===hex(xmm)&&s.registers.every((v,i)=>[1,6,7].includes(i)||v===registers[i]),'Copy preserves all other architectural state');
        check(units===(c.repeat?Math.max(1,c.count):1),'Completed-element accounting matches the bounded executor convention');
    }
    for(const width of [8,16,32,64])for(const broken of ['read','write']) {
        const m=new E.GuestMemory(),n=width/8,code=[0xf3,...(width===16?[0x66]:width===64?[0x48]:[]),width===8?0xa4:0xa5,15,5],S=D+4096n;
        m.map(B,4096,5,code);m.map(S,broken==='read'?2*n:3*n,1,Uint8Array.from({length:3*n},(_,i)=>i+1).slice(0,broken==='read'?2*n:3*n));
        m.map(D,broken==='write'?2*n:3*n,3);const registers=Array(16).fill(0n);registers[1]=3n;registers[6]=S;registers[7]=D;
        m.setState({rip:B,registers,flags:0xad7,mxcsr:0x3fa5});const r=await E.compile(m,B,code),status=r.run(5),s=m.state();
        check(status===E.STATUS.MEMORY_FAULT&&s.retired===2&&s.rip===B&&s.registers[1]===1n&&s.registers[6]===S+BigInt(2*n)&&s.registers[7]===D+BigInt(2*n),'Fault preserves the exact completed prefix and element restart state');
        check(s.faultAccess===(broken==='read'?E.READ:E.WRITE)&&s.faultAddress===(broken==='read'?S:D)+BigInt(2*n),'Fault records the actual source or destination access');
        registers[1]=0n;registers[6]=0xdeadbeefn;registers[7]=0xbadf00dn;m.setState({rip:B,registers,flags:0xad7});
        check(r.run(1)===E.STATUS.BUDGET&&m.state().rip===B+BigInt(code.length-2)&&m.state().registers[6]===registers[6]&&m.state().registers[7]===registers[7],'Empty REP performs no source/destination access');
    }
    // Cross distinct backing extents and retain a faulting split store atomically.
    for(const denied of [false,true]) {
        const m=new E.GuestMemory(),S=D+4096n,code=[0xf3,0x48,0xa5,15,5],registers=Array(16).fill(0n);
        m.map(B,4096,5,code);m.map(S,3,1,[1,2,3]);m.map(S+3n,5,1,[4,5,6,7,8]);m.map(D,4,3,[9,9,9,9]);m.map(D+4n,4,denied?1:3,[9,9,9,9]);
        registers[1]=1n;registers[6]=S;registers[7]=D;m.setState({rip:B,registers,flags:0xad7});const r=await E.compile(m,B,code),status=r.run(1),s=m.state();
        check(status===(denied?E.STATUS.MEMORY_FAULT:E.STATUS.BUDGET),'Split readable/writable mappings retain normal copy semantics');
        check(denied?(s.retired===0&&s.registers.every((v,i)=>v===registers[i])&&hex(m.read(D,8))==='0909090909090909'):(s.retired===1&&hex(m.read(D,8))==='0102030405060708'),'Faulting split destination publishes no partial element');
    }
    for(const segment of [0x64,0x65]) {
        const m=new E.GuestMemory(),code=[segment,0xf3,0xa4,15,5],registers=Array(16).fill(0n),S=D+4096n;
        m.map(B,4096,5,code);m.map(S,1,1,[42]);m.map(D,1,3);registers[1]=1n;registers[6]=4096n;registers[7]=D;
        m.setState({rip:B,registers,fsBase:D,gsBase:D});const r=await E.compile(m,B,code);
        check(r.run(1)===E.STATUS.BUDGET&&m.read(D,1)[0]===42&&m.state().registers[6]===4097n&&m.state().registers[7]===D+1n,'FS/GS applies only to the source and not the destination');
    }
    {
        const m=new E.GuestMemory(),S=(1n<<64n)-8n,code=[0xf3,0x48,0xa5,15,5],registers=Array(16).fill(0n);
        m.map(B,4096,5,code);m.map(S,8,1,[1,2,3,4,5,6,7,8]);m.map(D,16,3);
        registers[1]=1n<<50n;registers[6]=S;registers[7]=D;m.setState({rip:B,registers});const r=await E.compile(m,B,code);
        check(r.run(1)===E.STATUS.BUDGET&&m.state().retired===1&&m.state().rip===B&&m.state().registers[1]===(1n<<50n)-1n&&m.state().registers[6]===0n,
            'Huge repeat count obeys one-element budget and wraps RSI at x64 width');
        const before=m.state();check(r.run(1)===E.STATUS.MEMORY_FAULT&&!m.state().retired&&m.state().faultAddress===0n&&m.state().registers.every((v,i)=>v===before.registers[i]),
            'Wrapped source address faults before copying the next element');
    }
    {
        const m=new E.GuestMemory(),code=[0xf3,0xa4,15,5],registers=Array(16).fill(0n);m.map(B,4096,7,code);m.map(D,2,1,[0x90,0x90]);
        registers[1]=2n;registers[6]=D;registers[7]=B+2n;m.setState({rip:B,registers});const r=await E.compile(m,B,code),status=r.run(10),s=m.state();
        check(status===E.STATUS.INVALIDATED&&s.retired===1&&s.rip===B&&s.registers[1]===1n&&s.registers[6]===D+1n&&s.registers[7]===B+3n,'Copy into executable code stops after the exact completed element');
        check(r.run(1)===E.STATUS.INVALIDATED&&!m.state().retired,'Changed code is revalidated before another element executes');
    }
    console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:480,chargedUnits:'completed REP elements',overlapModes:6,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
