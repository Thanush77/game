// Exact copied HWND/layer ABI through the original Winemetal exports.
// Window ownership is an explicit fixture; native layers are real offscreen
// CAMetalLayers. This test never claims compositor/GTA/frame-rate evidence.
'use strict';
const fs=require('fs'),path=require('path'),{spawn}=require('child_process'),readline=require('readline'),
 P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
const child=spawn(process.argv[3],[],{stdio:['pipe','pipe','pipe']}),waiting=[];let stderr='',checks=0,lastRequest;
child.stderr.on('data',b=>stderr+=b);readline.createInterface({input:child.stdout}).on('line',line=>{
 const p=waiting.shift();if(p)try{p.resolve(JSON.parse(line));}catch(e){p.reject(e);}
});
const ended=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>{for(const p of waiting)p.reject(Error('Native host exited'));resolve(code);});}),
 send=r=>new Promise((resolve,reject)=>{waiting.push({resolve,reject});child.stdin.write((typeof r==='string'?r:JSON.stringify(r))+'\n');}),
 check=(ok,label)=>{checks++;if(!ok)throw Error(label);},transport=async r=>{
  const number=BigInt('0x'+r.state.registers[0]);
  if([0x31n,0x5an].includes(number)){
   const value=number===0x31n?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
   return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:value))}))};
  }
  lastRequest=JSON.parse(JSON.stringify(r));const reply=await send(r);if(reply.rejected)throw Error('Surface declaration rejected');return reply;
 };
(async()=>{let p,report;try{
 const root=process.argv[2],names=['ntdll.dll','kernelbase.dll','kernel32.dll','ucrtbase.dll','winemetal.dll','metal-shader.exe'],
  read=n=>new Uint8Array(fs.readFileSync(path.join(root,n))),nls={ansi:read('c_1252.nls'),oem:read('c_437.nls'),case:read('l_intl.nls')},
  extraNls=[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:read(name)}));
 p=new P.WindowsProcess({modules:names.map(name=>({name,bytes:read(name)})),main:names.at(-1),nls,extraNls,preserveDelayImports:true,
  procedureLimits:{budget:1000000,timeoutMs:30000}}).prepare();const m=p.memory;
 p.clocks.transport=transport;await p.initializeNls();p.installUnixBridge();p.enableMetal(transport);
 let live=true;const hwnd=0x55400080n;p.windows={query:handle=>live&&handle===hwnd?{handle,width:1280,height:720}:null,close:()=>{live=false;p.windows=null;}};
 const main=p.modules.get(p.main),ntdll=p.modules.get('ntdll.dll');
 for(const [name,rva]of [['WineVersionInitialize',0x69a60],['WineAllocateModule',0x35f20],['WineModuleHash',0x9e420],['WineKernel32Node',0x9e628],['WineNtdllNode',0x9e640]])
  m.writeLoader(main.image.base+BigInt(main.image.exportEntry(name).rva),W.wordBytes(ntdll.image.base+BigInt(rva)));
 check((await p.dllMain(ntdll,1)&0xffffffffn)!==0n,'Original NTDLL attaches');check(await p.procedure(main.image.export('ProcessBootstrap'))===0n,'Original module bootstrap');
 for(const r of p.order.filter(r=>r!==ntdll&&r.name!==p.main)){await p.callbacks(r,1);check((await p.dllMain(r,1)&0xffffffffn)!==0n,'Original dependency attaches');}
 const a=0x79000000n;m.map(a,8192,3);const word=(at,n)=>m.writeLoader(at,W.wordBytes(n)),
  read64=at=>new DataView(m.read(at,8).buffer).getBigUint64(0,true),
  call=(name,args=[])=>p.procedure(p.resolve('winemetal.dll',name),args),
  raw=(op,param)=>p.procedure(p.unixAddress,[p.metalToken,BigInt(op),param]);
 const array=await call('WMTCopyAllDevices'),device=await call('NSArray_object',[array,0n]);
 const view=await call('CreateMetalViewFromHWND',[hwnd,device,a]),layer=read64(a),creation=JSON.parse(JSON.stringify(lastRequest));
 check(view!==0n&&layer!==0n&&view!==layer,'Original 72 creates distinct opaque view/layer identities');
 check(creation.window.handle===hwnd.toString(16).padStart(16,'0')&&creation.window.width===1280&&creation.window.height===720,'Only exact live-window geometry accompanies create');
 const before=await send('stats');
 for(const mutate of [r=>delete r.window,r=>r.window.handle='0000000000000000',r=>r.window.handle='0000000055400081',
  r=>r.window.width=0,r=>r.window.height=4097,r=>r.window.width=true,r=>r.window.width=1.5,
  r=>r.window.extra=1,r=>r.input[0].bytes.pop(),r=>r.output[0].size=8,r=>r.output[0].partial=true]){
  const r=JSON.parse(JSON.stringify(creation));r.id+=10000+checks;mutate(r);check((await send(r)).rejected===true,'Malformed or unowned create closure rejected');
 }
 check((await send('stats')).nativeCalls===before.nativeCalls,'Rejected declarations make no native surface calls');
 await call('MetalLayer_getProps',[layer,a+64n]);let props=m.read(a+64n,40),v=new DataView(props.buffer);
 check(v.getBigUint64(0,true)===device&&v.getFloat64(16,true)===1280&&v.getFloat64(24,true)===720,'Original getProps translates native device to owned handle and real layer dimensions');
 v.setFloat64(16,640,true);v.setFloat64(24,360,true);m.writeLoader(a+64n,props);await call('MetalLayer_setProps',[layer,a+64n]);
 await call('MetalLayer_getProps',[layer,a+128n]);v=new DataView(m.read(a+128n,40).buffer);
 check(v.getFloat64(16,true)===640&&v.getFloat64(24,true)===360,'Original setProps changes real offscreen layer geometry');
 check(await call('MetalLayer_nextDrawable',[layer])===0n,'Offscreen fixture supplies explicit nil, not a manufactured drawable');
 const param=a+512n;word(param,layer);word(param+8n,0xfffffffffffffff0n);
 let denied=false;try{p.metal.plan(71,param);}catch(_){denied=true;}check(denied,'Invalid property output fails in guest preflight');
 word(param+8n,param);denied=false;try{p.metal.plan(70,param);}catch(_){denied=true;}check(denied,'Property input cannot alias its pointer frame');
 word(param,hwnd);word(param+8n,device);word(param+16n,0n);word(param+24n,0n);live=false;
 denied=false;try{await raw(72,param);}catch(_){denied=true;}check(denied,'Destroyed/unknown window cannot acquire a native surface');live=true;
 await call('ReleaseMetalView',[view]);
 word(param,layer);word(param+8n,a+64n);check(await raw(71,param)===BigInt(W.NT.INVALID_HANDLE),'View destruction retires its borrowed native layer');
 const stats=await send('stats');check(stats.windowSurfaceCreateCalls===1&&stats.windowSurfaceDetachCalls===1&&stats.layerPropertyCalls===3,'Surface ownership and actual layer operations counted');
 report={passed:true,checks,originalWinemetal:true,realPublicCAMetalLayer:true,windowOwnershipFixtureModeled:true,
  nativePresentationFixture:'Explicit nil drawables; no compositor',gameplayQualified:false,fpsQualified:false};
 }catch(e){report={passed:false,checks,error:String(e),stack:e.stack};}
 finally{
  if(p&&!p.busy&&p.state!=='closed')p.close();child.stdin.end();report.nativeHostExit=await ended;
  try{report.nativeFinalStats=JSON.parse(stderr.trim());}catch(_){report.nativeSanitizerOutput=stderr;}
  if(report.nativeHostExit||report.nativeSanitizerOutput||report.nativeFinalStats?.nativeReferences||report.nativeFinalStats?.cleanupFailures)report.passed=false;
  fs.writeFileSync(process.argv[4],JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));if(!report.passed)process.exitCode=1;
 }
})();
