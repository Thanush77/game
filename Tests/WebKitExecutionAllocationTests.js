'use strict';
// Real Wasm execution, buffer replacement and weak diagnostic ownership.
// GC is available only in this host test, never requested by the runtime.
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    if(typeof global.gc!=='function')throw Error('Run with --expose-gc');
    let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
    const m=new E.GuestMemory(32),base=0x140000000n,first=m.view;
    for(let i=0;i<20;i++)check(m.view===first,'Repeated register access reuses the current DataView');
    first.setBigUint64(E.ABI.rip,base,true);check(m.state().rip===base,'Cached view addresses real guest registers');
    m.map(base,4096,7,[0xb8,42,0,0,0]);
    const initial=m.view;
    const region=await E.compile(m,base,[0xb8,42,0,0,0]);m.setState({rip:base});
    check(region.run(1)===E.STATUS.DISPATCH&&m.state().registers[0]===42n,'Real translated code reads and publishes through the cached view');
    m.map(base+0x100000n,256*1024,3,[77]);
    check(m.view!==initial&&initial.buffer.byteLength===0,'Actual grow retires the detached view');
    check(m.view.buffer===m.memory.buffer&&m.view.byteLength===m.memory.buffer.byteLength,'Replacement view covers the entire new backing');
    check(m.read(base+0x100000n,2).join(',')==='77,0'&&m.state().registers[0]===42n,'Growth preserves registers, payload and zero initialization');
    m.setState({rip:base});const current=m.view;
    // Generation checking must still reject code after a mapping change.
    check(region.run(1)===E.STATUS.INVALIDATED&&m.state().retired===0,'Cached DataView does not bypass mapping generation validation');
    m.protect(base,E.READ);check(m.view===current,'Permission changes without growth reuse storage');
    m.unmap(base);m.unmap(base+0x100000n);m.releaseBacking();
    check(m.view!==current&&m.view.buffer===m.memory.buffer&&m.view.byteLength===131072,'Address-space retirement replaces the view even without detaching old storage');
    check(m.state().rip===0n&&m.state().registers[0]===0n,'Replacement address space exposes no old register state');
    const empty=m.view,oldBuffer=empty.buffer;m.memory.grow(0);
    check(m.view!==empty&&oldBuffer.byteLength===0,'Zero-page native growth also replaces its detached view');
    const d=new E.MemoryDiagnostics({maximumCodeSamples:2}),observed=new E.GuestMemory(32,{diagnostics:d,owner:'fixture'});
    async function executeSample(i){
        const ip=base+BigInt(i*8192),bytes=[0xb8,40+i,0,0,0];observed.map(ip,4096,7,bytes);
        const r=await E.compile(observed,ip,bytes);observed.setState({rip:ip});
        check(r.run(1)===E.STATUS.DISPATCH&&observed.state().registers[0]===BigInt(40+i),'Compilation observer preserves actual execution');
        if(i===0)return d.codeSamples[0].region;
    }
    const witness=await executeSample(0);for(let i=1;i<4;i++)await executeSample(i);
    let stats=d.snapshot().compilationLifetime;
    check(stats.compiledRegions===4&&stats.samples===2&&stats.droppedSamples===2&&stats.owners.length===1,'Compilation observation retains a bounded explicit sample window');
    check(stats.owners[0].samples===2&&stats.owners[0].bytecodeBytes>0&&stats.weakReferencesAvailable,'Samples count actual emitted bytecode and weak references');
    stats.owners[0].samples=99;check(d.snapshot().compilationLifetime.owners[0].samples===2,'Published statistics cannot mutate observer state');
    for(let i=0;i<8;i++){await new Promise(resolve=>setImmediate(resolve));global.gc();}
    await new Promise(resolve=>setImmediate(resolve));
    check(witness.deref()===undefined,'Compilation tracking does not retain evicted execution regions');
    stats=d.snapshot().compilationLifetime;
    check(stats.owners[0].reachableRegions===0&&stats.owners[0].reachableInstances===0&&stats.owners[0].reachableModules===0,'Retained weak records do not own regions, instances or modules');
    check(d.snapshot().nativeCompiledCodeBytes===null&&d.snapshot().processFootprintBytes===null,'Weak reachability never declares native or physical reclamation');
    for(const maximumCodeSamples of [0,-1,1.5,4097]){
        let rejected=false;try{new E.MemoryDiagnostics({maximumCodeSamples});}catch(_){rejected=true;}
        check(rejected,'Invalid compilation sample bounds rejected');
    }
    console.log(JSON.stringify({passed:true,checks,actualX64Execution:true,physicalFootprintMeasured:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
