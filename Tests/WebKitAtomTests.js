'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
    P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),
    T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),A=require('../PCGameRuntime/WebKitGuestEngine/WindowsAtoms.js');
(async()=>{let checks=0;const check=(b,s)=>{checks++;if(!b)throw Error(s);},core='PCGameRuntime/Fixtures/jit-free-wine-process/',nr='ThirdParty/downloads/madeira/wine/nls/',read=p=>new Uint8Array(fs.readFileSync(p));
for(const wineGate of [false,true]){
 const modules=['ntdll.dll','kernel32.dll','kernelbase.dll'].map(name=>({name,bytes:read(core+name)}));modules.push({name:'atoms.exe',bytes:read(path.join(process.argv[2],'atoms.exe'))});
 const nls={ansi:read(nr+'c_1252.nls'),oem:read(nr+'c_437.nls'),case:read(nr+'l_intl.nls')},namespace=new A.AtomNamespace(nls.case),processes=[];
 for(const processId of [1001n,3001n]){const p=new P.WindowsProcess({modules,main:'atoms.exe',processId,threadId:processId+1n,useWineGate:wineGate,nls,
    extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:read(nr+name)})),
    procedureLimits:{budget:1000000,timeoutMs:10000}}).prepare();p.installUnixBridge();new A.AtomServices(p,namespace);
    p.clocks.transport=async r=>{const number=Number(BigInt('0x'+r.state.registers[0])&0xffffffffn),actual=number===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
        return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:actual))}))};};
    const loader=await new L.PreloadedLoader(p).initialize();await loader.attach('kernel32.dll');await loader.attach(p.main);processes.push(p);}
 const [p,other]=processes,m=p.memory,at=0x7300a000n,foreign=0x7300a000n,
    nt=(name,args,process=p)=>process.procedure(process.resolve('ntdll.dll',name),args),word=a=>new DataView(m.read(a,8).buffer).getBigUint64(0,true),
    get=a=>new DataView(m.read(a,2).buffer).getUint16(0,true),putString=(memory,a,s)=>memory.writeLoader(a,Array.from(s,c=>[c.charCodeAt(0)&255,c.charCodeAt(0)>>>8]).flat());
 for(const [name,id] of [['NtAddAtom',A.IDS.add],['NtFindAtom',A.IDS.find],['NtDeleteAtom',A.IDS.remove],['NtQueryInformationAtom',A.IDS.query]]){
    const b=m.read(p.resolve('ntdll.dll',name),8);check(b[3]===0xb8&&new DataView(b.buffer).getUint32(4,true)===id,'Pinned original NT atom identity '+name);}
 for(const c of [0,1,65,97,127,128,0xe9,0xff,0x131,0x3c3,0x410,0x430,0x1e9e,0xd800,0xffff])
    check(BigInt(namespace.upper(c))===await p.procedure(p.resolve('ntdll.dll','RtlUpcaseUnicodeChar'),[BigInt(c)]),'Exact original Wine case table mapping '+c);
 p.scheduler=new T.WindowsScheduler(p,{budget:1000000,timeoutMs:10000});p.state='running';const image=p.modules.get(p.main).image,result=await p.scheduler.run(image.base+BigInt(image.entry),[]);p.state='exited';
 check(result.value===78n&&new DataView(m.read(p.resolve(p.main,'AtomStage'),4).buffer).getUint32(0,true)===2,'Independent PE exercises actual GlobalAdd/Find/GetName/Delete and integral atoms');
 check(namespace.stats().atoms===0&&namespace.stats().references===0,'Actual guest fixture retires its counted global atoms');
 putString(m,at,'Across Process');other.memory.writeLoader(foreign,Array.from('ACROSS PROCESS',c=>[c.charCodeAt(0),0]).flat());
 check(await nt('NtAddAtom',[at,28n,at+128n])===0n,'First process creates a named atom');const atom=BigInt(get(at+128n));
 check(await nt('NtFindAtom',[foreign,28n,foreign+128n],other)===0n&&new DataView(other.memory.read(foreign+128n,2).buffer).getUint16(0,true)===Number(atom),'Another process in the same session finds the actual namespace identity');
 check(await nt('NtAddAtom',[foreign,28n,foreign+128n],other)===0n&&namespace.stats().references===2,'A second add retains the same global atom');
 check(await nt('NtQueryInformationAtom',[atom,0n,at+256n,8n,at+512n])===0xc0000023n&&get(at+256n)===2&&new DataView(m.read(at+512n,4).buffer).getUint32(0,true)===36,'Short atom query reports actual reference count, required capacity and no fabricated name');
 m.writeLoader(at+600n,new Uint8Array(8).fill(0x5a));
 check(await nt('NtQueryInformationAtom',[atom,0n,at+600n,64n,0xdead0000n])===BigInt(W.NT.ACCESS_VIOLATION)&&m.read(at+600n,8).every(b=>b===0x5a),'Invalid return-length pointer causes no partial query output');
 const previous=namespace.stats().references;
 check(await nt('NtAddAtom',[at,28n,0xdead0000n])===BigInt(W.NT.ACCESS_VIOLATION)&&namespace.stats().references===previous,'Bad add output does not increase reference count');
 check(await nt('NtAddAtom',[at,511n,at+128n])===BigInt(W.NT.INVALID_PARAMETER)&&namespace.stats().references===previous,'Malformed UTF-16 length cannot add a global atom');
 check(await nt('NtDeleteAtom',[atom],other)===0n&&namespace.stats().references===1,'A global reference releases across the real second address space');
 check(await nt('NtDeleteAtom',[atom])===0n&&namespace.stats().atoms===0&&await nt('NtFindAtom',[at,28n,at+128n])===0xc0000034n,'Last global reference retires its name and identity');
 check(await nt('NtDeleteAtom',[atom])===BigInt(W.NT.INVALID_HANDLE),'Stale atom cannot delete another name');
 const isolated=new A.AtomNamespace(nls.case);check(!isolated.records.has(Number(atom)),'An unrelated session does not inherit this global namespace');isolated.close();
 check(await nt('NtAddAtom',[0n,0n,at+128n])===BigInt(W.NT.INVALID_PARAMETER)&&await nt('NtAddAtom',[0xc001n,0n,at+128n])===BigInt(W.NT.INVALID_PARAMETER),'Invalid integer atoms are rejected');
 for(const process of processes){process.atoms.close();process.close();check(process.memory.usage().mappedBytes===0,'Owned atom adapter and process address space retire');}
 namespace.close();check(namespace.stats().closed&&namespace.stats().atoms===0,'Session teardown retires copied atom names');
}
console.log(JSON.stringify({passed:true,checks,originalWineWrappers:true,sharedSessionAtoms:true,originalNLSCaseMapping:true,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
