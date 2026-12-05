'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js');
(async()=>{
 let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);};
 const read=name=>new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/'+name.replace('.dll','')+'/x86_64-windows/'+name)),
  driver=new W.PortableImage(read('win32u.dll')),userImage=new W.PortableImage(read('user32.dll')).relocated(0x178000000n),ntdll=new W.PortableImage(read('ntdll.dll')),
  images=new Map([['win32u.dll',driver],['user32.dll',userImage],['ntdll.dll',ntdll]]),nt=driver.export('NtUserCallTwoParam');
 check(driver.u32(driver.raw(Number(nt-driver.base),8)+4)===U.IDS.callTwoParam,'Actual original selector 133e');
 for(const wineGate of [false,true]){
  const m=new E.GuestMemory(1024),code=0x71000000n,stack=0x72000000n,a=0x73000000n,teb=0x74000000n,
   width=wineGate?1920:1280,height=wineGate?1080:720,output=a,descriptor=a+512n,string=a+640n;
  for(const image of images.values())image.map(m);
  let bound=0;for(const binding of userImage.imports())if(['NtUserCallTwoParam'].includes(binding.symbol)){
   m.writeLoader(userImage.base+BigInt(binding.iat),W.wordBytes(images.get(binding.library).export(binding.symbol)));bound++;
  }check(bound===1,'Original USER32 imports are bound to original code');
  m.map(code,4096,5,new Uint8Array(4096).fill(0xc3));m.map(stack,4096,3);m.map(a,8192,3);m.map(teb,8192,3);m.writeLoader(teb+0x30n,W.wordBytes(teb));
  const shared=new Uint8Array(8192);shared[0x308]=Number(wineGate);shared.set(W.wordBytes(code+0x100n),4096);m.map(0x7ffe0000n,8192,1,shared);
  const user=new U.UserServices(m,{user32Base:userImage.base,width,height}),runner=new W.RegionRunner(m,{returnAddress:code+0xff0n,
   wineGate:wineGate?code+0x100n:null,service:g=>user.call(g),budget:100000,timeoutMs:5000}),

   error=()=>new DataView(m.read(teb+0x68n,4).buffer).getUint32(0,true),
   reset=()=>{m.writeLoader(output,new Uint8Array(256).fill(0xa5));m.writeLoader(teb+0x68n,W.wordBytes(0x33445566n).slice(0,4));},
   rect=values=>{const bytes=new Uint8Array(16),v=new DataView(bytes.buffer);values.forEach((n,i)=>v.setInt32(i*4,n,true));m.writeLoader(descriptor,bytes);},
   invoke=async(address,args)=>{const regs=Array(16).fill(0n);regs[4]=stack+3992n;for(const [i,r]of [1,2,8,9].entries())regs[r]=args[i]??0n;
    m.writeLoader(regs[4],W.wordBytes(code+0xff0n));m.setState({rip:address,registers:regs,gsBase:teb});const result=await runner.run();
    check(result.returned&&result.hostCalls===1,'Original NT/public wrapper crosses one service');return Number(result.value&0xffffffffn);},
   select=flags=>invoke(nt,[descriptor,BigInt(flags),4n]),
   info=(handle,size=104)=>{m.writeLoader(output,W.wordBytes(BigInt(size)).slice(0,4));return invoke(nt,[BigInt(handle),output,2n]);};
  const cases=[[[0,0,width,height],true],[[width-1,height-1,width+10,height+10],true],[[width,0,width+10,20],false],
   [[-20,0,0,20],false],[[-10,-10,1,1],true],[[0,0,0,0],true],[[10,10,-1,100],true],[[width,height,width,height],false],
   [[-2147483648,-2147483648,-2147483648,-2147483648],false],[[2147483647,2147483647,2147483647,2147483647],false]];
  let owned;
  for(const [values,intersects]of cases)for(const flags of [0,1,2,3,8,0xffffffff]){
   reset();rect(values);const handle=await select(flags),expected=intersects||!!(flags&3);
   check(expected?handle>0:handle===0,'Independent rectangle intersection and primary/nearest policy');
   if(handle){if(owned===undefined)owned=handle;check(handle===owned,'One stable owned virtual monitor');}
   check(error()===0x33445566,'Monitor selection preserves LastError');
  }
  reset();rect([0,0,width,height]);check(await invoke(userImage.export('MonitorFromRect'),[descriptor,2n])===owned,'Original public MonitorFromRect returns the actual selected handle');
  reset();check(await invoke(userImage.export('MonitorFromPoint'),[5n|(7n<<32n),0n])===owned,'Original public MonitorFromPoint uses its original stack rectangle');
  for(const size of [40,104])for(const publicWrapper of [false,true]){
   reset();m.writeLoader(output,W.wordBytes(BigInt(size)).slice(0,4));
   check((publicWrapper?await invoke(userImage.export('GetMonitorInfoW'),[BigInt(owned),output]):await info(owned,size))===1,'Original monitor-info path succeeds only for its own monitor');
   const bytes=m.read(output,256),v=new DataView(bytes.buffer);check(v.getUint32(0,true)===size,'Caller header is preserved');
   for(const at of [4,20])check(v.getInt32(at,true)===0&&v.getInt32(at+4,true)===0&&v.getInt32(at+8,true)===width&&v.getInt32(at+12,true)===height,'Monitor and work rectangles agree with virtual display');
   check(v.getUint32(36,true)===1&&error()===0x33445566,'Primary flag and preserved LastError');
   const text='\\\\.\\DISPLAY1\0';if(size===104){for(let i=0;i<text.length;i++)check(v.getUint16(40+i*2,true)===text.charCodeAt(i),'Canonical source UTF16 name and terminator');}
   const written=size===40?40:40+text.length*2;check(bytes.slice(written).every(x=>x===0xa5),'Unused name and buffer tail are untouched');
  }
  reset();check(await info(owned,39)===0&&error()===0x33445566&&m.read(output+4n,252).every(x=>x===0xa5),'Invalid size returns FALSE without altering fields or LastError');
  reset();check(await info(owned+1)===0&&error()===1461&&m.read(output+4n,252).every(x=>x===0xa5),'Foreign monitor reports original Win32 error1461');
  reset();m.writeLoader(output,W.wordBytes(104n).slice(0,4));m.protectRange(output+50n,2,1);let fault=false;
  try{await info(owned);}catch(_){fault=true;}
  check(fault&&m.read(output+4n,252).every(x=>x===0xa5),'Denied name write preflights all fields; no partial monitor publication');m.protectRange(output+50n,2,3);
  reset();rect([0,0,10,10]);m.protectRange(descriptor+8n,4,0);fault=false;
  try{await select(2);}catch(_){fault=true;}
  check(fault&&error()===0x33445566,'Unreadable rectangle is an explicit access fault, never a synthetic successful handle');m.protectRange(descriptor+8n,4,3);
  reset();fault=false;try{await invoke(nt,[0n,0n,99n]);}catch(e){fault=/Unsupported virtual USER/.test(e.message);}
  check(fault,'Unsupported two-parameter operations remain explicit');
  const stats=user.stats().displayTopology;check(stats.monitorQueries>=60&&stats.monitorInfoQueries===4&&stats.measuredFrameRate===false,'Monitor metadata never declares presentation or frame rate');
  user.close();check(!user.supports(U.IDS.callTwoParam)&&user.stats().displayTopology.monitorHandle===0,'Closing retires the monitor capability');
  for(const map of [...m.mappings])m.unmap(map.base);check(!m.usage().mappedBytes,'Guest mappings cleaned up');
 }
 console.log(JSON.stringify({passed:true,checks,originalNtRoutes:2,originalUser32Wrappers:3,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
