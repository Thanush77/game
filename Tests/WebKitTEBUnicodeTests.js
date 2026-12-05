// Actual Wine ANSI conversion, main/worker ownership and full scratch extent.
'use strict';
const fs=require('fs'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
    T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js');
(async()=>{let checks=0;const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},root='PCGameRuntime/Fixtures/jit-free-wine-process/',
    names=['process-main.exe','ntdll.dll','kernelbase.dll','kernel32.dll'],nlsRoot='ThirdParty/downloads/madeira/wine/nls/',
    p=new P.WindowsProcess({modules:names.map(name=>({name,bytes:new Uint8Array(fs.readFileSync(root+name))})),main:names[0],
        preinitialized:names.slice(1),nls:{ansi:new Uint8Array(fs.readFileSync(nlsRoot+'c_1252.nls')),
            oem:new Uint8Array(fs.readFileSync(nlsRoot+'c_437.nls')),case:new Uint8Array(fs.readFileSync(nlsRoot+'l_intl.nls'))}}).prepare(),m=p.memory;
    p.installUnixBridge();await p.initializeNls();
    const address=p.resolve('ntdll.dll','RtlAnsiStringToUnicodeString'),scratch=0x7300e000n;
    const shape=teb=>{
        const v=new DataView(m.read(teb+0x1258n,16).buffer);
        check(v.getUint16(2,true)===522&&v.getBigUint64(8,true)===teb+0x1268n,'Exact native TEB scratch capacity and private address');
    };
    shape(0x72000000n);
    async function convert(teb,bytes) {
        const d=new Uint8Array(16),v=new DataView(d.buffer);v.setUint16(0,bytes.length,true);v.setUint16(2,bytes.length+1,true);v.setBigUint64(8,scratch+32n,true);
        m.writeLoader(scratch,d);m.writeLoader(scratch+32n,[...bytes,0]);
        const regs=Array(16).fill(0n),rsp=0x7ffff0ffd8n,end=0x71000ff0n;regs[1]=teb+0x1258n;regs[2]=scratch;regs[4]=rsp;
        m.writeLoader(rsp,W.wordBytes(end));m.setState({rip:address,registers:regs,gsBase:teb});
        const r=await new W.RegionRunner(m,{returnAddress:end,wineGate:0x71000100n,service:g=>p.service(g),budget:10000}).run();
        check(r.returned,'Original RtlAnsiStringToUnicodeString returns normally');return r.value;
    }
    const original=[...Buffer.from('C:\\game\\socialclub.dll'),0xe9];
    check(await convert(0x72000000n,original)===0n,'Original Wine ANSI path conversion succeeds before file access');
    check(new TextDecoder('utf-16le').decode(m.read(0x72001268n,original.length*2))==='C:\\game\\socialclub.dllé','Actual CP1252 conversion and path bytes');
    const parent=m.read(0x72001258n,16+522),s=new T.WindowsScheduler(p);p.scheduler=s;
    s.threads.push({kind:'thread',id:p.threadId,teb:0x72000000n});
    const worker=s.create(address,scratch);shape(worker.teb);
    check(m.read(worker.teb+0x1268n,522).every(b=>b===0),'Worker scratch has no inherited parent filename');
    check(await convert(worker.teb,[65,66,67])===0n,'Original Wine conversion uses worker GS/TEB');
    check(m.read(0x72001258n,16+522).every((v,i)=>v===parent[i]),'Worker conversion preserves every parent descriptor/buffer byte');
    check(new TextDecoder('utf-16le').decode(m.read(worker.teb+0x1268n,8))==='ABC\0','Worker receives its own terminated output');
    check(await convert(worker.teb,Array(260).fill(88))===0n,'Complete 260-character path fits with its terminator');
    check(m.read(worker.teb+0x1268n+520n,2).every(b=>b===0),'Exact last scratch WCHAR contains the terminator');
    check(await convert(worker.teb,Array(261).fill(89))===0x80000005n,'Overlong ANSI input retains genuine Wine buffer-overflow result');
    p.close();check(m.usage().mappedBytes===0,'All main/worker scratch mappings retire');
    console.log(JSON.stringify({passed:true,checks,originalWineANSIConversion:true,privateWorkerTEB:true,gtaVTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
