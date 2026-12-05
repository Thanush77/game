#!/usr/bin/env node
/* Investigate the existing original Wine/DXMT workload on the Wasm engine.
 * No game, product app, signing or device mutations. A failure preserves the
 * actual guest PC and instruction bytes instead of substituting API success.
 */
'use strict';
const fs=require('fs'),path=require('path'),crypto=require('crypto');
const W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
const P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js');
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
const {spawn}=require('child_process'),readline=require('readline');
const root=path.resolve(__dirname,'..'),folder=path.join(root,'Reports/local/jit-free-shaders-20261005/fixtures/mac');
const output=process.argv[2];if(!output)throw Error('Output JSON path required');
const pinned={
 'ntdll.dll':'2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',
 'kernelbase.dll':'acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129',
 'kernel32.dll':'9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5',
 'ucrtbase.dll':'045b3fb34e8293e40b9dc7dcd48c39cfebfb52345c0bb98239085fa97598aa52',
 'winemetal.dll':'57ad153bddba19a7afbcafb3ae0771db6266876fa72e9182c35d2873036cf2f1',
 'metal-shader.exe':'c4bf5505f7ae3f349772b7d451578ac26a4c2c07269980e61dc9a231822d2cfc'};
const report={scope:'original six-module Wine/DXMT startup investigation in Node',passed:false,
 physicalIPhoneTested:false,gtaVTested:false,graphicsRenderingTested:false,stages:[],hashes:pinned};
// A genuine Node host clock for this investigation only. Mac/iPhone
// qualification uses the separately compiled, unchanged Wine clock provider.
// Every returned byte belongs to a declared and preflighted guest output.
async function nodeClock(request) {
 if(request.version!==1 || !['syscall','wine-nt'].includes(request.kind) ||
    !Number.isSafeInteger(request.id) || request.id<=0 || request.state.registers.length!==16 ||
    !request.state.registers.every(r=>/^[0-9a-f]{16}$/.test(r)) || request.input.length)
  throw Error('Malformed Node clock request');
 const r=request.state.registers.map(s=>BigInt('0x'+s)),number=Number(r[0]);
 if(![0x31,0x5a].includes(number))throw Error('Unexpected Node clock service');
 const expected=[r[10],...(number===0x31 && r[2]?[r[2]]:[])];
 const valid=r[10]!==0n && request.output.length===expected.length &&
  request.output.every((o,i)=>o.address===expected[i].toString(16).padStart(16,'0') && o.size===8);
 if(!valid && request.output.length)throw Error('Undeclared Node clock output');
 const values=valid?[number===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n,10000000n]:[];
 return {version:1,id:request.id,handled:true,result:valid?'0000000000000000':'00000000c0000005',
  output:request.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(values[i]))}))};
}
let p,stage='input',native,waiting=[],nativeExited;
const nativeTool=process.argv[3];
if(nativeTool) {
 native=spawn(path.resolve(nativeTool),[],{stdio:['pipe','pipe','pipe']});
 let stderr='';native.stderr.on('data',b=>stderr+=b);
 readline.createInterface({input:native.stdout}).on('line',line=>{
  const next=waiting.shift();if(!next)return;
  try{next.resolve(JSON.parse(line));}catch(e){next.reject(e);}
 });
 nativeExited=new Promise((resolve,reject)=>{
  native.on('error',reject);native.on('exit',code=>{for(const pending of waiting)pending.reject(Error('Native host exited '+code));waiting=[];resolve({code,stderr});});
 });
}
function nativeRequest(request) {
 if(!native)throw Error('No native Metal capability');
 return new Promise((resolve,reject)=>{waiting.push({resolve,reject});native.stdin.write(typeof request==='string'?request+'\n':JSON.stringify(request)+'\n');});
}
const recent=[],step=W.RegionRunner.prototype.step;
W.RegionRunner.prototype.step=async function(...args){
 if(stage==='ucrtbase.dll-process-attach'){
  const s=this.memory.state();recent.push({rip:s.rip.toString(16),rax:s.registers[0].toString(16),rcx:s.registers[1].toString(16),rsp:s.registers[4].toString(16)});
  if(recent.length>16)recent.shift();
 }return step.apply(this,args);
};
(async()=>{
 const modules=Object.entries(pinned).map(([name,digest])=>{
  const bytes=new Uint8Array(fs.readFileSync(path.join(folder,name)));
  if(crypto.createHash('sha256').update(bytes).digest('hex')!==digest)throw Error('Pinned original DLL changed: '+name);
  return {name,bytes};
 });
 const nlsFolder=path.join(root,'ThirdParty/downloads/madeira/app/Madeira/nls');
 const nls={ansi:new Uint8Array(fs.readFileSync(path.join(nlsFolder,'c_1252.nls'))),
  oem:new Uint8Array(fs.readFileSync(path.join(nlsFolder,'c_437.nls'))),
  case:new Uint8Array(fs.readFileSync(path.join(nlsFolder,'l_intl.nls')))};
 const extraNls=[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>
  ({type,id,bytes:new Uint8Array(fs.readFileSync(path.join(nlsFolder,name)))}));
 report.executionLimits={budget:1000000,timeoutMs:30000};
 stage='prepare';p=new P.WindowsProcess({modules,main:'metal-shader.exe',nls,preserveDelayImports:true,extraNls,procedureLimits:report.executionLimits}).prepare();
 p.clocks.transport=nodeClock;report.clockProvider='Node monotonic clock and UTC FILETIME; not native Wine clock qualification';
 report.modules=p.order.map(r=>({name:r.name,base:r.image.base.toString(16),delayedImports:r.delayedImports}));
 report.stages.push(stage);stage='nls';await p.initializeNls();report.stages.push(stage);
 p.installUnixBridge();
 if(native)p.enableMetal(nativeRequest);
 const main=p.modules.get(p.main),ntdll=p.modules.get('ntdll.dll');
 for(const [name,rva] of [['WineVersionInitialize',0x69a60],['WineAllocateModule',0x35f20],
   ['WineModuleHash',0x9e420],['WineKernel32Node',0x9e628],['WineNtdllNode',0x9e640]]) {
  const destination=main.image.base+BigInt(main.image.exportEntry(name).rva);
  p.memory.read(destination,8,E.WRITE);p.memory.writeLoader(destination,W.wordBytes(ntdll.image.base+BigInt(rva)));
 }
 stage='ntdll-process-attach';
 if((await p.dllMain(ntdll,1)&0xffffffffn)===0n)throw Error('Original NTDLL rejected attach');
 report.stages.push(stage);stage='original-Wine-loader-record-bootstrap';
 const value=await p.procedure(main.image.export('ProcessBootstrap'));
 report.bootstrapValue=String(value);if(value)throw Error('Wine record bootstrap returned '+value);
 report.stages.push(stage);
 for(const record of p.order.filter(r=>r!==ntdll && r.name!=='winemetal.dll' && r.name!==p.main)) {
  stage=record.name+'-process-attach';await p.callbacks(record,1);
  if((await p.dllMain(record,1)&0xffffffffn)===0n)throw Error('Original DLL rejected attach: '+record.name);
  report.stages.push(stage);
 }
 if(native) {
  const metal=p.modules.get('winemetal.dll');stage='winemetal.dll-process-attach';await p.callbacks(metal,1);
  if((await p.dllMain(metal,1)&0xffffffffn)===0n)throw Error('Original Winemetal rejected attach');
  report.stages.push(stage);stage='original-Wine-DXMT-Metal-shader-workload';
  const result=await p.procedure(main.image.base+BigInt(main.image.entry));
  report.metalResult=String(result);if(result)throw Error('Original Metal shader workload returned '+result);
  report.metalCalls=p.metal.calls;report.nativeMetalStats=await nativeRequest('stats');
  const s=report.nativeMetalStats;
  if(s.liveHandles || s.nativeReferences || s.libraryDataBytes || s.providerFailures || s.cleanupFailures ||
    s.nativeLibraryErrors || s.rejectedHandles || s.rejectedCodes || s.rejectedPointers ||
    s.libraryCreateCalls!==1 || s.functionCreateCalls!==2 || s.dispatchDataCalls!==1)
   throw Error('Native Metal ownership/factory qualification failed');
  report.stages.push(stage);report.nativeMetalFactoriesTested=true;
 }
 // Library/function factories do not submit a render frame or GPU commands.
 report.passed=true;report.readyForNativeMetalBinding=true;
 report.startupCalls=p.startup.calls;report.metrics=p.metrics;
})().catch(error=>{
 report.error=String(error);report.stack=error.stack;report.stage=stage;
 if(p){const s=p.memory.state();report.cpu={rip:s.rip.toString(16),status:s.status,registers:s.registers.map(x=>x.toString(16)),
  faultAddress:s.faultAddress.toString(16),bytes:[]};
  try{report.cpu.bytes=Array.from(p.memory.read(s.rip,24));}catch(_){}
  report.memory=p.memory.usage();report.events=p.events;report.startupCalls=p.startup.calls;report.recent=recent;
  try{const bytes=p.memory.read(s.registers[4],96),v=new DataView(bytes.buffer);report.stackWords=Array.from({length:12},(_,i)=>v.getBigUint64(i*8,true).toString(16));}catch(_){}
 }
 process.exitCode=1;
}).finally(async()=>{
 if(native) {
  native.stdin.end();const end=await nativeExited;report.nativeHostExit=end.code;
  try{report.nativeFinalStats=JSON.parse(end.stderr.trim());}catch(_){report.nativeSanitizerOutput=end.stderr;report.passed=false;process.exitCode=1;}
  if(end.code || report.nativeFinalStats?.cleanupFailures || report.nativeFinalStats?.nativeReferences){report.passed=false;process.exitCode=1;}
 }
 fs.mkdirSync(path.dirname(output),{recursive:true});fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');
 console.log(JSON.stringify({passed:report.passed,stage:report.stage,error:report.error,cpu:report.cpu,stages:report.stages}));
});
