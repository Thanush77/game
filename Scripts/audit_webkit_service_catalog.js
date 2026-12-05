#!/usr/bin/env node
// Static dispatch inventory, not a claim that unexecuted services are GTA faults.
'use strict';
const fs=require('fs'),path=require('path'),crypto=require('crypto'),ROOT=path.resolve(__dirname,'..'),
 sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
function audit({root=ROOT,deviceReport=null}={}) {
 const sources={},routes=new Map(),catalog=[],failures=[],engine=path.join(root,'PCGameRuntime/WebKitGuestEngine'),
  read=relative=>{const p=path.join(root,relative);sources[relative]=sha(p);return fs.readFileSync(p,'utf8');},
  declare=(number,provider,note='Bounded provider; argument, handle and sub-operation restrictions apply')=>{
   const key=Number(number);if(!routes.has(key))routes.set(key,[]);
   if(!routes.get(key).some(r=>r.provider===provider))routes.get(key).push({provider,note});
  };
 for(const [library,file] of [['ntdll','ntsyscalls.h'],['win32u','win32syscalls.h']]) {
  const relative='ThirdParty/build/wine-interpreter-x64-src/dlls/'+library+'/'+file,text=read(relative),
   macro=text.split('#ifdef _WIN64')[1]?.split('#else')[0];
  if(!macro)throw Error('Missing pinned AMD64 syscall table: '+relative);
  const stubs=new Set([...text.matchAll(/SYSCALL_STUB\(\s*(\w+)\s*\)/g)].map(m=>m[1]));
  for(const m of macro.matchAll(/SYSCALL_ENTRY(?:_\w+)?\(\s*(0x[0-9a-f]+),\s*(\w+),\s*(\d+)\s*\)/gi))
   catalog.push({library,number:Number(m[1]),hex:m[1],name:m[2],argumentBytes:Number(m[3]),pinnedWineStub:stubs.has(m[2])});
 }
 const keys=new Set();for(const e of catalog) {
  if(keys.has(e.number))failures.push('Duplicate pinned AMD64 selector '+e.hex);keys.add(e.number);
 }
 // Read declarations from the actual provider exports, not a wish list.
 for(const file of fs.readdirSync(engine).filter(n=>n.startsWith('Windows')&&n.endsWith('.js'))) {
  const relative='PCGameRuntime/WebKitGuestEngine/'+file;read(relative);
  const api=require(path.join(engine,file));
  if(api.IDS)for(const [operation,n] of Object.entries(api.IDS))
   if(Number.isInteger(n))declare(n,file+':'+operation);
 }
 // These providers keep their dispatch-count maps private. Restrict parsing
 // to the literal declaration and reject a changed/unrecognized map syntax.
 for(const file of ['WindowsPipes.js','WindowsChildProcesses.js','WindowsProcessInfo.js']) {
  const text=read('PCGameRuntime/WebKitGuestEngine/'+file),literal=text.match(/COUNTS\s*=\s*new Map\((\[\[[\s\S]*?\]\])\)/)?.[1];
  if(!literal)throw Error('Cannot inventory private dispatch table '+file);
  const pairs=[...literal.matchAll(/\[\s*(0x[\da-f]+|\d+)\s*,\s*(\d+)\s*\]/gi)];
  if(!pairs.length)throw Error('Empty private dispatch table '+file);
  for(const m of pairs)declare(Number(m[1]),file);
 }
 const runtime=read('PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
 for(const m of runtime.matchAll(/count\s*=\s*\(\{([\dxa-fA-F:,\s]+)\}\)\[number\]/g))
  for(const pair of m[1].matchAll(/(0x[\da-f]+|\d+)\s*:\s*\d+/gi))declare(Number(pair[1]),'WindowsRuntime.js');
 for(const n of [0x31,0x5a])declare(n,'WindowsRuntime.js:NTClockServices');
 for(const n of [0x0d,0x23,0x18,0x1e,0x50,0x93,0x43,0x75,0xef])declare(n,'WindowsProcess.js:service');
 declare(5,'WindowsCallbacks.js:NtCallbackReturn');
 for(const e of catalog) {
  e.providers=routes.get(e.number)||[];e.dispatch=e.providers.length?'declared-bounded-route':'no-route-declaration-found';
  if([0x15af,0x15db,0x15dc].includes(e.number)) {
   e.capability='failure-only';e.note='Hooks unavailable: explicit NULL/BOOL failure and LastError; no registration/delivery';
  }else if(e.number===0x1557) {
   e.capability='failure-only';e.note='Input focus provider unavailable: NULL/LastError failure; no activation, focus state or input delivery';
  }else if(e.number===0xef) {
   e.capability='advisory-state-only';e.note='Pinned Wine process-local execution-state advisory stub; no native power or background execution privilege';
  }else if(e.number===0x13e9) {
   e.capability='unavailable-input-fallback';e.note='Pinned Wine absent shared-input/position fallback only; NULL cursor, CURSOR_SHOWING, coordinates unchanged';
  }else if(e.providers.length)e.capability='partial-or-conditional';
  else e.capability='not-declared';
 }
 for(const n of routes.keys())if(!keys.has(n))failures.push('Provider selector absent from pinned tables: '+n.toString(16));
 const inventory={};for(const library of ['ntdll','win32u']) {
  const list=catalog.filter(e=>e.library===library);
  inventory[library]={selectors:list.length,declaredRoutes:list.filter(e=>e.providers.length).length,
   noRouteDeclaration:list.filter(e=>!e.providers.length).length,pinnedWineStubs:list.filter(e=>e.pinnedWineStub).length};
 }
 const report={scope:'Pinned AMD64 dispatch catalog; static coverage, not executable compatibility or game timing',
  passed:!failures.length,failures,checks:catalog.length,inventory,catalog,sources,
  classification:'Missing declarations are possible compatibility gaps, not observed failures. Declared routes may reject valid sub-operations.',
  requiredForGTA:null,gameplayQualified:false,fpsQualified:false,standaloneColdLaunchQualified:false};
 if(deviceReport) {
  const d=JSON.parse(fs.readFileSync(deviceReport)),observed=[];
  for(const child of d.childProcesses?.children||[]) {
   const f=child.fault;if(!f)continue;
   const n=typeof f.number==='number'?f.number:typeof f.number==='string'?Number('0x'+f.number):null,
    entry=catalog.find(e=>e.number===n);
   observed.push({main:child.main,error:child.error||null,number:n,name:entry?.name||null,
    implementationNow:entry?.capability||null});
  }
  report.observedRun={path:deviceReport,sha256:sha(deviceReport),probeBuild:d.probeBuild,
   elapsedMs:d.elapsedMs,error:d.error,renderedGameFrame:d.renderedGameFrame,metalCalls:d.metalCalls?.length||0,stops:observed};
 }
 return report;
}
if(require.main===module) {
 const args=process.argv.slice(2),out=args[0];if(!out)throw Error('Usage: audit_webkit_service_catalog.js <fresh-output.json> [device-result.json]');
 if(fs.existsSync(out))throw Error('Fresh output file required');
 const r=audit({deviceReport:args[1]});fs.writeFileSync(out,JSON.stringify(r,null,2)+'\n');
 console.log(JSON.stringify({passed:r.passed,inventory:r.inventory,failures:r.failures,output:out}));if(!r.passed)process.exitCode=1;
}
module.exports={audit};
