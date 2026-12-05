'use strict';
const fs=require('fs'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),
 B=require('../PCGameRuntime/WebKitGuestEngine/WindowsBootstrapEvents.js');
(async()=>{let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);};
for(const useWineGate of [false,true]){
 const names=['process-main.exe','ntdll.dll','kernel32.dll','kernelbase.dll'],root='PCGameRuntime/Fixtures/jit-free-wine-process/',
  p=new P.WindowsProcess({modules:names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))})),main:names[0],preinitialized:names.slice(1),useWineGate}).prepare(),
  s=new T.WindowsScheduler(p),m=p.memory,a=0x73009000n,oa=a+128n,us=a+192n,buffer=a+256n;
 p.scheduler=s;const boot=new B.BootstrapEvents(p,s),original=p.service.bind(p);
 p.service=gate=>boot.supports(Number(m.state().registers[0]&0xffffffffn))?boot.call(gate):original(gate);
 const call=(name,args)=>p.procedure(p.resolve('ntdll.dll',name),args),word=at=>new DataView(m.read(at,8).buffer).getBigUint64(0,true),
  put=(at,n)=>m.writeLoader(at,W.wordBytes(n)),attributes=(name,handle=0n,flags=0)=>{
   const b=new Uint8Array(48),v=new DataView(b.buffer);v.setUint32(0,48,true);v.setBigUint64(8,handle,true);v.setUint32(24,flags,true);
   if(name!==null){const bytes=new Uint8Array(name.length*2),d=new DataView(bytes.buffer);for(let i=0;i<name.length;i++)d.setUint16(i*2,name.charCodeAt(i),true);
    const u=new Uint8Array(16),uv=new DataView(u.buffer);uv.setUint16(0,bytes.length,true);uv.setUint16(2,bytes.length,true);uv.setBigUint64(8,buffer,true);
    m.writeLoader(us,u);m.writeLoader(buffer,bytes);v.setBigUint64(16,us,true);}
   m.writeLoader(oa,b);return oa;},open=(name,handle=0n,flags=0,access=6n)=>call('NtOpenDirectoryObject',[a,access,attributes(name,handle,flags)]);
 check(await open('\\Sessions\\0\\BaseNamedObjects')===0n,'Original NT opens the actual session-zero namespace');const h=word(a),local=s.objects.get(h);
 check(local.kind==='directory'&&s.grantedAccess(h,local)===6,'Published directory has its own access grant');
 check(await open('\\BaseNamedObjects')===0n&&s.objects.get(word(a))===local,'Session zero and global paths share directory identity');const global=word(a);
 check(await open('Local',h)===0n&&s.objects.get(word(a))===local,'Local resolves relative to the directory handle');const localAlias=word(a);
 check(await open('Global',h)===0n&&s.objects.get(word(a))===local,'Global resolves through the correct namespace link');
 check(await call('NtClose',[word(a)])===0n,'Relative alias closes independently');
 check(await open('',h)===0n&&s.objects.get(word(a))===local,'Empty relative name opens the root object itself');await call('NtClose',[word(a)]);
 check(await open('\\basenamedobjects')===0xc0000034n&&word(a)===0n,'Default lookup preserves case-sensitive names and clears failed output');
 check(await open('\\basenamedobjects',0n,0x40)===0n&&s.objects.get(word(a))===local,'OBJ_CASE_INSENSITIVE resolves ASCII NT names');await call('NtClose',[word(a)]);
 check(await open('\\Sessions\\99\\BaseNamedObjects')===0xc000003an,'Absent session cannot be fabricated');
 check(await open('\\Sessions\\0\\Missing')===0xc0000034n,'Missing final component is NAME_NOT_FOUND');
 check(await open('\\Sessions\\\\0')===0xc0000033n,'Double separator is invalid instead of normalized');
 check(await open('BaseNamedObjects')===0xc000003bn,'Rootless relative name is PATH_SYNTAX_BAD');
 check(await open('\\BaseNamedObjects',h)===0xc000003bn,'Absolute name with root handle is PATH_SYNTAX_BAD');
 check(await open(null,h)===0xc0000033n,'Null ObjectName with root is NAME_INVALID');
 check(await open('Local',0x600ff000n)===BigInt(W.NT.INVALID_HANDLE),'Foreign root handle cannot be used');
 check(await call('NtCreateEvent',[a,0x1f0003n,0n,0n,0n])===0n,'Create real event for type-check test');const event=word(a);
 check(await open('Local',event)===0xc0000024n,'Event cannot masquerade as directory root');
 check(await open('\\',0n,0,0x80000000n)===0n&&s.grantedAccess(word(a),s.objects.get(word(a)))===0x20003,'Generic directory read maps to standard/query/traverse rights');await call('NtClose',[word(a)]);
 check(await open('\\',0n,0,0x100000n)===BigInt(W.NT.NOT_SUPPORTED)&&word(a)===0n,'Directory cannot advertise unsupported synchronization rights');
 check(await open('\\',0n,2)===BigInt(W.NT.NOT_SUPPORTED),'Handle inheritance remains explicit unsupported');
 put(a,123n);check(await call('NtOpenDirectoryObject',[a,6n,0n])===BigInt(W.NT.INVALID_PARAMETER)&&word(a)===0n,'Null attributes clears output with invalid parameter');
 attributes('\\BaseNamedObjects');m.writeLoader(us,[3,0]);check(await call('NtOpenDirectoryObject',[a,6n,oa])===0xc0000033n,'Odd UTF16 length fails');
 attributes('\\BaseNamedObjects');put(us+8n,buffer+1n);check(await call('NtOpenDirectoryObject',[a,6n,oa])===0x80000002n,'Unaligned Unicode input reports datatype misalignment');
 attributes('\\BaseNamedObjects');const before=m.read(oa,48),serial=s.nextHandle,count=s.objects.size;
 check(await call('NtOpenDirectoryObject',[oa,6n,oa])===BigInt(W.NT.INVALID_PARAMETER)&&m.read(oa,48).every((v,i)=>v===before[i])&&s.nextHandle===serial,'Aliased output fails without clobbering attributes or publishing a handle');
 check(await call('NtOpenDirectoryObject',[0xdeadbeefn,6n,oa])===BigInt(W.NT.ACCESS_VIOLATION)&&s.objects.size===count,'Unwritable handle output cannot leak an object');
 const limit=s.maximumHandles;s.maximumHandles=s.objects.size;
 check(await open('\\BaseNamedObjects')===BigInt(W.NT.NO_MEMORY)&&word(a)===0n&&s.nextHandle===serial,'Handle cap fails atomically');s.maximumHandles=limit;
 check(await call('NtClose',[h])===0n&&await open('Local',h)===BigInt(W.NT.INVALID_HANDLE),'Closed directory handles stay invalid');
 check(await open('Local',localAlias)===0n&&s.objects.get(word(a))===local,'Other live aliases preserve the directory');
 attributes('AuthoredMutex',localAlias,0x80);const beforeNamed=s.objects.size;
 check(await call('NtCreateMutant',[a,0x1f0001n,oa,0n])===BigInt(W.NT.NOT_SUPPORTED)&&s.objects.size===beforeNamed&&
  s.creationFailures.at(-1)?.objectName==='AuthoredMutex'&&s.creationFailures.at(-1)?.rootDirectory===localAlias.toString(16),
  'Pending named synchronization captures bounded actual name and root without inventing an object');
 const directoryHandles=s.objects.size;
 check(await p.procedure(p.resolve('kernelbase.dll','BaseGetNamedObjectDirectory'),[a+16n])===0n&&s.objects.get(word(a+16n))===local,
  'Original KernelBase helper opens its real PEB session directory');
 const cached=word(a+16n);check(await p.procedure(p.resolve('kernelbase.dll','BaseGetNamedObjectDirectory'),[a+16n])===0n&&word(a+16n)===cached&&s.objects.size===directoryHandles+1,
  'Original KernelBase helper retains exactly one cached directory handle');
 const main={id:p.threadId,kind:'thread',state:'ready',tasks:[],wait:null};s.current=main;s.running=true;
 check(await open('\\BaseNamedObjects')===0n,'Same operation works after scheduler starts');
 s.running=false;s.current=null;p.close();check(s.objects.size===0&&!s.objectDirectoryRoot&&!m.usage().mappedBytes,'Forced cleanup retires namespace, handles and guest mappings');
}
console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,objectDirectories:true,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
