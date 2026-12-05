'use strict';
// Observe ownership using WeakRef and host GC only in this test process.
// The runtime never requests GC or uses a private WebKit API.
const fs=require('fs'),path=require('path'),Module=require('module');
(async()=>{
    if(typeof global.gc!=='function')throw Error('Run this host ownership check with --expose-gc');
    let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
        file=path.resolve(process.argv[2]||'PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
        marker='const start = performance.now(), module = await WebAssembly.compile(moduleBytes);',
        source=fs.readFileSync(file,'utf8'),testModule=new Module(file,module);
    check(source.split(marker).length===2,'Instrument exactly the temporary compiler body');
    testModule.filename=file;testModule.paths=module.paths;
    testModule._compile(source.replace(marker,'globalThis.__compilerBodyWitness = new WeakRef(generated.body);\n'+marker),file);
    const E=testModule.exports,m=new E.GuestMemory(),code=[0xb8,42,0,0,0],ip=0x1000n;
    m.map(ip,4096,E.READ|E.EXEC,code);m.setState({rip:ip});
    const region=await E.compile(m,ip,code),witness=globalThis.__compilerBodyWitness;
    delete globalThis.__compilerBodyWitness;
    // Do not dereference between GCs: a deref keeps its target alive for the job.
    for(let i=0;i<8;i++){await new Promise(resolve=>setImmediate(resolve));global.gc();}
    await new Promise(resolve=>setImmediate(resolve));
    check(witness.deref()===undefined,'Cached execution region does not retain compiler byte-array scratch');
    check(region.run(1)===E.STATUS.DISPATCH&&m.state().registers[0]===42n,'Region still executes after compiler scratch collection');
    const ranges=region.sourceRanges();ranges[0].bytes[1]=99;
    m.setState({rip:ip});check(region.run(1)===E.STATUS.DISPATCH&&m.state().registers[0]===42n,'External source copies cannot alter execution');
    m.writeLoader(ip+1n,[99]);m.setState({rip:ip});
    check(region.run(1)===E.STATUS.INVALIDATED&&!m.state().retired,'Original-byte validation survives closure separation');
    console.log(JSON.stringify({passed:true,checks,compilerScratchCollected:true,physicalFootprintMeasured:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
