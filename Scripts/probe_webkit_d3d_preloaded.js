#!/usr/bin/env node
/* Execute the original pinned Wine/DXMT preloaded dependency/attach path.
 * A failure is evidence of the next real missing operation, not a success
 * substitute. Never modifies games, product app, or device state. */
'use strict';
const fs=require('fs'),path=require('path'),crypto=require('crypto'),{spawn}=require('child_process'),readline=require('readline'),
    W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
    E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),
    T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js');
const root=path.resolve(__dirname,'..'),fixture=path.join(root,'PCGameRuntime/Fixtures/jit-free-wine-d3d'),
    output=process.argv[2],tool=process.argv[3],fileTool=process.argv[4];
if(!output)throw Error('Output report path required');
const report={scope:'Original Wine/DXMT preloaded compatibility investigation',passed:false,
    fullDynamicLoader:false,gtaVTested:false,physicalIPhoneTested:false,stages:[],sources:{},modules:[]},
    pins=JSON.parse(fs.readFileSync(path.join(fixture,'expected.json'))).sha256;
function resource(name) {
    const file=name==='d3d-main.exe'||name==='apiset.bin'?name:'windows/system32/'+name,
        bytes=new Uint8Array(fs.readFileSync(path.join(fixture,file))),hash=crypto.createHash('sha256').update(bytes).digest('hex');
    if(pins[file]!==hash)throw Error('Original fixture hash changed: '+file);
    report.sources[file]=hash;return bytes;
}
async function clock(request) {
    const r=request.state.registers.map(s=>BigInt('0x'+s)),n=Number(r[0]),
        addresses=[r[10],...(n===0x31 && r[2]?[r[2]]:[])];
    if(request.version!==1 || ![0x31,0x5a].includes(n) || request.input.length || request.output.length!==addresses.length ||
        !request.output.every((o,i)=>o.size===8 && o.address===addresses[i].toString(16).padStart(16,'0')))
        throw Error('Invalid clock request');
    const value=n===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
    return {version:1,id:request.id,handled:true,result:'0000000000000000',output:request.output.map((o,i)=>
        ({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:value))}))};
}
let p,loader,stage='input',native,waiting=[],nativeExit,stderr='';
let fileNative,fileWaiting=[],fileExit,fileStderr='';
if(fileTool) {
    if(!fs.statSync(path.resolve(fileTool)).isFile())throw Error('Native read-only file tool is not a file');
    fileNative=spawn(path.resolve(fileTool),[fixture],{stdio:['pipe','pipe','pipe']});
    fileNative.stderr.on('data',b=>fileStderr+=b);
    readline.createInterface({input:fileNative.stdout}).on('line',line=> {
        const pending=fileWaiting.shift();if(!pending)return;
        try{pending.resolve(JSON.parse(line));}catch(e){pending.reject(e);}
    });
    fileExit=new Promise((resolve,reject)=>{fileNative.on('error',reject);fileNative.on('exit',code=>{
        for(const pending of fileWaiting)pending.reject(Error('Native file provider exited'));fileWaiting=[];resolve(code);
    });});
}
function files(request) {
    if(!fileNative)throw Error('Native read-only file host required');
    return new Promise((resolve,reject)=>{fileWaiting.push({resolve,reject});fileNative.stdin.write(JSON.stringify(request)+'\n');});
}
if(tool) {
    if(!fs.statSync(path.resolve(tool)).isFile())throw Error('Native Metal tool is not a file');
    native=spawn(path.resolve(tool),[],{stdio:['pipe','pipe','pipe']});native.stderr.on('data',b=>stderr+=b);
    readline.createInterface({input:native.stdout}).on('line',line=> {
        const pending=waiting.shift();if(!pending)return;
        try{pending.resolve(JSON.parse(line));}catch(e){pending.reject(e);}
    });
    nativeExit=new Promise((resolve,reject)=> {
        native.on('error',reject);native.on('exit',code=>{for(const pending of waiting)pending.reject(Error('Native host exited'));waiting=[];resolve(code);});
    });
}
function metal(request) {
    if(!native)throw Error('Native Metal host required');
    return new Promise((resolve,reject)=>{waiting.push({resolve,reject});native.stdin.write((typeof request==='string'?request:JSON.stringify(request))+'\n');});
}
const recent=[],step=W.RegionRunner.prototype.step;
W.RegionRunner.prototype.step=async function(...args) {
    const s=this.memory.state();recent.push({stage,rip:s.rip.toString(16),rax:s.registers[0].toString(16)});
    if(recent.length>16)recent.shift();return step.apply(this,args);
};
(async()=> {
    const schema=resource('apiset.bin'),api=new W.APISetNamespace(schema),sources=new Map(),
        queue=['d3d-main.exe','dxgi.dll','d3d11.dll','imm32.dll'];
    for(let i=0;i<queue.length;i++) {
        const name=queue[i];if(sources.has(name))continue;
        const bytes=resource(name);sources.set(name,bytes);
        for(const binding of new W.PortableImage(bytes).imports()) {
            const host=api.resolve(binding.library,name);
            if(host===null)throw Error('Original API-set target unavailable');queue.push(host===undefined?binding.library:host);
        }
    }
    const nlsRoot=path.join(root,'ThirdParty/downloads/madeira/app/Madeira/nls'),nlsRead=name=>new Uint8Array(fs.readFileSync(path.join(nlsRoot,name))),
        nls={ansi:nlsRead('c_1252.nls'),oem:nlsRead('c_437.nls'),case:nlsRead('l_intl.nls')},
        extraNls=[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
            .map(([name,type,id])=>({type,id,bytes:nlsRead(name)}));
    stage='prepare';p=new P.WindowsProcess({modules:[...sources].map(([name,bytes])=>({name,bytes})),main:'d3d-main.exe',
        preload:['dxgi.dll','d3d11.dll','imm32.dll'],maximumModules:32,maximumPages:2048,apiSet:schema,allowImportCycles:true,
        nls,extraNls,preserveDelayImports:true,procedureLimits:{budget:10000000,timeoutMs:60000}}).prepare();
    p.clocks.transport=clock;
    if(fileNative) {
        p.files.transport=files;
        // This authored process has no console/stdout file handles. Wine's
        // write-console detection must receive the real invalid-handle result
        // for NULL, even when a read-only disk-file provider is present.
        const service=p.service.bind(p);
        p.service=gate=> {
            const s=p.memory.state();
            if(Number(s.registers[0]&0xffffffffn)===0x49 && !s.registers[10])return p.startup.call(gate);
            return service(gate);
        };
        report.nullConsoleHandleDiagnostic=true;
    }
    report.modules=p.order.map(r=>({name:r.name,base:r.image.base.toString(16),tls:r.tls?{index:r.tls.index,size:r.tls.size}:null}));
    report.importCycles=p.importCycles;report.preparedMemory=p.memory.usage();report.stages.push(stage);
    const environment='DXMT_USE_DEFAULT_METAL_CACHE=1\0DXMT_LOG_PATH=none\0\0';
    p.memory.writeLoader(0x7300c000n,Array.from(environment,c=>[c.charCodeAt(0)&255,c.charCodeAt(0)>>8]).flat());
    p.memory.writeLoader(0x730043f0n,W.wordBytes(BigInt(environment.length*2)));
    p.installUnixBridge();p.enableUser();if(native)p.enableMetal(metal);
    const dispatch=p.service.bind(p);
    p.service=gate=> {
        const n=Number(p.memory.state().registers[0]&0xffffffffn);
        if(n!==0x85)return dispatch(gate);
        const args=W.ntArguments(p.memory,11,gate).args.map(v=>v.toString(16));
        (report.threadCreateRequests??=[]).push({args});return dispatch(gate);
    };
    stage='original-Wine-module-registration';loader=await new L.PreloadedLoader(p).initialize();report.stages.push(...loader.stages);
    // Original LdrLoadDll can now find pinned images before reaching filesystem
    // mapping. Genuine Wine dependency/TLS/DllMain attach executes unchanged.
    for(const name of ['kernel32.dll','dxgi.dll','d3d11.dll']) {
        stage='original-Wine-attach-'+name;await loader.attach(name);report.stages.push(stage);
    }
    stage='original-D3D-client';p.state='running';p.scheduler=new T.WindowsScheduler(p,{quantum:1024,budget:10000000,timeoutMs:60000});
    p.scheduler.cache=p.procedureCache;
    const execution=await p.scheduler.run(p.modules.get(p.main).image.base+BigInt(p.modules.get(p.main).image.entry),[]);
    p.state='exited';report.threadExecution=execution;report.clientResult=String(execution.value);report.passed=execution.value===0n;
})().catch(error=> {
    report.error=String(error);report.stack=error.stack;report.stage=stage;report.recent=recent;
    if(error.schedulerState)report.schedulerState=error.schedulerState;
    if(p) {
        const s=p.memory.state();report.cpu={rip:s.rip.toString(16),registers:s.registers.map(x=>x.toString(16)),faultAddress:s.faultAddress.toString(16)};
        report.cpu.module=report.modules.find(r=>s.rip>=BigInt('0x'+r.base) && s.rip<BigInt('0x'+r.base)+BigInt(p.modules.get(r.name).image.size));
        try{report.cpu.bytes=Array.from(p.memory.read(s.rip,24));}catch(_){}
        if(s.registers[10]===require('../PCGameRuntime/WebKitGuestEngine/WindowsMetal.js').TOKEN) {
            report.stoppedMetalOperation=Number(s.registers[2]&0xffffffffn);
            try{report.stoppedMetalArguments=Array.from(p.memory.read(s.registers[8],32));}catch(_){}
        }
        try{const b=p.memory.read(s.registers[4],96),v=new DataView(b.buffer);report.stackWords=Array.from({length:12},(_,i)=>v.getBigUint64(i*8,true).toString(16));}catch(_){}
    }
    process.exitCode=1;
    if(p && !p.busy)p.state='failed';
}).finally(async()=> {
    if(p){report.memory=p.memory.usage();report.metrics=p.metrics;report.startupCalls=p.startup.calls;report.unixCalls=p.unixCalls;report.clocks=p.clocks.calls;
        if(p.scheduler){report.schedulerCalls=p.scheduler.calls;
            report.threadStates=p.scheduler.threads.map(t=>({id:String(t.id),state:t.state,phase:t.phase,startAddress:String(t.startAddress)}));}
        if(p.user)report.virtualUser=p.user.stats();
        try {
            const main=p.modules.get(p.main).image;report.originalClient={};
            for(const name of ['Stage','Checks','Error','HRESULT','FeatureLevel','Factory','Device','Context']) {
                const entry=main.exportEntry('D3DProcess'+name),address=main.base+BigInt(entry.rva),wide=['Factory','Device','Context'].includes(name),
                    v=new DataView(p.memory.read(address,wide?8:4).buffer);
                if(entry.forward)throw Error('Forwarded client diagnostic data');
                report.originalClient[name]=wide?v.getBigUint64(0,true).toString(16):v.getUint32(0,true);
            }
        }catch(error){report.clientDiagnosticError=String(error);}
    }
    if(loader)report.loader={state:loader.state,stages:loader.stages,records:[...loader.records].map(([name,r])=>({name,entry:r.entry.toString(16),attached:r.attached}))};
    if(native) {
        try{report.nativeMetalStats=await metal('stats');}catch(e){report.nativeStatsError=String(e);}
        native.stdin.end();report.nativeHostExit=await nativeExit;
        try{report.nativeFinalStats=JSON.parse(stderr.trim());}catch(_){report.nativeSanitizerOutput=stderr;}
    }
    if(fileNative) {
        fileNative.stdin.end();report.nativeFileHostExit=await fileExit;
        try{report.nativeFileStats=JSON.parse(fileStderr.trim());}catch(_){report.nativeFileOutput=fileStderr;}
    }
    if(p && !p.busy)p.close();
    fs.mkdirSync(path.dirname(output),{recursive:true});fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');
    console.log(JSON.stringify({passed:report.passed,stage:report.stage,error:report.error,modules:report.modules.length,stages:report.stages}));
});
