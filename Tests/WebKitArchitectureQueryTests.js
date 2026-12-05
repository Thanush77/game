// Unmodified NT/Win32 architecture-query callers for the virtual AMD64 CPU.
'use strict';
const fs=require('fs'),path=require('path'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
(async()=>{
 let checks=0;const failures=[],check=(v,m)=>{checks++;if(!v)failures.push(m);},CURRENT=0xffffffffffffffffn;
 for(const useWineGate of [false,true]) {
  const names=['ntdll.dll','kernelbase.dll','kernel32.dll'],modules=names.map(name=>({name,
   bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
  modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[2],'child-main.exe')))});
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:names,useWineGate}).prepare(),m=p.memory,
   at=0x7300d000n,query=at,out=at+32n,length=at+96n,call=(dll,name,args)=>p.procedure(p.resolve(dll,name),args),
   nt=(args)=>call('ntdll.dll','NtQuerySystemInformationEx',args),
   reset=()=>m.writeLoader(at,new Uint8Array(160).fill(0xa5)),
   put=n=>m.writeLoader(query,W.wordBytes(n)),read=(address,size=4)=>new DataView(m.read(address,size).buffer),
   invoke=(size=16,q=query,qsize=8n,o=out,l=length,info=181n)=>nt([info,q,qsize,o,BigInt(size),l]);
  for(const handle of [0n,CURRENT,0xffffffffn,0x12345678ffffffffn]) {
   reset();put(handle);const result=await invoke();
   check(result===0n,'Original NT architecture query succeeds for NULL/current process');
   check(read(out).getUint32(0,true)===(handle?0xf8664:0x78664),'AMD64 native/user/kernel and target-process bits');
   check(read(out+4n).getUint32(0,true)===0&&read(length).getUint32(0,true)===8,'Zero-terminated one-architecture list and exact byte count');
   check(m.read(out+8n,8).every(v=>v===0xa5),'No unsupported x86/ARM architecture or output-tail write');
  }
  for(const capacity of [0,1,4,7]) {
   reset();put(CURRENT);check(await invoke(capacity)===0xc0000023n,'Short architecture buffer reports BUFFER_TOO_SMALL');
   check(read(length).getUint32(0,true)===8&&m.read(out,16).every(v=>v===0xa5),'Short output only publishes required length');
  }
  for(const [q,n,status] of [[0n,8n,W.NT.INVALID_PARAMETER],[query,7n,W.NT.INVALID_PARAMETER],[0xdeadbeefn,8n,W.NT.ACCESS_VIOLATION]]) {
   reset();put(CURRENT);check(await invoke(16,q,n)===BigInt(status),'Invalid input pointer/size is reported');
   check(m.read(out,80).every(v=>v===0xa5),'Invalid query input leaves output and length untouched');
  }
  reset();put(0x60000008n);check(await invoke()===BigInt(W.NT.INVALID_HANDLE),'Foreign/stale process handle is not accepted');
  check(m.read(out,80).every(v=>v===0xa5),'Invalid process does not expose architecture data');
  for(const [o,l,status] of [[0n,length,W.NT.ACCESS_VIOLATION],[0xdeadbeefn,length,W.NT.ACCESS_VIOLATION],
   [out,0xdeadbeefn,W.NT.ACCESS_VIOLATION],[out,out+4n,W.NT.INVALID_PARAMETER]]) {
   reset();put(CURRENT);check(await invoke(16,query,8n,o,l)===BigInt(status),'Invalid/overlapping output is atomic');
   check(m.read(out,80).every(v=>v===0xa5),'No partial output on destination failure');
  }
  reset();put(CURRENT);check(await invoke(8,query,8n,out,0n)===0n,'Return-length output is optional');
  reset();put(CURRENT);check(await invoke(8,query,8n,query,length)===0n&&read(query).getUint32(0,true)===0xf8664,
   'Input is snapshotted before a legal aliased output replaces it');
  // Unknown classes keep the pinned Wine failure contract, not engine abort
  // and not a fake successful topology/counter record.
  for(const info of [0n,107n,175n,999n]) {
   reset();put(CURRENT);check(await invoke(16,query,8n,out,length,info)===0xc0000002n,'Unimplemented information class returns NOT_IMPLEMENTED');
   check(read(length).getUint32(0,true)===0&&m.read(out,16).every(v=>v===0xa5),'Unknown class publishes no invented data');
  }
  reset();check(await call('kernelbase.dll','IsWow64Process2',[CURRENT,out,out+2n])===1n,'Original IsWow64Process2 succeeds');
  check(read(out).getUint16(0,true)===0&&read(out).getUint16(2,true)===0x8664,'Virtual AMD64 process is native, not a WOW64 container');
  reset();check(await call('kernelbase.dll','GetProcessInformation',[CURRENT,9n,out,8n])===1n,'Original GetProcessInformation MachineType query succeeds');
  check(read(out).getUint16(0,true)===0x8664&&read(out).getUint16(2,true)===0&&read(out+4n).getUint32(0,true)===3,
   'Original Win32 PROCESS_MACHINE_INFORMATION has correct machine and attributes');
  reset();check(await call('kernelbase.dll','GetSystemCpuSetInformation',[out,16n,length,CURRENT,0n])===0n,
   'Missing CPU-set provider remains a BOOL failure');
  check(await call('kernelbase.dll','GetLastError',[])===1n&&read(length).getUint32(0,true)===0,
   'Pinned RtlNtStatusToDosError maps NOT_IMPLEMENTED to INVALID_FUNCTION; no fake CPU set');
  p.close();check(!m.usage().mappedBytes,'Architecture-query process releases its memory');
 }
 console.log(JSON.stringify({passed:!failures.length,checks,failures,originalNtRoutes:2,
  originalWin32Callers:['IsWow64Process2','GetProcessInformation','GetSystemCpuSetInformation'],
  virtualMachine:'AMD64',nativeParallelism:false,gameplayQualified:false}));if(failures.length)process.exitCode=1;
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
