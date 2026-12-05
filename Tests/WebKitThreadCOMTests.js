// Real Wine COM thread-detach code must not release its parent's COM state.
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js');
(async()=>{
 let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  file=process.argv[2]||'ThirdParty/build/wine-interpreter-x64/dlls/combase/x86_64-windows/combase.dll',
  input=new Uint8Array(fs.readFileSync(file)),image=new W.PortableImage(input),v=new DataView(input.buffer,input.byteOffset,input.byteLength),
  pe=v.getUint32(60,true),symbols=v.getUint32(pe+12,true),count=v.getUint32(pe+16,true),strings=symbols+count*18;
 // Locate the original internal symbol from COFF; never patch the DLL or
 // replace its cleanup with an authored success stub.
 let entry=null;const debugChannels=[];
 for(let index=0;index<count;){
  const at=symbols+index*18,indirect=v.getUint32(at,true)===0,start=indirect?strings+v.getUint32(at+4,true):at;
  let end=start;while(end<input.length&&input[end]&&(indirect||end<start+8))end++;
  const name=new TextDecoder().decode(input.slice(start,end));
  if(name==='DllMain'||name==='__wine_dbch_ole'){
   const section=v.getInt16(at+12,true);check(section>0&&section<=image.sections.length,'Original DllMain has an image section');
   const address=image.base+BigInt(image.sections[section-1].rva+v.getUint32(at+8,true));
   if(name==='DllMain')entry=address;else debugChannels.push(address);
  }
  index+=1+input[at+17];
 }
 check(entry!==null,'Original Wine COM DllMain symbol is present');
 check(debugChannels.length>0,'Original mutable Wine debug-channel state is present');
 for(const useWineGate of [false,true]){
  const names=['process-main.exe','ntdll.dll','kernelbase.dll','kernel32.dll'],
   p=new P.WindowsProcess({modules:names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))})),
    main:names[0],preinitialized:names.slice(1),useWineGate}).prepare(),m=p.memory,s=new T.WindowsScheduler(p),
   data=0x75000000n,code=data+0x4000n,word=a=>new DataView(m.read(a,8).buffer).getBigUint64(0,true);
  image.map(m);
  // Model initialized Wine logging settings in mutable data. Executable
  // instructions and the original cleanup path remain byte-for-byte intact.
  for(const debugChannel of debugChannels)m.writeLoader(debugChannel,[0]);
  m.map(data,0x3000,E.READ|E.WRITE);m.map(code,4096,E.READ|E.EXEC,[0x31,0xc0,0xc3]);
  // A live parent's context pointer whose Release target is deliberately null.
  // Inheriting it reproduces the observed original Wine indirect call to zero.
  m.writeLoader(data+8n,W.wordBytes(data+0x1000n));m.writeLoader(data+0x1000n,W.wordBytes(data+0x2000n));
  m.writeLoader(0x72001758n,W.wordBytes(data));const parentBytes=m.read(data,0x3000);
  p.scheduler=s;s.threads.push({kind:'thread',id:p.threadId,teb:0x72000000n});
  const invoke=async worker=>{
   const regs=Array(16).fill(0n),rsp=worker.stack+BigInt(worker.stackBytes)-40n;
   regs[1]=image.base;regs[2]=3n;regs[4]=rsp;m.writeLoader(rsp,W.wordBytes(0x71000ff0n));
   m.setState({rip:entry,registers:regs,gsBase:worker.teb});
   return new W.RegionRunner(m,{returnAddress:0x71000ff0n,wineGate:useWineGate?0x71000100n:null,
    service:()=>{throw Error('Unexpected COM cleanup host call');},budget:1000,timeoutMs:5000}).run();
  };
  for(let i=0;i<2;i++){
   const worker=s.create(code,0n,{suspended:true});
   check(word(worker.teb+0x1758n)===0n,'Fresh worker does not inherit parent COM interfaces');
   check(word(0x72001758n)===data,'Worker creation preserves the parent COM pointer');
   const result=await invoke(worker);
   check(result.returned&&result.value===1n,'Unmodified Wine COM thread detach returns TRUE for a fresh worker');
   check(m.read(data,0x3000).every((byte,index)=>byte===parentBytes[index]),'Original COM detach leaves all parent object bytes untouched');
   m.writeLoader(worker.teb+0x1758n,W.wordBytes(data));let faulted=false;
   try{await invoke(worker);}catch(error){faulted=String(error).includes('instruction-fetch fault at 0');}
   check(faulted,'Injected inherited pointer reproduces the original null indirect-call failure');
   m.writeLoader(worker.teb+0x1758n,W.wordBytes(0n));
  }
  for(const section of image.sections.filter(section=>section.permissions&E.EXEC)){
   const bytes=m.read(image.base+BigInt(section.rva),section.rawSize);
   check(bytes.every((byte,index)=>byte===input[section.raw+index]),'Every original executable byte remains unchanged');
  }
  p.close();check(m.usage().mappedBytes===0,'Process close retires COM fixture and worker mappings');
 }
 console.log(JSON.stringify({passed:true,checks,originalWineCombase:true,inheritedPointerFailureReproduced:true,privateWorkerCOM:true,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
