'use strict';
const fs=require('fs'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
(async()=>{let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},root='PCGameRuntime/Fixtures/jit-free-wine-process/',
    names=['process-main.exe','ntdll.dll','kernelbase.dll','kernel32.dll'],modules=names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))})),
    config={modules,main:'process-main.exe',preinitialized:names.slice(1)},readString=(p,at)=>{
        const d=new DataView(p.memory.read(at,16).buffer);return new TextDecoder('utf-16le').decode(p.memory.read(d.getBigUint64(8,true),d.getUint16(0,true)));};
for(const options of [{},{imagePath:'C:\\game\\process-main.exe',currentDirectory:'C:\\game'},{imagePath:'C:\\ゲーム\\process-main.exe',currentDirectory:'C:\\ゲーム\\'}]) {
    const p=new P.WindowsProcess({...config,...options}).prepare(),m=p.memory;
    check(readString(p,0x73004060n)===(options.imagePath||'C:\\process-main.exe'),'Image path uses exact caller-owned path');
    const expected=options.currentDirectory?options.currentDirectory.replace(/\\?$/,'\\'):'C:\\';
    check(readString(p,0x73004038n)===expected,'Current directory is a bounded DOS directory with trailing separator');
    let dispatches=0;const address=p.resolve('ntdll.dll','RtlGetCurrentDirectory_U');p.traceDispatch=s=>{if(s.rip===address)dispatches++;};
    const result=await p.procedure(address,[1024n,0x7300e000n]);
    const returned=expected.length===3?expected:expected.slice(0,-1);
    check(result===BigInt(returned.length*2),'Original Wine preserves the root separator and trims a nested directory separator');
    const actual=new TextDecoder('utf-16le').decode(m.read(0x7300e000n,Number(result)));
    check(actual===returned,'Original Wine observes the selected game working directory');
    check(dispatches===1,'Read-only diagnostic observes actual procedure dispatch');p.close();
    check(m.usage().mappedBytes===0,'Process paths do not retain guest mappings');
}
for(const key of ['imagePath','currentDirectory'])for(const value of [null,42,'','game','D:\\game','C:/game','C:\\..\\game','C:\\game\\.','C:\\game\0','C:\\a:b','C:\\a\\\\b','C:\\'+'a'.repeat(1024)]) {
    if(key==='imagePath'&&value===null)continue;let failed=false;
    try{new P.WindowsProcess({...config,[key]:value});}catch(_){failed=true;}check(failed,'Malformed owned process path rejected');
}
console.log(JSON.stringify({passed:true,checks,originalWineCurrentDirectory:true,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
