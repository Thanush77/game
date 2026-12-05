// SPDX-License-Identifier: GPL-2.0-or-later
// Original Wine dispatcher and authored callback DLL on the Wasm executor.
// This checks callback/context/scheduling semantics, not GTA or presentation.
(function(root,factory) {
    const node=typeof module==='object'&&module.exports;
    const api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'):root.PCWindowsWasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'):root.PCWindowsProcess,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'):root.PCWindowsThreads,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsCallbacks.js'):root.PCWindowsCallbacks,node);
    if(node){module.exports=api;if(require.main===module)api.run().then(r=>console.log(JSON.stringify(r,null,2)))
        .catch(e=>{console.error(e.stack,e.callbackState);process.exitCode=1;});}
    else root.PCWindowsCallbackTests=api;
})(globalThis,function(E,W,P,T,C,node) {
    'use strict';
    const TABLE=0x73009000n,DATA=0x73008000n,GATE=0x71000100n,TEB=0x72000000n;
    async function run(resource) {
        const start=performance.now();let checks=0,originalCallbacks=0;
        const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
        const input=async name=>new Uint8Array(resource?await resource(name):require('fs').readFileSync(
            name==='callbacks.dll'?process.argv[2]:require('path').join(__dirname,'../PCGameRuntime/Fixtures/jit-free-wine-process',name)));
        const sources=await Promise.all(['ntdll.dll','kernel32.dll','kernelbase.dll','process-main.exe','callbacks.dll'].map(async name=>({name,bytes:await input(name)})));
        const put=(m,a,n)=>m.writeLoader(a,W.wordBytes(n)),get=(m,a)=>new DataView(m.read(a,8).buffer).getBigUint64(0,true);
        const payload=(mode,depth=3)=>{const b=new Uint8Array(16),v=new DataView(b.buffer);v.setUint32(0,mode,true);v.setUint32(4,depth,true);v.setBigUint64(8,99n,true);return b;};
        const same=(a,b)=>a.core.every((v,i)=>v===b.core[i])&&a.xmm.every((v,i)=>v===b.xmm[i]);
        const cases=[];
        for(const wineGate of [true,false]) {
            const p=new P.WindowsProcess({modules:sources,main:'process-main.exe',preload:['callbacks.dll'],
                preinitialized:['ntdll.dll','kernel32.dll','kernelbase.dll','callbacks.dll'],useWineGate:wineGate,maximumPages:512}).prepare();
            p.installUnixBridge();const m=p.memory;
            const cb=p.modules.get('callbacks.dll').image,
                address=name=>cb.base+BigInt(cb.exportEntry(name).rva);
            put(m,address('CallbackReturn'),p.resolve('ntdll.dll','NtCallbackReturn'));
            put(m,address('CallbackNested'),p.resolve('ntdll.dll','NtQuerySystemTime'));
            put(m,address('CallbackDelay'),p.resolve('ntdll.dll','NtDelayExecution'));
            put(m,0x73000058n,TABLE);put(m,TABLE,address('CallbackEntry'));
            let mode=1,capacity=8,depth=3,observed=null,restoreChecks=0;
            const original=p.service.bind(p),channel=new E.HostCallChannel(m);
            p.service=async gate=> {
                const number=Number(m.state().registers[0]&0xffffffffn);
                if(number!==0x5a)return original(gate);
                const {args}=W.ntArguments(m,1,gate),before=m.saveContext(),exception=m.read(TEB,8);
                const inside=p.userCallbacks.stats().activeDepth!==0,
                    requestedDepth=inside?Number(get(m,args[0])):depth,
                    data=payload(inside?(requestedDepth>1?5:1):mode,inside?requestedDepth-1:requestedDepth),
                    result=await p.userCallbacks.invoke(0,data,capacity,{wineGate:gate});
                check(same(before,m.saveContext()),'Exact GPR/flags/XMM/segment/control and boundary state restored');
                check(m.read(TEB,8).every((v,i)=>v===exception[i]),'Original TEB exception list restored');restoreChecks++;
                if(!inside)observed=result;
                return channel.local(()=>{
                    if(!result.status&&result.bytes.length===8)put(m,args[0],inside?100n:new DataView(result.bytes.buffer).getBigUint64(0,true));
                    return result.status;
                },{wineGate:gate});
            };
            const service=new C.UserCallbacks(p,{budget:100000,timeoutMs:5000});
            const invoke=async value=> {
                mode=value;observed=null;put(m,DATA,3n);p.state='running';
                if(p.scheduler)p.scheduler.close();p.scheduler=new T.WindowsScheduler(p,{budget:200000,timeoutMs:10000});
                const result=await p.scheduler.run(p.resolve('ntdll.dll','NtQuerySystemTime'),[DATA]);
                check(result.threads.every(t=>t.state==='exited'),'Original callback parent thread terminates normally');
                check(service.stats().activeDepth===0,'No callback frame leaks after returning');return result;
            };
            for(const value of [0,1,2,3,4,5]) {
                const result=await invoke(value);
                check(observed!==null&&Number(result.value)===(value===0?0x12345678:0),'Original KiUserCallbackDispatcher returns exact status');
                check(observed.bytes.length===(value?8:0),'Exact callback byte count');
                if(value)check(get(m,DATA)===(value===5?101n:99n),'Actual callback data copied to the parent output');
                originalCallbacks++;cases.push({route:wineGate?'wine-nt':'syscall',mode:value,status:Number(result.value),bytes:observed.bytes.length});
            }
            check(service.stats().maximumDepth===4&&service.stats().blockedCalls===1,'Nested callbacks preserve depth and reject scheduling inside callback');
            capacity=0;const small=await invoke(1);check(Number(small.value)===0xc0000023&&observed.bytes.length===0,'Over-capacity return does not copy any output');capacity=8;
            put(m,TABLE,0n);const missing=await invoke(1);check(Number(missing.value)===W.NT.ACCESS_VIOLATION&&!observed.bytes.length,'NULL callback table entry fails before execution');put(m,TABLE,address('CallbackEntry'));
            const scheduler=p.scheduler;let rejected=false;
            try {mode=6;put(m,DATA,3n);p.state='running';p.scheduler.close();p.scheduler=new T.WindowsScheduler(p,{budget:200000,timeoutMs:10000});await p.scheduler.run(p.resolve('ntdll.dll','NtQuerySystemTime'),[DATA]);}
            catch(e){rejected=String(e).includes('callback instruction/time limit');}
            check(rejected&&!service.stats().activeDepth,'Looping callback bounded and its stack frame retired');
            check(p.scheduler.retired>=100000&&p.scheduler.retired<=100100,'Callback instructions consume the real parent scheduler budget');
            // Invoke the genuine NtCallbackReturn with no active callback.
            p.scheduler.close();p.scheduler=new T.WindowsScheduler(p,{budget:1000,timeoutMs:10000});p.state='running';
            const inactive=await p.scheduler.run(p.resolve('ntdll.dll','NtCallbackReturn'),[0n,0n,0n]);
            check(Number(inactive.value)===0xc0000258,'No active callback returns STATUS_NO_CALLBACK_ACTIVE');
            check(restoreChecks>6&&scheduler!==p.scheduler,'Callbacks are owned per actual scheduler invocation');
            service.close();check(service.stats().closed&&p.userCallbacks===null,'Service releases its process binding');p.state='exited';p.close();
        }
        return {passed:true,checks,originalCallbacks,cases,elapsedMs:performance.now()-start,
            originalWineCallbackDispatcher:true,windowCreationTested:false,gtaVTested:false,nativeExecutableAllocation:false};
    }
    return {run};
});
