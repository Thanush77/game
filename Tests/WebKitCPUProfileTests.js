/* Consistent emulated CPU identity/topology across CPUID, NT, PEB and Win32.
 * Multiple logical processors are time-sliced; this is not a speed benchmark. */
'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 I=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcessInfo.js');
(async()=>{
 let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},decode=words=>words.map(w=>{
  const b=W.wordBytes(w).slice(0,4);return String.fromCharCode(...b);}).join('');
 for(const processorCount of [1,4,6,8]){
  const m=new E.GuestMemory(32,{cpuVendor:'GenuineIntel',processorCount}),code=[0x0f,0xa2];m.map(0x1000n,4096,E.READ|E.EXEC,code);
  const compiled=await E.compile(m,0x1000n,code),regs=Array.from({length:16},(_,i)=>0x123456789000n+BigInt(i)),
   query=leaf=>{const r=regs.slice();r[0]=leaf;m.setState({rip:0x1000n,registers:r,flags:0xad7,mxcsr:0x3fa5,xmm:new Uint8Array(256).fill(0x51)});
    check(compiled.run(1)===E.STATUS.DISPATCH,'CPUID executes once through the actual compiled instruction');return m.state();};
  let s=query(0n);check(decode([s.registers[3],s.registers[2],s.registers[1]])==='GenuineIntel'&&s.registers[0]===1n,'Standard virtual vendor and basic leaf extent');
  s=query(1n);check(s.registers[3]>>16n===BigInt(processorCount)&&!!(s.registers[2]&0x10000000n)===(processorCount>1),'CPUID logical capacity and multi-processor flag agree');
  check(s.registers[1]===0x80000000n&&!(s.registers[1]&0x3ff00000n),'The configured model identifies a hypervisor and advertises no AVX/XSAVE/RDRAND');
  check(s.flags===0xad7&&s.mxcsr===0x3fa5&&s.xmm.every(b=>b===0x51)&&s.registers.every((v,i)=>i<4?v>=0n&&v<=0xffffffffn:v===regs[i]),'CPUID preserves all other architectural state');
  s=query(0x40000000n);check(decode([s.registers[3],s.registers[1],s.registers[2]])==='HALLOWWASMVM','Virtualization identity remains explicit');
  s=query(7n);check(s.registers.slice(0,4).every(v=>v===0n),'Unknown SIMD/topology capabilities remain unavailable');
  let rejected=false;try{m.cpuModel.processorCount=99;}catch(_){rejected=true;}
  check(rejected&&m.cpuModel.processorCount===processorCount&&m.cpuModel.simultaneousExecutors===1,'CPU profile is immutable and distinguishes time slicing from parallel executors');
  m.unmap(0x1000n);m.releaseBacking();
 }
 for(const options of [{cpuVendor:'bogus'},{processorCount:0},{processorCount:9},{processorCount:2.5}]){
  let rejected=false;try{new E.GuestMemory(32,options);}catch(_){rejected=true;}check(rejected,'Invalid virtual CPU profile is rejected');
 }
 for(const processorCount of [4,6])for(const useWineGate of [false,true]){
  const root='PCGameRuntime/Fixtures/jit-free-wine-process/',libraries=['ntdll.dll','kernelbase.dll','kernel32.dll'],
   modules=libraries.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))}));
  modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[2],'child-main.exe')))});
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:libraries,useWineGate,cpuVendor:'GenuineIntel',processorCount}).prepare(),m=p.memory,
   a=0x7300d000n,call=(dll,name,args)=>p.procedure(p.resolve(dll,name),args),u32=at=>new DataView(m.read(at,4).buffer).getUint32(0,true),
   u64=at=>new DataView(m.read(at,8).buffer).getBigUint64(0,true),mask=(1n<<BigInt(processorCount))-1n,maximum=m.maximumBytes;
  try{
   await call('kernel32.dll','GetSystemInfo',[a]);
   check(u32(a+32n)===processorCount&&u64(a+24n)===mask,'Original GetSystemInfo uses the configured logical processors and mask');
   check(u32(0x730000b8n)===processorCount,'The original process PEB agrees with NT system information');
   check(await call('ntdll.dll','NtQuerySystemInformation',[1n,a,12n,0n])===0n&&new DataView(m.read(a,12).buffer).getUint16(6,true)===processorCount,'Original CPU information uses the same processor capacity');
   p.processInfo=new I.ProcessInfo(p);const service=p.service.bind(p);p.service=gate=>{
    const n=Number(m.state().registers[0]&0xffffffffn);return p.processInfo.supports(n)?p.processInfo.call(gate):service(gate);};
   check(await call('ntdll.dll','NtQueryInformationProcess',[(1n<<64n)-1n,0n,a,48n,0n])===0n&&u64(a+16n)===mask,'Original process information exposes only the configured CPU affinity');
   check(await call('kernel32.dll','GetProcessAffinityMask',[(1n<<64n)-1n,a+128n,a+136n])===1n&&u64(a+128n)===mask&&u64(a+136n)===mask,'Original Win32 process/system affinity masks agree');
   check(m.maximumBytes===maximum&&m.cpuModel.simultaneousExecutors===1,'Topology metadata never raises RAM limits or promises parallel execution');
  }finally{if(!p.busy)p.close();}
  check(m.usage().mappedBytes===0,'Configured process teardown releases its mappings');
 }
 console.log(JSON.stringify({passed:true,checks,standardVirtualCPUIdentity:true,consistentWindowsTopology:true,simultaneousExecutors:1,gtaTested:false,performanceQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
