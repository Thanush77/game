// Exited launchers must release their backing without inventing an exit or
// disposing a live/host-owned context. No game inputs are involved.
'use strict';
const fs=require('fs'),path=require('path'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
    H=require('../PCGameRuntime/WebKitGuestEngine/WindowsChildProcesses.js'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
    L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js');
(async()=>{
    const fixture=process.argv[2];if(!fixture)throw Error('Independent process fixture required');
    let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
        root='PCGameRuntime/Fixtures/jit-free-wine-process/',modules=['ntdll.dll','kernelbase.dll','kernel32.dll']
            .map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))}));
    modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(fixture,'child-main.exe')))});
    const nlsRoot='ThirdParty/downloads/madeira/wine/nls/',nls={ansi:new Uint8Array(fs.readFileSync(nlsRoot+'c_1252.nls')),
        oem:new Uint8Array(fs.readFileSync(nlsRoot+'c_437.nls')),case:new Uint8Array(fs.readFileSync(nlsRoot+'l_intl.nls'))},
        extraNls=[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
            .map(([name,type,id])=>({type,id,bytes:new Uint8Array(fs.readFileSync(nlsRoot+name))}));
    const create=(processId,threadId)=>new P.WindowsProcess({modules,main:'child-main.exe',processId,threadId,nls,extraNls,
        preinitialized:['ntdll.dll','kernelbase.dll','kernel32.dll']}).prepare(),p=create(1001n,1002n),child=create(2000n,2001n),
        session=new H.ChildProcesses({createProcess:()=>{throw Error('Not a creation fixture');},runProcess:()=>{throw Error('No synthetic child execution');}}),
        record=session.bind(p),childRecord=session.bind(child,p.processId),binding=session.bindings.get(p),
        source=0x79000000n,initial=p.memory.memory.buffer.byteLength,expectedStart=p.modules.get(p.main).image.base+BigInt(p.modules.get(p.main).image.entry);
    p.installUnixBridge();const loader=await new L.PreloadedLoader(p).initialize();
    check(loader.records.size===p.modules.size&&loader.ntdll.name==='ntdll.dll','Retirement fixture registers real original Wine module records');
    p.memory.map(source,8*1024*1024,E.READ|E.WRITE);p.memory.writeLoader(source,[42]);
    const backing=p.memory.memory,bytes=p.memory.memory.buffer.byteLength;
    check(bytes>initial&&session.retireExitedRoot()===null&&p.memory.read(source,1)[0]===42,
        'An allocated live root is never retired');
    record.state='failed';p.state='failed';check(session.retireExitedRoot()===null&&p.memory.memory===backing,
        'Diagnostic failure preserves the actual failing address space');
    record.state='exited';record.exitCode=73n;p.state='exited';p.busy=true;
    check(session.retireExitedRoot()===null&&p.memory.memory===backing,'An executor still using its root context prevents retirement');
    p.busy=false;p.memory.hostPending={};check(session.retireExitedRoot()===null&&p.memory.memory===backing,
        'A pending host request retains the exact root address space');p.memory.hostPending=null;
    binding.handles.set(0x5b100000n,{record:childRecord,kind:'process',access:0x1fffff});
    const retired=session.retireExitedRoot();
    check(retired.processId==='1001'&&retired.exitCode==='73'&&retired.releasedBackingBytes===bytes-131072,
        'The retired real root records its exact exit status and released backing');
    check(record.state==='exited'&&record.exitCode===73n&&record.startAddress===expectedStart&&p.state==='closed',
        'Exit identity/start address remain available after resources close');
    check(loader.state==='closed'&&loader.records.size===0&&loader.modulePaths.size===0&&loader.ntdll===null,
        'The retired loader no longer holds any original module image copies');
    check(p.memory.usage().mappedBytes===0&&p.memory.memory!==backing&&p.memory.memory.buffer.byteLength===131072&&binding.handles.size===0,
        'Mappings, old linear memory and exited-process-owned handles are relinquished');
    check(child.state==='prepared'&&child.memory.usage().mappedBytes>0&&session.stats().processes===2,
        'A live child keeps its own independent address space and process identity');
    check(session.retireExitedRoot()===null,'Root retirement cannot happen twice');
    await session.close();check(child.state==='closed'&&child.memory.memory.buffer.byteLength===131072&&session.stats().processes===0,
        'Session teardown releases the child backing independently');
    const m=new E.GuestMemory();m.map(0x1000n,4096,E.READ|E.EXEC,[0x90]);const region=await E.compile(m,0x1000n,[0x90]),old=m.memory;
    let blocked=false;try{m.releaseBacking();}catch(_){blocked=true;}
    check(blocked&&m.memory===old,'A guest cannot drop backing while any mapping exists');
    m.unmap(0x1000n);m.releaseBacking();m.setState({rip:0x1000n});
    check(region.run(1)===E.STATUS.INVALIDATED&&m.state().retired===0,
        'Old compiled regions cannot execute against a replaced backing');
    console.log(JSON.stringify({passed:true,checks,retiredRootBackingBytes:bytes-131072,retainedExitedRootBytes:131072,gtaTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
