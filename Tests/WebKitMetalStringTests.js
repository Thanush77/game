/* Original Windows exports -> Wasm -> copied snapshots -> public Foundation.
 * Real native GPU name, not a manufactured adapter identity or FPS test. */
(function(root,factory){
 const node=typeof module==='object'&&module.exports;
 const api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm,
  node?require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'):root.PCWindowsWasm,
  node?require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'):root.PCWindowsProcess);
 if(node)module.exports=api;else root.PCMetalStringTests=api;
})(globalThis,function(E,W,P){
 'use strict';
 async function run(resource,transport,oracle) {
  let checks=0;const failures=[],check=(v,label)=>{checks++;if(!v)failures.push(label);},
   names=['ntdll.dll','kernelbase.dll','kernel32.dll','ucrtbase.dll','winemetal.dll','metal-shader.exe'],
   modules=await Promise.all(names.map(async name=>({name,bytes:await resource(name)}))),
   nls={ansi:await resource('c_1252.nls'),oem:await resource('c_437.nls'),case:await resource('l_intl.nls')},
   extraNls=await Promise.all([['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
    .map(async([name,type,id])=>({type,id,bytes:await resource(name)}))),
   p=new P.WindowsProcess({modules,main:'metal-shader.exe',nls,extraNls,preserveDelayImports:true,
    procedureLimits:{budget:1000000,timeoutMs:30000}}).prepare(),m=p.memory,start=performance.now();
  let lastRequest;const copied=async r=>{lastRequest=JSON.parse(JSON.stringify(r));return transport(r);};
  try {
   p.clocks.transport=transport;await p.initializeNls();p.installUnixBridge();p.enableMetal(copied);
   const main=p.modules.get(p.main),ntdll=p.modules.get('ntdll.dll'),metal=p.modules.get('winemetal.dll');
   for(const [name,rva]of [['WineVersionInitialize',0x69a60],['WineAllocateModule',0x35f20],
    ['WineModuleHash',0x9e420],['WineKernel32Node',0x9e628],['WineNtdllNode',0x9e640]])
     m.writeLoader(main.image.base+BigInt(main.image.exportEntry(name).rva),W.wordBytes(ntdll.image.base+BigInt(rva)));
   check((await p.dllMain(ntdll,1)&0xffffffffn)!==0n,'Original NTDLL attaches');
   check(await p.procedure(main.image.export('ProcessBootstrap'))===0n,'Original Wine module bootstrap');
   for(const r of p.order.filter(r=>r!==ntdll&&r.name!==p.main)) {
    await p.callbacks(r,1);check((await p.dllMain(r,1)&0xffffffffn)!==0n,'Original module attaches: '+r.name);
   }
   const call=(name,args=[])=>p.procedure(metal.image.export(name),args),scratch=0x79000000n;
   m.map(scratch,8192,3);const read64=a=>new DataView(m.read(a,8).buffer).getBigUint64(0,true);
   const array=await call('WMTCopyAllDevices'),device=await call('NSArray_object',[array,0n]);
   const string=await call('MTLDevice_name',[device]);
   check((string>>56n)===0x4dn,'Original GPU-name export returns opaque owned identity');
   // Foundation may return a fresh NSString with the same value on a repeated
   // getter. Stable identity is tested only when the native provider reuses it.
   check((await call('MTLDevice_name',[device])>>56n)===0x4dn,'Repeated borrowed lookup returns another checked string identity');
   for(const c of oracle.cases) {
    m.writeLoader(scratch,new Uint8Array(8192).fill(0xa5));
    const result=await call('NSString_getCString',[string,scratch,BigInt(c.length),BigInt(c.encoding)]);
    check(result===BigInt(Number(c.result)),'Original conversion BOOL matches independent Foundation');
    const bytes=m.read(scratch,8192);
    for(let i=0;i<c.length;i++)check(bytes[i]===c.bytes[i],'Exact native encoding/output byte '+i);
    check(bytes.slice(c.length).every(b=>b===0xa5),'Conversion preserves destination tail');
    check(lastRequest.input[0].bytes.length===40&&lastRequest.output[0].size===4,'Original encoding/BOOL ABI uses 40 bytes and uint32');
   }
   const good=lastRequest;
   for(const mutate of [r=>r.input.pop(),r=>r.input[0].bytes.pop(),r=>r.output[0].size=8,
    r=>r.input[1].address=r.input[0].address,r=>r.output[1].address=r.output[0].address,
    r=>r.output[1].size--,r=>r.output[1].partial=true,r=>r.input[1].bytes.pop()]) {
    const r=JSON.parse(JSON.stringify(good));r.id+=100000;mutate(r);let rejected=false;
    try{await transport(r);}catch(_){rejected=true;}check(rejected,'Malformed copied string closure is rejected');
   }
   // Keep a real explicit retain after all device and array anchors disappear.
   await call('NSObject_retain',[string]);await call('NSObject_retain',[device]);
   await call('NSObject_release',[array]);await call('NSObject_release',[device]);
   m.writeLoader(scratch,new Uint8Array(4096).fill(0xa5));
   check(await call('NSString_getCString',[string,scratch,4096n,4n])===1n,'Retained string survives device/array destruction');
   const bytes=m.read(scratch,4096),zero=bytes.indexOf(0);
   check(zero>=0&&new TextDecoder().decode(bytes.slice(0,zero))===oracle.name,'Real GPU name matches independent public Metal readback');
   await call('NSObject_release',[string]);
   // Inspect declared ranges without invoking native work on bad pointers.
   const arg=scratch+4096n,word=n=>Array.from(W.wordBytes(n));
   for(const [buffer,length]of [[arg,8n],[0n,1n],[0xfffffffffffffff0n,32n],[scratch,4097n]]) {
    m.writeLoader(arg,[...word(string),...word(buffer),...word(length),...word(4n),...word(0n)]);
    let rejected=false;try{p.metal.plan(8,arg);}catch(_){rejected=true;}check(rejected,'Invalid bounded destination is rejected before native work');
   }
   m.writeLoader(arg,[...word(string),...word(scratch),...word(16n),...word(4n),...word(0n)]);
   m.protect(scratch,1);let denied=false;try{p.metal.plan(8,arg);}catch(_){denied=true;}
   check(denied,'Read-only string destination rejected');m.protect(scratch,3);
   check(await call('DeveloperHUDProperties_instance')===0n,'Optional private developer HUD is unavailable, not fabricated');
   check(((await call('DeveloperHUDProperties_addLabel',[0n,0n,0n]))&255n)===0n,'Original C++ bool addLabel returns false in AL for unavailable HUD');
   await call('DeveloperHUDProperties_updateLabel',[0n,0n,0n]);await call('DeveloperHUDProperties_remove',[0n,0n]);
   check(p.metal.calls.filter(c=>c.kind==='unavailable-developer-hud').length===4,'All optional HUD operations report explicit unavailability');
   const raw=(op,param)=>p.procedure(p.unixAddress,[p.metalToken,BigInt(op),param]);
   const pool=await call('NSAutoreleasePool_alloc_init');
   const text='HALLOW DXMT Ω 🚗',utf8=new TextEncoder().encode(text);m.writeLoader(scratch,[...utf8,0]);
   const owned=await call('NSString_alloc_init',[scratch,4n]),borrowed=await call('NSString_string',[scratch,4n]);
   check(owned!==0n&&borrowed!==0n,'Original string factories create real Foundation strings');
   for(const value of [owned,borrowed]){
    check(await call('NSString_lengthOfBytesUsingEncoding',[value,4n])===BigInt(utf8.length),'Native byte length matches original UTF8 string');
    m.writeLoader(scratch+256n,new Uint8Array(256).fill(0xa5));
    check(await call('NSString_getCString',[value,scratch+256n,256n,4n])===1n,'Real created NSString converts through public Foundation');
    check(m.read(scratch+256n,utf8.length+1).every((b,i)=>b===(i<utf8.length?utf8[i]:0)),'Factory preserves full Unicode string bytes');
   }
   await call('NSObject_retain',[borrowed]);await call('NSObject_release',[pool]);
   check(await call('NSString_lengthOfBytesUsingEncoding',[borrowed,4n])===BigInt(utf8.length),'Explicit retain survives guest pool drain');
   await call('NSObject_release',[borrowed]);await call('NSObject_release',[owned]);
   m.writeLoader(scratch,[0xff,0]);check(await call('NSString_alloc_init',[scratch,4n])===0n,'Invalid UTF8 returns real native nil');
   // Bound the exact copied closure before any native factory is invoked.
   for(const op of [60,61]){
    m.writeLoader(arg,[...word(arg),...word(4n),...word(0n)]);
    let alias=false;try{p.metal.plan(op,arg);}catch(_){alias=true;}check(alias,'CString cannot alias its argument frame');
    m.writeLoader(arg,[...word(scratch),...word(0xffffn),...word(0n)]);
    let encoding=false;try{p.metal.plan(op,arg);}catch(_){encoding=true;}check(encoding,'Unsupported CString encoding is rejected explicitly');
    m.writeLoader(scratch,new Uint8Array(4096).fill(65));m.writeLoader(arg,[...word(scratch),...word(4n),...word(0n)]);
    let missing=false;try{p.metal.plan(op,arg);}catch(_){missing=true;}check(missing,'Unterminated CString cannot escape bounded input');
   }
   m.writeLoader(arg,word(0x12345678n));check(await raw(62,arg)===BigInt(W.NT.NOT_SUPPORTED)&&read64(arg)===0n,'Raw optional HUD query writes NULL with explicit NT unavailability');
   m.writeLoader(arg,[...word(1n),...word(0n),...word(0n),...word(0n)]);
   check(await raw(63,arg)===BigInt(W.NT.INVALID_HANDLE),'Forged non-NULL HUD handle is rejected');
   return {passed:!failures.length,checks,failures,elapsedMs:performance.now()-start,originalExportsExecuted:true,
    realNativeName:oracle.name,reference:oracle.reference,gtaVTested:false,renderedFrame:false,fpsQualified:false};
  } finally {p.close();}
 }
 return {run};
});
if(typeof process!=='undefined'&&process.versions?.node&&require.main===module) {
 const fs=require('fs'),path=require('path'),{spawn}=require('child_process'),readline=require('readline'),
  child=spawn(process.argv[3],[],{stdio:['pipe','pipe','pipe']}),waiting=[];let stderr='';
 child.stderr.on('data',b=>stderr+=b);readline.createInterface({input:child.stdout}).on('line',line=>{
  const p=waiting.shift();try{const r=JSON.parse(line);r.rejected?p.reject(Error('Native declaration rejected')):p.resolve(r);}catch(e){p?.reject(e);}
 });
 const ended=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>{for(const p of waiting)p.reject(Error('Host exited'));resolve(code);});});
 const send=r=>new Promise((resolve,reject)=>{waiting.push({resolve,reject});child.stdin.write((typeof r==='string'?r:JSON.stringify(r))+'\n');});
 const transport=r=>{
  const n=BigInt('0x'+r.state.registers[0]);if(n===0x7fff0010n)return send(r);
  if(n!==0x31n&&n!==0x5an)throw Error('Unsupported test host call');
  const value=n===0x31n?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
  return Promise.resolve({version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>
   ({address:o.address,bytes:Array.from({length:8},(_,b)=>Number((i?10000000n:value)>>BigInt(8*b)&255n))}))});
 };
 (async()=>{
  let report;try {
   const oracle=await send('oracle');report=await module.exports.run(async n=>new Uint8Array(fs.readFileSync(path.join(process.argv[2],n))),transport,oracle);
   report.nativeStats=await send('stats');
  }catch(e){report={passed:false,error:String(e),stack:e.stack};}
  finally {child.stdin.end();report.nativeHostExit=await ended;try{report.nativeFinalStats=JSON.parse(stderr.trim());}catch(_){report.nativeSanitizerOutput=stderr;}
   if(report.nativeHostExit||report.nativeSanitizerOutput||report.nativeFinalStats?.nativeReferences||report.nativeFinalStats?.cleanupFailures)report.passed=false;
   fs.writeFileSync(process.argv[4],JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));if(!report.passed)process.exitCode=1;
  }
 })();
}
