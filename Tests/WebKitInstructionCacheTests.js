'use strict';
const fs=require('fs'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
(async()=>{let checks=0;const check=(b,s)=>{checks++;if(!b)throw Error(s);},root='PCGameRuntime/Fixtures/jit-free-wine-process/',
    names=['process-main.exe','ntdll.dll','kernelbase.dll','kernel32.dll'],modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))}));
for(const wineGate of [false,true]){
 const p=new P.WindowsProcess({modules,main:names[0],preinitialized:names.slice(1),useWineGate:wineGate}).prepare(),m=p.memory,code=0x79000000n;
 m.map(code,4096,7,[0xb8,42,0,0,0,0xc3]);check(await p.procedure(code)===42n&&p.procedureCache.size>0,'Actual guest executable populates translated cache');const oldRegion=p.procedureCache.get(String(code));
 const schedulerCache=new Map([['owned',{}]]);p.scheduler={cache:schedulerCache,handlesCall:()=>false,close:()=>schedulerCache.clear()};
 const flush=(h,a,n)=>p.procedure(p.resolve('ntdll.dll','NtFlushInstructionCache'),[h,a,n]);
 check(await flush(0xffffffffffffffffn,code,4096n)===0n&&!schedulerCache.size,'Original NT invalidates the actual process/scheduler instruction caches');
 check(!p.procedureCache.has(String(code))&&![...p.procedureCache.values()].includes(oldRegion),'No compiled region for the old guest code remains');
 m.writeLoader(code,[0xb8,43,0,0,0,0xc3]);check(await p.procedure(code)===43n,'Subsequent execution compiles and observes the new bytes');
 check(await flush(0xffffffffffffffffn,0n,0n)===0n,'Whole-process flush requires no native JIT permission');
 schedulerCache.set('sentinel',{});check(await flush(1234n,code,4096n)===BigInt(W.NT.INVALID_HANDLE)&&schedulerCache.has('sentinel'),'An unowned process handle cannot flush another address space');
 check(await flush(0xffffffffffffffffn,0xffffffffffffffffn,2n)===BigInt(W.NT.INVALID_PARAMETER)&&schedulerCache.has('sentinel'),'Wrapping cache range fails before any invalidation');
 p.close();check(m.usage().mappedBytes===0,'Cache cleanup does not retain guest mappings');
}
console.log(JSON.stringify({passed:true,checks,originalWineWrappers:true,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
