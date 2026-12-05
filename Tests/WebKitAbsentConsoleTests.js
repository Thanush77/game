// Original Wine console-wrapper behavior for a process with no console.
'use strict';
const fs=require('fs'),path=require('path'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
 P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js');
(async()=>{
 let checks=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);},names=['ntdll.dll','kernelbase.dll','kernel32.dll'],
 modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
 modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[2],'child-main.exe')))});
 for(const useWineGate of [false,true]) {
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:names,useWineGate}).prepare(),m=p.memory,
   at=0x7300b000n,iosb=at,data=at+32n,output=at+64n,nt=(fn,args)=>p.procedure(p.resolve('ntdll.dll',fn),args),
   win=(fn,args)=>p.procedure(p.resolve('kernelbase.dll',fn),args);
  check(await win('GetConsoleWindow',[])===0n,'Original GetConsoleWindow returns NULL when no console is attached');
  check(await win('GetLastError',[])===6n,'Original DeviceIoControl wrapper translates INVALID_HANDLE');
  for(const handle of [0n,0xffffffffn,0xffffffffffffffffn])for(const op of ['NtDeviceIoControlFile','NtWriteFile','NtFsControlFile','NtFlushBuffersFile']) {
   const sentinel=new Uint8Array(128).fill(0xa5);m.writeLoader(at,sentinel);
   const args=op==='NtFlushBuffersFile'?[handle,iosb]:op==='NtWriteFile'?[handle,0n,0n,0n,iosb,data,8n,0n,0n]:
    [handle,0n,0n,0n,iosb,op==='NtDeviceIoControlFile'?0x500058n:0x90000n,0n,0n,output,4n];
   check(await nt(op,args)===BigInt(W.NT.INVALID_HANDLE),'Original '+op+' returns the real absent-handle error');
   check(m.read(at,128).every((b,i)=>b===sentinel[i]),'Failing I/O touches no status block, input or output bytes');
  }
  for(const number of [7,8,0x39,0x4b])for(const real of [0x60000008n,0x100000000n,0x5a100000n])
   check(!p.startup.handlesCall(number,[real]),'Absent-console fallback never claims owned/foreign real handles');
  check(p.startup.calls.filter(c=>[7,8,0x39,0x4b].includes(c.number)).every(c=>c.status===W.NT.INVALID_HANDLE),'No I/O or device success was fabricated');
  p.close();check(!m.usage().mappedBytes,'Absent-console handling leaves no objects or mappings behind');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,originalWin32ConsoleWrapper:true,consoleCreated:false,deviceIoImplemented:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
