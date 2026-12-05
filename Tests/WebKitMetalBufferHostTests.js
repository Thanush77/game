/* Actual copied WebKit/Metal allocation and coherency. Not a draw/FPS test. */
'use strict';
const fs=require('fs'),{spawn}=require('child_process'),readline=require('readline');
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),M=require('../PCGameRuntime/WebKitGuestEngine/WindowsMetal.js');
const child=spawn(process.argv[2],[],{stdio:['pipe','pipe','pipe']}),waiting=[];let stderr='',checks=0,lastRequest;
child.stderr.on('data',b=>stderr+=b);readline.createInterface({input:child.stdout}).on('line',line=>{const p=waiting.shift();if(p){try{p.resolve(JSON.parse(line));}catch(e){p.reject(e);}}});
const ended=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>{for(const p of waiting)p.reject(Error('Native host exited'));resolve(code);});});
const send=r=>new Promise((resolve,reject)=>{waiting.push({resolve,reject});child.stdin.write((typeof r==='string'?r:JSON.stringify(r))+'\n');});
const transport=async r=>{lastRequest=JSON.parse(JSON.stringify(r));const reply=await send(r);if(reply.rejected)throw Error('Native buffer declaration rejected');return reply;};
const check=(ok,message)=>{checks++;if(!ok)throw Error(message);if(checks%20===0)process.stderr.write('Metal buffer checks completed: '+checks+'\n');},word=n=>Array.from(W.wordBytes(BigInt(n)));
const memory=new E.GuestMemory(2048),code=0x1000n,arg=0x5000n,desc=0x8000n,data=0xc000n;
memory.map(code,4096,5,[15,5,195]);for(const address of [arg,desc,data])memory.map(address,4096,3);
const vm=new W.NTVirtualMemory(memory),metal=new M.MetalServices(memory,transport);metal.enableBufferMapping();
const read64=a=>new DataView(memory.read(a,8).buffer).getBigUint64(0,true);
function setup(op,words){memory.writeLoader(arg,words.flatMap(word));const regs=Array(16).fill(0n);regs[0]=0x7fff0010n;regs[2]=BigInt(op);regs[8]=arg;regs[10]=M.TOKEN;memory.setState({rip:code,registers:regs});memory.view.setUint32(E.ABI.status,E.STATUS.HOST_CALL,true);}
async function invoke(op,words){setup(op,words);const result=await metal.call();check(result.status===E.STATUS.DISPATCH&&result.rip===code+2n,'Stopped original host boundary resumes');return Number(result.registers[0]);}
async function mustReject(f,message){let rejected=false;try{await f();}catch(_){rejected=true;}check(rejected,message);}
async function make(length,options=0x100n,source=0n){memory.writeLoader(desc,[...word(length),...word(options),...word(source),...word(0xfeedn)]);check(await invoke(18,[device,desc,0])===0,'Native buffer factory succeeds');return {handle:read64(arg+16n),base:read64(desc+16n)};}
let device,report={passed:false,scope:'Actual Metal copied buffer allocation, coherence and lifetime',gtaVTested:false,renderedFrame:false};
(async()=>{try {
 check(await invoke(4,[0])===0,'Real device array');const array=read64(arg);
 check(await invoke(2,[array,0,0])===0,'Real native device');device=read64(arg+16n);
 const first=await make(256),owner=metal.buffers.get(first.handle);
 check(first.base!==0n&&first.base!==first.handle&&first.base!==owner.mapping,'Windows address, native copy token and opaque object are distinct');
 check(owner.length===16384&&vm.query(first.base).protect===4&&vm.reservations.length===1,'Shared allocation is rounded and guest RW');
 check(memory.read(first.base,16384).every(b=>b===0),'New shadow initialized to zero');
 let stats=await send('stats');check(stats.mappedBufferEvidence.length===1&&stats.mappedBufferEvidence[0].head.every(b=>b===0),'Independent native allocation initialized to zero');
 memory.writeLoader(data,Uint8Array.from({length:48},(_,i)=>i*5&255));
 check(await invoke(107,[first.handle,8,data,48])===0,'Original buffer-update operation succeeds');
 const goodUpdate=JSON.parse(JSON.stringify(lastRequest));
 check(memory.read(first.base+8n,48).every((b,i)=>b===(i*5&255)),'Update writes guest shadow');
 stats=await send('stats');check(stats.mappedBufferEvidence[0].head.slice(8,56).every((b,i)=>b===(i*5&255)),'Update also writes actual native MTLBuffer data');
 const before=stats;
 for(const mutate of [r=>r.input.pop(),r=>r.output[0].size--,r=>r.bufferMappings[0].mapping='4300000000000000',r=>r.bufferMappings[0].address='0000000000010000',r=>r.bufferMappings.push(r.bufferMappings[0]),r=>r.input[1].bytes.pop(),r=>r.output[0].partial=true,r=>r.bufferMappings[0].handle='4d00000000000000']) {
  const request=JSON.parse(JSON.stringify(goodUpdate));request.id=1000+checks;mutate(request);check((await send(request)).rejected===true,'Malformed update rejected before native effects');
 }
 stats=await send('stats');check(stats.nativeCalls===before.nativeCalls&&stats.bufferUploadCalls===before.bufferUploadCalls,'Rejected updates change no native objects or data');
 const second=await make(32),secondOwner=metal.buffers.get(second.handle);
 check(second.base!==first.base&&secondOwner.mapping!==owner.mapping&&vm.reservations.length===2,'Separate buffers have separate owners and mappings');
 check(await invoke(9,[device,2,0])===0,'Real command queue');const queue=read64(arg+16n);
 check(await invoke(11,[queue,0])===0,'Real command buffer');const command=read64(arg+8n);
 memory.writeLoader(first.base,[101,102,103,104]);memory.writeLoader(second.base,[201,202,203,204]);
 stats=await send('stats');check(stats.mappedBufferEvidence[0].head[0]===0,'Guest direct store needs explicit pre-commit upload');
 setup(12,[command]);const planned=metal.plan(12,arg);check(planned.input.length===3&&planned.bufferMappings.length===2,'Complete two-buffer upload closure declared');
 memory.protect(second.base,E.WRITE);await mustReject(()=>metal.plan(12,arg),'Unreadable shadow fails before native submission');memory.protect(second.base,3);
 const canonical={version:1,id:2000,kind:'syscall',state:{registers:memory.state().registers.map(x=>x.toString(16).padStart(16,'0'))},input:planned.input.map(r=>({address:r.address.toString(16).padStart(16,'0'),bytes:Array.from(memory.read(r.address,r.size))})),output:[],bufferMappings:planned.bufferMappings};
 for(const mutate of [r=>r.input.pop(),r=>r.input[2].bytes.pop(),r=>r.bufferMappings.reverse(),r=>r.bufferMappings[1].address=r.bufferMappings[0].address,r=>r.bufferMappings.pop()]) {
  const request=JSON.parse(JSON.stringify(canonical));request.id+=checks;mutate(request);check((await send(request)).rejected===true,'Malformed complete commit closure rejected');
 }
 check(await invoke(12,[command])===0,'Native command submitted after complete buffer synchronization');
 stats=await send('stats');check(stats.mappedBufferEvidence[0].head.slice(0,4).join(',')==='101,102,103,104'&&stats.mappedBufferEvidence[1].head.slice(0,4).join(',')==='201,202,203,204','Both direct CPU writes reach actual native buffers before commit');
 check(stats.bufferUploadCalls===3&&stats.bufferUploadedBytes===32816,'Exact update and pre-commit byte accounting');
 for(let i=0;i<100;i++){check(await invoke(14,[command,0])===0,'Genuine command status');if(read64(arg+8n)===4n)break;if(i===99)throw Error('GPU completion timeout');await new Promise(r=>setTimeout(r,10));}
 check(await invoke(90,[command,0xfeed])===0,'Actual completed command diagnostic logs getter');const logs=read64(arg+8n);
 if(logs) {
  memory.writeLoader(desc,new Uint8Array(32).fill(0xa5));
  check(await invoke(91,[logs,0,4,desc,0xfeed])===0&&read64(arg+32n)===0n,'Actual native empty log enumeration returns its genuine zero count');
  check(memory.read(desc,32).every(b=>b===0xa5),'Empty native logs preserve every output-tail byte');
  setup(91,[logs,0,33,desc,0]);await mustReject(()=>metal.plan(91,arg),'Log capacity budget rejected before native transport');
  setup(91,[logs,0,4,arg,0]);await mustReject(()=>metal.plan(91,arg),'Aliased log destination rejected before native transport');
  check(await invoke(1,[logs])===0,'Retained log container owner releases');
 }
 report.nativeCommandLogsQueried=true;report.emptyLogEnumerationOnly=true;
 check(await invoke(11,[queue,0])===0,'Second genuine command buffer');const blitCommand=read64(arg+8n);
 check(await invoke(30,[blitCommand,0])===0,'Real blit encoder');const blitEncoder=read64(arg+8n);
 memory.writeLoader(data,new TextEncoder().encode('HALLOW labelled native blit\0'));
 check(await invoke(61,[data,4,0])===0,'Owned native NSString for encoder annotation');const encoderLabel=read64(arg+16n);
 const labelCalls=(await send('stats')).nativeCalls;
 setup(86,[blitEncoder,encoderLabel]);const labelPlan=metal.plan(86,arg);
 check(labelPlan.input.length===1&&labelPlan.input[0].size===16&&labelPlan.output.length===0,'Encoder label ABI is two read-only capabilities without output');
 memory.protect(arg,E.READ);const labelled=await metal.call();memory.protect(arg,E.READ|E.WRITE);
 check(Number(labelled.registers[0])===0&&read64(arg)===blitEncoder&&read64(arg+8n)===encoderLabel,'Real native encoder label accepts read-only argument frame without altering it');
 check((await send('stats')).nativeCalls===labelCalls+1,'Encoder annotation reaches the native public setter exactly once');
 check(await invoke(86,[blitEncoder,device])===W.NT.INVALID_HANDLE,'Wrong label object type rejected');
 check(await invoke(86,[device,encoderLabel])===W.NT.INVALID_HANDLE,'Wrong encoder object type rejected');
 check(await invoke(1,[encoderLabel])===0,'Caller releases label after native setter');
 check(await invoke(86,[blitEncoder,encoderLabel])===W.NT.INVALID_HANDLE,'Retired label cannot be reused');
 check(await invoke(86,[blitEncoder,0])===0,'Explicit nil clears native encoder annotation');
 const largeBlit=desc+512n;
 for(let i=0;i<32;i++){
  const nop=new Uint8Array(16);new DataView(nop.buffer).setBigUint64(8,i===31?0n:largeBlit+BigInt((i+1)*16),true);
  memory.writeLoader(largeBlit+BigInt(i*16),nop);
 }
 setup(36,[blitEncoder,largeBlit]);check(metal.plan(36,arg).input.length===33,'Copied graph can contain more than sixteen independent ranges');
 check(await invoke(36,[blitEncoder,largeBlit])===0,'Complete 32-node copied blit graph reaches actual native encoder');
 const fill=new Uint8Array(48),fv=new DataView(fill.buffer);fv.setUint16(0,8,true);fv.setBigUint64(8,desc+128n,true);
 fv.setBigUint64(16,second.handle,true);fv.setBigUint64(32,4n,true);fv.setUint8(40,90);memory.writeLoader(desc,fill);
 const copy=new Uint8Array(56),cv=new DataView(copy.buffer);cv.setUint16(0,1,true);cv.setBigUint64(16,second.handle,true);
 cv.setBigUint64(32,first.handle,true);cv.setBigUint64(40,4n,true);cv.setBigUint64(48,4n,true);memory.writeLoader(desc+128n,copy);
 check(await invoke(36,[blitEncoder,desc])===0,'Complete copied blit graph reaches native encoder');
 check(await invoke(33,[blitEncoder])===0&&await invoke(12,[blitCommand])===0,'Real blit batch ends and submits');
 check(await invoke(86,[blitEncoder,0])===W.NT.INVALID_PARAMETER,'Ended encoder cannot be annotated again');
 for(let i=0;i<100;i++){check(await invoke(14,[blitCommand,0])===0,'Genuine blit completion');if(read64(arg+8n)===4n)break;if(i===99)throw Error('GPU blit timeout');await new Promise(r=>setTimeout(r,10));}
 const blitStats=await send('stats');check(blitStats.mappedBufferEvidence[0].head.slice(4,8).every(b=>b===90)&&blitStats.mappedBufferEvidence[1].head.slice(0,4).every(b=>b===90),'Independent native readback proves actual GPU fill and buffer copy');
 check(memory.read(first.base+4n,4).every(b=>b===90)&&memory.read(second.base,4).every(b=>b===90),'Completed GPU writes return to both exact guest destinations');
 check(memory.read(first.base,4).join(',')==='101,102,103,104'&&memory.read(second.base+4n,4).every(b=>b===0),'Readback preserves bytes outside GPU destinations');
 check(!metal.writebacks.some(w=>w.command===blitCommand),'Completed readback retires pending inventory');
 check(await invoke(1,[blitEncoder])===0&&await invoke(1,[blitCommand])===0,'Blit command and encoder leases retire');
 check(await invoke(0,[first.handle])===0&&await invoke(1,[first.handle])===0&&vm.reservations.length===2,'Non-final Release preserves RW shadow');
 check(await invoke(1,[first.handle])===0&&!metal.buffers.has(first.handle)&&vm.reservations.length===1,'Final native retirement frees only corresponding VM reservation');
 await mustReject(()=>memory.read(first.base,1),'Retired address is unmapped');
 check(memory.read(second.base,4).every(b=>b===90),'Unrelated mapping keeps its completed GPU results');
 check(await invoke(1,[second.handle])===0&&vm.reservations.length===0&&memory.virtualReservations.length===0&&vm.reservedBytes===0,'All shared VM owners retire without stale reservation arrays');
 const privateBuffer=await make(128,0x20n);check(privateBuffer.base===0n&&!metal.buffers.get(privateBuffer.handle).mapping,'Private allocation publishes no CPU address');check(await invoke(1,[privateBuffer.handle])===0,'Private owner releases');
 // The original DXMT draw allocates a 4 MiB argument buffer with a supplied
 // guest pointer. Verify every byte through a real GPU copy into independently
 // inspected native storage, rather than accepting the factory result alone.
 const suppliedBase=0x200000000n,suppliedBytes=4*1024*1024,supplied=new Uint8Array(suppliedBytes);
 let suppliedHash=2166136261;
 for(let i=0;i<suppliedBytes;i++){supplied[i]=(i*37+(i>>>12)*19+7)&255;suppliedHash=Math.imul(suppliedHash^supplied[i],16777619)>>>0;}
 memory.map(suppliedBase,suppliedBytes,E.READ,supplied);
 const suppliedBuffer=await make(suppliedBytes,0x101n,suppliedBase),suppliedRecord=metal.buffers.get(suppliedBuffer.handle);
 check(suppliedRecord.source===suppliedBase&&!suppliedRecord.mapping&&suppliedRecord.length===suppliedBytes,'4 MiB supplied backing preserves guest identity without publishing a native pointer');
 const suppliedRequest=JSON.parse(JSON.stringify(lastRequest)),beforeSupplied=await send('stats');
 for(const mutate of [r=>r.input[2].bytes.pop(),r=>r.input.push(r.input[2]),
     r=>{const bytes=Uint8Array.from(r.input[1].bytes);new DataView(bytes.buffer).setBigUint64(0,8n*1024n*1024n+1n,true);r.input[1].bytes=Array.from(bytes);},
     r=>r.output[1].address=r.input[2].address]) {
  const request=JSON.parse(JSON.stringify(suppliedRequest));
  request.id=10000+checks;
  mutate(request);
  check((await send(request)).rejected===true,'Malformed large supplied backing rejected before native allocation');
 }
 const afterSupplied=await send('stats');check(afterSupplied.nativeCalls===beforeSupplied.nativeCalls&&afterSupplied.bufferDataBytes===beforeSupplied.bufferDataBytes,'Rejected supplied data does not allocate or submit native work');
 memory.writeLoader(desc,[...word(8*1024*1024+1),...word(0x101),...word(suppliedBase),...word(0)]);setup(18,[device,desc,0]);
 await mustReject(()=>metal.plan(18,arg),'Oversize supplied buffer rejected before copying guest data');
 const suppliedTarget=await make(suppliedBytes),suppliedTargetOwner=metal.buffers.get(suppliedTarget.handle);
 check(await invoke(11,[queue,0])===0,'Supplied-buffer copy command');const suppliedCommand=read64(arg+8n);
 check(await invoke(30,[suppliedCommand,0])===0,'Supplied-buffer real blit encoder');const suppliedEncoder=read64(arg+8n);
 const suppliedCopy=new Uint8Array(56),suppliedView=new DataView(suppliedCopy.buffer);suppliedView.setUint16(0,1,true);
 suppliedView.setBigUint64(16,suppliedBuffer.handle,true);suppliedView.setBigUint64(32,suppliedTarget.handle,true);suppliedView.setBigUint64(48,BigInt(suppliedBytes),true);memory.writeLoader(desc,suppliedCopy);
 check(await invoke(36,[suppliedEncoder,desc])===0&&await invoke(33,[suppliedEncoder])===0&&await invoke(12,[suppliedCommand])===0,'Full supplied buffer copied by native GPU');
 check(await invoke(13,[suppliedCommand])===0,'Wait for actual supplied-buffer GPU completion');
 const suppliedEvidence=(await send('stats')).mappedBufferEvidence.find(r=>r.mapping===suppliedTargetOwner.mapping.toString(16).padStart(16,'0'));
 check(suppliedEvidence?.length===suppliedBytes&&suppliedEvidence.fnv1a===suppliedHash,'Independent native full-buffer hash proves 4 MiB supplied data survives creation and commit');
 check(memory.read(suppliedTarget.base,suppliedBytes).every((b,i)=>b===supplied[i]),'Wait completion publishes every copied byte to the Windows staging shadow');
 check(memory.read(suppliedBase,suppliedBytes).every((b,i)=>b===supplied[i]),'Read-only guest source is unchanged');
 for(const handle of [suppliedEncoder,suppliedCommand,suppliedBuffer.handle,suppliedTarget.handle])check(await invoke(1,[handle])===0,'Supplied buffer and command owners retire');
 memory.unmapRange(suppliedBase,suppliedBytes,true);
 check(vm.reservedBytes===0&&!vm.reservations.length,'Supplied-buffer diagnostic leaves no mapped guest owner');
 report.suppliedBufferBytes=suppliedBytes;report.suppliedBufferHash=suppliedHash;report.suppliedBufferGPUCopy=true;
 const staging=await make(32*1024*1024),stagingOwner=metal.buffers.get(staging.handle);
 check(stagingOwner.length===32*1024*1024&&vm.query(staging.base).protect===4&&memory.read(staging.base,64).every(b=>b===0),'Original 32 MiB staging request receives bounded lazy guest backing');
 check(lastRequest.input.length===2&&lastRequest.input.reduce((sum,r)=>sum+r.bytes.length,0)===56,'Large allocation sends only arguments and descriptor, no giant initial JSON payload');
 const stagingStats=await send('stats');check(stagingStats.bufferDataBytes===32*1024*1024&&stagingStats.mappedBufferEvidence[0].length===32*1024*1024,'Large native allocation budget matches independent retained data');
 const adjacent=await make(16384),adjacentOwner=metal.buffers.get(adjacent.handle);
 check(stagingOwner.mapping+BigInt(stagingOwner.length)<=adjacentOwner.mapping||adjacentOwner.mapping+BigInt(adjacentOwner.length)<=stagingOwner.mapping,'Large mapping-token address ranges do not overlap the next allocation');
 check(await invoke(1,[adjacent.handle])===0,'Adjacent owner retires independently');
 check(await invoke(24,[device,70,0])===0,'Linear texture alignment queries real native device');
 const alignment=read64(arg+16n);check(alignment>0n&&(alignment&(alignment-1n))===0n,'Native linear alignment is a nonzero power of two');
 const textureInfo=new Uint8Array(48),textureView=new DataView(textureInfo.buffer);
 for(const [offset,value] of [[0,70],[4,4],[8,4],[12,1],[16,1],[20,0x01010102]])textureView.setUint32(offset,value,true);
 memory.writeLoader(desc,textureInfo);
 check(await invoke(22,[staging.handle,desc,0,alignment>16n?alignment:16n,0])===0,'Real buffer-backed linear texture creation');
 const linear=read64(arg+32n);check(linear!==0n,'Linear texture publishes an owned opaque handle');
 memory.writeLoader(staging.base,[11,22,33,44]);memory.writeLoader(staging.base+BigInt(stagingOwner.length)-4n,[55,66,77,88]);
 check(await invoke(11,[queue,0])===0,'Large staging submission command');const stagingCommand=read64(arg+8n);
 setup(12,[stagingCommand]);const largePlan=metal.plan(12,arg),largeRequest={version:1,id:5000,kind:'syscall',state:{registers:memory.state().registers.map(x=>x.toString(16).padStart(16,'0'))},
     input:largePlan.input.map(r=>({address:r.address.toString(16).padStart(16,'0'),bytes:Array.from(memory.read(r.address,r.size))})),output:[],bufferMappings:largePlan.bufferMappings,bufferSnapshots:largePlan.bufferSnapshots};
 const preCompact=await send('stats');
 for(const mutate of [r=>r.bufferSnapshots.pop(),r=>r.bufferSnapshots[0].length--,
     r=>r.bufferSnapshots[0].handle='4d00000000000000',r=>r.bufferSnapshots[0].chunks.push(r.bufferSnapshots[0].chunks[0]),
     r=>r.bufferSnapshots[0].chunks[0].offset++,r=>r.bufferSnapshots[0].chunks[0].data='AA==',
     r=>r.bufferSnapshots[0].chunks[0].data+='=',r=>r.input.push(r.input[0])]) {
     const request=JSON.parse(JSON.stringify(largeRequest));mutate(request);check((await send(request)).rejected===true,'Malformed compact staging snapshot rejected before native submission');
 }
 const postCompact=await send('stats');check(postCompact.nativeCalls===preCompact.nativeCalls&&postCompact.commitCalls===preCompact.commitCalls&&postCompact.bufferUploadCalls===preCompact.bufferUploadCalls,'Malformed compact snapshots neither upload data nor submit commands');
 check(await invoke(12,[stagingCommand])===0,'Large sparse staging buffer synchronizes before genuine commit');
 check(lastRequest.input.length===1&&lastRequest.bufferSnapshots.length===1&&lastRequest.bufferSnapshots[0].chunks.length===2,'Large sparse transfer contains both changed pages with no giant byte array');
 let hash=2166136261;for(let i=0;i<stagingOwner.length;i++){const value=i<4?[11,22,33,44][i]:i>=stagingOwner.length-4?[55,66,77,88][i-stagingOwner.length+4]:0;hash=Math.imul(hash^value,16777619)>>>0;}
 check((await send('stats')).mappedBufferEvidence[0].fnv1a===hash,'Independent complete native hash verifies first and final staging pages and all omitted zero pages');
 for(let i=0;i<100;i++){check(await invoke(14,[stagingCommand,0])===0,'Large staging real completion');if(read64(arg+8n)===4n)break;if(i===99)throw Error('Staging completion timeout');await new Promise(r=>setTimeout(r,10));}
 check(await invoke(1,[stagingCommand])===0,'Large staging command retires');
 memory.writeLoader(staging.base+BigInt(stagingOwner.length)-4n,[0,0,0,0]);
 check(await invoke(11,[queue,0])===0,'Second large staging submission');const zeroCommand=read64(arg+8n);
 check(await invoke(12,[zeroCommand])===0&&lastRequest.bufferSnapshots[0].chunks.length===1,'Omitted pages replace old native content with zero');
 hash=2166136261;for(let i=0;i<stagingOwner.length;i++)hash=Math.imul(hash^(i<4?[11,22,33,44][i]:0),16777619)>>>0;
 check((await send('stats')).mappedBufferEvidence[0].fnv1a===hash,'Independent full native hash proves zero-page replacement');
 check(await invoke(13,[zeroCommand])===0&&await invoke(1,[zeroCommand])===0,'Actual completion wait before final staging cleanup');
 check(await invoke(1,[staging.handle])===0&&metal.buffers.has(staging.handle)&&vm.reservations.length===1,'Linear texture retains its parent buffer and mapped shadow');
 check(await invoke(1,[linear])===0&&vm.reservedBytes===0&&vm.reservations.length===0,'Linear texture retirement releases both native and guest parent ownership');
 for(const handle of [command,queue,array])check(await invoke(1,[handle])===0,'Remaining native owner cleanup');
 metal.close();stats=await send('stats');report.nativeMetalStats=stats;
 check(stats.liveHandles===0&&stats.nativeReferences===0&&stats.bufferDataBytes===0&&!stats.mappedBufferEvidence.length&&!stats.cleanupFailures&&!stats.providerFailures,'All native data and mapping leases released');
 report.passed=true;
} catch(error){report.error=String(error);report.stack=error.stack;}finally{
 report.checks=checks;child.stdin.end();report.nativeHostExit=await ended;try{report.nativeFinalStats=JSON.parse(stderr.trim());}catch(_){report.nativeSanitizerOutput=stderr;report.passed=false;}
 if(report.nativeHostExit||report.nativeFinalStats?.nativeReferences||report.nativeFinalStats?.cleanupFailures)report.passed=false;
 fs.writeFileSync(process.argv[3],JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify({passed:report.passed,checks,error:report.error}));if(!report.passed)process.exitCode=1;
}})().catch(error=>{console.error(error);child.kill();process.exitCode=1;});
