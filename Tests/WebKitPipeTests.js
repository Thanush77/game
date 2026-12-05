// Original Windows named-pipe wrappers and real cross-address-space messages.
'use strict';
const fs=require('fs'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
    L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),N=require('../PCGameRuntime/WebKitGuestEngine/WindowsPipes.js');
(async()=>{let checks=0;const check=(b,label)=>{checks++;if(!b)throw Error(label);},root='PCGameRuntime/Fixtures/jit-free-wine-process/',
    names=['process-main.exe','ntdll.dll','kernelbase.dll','kernel32.dll'],nlsRoot='ThirdParty/downloads/madeira/wine/nls/',
    modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))})),config={modules,main:names[0],
        nls:{ansi:new Uint8Array(fs.readFileSync(nlsRoot+'c_1252.nls')),oem:new Uint8Array(fs.readFileSync(nlsRoot+'c_437.nls')),case:new Uint8Array(fs.readFileSync(nlsRoot+'l_intl.nls'))},
        extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:new Uint8Array(fs.readFileSync(nlsRoot+name))}))};
for(const wineGate of [false,true]){
    const server=new P.WindowsProcess({...config,useWineGate:wineGate,processId:101n,threadId:102n}).prepare(),
        client=new P.WindowsProcess({...config,useWineGate:wineGate,processId:201n,threadId:202n}).prepare(),pipes=new N.Pipes(),a=0x7300e000n;
    for(const p of [server,client]){pipes.bind(p);const old=p.service.bind(p);p.service=gate=>{const n=Number(p.memory.state().registers[0]&0xffffffffn);
            return pipes.supports(p,n,gate)?pipes.call(p,gate):old(gate);};p.installUnixBridge();const loader=await new L.PreloadedLoader(p).initialize();await loader.attach('kernel32.dll');
        const text='\\\\.\\pipe\\owned-test-'+wineGate;p.memory.writeLoader(a,Array.from(text+'\0',c=>[c.charCodeAt(0),0]).flat());}
    const call=(p,name,args)=>p.procedure(p.resolve('kernel32.dll',name),args),nt=(p,name,args)=>p.procedure(p.resolve('ntdll.dll',name),args),
        get32=(p,at)=>new DataView(p.memory.read(at,4).buffer).getUint32(0,true),error=p=>get32(p,0x72000068n);
    const h=await call(server,'CreateNamedPipeW',[a,3n,7n,255n,4096n,4096n,1000n,0n]);
    check(h!==0xffffffffffffffffn&&pipes.stats().instances===1,'Original CreateNamedPipe creates a real message-mode server: '+error(server));
    check(await call(server,'ConnectNamedPipe',[h,0n])===0n&&error(server)===536,'Unconnected NOWAIT server returns ERROR_PIPE_LISTENING');
    const c=await call(client,'CreateFileW',[a,0xc0000000n,3n,0n,3n,0n,0n]);
    check(c!==0xffffffffffffffffn&&pipes.stats().handles===2,'Original CreateFile connects the real peer endpoint: '+error(client));
    check(await call(server,'ConnectNamedPipe',[h,0n])===0n&&error(server)===535,'Already connected server reports ERROR_PIPE_CONNECTED');
    client.memory.writeLoader(a+512n,[1,0,0,0,1,0,0,0]);
    check(await nt(client,'NtSetInformationFile',[c,a+256n,a+512n,8n,23n])===0n,'Client switches to bounded message-read/NOWAIT mode');
    check(await call(server,'GetNamedPipeHandleStateW',[h,a+256n,a+260n,0n,0n,0n,0n])===1n&&get32(server,a+256n)===3&&get32(server,a+260n)===1,
        'Original state query returns real read/completion mode and instance count');
    client.memory.writeLoader(a+512n,Array.from(Buffer.from('actual message')));
    check(await call(client,'WriteFile',[c,a+512n,14n,a+256n,0n])===1n&&get32(client,a+256n)===14&&pipes.stats().queuedBytes===14,'Only actual client bytes enter server queue');
    server.memory.writeLoader(a+512n,new Uint8Array(32).fill(0xaa));
    check(await call(server,'ReadFile',[h,a+512n,6n,a+256n,0n])===0n&&error(server)===234&&get32(server,a+256n)===6&&
        Buffer.from(server.memory.read(a+512n,6)).toString()==='actual','Message prefix is real and reports ERROR_MORE_DATA');
    check(server.memory.read(a+518n,26).every(x=>x===0xaa)&&pipes.stats().queuedBytes===8,'Partial read preserves untouched destination tail and message remainder');
    check(await call(server,'ReadFile',[h,a+512n,32n,a+256n,0n])===1n&&get32(server,a+256n)===8&&
        Buffer.from(server.memory.read(a+512n,8)).toString()===' message','Remaining message bytes arrive unchanged');
    check(await call(server,'ReadFile',[h,a+512n,32n,a+256n,0n])===0n&&error(server)===232&&get32(server,a+256n)===0,'Empty NOWAIT read fails instead of fabricating data');
    server.memory.writeLoader(a+512n,[7,8,9]);
    check(await call(server,'WriteFile',[h,a+512n,3n,a+256n,0n])===1n&&await call(client,'ReadFile',[c,a+512n,3n,a+256n,0n])===1n&&
        client.memory.read(a+512n,3).join(',')==='7,8,9','Duplex reply consists solely of real server writes');
    const queued=pipes.stats().queuedBytes;check(await call(client,'WriteFile',[c,0xdeadbeefn,3n,a+256n,0n])===0n&&pipes.stats().queuedBytes===queued,'Faulting source creates no pipe message');
    check(await call(server,'DisconnectNamedPipe',[h])===1n&&pipes.stats().queuedBytes===0,'Disconnect releases both message queues');
    check(await call(client,'WriteFile',[c,a+512n,3n,a+256n,0n])===0n&&error(client)===233,'Disconnected peer cannot write');
    check(await call(client,'CloseHandle',[c])===1n&&await call(server,'CloseHandle',[h])===1n&&pipes.stats().instances===0&&pipes.stats().handles===0,'Original endpoint close removes the real namespace and all ownership');
    check(await nt(server,'NtClose',[h])===BigInt(W.NT.INVALID_HANDLE),'Stale endpoint handles fail normally');
    pipes.close();server.close();client.close();check(server.memory.usage().mappedBytes===0&&client.memory.usage().mappedBytes===0,'Both independent address spaces clean up');
}
console.log(JSON.stringify({passed:true,checks,originalWineWrappers:true,realCrossProcessMessages:true,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
