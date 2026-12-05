// Private admission buffers can retire without changing caller files, mapped
// executable bytes, or the original Wine export metadata used at runtime.
'use strict';
const fs=require('fs'),path=require('path'),crypto=require('crypto'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
 P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js');
(async()=>{
 let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  hash=b=>crypto.createHash('sha256').update(b).digest('hex'),fixture=process.argv[2];
 const root='PCGameRuntime/Fixtures/jit-free-wine-process/',modules=['ntdll.dll','kernelbase.dll','kernel32.dll']
  .map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))}));
 modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(fixture,'child-main.exe')))});
 const nlsRoot='ThirdParty/downloads/madeira/wine/nls/',nls={ansi:new Uint8Array(fs.readFileSync(nlsRoot+'c_1252.nls')),
  oem:new Uint8Array(fs.readFileSync(nlsRoot+'c_437.nls')),case:new Uint8Array(fs.readFileSync(nlsRoot+'l_intl.nls'))};
 const callerHashes=modules.map(r=>hash(r.bytes)),p=new P.WindowsProcess({modules,main:'child-main.exe',nls,
  preinitialized:['ntdll.dll','kernelbase.dll','kernel32.dll']}).prepare();
 const sourceCopies=[...p.sources.values()],bytes=p.sourceBytes;
 let rejected=false;try{p.discardPreparedSources();}catch(_){rejected=true;}
 check(rejected&&p.sourceBytes===bytes&&sourceCopies.every(b=>b.byteLength>0),'A process still preparing its original loader keeps admission data');
 let earlyRetirement=false;try{p.discardMappedImageSources();}catch(_){earlyRetirement=true;}
 check(earlyRetirement&&[...p.modules.values()].every(r=>!r.image.sourceRetired),'Mapped sources cannot retire before original loader registration');
 p.installUnixBridge();await new L.PreloadedLoader(p).initialize();
 const entry=p.resolve('ntdll.dll','NtQuerySystemTime'),before=p.memory.read(entry,16);
 check(p.discardPreparedSources()===bytes&&p.sourceBytes===0&&p.sources.size===0,'A ready original loader releases its complete private source inventory');
 const canDetach=typeof ArrayBuffer.prototype.transfer==='function';
 check(sourceCopies.every(b=>canDetach?b.byteLength===0:b.byteLength>0),'Supported transfer releases source backing immediately; fallback does not pretend to detach it');
 check(modules.every((r,i)=>hash(r.bytes)===callerHashes[i]),'Caller installation and input buffers remain byte-for-byte unchanged');
 check(p.resolve('ntdll.dll','NtQuerySystemTime')===entry&&p.memory.read(entry,16).every((v,i)=>v===before[i]),
  'Relocated Wine export lookup and actual mapped machine code survive source retirement');
 check(p.modules.get('ntdll.dll').image.u16(0)===0x5a4d,'Separately owned loaded PE metadata remains readable');
 const loadedCopies=[...p.modules.values()].map(r=>r.image.bytes);
 const Child=require('../PCGameRuntime/WebKitGuestEngine/WindowsChildProcesses.js').ChildProcesses,
  beforeInfo=Child.prototype.imageInfo.call(null,p),beforeInventory=p.memoryInventory(),
  exportResult=(image,key)=>{try{const e=image.exportEntry(key);return JSON.stringify([e.rva,e.forward]);}catch(e){return 'error:'+e.message;}},
  records=[...p.modules.values()].map(({image})=>{
   try{image.exportEntry(-1);}catch(_){}
   const keys=image.exportTable?[...image.exportTable.symbols.keys(),
     ...Array.from({length:image.exportTable.functions},(_,i)=>image.exportTable.ordinalBase+i),-1,'__absent_symbol__']:[0,'__absent_symbol__'];
   return {image,keys,expected:keys.map(key=>exportResult(image,key)),
    pageHashes:image.mappingRanges(false).map(r=>[r.address,r.size,hash(p.memory.read(r.address,r.size))])};
  });
 p.busy=true;let busyRejected=false;try{p.discardMappedImageSources();}catch(_){busyRejected=true;}finally{p.busy=false;}
 check(busyRejected&&records.every(r=>!r.image.sourceRetired),'Active process retirement is rejected before any mutation');
 const retirement=p.discardMappedImageSources(),afterInventory=p.memoryInventory();
 check(retirement.removedBytes===beforeInventory.imageBytes-afterInventory.imageBytes&&retirement.removedBytes>0,
  'Inventory reports actual duplicate-buffer byte reduction');
 check(afterInventory.imageBytes===records.reduce((n,r)=>n+r.image.headerSize,0),
  'Only private PE headers remain as image byte backing');
 check(loadedCopies.every(b=>canDetach?b.byteLength===0:b.byteLength>0),'Mapped image staging buffers detach on supported engines');
 check(retirement.detachedBytes===(canDetach?beforeInventory.imageBytes:0),'Immediate release is reported only when backing actually detaches');
 check(Child.prototype.imageInfo.call(null,p).every((v,i)=>v===beforeInfo[i]),'Child image information retains original file length and header fields');
 for(const record of records) {
  record.keys.forEach((key,i)=>check(exportResult(record.image,key)===record.expected[i],
   'Exact original name/ordinal/forwarder/error survives retirement: '+key));
  for(const [at,size,expected] of record.pageHashes)check(hash(p.memory.read(at,size))===expected,
   'Retirement preserves every mapped image byte, including IAT and executable pages');
  check(record.image.u16(0)===0x5a4d&&record.image.bytes.length===record.image.headerSize,'Header views point only at compact private storage');
  for(const operation of [()=>record.image.mappingRanges(),()=>record.image.imports(),()=>record.image.delayImports(),
      ()=>record.image.relocated(record.image.base),()=>record.image.raw(record.image.sections[0].rva,1)]) {
   let failed=false;try{operation();}catch(e){failed=/source has retired/.test(e.message);}
   check(failed,'Retired source operations fail explicitly rather than returning missing bytes');
  }
 }
 check(p.discardMappedImageSources().removedBytes===0,'Repeated source retirement is idempotent');
 const ntdllBase=p.modules.get('ntdll.dll').image.base;
 check(await p.procedure(p.resolve('ntdll.dll','RtlCompareMemory'),[ntdllBase,ntdllBase,16n])===16n,
  'Original Wine procedure still executes and returns its real result after mapped-source retirement');
 p.close();check(p.memory.usage().mappedBytes===0,'Normal process teardown remains valid after source detachment');
 check(loadedCopies.every(b=>canDetach?b.byteLength===0:b.byteLength>0),'Closed loader releases its private image backing even if an old stack frame still references the metadata');
 const image=new W.PortableImage(modules[0].bytes),owned=image.mappingRanges(),borrowed=image.mappingRanges(false);
 check(owned.every(r=>r.bytes.buffer!==image.bytes.buffer)&&borrowed.every(r=>r.bytes.buffer===image.bytes.buffer),
       'Default mapping inputs stay private; explicit synchronous admission borrows the image without a second full copy');
 const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),mapped=new E.GuestMemory(512);
 image.map(mapped);const at=image.base,original=mapped.read(at,2);image.bytes[0]=0;
 check(mapped.read(at,2).every((v,i)=>v===original[i])&&modules[0].bytes[0]===0x4d,
       'Published mappings and caller installation remain independent after the staging copy is removed');
 const input=new Uint8Array(256).fill(71),copy=W.copyImageBytes(input),saved=ArrayBuffer.prototype.transfer;
 try {
  ArrayBuffer.prototype.transfer=undefined;
  check(W.releaseOwnedImageBytes(copy)===0&&copy.byteLength===256&&input.byteLength===256,'Unsupported browsers retain correct data and report zero immediate release');
 } finally {ArrayBuffer.prototype.transfer=saved;}
 let partialRejected=false;try{W.releaseOwnedImageBytes(input.subarray(1));}catch(_){partialRejected=true;}
 check(partialRejected&&input.every(v=>v===71),'A partial borrowed view cannot detach its caller buffer');
 const metadataImage=new W.PortableImage(modules[0].bytes),metadataMemory=new E.GuestMemory(512);
 let unmappedRejected=false;try{metadataImage.retireMappedSource(metadataMemory);}catch(_){unmappedRejected=true;}
 check(unmappedRejected&&!metadataImage.sourceRetired,'No staging buffer can retire before its complete owned image is mapped');
 try{metadataImage.exportEntry(-1);}catch(_){}
 const table=metadataImage.exportTable,first=table.ordinalBase;
 metadataImage.view.setUint32(metadataImage.raw(table.addresses,4),0,true);
 metadataImage.view.setUint32(metadataImage.raw(table.addresses+4,4),0xffffffff,true);
 const malformedKeys=[first,first+1,first+2,...table.symbols.keys()],malformedExpected=malformedKeys.map(k=>exportResult(metadataImage,k));
 metadataImage.map(metadataMemory);
 const oldMetadata=metadataImage.bytes;
 try {
  ArrayBuffer.prototype.transfer=undefined;
  const retired=metadataImage.retireMappedSource(metadataMemory);
  check(retired.detachedBytes===0&&oldMetadata.byteLength===metadataImage.sourceLength&&
   metadataImage.bytes.length===metadataImage.headerSize,'Fallback drops its duplicate reference without claiming backing detachment');
 }finally{ArrayBuffer.prototype.transfer=saved;}
 malformedKeys.forEach((key,i)=>check(exportResult(metadataImage,key)===malformedExpected[i],
  'Empty/invalid unused export slots retain exact lazy lookup failure without invalidating valid exports'));
 while(metadataMemory.mappings.length)metadataMemory.unmap(metadataMemory.mappings[0].base);
 W.releaseOwnedImageBytes(metadataImage.bytes);metadataMemory.releaseBacking();
 console.log(JSON.stringify({passed:true,checks,sourceBytes:bytes,mappedSourceRetirement:retirement,
  imageBytesBefore:beforeInventory.imageBytes,imageBytesAfter:afterInventory.imageBytes,transferSupported:canDetach,gtaTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
