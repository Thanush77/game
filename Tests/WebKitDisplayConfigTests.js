'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js');
(async()=>{let checks=0;const check=(v,label)=>{checks++;if(!v)throw Error(label);},dll='ThirdParty/build/wine-interpreter-x64/dlls/win32u/x86_64-windows/win32u.dll',
 image=new W.PortableImage(new Uint8Array(fs.readFileSync(dll))),code=0x71000000n,stack=0x72000000n,shared=0x7ffe0000n,a=0x73000000n,
 names=new Map([[U.IDS.displayConfigSizes,'NtUserGetDisplayConfigBufferSizes'],[U.IDS.queryDisplayConfig,'NtUserQueryDisplayConfig'],
  [U.IDS.openAdapterFromLuid,'NtGdiDdDDIOpenAdapterFromLuid'],[U.IDS.closeAdapter,'NtGdiDdDDICloseAdapter']]);
const layout=JSON.parse(fs.readFileSync(process.argv[2]||'Reports/local/webkit-display-config-20261016/layout.json'));
for(const [key,value]of Object.entries({pathBytes:72,modeBytes:64,targetAt:20,flagsAt:68,signalBytes:48,modeUnionAt:16}))
 check(layout[key]===value,'Pinned Windows headers independently confirm '+key);
for(const wineGate of [false,true])for(const [width,height] of [[1280,720],[1920,1080]]){
 const m=new E.GuestMemory(256);image.map(m);m.map(code,4096,E.READ|E.EXEC,[0x0f,5,0xc3]);m.map(stack,4096,E.READ|E.WRITE);m.map(a,8192,E.READ|E.WRITE);
 const user=new U.UserServices(m,{user32Base:code,width,height,dpi:144}),bytes=new Uint8Array(8192);bytes[0x308]=wineGate?1:0;bytes.set(W.wordBytes(code+0x100n),0x1000);m.map(shared,8192,E.READ,bytes);
 const end=code+0xff0n,runner=new W.RegionRunner(m,{returnAddress:end,wineGate:wineGate?code+0x100n:null,service:g=>user.call(g),budget:1000,timeoutMs:5000}),
  call=async(n,args)=>{const regs=Array(16).fill(0n),rsp=stack+3992n;regs[4]=rsp;
   for(const [i,r]of [1,2,8,9].entries())regs[r]=args[i]??0n;
   const frame=new Uint8Array(64);frame.set(W.wordBytes(end));for(let i=4;i<args.length;i++)frame.set(W.wordBytes(args[i]),40+(i-4)*8);
   m.writeLoader(rsp,frame);m.setState({rip:image.export(names.get(n)),registers:regs});const r=await runner.run();
   check(r.returned&&r.hostCalls===1,'Original Win32u wrapper crosses exactly one NT boundary');return Number(r.value&0xffffffffn);},
  read=(at,n=4)=>new DataView(m.read(at,n).buffer),put32=(at,v)=>{const b=new Uint8Array(4);new DataView(b.buffer).setUint32(0,v,true);m.writeLoader(at,b);},
  pc=a,mc=a+8n,paths=a+128n,modes=a+512n,adapter=a+2048n,luid=0x8910111234567890n,
  reset=(p=4,q=6)=>{m.writeLoader(a,new Uint8Array(3072).fill(0xa5));put32(pc,p);put32(mc,q);},
  sizes=(flags=2n,x=pc,y=mc)=>call(U.IDS.displayConfigSizes,[flags,x,y]),
  query=(flags=2n,x=pc,p=paths,y=mc,q=modes,t=0n)=>call(U.IDS.queryDisplayConfig,[flags,x,p,y,q,t]);
 reset();check(await sizes()===0&&read(pc).getUint32(0,true)===1&&read(mc).getUint32(0,true)===2,'Sizes negotiate one owned virtual path and two modes');
 reset();check(await query()===31&&m.read(paths,72).every(v=>v===0xa5),'Unidentified adapter cannot publish invented topology');
 m.writeLoader(adapter,[...W.wordBytes(luid),0,0,0,0]);check(await call(U.IDS.openAdapterFromLuid,[adapter])===0,'Open real guest adapter identity');const h=read(adapter+8n).getUint32(0,true);
 check(user.stats().displayTopology.adapterLuid===luid.toString(16),'Topology adopts the LUID actually opened by DXGI');
 for(const flags of [1n,2n,17n,18n,0xfeed00000002n]){
  reset();check(await query(flags)===0,'Original query fills configured topology');const pv=read(paths,72),mv=read(modes,192),virtual=!!(flags&16n),count=virtual?3:2;
  check(read(pc).getUint32(0,true)===1&&read(mc).getUint32(0,true)===count,'Returned counts match the exact structures written');
  check(pv.getBigUint64(0,true)===luid&&pv.getBigUint64(20,true)===luid&&pv.getUint32(8,true)===0&&pv.getUint32(28,true)===0,'Path endpoints use the same owned LUID and source/target IDs');
  check(pv.getUint32(12,true)===(virtual?0xffff:0)&&pv.getUint32(32,true)===(virtual?0x10002:1)&&pv.getUint32(68,true)===(virtual?9:1),'Source, target and desktop indexes point into this exact mode array');
  check(pv.getInt32(36,true)===-1&&pv.getUint32(40,true)===1&&pv.getUint32(44,true)===1&&pv.getUint32(60,true)===1,'Virtual output has unspecified connection technology, identity rotation/scaling and available target');
  check(pv.getUint32(48,true)===60&&pv.getUint32(52,true)===1&&pv.getUint32(56,true)===1,'Nominal virtual mode is 60 Hz progressive metadata');
  for(let i=0;i<count;i++)check(mv.getUint32(i*64,true)===i+1&&mv.getBigUint64(i*64+8,true)===luid,'Mode header identifies the owned adapter and union');
  check(mv.getUint32(16,true)===width&&mv.getUint32(20,true)===height&&mv.getUint32(24,true)===4&&mv.getBigUint64(28,true)===0n,'Source mode preserves actual desktop dimensions, 32 bpp and origin');
  check(mv.getBigUint64(80,true)===BigInt(width*height*60)&&mv.getUint32(88,true)===width*60&&mv.getUint32(96,true)===60,'Target timing follows the configured virtual mode');
  check(mv.getUint32(104,true)===width&&mv.getUint32(108,true)===height&&mv.getUint32(112,true)===width&&mv.getUint32(116,true)===height&&mv.getUint32(120,true)===255,'Target active/total dimensions describe the same virtual display');
  if(virtual)check(mv.getUint32(144,true)===width&&mv.getUint32(148,true)===height&&mv.getUint32(160,true)===width&&mv.getUint32(164,true)===height&&mv.getUint32(176,true)===width&&mv.getUint32(180,true)===height,'Virtual desktop image has matching source size, region and clip');
  check(m.read(paths+72n,16).every(v=>v===0xa5)&&m.read(modes+BigInt(count*64),16).every(v=>v===0xa5),'Oversized capacity does not permit writing array tails');
 }
 reset();check(await sizes(18n)===0&&read(mc).getUint32(0,true)===3,'Virtual-aware size includes the desktop-image mode');
 for(const flags of [0n,3n,5n,0x22n,0x42n]){reset();const before=m.read(a,3072);check(await query(flags)===87&&m.read(a,3072).every((v,i)=>v===before[i]),'Unsupported retrieve/feature flags preserve every output');}
 reset();check(await query(4n,pc,paths,mc,modes,a+64n)===50,'Persistent database mode remains explicitly unsupported');
 for(const [np,nm,status]of [[0,2,87],[1,0,87],[1,1,122],[1,2,0]]){reset(np,nm);const before=m.read(a,3072);check(await query()===status,'Zero/short/exact capacity status');if(status)check(m.read(a,3072).every((v,i)=>v===before[i]),'Capacity failure is atomic');}
 for(const args of [[2n,0n,paths,mc,modes,0n],[2n,pc,0n,mc,modes,0n],[2n,pc,paths,mc,0n,0n],[2n,pc,paths,mc,modes,a+64n],
  [2n,pc,paths,pc,modes,0n],[2n,pc,pc,mc,modes,0n],[2n,pc,paths,mc,paths+8n,0n]]){
  reset();const before=m.read(a,3072);check(await call(U.IDS.queryDisplayConfig,args)===87&&m.read(a,3072).every((v,i)=>v===before[i]),'Null/aliased output or inappropriate topology pointer is rejected atomically');
 }
 for(const bad of [0xdeadbeefn,0xfffffffffffffff0n]){reset();const before=m.read(a,3072);check(await query(2n,pc,paths,mc,bad)===998&&m.read(a,3072).every((v,i)=>v===before[i]),'Inaccessible mode output causes no partial path/count writes');}
 reset();m.protectRange(modes,128,E.READ);const before=m.read(a,3072);check(await query()===998&&m.read(a,3072).every((v,i)=>v===before[i]),'Read-only output failure publishes nothing');m.protectRange(modes,128,E.READ|E.WRITE);
 reset();check(await sizes(2n,pc,pc)===87,'Overlapping size outputs fail');
 m.writeLoader(adapter,W.wordBytes(BigInt(h)));check(await call(U.IDS.closeAdapter,[adapter])===0,'Adapter handle closes normally');reset();check(await query()===0,'Closing an adapter handle preserves the session display identity');
 const stats=user.stats();check(stats.displayTopology.queries===7&&stats.displayTopology.measuredFrameRate===false,'Metadata query count is independent of a frame-rate claim');
 user.close();check(user.stats().displayTopology.adapterLuid===null,'Closing USER retires its adapter identity');
 for(const mapping of [...m.mappings])m.unmap(mapping.base);check(!m.usage().mappedBytes,'Display-config fixture retires all mappings');
}
console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,virtualDisplayTopology:true,measuredFrameRate:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
