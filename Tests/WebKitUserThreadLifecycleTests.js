/* Original pinned Win32u thread-exit calls for the bounded virtual USER.
 * Empty USER resource ownership only; no native window/queue cleanup claim. */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'):root.PCWindowsWasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js'):root.PCWindowsUser);
    if(node) {
        module.exports=api;
        if(require.main===module)api.run().then(r=>console.log(JSON.stringify(r)))
            .catch(e=>{console.error(e.stack);process.exitCode=1;});
    } else root.PCWindowsUserThreadLifecycleTests=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(E,W,U) {
    'use strict';
    const USER32=0x50000000n,CODE=0x70000000n,STACK=0x72000000n,TEB=0x73000000n,
        PEB=TEB+0x2000n,PARAMS=TEB+0x3000n,TABLE=0x74000000n,WORKER=0x75000000n,
        SHARED=0x7ffe0000n,GATE=CODE+0x100n,END=CODE+0xff0n,PID=1234n,TID=5678n;
    const names=new Map([[0x133c,'NtUserCallNoParam'],[0x147a,'NtUserInitializeClientPfnArrays'],
        [0x1577,'NtUserSetProcessDpiAwarenessContext'],[0x112d,'NtGdiDdDDIOpenAdapterFromLuid'],
        [0x10df,'NtGdiDdDDICreateDevice']]),word=W.wordBytes,hex=n=>n.toString(16).padStart(16,'0');
    async function run(resource) {
        const started=performance.now();let checks=0,originalCalls=0,originalAttempts=0;
        const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
        const rejects=async(fn,message)=>{let failed=false;try{await fn();}catch(_){failed=true;}check(failed,message);};
        const input=new Uint8Array(resource?await resource('win32u.dll'):require('fs').readFileSync(
            require('path').join(__dirname,'../ThirdParty/build/wine-interpreter-x64/dlls/win32u/x86_64-windows/win32u.dll')));
        const image=new W.PortableImage(input),exports=new Map();
        for(const [id,name] of names) {
            const address=image.export(name),raw=image.raw(Number(address-image.base),8);exports.set(id,address);
            check(input[raw]===0x4c && input[raw+1]===0x8b && input[raw+2]===0xd1 && input[raw+3]===0xb8 &&
                new DataView(input.buffer,input.byteOffset+raw+4,4).getUint32(0,true)===id,
                'Original pinned Win32u export and syscall identity '+name);
        }
        check(U.IDS.callNoParam===0x133c && U.supports(0x133c),'Exact pinned USER cleanup syscall is declared');
        function environment(wineGate) {
            const memory=new E.GuestMemory(512);image.map(memory);
            memory.map(USER32,4096,E.READ,[0x4d,0x5a]);
            memory.map(CODE,4096,E.READ|E.EXEC,new Uint8Array(4096).fill(0xc3));
            memory.map(STACK,65536,E.READ|E.WRITE);memory.map(PEB,4096,E.READ|E.WRITE);
            memory.map(PARAMS,4096,E.READ|E.WRITE);memory.map(TABLE,4096,E.READ|E.WRITE);
            const shared=new Uint8Array(8192);shared[0x308]=wineGate?1:0;shared.set(word(GATE),0x1000);
            memory.map(SHARED,8192,E.READ,shared);
            const put32=(address,value)=>{const b=new Uint8Array(4);new DataView(b.buffer).setUint32(0,value,true);memory.writeLoader(address,b);};
            const get32=address=>new DataView(memory.read(address,4).buffer).getUint32(0,true);
            const newThread=(address,id)=> {
                const b=new Uint8Array(8192),v=new DataView(b.buffer);v.setBigUint64(0x30,address,true);
                v.setBigUint64(0x40,PID,true);v.setBigUint64(0x48,id,true);v.setBigUint64(0x60,PEB,true);
                v.setUint32(0x68,0x12345678,true);memory.map(address,8192,E.READ|E.WRITE,b);
            };
            newThread(TEB,TID);newThread(WORKER,TID+1n);newThread(WORKER+0x10000n,TID+2n);
            memory.writeLoader(PEB+0x20n,word(PARAMS));put32(PARAMS+0xa4n,0x55);put32(PARAMS+0xa8n,3);
            for(const [offset,count] of [[0,17],[0x100,17],[0x200,11]])
                memory.writeLoader(TABLE+BigInt(offset),Array.from({length:count},()=>Array.from(word(CODE+0x200n))).flat());
            const service=new U.UserServices(memory,{user32Base:USER32}),runner=new W.RegionRunner(memory,
                {returnAddress:END,wineGate:wineGate?GATE:null,service:g=>service.call(g),budget:1000,timeoutMs:5000});
            const invoke=async(number,args,teb=TEB)=> {
                const registers=Array(16).fill(0n),rsp=STACK+65536n-40n;registers[4]=rsp;
                for(const [i,r] of [1,2,8,9].entries())registers[r]=args[i]||0n;
                memory.writeLoader(rsp,word(END));memory.setState({rip:exports.get(number),registers,gsBase:teb});
                originalAttempts++;const result=await runner.run();originalCalls++;
                check(result.returned && result.hostCalls===1,'Original wrapper returns through one declared USER boundary');
                return result.value;
            };
            return {memory,service,invoke,put32,get32,newThread,
                life:(code,teb=TEB)=>invoke(0x133c,[BigInt(code)],teb)};
        }
        const routes=[];
        for(const wineGate of [false,true]) {
            const e=environment(wineGate),{memory,service,invoke,life,put32,get32}=e;
            check(await invoke(0x147a,[TABLE,TABLE+0x100n,TABLE+0x200n,USER32])===0n,'Real registration initializes process-owned USER state');
            check(await invoke(0x1577,[0x6010n,0n])===1n,'Process DPI ownership is established before thread cleanup');
            memory.writeLoader(TABLE+0x300n,[...word(0xabcdef0123456789n),...Array(8).fill(0)]);
            check(await invoke(0x112d,[TABLE+0x300n])===0n,'Original D3DKMT adapter is owned by the process');
            const adapter=get32(TABLE+0x308n);memory.writeLoader(TABLE+0x340n,new Uint8Array(64));put32(TABLE+0x340n,adapter);
            check(await invoke(0x10df,[TABLE+0x340n])===0n,'Original D3DKMT device is owned by the process');
            const processState=()=> {
                const s=service.stats();return JSON.stringify({session:s.session,callbacks:s.callbacks,dpiContext:s.dpiContext,
                    adapters:s.adapters,devices:s.devices,registrations:s.registrations,initializations:s.initializations});
            },preserved=processState(),originalTEB=memory.read(TEB,8192);
            check(await life(7)===0n && await life(7)===0n,'Repeated exiting-thread notifications return exact ULONG_PTR zero');
            let s=service.stats();
            check(s.threads.length===1 && s.threadExitCalls===2 && s.threadExitMarks===1 && s.threads[0].exiting &&
                !s.threads[0].detached,'Exit bookkeeping is owned, distinct from detachment, and does not duplicate records');
            // These two client fields belong to original USER32/IMM32, not to
            // the virtual win32u provider. Code8 must leave them for the caller.
            memory.writeLoader(TEB+0x838n,word(0x12345678n));memory.writeLoader(TEB+0x840n,word(0x87654321n));
            const clientBefore=memory.read(TEB+0x838n,16);
            check(await life(8)===0n && await life(8)===0n,'Repeated thread-detach calls return exact ULONG_PTR zero');
            s=service.stats();
            check(s.threadDetachCalls===2 && s.threadDetaches===1 && s.threads[0].detached && !s.threads[0].exiting &&
                memory.read(TEB+0x838n,16).every((b,i)=>b===clientBefore[i]),
                'Detachment is idempotent and preserves caller-owned client_imm/wmchar_data');
            memory.writeLoader(TEB+0x838n,originalTEB.slice(0x838,0x848));
            check(memory.read(TEB,8192).every((b,i)=>b===originalTEB[i]) && processState()===preserved,
                'Thread lifecycle does not modify guest TEB bytes or process resources/registration');
            check(await life(8,WORKER)===0n,'Pinned cleanup permits standalone detach without a preceding exit marker');
            check(await life(7,WORKER+0x10000n)===0n,'A distinct thread can exit independently');
            s=service.stats();
            check(s.threads.length===3 && s.threadDetaches===2 && s.threadExitMarks===2 &&
                s.threads.find(t=>t.teb===hex(WORKER)).detached &&
                s.threads.find(t=>t.teb===hex(WORKER+0x10000n)).exiting,'Distinct TEB/CID ownership and lifecycle states remain separate');
            async function rejectedAtomic(fn,label) {
                const before=JSON.stringify(service.stats());await rejects(fn,label);
                check(JSON.stringify(service.stats())===before && processState()===preserved,'Rejected lifecycle is atomic: '+label);
            }
            for(const code of [0,6,9,0xffffffff])await rejectedAtomic(()=>life(code),'Unsupported Wine-private call code');
            for(const address of [0n,0x79000000n,TEB+1n,(1n<<64n)-8n])
                await rejectedAtomic(()=>life(7,address),'Invalid current TEB pointer');
            const defects=[[0x30,0n],[0x30,WORKER],[0x40,0n],[0x40,PID+1n],[0x40,1n<<32n],
                [0x48,0n],[0x48,1n<<32n],[0x48,TID+5n],[0x60,0n],[0x60,0x79000000n],[0x60,PARAMS]];
            for(const [offset,value] of defects) {
                const address=TEB+BigInt(offset),before=memory.read(address,8);memory.writeLoader(address,word(value));
                await rejectedAtomic(()=>life(7),'Invalid or changed TEB/CID/PEB identity');memory.writeLoader(address,before);
            }
            memory.writeLoader(WORKER+0x48n,word(TID));
            await rejectedAtomic(()=>life(8,WORKER),'Aliased foreign TEB identity');memory.writeLoader(WORKER+0x48n,word(TID+1n));
            // An otherwise valid newly seen thread cannot silently discard
            // unimplemented windows, queues, native pointers or input state.
            const empty=WORKER+0x20000n;e.newThread(empty,TID+3n);
            for(const [offset,bytes] of [...[0,72,80,104,112,120,144,168,176].map(n=>[n,8]),...[40,44,52].map(n=>[n,4])]) {
                const address=empty+0x800n+BigInt(offset);memory.writeLoader(address,word(1n).slice(0,bytes));
                await rejectedAtomic(()=>life(8,empty),'Unsupported USER resource ownership');memory.writeLoader(address,new Uint8Array(bytes));
            }
            memory.protect(empty,E.READ);
            check(await life(8,empty)===0n,'Read-only current TEB is valid for copied-input-only lifecycle bookkeeping');
            memory.protect(empty,E.READ|E.WRITE);
            const snapshot=service.stats();await rejects(()=>{snapshot.threads[0].exiting=false;},'Thread ownership snapshots are immutable');
            check(service.stats().threads[0].exitMarked && get32(TEB+0x68n)===0x12345678 && processState()===preserved,
                'Snapshots, LastError and unrelated process resources remain intact');
            // Bound the lifecycle registry while retaining detached identities
            // to prevent stale or aliased TEB/CID ownership from being reused.
            for(let index=4;index<64;index++) {
                const address=0x78000000n+BigInt(index)*0x10000n;e.newThread(address,TID+BigInt(index));
                check(await life(8,address)===0n,'Bounded distinct thread lifecycle allocation');
            }
            const overflow=0x78000000n+64n*0x10000n;e.newThread(overflow,TID+64n);
            await rejectedAtomic(()=>life(8,overflow),'Full thread lifecycle registry');
            s=service.stats();check(s.threads.length===64 && s.threadWindowsOrQueues===false && s.threadLifecycleOnly,
                'Bounded records do not advertise windows, queues or native cleanup');
            service.close();service.close();s=service.stats();
            check(s.closed && s.threads.length===0 && s.threadDisposals===64 && !s.adapters.length && !s.devices.length &&
                s.session===null && s.callbacks===null && !service.supports(0x133c),'Idempotent provider close releases its lifecycle and process records');
            await rejects(()=>life(7),'Closed provider rejects additional lifecycle calls');
            while(memory.mappings.length)memory.unmap(memory.mappings[0].base);
            check(memory.usage().mappedBytes===0,'Standalone original-wrapper environment releases all mappings');
            routes.push(wineGate?'wine-nt':'syscall');
        }
        return {passed:true,checks,originalCalls,originalAttempts,routes,threadLifecycleOnly:true,threadWindowsOrQueues:false,
            atomicFailures:true,callerOwnedClientDataPreserved:true,processOwnershipPreserved:true,
            graphicsQualified:false,gtaVTested:false,elapsedMs:performance.now()-started};
    }
    return {run};
});
