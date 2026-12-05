#!/usr/bin/env node
/* Host execution of the exact portable iPhone D3D diagnostic. A Mac rejection
 * of an iOS metallib is recorded as a failure, never a successful D3D device. */
'use strict';
const fs=require('fs'),path=require('path'),crypto=require('crypto'),{spawn}=require('child_process'),readline=require('readline'),
    D=require('../PCGameRuntime/WebKitGuestEngine/WineWindowD3DStartup.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
const root=path.resolve(__dirname,'..'),q=path.resolve(process.argv[2]),tool=path.resolve(process.argv[3]),output=path.resolve(process.argv[4]),
    fixture=path.join(root,'PCGameRuntime/Fixtures/jit-free-wine-d3d'),expected=JSON.parse(fs.readFileSync(path.join(fixture,'expected.json'))),
    pins={},paths={},hash=b=>crypto.createHash('sha256').update(b).digest('hex');
for(const [name,pin] of Object.entries(expected.sha256))if(name.endsWith('.dll') || ['d3d-main.exe','apiset.bin'].includes(name)) {
    const key=path.basename(name);if(pins[key])throw Error('Duplicate pinned D3D name');
    pins[key]=pin;paths[key]=path.join(fixture,name);
}
for(const name of ['c_1252.nls','c_437.nls','l_intl.nls','locale.nls','sortdefault.nls','normnfc.nls','c_20127.nls']) {
    paths[name]=path.join(q,name);pins[name]=hash(fs.readFileSync(paths[name]));
}
paths['d3d-main.exe']=path.resolve(process.argv[6]);pins['d3d-main.exe']=hash(fs.readFileSync(paths['d3d-main.exe']));
const native=spawn(tool,[],{stdio:['pipe','pipe','pipe']}),waiting=[];let stderr='',report;
const fileNative=spawn(path.resolve(process.argv[5]),[fixture],{stdio:['pipe','pipe','pipe']}),fileWaiting=[];let fileStderr='';
fileNative.stderr.on('data',b=>fileStderr+=b);readline.createInterface({input:fileNative.stdout}).on('line',line=> {
    const pending=fileWaiting.shift();if(!pending)return;
    try{pending.resolve(JSON.parse(line));}catch(error){pending.reject(error);}
});
const fileExit=new Promise((resolve,reject)=>{fileNative.on('error',reject);fileNative.on('exit',code=>{
    for(const pending of fileWaiting)pending.reject(Error('Native read-only file host exited'));resolve(code);
});});
native.stderr.on('data',b=>stderr+=b);readline.createInterface({input:native.stdout}).on('line',line=> {
    const pending=waiting.shift();if(!pending)return;
    try{pending.resolve(JSON.parse(line));}catch(error){pending.reject(error);}
});
const exit=new Promise((resolve,reject)=>{native.on('error',reject);native.on('exit',code=>{
    for(const pending of waiting)pending.reject(Error('Native Metal host exited'));resolve(code);
});});
const metal=request=>new Promise((resolve,reject)=> {
    waiting.push({resolve,reject});native.stdin.write((typeof request==='string'?request:JSON.stringify(request))+'\n');
});
async function transport(request) {
    const r=request.state.registers.map(s=>BigInt('0x'+s)),n=Number(r[0]);
    if(n===0x7fff0010)return metal(request);
    if([6,15,51,61,85].includes(n))return new Promise((resolve,reject)=> {
        fileWaiting.push({resolve,reject});fileNative.stdin.write(JSON.stringify(request)+'\n');
    });
    const addresses=[r[10],...(n===0x31 && r[2]?[r[2]]:[])];
    if(![0x31,0x5a].includes(n) || request.version!==1 || request.input.length ||
        request.output.length!==addresses.length || !request.output.every((o,i)=>o.size===8 &&
            o.address===addresses[i].toString(16).padStart(16,'0')))throw Error('Unexpected host diagnostic service');
    const value=n===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
    return {version:1,id:request.id,handled:true,result:'0000000000000000',output:request.output.map((o,i)=>
        ({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:value))}))};
}
(async()=> {
    report=await D.run(name=>new Uint8Array(fs.readFileSync(paths[name])),transport,{pins});
    report.diagnosticSources={};
    for(const name of ['WineWindowD3DStartup.js','WindowsCallbacks.js','WindowsWindows.js','X64Wasm.js','WindowsRuntime.js','WindowsProcess.js','WindowsThreads.js','WindowsUser.js','WindowsMetal.js','WindowsRenderCommands.js','WinePreloadedLoader.js'])
        report.diagnosticSources[name]=hash(fs.readFileSync(path.join(root,'PCGameRuntime/WebKitGuestEngine',name)));
    report.nativeMetalStats=await metal('stats');
})().catch(error=> {report={passed:false,error:String(error)};process.exitCode=1;}).finally(async()=> {
    native.stdin.end();report.nativeHostExit=await exit;
    fileNative.stdin.end();report.nativeFileHostExit=await fileExit;
    try{report.nativeFileStats=JSON.parse(fileStderr.trim());}catch(_){report.nativeFileSanitizerOutput=fileStderr;}
    try{report.nativeFinalStats=JSON.parse(stderr.trim());}catch(_){report.nativeSanitizerOutput=stderr;}
    fs.mkdirSync(path.dirname(output),{recursive:true});fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');
    console.log(JSON.stringify({passed:report.passed,error:report.error,originalClient:report.originalClient,
        elapsedMs:report.elapsedMs,nativeLibraryErrors:report.nativeMetalStats?.nativeLibraryErrors}));
});
