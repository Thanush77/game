/* Integration witness using the hash-pinned original Wine/DXMT DLLs and
 * authored Windows Metal client. This is not the complete Wine loader. */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,
        node?require('./WindowsRuntime.js'):root.PCWindowsWasm,
        node?require('./WindowsProcess.js'):root.PCWindowsProcess,
        node?require('./WineMetalClear.js'):root.PCWineMetalClear);
    if(node)module.exports=api;else root.PCWineMetalStartup=api;
})(globalThis,function(E,W,P,C) {
    'use strict';
    async function run(resource,transport) {
        const names=['ntdll.dll','kernelbase.dll','kernel32.dll','ucrtbase.dll','winemetal.dll','metal-shader.exe'];
        const modules=await Promise.all(names.map(async name=>({name,bytes:await resource(name)})));
        const nls={ansi:await resource('c_1252.nls'),oem:await resource('c_437.nls'),case:await resource('l_intl.nls')};
        const extraNls=await Promise.all([['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
            .map(async([name,type,id])=>({type,id,bytes:await resource(name)})));
        const p=new P.WindowsProcess({modules,main:'metal-shader.exe',nls,extraNls,preserveDelayImports:true,
            procedureLimits:{budget:1000000,timeoutMs:30000}}).prepare(),stages=[],start=performance.now();
        try {
            p.clocks.transport=transport;await p.initializeNls();p.installUnixBridge();p.enableMetal(transport);
            stages.push('original NLS initialization');
            const main=p.modules.get(p.main),ntdll=p.modules.get('ntdll.dll'),metal=p.modules.get('winemetal.dll');
            // Private entry RVAs are valid only for the exact pinned NTDLL.
            // The staging tools enforce the binary's SHA-256 before this runs.
            for(const [name,rva] of [['WineVersionInitialize',0x69a60],['WineAllocateModule',0x35f20],
                ['WineModuleHash',0x9e420],['WineKernel32Node',0x9e628],['WineNtdllNode',0x9e640]]) {
                const address=main.image.base+BigInt(main.image.exportEntry(name).rva);
                p.memory.read(address,8,E.WRITE);p.memory.writeLoader(address,W.wordBytes(ntdll.image.base+BigInt(rva)));
            }
            if(!(await p.dllMain(ntdll,1)&0xffffffffn))throw Error('Original NTDLL attach failed');
            if(await p.procedure(main.image.export('ProcessBootstrap')))throw Error('Original Wine loader-record bootstrap failed');
            stages.push('original Wine loader-record bootstrap');
            for(const record of p.order.filter(r=>r!==ntdll && r.name!==p.main)) {
                await p.callbacks(record,1);if(!(await p.dllMain(record,1)&0xffffffffn))throw Error('Original attach failed: '+record.name);
                stages.push(record.name+' original process attach');
            }
            const result=await p.procedure(main.image.base+BigInt(main.image.entry));
            const value=name=>new DataView(p.memory.read(main.image.base+BigInt(main.image.exportEntry(name).rva),4).buffer).getUint32(0,true);
            if(result || value('ShaderChecks')!==63 || value('ShaderError') || value('MetalChecks')!==31 || value('MetalQueryChecks')!==15)
                throw Error('Original Wine/DXMT shader witness failed');
            stages.push('original Windows shader library/function workload');
            const call=(name,args=[])=>p.procedure(metal.image.export(name),args);
            // Reuse the platform-specific Metal blob in the independently
            // authored, hash-pinned PE. Do not substitute a native pipeline
            // for the original Windows factory or execute guest native code.
            const shader=modules.find(m=>m.name==='metal-shader.exe').bytes;
            let at=-1;for(let i=0;i+24<=shader.length;i++)if(shader[i]===77 && shader[i+1]===84 && shader[i+2]===76 && shader[i+3]===66){at=i;break;}
            if(at<0)throw Error('Pinned shader client has no Metal blob');
            const length=new DataView(shader.buffer,shader.byteOffset+at,24).getBigUint64(16,true);
            if(!length || length>65536n || BigInt(at)+length>BigInt(shader.length))throw Error('Invalid pinned Metal blob');
            const scratch=0x77000000n,data=scratch+4096n,descriptor=scratch+256n,name=scratch+512n;
            p.memory.map(scratch,4096,3,new Uint8Array(4096),p);
            p.memory.map(data,Math.ceil(Number(length)/4096)*4096,E.READ,shader.slice(at,at+Number(length)),p);
            p.memory.writeLoader(name,new TextEncoder().encode('independentAdd\0'));
            const objects=await call('WMTCopyAllDevices'),gpu=await call('NSArray_object',[objects,0n]);
            // Original eager DXMT startup resources. The provided guest buffer
            // is copied to owned Metal storage; this witness releases it before
            // GPU submissions and does not claim mutable-buffer synchronization.
            const depth=new Uint8Array(16);depth[0]=7;
            p.memory.writeLoader(descriptor,depth);
            const depthState=await call('MTLDevice_newDepthStencilState',[gpu,descriptor]);
            if(!depthState)throw Error('Real depth state creation failed');await call('NSObject_release',[depthState]);
            const sampler=new Uint8Array(32),sv=new DataView(sampler.buffer);
            sv.setFloat32(12,3.4028234663852886e38,true);sv.setUint32(16,1,true);sampler[20]=1;sampler[22]=1;
            p.memory.writeLoader(descriptor,sampler);
            const samplerState=await call('MTLDevice_newSamplerState',[gpu,descriptor]);
            if(!samplerState)throw Error('Real sampler creation failed');await call('NSObject_release',[samplerState]);
            const bufferData=0x77100000n,bufferBytes=65536;
            p.memory.map(bufferData,bufferBytes,3,Uint8Array.from({length:bufferBytes},(_,i)=>(i*37+13)&255),p);
            p.memory.writeLoader(descriptor,[...W.wordBytes(BigInt(bufferBytes)),...W.wordBytes(0x101n),...W.wordBytes(bufferData),...W.wordBytes(0n)]);
            const buffer=await call('MTLDevice_newBuffer',[gpu,descriptor]);
            if(!buffer)throw Error('Real provided-backing buffer creation failed');
            await call('NSObject_release',[buffer]);p.memory.unmap(bufferData);
            await call('MTLDevice_setShouldMaximizeConcurrentCompilation',[gpu,1n]);
            const dispatch=await call('DispatchData_alloc_init',[data,length]);
            const library=await call('MTLDevice_newLibrary',[gpu,dispatch,scratch]);
            if(!library || new DataView(p.memory.read(scratch,8).buffer).getBigUint64(0,true))throw Error('Original Windows pipeline library failed');
            await call('NSObject_release',[dispatch]);
            const fn=await call('MTLLibrary_newFunction',[library,name]);if(!fn)throw Error('Original compute function failed');
            p.memory.writeLoader(descriptor,[...W.wordBytes(fn),...Array(24).fill(0)]);
            const pipeline=await call('MTLDevice_newComputePipelineState',[gpu,descriptor,scratch]);
            if(!pipeline || new DataView(p.memory.read(scratch,8).buffer).getBigUint64(0,true))throw Error('Real compute pipeline creation failed');
            await call('NSObject_release',[fn]);await call('NSObject_release',[library]);
            await call('NSObject_retain',[pipeline]);await call('NSObject_release',[pipeline]);await call('NSObject_release',[pipeline]);
            const q=await call('MTLDevice_newCommandQueue',[gpu,32n]),event=await call('MTLDevice_newSharedEvent',[gpu]);
            if(!q || !event || await call('MTLSharedEvent_signaledValue',[event])!==0n)throw Error('Real event/queue creation failed');
            const outer=await call('NSAutoreleasePool_alloc_init'),inner=await call('NSAutoreleasePool_alloc_init');
            if(!outer || !inner || outer===inner)throw Error('Thread-owned pools failed');
            const cmd=await call('MTLCommandQueue_commandBuffer',[q]);if(!cmd)throw Error('Pool-owned command buffer failed');
            // An explicit retain survives the real guest pool's drain. The
            // original native command signals an actual MTLSharedEvent.
            await call('NSObject_retain',[cmd]);await call('NSObject_release',[inner]);
            await call('MTLCommandBuffer_encodeSignalEvent',[cmd,event,7n]);await call('MTLCommandBuffer_commit',[cmd]);
            let completed=0n;
            for(let poll=0;poll<64;poll++) {
                completed=await call('MTLCommandBuffer_status',[cmd]);if(completed===4n || completed===5n)break;
                await new Promise(resolve=>setTimeout(resolve,10));
            }
            const signaled=await call('MTLSharedEvent_signaledValue',[event]);
            if(completed!==4n || signaled!==7n)throw Error('Real GPU event did not complete');
            await call('NSObject_release',[cmd]);await call('NSObject_release',[outer]);
            await call('NSObject_release',[event]);await call('NSObject_release',[q]);await call('NSObject_release',[objects]);
            p.memory.unmap(scratch,p);p.memory.unmap(data,p);
            stages.push('original Windows compute pipeline and thread-owned pools');
            stages.push('original Windows GPU shared event signals after real command completion');
            const clear=await C.run(p);stages.push('original Windows wrappers render offscreen GPU clear');
            // Reach a real GPU command queue through the same original DLL.
            // An empty completed command is not a rendered frame.
            const array=await call('WMTCopyAllDevices'),count=await call('NSArray_count',[array]);
            if(!count)throw Error('No real Metal device');
            const device=await call('NSArray_object',[array,0n]),queue=await call('MTLDevice_newCommandQueue',[device,2n]);
            if(!queue)throw Error('Native command queue creation failed');
            const deviceMetadata={registryID:String(await call('MTLDevice_registryID',[device])),
                workingSet:String(await call('MTLDevice_recommendedMaxWorkingSetSize',[device])),
                allocated:String(await call('MTLDevice_currentAllocatedSize',[device])),
                bc:Number(await call('MTLDevice_supportsBCTextureCompression',[device])),
                unified:Number(await call('MTLDevice_hasUnifiedMemory',[device])),families:{},samples:{}};
            for(const f of [1001,1008,2001,2002])deviceMetadata.families[f]=Number(await call('MTLDevice_supportsFamily',[device,BigInt(f)]));
            for(const n of [0,1,2,4,8,255])deviceMetadata.samples[n]=Number(await call('MTLDevice_supportsTextureSampleCount',[device,BigInt(n)]));
            const versionOutput=0x7300e980n;
            await call('WMTGetOSVersion',[versionOutput,versionOutput+8n,versionOutput+16n]);
            const versions=new DataView(p.memory.read(versionOutput,24).buffer);
            deviceMetadata.osVersion=Array.from({length:3},(_,i)=>Number(versions.getBigUint64(i*8,true)));
            if(BigInt(deviceMetadata.workingSet)<=0n || deviceMetadata.samples[1]!==1 || deviceMetadata.samples[0]!==0 ||
                deviceMetadata.samples[255]!==0 || [deviceMetadata.bc,deviceMetadata.unified,...Object.values(deviceMetadata.families),
                    ...Object.values(deviceMetadata.samples)].some(v=>v!==0 && v!==1))throw Error('Invalid native device properties');
            await call('NSObject_release',[array]);
            const command=await call('MTLCommandQueue_commandBuffer',[queue]);if(!command)throw Error('Native command buffer creation failed');
            await call('MTLCommandBuffer_commit',[command]);let status;
            for(let poll=0;poll<64;poll++) {
                status=await call('MTLCommandBuffer_status',[command]);if(status===4n || status===5n)break;
                await new Promise(resolve=>setTimeout(resolve,10));
            }
            if(status!==4n)throw Error('Real GPU command did not complete');
            await call('NSObject_release',[command]);await call('NSObject_release',[queue]);
            stages.push('original Windows wrappers commit and observe real GPU completion');
            return {passed:true,stages,elapsedMs:performance.now()-start,modules:names,
                originalCRTInitialized:true,shaderChecks:value('ShaderChecks'),metalChecks:value('MetalChecks'),
                metalQueryChecks:value('MetalQueryChecks'),gpuCommandStatus:Number(status),
                metalCalls:p.metal.calls,clockCalls:p.clocks.calls,procedures:p.metrics,
                clear,deviceMetadata,computePipelineCreated:true,threadOwnedPools:true,gpuEventValue:Number(signaled),
                startupResourceFactories:true,mutableBufferSynchronization:false,
                fullWineLoader:false,renderedFrame:false,gtaVTested:false};
        } catch(error) {
            error.startupStages=stages;error.guestState=p.memory.state();throw error;
        } finally {p.close();}
    }
    return {run};
});
