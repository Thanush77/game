'use strict';
// Real guest execution and independently calculated outputs; no mock regions.
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
(async()=>{
 let checks=0;const check=(ok,s)=>{checks++;if(!ok)throw Error(s);};
 const m=new E.GuestMemory(64),b=0x140000000n,d=0x7000000000n,s=d+8192n,end=0x7fff000000n;
 m.map(b,4096,5,[0x8b,0x03,0x83,0xc0,7,0xc3]);m.map(d,4096,3,[35]);m.map(s,4096,3);m.writeLoader(s+2048n,W.wordBytes(end));
 const runner=new W.RegionRunner(m,{returnAddress:end,timeoutMs:60000}),registers=Array(16).fill(0n);registers[3]=d;registers[4]=s+2048n;
 let retired=0,checksum=0;
 for(let i=0;i<40;i++){
  const address=b-8192n-BigInt(i)*8192n;m.map(address,4096,3,[i]);m.setState({rip:b,registers});
  const result=await runner.run();retired+=result.retired;checksum+=Number(result.value);m.unmap(address);
  check(result.value===42n&&result.retired===3,'Each original load, add and return executes to its independent expected value');
 }
 check(retired===120&&checksum===1680,'Mapping changes preserve exact total retirement and checksum');
 check(runner.compilations===1&&runner.mappingReuses===39,'Unrelated mappings keep one compiled module, explicitly validated for every changed table');
 m.writeLoader(b+4n,[8]);m.setState({rip:b,registers});const changed=await runner.run();
 check(changed.value===43n&&changed.retired===3&&changed.compilations===2&&runner.mappingReuses===39,'Changed source really recompiles and executes its new original instructions');
 m.protect(d,E.WRITE);m.setState({rip:b,registers});
 check(await runner.run().then(()=>false,e=>e.message.startsWith('CPU stop '+E.STATUS.MEMORY_FAULT+' ')),'Reused warm operand code still faults on denied reads');
 check(m.state().retired===0&&m.state().rip===b&&m.state().faultAddress===d,'Operand fault preserves the exact unexecuted instruction');
 const sm=new E.GuestMemory(64);sm.map(b,4096,7,[0xc6,0x05,1,0,0,0,43,0xb8,42,0,0,0,0xc3]);sm.map(s,4096,3);sm.writeLoader(s+2048n,W.wordBytes(end));
 sm.setState({rip:b,registers});const sr=new W.RegionRunner(sm,{returnAddress:end}),selfChanged=await sr.run();
 check(selfChanged.value===43n&&selfChanged.retired===3&&selfChanged.compilations===2&&selfChanged.invalidations===1,'Self-modifying store retires once, invalidates, and really recompiles changed instructions');
 check(sr.mappingReuses===0,'Self modification never gets accepted as an unrelated mapping change');
 console.log(JSON.stringify({passed:true,checks,actualX64Execution:true,compilations:runner.compilations,mappingReuses:runner.mappingReuses,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
