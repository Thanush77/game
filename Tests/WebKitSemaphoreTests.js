'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
    P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),
    T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),B=require('../PCGameRuntime/WebKitGuestEngine/WindowsBootstrapEvents.js');
(async()=>{let checks=0;const observations=[],check=(b,s)=>{checks++;if(!b)throw Error(s);},core='PCGameRuntime/Fixtures/jit-free-wine-process/',nr='ThirdParty/downloads/madeira/wine/nls/';
for(const wineGate of [false,true]){
 const modules=['ntdll.dll','kernel32.dll','kernelbase.dll'].map(name=>({name,bytes:new Uint8Array(fs.readFileSync(core+name))}));
 modules.push({name:'semaphores.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[2],'semaphores.exe')))});
 const p=new P.WindowsProcess({modules,main:'semaphores.exe',useWineGate:wineGate,nls:{ansi:new Uint8Array(fs.readFileSync(nr+'c_1252.nls')),oem:new Uint8Array(fs.readFileSync(nr+'c_437.nls')),case:new Uint8Array(fs.readFileSync(nr+'l_intl.nls'))},
    extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:new Uint8Array(fs.readFileSync(nr+name))})),
    procedureLimits:{budget:1000000,timeoutMs:10000}}).prepare(),m=p.memory,a=0x73008000n,nt=(name,args)=>p.procedure(p.resolve('ntdll.dll',name),args),
    put=(at,n)=>m.writeLoader(at,W.wordBytes(BigInt(n))),get=at=>new DataView(m.read(at,8).buffer).getBigUint64(0,true);
 const transport=async r=>{const n=Number(BigInt('0x'+r.state.registers[0])&0xffffffffn);if(![0x31,0x5a].includes(n))throw Error('Unexpected semaphore service');
    const actual=n===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
    return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:actual))}))};};
 p.clocks.transport=transport;const scheduler=new T.WindowsScheduler(p,{budget:1000000,timeoutMs:10000});p.scheduler=scheduler;
 const boot=new B.BootstrapEvents(p,scheduler),original=p.service.bind(p);p.service=gate=>boot.supports(Number(m.state().registers[0]&0xffffffffn))?boot.call(gate):original(gate);
 p.installUnixBridge();const loader=await new L.PreloadedLoader(p).initialize();await loader.attach('kernel32.dll');await loader.attach(p.main);
 check(await nt('NtCreateSemaphore',[a,0xdeadbeef001f0003n,0n,0xabc00000001n,0xdef00000002n])===0n,'Original NT creates a counted semaphore during DLL bootstrap with DWORD arguments');
 const h=get(a),object=scheduler.objects.get(h);check(object.kind==='semaphore'&&object.count===1&&object.maximum===2,'Published handle owns the actual count and limit');
 put(a+8n,0xfeed);const count=object.count;
 check(await nt('NtReleaseSemaphore',[h,1n,0xdeadbeefn])===BigInt(W.NT.ACCESS_VIOLATION)&&object.count===count&&get(a+8n)===0xfeedn,'Bad previous-count pointer fails before increasing the count');
 check(await nt('NtReleaseSemaphore',[h,2n,a+8n])===0xc0000047n&&object.count===count&&get(a+8n)===0xfeedn,'Overflow preserves count and output');
 check(await nt('NtReleaseSemaphore',[h,0xffffffffn,a+8n])===BigInt(W.NT.INVALID_PARAMETER)&&object.count===count,'Negative LONG release cannot create permits');
 put(a+16n,0xfeed);check(await nt('NtCreateSemaphore',[a+16n,0x1f0003n,0n,3n,2n])===BigInt(W.NT.INVALID_PARAMETER)&&get(a+16n)===0xfeedn,'Invalid initial count does not publish an object');
 check(await nt('NtCreateSemaphore',[a+16n,0x100001n,0n,0n,2n])===0n,'A restricted semaphore owns only requested rights');const restricted=get(a+16n);
 check(await nt('NtReleaseSemaphore',[restricted,1n,0n])===0xc0000022n&&scheduler.objects.get(restricted).count===0,'Release requires SEMAPHORE_MODIFY_STATE');
 check(await nt('NtClose',[restricted])===0n,'Restricted object closes normally');
 check(await nt('NtCreateEvent',[a+16n,0x1f0003n,0n,0n,0n])===0n,'Event and semaphore handles share ownership without sharing types');const event=get(a+16n);
 check(await nt('NtReleaseSemaphore',[event,1n,0n])===0xc0000024n,'Event handle cannot masquerade as a semaphore');await nt('NtClose',[event]);
 const image=p.modules.get(p.main).image;p.state='running';const result=await scheduler.run(image.base+BigInt(image.entry),[h]);p.state='exited';
 check(result.value===75n&&new DataView(m.read(p.resolve(p.main,'SemaphoreStage'),4).buffer).getUint32(0,true)===2,
    'Independent real PE verifies count consumption, wait-all atomicity, overflow and cross-thread timed release');
 const worker=result.threads.find(t=>t.id!==String(p.threadId)),workerCalls=result.ntCalls.filter(c=>c.threadId===worker?.id),
    delayed=workerCalls.some(c=>c.number===T.IDS.delay&&c.status===null),released=workerCalls.some(c=>c.number===T.IDS.releaseSemaphore&&c.status===0);
 observations.push({wineGate,idleSleeps:result.idleSleeps,threads:result.threads,workerDelayed:delayed,workerReleased:released});
 // Compilation/runnable work may consume the worker's whole 20 ms delay;
 // then no host idle sleep is needed. Verify the actual guest wait/release
 // and independent worker return instead of a host scheduling coincidence.
 check(result.threads.length===2&&result.threads.every(t=>t.state==='exited')&&worker?.exitCode==='19'&&delayed&&released,
    'A distinct real worker waits and releases the permit before completing successfully: '+JSON.stringify(observations.at(-1)));
 check(!scheduler.objects.has(h)&&![...scheduler.objects.values()].some(o=>o.kind==='semaphore'),'Original CloseHandle retires every semaphore');
 p.close();check(m.usage().mappedBytes===0,'Semaphore threads and owned process mappings clean up');
}
console.log(JSON.stringify({passed:true,checks,observations,originalWineWrappers:true,realGuestThreadRelease:true,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
