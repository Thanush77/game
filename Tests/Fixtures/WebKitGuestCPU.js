/* Original, fixture-scoped x64 -> WebAssembly lowering experiment.
 * It accepts one reviewed loop template, not arbitrary x64/Windows programs.
 * All compilation happens inside public WKWebView's WebContent process.
 */
function unsignedLEB(n) {
    const out=[];
    do { const part=n&127; n=Math.floor(n/128); out.push(part|(n?128:0)); } while(n);
    return out;
}
function signedLEB(n) {
    const out=[];
    while(true) {
        const part=n&127; n>>=7;
        const last=(n===0 && !(part&64)) || (n===-1 && (part&64));
        out.push(part|(last?0:128));
        if(last) return out;
    }
}
function section(id,bytes) { return [id,...unsignedLEB(bytes.length),...bytes]; }
function lowerOriginalLoop(bytes) {
    const expected=[0x89,0xf8,0x89,0xf1,0x85,0xc9,0x74,0x0f,
        0x69,0xc0,0x0d,0x66,0x19,0x00,0x05,0x5f,0xf3,0x6e,0x3c,
        0xff,0xc9,0x75,0xf1,0xc3];
    if(bytes.length!==expected.length || bytes.some((b,i)=>b!==expected[i]))
        throw new Error('Unsupported x64 program: original fixture only');
    const view=new DataView(Uint8Array.from(bytes).buffer);
    const factor=view.getInt32(10,true), increment=view.getInt32(15,true);
    const body=[1,2,0x7f, // two i32 locals: accumulator and counter
        0x20,0,0x21,2,0x20,1,0x21,3,
        0x02,0x40,0x03,0x40, // block, loop
        0x20,3,0x45,0x0d,1, // leave loop on zero counter
        0x20,2,0x41,...signedLEB(factor),0x6c,
        0x41,...signedLEB(increment),0x6a,0x21,2,
        0x20,3,0x41,1,0x6b,0x21,3,0x0c,0,
        0x0b,0x0b,0x20,2,0x0b];
    return Uint8Array.from([0,97,115,109,1,0,0,0,
        ...section(1,[1,0x60,2,0x7f,0x7f,1,0x7f]),
        ...section(3,[1,0]),
        ...section(7,[1,3,114,117,110,0,0]),
        ...section(10,[1,...unsignedLEB(body.length),...body])]);
}
async function runProbe() {
    const report={scope:'MAC WKWebView original x64 loop experiment',
        physicalIPhoneTested:false,gtaVTested:false,
        completeWindowsIntegration:false,hostExecutableAllocation:false,
        arbitraryX64Supported:false,userAgent:navigator.userAgent,
        crossOriginIsolated:globalThis.crossOriginIsolated===true,
        sharedArrayBuffer:typeof SharedArrayBuffer!=='undefined',cases:[]};
    let posted=false;
    const send=()=>{if(!posted){posted=true;window.webkit.messageHandlers.result.postMessage(JSON.stringify(report));}};
    try {
        let rejected=0;
        for(const candidate of [[],PCG_INPUT.code.slice(1),[...PCG_INPUT.code,0]]) {
            try {lowerOriginalLoop(candidate);} catch (_) {rejected++;}
        }
        for(let i=0;i<PCG_INPUT.code.length;i++) {
            const changed=PCG_INPUT.code.slice(); changed[i]^=1;
            try {lowerOriginalLoop(changed);} catch (_) {rejected++;}
        }
        report.rejectedUnsupportedPrograms=rejected;
        const start=performance.now();
        const wasm=lowerOriginalLoop(PCG_INPUT.code);
        const lowered=performance.now();
        const module=await WebAssembly.compile(wasm);
        const compiled=performance.now();
        const instance=await WebAssembly.instantiate(module);
        report.loweringMs=lowered-start;report.compileMs=compiled-lowered;
        report.instantiateMs=performance.now()-compiled;
        report.wasmBytes=wasm.length;
        for(const test of PCG_INPUT.cases) {
            const t=performance.now();
            const value=instance.exports.run(test.seed,test.iterations)>>>0;
            report.cases.push({...test,value,executionMs:performance.now()-t});
            let warmMs=0;
            for(let repeat=0;repeat<3;repeat++) {
                const began=performance.now();
                const warmValue=instance.exports.run(test.seed,test.iterations)>>>0;
                warmMs+=performance.now()-began;
                if(warmValue!==test.expected) throw new Error('Repeated WASM result changed');
            }
            report.cases[report.cases.length-1].warmMeanMs=warmMs/3;
            report.cases[report.cases.length-1].warmSamples=3;
        }
        // Transport cost only: public WebKit IPC to the native monotonic clock.
        // These calls do not stand in for Windows API/Metal integration.
        report.nativeBridge=[];
        for(const count of [1,64]) {
            const began=performance.now();let previous=0;
            for(let round=0;round<32;round++) {
                const values=await window.webkit.messageHandlers.nativeClock.postMessage({count});
                if(!Array.isArray(values) || values.length!==count)
                    throw new Error('Malformed native clock bridge result');
                for(const value of values) {
                    if(typeof value!=='number' || !Number.isFinite(value) || value<previous)
                        throw new Error('Non-monotonic native clock bridge result');
                    previous=value;
                }
            }
            report.nativeBridge.push({batchCount:count,roundTrips:32,
                nativeCalls:count*32,totalMs:performance.now()-began});
        }
        // Memory64 feature detection uses an actual memory64 WASM module.
        const memory64=Uint8Array.from([0,97,115,109,1,0,0,0,5,3,1,4,1]);
        try {await WebAssembly.instantiate(memory64);report.memory64=true;}
        catch(e) {report.memory64=false;report.memory64Error=String(e);}
        try {
            const memory=new WebAssembly.Memory({initial:1,maximum:2,shared:true});
            const worker=new Worker('/worker.js');
            try {
                const value=await new Promise((resolve,reject)=>{
                    const timeout=setTimeout(()=>reject(new Error('Shared-memory worker timeout')),3000);
                    worker.onmessage=e=>{clearTimeout(timeout);resolve(e.data);};
                    worker.onerror=e=>{clearTimeout(timeout);reject(new Error(e.message));};
                    worker.postMessage(memory);
                });
                report.sharedWorkerRoundTrip=value===43 && Atomics.load(new Int32Array(memory.buffer),0)===43;
            } finally {worker.terminate();}
        } catch(e) {report.sharedWorkerRoundTrip=false;report.sharedWorkerError=String(e);}
        report.passed=report.cases.length===6 && report.cases.every(c=>c.value===c.expected) && rejected===27;
    } catch(e) {report.passed=false;report.error=String(e);}
    send();
}
runProbe();
