// Authored memory workload; expected bytes are derived independently of the
// translator. Exercises warm address lookups and mapping changes, not GTA.
'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),fs=require('fs'),crypto=require('crypto');
(async()=>{
    const {GuestMemory,READ,WRITE,EXEC,STATUS}=E,base=0x140000000n,data=0x7000000000n,
        code=[0x8b,0x17,0x03,0x16,0x89,0x17,0xff,0x06,0x41,0xff,0xc9,0x75,0xf3,0x0f,0x05],
        m=new GuestMemory(),a=data+400n*4096n,b=data+800n*4096n,word=n=>{
            const bytes=new Uint8Array(4);new DataView(bytes.buffer).setUint32(0,n,true);return bytes;},
        read=p=>new DataView(m.read(p,4).buffer).getUint32(0,true);
    let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
    m.map(base,4096,READ|EXEC,code);
    m.mapMany(Array.from({length:1023},(_,i)=>({address:data+BigInt(i)*4096n,size:8,
        permissions:READ|WRITE,bytes:new Uint8Array(8).fill(0xa5)})).reverse());
    const region=await E.compile(m,base,code),registers=Array(16).fill(0n);
    registers[7]=a;registers[6]=b;
    const reset=count=>{registers[9]=BigInt(count);m.writeLoader(a,word(17));m.writeLoader(b,word(31));
        m.setState({rip:base,registers,flags:0x202});};
    const count=200000,samples=[];
    for(let i=0;i<5;i++){
        reset(count);const start=performance.now(),status=region.run(6*count+1);samples.push(performance.now()-start);
        const n=BigInt(count),expected=Number(BigInt.asUintN(32,17n+31n*n+n*(n-1n)/2n));
        check(status===STATUS.HOST_CALL&&m.state().retired===6*count&&m.state().rip===base+13n,
            'Every original load/store/arithmetic/branch retires before the real host boundary');
        check(read(a)===expected&&read(b)===31+count&&m.read(a+4n,4).every(v=>v===0xa5)&&m.read(b+4n,4).every(v=>v===0xa5),
            'Two distant mappings match the independent arithmetic series without touching adjacent bytes');
    }
    reset(2);check(region.run(2)===STATUS.BUDGET,'Warm both source mappings before a prohibited store');
    m.protectRange(a,8,READ);
    check(region.run(1)===STATUS.INVALIDATED&&m.state().retired===0&&read(a)===17,
        'Mapping permission changes invalidate a warm region before any store');
    const restricted=await E.compile(m,base,code);m.setState({rip:base,registers});
    check(restricted.run(3)===STATUS.MEMORY_FAULT&&m.state().retired===2&&m.state().faultAddress===a&&read(a)===17,
        'A cached successful read never authorizes a subsequent write to read-only storage');
    const before=read(b);m.setState({rip:base,registers:registers.map((v,i)=>i===7?a+6n:v)});
    check(restricted.run(1)===STATUS.MEMORY_FAULT&&m.state().retired===0&&m.state().faultAddress===a+8n&&read(b)===before,
        'Warm mappings still preflight a split access and fault at the first missing byte');
    m.unmapRange(b,8);check(restricted.run(1)===STATUS.INVALIDATED,'Unmapping a cached destination invalidates its old translation');
    m.map(b,8,READ|WRITE,word(123));const fresh=await E.compile(m,base,code);
    m.setState({rip:base+2n,registers});
    check(fresh.run(1)===STATUS.BUDGET&&m.state().registers[2]===123n,
        'A reused guest address resolves its new backing, never the retired allocation');
    for(const mapping of [...m.mappings])m.unmap(mapping.base);
    check(m.usage().mappedBytes===0,'All workload mappings are released');
    console.log(JSON.stringify({passed:true,checks,mappingCount:1024,guestInstructionsPerSample:6*count,
        samplesMs:samples,engineSHA256:crypto.createHash('sha256').update(fs.readFileSync(require.resolve('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'))).digest('hex'),
        note:'Authored CPU memory workload; no GTA frame-rate or phone performance qualification.'}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
