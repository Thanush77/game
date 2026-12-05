'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js');
(async()=>{
 let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},reference=JSON.parse(fs.readFileSync(process.argv[2]||'Reports/local/webkit-window-rect-20261017/reference.json')),
  read=n=>new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/'+n.replace('.dll','')+'/x86_64-windows/'+n)),
  driver=new W.PortableImage(read('win32u.dll')),client=new W.PortableImage(read('user32.dll')).relocated(0x178000000n);
 check(reference.cases.length===512,'Complete independent original-C style/edge/menu/DPI matrix');
 for(const wineGate of [false,true]){
  const m=new E.GuestMemory(1024),code=0x71000000n,stack=0x72000000n,at=0x73000000n,params=at+512n,teb=0x74000000n;
  driver.map(m);client.map(m);
  for(const b of client.imports())if(['NtUserCallTwoParam','NtUserGetSystemDpiForProcess','NtUserGetProcessDpiAwarenessContext'].includes(b.symbol))m.writeLoader(client.base+BigInt(b.iat),W.wordBytes(driver.export(b.symbol)));
  // Model initialized Wine logging policy in mutable data. Public wrappers'
  // TRACE paths otherwise use deliberately unbound logging-only imports.
  // Original executable instructions and API paths are never replaced.
  const raw=client.bytes,cv=new DataView(raw.buffer,raw.byteOffset,raw.byteLength),pe=cv.getUint32(60,true),
   symbols=cv.getUint32(pe+12,true),count=cv.getUint32(pe+16,true),strings=symbols+count*18;
  for(let i=0;i<count;){const at=symbols+i*18,start=cv.getUint32(at,true)===0?strings+cv.getUint32(at+4,true):at;
   let end=start;while(end<raw.length&&raw[end]&&(start!==at||end<at+8))end++;
   const name=new TextDecoder().decode(raw.slice(start,end)),section=cv.getInt16(at+12,true);
   if(name.startsWith('__wine_dbch_')&&section>0)m.writeLoader(client.base+BigInt(client.sections[section-1].rva+cv.getUint32(at+8,true)),[0]);
   i+=1+raw[at+17];
  }
  m.map(code,4096,5,new Uint8Array(4096).fill(0xc3));m.map(stack,4096,3);m.map(at,4096,3);m.map(teb,8192,3);m.writeLoader(teb+0x30n,W.wordBytes(teb));
  const shared=new Uint8Array(8192);shared[0x308]=Number(wineGate);shared.set(W.wordBytes(code+0x100n),4096);m.map(0x7ffe0000n,8192,1,shared);
  const user=new U.UserServices(m,{user32Base:client.base,dpi:96}),runner=new W.RegionRunner(m,{returnAddress:code+0xff0n,
   wineGate:wineGate?code+0x100n:null,service:g=>user.call(g),budget:100000,timeoutMs:5000}),
   reset=(r={style:0,exStyle:0,menu:0,dpi:96})=>{const b=new Uint8Array(1024).fill(0xa5),v=new DataView(b.buffer);
    [-20,7,640,480].forEach((n,i)=>v.setInt32(i*4,n,true));[r.style,r.exStyle,r.menu,r.dpi].forEach((n,i)=>v.setUint32(512+i*4,n,true));m.writeLoader(at,b);m.writeLoader(teb+0x68n,W.wordBytes(0x33445566n).slice(0,4));},
   error=()=>new DataView(m.read(teb+0x68n,4).buffer).getUint32(0,true),
   invoke=async(address,args)=>{const registers=Array(16).fill(0n);registers[4]=stack+3992n;
    for(const [i,r]of [1,2,8,9].entries())registers[r]=args[i]??0n;m.writeLoader(registers[4],W.wordBytes(code+0xff0n));
    if(args.length>4)m.writeLoader(registers[4]+40n,W.wordBytes(args[4]));m.setState({rip:address,registers,gsBase:teb});
    const result=await runner.run();check(result.returned&&result.hostCalls>=1,'Original Wine export executes through the real service gate');return result.value;},
   adjust=()=>invoke(driver.export('NtUserCallTwoParam'),[at,params,7n]),
   rect=()=>{const v=new DataView(m.read(at,16).buffer);return [0,4,8,12].map(i=>v.getInt32(i,true));};
  for(const r of reference.cases){
   reset(r);check(await adjust()===1n&&rect().every((n,i)=>n===r.rect[i]),'All outer-window bounds match original defwnd.c');
   check(m.read(at+16n,496).every(x=>x===0xa5)&&error()===0x33445566,'Only RECT writes; ordinary success preserves LastError');
   check(new DataView(m.read(params,16).buffer).getUint32(0,true)===r.style,'Input parameter record remains unchanged');
  }
  for(const r of reference.cases.filter((_,i)=>i%16===0)){
   reset(r);check(await invoke(client.export('AdjustWindowRectExForDpi'),[at,BigInt(r.style),BigInt(r.menu),BigInt(r.exStyle),BigInt(r.dpi)])===1n&&rect().every((n,i)=>n===r.rect[i]),'Original public ForDpi wrapper marshals the real descriptor');
  }
  for(const name of ['AdjustWindowRect','AdjustWindowRectEx']){
   const r=reference.cases.find(r=>r.style===0xcf0000&&r.exStyle===0&&r.dpi===96&&r.menu===0);reset(r);
   check(await invoke(client.export(name),[at,BigInt(r.style),0n,0n])===1n&&rect().every((n,i)=>n===r.rect[i]),'Original public '+name+' uses configured system DPI');
  }
  reset();m.protectRange(at+8n,4,1);check(await adjust()===0n&&error()===998&&rect().join(',')==='-20,7,640,480','Denied rectangle preflights all output bytes');m.protectRange(at+8n,4,3);
  reset();m.protectRange(params+12n,4,0);check(await adjust()===0n&&error()===998&&rect().join(',')==='-20,7,640,480','Unreadable parameter record cannot publish partial bounds');m.protectRange(params+12n,4,3);
  for(const dpi of [0,512,0xffffffff]){reset({style:0xcf0000,exStyle:0,menu:0,dpi});check(await adjust()===0n&&error()===87&&rect().join(',')==='-20,7,640,480','Unsupported bounded DPI is rejected without geometry mutation');}
  reset();check(await invoke(driver.export('NtUserCallTwoParam'),[0n,params,7n])===0n&&error()===998,'Null RECT is not a successful geometry query');
  user.close();for(const mapping of [...m.mappings])m.unmap(mapping.base);check(!m.usage().mappedBytes,'Guest fixture storage cleaned');
 }
 console.log(JSON.stringify({passed:true,checks,originalCReference:true,originalUserWrappers:3,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
