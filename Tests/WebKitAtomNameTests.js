// SPDX-License-Identifier: GPL-2.0-or-later
// Original Win32u wrappers and an independent pinned-C reference; no game run.
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
 U=require('../PCGameRuntime/WebKitGuestEngine/WindowsWindows.js');
(async()=>{
 let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},
  reference=JSON.parse(fs.readFileSync(process.argv[2]||'Reports/local/webkit-atom-name-20261017/reference.json')),
  original=new W.PortableImage(new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/win32u/x86_64-windows/win32u.dll'))),
  code=0x71000000n,stack=0x72000000n,data=0x73000000n,teb=0x74000000n,
  descriptor=data+128n,buffer=data+512n,classDescriptor=data+1024n,className=data+1088n,definition=data+2048n;
 check(reference.cases.length===99,'Complete original-C integer/named atom and byte-capacity matrix');
 for(const wineGate of [false,true]){
  const m=new E.GuestMemory(512);original.map(m);
  m.map(code,4096,5,new Uint8Array(4096).fill(0xc3));m.map(stack,8192,3);m.map(data,8192,3);m.map(teb,8192,3);
  const shared=new Uint8Array(8192);shared[0x308]=Number(wineGate);shared.set(W.wordBytes(code+0x100n),4096);m.map(0x7ffe0000n,8192,1,shared);
  const p={memory:m,user:{},userCallbacks:{stats:()=>({activeDepth:0})},busy:false,state:'prepared',
   service:()=>{throw Error('Unimplemented fixture service');}},service=new U.WindowServices(p),
   runner=new W.RegionRunner(m,{returnAddress:code+0xff0n,wineGate:wineGate?code+0x100n:null,
    service:gate=>p.service(gate),budget:10000,timeoutMs:5000}),
   put32=(a,n)=>{const b=new Uint8Array(4);new DataView(b.buffer).setUint32(0,n,true);m.writeLoader(a,b);},
   lastError=()=>new DataView(m.read(teb+0x68n,4).buffer).getUint32(0,true),
   reset=(maximum=32,ptr=buffer)=>{const b=new Uint8Array(16).fill(0xa5),v=new DataView(b.buffer);
    v.setUint16(0,0xdead,true);v.setUint16(2,maximum,true);v.setBigUint64(8,ptr,true);
    m.writeLoader(descriptor,b);m.writeLoader(buffer,new Uint8Array(32).fill(0xa5));put32(teb+0x68n,0x33445566);},
   invoke=async(name,args)=>{const registers=Array(16).fill(0n);registers[4]=stack+7000n;
    for(const [i,r]of [1,2,8,9].entries())registers[r]=args[i]??0n;
    m.writeLoader(registers[4],W.wordBytes(code+0xff0n));
    for(let i=4;i<args.length;i++)m.writeLoader(registers[4]+40n+8n*BigInt(i-4),W.wordBytes(args[i]));
    m.setState({rip:original.export(name),registers,gsBase:teb});const result=await runner.run();
    check(result.returned&&result.hostCalls===1,'Original '+name+' reaches and returns from its actual service gate');return result.value;},
   query=(atom,at=descriptor)=>invoke('NtUserGetAtomName',[atom,at]);
  const wrapper=m.read(original.export('NtUserGetAtomName'),8);
  check(wrapper[3]===0xb8&&new DataView(wrapper.buffer).getUint32(4,true)===U.IDS.atomName,'Pinned syscall number matches original Win32u');
  // Register a real copied USER class definition through the original stub.
  const def=new Uint8Array(80),dv=new DataView(def.buffer);dv.setUint32(0,80,true);dv.setBigUint64(8,code,true);m.writeLoader(definition,def);
  const nameBytes=new Uint8Array(reference.nameUnits.length*2);reference.nameUnits.forEach((c,i)=>new DataView(nameBytes.buffer).setUint16(i*2,c,true));
  m.writeLoader(className,nameBytes);const cd=new Uint8Array(16),cv=new DataView(cd.buffer);
  cv.setUint16(0,nameBytes.length,true);cv.setUint16(2,nameBytes.length,true);cv.setBigUint64(8,className,true);m.writeLoader(classDescriptor,cd);
  const atom=await invoke('NtUserRegisterClassExWOW',[definition,classDescriptor,0n,0n,0n,0n,0n]);check(atom===0xc001n,'Owned class atom allocation');
  m.writeLoader(className,new Uint8Array(nameBytes.length)); // The namespace owns its original copy.
  for(const c of reference.cases){
   reset(c.capacity);const before=m.read(descriptor,16),count=await query(BigInt(c.atom));
   check(count===BigInt(c.count)&&lastError()===c.error,'Count and LastError match original C for atom '+c.atom+' capacity '+c.capacity);
   check(m.read(buffer,32).every((b,i)=>b===c.bytes[i]),'Exact copied bytes, terminator and untouched tail match original C');
   check(m.read(descriptor,16).every((b,i)=>b===before[i]),'Length/MaximumLength/padding/Buffer descriptor preserved');
  }
  reset();check(await query(0x100008002n)===6n,'ATOM argument uses its 16-bit ABI width');
  reset();check(await query(0n,0n)===0n&&lastError()===87,'Zero atom validation precedes descriptor access');
  reset();check(await query(0xc000n,0n)===0n&&lastError()===6,'Missing USER atom validation precedes descriptor access');
  reset();check(await query(0x8002n,0n)===0n&&lastError()===998,'Null descriptor fails explicitly');
  reset();m.protectRange(descriptor,16,1);check(await query(0x8002n)===6n,'Read-only descriptor is valid input');m.protectRange(descriptor,16,3);
  reset();m.protectRange(buffer+6n,2,1);
  check(await query(0x8002n)===0n&&lastError()===998&&m.read(buffer,32).every(b=>b===0xa5),'Whole output permission preflight prevents partial names');m.protectRange(buffer+6n,2,3);
  reset(32,0n);check(await query(0x8002n)===0n&&lastError()===998,'Null output is rejected');
  reset(32,descriptor);const before=m.read(descriptor,16);
  check(await query(0x8002n)===0n&&lastError()===87&&m.read(descriptor,16).every((b,i)=>b===before[i]),'Unsupported descriptor/output alias cannot corrupt its inputs');
  // Unregistration must remove the name; NT/global atom tables are not consulted.
  cv.setUint16(0,0,true);cv.setUint16(2,0,true);cv.setBigUint64(8,atom,true);m.writeLoader(classDescriptor,cd);
  check(await invoke('NtUserUnregisterClass',[classDescriptor,0n,data+3000n])===1n,'Registered class retires normally');
  reset();check(await query(atom)===0n&&lastError()===6,'Retired class atom is invalid rather than a fabricated name');
  check(service.stats().atomNameQueries>0,'Actual atom-name operation is observable');service.close();
  check(!service.supports(U.IDS.atomName)&&p.windows===null,'Closed adapter releases its class/name ownership');
  for(const mapping of [...m.mappings])m.unmap(mapping.base);check(!m.usage().mappedBytes,'Fixture guest mappings retired');
 }
 console.log(JSON.stringify({passed:true,checks,originalWineWrappers:true,originalCReference:true,
  observedAtom:'0x8002',routes:2,gameplayQualified:false,iphoneTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
