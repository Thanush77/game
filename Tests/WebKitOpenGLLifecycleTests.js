'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
    P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),
    U=require('../PCGameRuntime/WebKitGuestEngine/WindowsCallbacks.js'),T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),
    B=require('../PCGameRuntime/WebKitGuestEngine/WindowsBootstrapEvents.js');
(async()=>{let checks=0;const check=(b,s)=>{checks++;if(!b)throw Error(s);},input=process.argv[2],fixture=process.argv[3],catalog=new Map(),
    qualified='PCGameRuntime/Fixtures/jit-free-wine-d3d',read=file=>new Uint8Array(fs.readFileSync(file)),
    schema=read(path.join(qualified,'apiset.bin')),api=new W.APISetNamespace(schema),build='ThirdParty/build/wine-interpreter-x64/dlls';
for(const name of fs.readdirSync(build)){const dir=path.join(build,name,'x86_64-windows');if(fs.existsSync(dir))
    for(const dll of fs.readdirSync(dir))if(dll.endsWith('.dll'))catalog.set(dll.toLowerCase(),path.join(dir,dll));}
for(const name of fs.readdirSync(path.join(input,'windows/system32')))if(name.endsWith('.dll'))catalog.set(name,path.join(input,'windows/system32',name));
for(const relative of Object.keys(JSON.parse(fs.readFileSync(path.join(qualified,'expected.json'))).sha256))if(relative.endsWith('.dll'))catalog.set(path.basename(relative),path.join(qualified,relative));
catalog.set('opengl-lifecycle.exe',path.join(fixture,'opengl-lifecycle.exe'));
const sources=new Map(),images=new Map(),queue=[{name:'opengl-lifecycle.exe'},{name:'imm32.dll'}],seen=new Set();
for(let i=0;i<queue.length;i++){
 const item=queue[i],resolved=api.resolve(item.name,item.from||null);if(resolved===null)throw Error('Original GL lifecycle API host missing');
 const name=W.moduleName(resolved===undefined?item.name:resolved);
 if(!sources.has(name)){if(!catalog.has(name))throw Error('Original GL dependency missing: '+name);
    const bytes=read(catalog.get(name)),image=new W.PortableImage(bytes);sources.set(name,bytes);images.set(name,image);
    queue.push(...image.imports().map(binding=>({name:binding.library,symbol:binding.symbol,from:name})));}
 if(item.symbol!==undefined){const key=name+'!'+item.symbol;if(seen.has(key))continue;seen.add(key);const e=images.get(name).exportEntry(item.symbol);
    if(e.forward){const dot=e.forward.lastIndexOf('.'),library=e.forward.slice(0,dot),symbol=e.forward.slice(dot+1);
        queue.push({name:library.endsWith('.dll')?library:library+'.dll',symbol:symbol[0]==='#'?Number(symbol.slice(1)):symbol,from:name});}}
}
const nr='ThirdParty/downloads/madeira/wine/nls/';
for(const wineGate of [false,true]){
 const p=new P.WindowsProcess({modules:[...sources].map(([name,bytes])=>({name,bytes})),main:'opengl-lifecycle.exe',preload:['imm32.dll'],apiSet:schema,
    maximumModules:128,moduleAdmissionLimit:128,maximumPages:2048,allowImportCycles:true,preserveDelayImports:true,useWineGate:wineGate,
    nls:{ansi:read(nr+'c_1252.nls'),oem:read(nr+'c_437.nls'),case:read(nr+'l_intl.nls')},
    extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:read(nr+name)})),
    procedureLimits:{budget:1000000,timeoutMs:30000}}).prepare(),m=p.memory,a=0x73008000n,rootTeb=0x72000000n,
    scheduler=new T.WindowsScheduler(p,{budget:1000000,timeoutMs:30000});p.scheduler=scheduler;
 const boot=new B.BootstrapEvents(p,scheduler),original=p.service.bind(p);p.service=gate=>boot.supports(Number(m.state().registers[0]&0xffffffffn))?boot.call(gate):original(gate);
 p.clocks.transport=async r=>{const n=Number(BigInt('0x'+r.state.registers[0])&0xffffffffn);if(![0x31,0x5a].includes(n))throw Error('Unexpected GL lifecycle fixture service');
    const actual=n===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
    return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:actual))}))};};
 p.installUnixBridge();p.enableUser();new U.UserCallbacks(p);p.enableOpenGLBootstrap();
 const loader=await new L.PreloadedLoader(p).initialize();await loader.attach('opengl32.dll');await loader.attach(p.main);
 const gl=p.openGLBootstrap,get=where=>new DataView(m.read(where,8).buffer).getBigUint64(0,true),table=get(rootTeb+0x1238n);
 check(loader.records.get('opengl32.dll').attached&&gl.attached&&table===gl.tables.get(rootTeb).identity&&get(rootTeb+0x1240n)===0n,
    'Original OpenGL DLL creates a real owned no-context dispatch state, not a graphics context');
 check(await p.procedure(p.resolve('opengl32.dll','wglGetCurrentContext'))===0n&&await p.procedure(p.resolve('opengl32.dll','wglGetCurrentDC'))===0n,
    'Original WGL queries report that no GL context or drawing DC exists');
 check(gl.operate(1,rootTeb+16n)===W.NT.INVALID_PARAMETER&&get(rootTeb+0x1238n)===table,'Another address cannot masquerade as the currently executing TEB');
 check(gl.operate(0,0xdeadbeefn)===W.NT.ACCESS_VIOLATION&&gl.attached,'Bad callback descriptor preserves the live lifecycle state');
 m.writeLoader(a,W.wordBytes(a+64n));check(gl.operate(0,a)===W.NT.INVALID_PARAMETER&&gl.callback!==a+64n,'Non-original executable callback is not registered');
 let unsupported=false;try{gl.operate(3,a);}catch(e){unsupported=e.message.includes('actual graphics provider');}
 check(unsupported&&gl.stats().renderingContexts===0&&!gl.stats().graphicsProviderAvailable,'An unsupported graphics operation stops without reporting a context, capability or frame');
 p.state='running';const image=p.modules.get(p.main).image,result=await scheduler.run(image.base+BigInt(image.entry),[]);p.state='exited';
 check(result.value===76n&&new DataView(m.read(p.resolve(p.main,'OpenGLLifecycleStage'),4).buffer).getUint32(0,true)===2&&result.threads.length===2,
    'Independent actual PE and real Wine worker both initialize and observe their own empty GL context');
 check(gl.tables.size===2&&new Set([...gl.tables.values()].map(t=>String(t.identity))).size===2&&result.threads.every(t=>t.state==='exited'),
    'Root and worker dispatch owners are isolated and real guest thread detach completes');
 const module=p.modules.get('opengl32.dll').image;
 check(await p.procedure(module.base+BigInt(module.entry),[module.base,0n,0n])===1n&&!gl.attached&&gl.tables.size===0,
    'Original DLL process detach retires its owned host dispatch tables');
 p.close();check(m.usage().mappedBytes===0&&gl.tables.size===0,'All process maps and lifecycle owners retire');
}
console.log(JSON.stringify({passed:true,checks,originalOpenGLDll:true,realWineThreadLifecycle:true,graphicsContextCreated:false,glRendererQualified:false,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
