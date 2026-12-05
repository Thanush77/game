/* Observe real translated original Wine D3D10.1 entry/return boundaries.
 * This checks read-only diagnostics, not device creation or GTA/FPS. */
'use strict';
const fs=require('fs'),path=require('path'),crypto=require('crypto'),{spawn}=require('child_process'),readline=require('readline'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
 P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
 L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js');
(async()=>{
 const assets=path.resolve(process.argv[2]),records=JSON.parse(fs.readFileSync(path.join(assets,'game-inputs.json'))),
  read=name=>{const r=records[name];if(!r)throw Error('Missing original resource '+name);
   const b=new Uint8Array(fs.readFileSync(path.join(assets,r.relative)));
   if(crypto.createHash('sha256').update(b).digest('hex')!==r.sha256)throw Error('Resource changed '+name);return b;},
  schema=read('apiset.bin'),api=new W.APISetNamespace(schema),sources=new Map(),pending=['ntdll.dll','kernel32.dll','dxgi.dll','d3d11.dll','imm32.dll','d3d10_1.dll'];
 let checks=0,p;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
 const file=spawn(path.resolve(process.argv[3]),[path.join(assets,'root')],{stdio:['pipe','pipe','pipe']}),waiting=[];
 let fileErrors='';file.stderr.on('data',b=>fileErrors+=b);
 readline.createInterface({input:file.stdout}).on('line',line=>{const q=waiting.shift();if(q)try{q.resolve(JSON.parse(line));}catch(e){q.reject(e);}});
 const exit=new Promise((resolve,reject)=>{file.on('error',reject);file.on('exit',code=>{waiting.splice(0).forEach(q=>q.reject(Error('Native file host exited')));resolve(code);});});
 const fileCall=r=>new Promise((resolve,reject)=>{waiting.push({resolve,reject});file.stdin.write(JSON.stringify(r)+'\n');});
 for(let i=0;i<pending.length;i++){
  const name=pending[i];if(sources.has(name))continue;const bytes=read(name);sources.set(name,bytes);
  for(const b of new W.PortableImage(bytes).imports()){
   const resolved=api.resolve(b.library,name);if(resolved===null)throw Error('No original API-set host');
   pending.push(resolved===undefined?b.library:resolved);
  }
 }
 const main='process-main.exe',fixture=path.join(__dirname,'../PCGameRuntime/Fixtures/jit-free-wine-process',main);
 sources.set(main,new Uint8Array(fs.readFileSync(fixture)));
 const nls={ansi:read('c_1252.nls'),oem:read('c_437.nls'),case:read('l_intl.nls')},
  extraNls=[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:read(name)}));
 try{
  p=new P.WindowsProcess({modules:[...sources].map(([name,bytes])=>({name,bytes})),main,
   preload:['dxgi.dll','d3d11.dll','imm32.dll','d3d10_1.dll'],maximumModules:32,maximumPages:2048,apiSet:schema,nls,extraNls,allowImportCycles:true,
   preserveDelayImports:true,procedureLimits:{budget:10000000,timeoutMs:60000}}).prepare();
  const transport=async r=>{
   const n=Number(BigInt('0x'+r.state.registers[0])&0xffffffffn);
   if([6,15,17,39,51,53,61,85,190].includes(n))return fileCall(r);
   if(![0x31,0x5a].includes(n))throw Error('Unexpected native operation '+n.toString(16));
   const v=n===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
   return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:v))}))};
  };
  p.clocks.transport=transport;
  const originalService=p.service.bind(p);p.service=gate=>{
   const s=p.memory.state();return Number(s.registers[0]&0xffffffffn)===0x49&&!s.registers[10]?p.startup.call(gate):originalService(gate);
  };
  // The fixture does not create a GPU. Original DLL startup uses the real
  // read-only file provider for queries; no synthetic filesystem result.
  p.files.transport=transport;p.installUnixBridge();p.enableUser();p.enableMetal(transport);
  const env='DXMT_USE_DEFAULT_METAL_CACHE=1\0DXMT_SHADER_CACHE=0\0DXMT_LOG_PATH=none\0\0';
  p.memory.writeLoader(0x7300c000n,Array.from(Buffer.from(env,'utf16le')));p.memory.writeLoader(0x730043f0n,W.wordBytes(BigInt(env.length*2)));
  const modulePaths=new Map([...p.modules.keys()].map(n=>[n,'\\??\\C:\\windows\\system32\\'+n]));
  const loader=await new L.PreloadedLoader(p,{modulePaths}).initialize();
  await loader.attach('kernel32.dll');await loader.attach('d3d10_1.dll');
  check(p.modules.has('d3d10core.dll')&&p.modules.has('d3d11.dll'),'Original D3D10 entry resolves to the matching DXMT core and D3D11');
  const entry=p.resolve('d3d10_1.dll','D3D10CreateDevice1'),core=p.resolve('d3d10core.dll','D3D10CoreCreateDevice'),
   out=0x7300d800n,word=a=>new DataView(p.memory.read(a,8).buffer).getBigUint64(0,true),
   executableCopies=p.order.flatMap(r=>r.image.sections.filter(s=>s.permissions&4).map(s=>({address:r.image.base+BigInt(s.rva),bytes:p.memory.read(r.image.base+BigInt(s.rva),s.rawSize)})));
  p.discardPreparedSources();p.discardMappedImageSources();
  const observer=new(require(path.resolve(process.argv[4])).GraphicsCallObserver)(p).install();
  check(entry!==core,'Wine entry and DXMT core are separately loaded original functions');
  let value=await p.procedure(entry,[0n,0n,0n,0n,0xa100n,0x20n,0n]);
  check((value&0xffffffffn)===0x80070057n,'Original null device output returns E_INVALIDARG');
  p.memory.writeLoader(out,W.wordBytes(0xa5a5a5a5a5a5a5a5n));
  value=await p.procedure(entry,[0n,0n,0n,0n,0n,0x20n,out]);
  check((value&0xffffffffn)===0x80070057n&&word(out)===0n,'Original zero feature level rejects and clears the caller output');
  if(observer){
   const r=observer.snapshot();check(r.calls.length===2&&r.calls.every(c=>c.returned&&c.hresult==='80070057')&&r.observationErrors===0&&r.pending===0,
    'Observer sees both real translated Wine entries and their actual error returns');
   check(r.calls[0].outputs.device===null&&r.calls[1].outputs.device==='0','Observer distinguishes absent output from real zeroed caller output');
  }
  check(executableCopies.every(s=>p.memory.read(s.address,s.bytes.length).every((b,i)=>b===s.bytes[i])),'Original library executable bytes remain unchanged through loader and procedure execution');
  check(!p.metal.calls.length,'Entry validation never fabricates a native GPU operation');
 }catch(e){
  if(p){const s=p.memory.state();console.error(JSON.stringify({rip:s.rip.toString(16),registers:s.registers.map(v=>v.toString(16)),
   stack:Array.from(p.memory.read(s.registers[4],128)),modules:p.order.map(r=>({name:r.name,base:r.image.base.toString(16)}))}));}
  throw e;
 }finally{
  if(p&&!p.busy){p.close();check(p.memory.usage().mappedBytes===0,'Process cleanup releases all mapped fixture images');}
  file.stdin.end();check(await exit===0&&!/runtime error|ERROR: AddressSanitizer/.test(fileErrors),'Native file host exits without sanitizer errors');
 }
 console.log(JSON.stringify({passed:true,checks,originalLibraryEntryExecuted:true,realDeviceCreated:false,gtaVTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
