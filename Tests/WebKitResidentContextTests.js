// Independent far-branch workload and a real blocked NT wait. A resident
// single-thread CPU may avoid copies, but cannot lose its state or deadline.
'use strict';
const fs=require('fs'),path=require('path'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
    T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    const fixture=process.argv[2];if(!fixture)throw Error('Independent fixture required');
    let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
        root='PCGameRuntime/Fixtures/jit-free-wine-process/',modules=['ntdll.dll','kernelbase.dll','kernel32.dll']
            .map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))}));
    modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(fixture,'child-main.exe')))});
    const samples=[];
    for(const quantum of [1,64]){
        const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:['ntdll.dll','kernelbase.dll','kernel32.dll']}).prepare(),
            m=p.memory,base=0x79000000n,other=base+8192n,n=4000,
            code=new Uint8Array([0x31,0xc0,0xb9,0,0,0,0,0x83,0xc0,3,0xff,0xc9,0x0f,0x84,5,0,0,0,0xe9,0,0,0,0,0xc3]),
            tail=new Uint8Array([0x83,0xc0,4,0xe9,0,0,0,0]);
        new DataView(code.buffer).setUint32(3,n,true);new DataView(code.buffer).setInt32(19,Number(other-(base+23n)),true);
        new DataView(tail.buffer).setInt32(4,Number(base+7n-(other+8n)),true);
        m.map(base,4096,E.READ|E.EXEC,code);m.map(other,4096,E.READ|E.EXEC,tail);
        check(await p.procedure(base)===BigInt(7*n-4),'Initialization-style procedure executes before scheduling');
        const cold=new Set(p.procedureCache.values()).size;
        check(cold>0,'Loader procedure translations exist before main-thread entry');
        let pointerObservations=0,entrySnapshot=null;
        p.traceInstructionPointer=()=>{pointerObservations++;};
        if(quantum===64)p.traceDispatch=state=>{if(state.rip===base)entrySnapshot=state;};
        p.state='running';p.scheduler=new T.WindowsScheduler(p,{quantum,budget:quantum===64?10000000000:100000,timeoutMs:10000});
        let saves=0,restores=0;const save=m.saveContext.bind(m),restore=m.restoreContext.bind(m);
        m.saveContext=()=>{saves++;return save();};m.restoreContext=c=>{restores++;return restore(c);};
        const r=await p.scheduler.run(base,[]);
        check(p.procedureCache.size===0&&p.retiredProcedureRegions===cold&&p.retiredProcedureBytecodeBytes>0,
            'Main entry retires the separate completed procedure cache');
        if(quantum===64)check(p.scheduler.budget===10000000000,'A bounded instruction count above 32 bits is retained exactly');
        check(r.value===BigInt(7*n-4)&&r.retired===6*n,'Far-branch arithmetic/count agrees with its independent closed form');
        check(r.retainedContextQuanta>20&&saves<=3&&restores<=1,'Sole main thread retains its live context across short dispatches');
        check(pointerObservations===r.switches,'Lightweight PC observation covers every dispatch, including the real return boundary');
        if(quantum===64)check(entrySnapshot?.registers[0]===0n&&entrySnapshot.xmm.length===256&&entrySnapshot.gsBase===0x72000000n,
            'Legacy full-state observers retain their independent original entry snapshot');
        const c=p.scheduler.threads[0].context;
        check(new DataView(c.core.buffer,c.core.byteOffset).getBigUint64(0,true)===r.value&&m.state().registers[0]===r.value&&
            m.state().gsBase===0x72000000n,'Final saved context, return value and current thread identity agree');
        samples.push({quantum,elapsedMs:r.elapsedMs,retired:r.retired,saves,restores,retainedContextQuanta:r.retainedContextQuanta});
        check(await p.procedure(base)===BigInt(7*n-4)&&p.procedureCache.size>0,
            'A later guest procedure recompiles and returns the same result after retirement');
        p.scheduler.close();p.scheduler=new T.WindowsScheduler(p,{quantum,budget:100000,timeoutMs:10000});
        const timeout=0x7300d000n; m.writeLoader(timeout,[0xc0,0xb1,0xff,0xff,0xff,0xff,0xff,0xff]);
        const wait=await p.scheduler.run(p.resolve('ntdll.dll','NtDelayExecution'),[0n,timeout]);
        check(wait.value===0n&&wait.idleSleeps>0&&wait.ntCalls.some(c=>c.number===0x34&&c.status===null),
            'A real pending Windows delay leaves resident execution and resumes at its owned NT boundary');
        p.scheduler.close();p.scheduler=new T.WindowsScheduler(p,{quantum,budget:2,timeoutMs:10000});
        let limited;try{await p.scheduler.run(base,[]);}catch(e){limited=e;}
        const d=limited?.schedulerState,ctx=p.scheduler.threads[0].context;
        check(d?.reason==='instruction budget'&&d.retired===2&&d.threads[0].rip===String(base+7n)&&
            new DataView(ctx.core.buffer,ctx.core.byteOffset).getBigUint64(E.ABI.rip,true)===base+7n,
            'Budget failure publishes the exact latest resident PC without retiring another instruction');
        check(!p.busy&&!p.scheduler.running,'Resident executor ownership ends after failure');
        p.state='failed';p.close();check(m.usage().mappedBytes===0,'Resident context does not keep process resources live');
    }
    console.log(JSON.stringify({passed:true,checks,samples,gtaTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
