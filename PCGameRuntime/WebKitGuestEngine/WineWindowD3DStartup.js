/* Isolated compatibility diagnostic for pinned, original Wine/DXMT libraries.
 * Creates an actual D3D11 device; does not render a game or qualify frame rate.
 * The iOS shader library must run on an iOS Metal device, not a Mac driver. */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,
        node?require('./WindowsRuntime.js'):root.PCWindowsWasm,
        node?require('./WindowsProcess.js'):root.PCWindowsProcess,
        node?require('./WinePreloadedLoader.js'):root.PCWinePreloadedLoader,
        node?require('./WindowsThreads.js'):root.PCWindowsThreads,
        node?require('./WindowsMetal.js'):root.PCWindowsMetal,
        node?require('./WindowsCallbacks.js'):root.PCWindowsCallbacks,
        node?require('./WindowsWindows.js'):root.PCWindowsWindows,node);
    if(node)module.exports=api;else root.PCWineWindowD3DStartup=api;
})(globalThis,function(E,W,P,L,T,M,C,U,node) {
    'use strict';
    async function digest(bytes) {
        if(node)return require('crypto').createHash('sha256').update(bytes).digest('hex');
        if(!globalThis.crypto?.subtle)throw Error('Original D3D resource verification unavailable');
        return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
    }
    async function run(resource,transport,{pins,onStage=()=>{},shaderParsing=true,shaderCompilation=false,shaderLibraries=false,texturedFrame=true}={}) {
        if(typeof resource!=='function' || typeof transport!=='function' || typeof onStage!=='function' ||
            !pins || typeof pins!=='object')throw Error('Pinned D3D diagnostic inputs required');
        if(typeof shaderParsing!=='boolean'||typeof shaderCompilation!=='boolean'||typeof shaderLibraries!=='boolean'||typeof texturedFrame!=='boolean'||(shaderCompilation&&!shaderParsing)||(shaderLibraries&&!shaderCompilation)||(texturedFrame&&(!shaderParsing||shaderCompilation||shaderLibraries)))throw Error('Explicit shader mode required');
        if(!texturedFrame||!shaderParsing||shaderCompilation||shaderLibraries)throw Error('Combined window/textured diagnostic requires its exact fixture mode');
        const start=performance.now(),report={shaderParsing,shaderCompilation,shaderLibraries,texturedFrame,passed:false,scope:'Original USER32 window and Wine/DXMT offscreen textured draw in one process',
            stages:[],resources:{},modules:[],gtaVTested:false,renderedFrame:false,
            fullDynamicLoader:false,nativeExecutableAllocation:false},sources=new Map();
        let p,loader,stage='verify original resources';
        const advance=name=>{stage=name;report.stages.push({name,elapsedMs:performance.now()-start});onStage(name);};
        const read=async name=> {
            const bytes=new Uint8Array(await resource(name)),pin=pins[name];
            if(typeof pin!=='string' || !/^[0-9a-f]{64}$/.test(pin) || await digest(bytes)!==pin)
                throw Error('Original D3D resource hash changed: '+name);
            report.resources[name]=pin;return bytes;
        };
        try {
            const schema=await read('apiset.bin'),api=new W.APISetNamespace(schema),
                queue=['d3d-main.exe','dxgi.dll','d3d11.dll','imm32.dll'];
            for(let i=0;i<queue.length;i++) {
                const name=W.moduleName(queue[i]);if(sources.has(name))continue;
                if(sources.size>=32)throw Error('Original D3D dependency limit exceeded');
                const bytes=await read(name);sources.set(name,bytes);
                for(const binding of new W.PortableImage(bytes).imports()) {
                    const host=api.resolve(binding.library,name);
                    if(host===null)throw Error('Original API-set target unavailable');
                    queue.push(host===undefined?binding.library:host);
                }
            }
            const nls={ansi:await read('c_1252.nls'),oem:await read('c_437.nls'),case:await read('l_intl.nls')},
                extraNls=await Promise.all([['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
                    .map(async([name,type,id])=>({type,id,bytes:await read(name)})));
            advance('prepare original dependency graph');
            p=new P.WindowsProcess({modules:[...sources].map(([name,bytes])=>({name,bytes})),main:'d3d-main.exe',
                preload:['dxgi.dll','d3d11.dll','imm32.dll'],maximumModules:32,maximumPages:2048,
                apiSet:schema,allowImportCycles:true,nls,extraNls,preserveDelayImports:true,
                procedureLimits:{budget:10000000,timeoutMs:60000}}).prepare();
            p.clocks.transport=transport;
            report.fileRequests=[];
            p.files.transport=request=> {
                const number=Number(BigInt('0x'+request.state.registers[0])&0xffffffffn);
                if(report.fileRequests.length<32) {
                    const entry={number,kind:request.kind};
                    // Diagnostic copied bytes only; never dereference guest/native
                    // pointers or change the real file service's return value.
                    if(number===0x3d && request.input.length===3)
                        entry.path=new TextDecoder('utf-16le').decode(Uint8Array.from(request.input[2].bytes));
                    report.fileRequests.push(entry);
                }
                return transport(request);
            };
            const service=p.service.bind(p);
            p.service=gate=> {
                const s=p.memory.state();
                if(Number(s.registers[0]&0xffffffffn)===0x49 && !s.registers[10])return p.startup.call(gate);
                return service(gate);
            };
            report.modules=p.order.map(r=>({name:r.name,base:r.image.base.toString(16)}));
            // This diagnostic has no console handles or writable log files.
            // The original runtime returns INVALID_HANDLE for its NULL stdout.
            const environment='DXMT_USE_DEFAULT_METAL_CACHE=1\0DXMT_SHADER_CACHE=0\0DXMT_LOG_PATH=none\0\0';
            p.memory.writeLoader(0x7300c000n,Array.from(environment,c=>[c.charCodeAt(0)&255,c.charCodeAt(0)>>8]).flat());
            p.memory.writeLoader(0x730043f0n,W.wordBytes(BigInt(environment.length*2)));
            p.installUnixBridge();p.enableUser();new C.UserCallbacks(p);new U.WindowServices(p);p.enableMetal(transport);
            if(texturedFrame)p.metal.enableBufferMapping();
            if(shaderParsing)p.metal.enableShaderParsing();
            advance('original Wine module registration');
            const modulePaths=new Map([...p.modules.keys()].filter(name=>name.endsWith('.dll'))
                .map(name=>[name,'\\??\\C:\\windows\\system32\\'+name]));
            loader=await new L.PreloadedLoader(p,{modulePaths}).initialize();
            for(const name of ['kernel32.dll','dxgi.dll','d3d11.dll']) {
                advance(name+' original dependency/TLS/DllMain attach');await loader.attach(name);
            }
            advance('original D3D11 device creation');p.state='running';
            p.scheduler=new T.WindowsScheduler(p,{quantum:1024,budget:10000000,timeoutMs:60000});p.scheduler.cache=p.procedureCache;
            const execution=await p.scheduler.run(p.modules.get(p.main).image.base+BigInt(p.modules.get(p.main).image.entry),[]);
            p.state='exited';report.execution={...execution,value:String(execution.value)};
            report.clientResult=String(execution.value);
        } catch(error) {
            report.error=String(error);report.stage=stage;
            if(error.schedulerState)report.schedulerState=error.schedulerState;
            if(p) {
                const s=p.memory.state();report.cpu={rip:s.rip.toString(16),registers:s.registers.map(v=>v.toString(16)),
                    faultAddress:s.faultAddress.toString(16)};
                try{report.cpu.bytes=Array.from(p.memory.read(s.rip,24));}catch(_){}
                if(s.registers[10]===M.TOKEN){
                    report.stoppedMetalOperation=Number(s.registers[2]&0xffffffffn);
                    if(report.stoppedMetalOperation===18){
                        try{
                            const a=new DataView(p.memory.read(s.registers[8],24).buffer),
                                descriptor=a.getBigUint64(8,true),b=new DataView(p.memory.read(descriptor,32).buffer);
                            report.stoppedBufferRequest={device:a.getBigUint64(0,true).toString(16),
                                descriptor:descriptor.toString(16),length:b.getBigUint64(0,true).toString(),
                                options:b.getBigUint64(8,true).toString(16),memory:b.getBigUint64(16,true).toString(16),
                                gpuAddress:b.getBigUint64(24,true).toString(16)};
                        }catch(_){}
                    }
                }
                if(!p.busy)p.state='failed';
            }
        } finally {
            if(p) {
                report.memory=p.memory.usage();report.procedures=p.metrics;report.metalCalls=p.metal?.calls;
                report.callbacks=p.userCallbacks?.stats();report.windows=p.windows?.stats();
                report.startupCalls=p.startup.calls;report.unixCalls=p.unixCalls;
                if(p.user)report.virtualUser=p.user.stats();
                if(p.scheduler){report.schedulerCalls=p.scheduler.calls;report.threads=p.scheduler.threads.map(t=>
                    ({id:String(t.id),state:t.state,phase:t.phase,startAddress:String(t.startAddress)}));}
                try {
                    const main=p.modules.get(p.main).image,client=report.originalClient={};
                    if(texturedFrame){
                        report.windowClient={};
                        for(const name of ['Stage','Error','CallbackMask']) {
                            const e=main.exportEntry('WindowD3D'+name);
                            report.windowClient[name]=new DataView(p.memory.read(main.base+BigInt(e.rva),4).buffer).getUint32(0,true);
                        }
                        for(const name of ['Stage','Checks','FailedStage','Error','HRESULT','FailedHRESULT','FeatureLevel','Width','Height','PixelsChecked','PixelMismatch',
                            'PixelHash','ExpectedHash','ExpectedPixel','FirstMismatchX','FirstMismatchY','FirstMismatchPixel','RowPitch','DepthPitch','DrawCalls',
                            'CleanupStep','ContextReferencesLeft','DeviceReferencesLeft','ReturnValue']){
                            const entry=main.exportEntry('TexturedFrame'+name);if(entry.forward)throw Error('Forwarded textured diagnostic data');
                            client[name]=new DataView(p.memory.read(main.base+BigInt(entry.rva),4).buffer).getUint32(0,true);
                        }
                        const pixels=main.exportEntry('TexturedFramePixels');if(pixels.forward)throw Error('Forwarded pixel diagnostic data');
                        const bytes=p.memory.read(main.base+BigInt(pixels.rva),1024),view=new DataView(bytes.buffer);
                        report.actualPixels=Array.from({length:256},(_,i)=>view.getUint32(i*4,true));
                        report.realD3DDeviceCreated=client.FeatureLevel===0xa000&&(client.Checks&16)!==0;
                        report.realD3DShadersCreated=report.realD3DDeviceCreated&&(client.Checks&96)===96;
                        report.renderedFrame=client.Stage===19&&client.Checks===0xffffe&&client.HRESULT===0&&client.FailedStage===0&&client.ReturnValue===0&&
                            client.Width===16&&client.Height===16&&client.PixelsChecked===256&&client.PixelMismatch===0&&client.DrawCalls===1&&
                            client.PixelHash===0x39db7fc5&&client.ExpectedHash===0x39db7fc5&&client.ExpectedPixel===0xff0000ff&&
                            report.actualPixels.every(x=>x===0xff0000ff)&&client.CleanupStep===8&&client.DeviceReferencesLeft===0;
                        report.passed=!report.error&&report.clientResult==='0'&&report.renderedFrame&&report.windowClient.Stage===4&&report.windowClient.CallbackMask===255&&
                            report.windows.created===1&&report.windows.destroyed===1&&!report.windows.windows&&!report.windows.classes&&!report.windows.queuedMessages&&!report.windows.disposals&&
                            report.callbacks.completed>0&&!report.callbacks.activeDepth;
                    }else{
                    for(const name of ['Stage','Checks','Error','HRESULT','FeatureLevel','Factory','Device','Context',...(shaderParsing?['VertexShader','PixelShader']:[]),...(shaderCompilation?['CompiledShaders']:[]),...(shaderLibraries?['CompiledLibraries','CompiledFunctions','CompiledBytes','CompiledPipeline']:[])]) {
                        const entry=main.exportEntry('D3DProcess'+name),wide=['Factory','Device','Context','VertexShader','PixelShader'].includes(name);
                        if(entry.forward)throw Error('Forwarded D3D diagnostic data');
                        const v=new DataView(p.memory.read(main.base+BigInt(entry.rva),wide?8:4).buffer);
                        client[name]=wide?v.getBigUint64(0,true).toString(16):v.getUint32(0,true);
                    }
                    report.realD3DDeviceCreated=client.Stage===(shaderLibraries?11:shaderCompilation?9:shaderParsing?8:5) && client.Checks===(shaderLibraries?1023:shaderCompilation?255:shaderParsing?127:31) &&
                        client.FeatureLevel===0xa000 && client.HRESULT===0 && BigInt('0x'+client.Device)!==0n &&
                        BigInt('0x'+client.Context)!==0n;
                    report.realD3DShadersCreated=shaderParsing && report.realD3DDeviceCreated && BigInt('0x'+client.VertexShader)!==0n && BigInt('0x'+client.PixelShader)!==0n;
                    report.realOriginalShadersCompiled=shaderCompilation&&client.CompiledShaders===2;
                    report.realCompiledShaderPipeline=shaderLibraries&&client.CompiledLibraries===2&&client.CompiledFunctions===2&&client.CompiledBytes>0&&client.CompiledPipeline===1;
                    report.passed=!report.error && report.clientResult==='0' && report.realD3DDeviceCreated && (!shaderParsing||report.realD3DShadersCreated) && (!shaderCompilation||report.realOriginalShadersCompiled) && (!shaderLibraries||report.realCompiledShaderPipeline);
                    }
                }catch(error){report.clientDiagnosticError=String(error);report.passed=false;}
                if(!p.busy){p.windows?.close();p.userCallbacks?.close();p.close();report.closedMemory=p.memory.usage();
                    if(p.user)report.closedVirtualUser=p.user.stats();}
            }
            report.elapsedMs=performance.now()-start;
        }
        return report;
    }
    return {run};
});
