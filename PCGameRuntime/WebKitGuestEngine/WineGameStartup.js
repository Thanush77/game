/* SPDX-License-Identifier: GPL-2.0-or-later
 * Read-only integration of actual Windows game startup on the Wasm backend.
 * Original executable/DLL bytes and their hashes are preserved. This is a
 * bounded execution attempt; it never declares a frame or gameplay from an
 * entry point, DLL attach or successful component fixture.
 */
(function(root,factory) {
    const node=typeof module==='object'&&module.exports;
    const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,
        node?require('./WindowsRuntime.js'):root.PCWindowsWasm,
        node?require('./WindowsProcess.js'):root.PCWindowsProcess,
        node?require('./WinePreloadedLoader.js'):root.PCWinePreloadedLoader,
        node?require('./WindowsThreads.js'):root.PCWindowsThreads,
        node?require('./WindowsCallbacks.js'):root.PCWindowsCallbacks,
        node?require('./WindowsWindows.js'):root.PCWindowsWindows,
        node?require('./WindowsSections.js'):root.PCWindowsSections,
        node?require('./WindowsProcessInfo.js'):root.PCWindowsProcessInfo,
        node?require('./WindowsChildProcesses.js'):root.PCWindowsChildProcesses,
        node?require('./WindowsPipes.js'):root.PCWindowsPipes,
        node?require('./WindowsBootstrapEvents.js'):root.PCWindowsBootstrapEvents,
        node?require('./WindowsAtoms.js'):root.PCWindowsAtoms,node);
    if(node)module.exports=api;else root.PCWineGameStartup=api;
})(globalThis,function(E,W,P,L,T,C,U,S,I,H,N,B,A,node) {
    'use strict';
    async function digest(b) {
        if(node)return require('crypto').createHash('sha256').update(b).digest('hex');
        return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');
    }
    function captureDialogContext(p,state) {
        const record={rip:state.rip.toString(16),registers:state.registers.map(v=>v.toString(16)),
            stackBytes:[],stackCandidates:[],pointedData:[],readErrors:0,droppedCandidates:0},modules=[...p.modules.values()].slice(0,128);
        // Values only: no guest buffers, modules or process objects escape.
        // These executable stack words are candidates, not a stack unwind.
        for(let at=0;at<4096;at+=256)try{record.stackBytes.push(...p.memory.read(state.registers[4]+BigInt(at),256));}
        catch(_){record.readErrors++;break;}
        const stack=new DataView(Uint8Array.from(record.stackBytes).buffer);
        for(let at=0;at+8<=stack.byteLength;at+=8){const address=stack.getBigUint64(at,true),
            module=modules.find(v=>address>=v.image.base&&address<v.image.base+BigInt(v.image.mappedSize));
            if(!module||p.memory.pointer(address,E.EXEC)<0)continue;
            if(record.stackCandidates.length===64){record.droppedCandidates++;continue;}
            const candidate={offset:at,module:module.name,rva:(address-module.image.base).toString(16)};
            try{candidate.nearbyBytes=Array.from(p.memory.read(address-16n,32,E.EXEC));}catch(_){}
            record.stackCandidates.push(candidate);
        }
        // Preserve bounded values referenced by the original caller. In
        // particular, an error object may contain its status beyond the
        // first cache line. These are pointer candidates, not typed objects.
        const pointers=[...state.registers];
        for(let at=0;at<Math.min(128,stack.byteLength);at+=8)pointers.push(stack.getBigUint64(at,true));
        const seen=new Set();
        for(const address of pointers){
            if(!address||seen.has(address)||record.pointedData.length===16)continue;seen.add(address);
            try{record.pointedData.push({address:address.toString(16),bytes:Array.from(p.memory.read(address,1024))});}catch(_){}
        }
        return record;
    }
    function captureFileRead(memory,args,response) {
        const record={handle:args[0].toString(16),apcContext:args[3].toString(16),
            requestedBytes:Number(args[6]&0xffffffffn),status:response.result};
        try{
            record.byteOffset=args[7]?new DataView(memory.read(args[7],8).buffer).getBigInt64(0,true).toString():null;
            const address=a=>a.toString(16).padStart(16,'0'),output=response.output||[],
                iosb=output.find(o=>o.address===address(args[4])),payload=output.find(o=>o.address===address(args[5]));
            if(iosb?.bytes?.length===16){const count=new DataView(Uint8Array.from(iosb.bytes).buffer).getBigUint64(8,true);
                record.returnedBytes=count.toString();
                if(Array.isArray(payload?.bytes))record.payloadPrefix=payload.bytes.slice(0,Number(count<64n?count:64n));}
        }catch(_){record.observationIncomplete=true;}
        return record;
    }
    function captureReadWriteback(memory,response) {
        // Compare values after HostCallChannel has published the validated
        // reply. A diagnostic keeps no reply/guest views and inspects at most
        // one MiB; larger replies must explicitly report an incomplete check.
        let remaining=1024*1024;
        const record={ranges:[],complete:true,matched:true};
        for(const output of response.output||[]) {
            const expected=output.bytes,count=Math.min(expected.length,remaining),
                range={address:output.address,returnedBytes:expected.length,checkedBytes:0,firstMismatch:null};
            record.ranges.push(range);remaining-=count;
            if(count!==expected.length)record.complete=false;
            try {
                const base=BigInt('0x'+output.address);
                for(let at=0;at<count;at+=4096) {
                    const bytes=memory.read(base+BigInt(at),Math.min(4096,count-at));
                    for(let i=0;i<bytes.length;i++)if(bytes[i]!==expected[at+i]&&range.firstMismatch===null)
                        range.firstMismatch=at+i;
                    range.checkedBytes+=bytes.length;
                }
            }catch(_){range.unreadable=true;record.complete=false;}
            if(range.firstMismatch!==null||range.unreadable)record.matched=false;
        }
        return record;
    }
    class ReadTailObserver {
        constructor(){this.reset(0,0);this.active=false;}
        reset(retired,readIndex){this.startedRetired=retired;this.readIndex=readIndex;this.steps=[];this.dropped=0;this.active=true;}
        observe(p,state,retired) {
            if(!this.active)return;
            if(retired-this.startedRetired>200000){this.active=false;return;}
            const step={retired,rip:state.rip.toString(16),gsBase:state.gsBase.toString(16),
                registers:state.registers.map(v=>v.toString(16))};
            try{step.bytes=Array.from(p.memory.read(state.rip,64,E.EXEC));}catch(_){step.codeUnreadable=true;}
            try{step.stack=Array.from(p.memory.read(state.registers[4],32));}catch(_){step.stackUnreadable=true;}
            // Keep the first128 dispatches as well as the latest128. Error
            // string formatting can otherwise evict the actual failure branch.
            if(this.steps.length===256){this.steps.splice(128,1);this.dropped++;}this.steps.push(step);
        }
        finish(){this.active=false;return {readIndex:this.readIndex,startedRetired:this.startedRetired,
            dropped:this.dropped,steps:this.steps.map(s=>({...s,registers:s.registers.slice(),
                ...(s.bytes?{bytes:s.bytes.slice()}:{}),...(s.stack?{stack:s.stack.slice()}:{})}))};}
    }
    class FileRequestJournal {
        constructor(){this.records=[];this.total=0;this.dropped=0;this.observationErrors=0;}
        push(record){
            record.sequence=this.total++;
            if(this.records.length===256){this.records.splice(128,1);this.dropped++;}
            this.records.push(record);return record;
        }
        stats(){return {total:this.total,retained:this.records.length,dropped:this.dropped,observationErrors:this.observationErrors};}
        snapshot(processId){return {...this.stats(),records:JSON.parse(JSON.stringify(this.records.filter(r=>r.processId===processId)))};}
    }
    function captureServiceTrace(trace){
        if(!trace)return null;
        return {processId:trace.processId,main:trace.main,dropped:trace.dropped,
            calls:JSON.parse(JSON.stringify(trace.calls.slice(-128)))};
    }
    function installFileObservation(p,transport,journal,readTail){
        let pendingRead=null;const handles=new Map(),fileCall=p.files.call.bind(p.files);
        p.files.call=async gate=>{
            pendingRead=null;
            try{
                const result=await fileCall(gate);
                if(pendingRead){
                    try{pendingRead.record.writeback=captureReadWriteback(p.memory,pendingRead.response);}
                    catch(_){pendingRead.record.writebackUnavailable=true;journal.observationErrors++;}
                    readTail.reset(p.scheduler?.retired||0,pendingRead.record.sequence);
                }
                return result;
            }finally{pendingRead=null;}
        };
        p.files.transport=async request=>{
            const number=Number(BigInt('0x'+request.state.registers[0])&0xffffffffn);
            let path=null,args,open;
            try{
                args=W.ntArguments(p.memory,number===0x33?6:number===0x55?11:number===6?9:2,
                    request.kind==='wine-nt'?0x71000100n:null).args;
                if([0x33,0x55,0x3d,0xbe].includes(number)){
                    const object=new DataView(p.memory.read(args[number===0x3d||number===0xbe?0:2],48).buffer),
                        name=new DataView(p.memory.read(object.getBigUint64(16,true),16).buffer),length=name.getUint16(0,true);
                    if(length<=2048&&length%2===0)path=new TextDecoder('utf-16le').decode(p.memory.read(name.getBigUint64(8,true),length));
                }else path=handles.get(args[0].toString(16))??null;
                if(number===0x33||number===0x55)open={access:Number(args[1]&0xffffffffn),
                    sharing:Number(args[number===0x33?4:6]&0xffffffffn),disposition:number===0x33?1:Number(args[7]&0xffffffffn),
                    options:Number(args[number===0x33?5:8]&0xffffffffn)};
            }catch(_){journal.observationErrors++;}
            const response=await transport(request),record={number,path,status:response.result,processId:String(p.processId),open};
            try{
                const success=!(BigInt('0x'+response.result)&0x80000000n);
                if(success&&args&&(number===0x33||number===0x55)){
                    const address=args[0].toString(16).padStart(16,'0'),output=response.output?.find(o=>o.address===address);
                    if(output?.bytes?.length===8){
                        const handle=new DataView(Uint8Array.from(output.bytes).buffer).getBigUint64(0,true).toString(16);
                        record.handle=handle;
                        if(handles.size<1024||handles.has(handle))handles.set(handle,path);else journal.observationErrors++;
                    }
                }else if(success&&args&&number===0xf)handles.delete(args[0].toString(16));
                if(number===6&&args)record.read=captureFileRead(p.memory,args,response);
            }catch(_){journal.observationErrors++;}
            journal.push(record);
            // Every read is observed, including those after journal eviction.
            // Never retain a response after its validated writeback finishes.
            if(number===6)pendingRead={record,response};
            return response;
        };
    }
    function captureImportBindings(p,sites) {
        return sites.slice(0,16).map(site=>{
            const record={symbol:site.symbol,iat:site.address.toString(16)};
            try{
                const target=new DataView(p.memory.read(site.address,8).buffer).getBigUint64(0,true),
                    owner=[...p.modules.values()].find(r=>target>=r.image.base&&target<r.image.base+BigInt(r.image.mappedSize));
                record.target=target.toString(16);record.executable=p.memory.pointer(target,E.EXEC)>=0;
                if(owner){record.module=owner.name;record.rva=(target-owner.image.base).toString(16);}
            }catch(_){record.unreadable=true;}
            return record;
        });
    }
    async function run(resource,transport,{pins,paths,main='gta5.exe',startupLibraries=[],childExecutables=['playgtav.exe'],onStage=()=>{},preflightOnly=false,memoryDiagnostics=null,physicalMemoryBytes=null,cpuVendor='PCGamesWasm!',processorCount=1}={}) {
        if(typeof resource!=='function'||typeof transport!=='function'||typeof onStage!=='function'||
            !pins||!paths||typeof preflightOnly!=='boolean'||memoryDiagnostics!==null&&!(memoryDiagnostics instanceof E.MemoryDiagnostics)||W.moduleName(main)!==main||
            physicalMemoryBytes!==null&&(!Number.isSafeInteger(physicalMemoryBytes)||physicalMemoryBytes<4096||physicalMemoryBytes>1024**4||physicalMemoryBytes%4096)||
            !['PCGamesWasm!','GenuineIntel'].includes(cpuVendor)||!Number.isInteger(processorCount)||processorCount<1||processorCount>8||
            !Array.isArray(startupLibraries)||startupLibraries.length>16||new Set(startupLibraries).size!==startupLibraries.length||
            startupLibraries.some(name=>W.moduleName(name)!==name||!(/\.(dll|asi)$/).test(name))||
            !Array.isArray(childExecutables)||childExecutables.length>3||new Set(childExecutables).size!==childExecutables.length||
            childExecutables.some(name=>W.moduleName(name)!==name||!name.endsWith('.exe')||name===main))throw Error('Pinned owned game inputs required');
        const start=performance.now(),report={scope:'Original Windows game startup through WebKit',passed:false,
            executableAttempted:main,mainEntryStarted:false,stages:[],resources:{},modules:[],
            systemPhysicalMemoryBytes:physicalMemoryBytes,
            virtualCPU:{vendor:cpuVendor,logicalProcessors:processorCount,simultaneousExecutors:1},
            gameFilesModified:false,renderedGameFrame:false,gameplayQualified:false,fpsQualified:false,
            nativeExecutableAllocation:false,completeGameAssetsPresent:false,startupLibraries:[...startupLibraries],childExecutables:[...childExecutables],
            diagnosticExecutionLimits:{instructionBudget:10000000000,timeoutMs:60000,quantum:1024,maximumLinearBytes:1536*1024*1024}};
        let p,session,pipes,atoms,iosDisplaySettings,phase='read original dependency graph',currentModule=main;
        const fileJournal=new FileRequestJournal();
        report.memorySnapshots=[];
        const advance=name=>{phase=name;report.stages.push({name,elapsedMs:performance.now()-start});
            const processes=[...new Set([p,...[...(session?.records.values()||[])].map(r=>r.process)].filter(Boolean))],
                snapshot={phase:name,elapsedMs:performance.now()-start,processes:processes.map(owner=>({
                    processId:String(owner.processId),main:owner.main,state:owner.state,sourceBytes:owner.sourceBytes,
                    imageBytes:[...owner.modules.values()].reduce((n,r)=>n+r.image.bytes.length,0),
                    linearBytes:owner.memory.memory.buffer.byteLength,mappedBytes:owner.memory.usage().mappedBytes,
                    compiledBlocks:owner.procedureCache.size,inventory:owner.memoryInventory()})),
                    memoryDiagnostics:memoryDiagnostics?.snapshot()};
            report.memorySnapshots.push(snapshot);onStage(name,snapshot);};
        const read=async name=>{const b=new Uint8Array(await resource(name));
            if(!/^[0-9a-f]{64}$/.test(pins[name]||'')||await digest(b)!==pins[name])throw Error('Original game input hash changed: '+name);
            report.resources[name]=pins[name];return b;};
        try {
            const schema=await read('apiset.bin'),api=new W.APISetNamespace(schema),sources=new Map(),images=new Map(),dependencies=new Map(),
                queue=[main,'dxgi.dll','d3d11.dll','imm32.dll',...startupLibraries,...childExecutables].map(name=>({name})),symbols=new Set();
            for(let i=0;i<queue.length;i++) {
                if(queue.length>65536)throw Error('Game import graph budget exceeded');
                const item=queue[i],resolved=api.resolve(item.name,item.from||null);
                if(resolved===null)throw Error('Game API-set host missing: '+item.name);
                const name=W.moduleName(resolved===undefined?item.name:resolved);currentModule=name;
                if(item.from&&item.from!==name)dependencies.get(item.from).add(name);
                if(!sources.has(name)) {
                    if(sources.size>=128)throw Error('Game dependency limit exceeded');
                    const bytes=await read(name),image=new W.PortableImage(bytes,{maximumImageBytes:128*1024*1024,roundImageExtent:true});
                    sources.set(name,bytes);images.set(name,image);dependencies.set(name,new Set());
                    for(const binding of image.imports())queue.push({name:binding.library,symbol:binding.symbol,from:name});
                }
                if(item.symbol!==undefined) {
                    const key=name+'!'+typeof item.symbol+':'+item.symbol;if(symbols.has(key))continue;symbols.add(key);
                    const entry=images.get(name).exportEntry(item.symbol);
                    if(entry.forward) {
                        const match=/^([a-zA-Z0-9_.-]+)\.([a-zA-Z0-9_?$@-]+|#[0-9]+)$/.exec(entry.forward);
                        if(!match)throw Error('Invalid forwarded game dependency');
                        const library=/\.(dll|exe|drv|asi)$/i.test(match[1])?match[1]:match[1]+'.dll',
                            symbol=match[2][0]==='#'?Number(match[2].slice(1)):match[2];
                        queue.push({name:library,symbol,from:name});
                    }
                }
            }
            report.admittedSourceBytes=[...sources.values()].reduce((n,b)=>n+b.length,0);
            const sourcePlans=new Map();
            for(const executable of [main,...childExecutables]) {
                const pending=executable===main?[main,'dxgi.dll','d3d11.dll','imm32.dll',...startupLibraries]:[executable],selected=new Set();
                for(let i=0;i<pending.length;i++) {const name=pending[i];if(selected.has(name))continue;
                    if(!sources.has(name))throw Error('Missing planned executable dependency: '+name);
                    selected.add(name);pending.push(...dependencies.get(name));}
                sourcePlans.set(executable,[...sources.keys()].filter(name=>selected.has(name)));
            }
            report.processSourcePlans=[...sourcePlans].map(([name,modules])=>({name,modules:[...modules],bytes:modules.reduce((n,key)=>n+sources.get(key).length,0)}));
            // Parsed preflight copies serve no purpose during execution.
            // Real child launches can reload the same hash-pinned catalog.
            report.releasedPreflightImageBytes=[...images.values()].reduce((n,image)=>n+image.bytes.length,0);
            report.detachedPreflightImageBytes=0;
            for(const image of images.values())report.detachedPreflightImageBytes+=W.releaseOwnedImageBytes(image.bytes);
            images.clear();
            const materializePlan=async executable=>{
                const plan=sourcePlans.get(executable);if(!plan)throw Error('Missing sealed executable plan');
                const modules=[];
                for(const name of plan)modules.push({name,bytes:sources.get(name)||await read(name)});
                return modules;
            };
            report.detachedCatalogBytes=0;
            const releaseInputs=modules=>{
                for(const r of modules)report.detachedCatalogBytes+=W.releaseOwnedImageBytes(r.bytes);
                modules.length=0; // also release references when transfer is unavailable
            };
            const nls={ansi:await read('c_1252.nls'),oem:await read('c_437.nls'),case:await read('l_intl.nls')},
                extraNls=await Promise.all([['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
                    .map(async([name,type,id])=>({type,id,bytes:await read(name)})));
            advance('prepare actual Windows game image and static imports');
            const rootInputs=await materializePlan(main);
            p=new P.WindowsProcess({modules:rootInputs,main,mainBase:0x140000000n,physicalMemoryBytes,cpuVendor,processorCount,
                preload:[...new Set(['dxgi.dll','d3d11.dll','imm32.dll',...startupLibraries])],maximumModules:128,moduleAdmissionLimit:128,
                maximumImageBytes:128*1024*1024,maximumSourceBytes:512*1024*1024,roundImageExtent:true,
                maximumPages:24576,memoryDiagnostics,apiSet:schema,allowImportCycles:true,nls,extraNls,preserveDelayImports:true,
                commandLine:paths[main].slice(4),imagePath:paths[main].slice(4),currentDirectory:'C:\\game\\',
                procedureLimits:{budget:10000000,timeoutMs:60000}});
            // The process constructor copied and owns its admission sources.
            // Future children reload the same pinned catalog instead of
            // retaining a second complete installation during game execution.
            releaseInputs(rootInputs);
            for(const bytes of sources.values())report.detachedCatalogBytes+=W.releaseOwnedImageBytes(bytes);
            sources.clear();
            // Preserve the first failing module identity, without replacing
            // any import/procedure or suppressing a loader validation error.
            const load=p.load.bind(p);p.load=(name,host)=>{try{return load(name,host);}catch(error){if(!error.module)error.module=name;throw error;}};
            p.prepare();report.imagePrepared=true;
            report.processPaths={imagePath:p.imagePath,currentDirectory:p.currentDirectory,commandLine:p.commandLine};
            report.modules=p.order.map(r=>({name:r.name,base:r.image.base.toString(16),size:r.image.size,delayedImports:r.delayedImports.length}));
            if(preflightOnly){report.preflightCompleted=true;return report;}
            report.fileRequests=fileJournal.records;report.dialogs=[];report.libraryRequests=[];report.releasedProcessSourceCopies=[];
            report.executionSamples=[];report.droppedExecutionSamples=0;
            const setup=p=>{
            const mainImage=p.modules.get(p.main).image,watchedImports=mainImage.imports().filter(b=>
                ['GetSystemTimeAsFileTime','GetSystemTimePreciseAsFileTime','ReadFile','LoadLibraryA','LoadLibraryW'].includes(b.symbol))
                .slice(0,16).map(b=>({symbol:b.symbol,address:mainImage.base+BigInt(b.iat)}));
            const importState=()=>({processId:String(p.processId),main:p.main,imports:captureImportBindings(p,watchedImports),
                plugins:[...p.modules.values()].filter(r=>r.name.endsWith('.asi')||r.name==='asiloader.dll').map(r=>{
                    const value={name:r.name,base:r.image.base.toString(16)};
                    try{value.processAttached=!!(new DataView(p.memory.read(r.wineLdr+0x68n,4).buffer).getUint32(0,true)&0x80000);}catch(_){value.flagsUnavailable=true;}
                    return value;
                })});
            p.observeOriginalImports=importState;
            if(!atoms)atoms=new A.AtomNamespace(p.nls.case);p.enableAtoms(atoms);
            pipes.bind(p);
            p.clocks.transport=transport;
            const readTail=new ReadTailObserver();installFileObservation(p,transport,fileJournal,readTail);
            // Image initialization already completed. Permit the executable's
            // real startup loops without removing either execution safeguard.
            const limits=report.diagnosticExecutionLimits;
            // Real game startup needs more than the fixture's64 NT handles.
            // Entries are allocated on demand; guest backing/stack limits stay bounded.
            p.scheduler=new T.WindowsScheduler(p,{quantum:limits.quantum,maximumThreads:32,maximumHandles:4096,
                budget:limits.instructionBudget,timeoutMs:limits.timeoutMs});p.scheduler.cache=p.procedureCache;
            p.bootstrapEvents=new B.BootstrapEvents(p,p.scheduler);
            p.sections=new S.Sections(p);p.processInfo=new I.ProcessInfo(p,{processes:()=>[...session.records.values()]});
            const original=p.service.bind(p);p.service=gate=>{
                const s=p.memory.state(),number=Number(s.registers[0]&0xffffffffn);
                if(pipes.supports(p,number,gate))return pipes.call(p,gate);
                if(session.supports(p,number))return session.call(p,gate);
                if(p.bootstrapEvents.supports(number))return p.bootstrapEvents.call(gate);
                if(p.sections.supports(number))return p.sections.call(gate);
                if(p.processInfo.supports(number))return p.processInfo.call(gate);
                return number===0x49&&!s.registers[10]?p.startup.call(gate):original(gate);
            };
            // Same supported DXMT environment as the qualified renderer. A
            // writable shader cache is not available in this read-only probe;
            // DXMT itself skips it when disabled. No cache call is faked.
            const environment='DXMT_USE_DEFAULT_METAL_CACHE=1\0DXMT_SHADER_CACHE=0\0DXMT_LOG_PATH=none\0\0';
            p.memory.writeLoader(0x7300c000n,Array.from(environment,c=>[c.charCodeAt(0)&255,c.charCodeAt(0)>>8]).flat());
            p.memory.writeLoader(0x730043f0n,W.wordBytes(BigInt(environment.length*2)));
            p.installUnixBridge();
            if(p.modules.has('ws2_32.dll'))p.enableWinsock();
            if(p.modules.has('crypt32.dll'))p.enableCertificateBackend();
            if(p.modules.has('opengl32.dll'))p.enableOpenGLBootstrap();
            if(p.modules.has('user32.dll')){p.enableUser();p.enableDisplay();new C.UserCallbacks(p);new U.WindowServices(p);}
            if(p.modules.has('winemetal.dll')){p.enableMetal(transport);p.metal.enableBufferMapping();p.metal.enableShaderParsing();
                p.metal.enableIOSDisplayQueries(iosDisplaySettings??null);iosDisplaySettings=p.metal.iosDisplaySettings;}
            // Observe original dialog entry points without replacing any
            // function, mutating guest state, or changing their result.
            const dialogs=new Map((p.modules.has('user32.dll')?['MessageBoxA','MessageBoxW','MessageBoxExA','MessageBoxExW']:[])
                .map(name=>[p.resolve('user32.dll',name),name]));
            const libraries=new Map(['LoadLibraryA','LoadLibraryW','LoadLibraryExA','LoadLibraryExW']
                .map(name=>[p.resolve('kernel32.dll',name),name]));
            const text=(address,wide)=>{
                if(!address)return null;
                try{let value='';for(let i=0;i<1024;i++){
                    const b=p.memory.read(address+BigInt(i*(wide?2:1)),wide?2:1),c=b[0]|(wide?b[1]<<8:0);
                    if(!c)return value;value+=String.fromCharCode(c);
                }return value+' [truncated]';}catch(_){return '[unreadable guest string]';}
            };
            let lastSample=-Infinity;
            p.traceInstructionPointer=rip=>{
                // Bounded, read-only observations of actual EXE execution.
                // Register/stack values are not an unwind or a verdict about
                // the game's loop; never substitute results or skip its code.
                const now=performance.now(),needsSample=p.main===main&&p.scheduler?.running&&now-lastSample>=1000;
                if(!needsSample&&!readTail.active&&!libraries.has(rip)&&!dialogs.has(rip))return;
                const state=p.memory.state();
                // Only the short execution window following an actual read,
                // bounded independently by instructions and retained records.
                // This is dispatch evidence, not a full instruction trace.
                if(readTail.active)try{readTail.observe(p,state,p.scheduler?.retired||0);}catch(_){readTail.active=false;}
                if(needsSample){
                    lastSample=now;
                    const sample={processId:String(p.processId),elapsedMs:now-start,retired:p.scheduler.retired,
                        rip:state.rip.toString(16),registers:state.registers.map(v=>v.toString(16))};
                    try{sample.stackBytes=Array.from(p.memory.read(state.registers[4],256));}catch(_){}
                    if(report.executionSamples.length===64){report.executionSamples.shift();report.droppedExecutionSamples++;}
                    report.executionSamples.push(sample);
                }
                const library=libraries.get(state.rip);
                if(library&&report.libraryRequests.length<32)report.libraryRequests.push({function:library,
                    processId:String(p.processId),name:text(state.registers[1],library.endsWith('W')),flags:library.includes('Ex')?Number(state.registers[8]&0xffffffffn):0});
                const name=dialogs.get(state.rip);if(!name||report.dialogs.length>=8)return;
                const dialog={function:name,processId:String(p.processId),text:text(state.registers[2],name.endsWith('W')),
                    caption:text(state.registers[8],name.endsWith('W')),style:Number(state.registers[9]&0xffffffffn),
                    elapsedMs:now-start,retired:p.scheduler?.retired};
                try{dialog.context=captureDialogContext(p,state);}catch(_){dialog.contextUnavailable=true;}
                dialog.afterFileRead=readTail.finish();
                if(!report.dialogs.some(d=>d.processId===dialog.processId)){
                    dialog.fileRequestSnapshot=fileJournal.snapshot(dialog.processId);
                    try{dialog.serviceTrace=captureServiceTrace(p.startupServiceTrace);}catch(_){dialog.serviceTraceUnavailable=true;}
                }
                try{dialog.importState=importState();}catch(_){dialog.importStateUnavailable=true;}
                report.dialogs.push(dialog);
            };
            };
            const initialize=async p=>{
                const modulePaths=new Map([...p.modules.keys()].map(name=>[name,paths[name]])),loader=await new L.PreloadedLoader(p,{modulePaths}).initialize();
                report.releasedProcessSourceCopies.push({processId:String(p.processId),bytes:p.discardPreparedSources()});
                (report.releasedMappedImageCopies??=[]).push({processId:String(p.processId),...p.discardMappedImageSources()});
                for(const name of ['kernel32.dll','user32.dll','dxgi.dll','d3d11.dll',p.main])if(p.modules.has(name)){
                    if(p.processId===1001n)currentModule=name;
                    advance('original dependency attach: '+p.main+' → '+name);await loader.attach(name);
                }
                (report.initializedImportStates??=[]).push(p.observeOriginalImports());
            };
            pipes=new N.Pipes();session=new H.ChildProcesses({createProcess:async config=>{
                if(!(childExecutables.includes(config.main)||config.main===main)||!sourcePlans.has(config.main)||
                    paths[config.main]?.toLowerCase()!==('\\??\\'+config.imagePath).toLowerCase())throw Error('Requested child is outside the sealed executable catalog');
                const retirement=session.retireExitedRoot();
                if(retirement)(report.retiredLauncherAddressSpaces??=[]).push(retirement);
                advance('prepare actual child address space: '+config.main);
                const childInputs=await materializePlan(config.main);
                const child=new P.WindowsProcess({modules:childInputs,main:config.main,physicalMemoryBytes,cpuVendor,processorCount,
                    commandLine:config.commandLine,imagePath:config.imagePath,currentDirectory:config.currentDirectory,
                    processId:config.processId,threadId:config.threadId,maximumModules:128,moduleAdmissionLimit:128,
                    preload:config.main===main?[...new Set(['dxgi.dll','d3d11.dll','imm32.dll',...startupLibraries])]:[],
                    maximumImageBytes:128*1024*1024,maximumSourceBytes:512*1024*1024,roundImageExtent:true,
                    maximumPages:24576,memoryDiagnostics,apiSet:schema,allowImportCycles:true,nls,extraNls,preserveDelayImports:true,
                    procedureLimits:{budget:10000000,timeoutMs:60000}});
                releaseInputs(childInputs);child.prepare();
                setup(child);return child;
            },runProcess:async child=>{
                await initialize(child);child.state='running';advance('execute actual child entry point: '+child.main);
                if(child.main===main)report.mainEntryStarted=true;
                const result=await child.scheduler.run(child.modules.get(child.main).image.base+BigInt(child.modules.get(child.main).image.entry),[]);
                child.state='exited';return result;
            }});
            session.bind(p);setup(p);
            advance('register original Wine modules for the actual game');
            await initialize(p);
            advance('execute actual game entry point');p.state='running';
            const image=p.modules.get(main).image;report.mainEntryStarted=true;
            const result=await p.scheduler.run(image.base+BigInt(image.entry),[]);
            report.execution={...result,value:String(result.value)};p.state='exited';
        }catch(error) {
            if(error instanceof H.ProcessExit){report.rootProcessExit={processId:String(error.processId),exitCode:String(error.exitCode)};
                await session.settle();report.childProcesses=session.stats();}
            else {
            report.error=String(error);report.errorStack=error.stack;report.phase=phase;report.failedModule=error.module||currentModule;
            report.loaderStages=error.loaderStages;report.schedulerState=error.schedulerState;report.callbackState=error.callbackState;
            if(p){const s=p.memory.state();report.cpu={rip:s.rip.toString(16),number:(s.registers[0]&0xffffffffn).toString(16),
                registers:s.registers.map(x=>x.toString(16)),gsBase:s.gsBase.toString(16),faultAddress:s.faultAddress.toString(16)};
                if((s.registers[0]&0xffffffffn)===0x89n)try{
                    const args=W.ntArguments(p.memory,11,s.rip===0x71000100n?0x71000100n:null).args,base=args[8],
                        parameters=new DataView(p.memory.read(base,0x90).buffer),normalized=!!(parameters.getUint32(8,true)&1),
                        string=at=>{const length=parameters.getUint16(at,true),pointer=parameters.getBigUint64(at+8,true);
                            if(length>2048||length%2)throw Error('Bounded child path exceeded');
                            return new TextDecoder('utf-16le').decode(p.memory.read(normalized?pointer:base+pointer,length));};
                    report.requestedChildProcess={imagePath:string(0x60),currentDirectory:string(0x38),
                        processFlags:Number(args[6]&0xffffffffn),threadFlags:Number(args[7]&0xffffffffn),
                        commandLineBytes:parameters.getUint16(0x70,true),normalizedParameters:normalized};
                }catch(e){report.childRequestDiagnostic=String(e);}
                const owner=[...p.modules.values()].find(r=>s.rip>=r.image.base&&s.rip<r.image.base+BigInt(r.image.mappedSize));
                if(owner)report.cpu.module={name:owner.name,rva:(s.rip-owner.image.base).toString(16)};
                try{report.cpu.bytes=Array.from(p.memory.read(s.rip,24));}catch(_){}
                if(!p.busy)p.state='failed';}
            }
        }finally {
            if(p) {
                report.memoryOwnershipBeforeCleanup=[...new Set([p,...[...(session?.records.values()||[])].map(r=>r.process)])]
                    .map(owner=>owner.memoryInventory());
                if(pipes){report.pipeCalls=pipes.calls;report.pipes=pipes.stats();}
                if(session){try{await session.settle();report.childProcessCalls=session.calls;report.childProcesses=session.stats();
                    report.pendingPipeCreates=[];
                    for(const record of session.records.values())if(record.error&&record.fault?.number==='7f')try{
                        const m=record.process.memory,s=m.state(),a=W.ntArguments(m,14,s.rip===0x71000100n?0x71000100n:null).args,
                            object=new DataView(m.read(a[2],48).buffer),descriptor=new DataView(m.read(object.getBigUint64(16,true),16).buffer),length=descriptor.getUint16(0,true);
                        if(length>2048||length%2)throw Error('Bounded pipe name exceeded');
                        report.pendingPipeCreates.push({processId:String(record.process.processId),
                            name:new TextDecoder('utf-16le').decode(m.read(descriptor.getBigUint64(8,true),length)),
                            access:Number(a[1]&0xffffffffn),sharing:Number(a[4]&0xffffffffn),disposition:Number(a[5]&0xffffffffn),options:Number(a[6]&0xffffffffn),
                            pipeType:Number(a[7]&0xffffffffn),readMode:Number(a[8]&0xffffffffn),completionMode:Number(a[9]&0xffffffffn),
                            maximumInstances:Number(a[10]&0xffffffffn),inQuota:Number(a[11]&0xffffffffn),outQuota:Number(a[12]&0xffffffffn)});
                    }catch(e){report.pipeDiagnosticError=String(e);}
                    const failed=report.childProcesses.children.filter(c=>c.error);if(failed.length&&!report.error)report.error='Actual child execution failed: '+failed.map(c=>c.main+': '+c.error).join('; ');
                    await session.close();report.closedChildProcesses=session.stats();}catch(e){report.childCleanupError=String(e);}}
                if(pipes){pipes.close();report.closedPipes=pipes.stats();}
                report.memory=p.memory.usage();report.callbacks=p.userCallbacks?.stats();report.windows=p.windows?.stats();report.display=p.display?.stats();report.atoms=atoms?.stats();
                report.unixCalls=p.unixCalls;report.metalCalls=p.metal?.calls;report.procedures=p.metrics;
                report.bootstrapEventCalls=p.bootstrapEvents?.calls;
                report.sectionCalls=p.sections?.calls;report.sections=p.sections?.stats();report.processInformationCalls=p.processInfo?.calls;
                if(p.scheduler)report.schedulerCalls=p.scheduler.calls;
                if(!p.busy){if(p.state!=='closed'){p.windows?.close();p.userCallbacks?.close();p.close();}
                    report.closedMemory=p.memory.usage();report.closedSections=p.sections?.stats();}
                if(atoms){atoms.close();report.closedAtoms=atoms.stats();}
            }
            if(memoryDiagnostics)report.memoryDiagnostics=memoryDiagnostics.snapshot();
            report.fileRequestStats=fileJournal.stats();report.elapsedMs=performance.now()-start;
        }
        return report;
    }
    return {run,captureDialogContext,captureFileRead,captureReadWriteback,ReadTailObserver,captureImportBindings,
        FileRequestJournal,captureServiceTrace,installFileObservation};
});
