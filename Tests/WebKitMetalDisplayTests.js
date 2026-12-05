'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js');
(async()=>{let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},root=process.argv[2];
if(!root)throw Error('Qualified original renderer resources required');
for(const useWineGate of [false,true]){
 const names=['ntdll.dll','kernelbase.dll','kernel32.dll','ucrtbase.dll','winemetal.dll','metal-shader.exe'],read=n=>new Uint8Array(fs.readFileSync(path.join(root,n))),
  nls={ansi:read('c_1252.nls'),oem:read('c_437.nls'),case:read('l_intl.nls')},
  extraNls=[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:read(name)})),
  p=new P.WindowsProcess({modules:names.map(name=>({name,bytes:read(name)})),main:names.at(-1),nls,extraNls,useWineGate,preserveDelayImports:true,
   procedureLimits:{budget:1000000,timeoutMs:30000}}).prepare(),m=p.memory;let externalCalls=0;
 try{
  p.clocks.transport=async r=>{const n=BigInt('0x'+r.state.registers[0]);
   if(![0x31n,0x5an].includes(n))throw Error('Unexpected original clock operation');
   const value=n===0x31n?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
   return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>
    ({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:value))}))};};
  await p.initializeNls();p.installUnixBridge();p.enableMetal(async()=>{externalCalls++;throw Error('Unexpected GPU transport');});
  p.metal.enableIOSDisplayQueries();let duplicate=false;try{p.metal.enableIOSDisplayQueries();}catch(_){duplicate=true;}
  check(duplicate,'A display binding cannot be replaced while live');
  const main=p.modules.get(p.main),ntdll=p.modules.get('ntdll.dll');
  for(const [name,rva]of [['WineVersionInitialize',0x69a60],['WineAllocateModule',0x35f20],['WineModuleHash',0x9e420],['WineKernel32Node',0x9e628],['WineNtdllNode',0x9e640]])
   m.writeLoader(main.image.base+BigInt(main.image.exportEntry(name).rva),W.wordBytes(ntdll.image.base+BigInt(rva)));
  check((await p.dllMain(ntdll,1)&0xffffffffn)!==0n,'Original NTDLL attaches');
  check(await p.procedure(main.image.export('ProcessBootstrap'))===0n,'Original loader bootstrap executes');
  for(const r of p.order.filter(r=>r!==ntdll&&r.name!==p.main)){await p.callbacks(r,1);check((await p.dllMain(r,1)&0xffffffffn)!==0n,'Original dependency attaches: '+r.name);}
  const call=(name,args=[])=>p.procedure(p.resolve('winemetal.dll',name),args),a=0x79000000n;
  m.map(a,4096,E.READ|E.WRITE);m.writeLoader(a,new Uint8Array(80).fill(0xa5));
  check(await call('WMTGetPrimaryDisplayId')===1n,'Original Winemetal returns the pinned iOS primary display ID');
  check(await call('WMTGetSecondaryDisplayId')===0n,'Original Winemetal reports no secondary display');
  for(const id of [0n,1n,0xffffffffffffffffn]){
   m.writeLoader(a,new Uint8Array(80).fill(0xa5));await call('WMTGetDisplayDescription',[id,a+8n]);
   const b=m.read(a,80),v=new DataView(b.buffer);
   check(v.getFloat32(40,true)===1&&v.getFloat32(44,true)===1&&v.getFloat32(48,true)===0,'Original iOS description writes max, potential and reference EDR fields');
   check(b.slice(0,40).every(v=>v===0xa5)&&b.slice(52).every(v=>v===0xa5),'Original iOS branch preserves gamut bytes and surrounding tails');
  }
  check(externalCalls===0,'Display metadata does not submit or manufacture GPU commands');
  // An authored caller executes the real Unix boundary with selected pointers.
  const raw=(op,param)=>p.procedure(p.unixAddress,[p.metalToken,BigInt(op),param]),word=(at,n)=>m.writeLoader(at,W.wordBytes(n));
  const param=a+128n,target=a+256n;
  for(const layer of [0n,1n,0xffffffffffffffffn]){
   m.writeLoader(target,new Uint8Array(16).fill(0xa5));await call('MetalLayer_getEDRValue',[layer,target]);
   const b=m.read(target,16),v=new DataView(b.buffer);
   check(v.getFloat32(0,true)===1&&v.getFloat32(4,true)===1&&b.slice(8).every(n=>n===0xa5),
    'Original iOS layer EDR thunk writes two SDR floats only and does not dereference layer');
  }
  for(const bad of [0n,0xdeadbeefn,0xfffffffffffffffen]){
   word(param,0n);word(param+8n,bad);check(await raw(97,param)===BigInt(W.NT.ACCESS_VIOLATION),'Invalid layer EDR output fails before publication');
  }
  word(param+8n,param);const edrBefore=m.read(param,16);
  check(await raw(97,param)===BigInt(W.NT.INVALID_PARAMETER)&&m.read(param,16).every((b,i)=>b===edrBefore[i]),'Layer EDR output cannot overwrite its argument pointer');
  word(param+8n,target);m.writeLoader(target,new Uint8Array(8).fill(0x73));m.protectRange(target+4n,4,E.READ);
  check(await raw(97,param)===BigInt(W.NT.ACCESS_VIOLATION)&&m.read(target,8).every(b=>b===0x73),'Whole layer EDR output preflight prevents partial writes');
  m.protectRange(target+4n,4,E.READ|E.WRITE);
  check(externalCalls===0,'Original iOS EDR queries issue no native Metal work');
  for(const op of [94,95]){
   m.protectRange(a,4096,E.READ);const before=m.read(a,4096),reply=await raw(op,param);
   check(reply===BigInt(W.NT.ACCESS_VIOLATION)&&m.read(a,4096).every((v,i)=>v===before[i]),'Unwritable display scalar fails without mutation');m.protectRange(a,4096,E.READ|E.WRITE);
  }
  word(param,1n);word(param+8n,target);m.writeLoader(target,new Uint8Array(44).fill(0x73));m.protectRange(a,4096,E.READ);
  check((await raw(96,param))===BigInt(W.NT.ACCESS_VIOLATION)&&m.read(target,44).every(v=>v===0x73),'Read-only description fails atomically');m.protectRange(a,4096,E.READ|E.WRITE);
  word(param+8n,param-24n);const overlap=m.read(param-24n,44);
  check((await raw(96,param))===BigInt(W.NT.INVALID_PARAMETER)&&m.read(param-24n,44).every((v,i)=>v===overlap[i]),'Description fields cannot overwrite their argument pointer');
  for(const bad of [0n,0xfffffffffffffff0n,0xdeadbeefn]){
   word(param+8n,bad);check((await raw(96,param))===BigInt(W.NT.ACCESS_VIOLATION),'Invalid EDR destination fails before writing');
  }
  check((await raw(96,0xdeadbeefn))===BigInt(W.NT.ACCESS_VIOLATION),'Unmapped description arguments fail');
  // Only the three fields are touched, even when the gamut prefix is read-only.
  m.map(a+8192n,32,E.READ,new Uint8Array(32).fill(0x29));m.map(a+8224n,12,E.READ|E.WRITE,new Uint8Array(12).fill(0x73));
  word(param+8n,a+8192n);check((await raw(96,param))===0n&&m.read(a+8192n,32).every(v=>v===0x29),'Untouched gamut bytes need no write permission');
  const metadata=a+512n,color=a+640n,payload=Uint8Array.from({length:28},(_,i)=>i*7+3);
  m.writeLoader(metadata,new Uint8Array(28).fill(0x5c));word(color,0x11223344n);
  check(await call('WMTQueryDisplaySetting',[1n,color,metadata])===0n&&m.read(metadata,28).every(v=>v===0x5c),
   'Original display preference query reports no setting before any update');
  word(param,1n);word(param+8n,0x77665544n);word(param+16n,0xdeadbeefn);word(param+24n,0xa5a5a5a5a5a5a5a5n);
  check(await raw(99,param)===0n&&m.read(param+24n,8).join(',')==='0,165,165,165,165,165,165,165'&&
   new DataView(m.read(param+8n,4).buffer).getUint32(0,true)===0x77665544,'Absent preference touches only its BOOL and does not dereference metadata');
  m.writeLoader(metadata,payload);await call('WMTUpdateDisplaySetting',[1n,5n,metadata]);m.writeLoader(metadata,new Uint8Array(28).fill(0x5c));
  check(await call('WMTQueryDisplaySetting',[1n,color,metadata])===1n&&new DataView(m.read(color,4).buffer).getUint32(0,true)===5&&
   m.read(metadata,28).every((v,i)=>v===payload[i]),'Original update/query preserves all 28 bytes of copied HDR preferences');
  word(param,1n);word(param+8n,9n);word(param+16n,0xdeadbeefn);
  check(await raw(100,param)===BigInt(W.NT.ACCESS_VIOLATION),'Unmapped preference input rejects the update');
  check(await call('WMTQueryDisplaySetting',[1n,color,metadata])===1n&&new DataView(m.read(color,4).buffer).getUint32(0,true)===5,
   'Rejected preference update preserves the previous setting');
  word(param+16n,param+8n);const alias=m.read(param,32);
  check(await raw(99,param)===BigInt(W.NT.INVALID_PARAMETER)&&m.read(param,32).every((v,i)=>v===alias[i]),'Aliased preference output fails atomically');
  word(param+16n,metadata);m.protectRange(a,4096,E.READ);
  check(await raw(99,param)===BigInt(W.NT.ACCESS_VIOLATION),'Read-only preference outputs fail');m.protectRange(a,4096,E.READ|E.WRITE);
  await call('WMTUpdateDisplaySetting',[0n,0n,0n]);check(await call('WMTQueryDisplaySetting',[1n,color,metadata])===1n,
   'Resetting non-primary preferences does not clear primary preferences');
  // A second owned service observes session preferences after the first closes.
  const M=require('../PCGameRuntime/WebKitGuestEngine/WindowsMetal.js'),shared=p.metal.iosDisplaySettings,first=p.metal;
  const peer=new M.MetalServices(m,async()=>{throw Error('Unexpected peer GPU work');});peer.enableIOSDisplayQueries(shared);
  first.close();p.metal=peer;
  check(await call('WMTQueryDisplaySetting',[1n,color,metadata])===1n&&m.read(metadata,28).every((v,i)=>v===payload[i]),
   'Shared session preferences survive retirement of an individual service');
  await call('WMTUpdateDisplaySetting',[1n,0n,0n]);m.writeLoader(metadata,new Uint8Array(28).fill(0x5c));
  check(await call('WMTQueryDisplaySetting',[1n,color,metadata])===0n&&m.read(metadata,28).every(v=>v===0x5c),
   'Original null-metadata update disables the setting without touching caller bytes');
  const records=first.calls.filter(c=>c.kind==='ios-display');check(records.length>=14,'Real local display results are recorded independently of GPU transport');
 }finally{p.close();check(!m.usage().mappedBytes,'Display checks release guest backing');}
}
console.log(JSON.stringify({passed:true,checks,originalExportsExecuted:true,iosSingleDisplayContract:true,gpuCommandsSubmitted:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
