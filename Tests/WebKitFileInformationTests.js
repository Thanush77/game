/* Original NTDLL -> copied NT file transport -> actual owned fd metadata and
 * production-sized reads across disjoint physical backing spans.
 * This does not measure game startup or render a frame. */
(function(root,factory){
 const node=typeof module==='object'&&module.exports,api=factory(
  node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm,
  node?require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'):root.PCWindowsWasm);
 if(node)module.exports=api;else root.PCFileInformationTests=api;
})(globalThis,function(E,W){
 'use strict';
 async function run(resource,transport){
  let checks=0,originalCalls=0;const check=(v,s)=>{checks++;if(!v)throw Error(s);},
   bytes=await resource('ntdll.dll'),image=new W.PortableImage(bytes),CODE=0x70000000n,
   STACK=0x72000000n,TABLE=0x74000000n,GATE=CODE+0x100n,END=CODE+0xff0n;
  for(const useGate of [false,true]) {
   const m=new E.GuestMemory(512);image.map(m);m.map(CODE,4096,5,new Uint8Array(4096).fill(0xc3));
   m.map(STACK,4096,3);m.map(TABLE,16384,3);
   const shared=new Uint8Array(8192);shared[0x308]=Number(useGate);shared.set(W.wordBytes(GATE),4096);
   m.map(0x7ffe0000n,8192,1,shared);
   const files=new W.NTFileServices(m,transport),runner=new W.RegionRunner(m,{returnAddress:END,
    wineGate:useGate?GATE:null,service:g=>files.call(g),budget:1000,timeoutMs:5000}),
    read64=a=>new DataView(m.read(a,8).buffer).getBigUint64(0,true),
    call=async(name,args)=>{
     const regs=Array(16).fill(0n);regs[4]=STACK+8n;m.writeLoader(regs[4],W.wordBytes(END));
     for(let i=0;i<Math.min(4,args.length);i++)regs[[1,2,8,9][i]]=BigInt(args[i]);
     for(let i=4;i<args.length;i++)m.writeLoader(regs[4]+40n+BigInt(i-4)*8n,W.wordBytes(args[i]));
     m.setState({rip:image.export(name),registers:regs});const result=await runner.run();originalCalls++;
     check(result.value!==undefined,'Original NT wrapper returns');return result.value&0xffffffffn;
    };
   const path='\\??\\C:\\sample.bin',encoded=new Uint8Array(path.length*2),pv=new DataView(encoded.buffer);
   for(let i=0;i<path.length;i++)pv.setUint16(i*2,path.charCodeAt(i),true);
   const object=new Uint8Array(48),ov=new DataView(object.buffer),string=new Uint8Array(16),sv=new DataView(string.buffer);
   ov.setUint32(0,48,true);ov.setBigUint64(16,TABLE+128n,true);ov.setUint32(24,0x40,true);
   sv.setUint16(0,encoded.length,true);sv.setUint16(2,encoded.length,true);sv.setBigUint64(8,TABLE+256n,true);
   m.writeLoader(TABLE,object);m.writeLoader(TABLE+128n,string);m.writeLoader(TABLE+256n,encoded);
   const handleOut=TABLE+1024n,iosb=TABLE+1040n,output=TABLE+2048n;
   check(await call('NtCreateFile',[handleOut,0x80100080n,TABLE,iosb,0n,0x80n,
    0x7f00000001n,0xffffffff00000001n,0x60n,0n,0x7f00000000n])===0n,'Original file open accepts real AMD64 ULONG stack padding');
   const handle=read64(handleOut);check(handle!==0n,'Real file handle published');
   m.writeLoader(output,new Uint8Array(128).fill(0xa5));
   check(await call('NtQueryFullAttributesFile',[TABLE,output])===0n,'Original full attributes wrapper returns actual metadata');
   check(read64(output+40n)===9n&&(read64(output+48n)&0x80n)!==0n&&m.read(output+56n,72).every(v=>v===0xa5),
    'Original full metadata has exact 64-bit EOF, attributes and preserved output tail');
   m.writeLoader(output,new Uint8Array(128).fill(0xa5));
   check(await call('NtQueryFullAttributesFile',[TABLE,TABLE+16n])===0xc0000005n,
    'Full metadata rejects output aliasing the copied object descriptor');
   check(m.read(output,128).every(v=>v===0xa5),'Bad full metadata has no unrelated output publication');
   m.protect(TABLE,1);let fullDenied=false;
   try{const status=await call('NtQueryFullAttributesFile',[TABLE,output]);fullDenied=status===0xc0000005n;}catch(_){fullDenied=true;}
   m.protect(TABLE,3);check(fullDenied,'Full metadata validates output write permissions before filesystem access');
   const query=async(kind=5n,length=64n,h=handle,dst=output)=>{
    m.writeLoader(output,new Uint8Array(256).fill(0xa5));m.writeLoader(iosb,new Uint8Array(16).fill(0xa5));
    return call('NtQueryInformationFile',[h,iosb,dst,length,kind]);
   };
   for(const padding of [0n,0x7f00000000000000n,0xffffffff00000000n]) {
    check(await query(padding|5n,padding|64n)===0n,'Original standard query masks only ULONG/class padding');
    check(read64(output+8n)===9n&&read64(iosb)===0n&&read64(iosb+8n)===24n,'Actual nine-byte fixture EOF and precise IOSB');
    check(m.read(output+24n,232).every(b=>b===0xa5),'Standard query leaves output tail unchanged');
   }
   for(const [kind,size]of [[4n,40],[5n,24],[6n,8],[8n,4],[14n,8],[16n,4],[17n,4],[20n,8]]) {
    check(await query(kind,128n)===0n&&read64(iosb+8n)===BigInt(size),'Related metadata original export class '+kind);
    check(m.read(output+BigInt(size),256-size).every(b=>b===0xa5),'Related metadata preserves output tail');
    check(await query(kind,BigInt(size-1))===0xc0000004n,'Original short query returns INFO_LENGTH_MISMATCH');
    check(m.read(output,256).every(b=>b===0xa5)&&read64(iosb+8n)===0n,'Short query has no information bytes');
   }
   check(await call('NtReadFile',[handle,0n,0n,0n,iosb,output,3n,0n,0n])===0n,'Original actual file read');
   check(m.read(output,3).join(',')==='49,50,51','Actual native file payload, not zero-filled data');
   check(await query(14n,8n)===0n&&read64(output)===3n,'Query position follows actual read');
   const readOffset=TABLE+3000n;m.writeLoader(readOffset,W.wordBytes(0n));
   for(const context of [0x7ffff0f240n,0x12345678ffffffffn,0xffffffffffffffffn]) {
    check(await call('NtReadFile',[handle,0n,0n,context,iosb,output,0x100000003n,readOffset,0n])===0n,
     'Original synchronous read accepts opaque APC context when no callback is requested');
    check(m.read(output,3).join(',')==='49,50,51'&&read64(iosb+8n)===3n,
     'Opaque context is not dereferenced and actual payload/count are preserved');
   }
   m.writeLoader(readOffset,W.wordBytes(20n));m.writeLoader(output,new Uint8Array(16).fill(0xa5));
   check(await call('NtReadFile',[handle,0n,0n,0xffffffffffffffffn,iosb,output,3n,readOffset,0n])===0xc0000011n,
    'Original synchronous explicit EOF read returns the real status with an opaque context');
   check(read64(iosb+8n)===0n&&m.read(output,16).every(v=>v===0xa5),'EOF context read preserves the output buffer');
   check(await query(14n,8n)===0n&&read64(output)===20n,'Original explicit EOF read updates its synchronous file position');
   const positionInput=TABLE+3072n;
   const seek=async(position,length=8n,kind=14n,h=handle,dst=positionInput)=>{
    m.writeLoader(positionInput,W.wordBytes(position));m.writeLoader(iosb,new Uint8Array(16).fill(0xa5));
    return call('NtSetInformationFile',[h,iosb,dst,length,kind]);
   };
   for(const padding of [0n,0x7f00000000000000n,0xffffffff00000000n]) {
    check(await seek(2n,padding|8n,padding|14n)===0n&&read64(iosb)===0n&&read64(iosb+8n)===0n,
     'Original seek applies only ULONG low bits and returns precise empty IOSB');
    check(await call('NtReadFile',[handle,0n,0n,0n,iosb,output,3n,0n,0n])===0n&&m.read(output,3).join(',')==='51,52,53',
     'Actual native read follows original file-position change');
   }
   check(await seek(0x100000003n)===0n&&await query(14n,8n)===0n&&read64(output)===0x100000003n,
    'Original seek/query retains offsets beyond 32 bits');
   for(const [position,length,kind,expected] of [[0xffffffffffffffffn,8n,14n,0xc000000dn],
       [0n,7n,14n,0xc00000f1n],[0n,8n,20n,0xc00000bbn]]) {
    check(await seek(position,length,kind)===expected,'Original invalid or unsupported seek fails explicitly');
    check(await query(14n,8n)===0n&&read64(output)===0x100000003n,'Failed seek preserves exact previous position');
   }
   check(await seek(0n,8n,14n,handle,iosb)===0xc0000005n,'Seek input cannot alias status output');
   check(await seek(0n,8n,14n,0xdeadbeefn)===0xc0000008n,'Unknown seek handle cannot affect a real file');
   check(await query(20n,8n)===0n&&read64(output)===9n,'Seek never changes the underlying file size');
   check(await query(18n,128n)===0xc00000bbn&&m.read(output,256).every(b=>b===0xa5),'Unsupported aggregate class returns explicit failure');
   check(await query(5n,24n,0xdeadbeefn)===0xc0000008n,'Unknown handle is never fabricated');
   check(await query(5n,24n,handle,iosb+8n)===0xc0000005n,'Aliased copied query ranges fail before native work');
   m.protect(TABLE,1);let failed=false;
   try{await call('NtQueryInformationFile',[handle,iosb,output,24n,5n]);}catch(_){failed=true;}
   m.protect(TABLE,3);check(failed||m.state().registers[0]===0xc0000005n,'Read-only metadata output fails preflight');
   check(await call('NtClose',[handle])===0n,'Original close retires owned descriptor');
   check(await query(5n,24n)===0xc0000008n,'Closed handle is stale');
   const largePath='\\??\\C:\\large.bin',largeName=new Uint8Array(largePath.length*2),largeView=new DataView(largeName.buffer);
   for(let i=0;i<largePath.length;i++)largeView.setUint16(i*2,largePath.charCodeAt(i),true);
   sv.setUint16(0,largeName.length,true);sv.setUint16(2,largeName.length,true);
   m.writeLoader(TABLE+128n,string);m.writeLoader(TABLE+256n,largeName);
   check(await call('NtCreateFile',[handleOut,0x80100080n,TABLE,iosb,0n,0x80n,1n,1n,0x60n,0n,0n])===0n,'Original opens actual large authored file');
   const largeHandle=read64(handleOut),BUFFER=0x75000000n,DECOY=0x77000000n,length=524287;
   m.map(BUFFER,131072,3);m.map(DECOY,4096,3,new Uint8Array(4096).fill(0x6c));
   m.map(BUFFER+131072n,8*1024*1024-131072,3);
   const payload=(offset,n)=>Uint8Array.from({length:n},(_,i)=>((offset+i)*29+7)%251);
   let position=0;
   for(let i=0;i<3;i++) {
    m.writeLoader(BUFFER,new Uint8Array(length).fill(0xa5));
    check(await call('NtReadFile',[largeHandle,0n,0n,0n,iosb,BUFFER,0x123456780007ffffn,0n,0n])===0n,
     'Original reads actual captured 512KB request with valid ULONG padding');
    const count=Math.min(length,1024*1024+17-position),actual=m.read(BUFFER,count),expected=payload(position,count);
    check(actual.every((v,j)=>v===expected[j])&&read64(iosb+8n)===BigInt(count),'Large original read has precise payload and byte count');
    check(m.read(BUFFER+BigInt(count),length-count).every(v=>v===0xa5),'Short EOF preserves all unwritten output bytes');
    position+=count;
   }
   check(m.read(DECOY,4096).every(v=>v===0x6c),'Virtual neighbors with unrelated linear backing cannot overwrite the intervening mapping');
   check(await call('NtQueryInformationFile',[largeHandle,iosb,output,8n,14n])===0n&&read64(output)===BigInt(position),
    'Original query sees precise position after large reads');
   check(await call('NtReadFile',[largeHandle,0n,0n,0n,iosb,BUFFER,8n*1024n*1024n,0n,0n])===0xc0000011n,
    'Native path accepts the complete explicit 8 MiB request budget and returns actual EOF');
   let overBudget=false;try{await call('NtReadFile',[largeHandle,0n,0n,0n,iosb,BUFFER,8n*1024n*1024n+1n,0n,0n]);}
   catch(e){overBudget=/exceeds 8 MiB/.test(e.message);}
   check(overBudget,'Requests above the bounded native transfer budget fail explicitly before host I/O');
   m.protect(BUFFER+131072n,1);m.writeLoader(iosb,new Uint8Array(16).fill(0xa5));
   check(await call('NtReadFile',[largeHandle,0n,0n,0n,iosb,BUFFER,BigInt(length),0n,0n])===0xc0000005n,
    'Entire cross-mapping output is preflighted before a large native read');
   check(m.read(iosb,16).every(v=>v===0xa5),'Bad large output has no partial status publication');
   m.protect(BUFFER+131072n,3);
   check(await call('NtClose',[largeHandle])===0n,'Large original file handle cleanup');
   for(const mapping of m.mappings.slice())m.unmap(mapping.base);
  }
  return {passed:true,checks,originalCalls,originalRoutes:['syscall','wine-nt'],actualNativeFileMetadata:true,
   tailBytesPreserved:true,productionSizedReads:true,fragmentedWritebackChecked:true,
   gameplayQualified:false,fpsQualified:false,gtaVTested:false};
 }
 return {run};
});
if(typeof process!=='undefined'&&process.versions?.node&&require.main===module){
 const fs=require('fs'),{spawn}=require('child_process'),readline=require('readline'),
  child=spawn(process.argv[2],[process.argv[3]],{stdio:['pipe','pipe','pipe']}),waiting=[];let stderr='';
 child.stderr.on('data',b=>stderr+=b);readline.createInterface({input:child.stdout}).on('line',line=>{
  const p=waiting.shift();try{p.resolve(JSON.parse(line));}catch(e){p.reject(e);}
 });
 const ended=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>{
  for(const p of waiting)p.reject(Error('Native file host exited'));resolve(code);});});
 const send=r=>new Promise((resolve,reject)=>{waiting.push({resolve,reject});child.stdin.write(JSON.stringify(r)+'\n');});
 (async()=>{let report;try{
  report=await module.exports.run(async()=>new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-d3d/windows/system32/ntdll.dll')),send);
 }catch(e){report={passed:false,error:String(e),stack:e.stack};}
 finally{child.stdin.end();report.nativeHostExit=await ended;
  try{report.nativeFileStats=JSON.parse(stderr);}catch(_){report.nativeSanitizerOutput=stderr;}
  if(report.nativeHostExit||report.nativeSanitizerOutput||report.nativeFileStats?.liveHandlesBeforeCleanup)report.passed=false;
  fs.writeFileSync(process.argv[4],JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));if(!report.passed)process.exitCode=1;
 }})();
}
