'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
    P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),S=require('../PCGameRuntime/WebKitGuestEngine/WindowsWinsock.js'),L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js');
(async()=>{let checks=0;const check=(b,s)=>{checks++;if(!b)throw Error(s);};
const m=new E.GuestMemory(),resolver=new S.Resolver(m,{computerName:'OwnedGuest'}),a=0x1000n,b=0x2000n,c=0x3000n,
    put=(where,n)=>m.writeLoader(where,W.wordBytes(BigInt(n))),text=where=>Buffer.from(m.read(where,32)).toString('ascii').split('\0')[0];
m.map(a,4096,3);m.map(b,4096,3);m.map(c,4096,3);
put(a,b);put(a+8n,0xabcdef0000000020n);
check(resolver.operate(3,a)===0&&text(b)==='OwnedGuest','Resolver returns the configured virtual computer name, ignoring upper DWORD padding');
const bad=(op,param,expected)=>{const saved=m.read(b,64),generation=m.generation;check(resolver.operate(op,param)===expected,'Resolver reports the real supported/invalid status');
    check(m.read(b,64).every((v,i)=>v===saved[i])&&m.generation===generation,'Rejected resolver call publishes no bytes or mapping changes');};
put(a+8n,1);bad(3,a,10014);put(a+8n,32);put(a,0xdeadbeefn);bad(3,a,10014);put(a,a);bad(3,a,10022);bad(3,0xdeadbeefn,10014);
for(const op of [0,1,2])bad(op,0n,10045);
put(a,c);put(a+8n,16);put(a+16n,b);put(a+24n,32);put(a+32n,b+32n);put(a+40n,(10n<<32n)|32n);
m.writeLoader(c,[2,0,0x1f,0x90,127,0,0,1,...Array(8).fill(0)]);
check(resolver.operate(4,a)===0&&text(b)==='127.0.0.1'&&text(b+32n)==='8080','Numeric IPv4 host and network-order service come from the caller sockaddr');
put(a+40n,(2n<<32n)|32n);bad(4,a,10045);
put(a+40n,(10n<<32n)|1n);bad(4,a,10014);
put(a+40n,(10n<<32n)|32n);put(a+16n,a);bad(4,a,10022);put(a+16n,b);put(a+32n,b);bad(4,a,10022);
put(a+32n,b+32n);m.writeLoader(c,[23,0]);bad(4,a,10047);
let unknown=false;try{resolver.operate(5,a);}catch(_){unknown=true;}check(unknown,'Out-of-table Unix operation remains an explicit fault');
for(const name of ['', 'bad name', 'x'.repeat(64)]){let rejected=false;try{new S.Resolver(m,{computerName:name});}catch(_){rejected=true;}check(rejected,'Virtual computer identity is bounded');}
const inputs=process.argv[2],core='PCGameRuntime/Fixtures/jit-free-wine-process/',nr='ThirdParty/downloads/madeira/wine/nls/';
for(const wineGate of [false,true]){
 const modules=['process-main.exe','ntdll.dll','kernel32.dll','kernelbase.dll'].map(name=>({name,bytes:new Uint8Array(fs.readFileSync(core+name))}));
 for(const name of ['ucrtbase.dll','ws2_32.dll'])modules.push({name,bytes:new Uint8Array(fs.readFileSync(path.join(inputs,'windows/system32',name)))});
 const transport=async r=>{const n=Number(BigInt('0x'+r.state.registers[0])&0xffffffffn);
    if(![0x31,0x5a].includes(n))throw Error('Unexpected original resolver service');
    const actual=n===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
    return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:actual))}))};};
 const p=new P.WindowsProcess({modules,main:'process-main.exe',useWineGate:wineGate,nls:{ansi:new Uint8Array(fs.readFileSync(nr+'c_1252.nls')),oem:new Uint8Array(fs.readFileSync(nr+'c_437.nls')),case:new Uint8Array(fs.readFileSync(nr+'l_intl.nls'))},
    extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:new Uint8Array(fs.readFileSync(nr+name))})),
    preload:['ws2_32.dll'],preserveDelayImports:true,procedureLimits:{budget:1000000,timeoutMs:10000}}).prepare(),memory=p.memory,d=0x73008000n,
    call=(dll,name,args)=>p.procedure(p.resolve(dll,name),args),v32=where=>new DataView(memory.read(where,4).buffer).getUint32(0,true),
    string=where=>Buffer.from(memory.read(where,64)).toString('ascii').split('\0')[0];
 p.clocks.transport=transport;p.installUnixBridge();p.enableWinsock({computerName:'OwnedGuest'});const loader=await new L.PreloadedLoader(p).initialize();await loader.attach('ws2_32.dll');
 check(loader.records.get('ws2_32.dll').attached&&p.unixBindings.some(x=>x.token===S.TOKEN.toString(16)),'Original Winsock DLL initialization registers its real owned resolver service');
 check(await call('ws2_32.dll','WSAStartup',[0x202n,d])===0n&&v32(d)===0x2020202,'Original WSAStartup publishes its actual version negotiation');
 check(await call('ws2_32.dll','gethostname',[d+512n,64n])===0n&&string(d+512n)==='OwnedGuest'&&p.winsock.calls.some(x=>x.op===3&&x.status===0),
    'Original gethostname crosses the real Wine Unix dispatcher with checked copied guest output');
 memory.writeLoader(d+600n,[2,0,0x1f,0x90,192,168,1,42,...Array(8).fill(0)]);
 check(await call('ws2_32.dll','getnameinfo',[d+600n,16n,d+640n,64n,d+704n,32n,10n])===0n&&string(d+640n)==='192.168.1.42'&&string(d+704n)==='8080',
    'Original numeric getnameinfo reaches the same owned service without DNS or network requests');
 memory.writeLoader(d+800n,Array(16).fill(0x5a));
 memory.writeLoader(d+900n,Buffer.from('192.0.2.1\0','ascii'));memory.writeLoader(d+1000n,new Uint8Array(48));
 memory.writeLoader(d+1000n,[4,0,0,0,2,0,0,0]);
 const dnsStatus=await call('ws2_32.dll','getaddrinfo',[d+900n,0n,d+1000n,d+800n]),dnsPointer=new DataView(memory.read(d+800n,8).buffer).getBigUint64(0,true);
 check(dnsStatus===10045n&&dnsPointer===0n&&p.winsock.calls.some(c=>c.op===0&&c.status===10045),
    'DNS/unsupported resolver operations fail explicitly without a manufactured address or authentication response: '+dnsStatus+' pointer '+dnsPointer+' calls '+JSON.stringify(p.winsock.calls));
 check(await call('ws2_32.dll','WSACleanup',[])===0n,'Original Winsock startup count is retired normally');
 p.close();check(memory.usage().mappedBytes===0,'All original Winsock guest maps retire');
}
console.log(JSON.stringify({passed:true,checks,originalWineWrappers:true,configuredGuestComputerName:true,numericIPv4Only:true,dnsOrSocketConnectivityQualified:false,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
