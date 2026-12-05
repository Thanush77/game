'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 D=require('../PCGameRuntime/WebKitGuestEngine/WindowsDisplay.js'),L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js');
(async()=>{
 let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},
  layout=JSON.parse(fs.readFileSync(process.argv[2]||'Reports/local/webkit-nonclient-metrics-20261016/font-layout.json')),
  api=new W.APISetNamespace(new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-d3d/apiset.bin'))),
  catalog=new Map(),base='ThirdParty/build/wine-interpreter-x64/dlls';
 check(layout.logFont===92&&layout.extendedFont===348&&layout.designFont===420&&layout.face===28,'Independent pinned C font descriptor ABI');
 for(const n of fs.readdirSync(base)){const dir=path.join(base,n,'x86_64-windows');if(fs.existsSync(dir))
  for(const file of fs.readdirSync(dir))if(file.endsWith('.dll'))catalog.set(file.toLowerCase(),path.join(dir,file));}
 const modules=new Map(),queue=['process-main.exe','gdi32.dll','user32.dll'];
 for(let i=0;i<queue.length;i++){
  const name=queue[i];if(modules.has(name))continue;
  const file=name==='process-main.exe'?'PCGameRuntime/Fixtures/jit-free-wine-process/process-main.exe':catalog.get(name);
  check(!!file,'Original font fixture dependency '+name);const bytes=new Uint8Array(fs.readFileSync(file)),image=new W.PortableImage(bytes);modules.set(name,bytes);
  for(const item of image.imports()){
   const resolved=api.resolve(item.library,name);if(resolved===null)throw Error('Missing original API set '+item.library);
   queue.push(W.moduleName(resolved===undefined?item.library:resolved));
  }
 }
 for(const useWineGate of [false,true]){
  const p=new P.WindowsProcess({modules:[...modules].map(([name,bytes])=>({name,bytes})),main:'process-main.exe',
   preinitialized:[...modules.keys()].filter(n=>n!=='process-main.exe'),apiSet:api.bytes,useWineGate,
   maximumModules:128,moduleAdmissionLimit:128,maximumSourceBytes:192*1024*1024,maximumPages:4096,
   nls:Object.fromEntries([['ansi','c_1252.nls'],['oem','c_437.nls'],['case','l_intl.nls']].map(([key,file])=>
    [key,new Uint8Array(fs.readFileSync('ThirdParty/downloads/madeira/wine/nls/'+file))])),
   allowImportCycles:true,preserveDelayImports:true,preload:['gdi32.dll','user32.dll']}).prepare(),m=p.memory;
  p.installUnixBridge();p.enableUser();p.enableDisplay();const d=p.display,at=0x76008000n,out=at+4096n;m.map(at,8192,3);
  await new L.PreloadedLoader(p).initialize();
  const call=(lib,name,args)=>p.procedure(p.resolve(lib,name),args),
   nt=(name,args)=>call('win32u.dll',name,args),gdi=(name,args)=>call('gdi32.dll',name,args),
   error=()=>new DataView(m.read(0x72000068n,4).buffer).getUint32(0,true),
   reset=()=>{m.writeLoader(out,new Uint8Array(512).fill(0xa5));m.writeLoader(0x72000068n,W.wordBytes(0x12345678n).slice(0,4));};
  for(const [name,id]of [['NtGdiHfontCreate',D.IDS.createFont],['NtGdiSelectFont',D.IDS.selectFont],['NtGdiGetTextMetricsW',D.IDS.textMetrics],['NtGdiGetTextExtentExW',D.IDS.textExtent]])
   check(new DataView(m.read(p.resolve('win32u.dll',name)+4n,4).buffer).getUint32(0,true)===id,'Original font selector '+name);
  const bytes=Uint8Array.from({length:420},(_,i)=>(i*29+17)&255);for(let i=0;i<32;i++){bytes[28+i*2]=65+i%26;bytes[29+i*2]=0;}
  m.writeLoader(at,bytes);const original=bytes.slice(0,92),handles=[];
  for(const size of [92,348,420]){
   reset();const h=await nt('NtGdiHfontCreate',[at,BigInt(size),123n,456n,0xdeadn]);handles.push(h);
   check(h!==0n&&d.fonts.has(h)&&error()===0x12345678,'Owned logical font; unused private Wine parameters ignored');
   // Altering the guest descriptor cannot alter the already copied object.
   m.writeLoader(at,new Uint8Array(92).fill(0x33));reset();
   check(await gdi('GetObjectType',[h])===6n,'Unmodified GDI32 recognizes real FONT shared-table entry');
   for(const count of [0,1,28,91,92,180]){
    reset();const returned=await gdi('GetObjectW',[h,BigInt(count),out]),length=Math.min(count,92);
    check(returned===BigInt(length)&&m.read(out,length).every((v,i)=>v===original[i]),'Original public GetObjectW returns exact logical descriptor/prefix');
    check(m.read(out+BigInt(length),512-length).every(x=>x===0xa5),'Font query never writes a caller tail');
   }
   check(await nt('NtGdiExtGetObjectW',[h,0n,0n])===92n,'Null output queries true LOGFONTW size');
   m.writeLoader(at,bytes);
  }
  const publicFont=await gdi('CreateFontIndirectW',[at]);handles.push(publicFont);
  check(publicFont!==0n&&d.fonts.get(publicFont).bytes.every((b,i)=>b===original[i]),'Original public CreateFontIndirectW builds its real extended descriptor');
  const dc=await nt('NtGdiCreateCompatibleDC',[0n]),stock=await nt('NtGdiGetDCObject',[dc,0x0a0000n]);
  check(stock===0x018a002dn&&d.fonts.get(stock).stock,'Owned DC starts with actual Wine SYSTEM_FONT stock identity');
  check(await gdi('SelectObject',[dc,publicFont])===stock&&d.fonts.get(publicFont).references===1,'Original GDI32 font selection transfers a logical selection reference');
  check(await nt('NtGdiGetDCObject',[dc,0x0a0000n])===publicFont,'Current selected font is authoritative');
  check(await nt('NtGdiDeleteObjectApp',[publicFont])===1n&&d.fonts.has(publicFont)&&d.fonts.get(publicFont).deletePending,'Selected font deletion is deferred');
  reset();check(await nt('NtGdiGetTextMetricsW',[dc,out,0n])===0n&&m.read(out,512).every(x=>x===0xa5),'Wine null-driver metrics failure preserves every byte, never inventing glyph sizes');
  for(const count of [-1,0,1,52])for(const flags of [0,1]){
   reset();const args=[dc,0xdead0000n,BigInt.asUintN(64,BigInt(count)),100n,out+16n,out+32n,out,BigInt(flags)],ret=await nt('NtGdiGetTextExtentExW',args);
   check(ret===(count===0?1n:0n),'Exact empty/negative/nonempty null-driver BOOL result');
   check(m.read(out,8).every(x=>x===(count<0?0xa5:0)),'SIZE is cleared only for a valid nonnegative query');
   check(m.read(out+16n,4).every(x=>x===(count===0?0:0xa5))&&m.read(out+32n,32).every(x=>x===0xa5),'Only successful empty query publishes fit count; glyph positions remain untouched');
   check(error()===0x12345678,'Ordinary unavailable measurement preserves LastError');
  }
  reset();check(await gdi('GetTextExtentPoint32W',[dc,at,3n,out])===0n&&m.read(out,8).every(x=>x===0),'Original public text measurement receives the real no-rasterizer failure');
  reset();m.protectRange(out+4n,4,1);
  check(await nt('NtGdiGetTextExtentExW',[dc,at,1n,0n,0n,0n,out,0n])===0n&&error()===998&&m.read(out,8).every(x=>x===0xa5),'Inaccessible SIZE cannot partially publish geometry');m.protectRange(out+4n,4,3);
  reset();m.protectRange(out+16n,4,1);
  check(await nt('NtGdiGetTextExtentExW',[dc,at,0n,0n,out+16n,0n,out,0n])===0n&&error()===998&&m.read(out,8).every(x=>x===0xa5),'Empty-query fit output is preflighted before SIZE publication');m.protectRange(out+16n,4,3);
  check(await nt('NtGdiSelectFont',[dc,stock])===publicFont&&!d.fonts.has(publicFont),'Last deselection retires the pending object and shared-table capability');
  check(await nt('NtGdiDeleteObjectApp',[stock])===1n&&d.fonts.has(stock),'Stock font deletion preserves the stock object');
  check(await gdi('DeleteDC',[dc])===1n,'Original DC cleanup releases its stock font selection');
  for(const h of handles.slice(0,-1))check(await gdi('DeleteObject',[h])===1n&&!d.fonts.has(h),'Original public DeleteObject retires an unselected font');
  for(const badSize of [0,91,93,347,349,419,421,0xffffffff]){
   reset();const count=d.fonts.size;check(await nt('NtGdiHfontCreate',[at,BigInt(badSize),0n,0n,0n])===0n&&error()===87&&d.fonts.size===count,'Unknown font descriptor size publishes no handle');
  }
  reset();check(await nt('NtGdiHfontCreate',[0n,92n,0n,0n,0n])===0n&&error()===0x12345678,'Null logical-font input preserves original failure behavior');
  reset();m.protectRange(at+80n,4,0);const count=d.fonts.size;
  check(await nt('NtGdiHfontCreate',[at,92n,0n,0n,0n])===0n&&error()===998&&d.fonts.size===count,'Faulting descriptor cannot publish a partial font');m.protectRange(at+80n,4,3);
  const f=await nt('NtGdiHfontCreate',[at,92n,0n,0n,0n]);reset();m.protectRange(out+80n,4,1);
  check(await nt('NtGdiExtGetObjectW',[f,92n,out])===0n&&error()===998&&m.read(out,512).every(x=>x===0xa5),'Denied output preflights all font bytes');m.protectRange(out+80n,4,3);
  check(await nt('NtGdiDeleteObjectApp',[f])===1n,'Fault fixture font retired');
  reset();check(await nt('NtGdiExtGetObjectW',[f,92n,out])===0n&&error()===6,'Stale font capability does not expose descriptor bytes');
  check(!d.stats().fontReferences&&!d.stats().fontRasterization&&d.stats().fontsCreated===d.stats().fontsDeleted,'All ordinary logical-font owners retire without claiming a rasterizer');
  p.close();check(m.usage().mappedBytes===0&&d.stats().fonts===0,'Process teardown retires every logical font and table mapping');
 }
 console.log(JSON.stringify({passed:true,checks,originalWineFontObjects:true,fontRasterization:false,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
