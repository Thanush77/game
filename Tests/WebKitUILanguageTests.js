// Original Wine NT and Win32 UI-language metadata queries. Language IDs are
// WORD outputs; querying one must not overwrite an adjacent caller field.
'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js');
(async()=>{
 const fixture=process.argv[2];if(!fixture)throw Error('Independent process fixture required');
 let checks=0,originalCalls=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]),
  source=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/unix/env.c','utf8'),
  table=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/ntdll/ntsyscalls.h','utf8'),
  localeSource=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/kernelbase/locale.c','utf8');
 check(/NTSTATUS WINAPI NtQueryInstallUILanguage\( LANGID \*lang \)\s*\{\s*\*lang = LANGIDFROMLCID\(system_lcid\);/.test(source),
  'Pinned install-language query extracts a LANGID from the system locale');
 check(/NTSTATUS WINAPI NtQueryDefaultUILanguage\( LANGID \*lang \)\s*\{\s*\*lang = user_ui_language;/.test(source),
  'Pinned default UI language uses independent user UI-language state');
 check(/GetSystemDefaultUILanguage\(void\)\s*\{\s*LANGID lang;\s*NtQueryInstallUILanguage\( &lang \);\s*return lang;/.test(localeSource),
  'The original public system UI-language getter calls the install-language query');
 for(const [name,id]of [['NtQueryInstallUILanguage',0xc1],['NtQueryDefaultUILanguage',0x44]])
  check(new RegExp('SYSCALL_ENTRY\\(\\s*0x00'+id.toString(16)+',\\s*'+name+',\\s*8\\s*\\)').test(table),
   'Pinned x64 syscall table declares one pointer argument for '+name);
 for(const useWineGate of [false,true]){
  const root='PCGameRuntime/Fixtures/jit-free-wine-process/',libraries=['ntdll.dll','kernelbase.dll','kernel32.dll'],
   modules=libraries.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))}));
  modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(fixture,'child-main.exe')))});
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:libraries,useWineGate}).prepare(),m=p.memory,
   DATA=0x79000000n,OUT=DATA+16n,SHORT=DATA+4096n,TEB=0x72000000n,DONE=0x71000ff0n,
   runner=new W.RegionRunner(m,{returnAddress:DONE,wineGate:0x71000100n,service:gate=>p.service(gate),budget:100000,timeoutMs:5000});
  runner.cache=p.procedureCache;m.map(DATA,64,E.READ|E.WRITE);
  const invoke=async(dll,name,args=[])=>{
   const registers=Array.from({length:16},(_,i)=>0x1234567800000000n+BigInt(i)),rsp=0x7ffff0fef8n,
    xmm=Uint8Array.from({length:256},(_,i)=>(i*17+29)&255);
   registers[4]=rsp;for(const [i,r]of [1,2,8,9].entries())registers[r]=args[i]??0xdeadbeefdeadbeefn;
   m.writeLoader(rsp,W.wordBytes(DONE));m.writeLoader(TEB+0x68n,W.wordBytes(0x33445566n).slice(0,4));
   m.setState({rip:p.resolve(dll,name),registers,xmm,mxcsr:0x9fb2,gsBase:TEB});
   const before=m.read(TEB,8192),result=await runner.run(),after=m.state();originalCalls++;
   check(result.returned&&result.hostCalls===1&&after.registers[4]===rsp+8n&&
    [3,5,6,7,12,13,14,15].every(i=>after.registers[i]===registers[i])&&same(after.xmm.slice(96),xmm.slice(96))&&
    after.mxcsr===0x9fb2&&same(m.read(TEB,8192),before),
    'Original UI-language wrapper preserves LastError, TEB and all Win64 nonvolatile state');
   return result.value;
  },nt=(name,address)=>invoke('ntdll.dll',name,[address]),
   fill=()=>m.writeLoader(DATA,new Uint8Array(64).fill(0xa5)),
   exact=(address,value)=>{const wanted=new Uint8Array(64).fill(0xa5),offset=Number(address-DATA);
    wanted[offset]=value&255;wanted[offset+1]=value>>>8&255;return same(m.read(DATA,64),wanted);};
  try{
   check(p.startup.locale===0x409&&p.startup.uiLanguage===0x409,'Startup initializes both locale and UI language to US English');
   for(const [name,id]of [['NtQueryInstallUILanguage',0xc1],['NtQueryDefaultUILanguage',0x44]]){
    const stub=m.read(p.resolve('ntdll.dll',name),8);
    check(stub[0]===0x4c&&stub[3]===0xb8&&new DataView(stub.buffer).getUint32(4,true)===id&&p.startup.handlesCall(id,[OUT]),
     'The original NTDLL wrapper and startup dispatcher agree on '+name);
   }
   for(const [locale,uiLanguage]of [[0x409,0x409],[0x1040c,0x411],[0xfedc0407,0x10412]]){
    p.startup.locale=locale;p.startup.uiLanguage=uiLanguage;
    for(const [name,expected]of [['NtQueryInstallUILanguage',locale&0xffff],['NtQueryDefaultUILanguage',uiLanguage&0xffff]]){
     for(const address of [OUT,OUT+1n]){
      fill();check(await nt(name,address)===0n&&exact(address,expected),
       'Aligned and unaligned original queries write exactly two guarded bytes from their independent state');
     }
    }
    fill();check(await invoke('kernel32.dll','GetSystemDefaultUILanguage')===BigInt(locale&0xffff)&&m.read(DATA,64).every(x=>x===0xa5),
     'Original kernel32 system UI language returns the install LANGID without dereferencing stale arguments');
    check(p.startup.locale===locale&&p.startup.uiLanguage===uiLanguage,'Language metadata queries do not mutate configured locale or UI-language state');
   }
   for(const name of ['NtQueryInstallUILanguage','NtQueryDefaultUILanguage']){
    for(const address of [0n,0xdeadbeefn]){
     fill();const result=await nt(name,address);
     check(result===BigInt(W.NT.ACCESS_VIOLATION)&&BigInt.asIntN(32,result)===-1073741819n&&m.read(DATA,64).every(x=>x===0xa5),
      'NULL and unmapped original outputs return signed NT access violation without unrelated writes');
    }
    m.map(SHORT,1,E.READ|E.WRITE,[0x59]);fill();
    check(await nt(name,SHORT)===BigInt(W.NT.ACCESS_VIOLATION)&&m.read(SHORT,1)[0]===0x59&&m.read(DATA,64).every(x=>x===0xa5),
     'A one-byte output cannot publish the first byte of a LANGID');m.unmap(SHORT);
    for(const [address,size]of [[OUT,2],[OUT+1n,1]]){
     fill();m.protectRange(address,size,E.READ);
     check(await nt(name,OUT)===BigInt(W.NT.ACCESS_VIOLATION)&&m.read(DATA,64).every(x=>x===0xa5),
      'Read-only complete or final-byte outputs fail before publishing any language bytes');
     m.protectRange(address,size,E.READ|E.WRITE);
    }
   }
   // A two-byte writable mapping needs no readable/writable neighboring byte.
   m.map(SHORT+1n,2,E.READ|E.WRITE,[0xa5,0xa5]);
   check(await nt('NtQueryInstallUILanguage',SHORT+1n)===0n&&same(m.read(SHORT+1n,2),[7,4]),
    'An isolated unaligned two-byte mapping is a sufficient LANGID output');m.unmap(SHORT+1n);
  }finally{p.close();}
  check(m.usage().mappedBytes===0,'UI-language fixture cleanup releases all owned process memory');
 }
 console.log(JSON.stringify({passed:true,checks,originalCalls,originalNtRoutes:2,originalKernel32:true,langIdBytes:2,
  independentLocaleAndUILanguage:true,lastErrorPreserved:true,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
