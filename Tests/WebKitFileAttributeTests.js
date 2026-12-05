/* Copied NtQueryAttributesFile declarations through original Wine wrappers.
 * An optional native transport checks the real sandbox sample and missing
 * file; adversarial cases use an explicitly simulated metadata host. */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'):root.PCWindowsWasm);
    if(node) {
        module.exports=api;
        if(require.main===module)api.run().then(report=>console.log(JSON.stringify(report))).catch(error=>{
            console.error(error.stack);process.exitCode=1;
        });
    } else root.PCWindowsFileAttributeTests=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(E,W) {
    'use strict';
    const CODE=0x70000000n,STACK=0x72000000n,TABLE=0x74000000n,WRITE_ONLY=0x75000000n,
        SHARED=0x7ffe0000n,GATE=CODE+0x100n,END=CODE+0xff0n,OBJECT=TABLE,STRING=TABLE+0x100n,
        PATH=TABLE+0x200n,OUTPUT=TABLE+0x1000n,MISSING=0x79000000n,MAX=(1n<<64n)-1n;
    const hex=value=>value.toString(16).padStart(16,'0'),same=(a,b)=>a.length===b.length && a.every((v,i)=>v===b[i]),
        utf16=value=>Uint8Array.from(Array.from({length:value.length},(_,i)=>
            [value.charCodeAt(i)&255,value.charCodeAt(i)>>8]).flat());
    async function run(resource,nativeTransport=null) {
        if(nativeTransport!==null && typeof nativeTransport!=='function')throw Error('Optional native metadata transport must be callable');
        const started=performance.now();let checks=0,originalCalls=0,hostRequests=0,metadataQueries=0,nativeRequests=0;
        const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},routes=[];
        const input=new Uint8Array(resource?await resource('ntdll.dll'):require('fs').readFileSync(
            require('path').join(__dirname,'../PCGameRuntime/Fixtures/jit-free-wine-d3d/windows/system32/ntdll.dll')));
        const image=new W.PortableImage(input),entry=image.export('NtQueryAttributesFile'),raw=image.raw(Number(entry-image.base),8);
        check(input[raw]===0x4c && input[raw+1]===0x8b && input[raw+2]===0xd1 && input[raw+3]===0xb8 &&
            new DataView(input.buffer,input.byteOffset+raw+4,4).getUint32(0,true)===0x3d,
            'Original pinned NTDLL NtQueryAttributesFile opcode and syscall ID');
        for(const wineGate of [false,true]) {
            const memory=new E.GuestMemory(512);image.map(memory);
            memory.map(CODE,4096,E.READ|E.EXEC,new Uint8Array(4096).fill(0xc3));
            // Only the return slot exists. A mistaken 5+ argument declaration
            // cannot read Win64 home space or a synthetic NT argument stack.
            const rsp=STACK+8n;memory.map(rsp,8,E.READ|E.WRITE,W.wordBytes(END));
            memory.map(TABLE,8192,E.READ|E.WRITE);
            memory.map(WRITE_ONLY,48,E.WRITE,new Uint8Array(48).fill(0xa5));
            const shared=new Uint8Array(8192);shared[0x308]=wineGate?1:0;shared.set(W.wordBytes(GATE),0x1000);
            memory.map(SHARED,8192,E.READ,shared);
            if(wineGate)memory.map(STACK,8,E.READ|E.WRITE);
            const expectedMetadata=new Uint8Array(40),metadataView=new DataView(expectedMetadata.buffer);
            for(let i=0;i<4;i++)metadataView.setBigUint64(i*8,0x01da123456780000n+BigInt(i),true);
            metadataView.setUint32(32,0x20,true);
            let closed=false,forcedStatus=0,malformedReply=null,lastRequest=null,lastQueries=0,nativeMode=false;
            const requests=[];
            const transport=async request=> {
                hostRequests++;requests.push(request);lastRequest=request;
                const result=status=>({version:1,id:request.id,handled:true,result:hex(BigInt(status)),
                    output:request.output.map(r=>({address:r.address,bytes:status?[]:Array.from(expectedMetadata)}))});
                if(!request.input.length && !request.output.length) {
                    if(nativeTransport){nativeRequests++;return nativeTransport(request);}
                    return result(W.NT.ACCESS_VIOLATION);
                }
                if(closed)return result(W.NT.INVALID_HANDLE);
                if(malformedReply)return malformedReply(request,result(0));
                lastQueries++;metadataQueries++;
                if(nativeTransport && nativeMode){nativeRequests++;return nativeTransport(request);}
                return result(forcedStatus);
            };
            const service=new W.NTFileServices(memory,transport),runner=new W.RegionRunner(memory,
                {returnAddress:END,wineGate:wineGate?GATE:null,service:g=>service.call(g),budget:1000,timeoutMs:5000});
            const descriptor=({path='\\??\\C:\\sample.bin',name=STRING,buffer=PATH,length,maxLength,object=OBJECT}={})=> {
                const nameBytes=utf16(path),oa=new Uint8Array(48),us=new Uint8Array(16),v=new DataView(oa.buffer),u=new DataView(us.buffer);
                v.setUint32(0,48,true);v.setBigUint64(16,name,true);v.setUint32(24,0x40,true);
                u.setUint16(0,length===undefined?nameBytes.length:length,true);
                u.setUint16(2,maxLength===undefined?nameBytes.length:maxLength,true);u.setBigUint64(8,buffer,true);
                memory.writeLoader(OBJECT,oa);memory.writeLoader(STRING,us);memory.writeLoader(PATH,nameBytes);
                memory.writeLoader(OUTPUT,new Uint8Array(48).fill(0xa5));
                return {object,oa,us,nameBytes};
            };
            const invoke=async(object=OBJECT,output=OUTPUT)=> {
                const registers=Array(16).fill(0n);registers[4]=rsp;registers[1]=object;registers[2]=output;
                registers[8]=MAX;registers[9]=MAX;memory.writeLoader(rsp,W.wordBytes(END));
                memory.setState({rip:entry,registers});
                const result=await runner.run();
                if(!result.returned || result.hostCalls!==1 || memory.state().registers[4]!==rsp+8n)
                    throw Error('Original two-argument metadata wrapper failed to return with one host call and restored stack');
                originalCalls++;return Number(result.value);
            };
            const rejected=async({prepare=()=>descriptor(),object=OBJECT,output=OUTPUT,label})=> {
                prepare();const before=memory.read(OUTPUT,48),beforeRequests=requests.length,beforeQueries=lastQueries;
                const status=await invoke(object,output);
                check(status===W.NT.ACCESS_VIOLATION && requests.length===beforeRequests+1 &&
                    !lastRequest.input.length && !lastRequest.output.length && lastQueries===beforeQueries &&
                    same(memory.read(OUTPUT,48),before),'Invalid '+label+' transfers no guest bytes or outputs and performs no metadata query');
            };
            const validMetadata=bytes=> {
                if(!nativeTransport)return same(bytes,expectedMetadata);
                const v=new DataView(bytes.buffer),attributes=v.getUint32(32,true);
                return [0,8,16,24].every(i=>v.getBigUint64(i,true)>0n) && !!(attributes&0x80) && !(attributes&0x10) &&
                    bytes.slice(36).every(b=>b===0);
            };
            nativeMode=true;
            const valid=descriptor();check(await invoke()===0,'Original metadata wrapper succeeds on '+(wineGate?'Wine dispatcher':'SYSCALL'));
            check(lastRequest.input.length===3 && lastRequest.input.map(r=>r.address).join(',')===[OBJECT,STRING,PATH].map(hex).join(',') &&
                lastRequest.input.every((r,i)=>same(r.bytes,[valid.oa,valid.us,valid.nameBytes][i])) &&
                lastRequest.output.length===1 && lastRequest.output[0].address===hex(OUTPUT) &&
                lastRequest.output[0].size===40 && lastRequest.output[0].partial===true,
                'Exact copied OBJECT_ATTRIBUTES48, UNICODE_STRING16, bounded path and partial FILE_BASIC_INFORMATION40; no stack input');
            check(validMetadata(memory.read(OUTPUT,40)) && memory.read(OUTPUT+40n,8).every(b=>b===0xa5) &&
                same(memory.read(OBJECT,48),valid.oa) && same(memory.read(STRING,16),valid.us) && same(memory.read(PATH,valid.nameBytes.length),valid.nameBytes),
                'Metadata publication touches exactly 40 output bytes and preserves all inputs');
            memory.writeLoader(PATH,[0x5a,0]);check(lastRequest.input[2].bytes[0]===valid.nameBytes[0],
                'Previously copied path snapshot does not alias mutable guest storage');
            descriptor();check(await invoke(OBJECT,WRITE_ONLY)===0 &&
                validMetadata(memory.read(WRITE_ONLY,40,E.WRITE)) && memory.read(WRITE_ONLY+40n,8,E.WRITE).every(b=>b===0xa5),
                'Write-only output is accepted without reading its contents or changing its tail');
            nativeMode=false;
            const unicode=descriptor({path:'\\??\\C:\\caf\u00e9-\ud83d\ude97.bin'});
            check(await invoke()===0 && same(lastRequest.input[2].bytes,unicode.nameBytes) &&
                lastRequest.input[2].bytes.length==='\\??\\C:\\caf\u00e9-\ud83d\ude97.bin'.length*2,
                'Copied UTF16 path retains accented characters and both non-BMP surrogate code units');
            const long=descriptor({path:'x'.repeat(1024)});check(await invoke()===0 && lastRequest.input[2].bytes.length===2048 &&
                same(lastRequest.input[2].bytes,long.nameBytes),'Exact 2048-byte filename bound succeeds');
            for(const status of [0xc0000034,W.NT.NOT_SUPPORTED]) {
                descriptor({path:status===0xc0000034?'\\??\\C:\\not-present.bin':'\\??\\C:\\sample.bin'});
                forcedStatus=status;nativeMode=status===0xc0000034;
                check(await invoke()===status && memory.read(OUTPUT,48).every(b=>b===0xa5),
                    'Native metadata status failure leaves all 40 output bytes and tail untouched');
            }
            forcedStatus=0;nativeMode=false;
            for(const [label,object,output] of [['NULL object',0n,OUTPUT],['unmapped object',MISSING,OUTPUT],
                ['misaligned object',OBJECT+1n,OUTPUT],['overflowing object',MAX-7n,OUTPUT],
                ['NULL output',OBJECT,0n],['unmapped output',OBJECT,MISSING],['misaligned output',OBJECT,OUTPUT+1n],
                ['overflowing output',OBJECT,MAX-7n],['truncated object',TABLE+8192n-40n,OUTPUT],
                ['truncated output',OBJECT,TABLE+8192n-32n],['output aliases object',OBJECT,OBJECT],
                ['output aliases string',OBJECT,STRING],['output aliases filename',OBJECT,PATH]])
                await rejected({label,object,output});
            memory.protectRange(OUTPUT,40,E.READ);await rejected({label:'read-only output'});memory.protectRange(OUTPUT,40,E.READ|E.WRITE);
            for(const [label,options] of [['NULL string',{name:0n}],['unmapped string',{name:MISSING}],
                ['misaligned string',{name:STRING+1n}],['empty filename',{length:0}],['odd filename',{length:3}],
                ['filename exceeds maximum',{length:8,maxLength:6}],['filename exceeds bound',{length:2050,maxLength:2050}],
                ['unmapped filename',{buffer:MISSING}],['overflowing filename',{buffer:MAX-3n}],
                ['misaligned filename',{buffer:PATH+1n}],['truncated string',{name:TABLE+8192n-8n}],
                ['truncated filename',{buffer:TABLE+8192n-8n}],['filename overlaps object',{buffer:OBJECT}],
                ['filename overlaps string',{buffer:STRING}]])
                await rejected({label,prepare:()=>descriptor(options)});
            await rejected({label:'overlapping object and valid Unicode descriptor',prepare:()=>{
                descriptor({name:OBJECT+24n});const us=new Uint8Array(16),v=new DataView(us.buffer);
                v.setUint16(0,2,true);v.setUint16(2,2,true);v.setBigUint64(8,PATH,true);
                memory.writeLoader(OBJECT+24n,us);
            }});
            descriptor();memory.protectRange(STRING,16,E.WRITE);await rejected({label:'write-only Unicode descriptor'});
            memory.protectRange(STRING,16,E.READ|E.WRITE);
            descriptor();malformedReply=(request,reply)=>({...reply,output:[{address:hex(OUTPUT),bytes:Array(41).fill(0x11)}]});
            let failed=false;try{await invoke();}catch(_){failed=true;}
            check(failed && memory.read(OUTPUT,48).every(b=>b===0xa5) && !memory.hostPending,
                'Oversized native metadata reply fails atomically and releases the pending boundary');malformedReply=null;
            descriptor();closed=true;check(await invoke()===W.NT.INVALID_HANDLE && memory.read(OUTPUT,48).every(b=>b===0xa5),
                'Closed simulated host rejects query without publishing output or allocating a file handle');
            check(service.calls.every(c=>c.number===0x3d && c.kind===(wineGate?'wine-nt':'syscall')) &&
                requests.every(r=>r.kind===(wineGate?'wine-nt':'syscall') && BigInt('0x'+r.state.registers[0])===0x3dn),
                'Original syscall and shared-user-data routes preserve the actual syscall ID and route');
            for(const mapping of memory.mappings.slice())memory.unmap(mapping.base);
            check(memory.usage().mappedBytes===0 && !memory.hostPending,'Original image and copied declaration storage are fully released');
            routes.push(wineGate?'original NTDLL Wine dispatcher':'original NTDLL SYSCALL');
        }
        return {passed:true,checks,originalCalls,hostRequests,metadataQueries,nativeRequests,routes,originalNTDLL:true,
            argumentCount:2,stackInput:false,inputBytes:[48,16,'bounded UTF16 <= 2048'],outputBytes:40,
            writeOnlyOutput:true,atomicFailures:true,simulatedMetadataHost:true,nativeFileAdapter:!!nativeTransport,
            graphicsQualified:false,gtaVTested:false,elapsedMs:performance.now()-started};
    }
    return {run};
});
