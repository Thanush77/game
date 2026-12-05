'use strict';
const fs=require('fs'),{spawn}=require('child_process'),readline=require('readline'),
 E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
 M=require('../PCGameRuntime/WebKitGuestEngine/WindowsMetal.js');
const child=spawn(process.argv[2],[],{stdio:['pipe','pipe','pipe']}),waiting=[];let stderr='',checks=0;
child.stderr.on('data',b=>stderr+=b);readline.createInterface({input:child.stdout}).on('line',line=>{
 const p=waiting.shift();if(p){try{p.resolve(JSON.parse(line));}catch(e){p.reject(e);}}
});
const ended=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>{
 for(const p of waiting)p.reject(Error('Native capacity host exited'));resolve(code);
});});
const send=r=>new Promise((resolve,reject)=>{waiting.push({resolve,reject});child.stdin.write((typeof r==='string'?r:JSON.stringify(r))+'\n');}),
 check=(v,m)=>{checks++;if(!v)throw Error(m);},arg=0x5000n,data=0x8000n,code=0x1000n,
 m=new E.GuestMemory(),vm=new W.NTVirtualMemory(m),word=n=>Array.from(W.wordBytes(BigInt(n)));
m.map(code,4096,5,[15,5,195]);m.map(arg,4096,3);m.map(data,4096,3);
const metal=new M.MetalServices(m,async r=>{const d=await send(r);if(d.rejected)throw Error('Rejected capacity closure');return d;});metal.enableBufferMapping();
const read64=a=>new DataView(m.read(a,8).buffer).getBigUint64(0,true);
async function invoke(op,words) {
 m.writeLoader(arg,words.flatMap(word));const regs=Array(16).fill(0n);regs[0]=0x7fff0010n;regs[2]=BigInt(op);regs[8]=arg;regs[10]=M.TOKEN;
 m.setState({rip:code,registers:regs});m.view.setUint32(E.ABI.status,E.STATUS.HOST_CALL,true);
 const r=await metal.call();check(r.status===E.STATUS.DISPATCH&&r.rip===code+2n,'Copied native call retires');return Number(r.registers[0]);
}
async function make(i) {
 m.writeLoader(data,[...new TextEncoder().encode('HALLOW capacity '+i),0]);
 const status=await invoke(61,[data,4,0]);return {status,handle:read64(arg+16n)};
}
(async()=>{
 try {
  const handles=[],seen=new Set();
  for(let i=0;i<1024;i++) {
   const x=await make(i);check(x.status===0&&x.handle!==0n&&!seen.has(x.handle),'Unique real Foundation owner '+i);
   handles.push(x.handle);seen.add(x.handle);
  }
  let s=await send('stats');check(s.liveHandles===1024&&s.nativeReferences===1024,'Full bounded registry has exact native ownership');
  const before=s.nativeCalls,x=await make(1024);
  check(x.status===0xc000009a&&x.handle===0n,'1025th owner explicitly fails without publishing a handle');
  s=await send('stats');check(s.nativeCalls===before&&s.liveHandles===1024,'Exhaustion performs no native allocation or partial registration');
  const retired=handles[128];check(await invoke(1,[retired])===0,'One final Release frees one slot');
  const replacement=await make(2048);check(replacement.status===0&&replacement.handle!==retired&&!seen.has(replacement.handle),'Freed slot accepts a new non-stale identity');
  check(await invoke(1,[retired])===0xc0000008,'Retired token cannot release its replacement');
  for(let i=0;i<handles.length;i++)if(i!==128)check(await invoke(1,[handles[i]])===0,'Each original native reference releases once');
  check(await invoke(1,[replacement.handle])===0,'Replacement releases');
  s=await send('stats');check(s.liveHandles===0&&s.nativeReferences===0&&s.cleanupFailures===0,'Registry returns to zero owners without native leaks');
  check(await invoke(4,[0])===0,'Real Metal device array');const array=read64(arg);
  check(await invoke(2,[array,0,0])===0,'Borrowed real native device');const device=read64(arg+16n),buffers=[];
  for(let i=0;i<129;i++) {
   m.writeLoader(data,[...word(1),...word(0x100),...word(0),...word(0)]);
   check(await invoke(18,[device,data,0])===0,'Shared native allocation beyond old inventory boundary '+i);
   const handle=read64(arg+16n),base=read64(data+16n),record=metal.buffers.get(handle);
   check(handle!==0n&&base!==0n&&record&&record.mapping!==0n&&record.length===16384,'Mapped owner and guest shadow published '+i);
   buffers.push({handle,base});
  }
  s=await send('stats');check(metal.buffers.size===129&&s.mappedBufferEvidence.length===129&&vm.reservations.length===129,'Native inventory, mapping table and guest owners all exceed 128 together');
  check(s.bufferDataBytes===129*16384,'Every rounded allocation is included in the bounded byte budget');
  for(const b of buffers)check(await invoke(1,[b.handle])===0,'Every native buffer owner retires');
  check(metal.buffers.size===0&&vm.reservations.length===0&&vm.reservedBytes===0,'All 129 native/guest buffer owners return to zero');
  for(const h of [array])check(await invoke(1,[h])===0,'Remaining native owner retires');
  metal.close();child.stdin.end();check(await ended===0,'Native host cleanup succeeds');
  const final=JSON.parse(stderr.trim());check(final.liveHandles===0&&final.nativeReferences===0&&!final.cleanupFailures,'Terminal native ownership is empty');
  const result={passed:true,checks,maximumObjects:1024,sharedBufferOwners:129,realFoundationObjects:true,nativeHostExit:0,nativeSanitizerOutput:false,gameplayQualified:false,fpsQualified:false};
  if(process.argv[3])fs.writeFileSync(process.argv[3],JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
 } catch(e){child.kill();throw e;}
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
