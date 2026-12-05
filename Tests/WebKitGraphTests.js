// Compare linked and original regions instruction by instruction, including
// real CALL/RET, flags, stack writes, faults and every code-span invalidation.
'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
(async()=>{
    const {GuestMemory,READ,WRITE,EXEC,STATUS}=E,B=0x140000000n,A=B+8192n,C=B+16384n,S=0x7000000000n;
    let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
    function inputs(n){
        const first=Uint8Array.from([0x31,0xc0,0xb9,0,0,0,0,0xe9,0,0,0,0]),
            loop=Uint8Array.from([0x83,0xc0,3,0xe8,0,0,0,0,0xff,0xc9,0x0f,0x85,0,0,0,0,0x0f,5]),
            callee=Uint8Array.from([0x83,0xc0,4,0xc3]);
        new DataView(first.buffer).setUint32(3,n,true);new DataView(first.buffer).setInt32(8,Number(A-(B+12n)),true);
        new DataView(loop.buffer).setInt32(4,Number(C-(A+8n)),true);new DataView(loop.buffer).setInt32(12,-16,true);
        return [{base:B,bytes:first},{base:A,bytes:loop},{base:C,bytes:callee}];
    }
    const prepare=spans=>{const m=new GuestMemory();for(const r of spans)m.map(r.base,4096,READ|WRITE|EXEC,r.bytes);
        m.map(S,4096,READ|WRITE);const r=Array(16).fill(0n);r[4]=S+2048n;m.setState({rip:spans[0].base,registers:r,flags:0x202});return m;};
    async function originals(m,spans){const cache=new Map();for(const r of spans){const c=await E.compile(m,r.base,r.bytes);
        for(const address of c.entryPoints)cache.set(String(address),c);}return cache;}
    for(const n of [1,2,17,64]){
        const spans=inputs(n),left=prepare(spans),right=prepare(spans),plain=await originals(left,spans),graph=await E.compileGraph(right,spans);
        check(graph.linkedGraph&&graph.sourceRanges().length===3,'Graph retains three bounded independent executable spans');
        for(let steps=0;;steps++){
            check(steps<6*n+5,'Linked path terminates within its independent instruction count');
            const l=plain.get(String(left.state().rip));check(!!l,'Baseline executes an admitted original instruction');
            const a=l.run(1),b=graph.run(1),x=left.state(),y=right.state();
            check(x.rip===y.rip&&x.retired===y.retired&&x.flags===y.flags&&x.faultAccess===y.faultAccess&&x.faultAddress===y.faultAddress,
                'Linked budget boundaries preserve exact next PC, flags, retirement and fault state');
            check(x.registers.every((v,i)=>v===y.registers[i])&&x.xmm.every((v,i)=>v===y.xmm[i])&&x.mxcsr===y.mxcsr,
                'Linked calls, returns and interior entries preserve the complete implemented CPU state');
            const stackRight=right.read(S,4096);
            check(left.read(S,4096).every((v,i)=>v===stackRight[i]),'Linked CALL/RET preserves original stack bytes');
            if(a===STATUS.HOST_CALL){check(b===STATUS.HOST_CALL&&y.registers[0]===7n*BigInt(n)&&steps===6*n+3,
                'Original and linked paths reach the real host boundary after the expected work');break;}
            check([STATUS.BUDGET,STATUS.DISPATCH].includes(b),'One-instruction linked execution never fabricates completion');
        }
    }
    const results=[];
    for(const linked of [false,true]){
        const spans=inputs(20000),m=prepare(spans),cache=await originals(m,spans),graph=linked?await E.compileGraph(m,spans):null;
        const samples=[];let calls=0;
        for(let i=0;i<3;i++){
            const r=Array(16).fill(0n);r[4]=S+2048n;m.setState({rip:B,registers:r,flags:0x202});let retired=0,status;
            const start=performance.now();calls=0;
            do{const region=graph||cache.get(String(m.view.getBigUint64(E.ABI.rip,true)));status=region.run(2000);retired+=m.view.getUint32(E.ABI.retired,true);calls++;
                if(calls>120010)throw Error('Authored graph did not finish');}while(status!==STATUS.HOST_CALL);
            samples.push(performance.now()-start);
            check(retired===120003&&m.state().registers[0]===140000n,'Measured path executes every original instruction and result');
        }
        results.push({linked,calls,guestInstructions:120003,samplesMs:samples});
    }
    for(const changed of [0,1,2]){
        const spans=inputs(2),m=prepare(spans),g=await E.compileGraph(m,spans);
        const where=spans[changed].base;m.writeLoader(where,[0x90]);
        check(g.run(100)===STATUS.INVALIDATED&&m.state().retired===0,'Every changed graph island invalidates before executing');
    }
    for(const action of ['protect','unmap']){
        const spans=inputs(2),m=prepare(spans),g=await E.compileGraph(m,spans);
        if(action==='protect')m.protect(A,READ);else m.unmap(A);
        check(g.run(100)===STATUS.INVALIDATED&&m.state().retired===0,'Revoked or unmapped graph islands never execute');
    }
    // Check every byte, including unused padding, all word/tail widths and
    // edits made directly to Wasm storage (without a loader revision hint).
    for(let length=1;length<=33;length++){
        const bytes=new Uint8Array(length).fill(0x90),spans=[{base:B,bytes},{base:A,bytes:Uint8Array.from([0x0f,5])}],m=prepare(spans),g=await E.compileGraph(m,spans);
        const linear=m.pointer(B,EXEC);
        for(let i=0;i<length;i++){
            new Uint8Array(m.memory.buffer)[linear+i]=0xcc;
            check(g.run(0)===STATUS.INVALIDATED&&m.state().retired===0&&m.state().rip===B,
                'Compiled byte validation detects every raw edit before any retirement, including short tails');
            new Uint8Array(m.memory.buffer)[linear+i]=0x90;
        }
        m.memory.grow(1);
        check(g.run(0)===STATUS.BUDGET&&m.state().retired===0,'Compiled checks use current Wasm storage after growth');
        new Uint8Array(m.memory.buffer)[linear+length-1]=0xcc;
        check(g.run(100)===STATUS.INVALIDATED&&m.state().retired===0,'Growth never hides a later raw code edit');
    }
    {
        const m=new GuestMemory(),bytes=Uint8Array.from([0xb8,42,0,0,0,0x0f,5]);
        m.map(B,3,READ|WRITE|EXEC,bytes.slice(0,3));m.map(C,4096,READ|WRITE);
        m.map(B+3n,4,READ|WRITE|EXEC,bytes.slice(3));m.setState({rip:B});
        const g=await E.compile(m,B,bytes);
        for(let i=0;i<bytes.length;i++){
            const at=m.pointer(B+BigInt(i),EXEC);new Uint8Array(m.memory.buffer)[at]^=1;
            check(g.run(100)===STATUS.INVALIDATED&&m.state().retired===0,'Noncontiguous original spans retain exact slow-path byte checks');
            new Uint8Array(m.memory.buffer)[at]^=1;
        }
        check(g.run(100)===STATUS.HOST_CALL&&m.state().registers[0]===42n,'Split executable span still executes original instructions');
    }
    const store=Uint8Array.from([0xc6,0x07,0x90,0xe9,0,0,0,0]);new DataView(store.buffer).setInt32(4,Number(A-(B+8n)),true);
    const modified=[{base:B,bytes:store},{base:A,bytes:Uint8Array.from([0xb8,42,0,0,0,0x0f,5])}],sm=prepare(modified),sr=sm.state().registers;sr[7]=A;sm.setState({rip:B,registers:sr});
    const sg=await E.compileGraph(sm,modified);
    check(sg.run(100)===STATUS.INVALIDATED&&sm.state().retired===1&&sm.state().rip===B+3n&&sm.read(A,1)[0]===0x90,
        'Guest self-modification of another island retires its store and stops before stale target code');
    for(const [destination,overlap] of [[S+256n,false],[A+128n,false],[A-8n,false],[A-4n,true],[A,true],[A+6n,true],[A+7n,false]]){
        const code=Uint8Array.from([0x48,0x89,0x07,0x0f,5]),spans=[{base:B,bytes:code},modified[1]],m=prepare(spans);
        m.map(A-4096n,4096,READ|WRITE);const r=m.state().registers;r[7]=destination;r[0]=0x0102030405060708n;m.setState({rip:B,registers:r});
        const g=await E.compileGraph(m,spans),status=g.run(10);
        check(status===(overlap?STATUS.INVALIDATED:STATUS.HOST_CALL)&&m.state().retired===1&&m.state().rip===B+3n,
            'Store guards distinguish exact code overlaps, range edges, gaps and distant stack data');
    }
    {
        const top=1n<<64n,high=top-16n,m=new GuestMemory(),code=Uint8Array.from([0xc6,0x07,0x90,0x0f,5]),bytes=new Uint8Array(16).fill(0x90);
        m.map(B,4096,READ|WRITE|EXEC,code);m.map(top-4096n,4096,READ|WRITE|EXEC);m.writeLoader(high,bytes);
        const r=Array(16).fill(0n);r[7]=top-1n;m.setState({rip:B,registers:r});
        const g=await E.compileGraph(m,[{base:B,bytes:code},{base:high,bytes}]);
        check(g.run(10)===STATUS.INVALIDATED&&m.state().retired===1&&m.state().rip===B+3n,
            'Code ending at the top of the guest address space retains its store invalidation');
    }
    const gap=[{base:B,bytes:Uint8Array.from([0x90])},{base:A,bytes:Uint8Array.from([0xb8,42,0,0,0])}],gm=prepare(gap),gg=await E.compileGraph(gm,gap);
    check(gg.run(100)===STATUS.DISPATCH&&gm.state().retired===1&&gm.state().rip===B+1n&&gm.state().registers[0]===0n,
        'Fall-through at an island edge dispatches its real next byte, never the next island');
    const bad=inputs(1);bad[2].bytes=Uint8Array.from([0x0f,0x0b]);const bm=prepare(bad),bg=await E.compileGraph(bm,bad);
    check(bg.run(100)===STATUS.UNSUPPORTED&&bm.state().rip===C&&bm.state().retired===5,
        'Unsupported target instruction remains a fatal CPU stop at its original address');
    let rejected=false;try{await E.compileGraph(bm,[{base:B,bytes:[0x90]},bad[1]]);}catch(_){rejected=true;}
    check(rejected,'Graph admission rejects bytes different from executable memory');
    for(const entry of [B-1n,B+1n,B+1000n]){
        const spans=inputs(1),m=prepare(spans);let invalid=false;
        try{await E.compileGraph(m,[{...spans[0],entry},spans[1]]);}catch(_){invalid=true;}
        check(invalid,'Graph roots must name original decoded instructions inside their own spans');
    }
    // A cycle longer than the recent-region window requires independently
    // learned graphs to merge. Its sum/count are derived from the authored
    // arithmetic, not from another translator result.
    const learned=[];
    for(const islands of [20,40]){
    const count=1000,end=0x7fff000000n,chain=inputs(count).slice(0,1);
    const start=chain[0].bytes;new DataView(start.buffer).setInt32(8,Number(A-(B+12n)),true);
    for(let i=0;i<islands;i++){
        const base=A+BigInt(i)*8192n,last=i===islands-1,
            bytes=Uint8Array.from(last?[0x83,0xc0,i+1,0xff,0xc9,0x0f,0x85,0,0,0,0,0xc3]:[0x83,0xc0,i+1,0xe9,0,0,0,0]);
        new DataView(bytes.buffer).setInt32(last?7:4,Number((last?A:base+8192n)-(base+BigInt(last?11:8))),true);
        chain.push({base,bytes});
    }
    for(const linked of [false,true]){
        const m=prepare(chain),stack=new Uint8Array(8);new DataView(stack.buffer).setBigUint64(0,end,true);m.writeLoader(S+2048n,stack);
        const runner=new W.RegionRunner(m,{returnAddress:end,budget:200000,timeoutMs:10000,linkHotRegions:linked}),r=await runner.run();
        check(r.value===BigInt(count*islands*(islands+1)/2)&&r.retired===3+count*(2*islands+1)+1,
            'Observed long-cycle graph preserves the independent arithmetic and instruction count');
        if(linked)check(runner.linkedGraphs>1&&runner.linkedGraphShapes.some(g=>g.sources.length>8),
            'Long cycle actually merges previously linked regions instead of testing only short chains');
        if(linked&&islands===40)check(chain.slice(1).every(s=>runner.cache.get(String(s.base))?.linkedGraph),
            'A hot path larger than one bounded graph still promotes every visited island without starvation');
        learned.push({linked,islands,elapsedMs:r.elapsedMs,slices:r.slices,linkedGraphs:runner.linkedGraphs});
    }
    }
    console.log(JSON.stringify({passed:true,checks,workloads:results,learned,gtaTested:false,nativeAllocation:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
