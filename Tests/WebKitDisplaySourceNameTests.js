'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js');
(async()=>{
 let checks=0;const check=(v,label)=>{checks++;if(!v)throw Error(label);},
  layout=JSON.parse(fs.readFileSync(process.argv[2]||'Reports/local/webkit-display-source-name-20261016/layout.json'));
 for(const [key,value]of Object.entries({headerBytes:20,sourceBytes:84,nameAt:20,wideBytes:2}))check(layout[key]===value,'Independent pinned-header layout '+key);
 const read=name=>new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/'+name.replace('.dll','')+'/x86_64-windows/'+name)),
  images=new Map(['win32u.dll','user32.dll','ntdll.dll'].map(name=>[name,name==='user32.dll'?new W.PortableImage(read(name)).relocated(0x178000000n):new W.PortableImage(read(name))])),driver=images.get('win32u.dll'),userImage=images.get('user32.dll'),
  ntAddress=driver.export('NtUserDisplayConfigGetDeviceInfo'),raw=driver.raw(Number(ntAddress-driver.base),8);
 check(driver.u32(raw+4)===0x138c&&U.IDS.displayConfigDeviceInfo===0x138c,'Selector matches actual original Win32u export');
 for(const wineGate of [false,true]){
  const m=new E.GuestMemory(1024),code=0x71000000n,stack=0x72000000n,a=0x73000000n,teb=0x74000000n,luid=0x8910111234567890n;
  for(const image of images.values())image.map(m);
  // Bind only the two real imports used by this original USER32 export.
  // No function body, export or return status is replaced by this fixture.
  let bound=0;for(const binding of userImage.imports())if(['NtUserDisplayConfigGetDeviceInfo','RtlNtStatusToDosError'].includes(binding.symbol)){
   m.writeLoader(userImage.base+BigInt(binding.iat),W.wordBytes(images.get(binding.library).export(binding.symbol)));bound++;
  }
  check(bound===2,'Original USER32 wrapper binds both of its actual dependencies');
  m.map(code,4096,5,new Uint8Array(4096).fill(0xc3));m.map(stack,4096,3);m.map(a,8192,3);m.map(teb,8192,3);
  m.writeLoader(teb+0x30n,W.wordBytes(teb));
  const shared=new Uint8Array(8192);shared[0x308]=Number(wineGate);shared.set(W.wordBytes(code+0x100n),4096);m.map(0x7ffe0000n,8192,1,shared);
  const user=new U.UserServices(m,{user32Base:userImage.base}),runner=new W.RegionRunner(m,{returnAddress:code+0xff0n,
   wineGate:wineGate?code+0x100n:null,service:g=>user.call(g),budget:100000,timeoutMs:5000}),packet=a+128n,adapter=a+1024n,
   call=async(address,args)=>{const registers=Array(16).fill(0n);registers[4]=stack+3992n;
    for(const [i,r]of [1,2,8,9].entries())registers[r]=args[i]??0n;m.writeLoader(registers[4],W.wordBytes(code+0xff0n));
    m.setState({rip:address,registers,gsBase:teb});const result=await runner.run();check(result.returned&&result.hostCalls===1,'Original function crosses one USER NT service');return Number(result.value&0xffffffffn);},
   query=(address=packet,publicAPI=false)=>call(publicAPI?userImage.export('DisplayConfigGetDeviceInfo'):ntAddress,[address]),
   reset=(type=1,size=84,id=0,identity=luid)=>{const bytes=new Uint8Array(128).fill(0xa5),v=new DataView(bytes.buffer);
    v.setUint32(0,type,true);v.setUint32(4,size,true);v.setBigUint64(8,identity,true);v.setUint32(16,id,true);m.writeLoader(packet,bytes);return bytes;},
   same=bytes=>m.read(packet,128).every((v,i)=>v===bytes[i]);
  reset();check(await query()===0xc0000001,'Absent adapter identity cannot fabricate a source');
  m.writeLoader(adapter,[...W.wordBytes(luid),0,0,0,0]);check(await call(driver.export('NtGdiDdDDIOpenAdapterFromLuid'),[adapter])===0,'Open actual source LUID');
  const adapterHandle=new DataView(m.read(adapter+8n,4).buffer).getUint32(0,true);
  for(const publicAPI of [false,true])for(const size of [84,128,0xffffffff]){
   const before=reset(1,size);check(await query(packet,publicAPI)===0,'Original NT/Win32 source-name query succeeds');const got=m.read(packet,128),v=new DataView(got.buffer),text='\\\\.\\DISPLAY1\0';
   for(let i=0;i<text.length;i++)check(v.getUint16(20+i*2,true)===text.charCodeAt(i),'Exact canonical UTF-16 source name and terminator');
   check(got.slice(0,20).every((v,i)=>v===before[i])&&got.slice(20+text.length*2).every(v=>v===0xa5),'Header and unused name/packet tails remain untouched');
  }
  for(const [size,status]of [[0,0xc0000001],[19,0xc0000001],[20,0xc000000d],[83,0xc000000d]]){
   const before=reset(1,size);check(await query()===status&&same(before),'Short packet returns exact NTSTATUS without mutation');
  }
  for(const type of [0,2,3,4,5,9,0xffffffff]){const before=reset(type);check(await query()===0xc000000d&&same(before),'Unsupported packet type is explicit and atomic');}
  for(const [id,identity]of [[1,luid],[0,0n],[0,luid+1n]]){const before=reset(1,84,id,identity);check(await query()===0xc0000001&&same(before),'Source belongs to the opened adapter and source ID');}
  for(const [address,status]of [[0n,0xc0000001],[0xdeadbeefn,0xc0000005],[0xfffffffffffffff8n,0xc0000005]]){
   const before=reset();check(await query(address)===status&&same(before),'Invalid/wrapping packet publishes no output');
  }
  const tiny=a+16384n;m.map(tiny,8,E.READ,[1,0,0,0,19,0,0,0]);
  check(await query(tiny)===0xc0000001,'Declared short header is rejected without reading fields past its prefix');
  m.writeLoader(tiny+4n,[20,0,0,0]);check(await query(tiny)===0xc000000d,'Declared short source packet requires no LUID read');
  m.writeLoader(tiny,[2,0,0,0,84,0,0,0]);check(await query(tiny)===0xc000000d,'Unsupported packet does not read another structure layout');
  reset();m.protectRange(packet+24n,2,E.READ);const before=m.read(packet,128);
  check(await query()===0xc0000005&&same(before),'Partial read-only output is rejected before any character is written');m.protectRange(packet+24n,2,3);
  reset();m.protectRange(packet,20,E.READ);check(await query()===0,'Read-only input header is never overwritten');m.protectRange(packet,20,3);
  reset();check(await query(packet,true)===0,'Original public wrapper returns Win32 success');
  reset(1,83);check(await query(packet,true)===87,'Original RtlNtStatusToDosError converts INVALID_PARAMETER');
  reset(1,84,1);check(await query(packet,true)===31,'Original RtlNtStatusToDosError converts UNSUCCESSFUL');
  reset();m.protectRange(packet+20n,2,E.READ);check(await query(packet,true)===998,'Original public wrapper converts ACCESS_VIOLATION');m.protectRange(packet+20n,2,3);
  m.writeLoader(adapter,W.wordBytes(BigInt(adapterHandle)));check(await call(driver.export('NtGdiDdDDICloseAdapter'),[adapter])===0,'Close adapter handle');
  reset();check(await query()===0,'Source identity survives adapter-handle closure');check(user.stats().displayTopology.sourceNameQueries===9,'Only actual successful source-name publications are counted');
  user.close();check(!user.supports(U.IDS.displayConfigDeviceInfo)&&user.stats().displayTopology.adapterLuid===null,'Closed provider retires source ownership');
  for(const mapping of [...m.mappings])m.unmap(mapping.base);check(m.usage().mappedBytes===0,'All fixture mappings retire');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,originalUser32Wrapper:true,virtualSourceNameOnly:true,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
