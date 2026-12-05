/* Exercise the complete original GlobalMemoryStatusEx NT query chain and
 * current/peak guest memory accounting. No native-RSS or GTA qualification. */
'use strict';
const fs=require('fs'),path=require('path'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
 let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
 const isolated=new E.GuestMemory(32),page=0x100000n;
 for(const physicalMemoryBytes of [-1,1,4097,Infinity,NaN,1024**4+4096,{},'8589934592']){
  let rejected=false;try{new W.NTStartupServices(isolated,{physicalMemoryBytes});}catch(_){rejected=true;}
  check(rejected&&isolated.usage().mappedBytes===0,'Invalid host RAM metadata cannot mutate or allocate guest memory');
 }
 isolated.map(page,4096,E.READ|E.WRITE);isolated.map(page+4096n,8192,E.READ);
 check(isolated.usage().mappedBytes===12288&&isolated.usage().peakMappedBytes===12288,'Committed peak captures actual mapping events');
 isolated.unmap(page+4096n);check(isolated.usage().mappedBytes===4096&&isolated.usage().peakMappedBytes===12288,'Release reduces current commit and preserves its peak');
 try{isolated.map(page,4096,E.READ);check(false,'Overlapping mapping must fail');}catch(e){check(isolated.usage().peakMappedBytes===12288,'Failed allocation cannot inflate a peak');}
 isolated.unmap(page);isolated.releaseBacking();check(isolated.usage().peakMappedBytes===0&&isolated.usage().peakVirtualBytes===0,'Retiring a backing resets its owned lifetime counters');
 for(const {useWineGate,physicalMemoryBytes}of [false,true].flatMap(useWineGate=>[null,8*1024**3].map(physicalMemoryBytes=>({useWineGate,physicalMemoryBytes})))){
  const root='PCGameRuntime/Fixtures/jit-free-wine-process/',libraries=['ntdll.dll','kernelbase.dll','kernel32.dll'],
   modules=libraries.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))}));
  modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[2],'child-main.exe')))});
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:libraries,useWineGate,physicalMemoryBytes}).prepare(),
   m=p.memory,a=0x7300d000n,out=a+1024n,length=a+1536n,current=(1n<<64n)-1n,
   call=(dll,name,args)=>p.procedure(p.resolve(dll,name),args),nt=(name,args)=>call('ntdll.dll',name,args),
   u32=at=>new DataView(m.read(at,4).buffer).getUint32(0,true),u64=at=>new DataView(m.read(at,8).buffer).getBigUint64(0,true),
   perf=(n=312,buffer=out,cell=length)=>nt('NtQuerySystemInformation',[2n,buffer,BigInt(n),cell]),
   vm=(n=96,buffer=out,cell=length,handle=current)=>nt('NtQueryInformationProcess',[handle,3n,buffer,BigInt(n),cell]),
   fill=()=>m.writeLoader(out,new Uint8Array(400).fill(0xa5));
  try{
   check(await nt('NtQuerySystemInformation',[0n,out,64n,length])===0n&&u32(out+12n)===(physicalMemoryBytes??m.maximumBytes)/4096&&u32(out+16n)===0&&u32(out+20n)===(physicalMemoryBytes??m.maximumBytes)/4096-1,
    'Original basic-information pages match the supplied host capacity or bounded default');
   fill();check(await perf(311)===BigInt(W.NT.INFO_LENGTH)&&u32(length)===312&&m.read(out,400).every(b=>b===0xa5),'Short performance query negotiates 312 bytes without partial output');
   check(await perf(400)===0n&&u32(length)===312&&m.read(out+312n,88).every(b=>b===0xa5),'Larger performance output preserves its tail');
   const usage=m.usage(),committed=Math.ceil(usage.mappedBytes/4096);
   check(u32(out+48n)===committed&&u32(out+44n)+committed===u32(out+52n)&&u32(out+52n)===m.maximumBytes/4096,'Available plus committed pages equals the real virtual capacity');
   check(u32(out+56n)===Math.ceil(usage.peakMappedBytes/4096),'Performance peak is derived from actual map history');
   fill();const before=m.read(out,400);
   check(await perf(312,out,out+4n)===BigInt(W.NT.INVALID_PARAMETER)&&m.read(out,400).every((b,i)=>b===before[i]),'Overlapping performance outputs fail atomically');
   check(await perf(312,0n)===BigInt(W.NT.ACCESS_VIOLATION)&&m.read(out,400).every((b,i)=>b===before[i]),'Null performance output cannot publish metadata');
   fill();check(await vm(87)===BigInt(W.NT.INFO_LENGTH)&&u32(length)===96&&m.read(out,400).every(b=>b===0xa5),'Short VM query reports its full EX extent without writing a prefix');
   check(await vm(88)===0n&&u32(length)===88&&u64(out+32n)===BigInt(m.usage().mappedBytes)&&m.read(out+88n,312).every(b=>b===0xa5),'Original legacy 88-byte VM counters match owned commit and preserve tail');
   fill();check(await vm()===0n&&u32(length)===96&&u64(out+88n)===BigInt(m.usage().mappedBytes),'Original EX counters report actual guest-private backing');
   check(u64(out+8n)===BigInt(m.usage().virtualBytes)&&u64(out)>=u64(out+8n)&&u64(out+24n)>=u64(out+32n),'Current and peak VM values are coherent');
   fill();check(await vm(104)===BigInt(W.NT.INFO_LENGTH)&&u32(length)===96&&m.read(out+96n,304).every(b=>b===0xa5),'Pinned Wine oversized VM behavior publishes only 96 bytes and reports a length mismatch');
   fill();check(await vm(89)===BigInt(W.NT.INFO_LENGTH)&&u32(length)===96&&m.read(out+89n,311).every(b=>b===0xa5),'Pinned Wine intermediate VM length never overruns its supplied extent');
   fill();const saved=m.read(out,400);
   check(await vm(96,out,out+8n)===BigInt(W.NT.INVALID_PARAMETER)&&m.read(out,400).every((b,i)=>b===saved[i]),'VM overlap failure is atomic');
   check(await vm(96,0n)===BigInt(W.NT.ACCESS_VIOLATION)&&m.read(out,400).every((b,i)=>b===saved[i]),'Null VM output fails without publication');
   check(await vm(96,out,length,0xdeadbeefn)===BigInt(W.NT.INVALID_HANDLE),'A foreign process handle cannot expose guest memory counters');
   const base=a+512n,size=a+520n,initial=m.usage();
   m.writeLoader(base,W.wordBytes(0n));m.writeLoader(size,W.wordBytes(65536n));
   check(await nt('NtAllocateVirtualMemory',[current,base,0n,size,0x2000n,4n])===0n,'Original NT creates an actual reservation');
   const allocation=u64(base),reserved=m.usage();
   check(reserved.virtualBytes===initial.virtualBytes+65536&&reserved.mappedBytes===initial.mappedBytes,'Reservation consumes virtual address space without pretending to commit backing');
   m.writeLoader(size,W.wordBytes(4096n));
   check(await nt('NtAllocateVirtualMemory',[current,base,0n,size,0x1000n,4n])===0n,'Original NT commits one real page');
   const active=m.usage();check(active.mappedBytes===initial.mappedBytes+4096&&active.virtualBytes===reserved.virtualBytes,'Committed reservation is counted once in virtual space');
   fill();m.writeLoader(out,W.wordBytes(64n).slice(0,4));
   check(await call('kernel32.dll','GlobalMemoryStatusEx',[out])===1n,'Complete original GlobalMemoryStatusEx succeeds through all three real NT queries');
   check(u64(out+8n)===BigInt(physicalMemoryBytes??m.maximumBytes)&&u64(out+16n)===BigInt(m.maximumBytes-Math.ceil(active.mappedBytes/4096)*4096),
    'Win32 hardware capacity and bounded allocatable backing stay distinct');
   check(u64(out+24n)===BigInt(m.maximumBytes)&&u64(out+32n)===u64(out+16n)&&u32(out+4n)<=100,'Win32 commit and load fields remain bounded and nonnegative');
   m.writeLoader(size,W.wordBytes(4096n));
   check(await nt('NtFreeVirtualMemory',[current,base,size,0x4000n])===0n,'Original NT decommits the actual page');
   const decommitted=m.usage();check(decommitted.mappedBytes===initial.mappedBytes&&decommitted.virtualBytes===reserved.virtualBytes&&decommitted.peakMappedBytes>=active.mappedBytes,'Decommit frees backing while retaining address reservation and peak');
   m.writeLoader(base,W.wordBytes(allocation));m.writeLoader(size,W.wordBytes(0n));
   check(await nt('NtFreeVirtualMemory',[current,base,size,0x8000n])===0n,'Original NT releases the reservation');
   const released=m.usage();check(released.virtualBytes===initial.virtualBytes&&released.peakVirtualBytes>=reserved.virtualBytes,'Release restores current virtual use without erasing peak history');
  }finally{if(!p.busy)p.close();}
  check(m.usage().mappedBytes===0,'Guest process lifetime cleans up all memory');
 }
 console.log(JSON.stringify({passed:true,checks,originalGlobalMemoryStatusEx:true,actualGuestCommitAccounting:true,nativeResidentMemoryMeasured:false,gtaTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
