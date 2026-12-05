// SPDX-License-Identifier: GPL-2.0-or-later
// Pinned original USER32/Win32u window integration. No game or FPS claim.
(function(root,factory) {
    const node=typeof module==='object'&&module.exports;
    const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,
        node?require('./WindowsRuntime.js'):root.PCWindowsWasm,
        node?require('./WindowsProcess.js'):root.PCWindowsProcess,
        node?require('./WinePreloadedLoader.js'):root.PCWinePreloadedLoader,
        node?require('./WindowsThreads.js'):root.PCWindowsThreads,
        node?require('./WindowsCallbacks.js'):root.PCWindowsCallbacks,
        node?require('./WindowsWindows.js'):root.PCWindowsWindows,node);
    if(node)module.exports=api;else root.PCWineWindowStartup=api;
})(globalThis,function(E,W,P,L,T,C,U,node) {
    'use strict';
    async function digest(bytes) {
        if(node)return require('crypto').createHash('sha256').update(bytes).digest('hex');
        return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
    }
    async function run(resource,transport,{pins,onStage=()=>{}}={}) {
        if(typeof resource!=='function'||typeof transport!=='function'||typeof onStage!=='function'||!pins)throw Error('Pinned window resources required');
        const start=performance.now(),report={passed:false,scope:'Original USER32 window creation and callbacks on Wasm',
            stages:[],resources:{},gtaVTested:false,renderedFrame:false,nativeExecutableAllocation:false};
        let p,stage='resource verification';
        const advance=name=>{stage=name;report.stages.push({name,elapsedMs:performance.now()-start});onStage(name);};
        const read=async name=>{const bytes=new Uint8Array(await resource(name));
            if(typeof pins[name]!=='string'||await digest(bytes)!==pins[name])throw Error('Original window resource hash changed: '+name);
            report.resources[name]=pins[name];return bytes;};
        try {
            const schema=await read('apiset.bin'),api=new W.APISetNamespace(schema),sources=new Map(),queue=['window-main.exe','user32.dll','imm32.dll'];
            for(let i=0;i<queue.length;i++) {
                const name=W.moduleName(queue[i]);if(sources.has(name))continue;if(sources.size>=32)throw Error('Window dependency budget exceeded');
                const bytes=await read(name);sources.set(name,bytes);
                for(const binding of new W.PortableImage(bytes).imports()) {
                    const host=api.resolve(binding.library,name);if(host===null)throw Error('Window API-set host missing');
                    queue.push(host===undefined?binding.library:host);
                }
            }
            const nls={ansi:await read('c_1252.nls'),oem:await read('c_437.nls'),case:await read('l_intl.nls')},
                extraNls=await Promise.all([['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
                    .map(async([name,type,id])=>({type,id,bytes:await read(name)})));
            advance('prepare original USER dependency graph');
            p=new P.WindowsProcess({modules:[...sources].map(([name,bytes])=>({name,bytes})),main:'window-main.exe',
                preload:['user32.dll','imm32.dll'],maximumModules:32,maximumPages:2048,apiSet:schema,
                allowImportCycles:true,nls,extraNls,preserveDelayImports:true,procedureLimits:{budget:10000000,timeoutMs:60000}}).prepare();
            p.clocks.transport=transport;p.files.transport=transport;
            const original=p.service.bind(p);p.service=gate=>Number(p.memory.state().registers[0]&0xffffffffn)===0x49&&!p.memory.state().registers[10]?
                p.startup.call(gate):original(gate);
            p.installUnixBridge();p.enableUser();new C.UserCallbacks(p);new U.WindowServices(p);
            advance('original Wine loader and USER attach');
            const modulePaths=new Map([...p.modules.keys()].filter(name=>name.endsWith('.dll')).map(name=>[name,'\\??\\C:\\windows\\system32\\'+name]));
            const loader=await new L.PreloadedLoader(p,{modulePaths}).initialize();
            await loader.attach('kernel32.dll');await loader.attach('user32.dll');
            advance('original Win32 window and message entry');p.state='running';
            p.scheduler=new T.WindowsScheduler(p,{quantum:1024,budget:10000000,timeoutMs:60000});p.scheduler.cache=p.procedureCache;
            const main=p.modules.get(p.main).image,result=await p.scheduler.run(main.base+BigInt(main.entry),[]);
            report.execution={...result,value:String(result.value)};p.state='exited';
        }catch(error) {
            report.error=String(error);report.stage=stage;report.callbackState=error.callbackState;
            if(p){const s=p.memory.state();report.cpu={rip:s.rip.toString(16),number:(s.registers[0]&0xffffffffn).toString(16),
                registers:s.registers.map(x=>x.toString(16)),gsBase:s.gsBase.toString(16)};
                try{report.cpu.bytes=Array.from(p.memory.read(s.rip,24));}catch(_){}
                if(!p.busy)p.state='failed';}
        }finally {
            if(p) {
                report.callbacks=p.userCallbacks?.stats();report.windows=p.windows?.stats();report.user=p.user?.stats();report.memory=p.memory.usage();
                try {
                    const main=p.modules.get(p.main).image,c=report.originalClient={};
                    for(const name of ['Stage','Checks','Error','CallbackMask','CallbackCount','Hwnd','MessageResult']) {
                        const rva=main.exportEntry('Window'+name).rva,b=p.memory.read(main.base+BigInt(rva),['Hwnd','MessageResult'].includes(name)?8:4);
                        c[name]=b.length===8?viewWord(b).toString(16):new DataView(b.buffer).getUint32(0,true);
                    }
                    report.passed=!report.error&&report.execution?.value==='0'&&c.Stage===10&&c.Checks===255&&c.CallbackMask===255&&
                        c.MessageResult==='f123456789ab2345'&&report.windows.created===1&&report.windows.destroyed===1&&
                        !report.windows.classes&&!report.windows.windows&&!report.windows.queuedMessages&&!report.windows.disposals&&
                        report.callbacks.completed>0&&!report.callbacks.activeDepth;
                }catch(error){report.diagnosticError=String(error);report.passed=false;}
                if(!p.busy){p.windows?.close();p.userCallbacks?.close();p.close();report.closedMemory=p.memory.usage();}
            }
            report.elapsedMs=performance.now()-start;
        }
        return report;
    }
    const viewWord=b=>new DataView(b.buffer,b.byteOffset,b.byteLength).getBigUint64(0,true);
    return {run};
});
