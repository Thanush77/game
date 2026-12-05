// Use original Wine Win32/NT exports, including the two-query GetSystemInfo
// path that must fill a usable page stride for ordinary Windows programs.
'use strict';
const fs=require('fs'),path=require('path'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
    W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
(async()=>{
    const fixture=process.argv[2];if(!fixture)throw Error('Independent process fixture required');
    let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
    for(const useWineGate of [false,true]){
        const root='PCGameRuntime/Fixtures/jit-free-wine-process/',libraries=['ntdll.dll','kernelbase.dll','kernel32.dll'],
            modules=libraries.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))}));
        modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(fixture,'child-main.exe')))});
        const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:libraries,useWineGate}).prepare(),
            m=p.memory,a=0x7300d000n,call=(dll,name,args)=>p.procedure(p.resolve(dll,name),args),
            query=(size,out=a,length=a+64n)=>call('ntdll.dll','NtQuerySystemInformation',[1n,out,BigInt(size),length]),
            read=()=>new DataView(m.read(a,80).buffer);
        for(const name of ['GetSystemInfo']){
            m.writeLoader(a,new Uint8Array(80).fill(0xa5));await call('kernel32.dll',name,[a]);const d=read();
            check(d.getUint32(4,true)===4096&&d.getUint32(40,true)===65536,name+' returns a nonzero page size and allocation granularity');
            check(d.getUint16(0,true)===9&&d.getUint16(2,true)===0&&d.getUint32(32,true)===1&&d.getBigUint64(24,true)===1n,
                name+' describes the real single-executor virtual x64 CPU');
            check(d.getBigUint64(8,true)===65536n&&d.getBigUint64(16,true)>d.getBigUint64(8,true)&&d.getUint32(36,true)===8664,
                name+' returns ordered guest address bounds and x64 processor type');
            check(m.read(a+48n,32).every(v=>v===0xa5),name+' stays inside the original 48-byte SYSTEM_INFO output');
        }
        m.writeLoader(a,new Uint8Array(80).fill(0xa5));
        check(await query(16)===0n&&read().getUint32(64,true)===12&&m.read(a+12n,4).every(v=>v===0xa5),
            'Original NT CPU query accepts a larger buffer, reports 12 bytes and preserves its tail');
        let d=read();check(d.getUint16(0,true)===9&&d.getUint16(2,true)===6&&d.getUint16(4,true)===1&&d.getUint16(6,true)===1,
            'CPU family, revision and executor count match the deterministic virtual CPUID');
        check(d.getUint32(8,true)===0x2001200a,'Feature mask includes only the implemented virtual TSC/CMOV/SSE/SSE2/NX capabilities');
        m.writeLoader(a,new Uint8Array(80).fill(0xa5));
        check(await query(11)===BigInt(W.NT.INFO_LENGTH)&&read().getUint32(64,true)===12&&m.read(a,16).every(v=>v===0xa5),
            'A short CPU output reports its required size without publishing a prefix');
        const before=m.read(a,80);
        check(await query(12,a,a+4n)===BigInt(W.NT.INVALID_PARAMETER)&&m.read(a,80).every((v,i)=>v===before[i]),
            'Overlapping CPU output and return-length cells fail atomically');
        check(await query(12,0xdeadbeefn)===BigInt(W.NT.ACCESS_VIOLATION)&&m.read(a,80).every((v,i)=>v===before[i]),
            'An unmapped CPU output cannot publish metadata or a return length');
        p.close();check(m.usage().mappedBytes===0,'Every independent system-info process releases its storage');
    }
    console.log(JSON.stringify({passed:true,checks,originalWineGetSystemInfo:true,virtualProcessorCount:1,gtaTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
