#!/usr/bin/env node
// Actual unchanged Windows game image and dependency startup, read-only.
// Usage: qualified-dir original-input-root native-metal-host native-file-host output [--preflight]
'use strict';
const fs=require('fs'),path=require('path'),crypto=require('crypto'),readline=require('readline'),{spawn}=require('child_process'),
    G=require('../PCGameRuntime/WebKitGuestEngine/WineGameStartup.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
const [q,inputRoot,metalTool,fileTool,output]=process.argv.slice(2,7).map(x=>path.resolve(x)),preflightOnly=process.argv.includes('--preflight'),
    startupLibraries=(process.argv.find(x=>x.startsWith('--preload='))?.slice(10)||'').split(',').filter(Boolean),
    sha=b=>crypto.createHash('sha256').update(b).digest('hex'),catalog=new Map(),pins={},paths={};
const wineBuild=path.resolve(__dirname,'../ThirdParty/build/wine-interpreter-x64/dlls');
for(const name of fs.readdirSync(wineBuild)) {
    const dir=path.join(wineBuild,name,'x86_64-windows');if(!fs.existsSync(dir))continue;
    for(const dll of fs.readdirSync(dir))if(dll.endsWith('.dll'))catalog.set(dll.toLowerCase(),path.join(dir,dll));
}
for(const dir of [path.join(inputRoot,'windows/system32'),path.join(inputRoot,'game'),q])
    for(const name of fs.readdirSync(dir))if(/\.(dll|exe|asi|nls)$/i.test(name)||name==='apiset.bin')catalog.set(name.toLowerCase(),path.join(dir,name));
// Use the same pinned original Wine/DXMT closure that passed the actual
// iPhone textured draw. The smaller CPU-only fixture has an older winemetal
// export set and must not silently replace this renderer's library.
const fixture=path.resolve(__dirname,'../PCGameRuntime/Fixtures/jit-free-wine-d3d'),closure=JSON.parse(fs.readFileSync(path.join(fixture,'expected.json')));
for(const [relative,expected] of Object.entries(closure.sha256))if(relative.endsWith('.dll')||relative==='apiset.bin') {
    const file=path.join(fixture,relative);if(sha(fs.readFileSync(file))!==expected)throw Error('Pinned Wine/DXMT input changed');
    catalog.set(path.basename(relative).toLowerCase(),file);
}
catalog.set('gta5.exe',path.join(inputRoot,'game/GTA5.exe'));
const sealed=JSON.parse(fs.readFileSync(path.join(inputRoot,'startup-inputs.json')));
const fileInputs={};
for(const [relative,record] of Object.entries(sealed.gameInputs)) {
    if(!/^game\/[^/\\]+$/.test(relative)||relative.split('/').at(-1)==='..')throw Error('Invalid owned original input path');
    const file=path.join(inputRoot,relative),stat=fs.lstatSync(file);
    if(!stat.isFile()||stat.size!==record.bytes)throw Error('Original archived startup file changed: '+relative);
    const hash=sha(fs.readFileSync(file));if(hash!==record.sha256)throw Error('Original archived startup file changed: '+relative);
    fileInputs[relative]={source:file,sha256:hash,windowsPath:'\\??\\C:\\'+relative.replace(/\//g,'\\')};
}
if(sha(fs.readFileSync(catalog.get('gta5.exe')))!==sealed.gameExecutableSHA256)throw Error('Game executable differs from original input seal');
for(const [name,file] of catalog) {
    pins[name]=sha(fs.readFileSync(file));
    if(file.startsWith(path.join(inputRoot,'game')+path.sep)) {
        const record=sealed.gameInputs[path.relative(inputRoot,file)];
        if(!record||record.sha256!==pins[name])throw Error('Original archived game input changed: '+name);
    }
    paths[name]=file.startsWith(path.join(inputRoot,'game')+path.sep)?'\\??\\C:\\game\\'+path.basename(file):'\\??\\C:\\windows\\system32\\'+name;
}
const diagnosticSources={};
for(const name of ['WineGameStartup.js','X64Wasm.js','WindowsRuntime.js','WindowsProcess.js','WindowsThreads.js','WindowsUser.js',
    'WindowsCallbacks.js','WindowsWindows.js','WindowsDisplay.js','WindowsAtoms.js','WindowsSections.js','WindowsProcessInfo.js','WindowsChildProcesses.js','WindowsPipes.js','WindowsBootstrapEvents.js','WindowsWinsock.js','WindowsCertificateBackend.js','WindowsOpenGLBootstrap.js','WindowsMetal.js','WindowsShaders.js','WindowsRenderCommands.js','WinePreloadedLoader.js']) {
    const file='PCGameRuntime/WebKitGuestEngine/'+name;diagnosticSources[file]=sha(fs.readFileSync(path.join(__dirname,'..',file)));
}
diagnosticSources['Scripts/probe_webkit_game_portable.js']=sha(fs.readFileSync(__filename));
let metal,file,report;
function tool(executable,args) {
    const child=spawn(executable,args,{stdio:['pipe','pipe','pipe']}),pending=[];let stderr='';
    child.stderr.on('data',b=>stderr+=b);
    readline.createInterface({input:child.stdout}).on('line',line=>{const p=pending.shift();if(p)try{p.resolve(JSON.parse(line));}catch(e){p.reject(e);}});
    const exit=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>{pending.splice(0).forEach(p=>p.reject(Error('Native host exited')));resolve(code);});});
    return {call:r=>new Promise((resolve,reject)=>{pending.push({resolve,reject});child.stdin.write((typeof r==='string'?r:JSON.stringify(r))+'\n');}),
        close:async()=>{child.stdin.end();return {exit:await exit,stderr};}};
}
if(!preflightOnly){metal=tool(metalTool,[]);file=tool(fileTool,[inputRoot]);}
async function transport(r) {
    const n=Number(BigInt('0x'+r.state.registers[0])&0xffffffffn);
    if(n===0x7fff0010)return metal.call(r);
    if([6,15,17,39,51,53,61,85,190].includes(n))return file.call(r);
    if(![0x31,0x5a].includes(n))throw Error('Unexpected native game service '+n.toString(16));
    const value=n===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
    return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:value))}))};
}
(async()=>{
    report=await G.run(name=>new Uint8Array(fs.readFileSync(catalog.get(name))),transport,{pins,paths,preflightOnly,startupLibraries,
        onStage:name=>process.stderr.write(name+'\n')});
    if(metal)report.nativeMetalStats=await metal.call('stats');
})().catch(e=>{report={passed:false,error:String(e),errorStack:e.stack};process.exitCode=1;})
 .finally(async()=>{
    for(const [name,host] of [['Metal',metal],['File',file]])if(host){const final=await host.close();report['native'+name+'HostExit']=final.exit;
        try{report['native'+name+'FinalStats']=JSON.parse(final.stderr.trim());}catch(_){report['native'+name+'Stderr']=final.stderr;}}
    report.inputRoot=inputRoot;report.originalExecutableSHA256=sealed.gameExecutableSHA256;
    report.fileInputs=fileInputs;
    report.fileInputsChangedDuringExecution=Object.values(fileInputs).some(r=>sha(fs.readFileSync(r.source))!==r.sha256);
    report.admittedFiles={};
    for(const [name,digest] of Object.entries(report.resources||{}))report.admittedFiles[name]={
        source:catalog.get(name),sha256:digest,windowsPath:paths[name]};
    report.diagnosticSources=diagnosticSources;
    report.sourceChangedDuringExecution=Object.entries(diagnosticSources).some(([name,h])=>sha(fs.readFileSync(path.join(__dirname,'..',name)))!==h);
    fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');
    console.log(JSON.stringify({imagePrepared:report.imagePrepared,mainEntryStarted:report.mainEntryStarted,error:report.error,
        failedModule:report.failedModule,phase:report.phase,modules:report.modules?.length,elapsedMs:report.elapsedMs,cpu:report.cpu}));
 });
