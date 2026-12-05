'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
    P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),C=require('../PCGameRuntime/WebKitGuestEngine/WindowsCertificateBackend.js'),
    L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsCallbacks.js');
(async()=>{let checks=0;const check=(b,s)=>{checks++;if(!b)throw Error(s);};
const m=new E.GuestMemory(),service=new C.CertificateBackend(m),a=0x1000n;m.map(a,4096,3,Array(32).fill(0x5a));
check(service.operate(2,0n)===0xc0000135,'Absent PFX backend never advertises key import');
check(service.operate(0,1n)===W.NT.INVALID_PARAMETER&&!service.attached,'Invalid lifecycle arguments publish no attached state');
check(service.operate(0,0n)===0&&service.attached,'Wine no-GnuTLS fallback lifecycle attaches');
for(const op of [2,3,4,5])check(service.operate(op,a)===0xc0000135&&m.read(a,32).every(x=>x===0x5a),'No PFX implementation returns explicit DLL_NOT_FOUND without output');
check(service.operate(6,a)===0x8000001a&&m.read(a,32).every(x=>x===0x5a),'Empty configured host root list produces no trust anchors or output bytes');
check(service.operate(6,0xdeadbeefn)===W.NT.ACCESS_VIOLATION,'Invalid root enumeration descriptor is rejected');
check(service.operate(1,0n)===0&&!service.attached&&service.operate(6,a)===0xc0000135,'Detached provider cannot be reused');
let rejected=false;try{service.operate(7,0n);}catch(_){rejected=true;}check(rejected,'Out-of-table certificate operation stops explicitly');
const input=process.argv[2],fixture=process.argv[3],catalog=new Map(),qualified='PCGameRuntime/Fixtures/jit-free-wine-d3d',
    read=file=>new Uint8Array(fs.readFileSync(file)),schema=read(path.join(qualified,'apiset.bin')),api=new W.APISetNamespace(schema);
const build='ThirdParty/build/wine-interpreter-x64/dlls';
for(const name of fs.readdirSync(build)){const dir=path.join(build,name,'x86_64-windows');if(fs.existsSync(dir))
    for(const dll of fs.readdirSync(dir))if(dll.endsWith('.dll'))catalog.set(dll.toLowerCase(),path.join(dir,dll));}
for(const name of fs.readdirSync(path.join(input,'windows/system32')))if(name.endsWith('.dll'))catalog.set(name,path.join(input,'windows/system32',name));
for(const relative of Object.keys(JSON.parse(fs.readFileSync(path.join(qualified,'expected.json'))).sha256))if(relative.endsWith('.dll'))catalog.set(path.basename(relative),path.join(qualified,relative));
catalog.set('child-main.exe',path.join(fixture,'child-main.exe'));
const sources=new Map(),images=new Map(),queue=[{name:'child-main.exe'},{name:'crypt32.dll'},{name:'imm32.dll'}],seen=new Set();
for(let i=0;i<queue.length;i++){
 const item=queue[i],resolved=api.resolve(item.name,item.from||null);if(resolved===null)throw Error('Original certificate API host missing');
 const name=W.moduleName(resolved===undefined?item.name:resolved);
 if(!sources.has(name)){if(!catalog.has(name))throw Error('Original certificate dependency missing: '+name);
    const bytes=read(catalog.get(name)),image=new W.PortableImage(bytes);sources.set(name,bytes);images.set(name,image);
    queue.push(...image.imports().map(binding=>({name:binding.library,symbol:binding.symbol,from:name})));}
 if(item.symbol!==undefined){const key=name+'!'+item.symbol;if(seen.has(key))continue;seen.add(key);const e=images.get(name).exportEntry(item.symbol);
    if(e.forward){const dot=e.forward.lastIndexOf('.'),library=e.forward.slice(0,dot),symbol=e.forward.slice(dot+1);
        queue.push({name:library.endsWith('.dll')?library:library+'.dll',symbol:symbol[0]==='#'?Number(symbol.slice(1)):symbol,from:name});}}
}
const nr='ThirdParty/downloads/madeira/wine/nls/';
for(const wineGate of [false,true]){
 const p=new P.WindowsProcess({modules:[...sources].map(([name,bytes])=>({name,bytes})),main:'child-main.exe',preload:['crypt32.dll','imm32.dll'],apiSet:schema,
    maximumModules:128,moduleAdmissionLimit:128,maximumPages:2048,allowImportCycles:true,preserveDelayImports:true,useWineGate:wineGate,
    nls:{ansi:read(nr+'c_1252.nls'),oem:read(nr+'c_437.nls'),case:read(nr+'l_intl.nls')},
    extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:read(nr+name)})),
    procedureLimits:{budget:1000000,timeoutMs:30000}}).prepare(),memory=p.memory,d=0x73008000n,
    call=(name,args)=>p.procedure(p.resolve('crypt32.dll',name),args),u32=where=>new DataView(memory.read(where,4).buffer).getUint32(0,true);
 p.clocks.transport=async r=>{const n=Number(BigInt('0x'+r.state.registers[0])&0xffffffffn);if(![0x31,0x5a].includes(n))throw Error('Unexpected certificate fixture service');
    const actual=n===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
    return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:actual))}))};};
 p.installUnixBridge();p.enableUser();new U.UserCallbacks(p);p.enableCertificateBackend();
 const loader=await new L.PreloadedLoader(p).initialize();await loader.attach('crypt32.dll');
 check(loader.records.get('crypt32.dll').attached&&p.certificateBackend.attached,'Original crypt32 DLL attaches through its explicit no-PFX provider contract');
 memory.writeLoader(d,Buffer.from('AAECAw==\0','ascii'));memory.writeLoader(d+32n,[4,0,0,0]);
 check(await call('CryptStringToBinaryA',[d,8n,1n,d+64n,d+32n,0n,0n])===1n&&u32(d+32n)===4&&memory.read(d+64n,4).join(',')==='0,1,2,3',
    'Original Windows certificate parser decodes actual bytes, not a substituted API result');
 memory.writeLoader(d+32n,[0,0,0,0]);
 check(await call('CryptBinaryToStringA',[d+64n,4n,0x40000001n,0n,d+32n])===1n&&u32(d+32n)===9,'Original encoder reports the genuine required size');
 check(await call('CryptBinaryToStringA',[d+64n,4n,0x40000001n,d+128n,d+32n])===1n&&Buffer.from(memory.read(d+128n,9)).toString('ascii')==='AAECAw==\0',
    'Original encoder round trip preserves actual certificate bytes');
 const store=await call('CertOpenStore',[2n,0n,0n,0n,0n]);check(store!==0n,'Original crypt32 owns a real in-memory certificate store');
 check(await call('CertEnumCertificatesInStore',[store,0n])===0n,'Empty memory store contains no invented certificate');
 check(await call('CertCloseStore',[store,0n])===1n,'Original certificate store reference is closed');
 p.close();check(!p.certificateBackend.attached&&memory.usage().mappedBytes===0,'Certificate fallback lifecycle and all guest maps retire');
}
console.log(JSON.stringify({passed:true,checks,originalCrypt32:true,trustAnchorsInstalled:0,pfxProviderAvailable:false,certificateVerificationBypassed:false,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
