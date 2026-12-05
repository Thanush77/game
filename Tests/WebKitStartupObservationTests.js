'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
 O=require('../PCGameRuntime/WebKitGuestEngine/WineGameStartup.js'),crypto=require('crypto');
let checks=0;const check=(v,s)=>{checks++;if(!v)throw Error(s);},m=new E.GuestMemory(16),
 STACK=0x100000n,CODE=0x200000n;
m.map(STACK,4096,3);m.map(CODE,4096,5,new Uint8Array(4096).fill(0x90));
const registers=Array(16).fill(0n);registers[4]=STACK;
m.setState({registers,rip:CODE,flags:0x202});
for(let i=0;i<80;i++)m.writeLoader(STACK+BigInt(i*8),W.wordBytes(CODE+16n));
const process={memory:m,modules:new Map([['fixture.exe',{name:'fixture.exe',image:{base:CODE,mappedSize:4096}}]])},
 fingerprint=()=>crypto.createHash('sha256').update(Buffer.from(m.memory.buffer)).digest('hex'),before=fingerprint(),
 state=JSON.stringify(m.state(),(_,v)=>typeof v==='bigint'?v.toString():v),context=O.captureDialogContext(process,m.state());
check(context.stackBytes.length===4096&&context.stackCandidates.length===64&&context.droppedCandidates===16,'Diagnostic stack and candidate storage stay explicitly bounded');
check(context.stackCandidates.every(c=>c.module==='fixture.exe'&&c.rva==='10'&&c.nearbyBytes.length===32),'Candidate addresses refer to observed executable module ranges');
check(context.readErrors===0&&context.registers[4]===STACK.toString(16),'Dialog context preserves the actual register values');
check(context.pointedData.length<=16&&context.pointedData.every(p=>p.bytes.length===1024),'Caller pointer observations have a fixed count and byte bound');
check(fingerprint()===before&&JSON.stringify(m.state(),(_,v)=>typeof v==='bigint'?v.toString():v)===state,'Caller observation leaves all guest bytes and CPU state unchanged');
context.stackBytes[0]=255;context.stackCandidates[0].nearbyBytes[0]=0;
check(fingerprint()===before,'Report arrays own copies rather than retaining guest backing');
const invalid=O.captureDialogContext(process,{...m.state(),registers:registers.map((v,i)=>i===4?0xfffffffffffffff0n:v)});
check(invalid.readErrors===1&&invalid.stackBytes.length===0,'An unreadable stack is a diagnostic omission, not a guest failure');
m.protect(CODE,1);check(O.captureDialogContext(process,m.state()).stackCandidates.length===0,'Nonexecutable module pointers are not reported as return candidates');m.protect(CODE,5);
const OFFSET=STACK+3000n,IOSB=STACK+3024n,BUFFER=STACK+3072n,address=a=>a.toString(16).padStart(16,'0'),
 args=[0x100000008n,0n,0n,0x7ffff0f240n,IOSB,BUFFER,0x10007ffffn,OFFSET,0n],
 payload=Array.from({length:1000},(_,i)=>i%251),response={result:'0000000000000000',output:[
 {address:address(IOSB),bytes:[...W.wordBytes(0n),...W.wordBytes(1000n)]},
 {address:address(BUFFER),bytes:payload}]};
m.writeLoader(OFFSET,W.wordBytes(20n));const responseBefore=JSON.stringify(response),memoryBefore=fingerprint(),read=O.captureFileRead(m,args,response);
check(read.requestedBytes===524287&&read.returnedBytes==='1000'&&read.byteOffset==='20','File observation respects ULONG padding and full signed 64-bit offsets/counts');
check(read.apcContext==='7ffff0f240'&&read.handle==='100000008','File observations retain full opaque context and handle values');
check(read.payloadPrefix.length===64&&read.payloadPrefix.every((v,i)=>v===payload[i]),'Large native replies copy only the bounded actual prefix');
check(fingerprint()===memoryBefore&&JSON.stringify(response)===responseBefore,'File observation preserves guest state and native response');
read.payloadPrefix[0]=255;check(payload[0]===0,'Observed file bytes do not alias the native reply');
m.writeLoader(OFFSET,W.wordBytes(0xfffffffffffffffen));
const eof=O.captureFileRead(m,args,{result:'00000000c0000011',output:[{address:address(IOSB),bytes:[...W.wordBytes(0xc0000011n),...W.wordBytes(0n)]},{address:address(BUFFER),bytes:[]}]});
check(eof.byteOffset==='-2'&&eof.returnedBytes==='0'&&eof.payloadPrefix.length===0,'File-pointer sentinel and EOF never synthesize payload');
check(O.captureFileRead(m,args.map((v,i)=>i===7?1n:v),response).observationIncomplete===true,'Unreadable offset metadata does not throw into the file operation');
// A native reply alone is not evidence that the VM received its bytes.
m.writeLoader(IOSB,response.output[0].bytes);m.writeLoader(BUFFER,payload);
const writtenBefore=fingerprint(),writtenState=JSON.stringify(m.state(),(_,v)=>typeof v==='bigint'?v.toString():v),
 writeback=O.captureReadWriteback(m,response);
check(writeback.complete&&writeback.matched&&writeback.ranges[1].checkedBytes===1000,'Published IOSB and complete payload are checked against the native reply');
check(fingerprint()===writtenBefore&&JSON.stringify(m.state(),(_,v)=>typeof v==='bigint'?v.toString():v)===writtenState,'Writeback observation changes neither guest memory nor CPU state');
m.writeLoader(BUFFER+777n,[255]);const mismatch=O.captureReadWriteback(m,response);
check(mismatch.complete&&!mismatch.matched&&mismatch.ranges[1].firstMismatch===777,'A wrong payload beyond the sampled prefix is detected');
check(!O.captureReadWriteback(m,{output:[{address:address(1n),bytes:[1]}]}).complete,'An unreadable destination never qualifies a full writeback');
const big=new E.GuestMemory(32),BIG=0x1000000n,bigBytes=Array(1024*1024+1).fill(0);
big.map(BIG,bigBytes.length,3);const bounded=O.captureReadWriteback(big,{output:[{address:address(BIG),bytes:bigBytes}]});
check(!bounded.complete&&bounded.ranges[0].checkedBytes===1024*1024,'Large diagnostics stop at the explicit one MiB comparison limit');
const tail=new O.ReadTailObserver();check(!tail.active&&tail.steps.length===0,'Execution collection is disabled before a real read completes');
tail.reset(100,7);for(let i=0;i<300;i++)tail.observe(process,m.state(),100+i);
const tailMemory=fingerprint(),snapshot=tail.finish();
check(!tail.active&&snapshot.steps.length===256&&snapshot.dropped===44&&snapshot.readIndex===7,'Read-tail collection bounds storage and identifies its preceding read');
check(snapshot.steps[0].retired===100&&snapshot.steps[127].retired===227&&snapshot.steps[128].retired===272&&snapshot.steps[255].retired===399,'Message formatting cannot evict the first failure branch; the latest dispatches also remain visible');
snapshot.steps[0].registers[0]='changed';snapshot.steps[0].bytes[0]=0;
check(tail.steps[0].registers[0]!=='changed'&&tail.steps[0].bytes[0]===0x90&&fingerprint()===tailMemory,'Execution snapshots own their arrays and never alias guest code');
tail.reset(1000,8);tail.observe(process,m.state(),201001);
check(!tail.active&&tail.steps.length===0&&tail.readIndex===8,'The independent instruction limit stops observation even without an error dialog');
tail.reset(0,9);tail.observe(process,{...m.state(),rip:1n,registers:registers.map((v,i)=>i===4?1n:v)},1);
check(tail.steps[0].codeUnreadable&&tail.steps[0].stackUnreadable,'Unreadable observation spans are recorded without guest side effects');
const IAT=STACK+2500n;m.writeLoader(IAT,W.wordBytes(CODE+16n));const importBefore=fingerprint(),
 imports=O.captureImportBindings(process,Array.from({length:20},()=>({symbol:'ReadFile',address:IAT})));
check(imports.length===16&&imports.every(x=>x.module==='fixture.exe'&&x.rva==='10'&&x.executable),'Import observations are bounded and identify actual current target ownership');
check(fingerprint()===importBefore&&O.captureImportBindings(process,[{symbol:'ReadFile',address:1n}])[0].unreadable,'Import observations neither write memory nor turn unreadable slots into guest failures');
(async()=>{
const journal=new O.FileRequestJournal();
for(let i=0;i<1000;i++)journal.push({processId:'77',value:i});
check(journal.total===1000&&journal.dropped===744&&journal.records.length===256,'Long file sessions preserve bounded initial and recent request windows');
check(journal.records[127].value===127&&journal.records[128].value===872&&journal.records[255].sequence===999,'Global request identities remain stable across eviction');
const retained=journal.snapshot('77');journal.push({processId:'78',value:1000});
check(retained.records.length===256&&retained.total===1000&&journal.snapshot('78').records.length===1,'Dialog-time file snapshots are process-filtered and do not follow later cleanup');
retained.records[0].value=-1;check(journal.records[0].value===0,'A retained diagnostic owns its value copies');
const service={processId:'77',main:'fixture.exe',calls:Array.from({length:200},(_,i)=>({number:i,args:['0'],stack:[i]})),dropped:10},
 services=O.captureServiceTrace(service);services.calls[0].args[0]='changed';
check(services.calls.length===128&&services.calls[0].number===72&&service.calls[72].args[0]==='0','Fatal service snapshots are bounded and own their nested values');
check(O.captureServiceTrace(null)===null,'Absent instrumentation is not a process fault');
// Exercise the installed observer across an entire long session, using an
// authored file transport. Only the file service publishes its response.
const j=new O.FileRequestJournal(),t=new O.ReadTailObserver(),
 fixture={processId:77n,memory:m,scheduler:{retired:0},files:{}},HANDLE=0x100000001n,OBJECT=STACK+1500n,
 STRING=STACK+1600n,NAME=STACK+1650n,HANDLE_OUT=STACK+2000n;
let name='C:\\fixture\\first.bin',throwTransport=false;
const setName=s=>{name=s;const bytes=Array.from(Buffer.from(s,'utf16le'));m.writeLoader(NAME,bytes);
 const object=new Uint8Array(48),ov=new DataView(object.buffer),string=new Uint8Array(16),sv=new DataView(string.buffer);
 ov.setBigUint64(16,STRING,true);sv.setUint16(0,bytes.length,true);sv.setBigUint64(8,NAME,true);
 m.writeLoader(OBJECT,object);m.writeLoader(STRING,string);};setName(name);
const apply=async(number,values)=>{
 const regs=Array(16).fill(0n);regs[0]=BigInt(number);regs[4]=STACK;
 for(let i=0;i<Math.min(4,values.length);i++)regs[[10,2,8,9][i]]=values[i];
 for(let i=4;i<values.length;i++)m.writeLoader(STACK+40n+BigInt(i-4)*8n,W.wordBytes(values[i]));
 m.setState({registers:regs,rip:CODE,flags:0x202});fixture.scheduler.retired+=100;
 return fixture.files.call(null);
};
fixture.files.call=async()=>{
 const response=await fixture.files.transport({kind:'syscall',state:{registers:m.state().registers.map(r=>r.toString(16))}});
 for(const output of response.output||[])m.writeLoader(BigInt('0x'+output.address),output.bytes);
 return response;
};
const transport=async request=>{
 if(throwTransport)throw Error('authored transport failure');
 const number=Number(BigInt('0x'+request.state.registers[0]));
 if(number===0x55)return {result:'0000000000000000',output:[{address:address(HANDLE_OUT),bytes:W.wordBytes(HANDLE)}]};
 if(number===6)return {result:'0000000000000000',output:[{address:address(IOSB),bytes:[...W.wordBytes(0n),...W.wordBytes(1n)]},
  {address:address(BUFFER),bytes:[fixture.scheduler.retired%251]}]};
 return {result:'0000000000000000',output:[]};
};
O.installFileObservation(fixture,transport,j,t);
const open=()=>apply(0x55,[HANDLE_OUT,0x80100080n,OBJECT,IOSB,0n,0x80n,1n,1n,0x60n,0n,0n]),
 readOne=()=>apply(6,[HANDLE,0n,0n,0n,IOSB,BUFFER,1n,OFFSET,0n]);
await open();for(let i=0;i<700;i++)await readOne();
const last=j.records.at(-1);
check(j.total===701&&j.records.length===256&&last.sequence===700&&last.read.returnedBytes==='1','Reads beyond the old128-record stop are still captured and uniquely identified');
check(last.path===name&&last.writeback.complete&&last.writeback.matched&&t.readIndex===700&&t.startedRetired===70100,'Late reads retain the opened path and restart the post-writeback execution trace');
check(j.observationErrors===0&&j.records.every(r=>!r.writeback||r.writeback.matched),'An ordinary long session adds no observation errors or changed response bytes');
const atDialog=j.snapshot('77'),serviceAtDialog=O.captureServiceTrace(service);await apply(0xf,[HANDLE]);await readOne();
check(j.records.at(-1).path===null&&atDialog.records.at(-1).path===name&&atDialog.total===701,'Successful close retires the handle path without altering a prior dialog snapshot');
setName('C:\\fixture\\replacement.bin');await open();await readOne();
check(j.records.at(-1).path===name,'Handle reuse records the new file path rather than the retired one');
service.calls[199].stack[0]=0;check(serviceAtDialog.calls.at(-1).stack[0]===199,'Later process cleanup cannot overwrite the service snapshot at the first dialog');
throwTransport=true;let thrown=false;try{await readOne();}catch(e){thrown=e.message==='authored transport failure';}
check(thrown,'A real transport failure is propagated unchanged rather than hidden by observation');
throwTransport=false;await readOne();check(j.records.at(-1).writeback.matched,'A rejected transport leaves no pending response reference for the next read');
console.log(JSON.stringify({passed:true,checks,boundedValueOnly:true,guestStateUnchanged:true,gtaVTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e);process.exitCode=1;});
