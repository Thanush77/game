// Original Wine exports and an authored CPU-only tick wait. The latter must
// finish without relying on a syscall to refresh the shared Windows clock.
'use strict';
const fs=require('fs'),path=require('path'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
    E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    const fixture=process.argv[2];if(!fixture)throw Error('Compiled independent process fixture required');
    let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
    for(const useWineGate of [false,true]){
        const root='PCGameRuntime/Fixtures/jit-free-wine-process/',libraries=['ntdll.dll','kernelbase.dll','kernel32.dll'],
            modules=libraries.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))}));
        modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(fixture,'child-main.exe')))});
        const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:libraries,useWineGate,
            procedureLimits:{budget:1000000,timeoutMs:10000}}).prepare(),m=p.memory,shared=0x7ffe0000n,
            tick=()=>p.procedure(p.resolve('kernel32.dll','GetTickCount64'),[]),
            readSystem=offset=>{const d=new DataView(m.read(shared+BigInt(offset),12).buffer);
                check(d.getUint32(4,true)===d.getUint32(8,true),'KSYSTEM_TIME high words agree');
                return BigInt(d.getUint32(4,true))<<32n|BigInt(d.getUint32(0,true));};
        const initial=await tick();check(initial>0n,'Original Wine GetTickCount64 observes a live virtual-boot clock');
        const data=m.read(shared,0x330),d=new DataView(data.buffer),system=readSystem(0x14),interrupt=readSystem(8),ticks=readSystem(0x320);
        check(system>=BigInt(Date.now()-1000)*10000n+116444736000000000n&&system<=BigInt(Date.now()+1000)*10000n+116444736000000000n,
            'Shared wall time uses the real Windows epoch and host wall clock');
        check(interrupt>=ticks*10000n&&interrupt<(ticks+1n)*10000n&&d.getUint32(0,true)===Number(ticks&0xffffffffn),
            'Monotonic interrupt time and both tick representations use matching units');
        check(d.getUint32(4,true)===0x1000000&&d.getBigUint64(0x300,true)===10000000n,
            'Tick multiplier and performance frequency match pinned Wine');
        check(d.getUint8(0x308)===(useWineGate?1:0)&&m.pointer(shared,E.WRITE)<0,
            'Clock updates preserve syscall selection and guest read-only permissions');
        const code=Uint8Array.from([0x49,0xba,0x20,0x03,0xfe,0x7f,0,0,0,0,
            0x41,0x8b,0x02,0x83,0xc0,4,0x41,0x8b,0x12,0x39,0xc2,0x72,0xf9,0xb8,42,0,0,0,0xc3]),address=0x79000000n;
        m.map(address,4096,E.READ|E.EXEC,code);
        const before=await tick(),calls=p.clocks.calls.length,result=await p.procedure(address,[]),after=await tick();
        check(result===42n&&after>=before+4n&&p.clocks.calls.length===calls,
            'CPU-only polling finishes as real time advances, without a clock syscall');
        await new Promise(resolve=>setTimeout(resolve,8));
        check(await p.procedure(p.resolve('ntdll.dll','NtGetTickCount'),[])>=after+4n,
            'Original NTDLL tick reads also advance after an idle host interval');
        const clockBefore=m.read(shared,0x330);m.hostPending={};
        await new Promise(resolve=>setTimeout(resolve,2));
        let rejected=false;try{p.updateSharedTime();}catch(_){rejected=true;}
        check(rejected&&m.read(shared,0x330).every((v,i)=>v===clockBefore[i]),
            'A clock refresh cannot mutate an address space lent to a pending host service');
        m.hostPending=null;
        p.close();check(m.usage().mappedBytes===0,'Clock ownership ends with its process');
    }
    console.log(JSON.stringify({passed:true,checks,originalWineTickExports:true,cpuOnlyPolling:true,gtaTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
