'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js');
(async()=>{
 const layout=JSON.parse(fs.readFileSync(process.argv[2]||'Reports/local/webkit-nonclient-metrics-20261016/layout.json'));
 let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);};
 check(layout.size===504&&layout.legacySize===500&&layout.logFontSize===92&&layout.action===41,'Independent Wine C header sizes and selector');
 const read=name=>new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/'+name.replace('.dll','')+'/x86_64-windows/'+name)),
  driver=new W.PortableImage(read('win32u.dll')),userImage=new W.PortableImage(read('user32.dll')).relocated(0x178000000n),
  images=new Map([['win32u.dll',driver],['user32.dll',userImage]]),names=['NtUserSystemParametersInfo','NtUserSystemParametersInfoForDpi'];
 for(const [i,name]of names.entries())check(driver.u32(driver.raw(Number(driver.export(name)-driver.base),8)+4)===[U.IDS.systemParameters,U.IDS.systemParametersForDpi][i],'Original syscall selector '+name);
 for(const wineGate of [false,true])for(const dpi of [1,96,144,192,511]){
  const m=new E.GuestMemory(1024),code=0x71000000n,stack=0x72000000n,at=0x73000000n,teb=0x74000000n;
  for(const image of images.values())image.map(m);
  let bound=0;for(const binding of userImage.imports())if(names.includes(binding.symbol)){
   m.writeLoader(userImage.base+BigInt(binding.iat),W.wordBytes(images.get(binding.library).export(binding.symbol)));bound++;
  }check(bound===2,'Public USER32 wrappers keep original instructions and imports');
  m.map(code,4096,5,new Uint8Array(4096).fill(0xc3));m.map(stack,8192,3);m.map(at,8192,3);m.map(teb,8192,3);m.writeLoader(teb+0x30n,W.wordBytes(teb));
  const shared=new Uint8Array(8192);shared[0x308]=Number(wineGate);shared.set(W.wordBytes(code+0x100n),4096);m.map(0x7ffe0000n,8192,1,shared);
  const user=new U.UserServices(m,{user32Base:userImage.base,dpi}),runner=new W.RegionRunner(m,{returnAddress:code+0xff0n,
   wineGate:wineGate?code+0x100n:null,service:g=>user.call(g),budget:100000,timeoutMs:5000}),
   u32=(address,value)=>m.writeLoader(address,W.wordBytes(BigInt(value)).slice(0,4)),
   error=()=>new DataView(m.read(teb+0x68n,4).buffer).getUint32(0,true),
   reset=(size=504)=>{m.writeLoader(at,new Uint8Array(1024).fill(0xa5));u32(at,size);u32(teb+0x68n,0x33445566);},
   invoke=async(address,args)=>{const registers=Array(16).fill(0n);registers[4]=stack+7992n;
    for(const [i,r]of [1,2,8,9].entries())registers[r]=args[i]??0n;m.writeLoader(registers[4],W.wordBytes(code+0xff0n));
    if(args.length>4)m.writeLoader(registers[4]+40n,W.wordBytes(args[4]));
    m.setState({rip:address,registers,gsBase:teb});const result=await runner.run();
    check(result.returned&&result.hostCalls===1,'Original export crosses the real guest service gate');return Number(result.value&0xffffffffn);};
  for(const publicWrapper of [false,true])for(const forDpi of [false,true])for(const size of [500,504]){
   const actualDpi=forDpi?120:dpi,scale=n=>Math.floor((n*actualDpi+48)/96),
    address=publicWrapper?userImage.export(forDpi?'SystemParametersInfoForDpi':'SystemParametersInfoW'):driver.export(names[Number(forDpi)]);
   reset(size);check(await invoke(address,[41n,BigInt(size),at,0n,120n])===1,'Read-only non-client metrics succeeds');
   const bytes=m.read(at,1024),v=new DataView(bytes.buffer);check(v.getUint32(0,true)===size&&bytes.slice(size).every(x=>x===0xa5),'Header, legacy tail and trailing canary preserved');
   for(const [field,value]of [['border',Math.max(1,scale(1))],['scrollWidth',Math.max(8,scale(16))],['scrollHeight',Math.max(8,scale(16))],
    ['captionWidth',Math.max(8,scale(18))],['captionHeight',Math.max(1,scale(18))],['smallWidth',scale(15)],['smallHeight',Math.max(1,scale(15))],
    ['menuWidth',scale(18)],['menuHeight',Math.max(1,scale(18))]])check(v.getInt32(layout[field],true)===value,'Wine virtual theme geometry: '+field);
   for(const field of ['captionFont','smallFont','menuFont','statusFont','messageFont']){
    const offset=layout[field],font=bytes.slice(offset,offset+layout.logFontSize),fv=new DataView(font.buffer);
    check(fv.getInt32(0,true)===-scale(11)&&fv.getInt32(layout.weight,true)===(field==='captionFont'?700:400),'Font descriptor height/weight, not rasterization');
    check(font[layout.charset]===1&&font[layout.pitch]===0x22,'Default font charset and pitch');
    const face='MS Shell Dlg';for(let i=0;i<face.length;i++)check(fv.getUint16(layout.face+i*2,true)===face.charCodeAt(i),'Independent UTF16 default font face');
    check(font.slice(layout.face+face.length*2).every(x=>x===0),'Font face terminator and unused descriptor tail initialized');
   }
   if(size===504)check(v.getInt32(layout.legacySize,true)===0,'Configured padded border is zero');
   check(error()===0x33445566,'Successful read leaves thread LastError untouched');
  }
  const nt=driver.export(names[0]);
  reset();check(await invoke(nt,[41n,0n,0n,0n])===0&&error()===0x33445566,'Null descriptor returns BOOL FALSE without modifying LastError');
  for(const badSize of [0,499,501,505,0xffffffff]){reset(badSize);check(await invoke(nt,[41n,0n,at,0n])===0&&error()===87&&m.read(at+4n,1020).every(x=>x===0xa5),'Invalid bounded size is rejected without writes');}
  reset();m.protectRange(at+480n,4,1);check(await invoke(nt,[41n,504n,at,0n])===0&&error()===998&&m.read(at+4n,1020).every(x=>x===0xa5),'Permission fault preflights the whole output; no partial font publication');m.protectRange(at+480n,4,3);
  reset();check(await invoke(nt,[41n,0n,0xdead0000n,0n])===0&&error()===998,'Unmapped descriptor is a Win32 access error, never a positive NTSTATUS');
  reset();check(await invoke(nt,[41n,0n,at,3n])===0&&error()===120&&m.read(at+4n,1020).every(x=>x===0xa5),'Registry/broadcast flag path is explicitly unavailable');
  for(const badDpi of [0,512,0xffffffff]){reset();check(await invoke(driver.export(names[1]),[41n,504n,at,0n,BigInt(badDpi)])===0&&error()===87,'Invalid configured DPI is rejected');}
  reset();let unavailable=false;try{await invoke(nt,[42n,504n,at,0n]);}catch(e){unavailable=/Unsupported virtual USER system parameter/.test(String(e));}
  check(unavailable&&m.read(at+4n,1020).every(x=>x===0xa5),'Unsupported settings mutation is not advertised as successful');
  check(user.stats().nonClientMetrics.queries===8&&!user.stats().nonClientMetrics.fontRasterization,'Settings queries never qualify font rendering');
  user.close();check(!user.supports(U.IDS.systemParameters),'Closed service cannot accept more queries');
  for(const mapping of [...m.mappings])m.unmap(mapping.base);check(m.usage().mappedBytes===0,'Guest storage retired');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,originalPublicWrappers:2,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
