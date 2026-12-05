/* Original Wine API-set and canonical preloaded-module lookup regression.
 * No filesystem DLL loading, fabricated HMODULE or native executable memory. */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'):root.PCWindowsWasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'):root.PCWindowsProcess,
        node?require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'):root.PCWinePreloadedLoader);
    if(node) {
        module.exports=api;
        if(require.main===module)api.run(null,{expectCanonical:!process.argv.includes('--baseline')})
            .then(report=>console.log(JSON.stringify(report))).catch(error=>{console.error(error.stack);process.exitCode=1;});
    } else root.PCWindowsApiSetModuleLookupTests=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(E,W,P,L) {
    'use strict';
    const SCRATCH=0x7300e000n,DESCRIPTOR=SCRATCH+0x400n,OUTPUT=SCRATCH+0x500n,
        CONTRACT='api-ms-win-core-synch-l1-2-0.dll',CANONICAL='C:\\windows\\system32\\kernelbase.dll';
    const utf16=value=>Uint8Array.from(Array.from({length:value.length},(_,i)=>
        [value.charCodeAt(i)&255,value.charCodeAt(i)>>8]).flat());
    async function run(resource,{expectCanonical=true}={}) {
        const start=performance.now();let checks=0,originalCalls=0,counter=1000000n,report;
        const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},observations=[],fileRequests=[];
        const read=resource || (async name=> {
            const fs=require('fs'),path=require('path'),base=path.join(__dirname,'..');let file;
            if(name==='process.exe')file=path.join(base,'PCGameRuntime/Fixtures/jit-free-wine-process/process-main.exe');
            else if(name==='apiset.bin')file=path.join(base,'PCGameRuntime/Fixtures/jit-free-wine-d3d',name);
            else if(name.endsWith('.nls'))file=path.join(base,'ThirdParty/downloads/madeira/wine/nls',name);
            else file=path.join(base,'PCGameRuntime/Fixtures/jit-free-wine-process',name);
            return new Uint8Array(fs.readFileSync(file));
        });
        const schema=new Uint8Array(await read('apiset.bin'));
        check(new W.APISetNamespace(schema).resolve(CONTRACT,'kernel32.dll')==='kernelbase.dll',
            'Pinned original API-set schema resolves synchronization contract to kernelbase');
        const modules=await Promise.all(['process.exe','ntdll.dll','kernelbase.dll','kernel32.dll']
            .map(async name=>({name,bytes:new Uint8Array(await read(name))})));
        const nls={ansi:await read('c_1252.nls'),oem:await read('c_437.nls'),case:await read('l_intl.nls')},
            extraNls=await Promise.all([['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
                .map(async([name,type,id])=>({type,id,bytes:await read(name)})));
        const p=new P.WindowsProcess({modules,main:'process.exe',apiSet:schema,nls,extraNls,
            procedureLimits:{budget:1000000,timeoutMs:30000}}).prepare();
        const requestReply=(request,status,values=[])=>({version:1,id:request.id,handled:true,
            result:BigInt(status).toString(16).padStart(16,'0'),output:request.output.map((r,i)=>
                ({address:r.address,bytes:values[i]||[]}))});
        p.clocks.transport=request=> {
            const number=Number(BigInt('0x'+request.state.registers[0]));
            if(number!==0x31 && number!==0x5a)throw Error('Unexpected original lookup clock operation');
            const value=number===0x31?++counter:BigInt(Date.now())*10000n+116444736000000000n;
            return requestReply(request,0,request.output.map((_,i)=>Array.from(W.wordBytes(i?10000000n:value))));
        };
        p.files.transport=request=> {
            const number=Number(BigInt('0x'+request.state.registers[0]));
            fileRequests.push({number,kind:request.kind,inputAddresses:request.input.map(r=>r.address),
                names:request.input.filter(r=>r.bytes.length>16 && r.bytes.length%2===0).map(r=>
                    new TextDecoder('utf-16le').decode(Uint8Array.from(r.bytes)))
                    .filter(name=>name.startsWith('\\??\\C:\\'))});
            // Deliberate missing-file response, never an invented mapped DLL.
            return requestReply(request,request.input.length?0xc0000034:W.NT.ACCESS_VIOLATION);
        };
        const call=async(name,args)=>{originalCalls++;return p.procedure(p.resolve(name[0],name[1]),args);};
        const word=address=>new DataView(p.memory.read(address,8).buffer).getBigUint64(0,true);
        const wide=name=>{p.memory.writeLoader(SCRATCH,utf16(name+'\0'));return SCRATCH;};
        try {
            p.installUnixBridge();
            const modulePaths=new Map([...p.modules.keys()].filter(name=>name.endsWith('.dll'))
                .map(name=>[name,'\\??\\C:\\windows\\system32\\'+name]));
            const loader=await new L.PreloadedLoader(p,expectCanonical?{modulePaths}:{}).initialize();
            await loader.attach('kernel32.dll');
            const base=p.modules.get('kernelbase.dll').image.base,record=loader.records.get('kernelbase.dll'),
                fullName=new DataView(p.memory.read(record.entry+0x48n,16).buffer),
                registeredName=new TextDecoder('utf-16le').decode(p.memory.read(fullName.getBigUint64(8,true),fullName.getUint16(0,true)));
            check(record.attached && p.modules.size===4,'Original pinned kernel32/kernelbase dependencies attach in the registered four-module process');
            check(registeredName.toLowerCase()===(expectCanonical?CANONICAL:'C:\\kernelbase.dll').toLowerCase(),
                'Original Wine LDR record contains the expected full module identity');
            for(const useWineGate of [false,true]) {
                p.memory.writeLoader(0x7ffe0308n,[useWineGate?1:0]);
                const plainBefore=fileRequests.length,plain=await call(['kernel32.dll','GetModuleHandleW'],[wide('kernelbase.dll')]);
                check(plain===base && fileRequests.length===plainBefore,'Original basename lookup returns the actual loaded image without file access');
                for(const name of [CONTRACT,CANONICAL,'C:\\WINDOWS\\SYSTEM32\\KERNELBASE.DLL']) {
                    const before=fileRequests.length,value=await call(['kernel32.dll','GetModuleHandleW'],[wide(name)]);
                    observations.push({api:'GetModuleHandleW',name,route:useWineGate?'wine-nt':'syscall',value:value.toString(16),
                        fileRequests:fileRequests.length-before});
                    check(expectCanonical?value===base && fileRequests.length===before:value===0n && fileRequests.length>before,
                        'Original API-set/full-path GetModuleHandleW uses canonical registered image identity: '+name);
                }
                for(const name of [CONTRACT,CANONICAL]) {
                    wide(name);const descriptor=new Uint8Array(16),v=new DataView(descriptor.buffer);
                    v.setUint16(0,name.length*2,true);v.setUint16(2,(name.length+1)*2,true);v.setBigUint64(8,SCRATCH,true);
                    p.memory.writeLoader(DESCRIPTOR,descriptor);p.memory.writeLoader(OUTPUT,W.wordBytes(0xa5a5a5a5a5a5a5a5n));
                    const before=fileRequests.length,status=await call(['ntdll.dll','LdrGetDllHandle'],[0n,0n,DESCRIPTOR,OUTPUT]);
                    observations.push({api:'LdrGetDllHandle',name,route:useWineGate?'wine-nt':'syscall',status:status.toString(16),
                        value:word(OUTPUT).toString(16),fileRequests:fileRequests.length-before});
                    check(expectCanonical?status===0n && word(OUTPUT)===base && fileRequests.length===before:
                        status===0xc0000135n && word(OUTPUT)===0xa5a5a5a5a5a5a5a5n && fileRequests.length>before,
                        'Original LdrGetDllHandle resolves canonical API-set host or faithfully reports baseline DLL_NOT_FOUND');
                }
                if(expectCanonical)for(const name of ['WaitOnAddress','WakeByAddressSingle','WakeByAddressAll']) {
                    p.memory.writeLoader(SCRATCH,Array.from(new TextEncoder().encode(name+'\0')));
                    const address=await call(['kernel32.dll','GetProcAddress'],[base,SCRATCH]);
                    check(address===p.resolve('kernelbase.dll',name) && p.memory.read(address,1,E.EXEC).length===1,
                        'Original synchronization procedure lookup resolves actual pinned guest code: '+name);
                }
            }
            check(expectCanonical?fileRequests.length===0:fileRequests.length===10,
                'Canonical preloaded lookup needs no file fallback; baseline exposes all ten incorrect fallback attempts');
            check(p.modules.size===4 && loader.records.size===4,'Lookups never create duplicate modules or fabricated handles');
            report={passed:true,checks,originalCalls,baseline:!expectCanonical,canonicalLookup:expectCanonical,
                registeredName,actualKernelbase:base.toString(16),observations,fileRequests,
                originalNTDLL:true,originalKernel32:true,originalLoaderRecords:true,nativeFilesystemWork:false,
                graphicsQualified:false,gtaVTested:false,elapsedMs:performance.now()-start};
        } finally {
            p.close();check(p.memory.usage().mappedBytes===0 && p.procedureCache.size===0,
                'Original module lookup process closes all guest mappings and cached translations');
        }
        report.checks=checks;report.elapsedMs=performance.now()-start;return report;
    }
    return {run};
});
