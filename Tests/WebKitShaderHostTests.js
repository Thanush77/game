/* Copied native parser transport with an instrumented provider, not real SM50. */
'use strict';
const fs=require('fs'),path=require('path'),{spawn}=require('child_process'),readline=require('readline');
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),S=require('../PCGameRuntime/WebKitGuestEngine/WindowsShaders.js');
const M=require('../PCGameRuntime/WebKitGuestEngine/WindowsMetal.js');
const child=spawn(process.argv[2],[],{stdio:['pipe','pipe','pipe']}),waiting=[];let stderr='',checks=0,lastRequest;
const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
child.stderr.on('data',b=>stderr+=b);readline.createInterface({input:child.stdout}).on('line',line=>{const p=waiting.shift();if(p){try{p.resolve(JSON.parse(line));}catch(e){p.reject(e);}}});
const ended=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>{for(const p of waiting)p.reject(Error('Native test host exited'));resolve(code);});});
const send=r=>new Promise((resolve,reject)=>{waiting.push({resolve,reject});child.stdin.write((typeof r==='string'?r:JSON.stringify(r))+'\n');});
const transport=async r=>{lastRequest=JSON.parse(JSON.stringify(r));const v=await send(r);if(v.rejected)throw Error('Native shader declaration rejected');return v;};
const memory=new E.GuestMemory(512),code=0x1000n,arg=0x5000n,dxbc=0x8000n,sh=0xa000n,reflection=0xc000n,err=0xe000n,constants=0x10000n,args=0x12000n,text=0x14000n;
for(const a of [arg,dxbc,sh,reflection,err,constants,args,text,0x16000n,0x18000n,0x1a000n,0x1c000n])memory.map(a,4096,3);
memory.map(code,4096,5,[15,5,195]);memory.writeLoader(dxbc,Array.from(Buffer.from('shader-fixture\0\0')));
const metal=new M.MetalServices(memory,transport);new W.NTVirtualMemory(memory);metal.enableShaderParsing();
const channel=metal.channel,service=metal.shaders;
const word=n=>Array.from(W.wordBytes(BigInt(n))),read64=a=>new DataView(memory.read(a,8).buffer).getBigUint64(0,true);
function setup(op,words){memory.writeLoader(arg,words.flatMap(word));const v=memory.view;for(let i=0;i<16;i++)v.setBigUint64(i*8,0n,true);v.setBigUint64(0,0x7fff0010n,true);v.setBigUint64(2*8,BigInt(op),true);v.setBigUint64(8*8,arg,true);v.setBigUint64(10*8,S.TOKEN,true);v.setBigUint64(E.ABI.rip,code,true);v.setUint32(E.ABI.status,E.STATUS.HOST_CALL,true);}
async function invoke(op,words){setup(op,words);const r=await metal.call();check(r.status===E.STATUS.DISPATCH&&r.rip===code+2n,'Actual stopped syscall state resumes precisely');return Number(r.registers[0]);}
(async()=>{let report={passed:false,scope:'Authored copied parser ABI and ownership transport',realShaderTranslationTested:false,gtaVTested:false,gpuExecuted:false};
try{
 check(await invoke(74,[dxbc,16,sh,reflection,err,0])===0,'Initialization transport succeeds');const handle=read64(sh),original=JSON.parse(JSON.stringify(lastRequest));
 check(handle!==0n&&read64(err)===0n,'Native objects become opaque owned IDs');check(service.shaders.get(handle).constants===1&&service.shaders.get(handle).arguments===2,'Only actual native reflection sizes are cached');
 check(memory.read(arg+40n,4).every(x=>x===0),'Actual parser return code is zero');
 check((await send('stats')).liveObjects===1,'Exactly one actual parser owner survives successful initialization');
 const before=await send('stats');
 const defects=[r=>r.id=0,r=>r.kind='wine-nt',r=>r.state.registers[10]='0000000000000000',r=>r.state.registers[2]='000000000000004c',r=>r.input.pop(),r=>r.input[1].bytes.pop(),r=>r.input[2].bytes[0]=256,r=>r.input[2].address=r.input[1].address,r=>r.output[0].size=7,r=>r.output.reverse(),r=>r.output[1].partial=true,r=>r.output[0].address='ffffffffffffffff',r=>r.input[0].bytes.push(0)];
 for(const mutate of defects){const r=JSON.parse(JSON.stringify(original));r.id=1000+checks;mutate(r);const reply=await send(r);check(reply.rejected===true,'Malformed exact parser declaration is rejected');}
 check((await send(original)).rejected===true,'Replayed completed request is rejected');const after=await send('stats');
 check(after.nativeCalls===before.nativeCalls&&after.nativeObjects===before.nativeObjects&&after.lastID===before.lastID,'Malformed declarations and replay cannot invoke native work or consume sequence');
 // Guest reflection data may change; output sizes still derive from native owner.
 memory.writeLoader(reflection+8n,Array(8).fill(255));
 check(await invoke(88,[handle,constants,args])===0,'Owned argument reflection uses original native counts');
 check(memory.read(constants,16).every(x=>x===0x12)&&memory.read(args,32).every(x=>x===0x34),'Native reflection records are copied into exact guest outputs');
 check(lastRequest.input.length===3&&lastRequest.output[0].size===16&&lastRequest.output[1].size===32,'Guest reflection tampering cannot resize native argument arrays');
 const goodArguments=JSON.parse(JSON.stringify(lastRequest)),stats=await send('stats');
 for(const mutate of [r=>r.output[0].size=32,r=>r.input[1].bytes.pop(),r=>r.input[1].address=r.input[0].address]){
  const r=JSON.parse(JSON.stringify(goodArguments));r.id=2000+checks;mutate(r);check((await send(r)).rejected===true,'Malformed argument reflection is rejected before native call');
 }
 check((await send('stats')).nativeCalls===stats.nativeCalls,'Reflection rejection performs no native operation');
 check(await invoke(88,[handle,0,0])===0,'Original nullable argument arrays remain supported');
 const untouched=memory.read(constants,32);check(await invoke(88,[handle+0x100000n,constants,args])===0xc0000008,'Unknown owner returns INVALID_HANDLE');
 check(memory.read(constants,32).every((x,i)=>x===untouched[i]),'Unknown owner cannot modify outputs');
 setup(74,[dxbc,16,sh,reflection,err,0]);memory.protect(reflection,E.READ);let rejected=false;try{service.plan(74,arg);}catch(_){rejected=true;}
 check(rejected,'Read-only reflection output rejects before host submission');memory.protect(reflection,3);
 setup(74,[dxbc,16,sh,sh,err,0]);rejected=false;try{service.plan(74,arg);}catch(_){rejected=true;}check(rejected,'Aliased external outputs reject during guest preflight');
 const name=0x16000n,common=0x18000n,layout=0x1a000n,elements=0x1c000n;
 memory.writeLoader(name,Array.from(Buffer.from('main\0')));
 memory.writeLoader(common,[...word(layout),2,0,0,0,54,1,0,0]);
 memory.writeLoader(layout,[...word(0),4,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,...word(elements)]);
 memory.writeLoader(elements,[0,0,0,0,0,0,0,0,0,0,0,0,29,0,0,0,0,0,0,0]);
 check(await invoke(76,[handle,common,name,sh,err,0])===0,'Compiler receives independently copied linked arguments and input layout');
 const bitcode=read64(sh),compiled=JSON.parse(JSON.stringify(lastRequest));
 check(bitcode!==0n&&bitcode!==handle&&read64(err)===0n,'Compilation publishes a distinct opaque bitcode owner');
 check(lastRequest.input.length===7&&lastRequest.output.length===3,'Compiler transfer contains exact name, nodes, auxiliary elements and prior outputs');
 check((await send('stats')).compiledShaders===1&&(await send('stats')).liveObjects===2,'Successful compiler result owns one native bitcode');
 check(await invoke(77,[bitcode,args])===0,'Native compiled bytes copy into a real guest VM allocation');
 const dataPointer=read64(args),dataLength=read64(args+8n),mapping=service.bitcodes.get(bitcode),mappedBefore=memory.usage().mappedBytes;
 check(dataLength===5n&&dataPointer===mapping.base&&dataPointer!==BigInt('0x'+mapping.token),'Native copy token is replaced by a real guest address');
 check(memory.read(dataPointer,5).join(',')==='66,67,192,222,42','Exact compiled bytecode survives copied transport');
 check(memory.vmManager.query(dataPointer).protect===2,'Compiled bytes are read-only Windows data');
 let denied=false;try{memory.read(dataPointer,1,E.WRITE);}catch(_){denied=true;}check(denied,'Compiled bytes do not permit guest writes');
 const mappedStats=await send('stats');check(mappedStats.liveCopiedSpans===1&&mappedStats.bitcodeQueries===1&&mappedStats.exportedBitcodeBytes===5,'Native copy ownership and byte counts match');
 check(await invoke(77,[bitcode,args])===0,'Repeated bitcode read reuses the owned native copy');
 check(read64(args)===dataPointer&&memory.usage().mappedBytes===mappedBefore&&(await send('stats')).nativeCalls===mappedStats.nativeCalls,'Repeated read creates no duplicate VM allocation or native query');
 const originalTransport=service.transport;
 for(const mutate of [r=>r.compiledData.size++,r=>r.compiledData.token='420000000000ffff',r=>r.compiledData.base64='!!!!!!!!',r=>r.output[0].bytes[8]++,r=>delete r.compiledData]){
  service.transport=async request=>{const reply=await originalTransport(request);mutate(reply);return reply;};setup(77,[bitcode,args]);
  const before=memory.saveContext(),prior=memory.read(args,16);let failed=false;try{await service.call();}catch(_){failed=true;}
  check(failed&&memory.state().status===E.STATUS.HOST_CALL,'Malformed copied bitcode fails before CPU resume');
  check(memory.read(args,16).every((b,i)=>b===prior[i])&&memory.saveContext().core.every((b,i)=>b===before.core[i]),'Malformed copied data preserves guest output and CPU state');
 }
 service.transport=originalTransport;
 check(await invoke(77,[handle,args])===0xc0000008,'Shader handle cannot expose compiled data');
 const compileBefore=await send('stats');
 for(const mutate of [r=>r.input[1].bytes[4]=1,r=>r.input[2].bytes[8]=9,r=>r.input[3].bytes[20]=33,r=>r.input[4].bytes.pop(),r=>r.output[0].address=r.input[1].address,r=>r.input.splice(4,1),r=>r.input[2].bytes.splice(0,8,...word(common))]){
  const r=JSON.parse(JSON.stringify(compiled));r.id=3000+checks;mutate(r);check((await send(r)).rejected===true,'Malformed compiler graph is rejected before native compilation');
 }
 check((await send('stats')).nativeCalls===compileBefore.nativeCalls,'Malformed compiler requests cannot invoke native work');
 const expectPlanFailure=(words,message)=>{setup(76,words);let failed=false;try{service.plan(76,arg);}catch(_){failed=true;}check(failed,message);};
 memory.writeLoader(common,word(common));expectPlanFailure([handle,common,name,sh,err,0],'Cyclic compiler graph rejects in guest preflight');memory.writeLoader(common,word(layout));
 expectPlanFailure([handle,common,name,name,err,0],'Compiler name cannot alias output publication');
 expectPlanFailure([handle,common,name,sh,sh,0],'Compiler outputs must be disjoint');
 memory.protect(name,E.WRITE);expectPlanFailure([handle,common,name,sh,err,0],'Unreadable compiler name rejects before submission');memory.protect(name,3);
 check(await invoke(76,[bitcode,0,name,sh,err,0])===0xc0000008,'Wrong-kind shader owner cannot be compiled');
 check(await invoke(78,[handle])===0xc0000008,'Shader owner cannot be destroyed as bitcode');
 check(await invoke(78,[bitcode])===0,'Actual compiled bitcode is released');
 check(!service.bitcodes.has(bitcode)&&memory.vmManager.reservations.length===0&&(await send('stats')).liveCopiedSpans===0,'Bitcode release retires both native copy and owned guest reservation');
 check(await invoke(78,[bitcode])===0xc0000008,'Stale compiled bitcode cannot be released again');
 check(await invoke(76,[handle,0,name,sh,err,0])===0,'Compiler supports a null optional argument chain');
 const retryBitcode=read64(sh),vm=memory.vmManager,allocate=vm.allocate;
 setup(77,[retryBitcode,args]);const failedContext=memory.saveContext(),failedOutput=memory.read(args,16);vm.allocate=()=>{throw Error('Injected VM allocation failure');};
 let allocationFailed=false;try{await service.call();}catch(_){allocationFailed=true;}vm.allocate=allocate;
 check(allocationFailed&&memory.state().status===E.STATUS.HOST_CALL,'VM allocation failure cannot resume guest execution');
 check(memory.read(args,16).every((b,i)=>b===failedOutput[i])&&memory.saveContext().core.every((b,i)=>b===failedContext.core[i]),'VM allocation failure rolls back CPU and output publication');
 check(!service.bitcodes.has(retryBitcode)&&vm.reservations.length===0,'Failed VM allocation creates no guest data owner');
 check(await invoke(77,[retryBitcode,args])===0,'Owned native data supports retry after VM allocation failure');
 check(memory.read(read64(args),5).join(',')==='66,67,192,222,42','Retry publishes complete real guest backing');
 check(await invoke(78,[read64(sh)])===0,'Null-chain compilation also cleans up completely');
 await send('provider-error');check(await invoke(76,[handle,common,name,sh,err,0])===0,'Compiler failure remains an ordinary compiler result');
 const compilerError=read64(err);check(read64(sh)===0n&&compilerError!==0n&&new DataView(memory.read(arg+40n,4).buffer).getInt32(0,true)===1,'Failed compilation publishes error ownership and no bitcode');
 check(await invoke(79,[compilerError,text,128,0])===0,'Actual compiler failure text can be retrieved');
 check(Buffer.from(memory.read(text,19)).toString()==='real compiler error','Compiler failure preserves provider text');
 check(await invoke(80,[compilerError])===0,'Failed compiler error is released');await send('provider-ok');
 check(await invoke(75,[handle])===0,'Successful native destroy retires the actual owner');check(!service.shaders.has(handle),'Guest metadata retires only after successful native destroy');
 check(await invoke(88,[handle,constants,args])===0xc0000008,'Retired shader cannot supply argument metadata');
 await send('provider-error');check(await invoke(74,[dxbc,16,sh,reflection,err,0])===0,'Actual parser error is a parser result, not transport failure');const errorHandle=read64(err);
 check(read64(sh)===0n&&errorHandle!==0n&&new DataView(memory.read(arg+40n,4).buffer).getInt32(0,true)===1,'Compiler error publishes its actual error owner and return code');
 check(!service.shaders.size,'Failed parser cannot create successful guest shader metadata');
 memory.writeLoader(text,Array(128).fill(0xa5));check(await invoke(79,[errorHandle,text,128,0])===0,'Owned compiler error text copied through partial output');
 const length=Number(read64(arg+24n)),data=memory.read(text,128);
 check(length===19&&Buffer.from(data.slice(0,length)).toString()==='real compiler error'&&data[length]===0,'Actual returned text length and terminator match');
 check(data.slice(length+1).every(x=>x===0xa5)&&lastRequest.output[0].partial===true,'Partial string publication preserves untouched suffix');
 check(await invoke(80,[errorHandle])===0,'Actual error owner is released');
 check(await invoke(79,[errorHandle,text,128,0])===0xc0000008,'Stale compiler error is rejected atomically');
 check((await send('stats')).liveObjects===0&&(await send('stats')).liveBytes===0,'All real common bridge owners and retained bytecode are cleaned up');
 service.close();check(service.closed&&!service.shaders.size,'Guest service cleanup releases cached metadata');
 report.passed=true;report.checks=checks;report.nativeStats=await send('stats');
}catch(error){report.error=String(error);report.stack=error.stack;report.checks=checks;process.exitCode=1;}
finally{child.stdin.end();report.nativeHostExit=await ended;try{report.nativeCleanup=JSON.parse(stderr.trim());}catch(_){report.nativeSanitizerOutput=stderr;process.exitCode=1;report.passed=false;}
 if(report.nativeHostExit!==0||report.nativeCleanup?.nativeObjects!==0||report.nativeCleanup?.cleanupStatus!==0){report.passed=false;process.exitCode=1;}
 fs.writeFileSync(process.argv[3],JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify({passed:report.passed,checks:report.checks,error:report.error,realShaderTranslationTested:false}));}
})();
