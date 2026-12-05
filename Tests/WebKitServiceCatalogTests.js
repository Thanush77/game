'use strict';
const fs=require('fs'),{audit}=require('../Scripts/audit_webkit_service_catalog.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
function run() {
 const report=audit(),failures=[...report.failures];let checks=0;
 const check=(v,m)=>{checks++;if(!v)failures.push(m);};
 const images={ntdll:new W.PortableImage(new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/ntdll.dll'))),
  win32u:new W.PortableImage(new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/win32u/x86_64-windows/win32u.dll')))};
 let verifiedOriginalSelectors=0;const nonstandardOriginalEntries=[];
 for(const e of report.catalog) {
  try {
   const image=images[e.library],at=image.export(e.name),rva=Number(at-image.base),raw=image.raw(rva,8),b=image.bytes;
   check(e.argumentBytes%8===0,'AMD64 argument-byte alignment '+e.name);
   // Some patched Wine exports are ordinary functions rather than syscall
   // thunks. Inventory them explicitly, without claiming they were executed.
   if(b[raw]===0x4c&&b[raw+1]===0x8b&&b[raw+2]===0xd1&&b[raw+3]===0xb8) {
    check(new DataView(b.buffer,b.byteOffset+raw+4,4).getUint32(0,true)===e.number,'Original PE agrees with pinned table '+e.name);
    verifiedOriginalSelectors++;
   }else nonstandardOriginalEntries.push(e.name);
  }catch(error){failures.push(e.name+': '+String(error));}
 }
 for(const [n,name] of [[7,'NtDeviceIoControlFile'],[0x85,'NtCreateThreadEx'],[0x15af,'NtUserSetWindowsHookEx'],
  [0x15db,'NtUserUnhookWindowsHook'],[0x15dc,'NtUserUnhookWindowsHookEx'],[0x133b,'NtUserCallNextHookEx']])
  check(report.catalog.find(e=>e.number===n)?.name===name,'Known trace and API-family selector '+name);
 for(const e of report.catalog.filter(e=>[0x15af,0x15db,0x15dc].includes(e.number)))
  check(e.capability==='failure-only','Unavailable hooks are not advertised as implemented '+e.name);
 const next=report.catalog.find(e=>e.number===0x133b);
 check(next.capability==='not-declared','A missing hook-chain API stays visible in the complete inventory');
 check(report.catalog.find(e=>e.number===0x1557)?.capability==='failure-only','Unavailable focus is not advertised as working input');
 check(report.catalog.find(e=>e.number===0xef)?.capability==='advisory-state-only','Execution-state compatibility is not advertised as native power control');
 check(report.catalog.find(e=>e.number===0x13e9)?.capability==='unavailable-input-fallback','Absent-input cursor info is not advertised as available cursor position');
 check(report.requiredForGTA===null&&!report.gameplayQualified&&!report.fpsQualified,'Static gaps cannot qualify game execution or FPS');
 return {passed:!failures.length,checks,failures,inventory:report.inventory,verifiedOriginalSelectors,
  nonstandardOriginalEntries,fullInventory:report.catalog,sources:report.sources,executableGTAFailuresCollected:false,gameplayQualified:false};
}
if(require.main===module){const r=run();console.log(JSON.stringify(r));if(!r.passed)process.exitCode=1;}
module.exports={run};
