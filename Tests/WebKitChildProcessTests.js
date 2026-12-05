// Original Wine NT/Win32 wrappers, independent child PE, exact isolation.
'use strict';
const fs=require('fs'),path=require('path'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
    W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),S=require('../PCGameRuntime/WebKitGuestEngine/WindowsChildProcesses.js'),
    L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),
    I=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcessInfo.js');
(async()=>{const fixture=process.argv[2];if(!fixture)throw Error('Real compiled child executable required');
let checks=0;const check=(b,m)=>{checks++;if(!b)throw Error(m);},root='PCGameRuntime/Fixtures/jit-free-wine-process/',
    libraries=['ntdll.dll','kernelbase.dll','kernel32.dll'].map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))})),
    executable=new Uint8Array(fs.readFileSync(path.join(fixture,'child-main.exe')));
for(const wineGate of [false,true]){
    const nlsRoot='ThirdParty/downloads/madeira/wine/nls/';
    let created=0;const config={modules:[{name:'child-main.exe',bytes:executable},...libraries],main:'child-main.exe',
            nls:{ansi:new Uint8Array(fs.readFileSync(nlsRoot+'c_1252.nls')),oem:new Uint8Array(fs.readFileSync(nlsRoot+'c_437.nls')),case:new Uint8Array(fs.readFileSync(nlsRoot+'l_intl.nls'))},
            extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:new Uint8Array(fs.readFileSync(nlsRoot+name))})),
            useWineGate:wineGate,threading:true,initializeHeap:true,procedureLimits:{budget:1000000,timeoutMs:10000}},
        parent=new P.WindowsProcess({...config,imagePath:'C:\\game\\child-main.exe',currentDirectory:'C:\\game\\',commandLine:'root guest',processId:1001n,threadId:1002n}).prepare(),
        session=new S.ChildProcesses({createProcess:c=>{created++;return new P.WindowsProcess({...config,...c,modules:config.modules,main:c.main}).prepare();},
            runProcess:async p=>{p.installUnixBridge();const loader=await new L.PreloadedLoader(p).initialize();
                const admitted=p.sourceBytes;check(p.discardPreparedSources()===admitted&&admitted>0&&p.sourceBytes===0&&p.sources.size===0,
                    'Original loader validation releases duplicate sources before real DLL attach and EXE execution');
                await loader.attach('kernel32.dll');await loader.attach(p.main);
                check(new DataView(p.memory.read(p.resolve(p.main,'ChildStage'),4).buffer).getUint32(0,true)===0,'Original EXE dependency attach never invokes its main entry as DllMain');
                p.state='running';p.scheduler=new T.WindowsScheduler(p,{budget:1000000,timeoutMs:10000});
                const result=await p.scheduler.run(p.modules.get(p.main).image.base+BigInt(p.modules.get(p.main).image.entry),[]);p.state='exited';return result;}}),m=parent.memory,a=0x7300d000n,
        get64=at=>new DataView(m.read(at,8).buffer).getBigUint64(0,true),get32=at=>new DataView(m.read(at,4).buffer).getUint32(0,true),
        put64=(at,n)=>m.writeLoader(at,W.wordBytes(BigInt(n))),put32=(at,n)=>m.writeLoader(at,W.wordBytes(BigInt(n)).slice(0,4)),
        call=(dll,name,args)=>parent.procedure(parent.resolve(dll,name),args),nt=(name,args)=>call('ntdll.dll',name,args),
        win=(name,args)=>call('kernel32.dll',name,args);
    let rejectedRelease=false;try{parent.discardPreparedSources();}catch(_){rejectedRelease=true;}
    check(rejectedRelease&&parent.sourceBytes>0,'Unvalidated processes retain their independent input copies');
    session.bind(parent);const info=new I.ProcessInfo(parent,{processes:()=>[...session.records.values()]});parent.processInfo=info;
    const old=parent.service.bind(parent);parent.service=gate=>{const n=Number(m.state().registers[0]&0xffffffffn);
        return session.supports(parent,n)?session.call(parent,gate):info.supports(n)?info.call(gate):old(gate);};
    const params=a+0x400n;m.writeLoader(params,new Uint8Array(0x100));put32(params,0x100);put32(params+4n,0x90);put32(params+8n,1);
    const string=(at,where,text)=>{const b=new Uint8Array((text.length+1)*2),d=new DataView(b.buffer);for(let i=0;i<text.length;i++)d.setUint16(i*2,text.charCodeAt(i),true);
        m.writeLoader(where,b);const u=new Uint8Array(16),v=new DataView(u.buffer);v.setUint16(0,text.length*2,true);v.setUint16(2,b.length,true);v.setBigUint64(8,where,true);m.writeLoader(at,u);};
    const imagePath='C:\\game\\child-main.exe';string(params+0x60n,a+0x600n,imagePath);string(params+0x38n,a+0x700n,'C:\\game');
    string(params+0x70n,a+0x800n,imagePath+' --owned-child');m.writeLoader(a+0x900n,Array.from('SESSION_MARKER=present\0\0',c=>[c.charCodeAt(0),0]).flat());put64(params+0x80n,a+0x900n);
    m.writeLoader(a+0xb00n,Array.from('\\??\\'+imagePath,c=>[c.charCodeAt(0),0]).flat());
    const attributes=a+0xa00n;put64(attributes,104);const attr=(offset,kind,size,address,ret=0n)=>m.writeLoader(attributes+BigInt(offset),[kind,size,address,ret].flatMap(n=>Array.from(W.wordBytes(n))));
    attr(8,0x20005n,BigInt(('\\??\\'+imagePath).length*2),a+0xb00n);attr(40,0x10003n,16n,a+32n,a+48n);attr(72,6n,64n,a+128n,a+200n);
    const args=[a,a+8n,0x1fffffn,0x1fffffn,0n,0n,0n,1n,params,a+256n,attributes];
    const creation=await nt('NtCreateUserProcess',args);
    check(creation===0n&&created===1,'Original NT creates a real owned child: '+creation.toString(16)+' '+JSON.stringify(session.calls));
    const processHandle=get64(a),threadHandle=get64(a+8n),record=[...session.records.values()].find(r=>r.parentId),child=record.process;
    check(processHandle!==threadHandle&&session.stats().handles===2&&record.suspendCount===1&&record.execution===null,'Handles are distinct and suspended code has not run');
    check(child.memory!==m&&get64(a+32n)===child.processId&&get64(a+40n)===child.threadId&&get64(a+48n)===16n,'Client IDs belong to the actual isolated process');
    check(get64(a+128n)===child.modules.get(child.main).image.base+BigInt(child.modules.get(child.main).image.entry)&&get64(a+200n)===64n,'Image information comes from the actual child PE');
    const child32=name=>new DataView(child.memory.read(child.resolve(child.main,name),4).buffer).getUint32(0,true);
    check(child32('ChildStage')===0,'Suspension prevents any main-entry writes');
    const scratch=0x79000000n;m.map(scratch,4096,3);
    check(await nt('NtQuerySystemInformation',[5n,scratch,4096n,a+16n])===0n,'Original NT enumerates the two actual guest processes');
    const next=get32(scratch);check(next>0&&get64(scratch+80n)===parent.processId&&get64(scratch+BigInt(next)+80n)===child.processId&&
        get64(scratch+BigInt(next)+88n)===parent.processId&&get32(scratch+BigInt(next))===0,'Snapshot includes actual child and its real parent, without invented entries');
    m.writeLoader(a+0xc00n,new Uint8Array(48));put32(a+0xc00n,48);put64(a+0xc40n,child.processId);put64(a+0xc48n,0);
    check(await nt('NtOpenProcess',[a+24n,0x410n,a+0xc00n,a+0xc40n])===0n,'Child can be opened by its actual process ID');
    const peer=get64(a+24n);check(await nt('NtReadVirtualMemory',[peer,child.resolve(child.main,'ChildStage'),a+16n,4n,a+64n])===0n&&get32(a+16n)===0&&get64(a+64n)===4n,
        'Query/read handle resolves the child address space, not same-VA parent data');
    check(await nt('NtClose',[peer])===0n,'Opened child-query handle retires normally');
    check(await win('GetExitCodeProcess',[processHandle,a+16n])===1n&&get32(a+16n)===259,'Real suspended process reports STILL_ACTIVE');
    check(await win('GetExitCodeThread',[threadHandle,a+16n])===1n&&get32(a+16n)===259,'Original Win32 thread query reports STILL_ACTIVE');
    put64(a+24n,0);check(await nt('NtWaitForSingleObject',[processHandle,0n,a+24n])===0x102n,'A suspended child does not signal a zero-timeout wait');
    check(await nt('NtReadVirtualMemory',[processHandle,child.modules.get(child.main).image.base,a+64n,8n,a+16n])===0n&&
        get64(a+16n)===8n&&m.read(a+64n,2).join(',')==='77,90','Parent reads the real child header through its owned handle');
    check(await win('ResumeThread',[threadHandle])===1n,'Original Win32 resume returns the previous suspension count');
    check(await nt('NtWaitForSingleObject',[processHandle,0n,0n])===0n&&record.state==='exited'&&!record.error,'Wait completes only after the real child finishes');
    check(child32('ChildStage')===2&&child32('ChildPID')===Number(child.processId)&&child32('ChildTID')===Number(child.threadId),
        'Child executed its own Wine identity, command line, environment and timed Sleep');
    check(child.procedureCache.size===0&&child.scheduler.cache.size===0&&record.reclaimedCompiledBlocks>0&&child.memory.usage().mappedBytes>0,
        'Completed child releases compiled code while retaining real address-space data and exit metadata');
    check(await win('GetExitCodeProcess',[processHandle,a+16n])===1n&&get32(a+16n)===73,'Win32 reads the actual executable return value');
    check(await win('GetExitCodeThread',[threadHandle,a+16n])===1n&&get32(a+16n)===73,'Main-thread exit is the real child result');
    check(parent.commandLine==='root guest'&&m.read(parent.resolve(parent.main,'ChildStage'),4).every(x=>x===0),'Parent image/data and command line remain untouched');
    const before=created;put64(a,0xfeed);args[1]=a;
    check(await nt('NtCreateUserProcess',args)===BigInt(W.NT.INVALID_PARAMETER)&&created===before&&get64(a)===0xfeedn,'Overlapping handles are rejected before constructing or publishing a child');
    args[1]=a+8n;args[6]=4n;check(await nt('NtCreateUserProcess',args)===BigInt(W.NT.NOT_SUPPORTED)&&created===before,'Unsupported inheritance is explicit, with no ghost process');
    args[6]=0n;args[1]=0xdeadbeefn;check(await nt('NtCreateUserProcess',args)===BigInt(W.NT.ACCESS_VIOLATION)&&created===before,'Unmapped output fails atomically');
    args[1]=a+8n;
    check(await nt('NtReadVirtualMemory',[threadHandle,0x140000000n,a+64n,8n,a+16n])===0xc0000024n,'A thread handle cannot masquerade as a process');
    check(await nt('NtResumeThread',[processHandle,a+16n])===0xc0000024n,'A process handle cannot masquerade as a thread');
    check(await win('CloseHandle',[threadHandle])===1n&&await win('CloseHandle',[processHandle])===1n&&session.stats().handles===0,'Original Win32 closes both owned handles');
    check(await nt('NtClose',[processHandle])===BigInt(W.NT.INVALID_HANDLE),'Closed child handle cannot be reused');
    session.runProcess=async p=>{
        p.state='running';p.scheduler=new T.WindowsScheduler(p,{budget:1,timeoutMs:10000});
        return p.scheduler.run(p.modules.get(p.main).image.base+BigInt(p.modules.get(p.main).image.entry),[]);
    };
    check(await nt('NtCreateUserProcess',args)===0n,'A second independently owned executable can be diagnosed');
    const limitedHandle=get64(a),limitedThread=get64(a+8n),limited=[...session.records.values()].find(r=>r.parentId&&r!==record);
    check(await win('ResumeThread',[limitedThread])===1n,'Limited child starts only after original ResumeThread');
    let limitedError;try{await nt('NtWaitForSingleObject',[limitedHandle,0n,0n]);}catch(e){limitedError=e;}
    const diagnostic=session.stats().children.find(r=>r.processId===String(limited.process.processId));
    check(limitedError&&diagnostic.state==='failed'&&diagnostic.exitCode===null&&diagnostic.error.includes('instruction/time limit'),
        'A real diagnostic stop remains failure, never a successful child exit');
    const limit=diagnostic.fault.schedulerState;
    check(limit&&limit.reason==='instruction budget'&&limit.retired===1&&limit.budget===1&&limit.threads.length===1&&
        limit.threads[0].id===String(limited.process.threadId),'Child report retains the exact scheduler reason and owned thread state');
    check(!limited.process.busy&&!limited.process.scheduler.running&&limited.process.procedureCache.size===0,
        'Failed child relinquishes the executor and its translations');
    check(await win('CloseHandle',[limitedThread])===1n&&await win('CloseHandle',[limitedHandle])===1n&&session.stats().handles===0,
        'Limited child handles retire normally');
    check(await nt('NtTerminateProcess',[0n,88n])===0n&&parent.state==='prepared','Initial Wine termination call preserves the calling thread for DLL shutdown');
    let exited;try{await nt('NtTerminateProcess',[0xffffffffffffffffn,88n]);}catch(e){exited=e;}
    check(exited instanceof S.ProcessExit&&exited.processId===parent.processId&&exited.exitCode===88n&&!parent.busy&&parent.state==='exited',
        'Actual NT self-termination stops guest execution with its requested status');
    await session.settle();check(parent.procedureCache.size===0&&m.usage().mappedBytes>0,
        'Settling real children also releases the exited root code cache without discarding process data');
    await session.close();check(child.memory.usage().mappedBytes===0&&session.stats().processes===0,'Every child address space and handle is retired');
    parent.close();check(m.usage().mappedBytes===0,'Parent cleanup remains independent');
}
console.log(JSON.stringify({passed:true,checks,originalWineWrappers:true,realChildEntryExecuted:true,independentAddressSpaces:true,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
