// Original Wine Toolhelp process/thread snapshots and anonymous view lifetime.
'use strict';
const fs=require('fs'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
    L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),S=require('../PCGameRuntime/WebKitGuestEngine/WindowsSections.js'),
    I=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcessInfo.js');
(async()=>{let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},root='PCGameRuntime/Fixtures/jit-free-wine-process/',
    names=['process-main.exe','ntdll.dll','kernelbase.dll','kernel32.dll'],nlsRoot='ThirdParty/downloads/madeira/wine/nls/';
for(const wineGate of [false,true]){
    const p=new P.WindowsProcess({modules:names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))})),main:names[0],
        imagePath:'C:\\Process-Main.exe',useWineGate:wineGate,extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
            .map(([name,type,id])=>({type,id,bytes:new Uint8Array(fs.readFileSync(nlsRoot+name))})),
        nls:{ansi:new Uint8Array(fs.readFileSync(nlsRoot+'c_1252.nls')),
            oem:new Uint8Array(fs.readFileSync(nlsRoot+'c_437.nls')),case:new Uint8Array(fs.readFileSync(nlsRoot+'l_intl.nls'))}}).prepare(),m=p.memory,a=0x7300e000n;
    p.installUnixBridge();const sections=new S.Sections(p),info=new I.ProcessInfo(p),old=p.service.bind(p);p.processInfo=info;
    p.service=gate=>{const n=Number(m.state().registers[0]&0xffffffffn);return sections.supports(n)?sections.call(gate):info.supports(n)?info.call(gate):old(gate);};
    const loader=await new L.PreloadedLoader(p).initialize();await loader.attach('kernel32.dll');
    const call=(module,name,args)=>p.procedure(p.resolve(module,name),args),get32=at=>new DataView(m.read(at,4).buffer).getUint32(0,true),
        get64=at=>new DataView(m.read(at,8).buffer).getBigUint64(0,true),put32=(at,n)=>m.writeLoader(at,W.wordBytes(BigInt(n)).slice(0,4));
    const directoryName='\\BaseNamedObjects',directoryBytes=Uint8Array.from([...directoryName].flatMap(c=>[c.charCodeAt(0),0])),
        unicodeAt=a+640n,attributesAt=a+736n,outputAt=a+800n,unicode=new Uint8Array(16),unicodeView=new DataView(unicode.buffer),objectAttributes=new Uint8Array(48),objectView=new DataView(objectAttributes.buffer);
    unicodeView.setUint16(0,directoryBytes.length,true);unicodeView.setUint16(2,directoryBytes.length,true);unicodeView.setBigUint64(8,a+672n,true);
    objectView.setUint32(0,48,true);objectView.setBigUint64(16,unicodeAt,true);
    m.writeLoader(unicodeAt,unicode);m.writeLoader(a+672n,directoryBytes);m.writeLoader(attributesAt,objectAttributes);
    let directoryFailure='';try{await call('ntdll.dll','NtOpenDirectoryObject',[outputAt,6n,attributesAt]);}catch(error){directoryFailure=String(error);}
    check(directoryFailure.includes('"objectName":"\\\\BaseNamedObjects"')&&directoryFailure.includes('"desiredAccess":"6"'),
        'Unsupported original directory open preserves bounded object-name context without fabricating success: '+directoryFailure);
    check(await call('ntdll.dll','NtQuerySystemInformation',[5n,0n,0n,a])===BigInt(W.NT.INFO_LENGTH)&&get32(a)>256,'Original query negotiates the complete process/thread extent');
    const size=get32(a);m.writeLoader(a+16n,new Uint8Array(size).fill(0x55));
    check(await call('ntdll.dll','NtQuerySystemInformation',[5n,a+16n,BigInt(size-1),a])===BigInt(W.NT.INFO_LENGTH)&&m.read(a+16n,size).every(b=>b===0x55),'Short process information leaves every output byte unchanged');
    check(await call('ntdll.dll','NtQuerySystemInformation',[5n,a+16n,BigInt(size),a])===0n,'Original NT process information succeeds at exact capacity');
    check(get32(a+16n)===0&&get32(a+20n)===1&&get64(a+96n)===p.processId&&get64(a+104n)===0n,'Exactly the real root guest process is returned; no invented parent/launcher');
    const h=await call('kernel32.dll','CreateToolhelp32Snapshot',[6n,0n]);
    check(h!==0n&&h!==0xffffffffffffffffn&&sections.handles.has(h),'Original Toolhelp snapshot: '+JSON.stringify({handle:String(h),lastError:get32(0x72000068n),sections:sections.calls,processInfo:info.calls}));
    put32(a,568);check(await call('kernel32.dll','Process32FirstW',[h,a])===1n,'Original process iterator reads the persisted snapshot');
    check(get32(a+8n)===Number(p.processId)&&get32(a+28n)===1&&get32(a+32n)===0,'Iterator reports actual guest identity/thread count');
    const b=m.read(a+44n,520),end=b.findIndex((_,i)=>i%2===0&&b[i]===0&&b[i+1]===0);
    check(new TextDecoder('utf-16le').decode(b.slice(0,end))==='Process-Main.exe','Iterator preserves the actual image-path spelling, separate from canonical module lookup');
    check(await call('kernel32.dll','Process32NextW',[h,a])===0n&&get32(0x72000068n)===18,'Enumeration ends after the actual process');
    put32(a,28);check(await call('kernel32.dll','Thread32First',[h,a])===1n&&get32(a+8n)===Number(p.threadId)&&get32(a+12n)===Number(p.processId),'Original thread iterator reports actual TEB thread ID');
    check(await call('kernel32.dll','Thread32Next',[h,a])===0n,'No uncreated worker thread is invented');
    check(await call('kernel32.dll','CloseHandle',[h])===1n&&sections.stats().liveSections===0&&sections.stats().liveViews===0,'Original snapshot close releases all section ownership');
    m.writeLoader(a+256n,new Uint8Array(48));put32(a+256n,48);m.writeLoader(a+320n,[...W.wordBytes(p.processId),...W.wordBytes(0n)]);
    check(await call('ntdll.dll','NtOpenProcess',[a,0x410n,a+256n,a+320n])===0n,'Original NT opens the actual guest process for query/read');
    const process=get64(a);check(info.handles.has(process),'A real owned process handle is published');
    const image=p.modules.get(p.main).image.base;
    check(await call('ntdll.dll','NtReadVirtualMemory',[process,image,a+32n,8n,a+16n])===0n&&get64(a+16n)===8n&&m.read(a+32n,8).every((v,i)=>v===m.read(image,8)[i]),'Original NT reads actual mapped PE bytes from the owned process');
    const nameLength=await call('kernel32.dll','K32GetModuleFileNameExW',[process,0n,a+512n,260n]);
    check(nameLength>0n&&new TextDecoder('utf-16le').decode(m.read(a+512n,Number(nameLength)*2))==='C:\\Process-Main.exe','Original Win32 module query observes the actual PEB and Wine loader records');
    m.map(0x79000000n,2,1,[0xaa,0xbb]);m.writeLoader(a+32n,[0x55,0x55,0x55,0x55]);
    check(await call('ntdll.dll','NtReadVirtualMemory',[process,0x79000000n,a+32n,4n,a+16n])===0x8000000dn&&get64(a+16n)===2n&&
        m.read(a+32n,4).join(',')==='170,187,85,85','ReadProcessMemory reports the exact readable prefix at a guest mapping boundary');
    m.writeLoader(a+320n,[...W.wordBytes(p.processId+1n),...W.wordBytes(0n)]);
    check(await call('ntdll.dll','NtOpenProcess',[a,0x410n,a+256n,a+320n])===0xc000000bn&&get64(a)===0n&&info.handles.size===1,
        'An absent launcher/process is never fabricated or opened');
    check(await call('ntdll.dll','NtClose',[process])===0n&&!info.handles.has(process),'Owned process handle closes normally');
    m.writeLoader(a+32n,W.wordBytes(4096n));
    check(await call('ntdll.dll','NtCreateSection',[a,0xf001fn,0n,a+32n,4n,0x8000000n,0n])===0n,'Original NT creates an anonymous read/write section');
    const object=get64(a);m.writeLoader(a+8n,W.wordBytes(0n));m.writeLoader(a+16n,W.wordBytes(0n));
    check(await call('ntdll.dll','NtQuerySection',[object,0n,a+128n,24n,a+160n])===0n&&get64(a+160n)===24n&&get64(a+144n)===4096n,
        'Original section query reports its actual committed extent');
    check(await call('ntdll.dll','NtMapViewOfSection',[object,0xffffffffffffffffn,a+8n,0n,0n,0n,a+16n,1n,0n,4n])===0n,'Original NT maps the genuine section backing');
    const base=get64(a+8n);m.writeLoader(base,[1,2,3,4]);
    m.writeLoader(a+40n,W.wordBytes(0n));m.writeLoader(a+48n,W.wordBytes(0n));
    check(await call('ntdll.dll','NtMapViewOfSection',[object,0xffffffffffffffffn,a+40n,0n,0n,0n,a+48n,1n,0n,4n])===BigInt(W.NT.NOT_SUPPORTED)&&
        get64(a+40n)===0n&&get64(a+48n)===0n&&sections.stats().liveViews===1,'A simultaneous second view fails explicitly without publishing copied shared storage');
    check(await call('ntdll.dll','NtClose',[object])===0n&&m.read(base,4).join(',')==='1,2,3,4'&&sections.stats().liveSections===1,'A mapped view retains its data after the last handle closes');
    check(await call('ntdll.dll','NtUnmapViewOfSection',[0xffffffffffffffffn,base+1n])===0n&&sections.stats().liveSections===0,'Interior unmap releases the final view and section bytes');
    check(await call('ntdll.dll','NtClose',[object])===BigInt(W.NT.INVALID_HANDLE),'A section cannot be closed twice');
    m.writeLoader(a,W.wordBytes(0x12345678n));
    check(await call('ntdll.dll','NtCreateSection',[a,0xf001fn,0n,a+32n,0x40n,0x8000000n,0n])===BigInt(W.NT.NOT_SUPPORTED)&&get64(a)===0n,
        'Unsupported executable sections preserve real failure and a null output handle');
    p.close();check(m.usage().mappedBytes===0&&sections.stats().bytes===0,'All guest snapshots and sections retire');
}
console.log(JSON.stringify({passed:true,checks,originalWineToolhelp:true,actualGuestIdentitiesOnly:true,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
