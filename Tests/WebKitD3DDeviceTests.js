/* Owned Wine D3DKMT device records through original pinned win32u exports.
 * This component allocates Windows handles, never a native GPU device. */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'):root.PCWindowsWasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js'):root.PCWindowsUser);
    if(node) {
        module.exports=api;
        if(require.main===module)api.run().then(report=>console.log(JSON.stringify(report))).catch(error=>{
            console.error(error.stack);process.exitCode=1;
        });
    } else root.PCWindowsD3DDeviceTests=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(E,W,U) {
    'use strict';
    const USER32=0x50000000n,CODE=0x70000000n,STACK=0x72000000n,TABLE=0x74000000n,
        SHARED=0x7ffe0000n,GATE=CODE+0x100n,END=CODE+0xff0n,SPLIT=0x75000000n;
    const names=new Map([[U.IDS.openAdapterFromLuid,'NtGdiDdDDIOpenAdapterFromLuid'],
        [U.IDS.closeAdapter,'NtGdiDdDDICloseAdapter'],[U.IDS.createDevice,'NtGdiDdDDICreateDevice'],
        [U.IDS.destroyDevice,'NtGdiDdDDIDestroyDevice']]);
    const dword=value=>{const b=new Uint8Array(4);new DataView(b.buffer).setUint32(0,value,true);return b;};
    async function run(resource) {
        const started=performance.now();let checks=0,originalCalls=0,allocations=0,destroys=0,disposals=0;
        const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
        const rejected=async(fn,message)=>{let failed=false;try{await fn();}catch(_){failed=true;}check(failed,message);};
        const input=resource?await resource('win32u.dll'):new Uint8Array(require('fs').readFileSync(
            require('path').join(__dirname,'../ThirdParty/build/wine-interpreter-x64/dlls/win32u/x86_64-windows/win32u.dll')));
        const image=new W.PortableImage(input),exports=new Map();
        for(const [id,name] of names) {
            const address=image.export(name);exports.set(id,address);
            const raw=image.raw(Number(address-image.base),8);
            check(input[raw]===0x4c && input[raw+1]===0x8b && input[raw+2]===0xd1 && input[raw+3]===0xb8 &&
                new DataView(input.buffer,input.byteOffset+raw+4,4).getUint32(0,true)===id,
                'Original Win32u opcode and exact D3DKMT syscall ID '+name);
        }
        function environment(wineGate) {
            const memory=new E.GuestMemory(256);image.map(memory);
            memory.map(USER32,4096,E.READ,[0x4d,0x5a]);
            memory.map(CODE,4096,E.READ|E.EXEC,new Uint8Array(4096).fill(0xc3));
            memory.map(STACK,65536,E.READ|E.WRITE);memory.map(TABLE,4096,E.READ|E.WRITE);
            const shared=new Uint8Array(8192);shared[0x308]=wineGate?1:0;shared.set(W.wordBytes(GATE),0x1000);
            memory.map(SHARED,8192,E.READ,shared);
            const service=new U.UserServices(memory,{user32Base:USER32}),runner=new W.RegionRunner(memory,
                {returnAddress:END,wineGate:wineGate?GATE:null,service:gate=>service.call(gate),budget:1000,timeoutMs:5000});
            const invoke=async(number,pointer=TABLE)=> {
                const registers=Array(16).fill(0n),rsp=STACK+65536n-40n;
                registers[4]=rsp;registers[1]=pointer;registers[10]=pointer;
                memory.writeLoader(rsp,W.wordBytes(END));memory.setState({rip:exports.get(number),registers});
                const result=await runner.run();
                check(result.returned && result.hostCalls===1,'Original D3DKMT wrapper returns through one owned boundary');
                originalCalls++;return Number(result.value);
            };
            const get32=(address=TABLE)=>new DataView(memory.read(address,4).buffer).getUint32(0,true);
            const put32=(address,value)=>memory.writeLoader(address,dword(value));
            const createDescriptor=(adapter,flags=0)=> {
                const bytes=new Uint8Array(64).fill(0xa5),v=new DataView(bytes.buffer);
                v.setUint32(0,adapter,true);v.setUint32(8,flags,true);memory.writeLoader(TABLE,bytes);return bytes;
            };
            const open=async()=> {
                memory.writeLoader(TABLE,[...W.wordBytes(0xfedcba9876543210n),...Array(8).fill(0xa5)]);
                check(await invoke(U.IDS.openAdapterFromLuid)===W.NT.SUCCESS,'Original wrapper opens a Wine adapter record');
                return get32(TABLE+8n);
            };
            const closeAdapter=async handle=>{put32(TABLE,handle);return invoke(U.IDS.closeAdapter);};
            const destroy=async handle=>{put32(TABLE,handle);return invoke(U.IDS.destroyDevice);};
            return {memory,service,invoke,get32,put32,createDescriptor,open,closeAdapter,destroy};
        }
        check(U.supports(0x10df) && U.supports(0x10f0) && !U.supports(0x10de),
            'Device record service exposes exactly the original declared syscall IDs');
        const routes=[];
        for(const wineGate of [false,true]) {
            const e=environment(wineGate),{memory,service,invoke,get32,put32,createDescriptor}=e;
            const adapter=await e.open(),allHandles=[];
            check(await invoke(U.IDS.createDevice,0n)===W.NT.INVALID_PARAMETER &&
                await invoke(U.IDS.destroyDevice,0n)===W.NT.INVALID_PARAMETER,'NULL device descriptors are INVALID_PARAMETER');
            for(const flag of [0,1,2,4,0xffffffff]) {
                const before=createDescriptor(adapter,flag);
                check(await invoke(U.IDS.createDevice)===W.NT.SUCCESS,'Owned Wine device record accepts the pinned ignored flags');
                const handle=get32(TABLE+12n),after=memory.read(TABLE,64),record=service.stats().devices.find(d=>d.handle===handle);
                allHandles.push(handle);
                check(handle>=0x80000000 && handle<=0xffffffff && new Set(allHandles).size===allHandles.length,
                    'Fresh opaque device handles preserve the full unsigned DWORD domain');
                check(after.every((byte,i)=>i>=12 && i<16 || byte===before[i]),
                    'D3DKMT_CREATEDEVICE publishes only the four hDevice bytes');
                check(record && record.adapter===adapter && record.flags===flag && record.ignoredFlags===flag &&
                    record.nativeGPUResource===false && service.stats().deviceFlagsIgnored && !service.stats().nativeDeviceResources,
                    'Ignored flags and Windows ownership do not claim native GPU or VSync configuration');
                check(await e.destroy(handle)===W.NT.SUCCESS && await e.destroy(handle)===W.NT.INVALID_PARAMETER,
                    'Owned device destroys once and stale handles never succeed');
            }
            check(service.stats().devices.length===0,'Initial device records fully destroyed');
            const foreign=environment(wineGate),foreignAdapter=await foreign.open();
            foreign.createDescriptor(foreignAdapter);
            check(await foreign.invoke(U.IDS.createDevice)===W.NT.SUCCESS,'Separate USER provider owns an independent device');
            const foreignDevice=foreign.get32(TABLE+12n);
            for(const handle of [0,1,0xffffffff,adapter,foreignDevice])
                check(await e.destroy(handle)===W.NT.INVALID_PARAMETER,'Destroy rejects zero, foreign, adapter and arbitrary DWORD handles');
            for(const badAdapter of [0,1,0xffffffff,foreignAdapter,foreignDevice,allHandles[0]]) {
                const before=createDescriptor(badAdapter),allocated=service.stats().deviceAllocations;
                check(await invoke(U.IDS.createDevice)===W.NT.INVALID_PARAMETER &&
                    memory.read(TABLE,64).every((b,i)=>b===before[i]) && service.stats().deviceAllocations===allocated,
                    'Invalid, foreign or wrong-kind adapter creation is atomic');
            }
            check(await foreign.destroy(foreignDevice)===W.NT.SUCCESS,'Foreign owner releases its own record');
            foreign.service.close();
            // Validate only fields Wine actually consumes. The output is
            // WRITE-only and unused union/list/command-buffer fields unmapped.
            memory.map(SPLIT,4,E.READ,dword(adapter));memory.map(SPLIT+8n,4,E.READ,dword(0xffffffff));
            memory.map(SPLIT+12n,4,E.WRITE,new Uint8Array(4).fill(0xa5));
            check(await invoke(U.IDS.createDevice,SPLIT)===W.NT.SUCCESS,
                'Write-only output and inaccessible unused descriptor fields retain the original Wine contract');
            const splitHandle=service.stats().devices.at(-1).handle;
            check(new DataView(memory.read(SPLIT+12n,4,E.WRITE).buffer).getUint32(0,true)===splitHandle,
                'Exact unsigned DWORD handle is published to the write-only output');
            memory.protect(SPLIT+12n,E.READ);
            const splitBefore=memory.read(SPLIT+12n,4),allocated=service.stats().deviceAllocations;
            check(await invoke(U.IDS.createDevice,SPLIT)===W.NT.ACCESS_VIOLATION &&
                memory.read(SPLIT+12n,4).every((b,i)=>b===splitBefore[i]) && service.stats().deviceAllocations===allocated,
                'Read-only device output fails before allocation or publication');
            memory.unmap(SPLIT+12n);
            check(await invoke(U.IDS.createDevice,SPLIT)===W.NT.ACCESS_VIOLATION && service.stats().deviceAllocations===allocated,
                'Missing device output fails atomically');
            memory.unmap(SPLIT+8n);
            check(await invoke(U.IDS.createDevice,SPLIT)===W.NT.ACCESS_VIOLATION,
                'Missing flags input is an explicit guest access violation');
            memory.unmap(SPLIT);
            for(const badPointer of [SPLIT,(1n<<64n)-8n]) {
                check(await invoke(U.IDS.createDevice,badPointer)===W.NT.ACCESS_VIOLATION &&
                    await invoke(U.IDS.destroyDevice,badPointer)===W.NT.ACCESS_VIOLATION,
                    'Unmapped or overflowing device descriptors do not touch records');
            }
            check(await e.closeAdapter(adapter)===W.NT.SUCCESS && service.stats().devices.some(d=>d.handle===splitHandle),
                'Pinned Wine device records survive closing the creating adapter');
            const before=createDescriptor(adapter),oldAllocations=service.stats().deviceAllocations;
            check(await invoke(U.IDS.createDevice)===W.NT.INVALID_PARAMETER &&
                memory.read(TABLE,64).every((b,i)=>b===before[i]) && service.stats().deviceAllocations===oldAllocations,
                'Closed adapter cannot create another device');
            check(await e.destroy(splitHandle)===W.NT.SUCCESS,'Device survives independently and still destroys after adapter close');
            const liveAdapter=await e.open(),live=[];
            for(let i=0;i<16;i++) {
                createDescriptor(liveAdapter);check(await invoke(U.IDS.createDevice)===W.NT.SUCCESS,'Bounded owned device allocation');
                live.push(get32(TABLE+12n));
            }
            const fullBefore=createDescriptor(liveAdapter),fullStats=service.stats();
            check(await invoke(U.IDS.createDevice)===0xc000009a && get32(TABLE+12n)===0xa5a5a5a5 &&
                service.stats().deviceAllocations===fullStats.deviceAllocations && service.stats().devices.length===16 &&
                memory.read(TABLE,64).every((b,i)=>b===fullBefore[i]),'Full device table fails without output or ownership mutation');
            check(await e.destroy(live.shift())===W.NT.SUCCESS,'Release one device table slot');
            createDescriptor(liveAdapter);check(await invoke(U.IDS.createDevice)===W.NT.SUCCESS,'Released table slot can be allocated again');
            const replacement=get32(TABLE+12n);live.push(replacement);
            check(!allHandles.includes(replacement) && replacement!==fullStats.devices[0].handle &&
                new Set([...allHandles,...fullStats.devices.map(d=>d.handle),replacement]).size===allHandles.length+17,
                'Reusing storage never reuses a stale opaque handle');
            const detached=service.stats();let immutable=false;
            try{detached.devices[0].handle=0;}catch(_){immutable=true;}
            check(immutable && service.stats().devices[0].handle!==0,'Device snapshots cannot mutate provider ownership');
            for(const handle of live.slice(0,14))check(await e.destroy(handle)===W.NT.SUCCESS,'Live device cleanup uses exact original wrappers');
            const ending=service.stats();allocations+=ending.deviceAllocations;destroys+=ending.deviceDestroys;
            check(ending.devices.length===2 && ending.lastCall.kind===(wineGate?'wine-nt':'syscall'),
                'Both original NT routes reach device services and leave two records for disposal');
            service.close();service.close();const closed=service.stats();disposals+=closed.deviceDisposals;
            check(closed.closed && !closed.devices.length && !closed.adapters.length && closed.deviceDisposals===2 &&
                !service.supports(U.IDS.createDevice) && !service.supports(U.IDS.destroyDevice),
                'Idempotent provider disposal drops all owned Windows records');
            await rejected(()=>invoke(U.IDS.createDevice),'Disposed provider rejects further device operations');
            routes.push(wineGate?'original Win32u shared-user-data dispatcher':'original Win32u SYSCALL');
        }
        return {passed:true,scope:'owned Wine D3DKMT handle lifecycle, not native GPU allocation',checks,originalCalls,routes,
            allocations,destroys,disposals,descriptorBytes:64,outputOffset:12,outputBytes:4,fullDWORDHandles:true,
            independentAdapterLifetime:true,writeOnlyOutput:true,ignoredFlags:true,atomicFailures:true,
            nativeGPUResources:false,graphicsQualified:false,gtaVTested:false,elapsedMs:performance.now()-started};
    }
    return {run};
});
