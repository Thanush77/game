// Host consumer for the original USER window fixture. No Metal/mock pixels.
'use strict';
const fs=require('fs'),path=require('path'),{spawn}=require('child_process'),readline=require('readline'),crypto=require('crypto');
const U=require('../PCGameRuntime/WebKitGuestEngine/WineWindowStartup.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
const q=process.argv[2],fixture=process.argv[3],output=process.argv[4],fileTool=process.argv[5],pending=[];
const file=spawn(fileTool,[q],{stdio:['pipe','pipe','pipe']});let stderr='';file.stderr.on('data',b=>stderr+=b);
readline.createInterface({input:file.stdout}).on('line',line=>{const p=pending.shift();if(p){try{p.resolve(JSON.parse(line));}catch(e){p.reject(e);}}});
const exit=new Promise((resolve,reject)=>{file.on('error',reject);file.on('exit',code=>{pending.forEach(p=>p.reject(Error('File host exited')));resolve(code);});});
const paths=new Map(),pins={};
for(const name of fs.readdirSync(q))if(name.endsWith('.dll')||name.endsWith('.nls')||name==='apiset.bin')paths.set(name,path.join(q,name));
paths.set('window-main.exe',fixture);
for(const [name,p] of paths)pins[name]=crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const clock=r=>{const n=Number(BigInt('0x'+r.state.registers[0])&0xffffffffn),value=n===0x31?BigInt(Math.floor(performance.now()*10000)):BigInt(Date.now())*10000n+116444736000000000n;
 return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:value))}))};};
let report;
(async()=>{report=await U.run(name=>new Uint8Array(fs.readFileSync(paths.get(name))),r=>[0x31,0x5a].includes(Number(BigInt('0x'+r.state.registers[0])&0xffffffffn))?
    Promise.resolve(clock(r)):new Promise((resolve,reject)=>{pending.push({resolve,reject});file.stdin.write(JSON.stringify(r)+'\n');}),{pins});})()
 .catch(e=>{report={passed:false,error:String(e)};process.exitCode=1;})
 .finally(async()=>{file.stdin.end();report.nativeFileHostExit=await exit;try{report.nativeFileStats=JSON.parse(stderr.trim());}catch(_){report.nativeFileSanitizerOutput=stderr;}
    if(report.nativeFileHostExit!==0||report.nativeFileSanitizerOutput||report.nativeFileStats?.liveHandlesBeforeCleanup!==0)report.passed=false;
    report.diagnosticSources={};
    for(const name of ['X64Wasm.js','WindowsRuntime.js','WindowsProcess.js','WindowsThreads.js','WindowsUser.js','WindowsCallbacks.js','WindowsWindows.js','WinePreloadedLoader.js','WineWindowStartup.js']) {
        const source='PCGameRuntime/WebKitGuestEngine/'+name;
        report.diagnosticSources[source]=crypto.createHash('sha256').update(fs.readFileSync(path.join(__dirname,'..',source))).digest('hex');
    }
    for(const source of ['Scripts/probe_webkit_window_portable.js','Tests/Fixtures/WebKitWineWindow.c'])
        report.diagnosticSources[source]=crypto.createHash('sha256').update(fs.readFileSync(path.join(__dirname,'..',source))).digest('hex');
    report.nativeFileHostSHA256=crypto.createHash('sha256').update(fs.readFileSync(fileTool)).digest('hex');
    fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify({passed:report.passed,error:report.error,stage:report.stage,originalClient:report.originalClient,cpu:report.cpu}));if(!report.passed)process.exitCode=1;});
