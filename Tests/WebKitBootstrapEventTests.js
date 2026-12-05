'use strict';
const fs=require('fs'),path=require('path'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
    T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),B=require('../PCGameRuntime/WebKitGuestEngine/WindowsBootstrapEvents.js');
(async()=>{let checks=0;const check=(ok,s)=>{checks++;if(!ok)throw Error(s);};
for(const wineGate of [true,false]){
    const dir=path.join(__dirname,'../PCGameRuntime/Fixtures/jit-free-wine-process'),names=['process-main.exe','ntdll.dll','kernel32.dll','kernelbase.dll'],
        p=new P.WindowsProcess({modules:names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(path.join(dir,name)))})),main:'process-main.exe',
            preinitialized:names.slice(1),useWineGate:wineGate}).prepare(),m=p.memory,a=0x7300e000n;
    const scheduler=new T.WindowsScheduler(p);p.scheduler=scheduler;const boot=new B.BootstrapEvents(p,scheduler),old=p.service.bind(p);
    p.service=gate=>boot.supports(Number(m.state().registers[0]&0xffffffffn))?boot.call(gate):old(gate);
    check(await p.procedure(p.resolve('ntdll.dll','NtCreateEvent'),[a,0x1f0003n,0n,0n,0n])===0n,'Original NT event creates during DLL bootstrap');
    const h=new DataView(m.read(a,8).buffer).getBigUint64(0,true);check(scheduler.objects.get(h)?.kind==='event','Bootstrap publishes an actual owned scheduler event');
    check(await p.procedure(p.resolve('ntdll.dll','NtSetEvent'),[h,a+8n])===0n&&new DataView(m.read(a+8n,4).buffer).getUint32(0,true)===0,'Bootstrap set returns the real previous state');
    check(await p.procedure(p.resolve('ntdll.dll','NtResetEvent'),[h,a+8n])===0n&&new DataView(m.read(a+8n,4).buffer).getUint32(0,true)===1,'Bootstrap reset returns the real previous state');
    await p.procedure(p.resolve('ntdll.dll','NtSetEvent'),[h,0n]);m.writeLoader(a+16n,W.wordBytes(0n));p.state='running';
    const wait=await scheduler.run(p.resolve('ntdll.dll','NtWaitForSingleObject'),[h,0n,a+16n]);p.state='prepared';
    check(wait.value===0n&&wait.threads.every(t=>t.state==='exited')&&scheduler.objects.get(h).signaled,'Scheduled thread sees the same pre-entry manual event');
    check(await p.procedure(p.resolve('ntdll.dll','NtClose'),[h])===0n&&!scheduler.objects.has(h),'One event ownership survives until its genuine close');
    check(await p.procedure(p.resolve('ntdll.dll','NtCreateEvent'),[a,0xdeadbeef001f0003n,0n,0xabcd00000000n,0x7f00000000n])===0n,
        'Original NT ignores upper ABI padding in ACCESS_MASK, EVENT_TYPE and BOOLEAN');
    const padded=new DataView(m.read(a,8).buffer).getBigUint64(0,true);
    check(scheduler.objects.get(padded).manual&&!scheduler.objects.get(padded).signaled,'Padded false BOOLEAN remains an unsignaled manual event');
    await p.procedure(p.resolve('ntdll.dll','NtClose'),[padded]);
    const prior=m.read(a,8);check(await p.procedure(p.resolve('ntdll.dll','NtCreateEvent'),[a+1n,0x1f0003n,0n,9n,0n])!==0n&&m.read(a,8).every((v,i)=>v===prior[i]),'Invalid event fails atomically');
    p.close();check(m.usage().mappedBytes===0,'All startup event/process maps retire');
}
console.log(JSON.stringify({passed:true,checks,routes:['wine-nt','syscall'],bootstrapAndScheduledOwnership:true,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
