'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js');
(async()=>{
 let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},
  layout=JSON.parse(fs.readFileSync(process.argv[2]||'Reports/local/webkit-display-mode-20261016/layout.json')),
  expected={size:220,publicBytes:188,spec:64,driver:66,declaredSize:68,extra:70,fields:72,position:76,orientation:84,fixedOutput:88,bits:168,width:172,height:176,flags:180,frequency:184,fieldMask:0x7c00a0};
 for(const [key,value]of Object.entries(expected))check(layout[key]===value,'Independent original-header DEVMODE '+key);
 const read=name=>new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/'+name.replace('.dll','')+'/x86_64-windows/'+name)),
  driver=new W.PortableImage(read('win32u.dll')),userImage=new W.PortableImage(read('user32.dll')).relocated(0x178000000n),ntdll=new W.PortableImage(read('ntdll.dll')),
  images=new Map([['win32u.dll',driver],['user32.dll',userImage],['ntdll.dll',ntdll]]),nt=driver.export('NtUserEnumDisplaySettings');
 check(driver.u32(driver.raw(Number(nt-driver.base),8)+4)===U.IDS.enumDisplaySettings,'Actual original selector 13c1');
 for(const wineGate of [false,true]){
  const m=new E.GuestMemory(1024),code=0x71000000n,stack=0x72000000n,a=0x73000000n,teb=0x74000000n,
   width=wineGate?1920:1280,height=wineGate?1080:720,output=a,descriptor=a+512n,string=a+640n;
  for(const image of images.values())image.map(m);
  let bound=0;for(const binding of userImage.imports())if(['NtUserEnumDisplaySettings','RtlInitUnicodeString'].includes(binding.symbol)){
   m.writeLoader(userImage.base+BigInt(binding.iat),W.wordBytes(images.get(binding.library).export(binding.symbol)));bound++;
  }check(bound===2,'Original USER32 imports are bound to original code');
  m.map(code,4096,5,new Uint8Array(4096).fill(0xc3));m.map(stack,4096,3);m.map(a,8192,3);m.map(teb,8192,3);m.writeLoader(teb+0x30n,W.wordBytes(teb));
  const shared=new Uint8Array(8192);shared[0x308]=Number(wineGate);shared.set(W.wordBytes(code+0x100n),4096);m.map(0x7ffe0000n,8192,1,shared);
  const user=new U.UserServices(m,{user32Base:userImage.base,width,height}),runner=new W.RegionRunner(m,{returnAddress:code+0xff0n,
   wineGate:wineGate?code+0x100n:null,service:g=>user.call(g),budget:100000,timeoutMs:5000}),
   error=()=>new DataView(m.read(teb+0x68n,4).buffer).getUint32(0,true),
   reset=()=>{m.writeLoader(output,new Uint8Array(256).fill(0xa5));m.writeLoader(teb+0x68n,W.wordBytes(0x33445566n).slice(0,4));},
   name=value=>{const bytes=new Uint8Array((value.length+1)*2),v=new DataView(bytes.buffer);for(let i=0;i<value.length;i++)v.setUint16(i*2,value.charCodeAt(i),true);
    m.writeLoader(string,bytes);const header=new Uint8Array(16),h=new DataView(header.buffer);h.setUint16(0,value.length*2,true);h.setUint16(2,bytes.length,true);h.setBigUint64(8,string,true);m.writeLoader(descriptor,header);},
   call=async(address,args)=>{const regs=Array(16).fill(0n);regs[4]=stack+3992n;for(const [i,r]of [1,2,8,9].entries())regs[r]=args[i]??0n;
    m.writeLoader(regs[4],W.wordBytes(code+0xff0n));m.setState({rip:address,registers:regs,gsBase:teb});const result=await runner.run();
    check(result.returned&&result.hostCalls===1,'Original NT/public wrapper crosses one service');return Number(result.value&0xffffffffn);},
   query=(index=0xffffffffn,flags=0n,source=descriptor,dst=output)=>call(nt,[source,index,dst,flags]),
   verify=()=>{const bytes=m.read(output,256),v=new DataView(bytes.buffer),text='Wine Display Driver\0';
    for(let i=0;i<text.length;i++)check(v.getUint16(i*2,true)===text.charCodeAt(i),'Original virtual driver name and UTF16 terminator');
    check(v.getUint16(layout.spec,true)===0x401&&v.getUint16(layout.driver,true)===0x401&&v.getUint16(layout.declaredSize,true)===188&&v.getUint16(layout.extra,true)===0,'Exact original public DEVMODE header');
    check(v.getUint32(layout.fields,true)===layout.fieldMask&&v.getBigUint64(layout.position,true)===0n&&v.getUint32(layout.orientation,true)===0&&v.getUint32(layout.fixedOutput,true)===0,'Virtual mode has origin zero and unrotated orientation');
    check(v.getUint32(layout.bits,true)===32&&v.getUint32(layout.width,true)===width&&v.getUint32(layout.height,true)===height&&v.getUint32(layout.flags,true)===0&&v.getUint32(layout.frequency,true)===60,'Configured dimensions, depth and nominal timing match topology');
    check(bytes.slice(text.length*2,64).every(x=>x===0xa5)&&bytes.slice(188).every(x=>x===0xa5),'Unused name bytes and post-public DEVMODE tail remain untouched');
    check(error()===0x33445566,'Successful enumeration preserves LastError');};
  for(const source of ['\\\\.\\DISPLAY1','\\\\.\\display1','\\\\.\\DISPLAY01','']){
   name(source);reset();check(await query()===1,'Canonical/case/leading-zero/default source resolves');verify();
  }
  name('\\\\.\\DISPLAY1');
  for(const index of [0n,0xffffffffn,0xffffffffffffffffn])for(const flags of [0n,2n,4n,6n,0xfeed00000006n]){
   reset();check(await query(index,flags)===1,'Current/first virtual mode supports original raw/rotated flag filtering');verify();
  }
  for(const publicName of ['EnumDisplaySettingsW','EnumDisplaySettingsExW']){
   reset();check(await call(userImage.export(publicName),[string,0xffffffffn,output,6n])===1,'Original public '+publicName+' obtains the real virtual mode');verify();
  }
  reset();check(await query(0xffffffffn,0n,0n)===1,'Null NT source chooses primary');verify();
  reset();check(await call(userImage.export('EnumDisplaySettingsExW'),[0n,0xffffffffn,output,0n])===1,'Original RtlInitUnicodeString handles null public source');verify();
  for(const index of [1n,99n,0xfffffffen,0xfffffffdn]){
   reset();check(await query(index)===0,'Exhausted or unavailable registry/physical mode returns BOOL false');const v=new DataView(m.read(output,256).buffer);
   check(v.getUint16(68,true)===188&&m.read(output+72n,184).every(x=>x===0xa5),'Original failed enumeration publishes only its driver header');
   check(error()===(index===0xfffffffen||index===0xfffffffdn?0x33445566:18),'Exhaustion and absent persisted mode have distinct LastError behavior');
  }
  for(const source of ['\\\\.\\DISPLAY2','DISPLAY1','\\\\.\\DISPLAY1junk']){
   name(source);reset();check(await query()===0&&m.read(output,256).every(x=>x===0xa5)&&error()===0x33445566,'Unknown source cannot fabricate a mode or alter LastError/output');
  }
  name('\\\\.\\DISPLAY1');reset();m.protectRange(output+100n,2,E.READ);
  check(await query()===0&&error()===998&&m.read(output,256).every(x=>x===0xa5),'Read-only mode output fails atomically as BOOL, never NTSTATUS');m.protectRange(output+100n,2,3);
  reset();m.protectRange(output+40n,24,E.READ);check(await query()===1,'Read-only unused driver-name tail is not touched');m.protectRange(output+40n,24,3);
  reset();check(await query(0xffffffffn,0n,descriptor,descriptor)===0&&error()===87,'Descriptor/output alias fails before publication');
  reset();check(await query(0xffffffffn,0n,0xdeadbeefn)===0&&error()===998&&m.read(output,256).every(x=>x===0xa5),'Invalid input pointer is a Win32 failure without output');
  reset();check(await query(0xffffffffn,0n,descriptor,0xfffffffffffffff0n)===0&&error()===998,'Wrapping output is rejected');
  reset();check(await query(0xffffffffn,0n,descriptor,0n)===0&&error()===998,'Null mode output is a BOOL access failure');
  reset();m.protectRange(teb+0x68n,4,E.READ);let denied=false;
  try{await query(1n);}catch(_){denied=true;}
  check(denied&&m.read(output,256).every(x=>x===0xa5),'Unwritable LastError cannot publish a partial failed-mode header');m.protectRange(teb+0x68n,4,3);
  m.writeLoader(descriptor,[3,0]);reset();check(await query()===0&&error()===87,'Odd Unicode length is rejected');name('\\\\.\\DISPLAY1');
  check(user.stats().displayTopology.modeQueries>=23&&user.stats().displayTopology.measuredFrameRate===false,'Mode-query counts never claim frame rate');
  user.close();check(!user.supports(U.IDS.enumDisplaySettings),'Closed provider retires the service');for(const map of [...m.mappings])m.unmap(map.base);check(!m.usage().mappedBytes,'All mappings retire');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,originalPublicWrappers:2,configuredModes:1,measuredFrameRate:false,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
