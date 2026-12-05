// The original pinned win32u wrapper, both NT routes, normal Wine cache semantics.
'use strict';
const fs=require('fs'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
    P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js');
(async()=>{let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);};
for(const wineGate of [false,true]) {
    const root='PCGameRuntime/Fixtures/jit-free-wine-d3d/windows/system32/',names=fs.readdirSync(root).filter(n=>n.endsWith('.dll')),
        p=new P.WindowsProcess({modules:[...names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))})),
            {name:'process-main.exe',bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/process-main.exe'))}],
            main:'process-main.exe',maximumModules:32,preinitialized:names,preload:['user32.dll'],useWineGate:wineGate,allowImportCycles:true,preserveDelayImports:true,
            apiSet:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-d3d/apiset.bin'))}).prepare();
    p.installUnixBridge();p.enableUser();const before=p.memory.read(0x73004000n,4096);let expected=0;
    for(const [mask,flags] of [[0n,0x80000001n],[1n,2n],[0xffffffffffffffffn,0n],[0xffff0000n,0x12345678n],
        [0xffff000000000000n,0x100000001n],[0xffffffffn,0xffffffffn],[0xffffffffn,0n]]) {
        expected=((expected&~Number(mask&0xffffffffn))|Number(flags&0xffffffffn))>>>0;
        check(await p.procedure(p.resolve('win32u.dll','NtUserModifyUserStartupInfoFlags'),[mask,flags])===1n,'Original wrapper returns BOOL TRUE');
        check(p.user.stats().startupFlags===expected,'Exact DWORD mask and unmasked OR semantics');
        check(p.memory.read(0x73004000n,4096).every((v,i)=>v===before[i]),'Cached flags never modify the PEB parameters');
    }
    p.close();check(p.user.stats().startupFlags===0&&p.memory.usage().mappedBytes===0,'Owned cached state and maps close');
}
console.log(JSON.stringify({passed:true,checks,originalWin32u:true,routes:['syscall','wine-nt'],gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
