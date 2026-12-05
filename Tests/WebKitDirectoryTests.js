'use strict';
// Original Wine NT/FindFirstFile/FindNextFile calls against the actual native
// read-only directory adapter. All files below are authored temporary data.
const fs=require('fs'),path=require('path'),os=require('os'),readline=require('readline'),{spawn}=require('child_process'),
 E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
 P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js');
const executable=path.resolve(process.argv[2]),root=fs.mkdtempSync(path.join(os.tmpdir(),'wine-directory-')),
 game=path.join(root,'game'),base=path.join(__dirname,'..'),fixture=path.join(base,'PCGameRuntime/Fixtures/jit-free-wine-process'),
 nls=path.join(base,'ThirdParty/downloads/madeira/wine/nls'),read=p=>new Uint8Array(fs.readFileSync(p));
fs.mkdirSync(game);fs.writeFileSync(path.join(game,'Alpha.asi'),'alpha');fs.writeFileSync(path.join(game,'beta.ASI'),'beta-data');
fs.writeFileSync(path.join(game,'plain.bin'),'data');fs.mkdirSync(path.join(game,'sub'));
const child=spawn(executable,[root],{stdio:['pipe','pipe','pipe']}),pending=[];let stderr='',checks=0,calls=0,p;
child.stderr.on('data',b=>stderr+=b);
readline.createInterface({input:child.stdout}).on('line',line=>{const next=pending.shift();if(next)try{next.resolve(JSON.parse(line));}catch(e){next.reject(e);}});
const exited=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>{pending.splice(0).forEach(x=>x.reject(Error('Native directory host exited')));resolve(code);});});
const native=request=>new Promise((resolve,reject)=>{pending.push({resolve,reject});child.stdin.write(JSON.stringify(request)+'\n');}),
 check=(v,message)=>{checks++;if(!v)throw Error(message);},SCRATCH=0x7300e000n,DATA=0x7300f000n,
 utf16=s=>Array.from(s,c=>[c.charCodeAt(0)&255,c.charCodeAt(0)>>8]).flat(),
 report={scope:'Original Wine directory enumeration with actual read-only fd adapter',passed:false,gtaVTested:false,gameFilesModified:false};
function wide(s){p.memory.writeLoader(SCRATCH,utf16(s+'\0'));return SCRATCH;}
function ascii(s){p.memory.writeLoader(SCRATCH,Array.from(new TextEncoder().encode(s+'\0')));return SCRATCH;}
function word(a){return new DataView(p.memory.read(a,8).buffer).getBigUint64(0,true);}
function findName(wide){const bytes=p.memory.read(DATA+(wide?44n:44n),wide?520:260);let end=0;
 if(wide){for(;end+1<bytes.length;end+=2)if(!bytes[end]&&!bytes[end+1])break;return new TextDecoder('utf-16le').decode(bytes.slice(0,end));}
 for(;end<bytes.length&&bytes[end];end++);return new TextDecoder().decode(bytes.slice(0,end));}
async function call(library,name,args){calls++;return p.procedure(p.resolve(library,name),args);}
(async()=>{
 try{
  const modules=['process.exe','ntdll.dll','kernelbase.dll','kernel32.dll'].map(name=>({name,bytes:read(path.join(fixture,name==='process.exe'?'process-main.exe':name))}));
  const pluginBytes=read(path.join(base,'PCGameRuntime/Fixtures/jit-free-modules/math.dll'));
  modules.push({name:'fixture.asi',bytes:pluginBytes});
  p=new P.WindowsProcess({modules,main:'process.exe',apiSet:read(path.join(base,'PCGameRuntime/Fixtures/jit-free-wine-d3d/apiset.bin')),
   preload:['fixture.asi'],
   nls:{ansi:read(path.join(nls,'c_1252.nls')),oem:read(path.join(nls,'c_437.nls')),case:read(path.join(nls,'l_intl.nls'))},
   extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
    .map(([name,type,id])=>({type,id,bytes:read(path.join(nls,name))})),procedureLimits:{budget:10000000,timeoutMs:30000}}).prepare();
  p.clocks.transport=r=>{const n=Number(BigInt('0x'+r.state.registers[0])),v=n===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
   return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:v))}))};};
  p.files.transport=native;p.installUnixBridge();const loader=await new L.PreloadedLoader(p,{modulePaths:new Map([
   ['fixture.asi','\\??\\C:\\game\\fixture.asi']])}).initialize();await loader.attach('kernel32.dll');
  check(new DataView(p.memory.read(p.resolve('ntdll.dll','NtQueryDirectoryFile')+4n,4).buffer).getUint32(0,true)===0x35,'Original pinned NT directory selector matches the adapter');
  for(const wine of [false,true]){
   p.memory.writeLoader(0x7ffe0308n,[wine?1:0]);
   for(const isWide of [false,true]){
    const suffix=isWide?'W':'A',first=await call('kernel32.dll','FindFirstFile'+suffix,[(isWide?wide:ascii)('C:\\game\\*.asi'),DATA]);
    check(first!==0xffffffffffffffffn&&first!==0n,'Original FindFirstFile opens and enumerates a real mounted directory');
    const names=[findName(isWide)];
    while(await call('kernel32.dll','FindNextFile'+suffix,[first,DATA])){names.push(findName(isWide));check(names.length<=2,'No duplicate or unbounded directory results');}
    check(names.length===2&&names.includes('Alpha.asi')&&names.includes('beta.ASI'),'Original wrappers expose exact case-preserved plugin filenames');
    check(await call('kernel32.dll','GetLastError',[])===18n,'Original FindNextFile translates NO_MORE_FILES correctly');
    check(await call('kernel32.dll','FindClose',[first])===1n,'Original FindClose releases its directory lease');
   }
   for(const [mask,expected] of [['*.missing',2n],['sub\\*.asi',2n],['absent\\*.asi',3n]]){
    const value=await call('kernel32.dll','FindFirstFileW',[wide('C:\\game\\'+mask),DATA]);
    check(value===0xffffffffffffffffn&&await call('kernel32.dll','GetLastError',[])===expected,'Missing files and missing paths remain distinguishable');
   }
   const all=await call('kernel32.dll','FindFirstFileW',[wide('C:\\game\\*.*'),DATA]),names=[];
   check(all!==0xffffffffffffffffn,'Original DOS wildcard normalization is supported');names.push(findName(true));
   while(await call('kernel32.dll','FindNextFileW',[all,DATA])){names.push(findName(true));check(names.length<=6,'All-files enumeration remains bounded');}
   check(['.','..','Alpha.asi','beta.ASI','plain.bin','sub'].every(n=>names.includes(n))&&names.length===6,'DOS_STAR/DOT matching retains extensionless directories and logical dot entries');
   await call('kernel32.dll','FindClose',[all]);
  }
  const plugin=p.modules.get('fixture.asi').image,attachCount=()=>new DataView(p.memory.read(plugin.base+0x2004n,4).buffer).getUint32(0,true);
  check(attachCount()===0,'Catalog admission and mapping do not run a disconnected plugin initializer early');
  fs.writeFileSync(path.join(game,'fixture.asi'),pluginBytes);
  const found=await call('kernel32.dll','FindFirstFileW',[wide('C:\\game\\fixture.asi'),DATA]);
  check(found!==0xffffffffffffffffn&&findName(true)==='fixture.asi','Original discovery sees an authored real PE plugin on the mounted volume');
  await call('kernel32.dll','FindClose',[found]);
  const module=await call('kernel32.dll','LoadLibraryW',[wide('C:\\game\\fixture.asi')]);
  check(module===plugin.base&&attachCount()===1,'Original Wine LoadLibrary attaches the admitted ASI DLL on demand exactly once');
  check(await call('kernel32.dll','LoadLibraryA',[ascii('fixture.asi')])===plugin.base&&attachCount()===1,'ANSI repeated plugin load preserves original module identity without a second DllMain');
  const address=await call('kernel32.dll','GetProcAddress',[module,ascii('Add')]);
  check(address===plugin.base+0x1100n&&await p.procedure(address,[20n,22n])===42n,'Original GetProcAddress executes the authored ASI export through the CPU engine');
  check(await call('kernel32.dll','FreeLibrary',[module])===1n&&attachCount()===1,'Pinned bounded plugin remains owned until process cleanup');
  for(const name of ['../fixture.asi','C:\\fixture.asi','.asi','fixture.asi\\x']){
   let rejected=false;try{W.moduleName(name);}catch(_){rejected=true;}check(rejected,'ASI admission does not weaken bounded module basename validation');
  }
  report.originalASIDemandAttach=true;
  report.passed=true;
 }catch(error){report.error=String(error);report.stack=error.stack;}
 finally{
  if(p&&!p.busy)p.close();child.stdin.end();report.nativeHostExit=await exited;
  try{report.nativeStats=JSON.parse(stderr);}catch(_){report.nativeSanitizerOutput=stderr;}
  if(report.nativeHostExit!==0||report.nativeSanitizerOutput||report.nativeStats?.liveHandlesBeforeCleanup!==0)report.passed=false;
  report.checks=checks;report.originalCalls=calls;fs.rmSync(root,{recursive:true,force:true});
  if(process.argv[3])fs.writeFileSync(process.argv[3],JSON.stringify(report,null,2)+'\n');
  console.log(JSON.stringify(report));if(!report.passed)process.exitCode=1;
 }
})();
