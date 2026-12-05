'use strict';
const fs=require('fs'),path=require('path'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
    W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
    L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js');
(async()=>{let checks=0;const check=(b,s)=>{checks++;if(!b)throw Error(s);},fixture=process.argv[2],nr='ThirdParty/downloads/madeira/wine/nls/',
    imageFile=path.join(fixture,'image-protection.exe'),original=fs.readFileSync(imageFile),libraries=['ntdll.dll','kernelbase.dll','kernel32.dll'];
for(const wineGate of [false,true]){
 const p=new P.WindowsProcess({modules:[{name:'image-protection.exe',bytes:new Uint8Array(original)},...libraries.map(name=>({name,bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}))],
    main:'image-protection.exe',useWineGate:wineGate,nls:{ansi:new Uint8Array(fs.readFileSync(nr+'c_1252.nls')),oem:new Uint8Array(fs.readFileSync(nr+'c_437.nls')),case:new Uint8Array(fs.readFileSync(nr+'l_intl.nls'))},
    extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:new Uint8Array(fs.readFileSync(nr+name))})),
    procedureLimits:{budget:1000000,timeoutMs:10000}}).prepare(),m=p.memory;
 p.installUnixBridge();const loader=await new L.PreloadedLoader(p).initialize();await loader.attach('kernel32.dll');await loader.attach(p.main);
 const page=p.resolve(p.main,'OwnedImagePages'),marker=p.resolve(p.main,'ImageProtectStage'),v32=a=>new DataView(m.read(a,4).buffer).getUint32(0,true);
 check(page%4096n===0n&&p.vm.query(page).type===0x1000000&&p.vm.query(page).protect===2,'Original image page starts read-only with MEM_IMAGE ownership');
 const scheduler=new T.WindowsScheduler(p,{budget:1000000,timeoutMs:10000});p.scheduler=scheduler;
 const entry=p.modules.get(p.main).image;p.state='running';const result=await scheduler.run(entry.base+BigInt(entry.entry),[]);p.state='exited';
 check(result.value===74n&&v32(marker)===2&&v32(p.resolve(p.main,'ImageProtectFirstOld'))===2&&v32(p.resolve(p.main,'ImageProtectRestoreOld'))===4,
    'Real PE calls original VirtualProtect to write its own private image page and restore access');
 check(m.read(page+17n,1)[0]===0x37&&m.read(page+4096n,1)[0]===0x42&&p.vm.query(page).protect===2&&p.vm.query(page+4096n).protect===2,
    'Restoration retains bytes and leaves the adjacent image page unchanged');
 const a=0x7300d000n,put=(where,n)=>m.writeLoader(where,W.wordBytes(BigInt(n))),get=where=>new DataView(m.read(where,8).buffer).getBigUint64(0,true),
    nt=(name,args)=>p.procedure(p.resolve('ntdll.dll',name),args),protect=async(address,size,rights,old=a+16n)=>{
        put(a,address);put(a+8n,size);put(a+16n,0xdddddddd);const status=await nt('NtProtectVirtualMemory',[0xffffffffffffffffn,a,a+8n,BigInt(rights),old]);
        return {status,base:get(a),size:get(a+8n),old:Number(get(a+16n)&0xffffffffn)};};
 let r=await protect(page+4095n,2n,4);check(r.status===0n&&r.base===page&&r.size===8192n&&r.old===2&&p.vm.query(page).protect===4&&p.vm.query(page+4096n).protect===4,
    'Original NT rounds a cross-page request inside one image and publishes the first page protection');
 r=await protect(page,8192n,2);check(r.status===0n&&r.old===4,'Original NT restores both privately owned image pages');
 const failed=async(address,size,rights,expected,old=a+16n)=>{const generation=m.generation,before=m.read(page,4096),r=await protect(address,size,rights,old);
    check(r.status===BigInt(expected)&&r.base===address&&r.size===size&&r.old===0xdddddddd,'Rejected image protection preserves output cells');
    check(m.generation===generation&&m.read(page,4096).every((v,i)=>v===before[i])&&p.vm.query(page).protect===2,'Rejected image protection changes no bytes or page rights');};
 await failed(page,4096n,0x104,W.NT.INVALID_PROTECTION);
 await failed(page,4096n,4,W.NT.ACCESS_VIOLATION,0xdeadbeefn);
 await failed(page,4096n,4,W.NT.INVALID_PARAMETER,a);
 const image=p.modules.get(p.main).image;
 await failed(image.base+BigInt(image.mappedSize)-4096n,8192n,4,W.NT.MEMORY_NOT_ALLOCATED);
 m.unmapRange(page+4096n,4096);await failed(page,8192n,4,W.NT.NOT_COMMITTED);
 put(a,page);put(a+8n,0);check(await nt('NtFreeVirtualMemory',[0xffffffffffffffffn,a,a+8n,0x8000n])===BigInt(W.NT.MEMORY_NOT_ALLOCATED),
    'Image protection support does not turn images into anonymous allocations that NtFreeVirtualMemory can release');
 const program=[0xc6,0,0x55],code=0x71000280n; m.writeLoader(code,program);const regs=Array(16).fill(0n);regs[0]=page;m.setState({rip:code,registers:regs});
 const region=await E.compile(m,code,program);check(region.run(1)===E.STATUS.MEMORY_FAULT&&m.state().retired===0&&m.read(page,1)[0]===0x41,
    'Guest stores still fault after protection has been restored');
 p.close();check(m.usage().mappedBytes===0,'Image and split-page mappings are cleaned up');
}
check(fs.readFileSync(imageFile).equals(original),'The original executable on disk is never changed');
console.log(JSON.stringify({passed:true,checks,originalWineWrappers:true,realPrivateImageWrites:true,nativeExecutableAllocation:false,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
