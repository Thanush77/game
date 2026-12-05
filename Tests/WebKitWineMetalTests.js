/* End-to-end original Wine CRT/DXMT startup through copied WebKit messages. */
(async function() {
    'use strict';
    const node=typeof process!=='undefined' && process.versions?.node,
        S=node?require('../PCGameRuntime/WebKitGuestEngine/WineMetalStartup.js'):PCWineMetalStartup,
        report={scope:'original Wine/DXMT WebKit integration witness',passed:false,renderedFrame:false,gtaVTested:false},
        resource=async name=>node?new Uint8Array(require('fs').readFileSync(require('path').join(process.argv[2],name))):
            new Uint8Array(await(await fetch(name)).arrayBuffer());
    let child,waiting=[],ended,transport,checks=0;
    const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
    if(node) {
        if(!process.argv[3] || !process.argv[4])throw Error('Fixture folder, native host tool and output required');
        child=require('child_process').spawn(process.argv[3],[],{stdio:['pipe','pipe','pipe']});
        let stderr='';child.stderr.on('data',b=>stderr+=b);
        require('readline').createInterface({input:child.stdout}).on('line',line=>{
            const next=waiting.shift();if(!next)return;
            try{const reply=JSON.parse(line);if(reply.rejected)next.reject(Error('Native declaration rejected'));else next.resolve(reply);}
            catch(error){next.reject(error);}
        });
        ended=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>{
            for(const pending of waiting)pending.reject(Error('Native host exited '+code));waiting=[];resolve({code,stderr});});});
        const send=request=>new Promise((resolve,reject)=>{waiting.push({resolve,reject});child.stdin.write(
            typeof request==='string'?request+'\n':JSON.stringify(request)+'\n');});
        transport=request=>{
            if(typeof request==='string' || BigInt('0x'+request.state.registers[0])===0x7fff0010n)return send(request);
            const n=BigInt('0x'+request.state.registers[0]);if(n!==0x31n && n!==0x5an)throw Error('Unsupported Node host operation');
            const value=n===0x31n?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
            return Promise.resolve({version:1,id:request.id,handled:true,result:'0000000000000000',output:request.output.map((r,i)=>
                ({address:r.address,bytes:Array.from({length:8},(_,b)=>Number((i?10000000n:value)>>BigInt(b*8)&255n))}))});
        };
        report.clockProvider='actual Node host clocks; native Wine clocks are qualified separately in WebKit';
    } else {transport=request=>window.webkit.messageHandlers.hostService.postMessage(request);report.nativeWineClocks=true;}
    try {
        const regs=Array(16).fill('0000000000000000');regs[0]='000000007fff0010';regs[2]='0000000000000004';regs[8]='0000000000002000';regs[10]='5043474d4554414c';
        const template={version:1,id:1,kind:'syscall',state:{registers:regs},
            input:[{address:'0000000000002000',bytes:Array(8).fill(0)}],output:[{address:'0000000000002000',size:8}]};
        const defects=[r=>r.id=0,r=>r.kind='wine-nt',r=>r.state.registers[10]='0000000000000000',
            r=>r.state.registers[2]='000000000000ffff',r=>r.input[0].bytes.push(0),r=>r.input[0].bytes[0]=-1,
            r=>r.output[0].size=9,r=>r.output[0].address='0000000000002001',r=>r.output[0].partial=true,
            r=>r.input[0].address='0000000000002001',r=>r.input[0].bytes[0]=1.5];
        for(const defect of defects) {
            const r=JSON.parse(JSON.stringify(template));defect(r);let rejected=false;
            try{await transport(r);}catch(_){rejected=true;}check(rejected,'Malformed Metal declaration reached native work');
        }
        const word=x=>Array.from({length:8},(_,i)=>Number(BigInt(x)>>BigInt(i*8)&255n));
        const texture=JSON.parse(JSON.stringify(template));texture.state.registers[2]='0000000000000015';
        texture.input=[{address:'0000000000002000',bytes:[...word(0),...word(0x3000),...word(0)]},
            {address:'0000000000003000',bytes:Array(48).fill(0)}];
        texture.output=[{address:'0000000000002010',size:8},{address:'0000000000003024',size:12}];
        for(const defect of [r=>r.input[1].bytes.pop(),r=>r.input[1].address='0000000000003001',
            r=>r.output[1].size=8,r=>r.output[1].address='0000000000003025',r=>r.output.reverse(),r=>r.output[1].partial=true]) {
            const r=JSON.parse(JSON.stringify(texture));defect(r);let rejected=false;
            try{await transport(r);}catch(_){rejected=true;}check(rejected,'Malformed texture declaration reached native work');
        }
        const render=JSON.parse(JSON.stringify(texture));render.state.registers[2]='0000000000000020';
        render.input[1].bytes=Array(664).fill(0);render.output.pop();
        for(const defect of [r=>r.input[1].bytes.pop(),r=>r.input[1].address='0000000000003001']) {
            const r=JSON.parse(JSON.stringify(render));defect(r);let rejected=false;
            try{await transport(r);}catch(_){rejected=true;}check(rejected,'Malformed render declaration reached native work');
        }
        for(const [op,size] of [[29,32],[34,168]]) {
            const pipeline=JSON.parse(JSON.stringify(render));pipeline.state.registers[2]=op.toString(16).padStart(16,'0');
            pipeline.input[0].bytes.push(...word(0));pipeline.input[1].bytes=Array(size).fill(0);pipeline.output[0].size=16;
            for(const defect of [r=>r.input[1].bytes.pop(),r=>r.output[0].size=8,
                r=>r.input[1].address='0000000000003001']) {
                const r=JSON.parse(JSON.stringify(pipeline));defect(r);let rejected=false;
                try{await transport(r);}catch(_){rejected=true;}check(rejected,'Malformed pipeline declaration reached native work');
            }
        }
        const pool=JSON.parse(JSON.stringify(template));pool.state.registers[2]='000000000000000a';pool.state.gsBase='wrong';
        let badThreadRejected=false;try{await transport(pool);}catch(_){badThreadRejected=true;}
        check(badThreadRejected,'Malformed guest pool identity reaches no native work');
        for(const [op,size] of [[19,32],[20,16]]) {
            const state=JSON.parse(JSON.stringify(texture));state.state.registers[2]=op.toString(16).padStart(16,'0');
            state.input[1].bytes=Array(size).fill(0);
            if(op===19){state.output[1].address='0000000000003018';state.output[1].size=8;}else state.output.pop();
            for(const defect of [r=>r.input[1].bytes.pop(),r=>r.output[0].address='0000000000002011']) {
                const r=JSON.parse(JSON.stringify(state));defect(r);let rejected=false;
                try{await transport(r);}catch(_){rejected=true;}check(rejected,'Malformed sampler/depth declaration reaches no native work');
            }
        }
        const buffer=JSON.parse(JSON.stringify(texture));buffer.state.registers[2]='0000000000000012';
        buffer.input[1].bytes=[...word(32),...word(0x101),...word(0x4000),...word(0)];
        buffer.input.push({address:'0000000000004000',bytes:Array(32).fill(0)});
        buffer.output[1]={address:'0000000000003018',size:8};
        for(const defect of [r=>r.input[2].bytes.pop(),r=>r.input[2].address='0000000000004001',r=>r.output[1].size=16]) {
            const r=JSON.parse(JSON.stringify(buffer));defect(r);let rejected=false;
            try{await transport(r);}catch(_){rejected=true;}check(rejected,'Malformed buffer backing reaches no native work');
        }
        const version=JSON.parse(JSON.stringify(template));version.state.registers[2]='000000000000006f';version.input[0].bytes=Array(24).fill(0);version.output[0].size=24;
        for(const defect of [r=>r.input[0].bytes.pop(),r=>r.output[0].size=16,r=>r.output[0].address='0000000000002008']) {
            const r=JSON.parse(JSON.stringify(version));defect(r);let rejected=false;
            try{await transport(r);}catch(_){rejected=true;}check(rejected,'Malformed OS-version declaration reached native work');
        }
        const E=node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):PCX64Wasm,
            M=node?require('../PCGameRuntime/WebKitGuestEngine/WindowsMetal.js'):PCWindowsMetal,
            memory=new E.GuestMemory(),base=0x5000n,desc=0x7000n;
        memory.map(base,4096,3,[...word(0),...word(desc),...word(0)]);memory.map(desc,4096,3);
        const service=new M.MetalServices(memory,()=>{throw Error('Preflight must not invoke native work');}),plan=service.plan(21,base);
        check(plan.input.length===2 && plan.input[1].size===48 && plan.output.length===2 &&
            plan.output[1].address===desc+36n && plan.output[1].size===12,'Texture descriptor input and secondary output are declared exactly');
        memory.protect(desc,E.READ);let rejected=false;try{service.plan(21,base);}catch(_){rejected=true;}
        check(rejected,'Read-only texture output rejects before native work');memory.protect(desc,3);
        memory.writeLoader(base+8n,word(base));rejected=false;try{service.plan(21,base);}catch(_){rejected=true;}
        check(rejected,'Overlapping texture descriptor cannot alias its arguments');memory.writeLoader(base+8n,word(desc));
        check(service.plan(32,base).input[1].size===664 && service.plan(32,base).output.length===1,'Render pass snapshot is bounded');
        memory.unmap(desc);rejected=false;try{service.plan(32,base);}catch(_){rejected=true;}
        check(rejected,'Unmapped render pass rejects before native work');
        memory.map(desc,4096,3);
        for(const [op,size] of [[29,32],[34,168]]) {
            check(service.plan(op,base).input[1].size===size && service.plan(op,base).output[0].size===16,
                'Pipeline descriptor and both outputs are complete snapshots');
            memory.protect(base,E.READ);rejected=false;try{service.plan(op,base);}catch(_){rejected=true;}
            check(rejected,'Read-only pipeline output prevents compilation');memory.protect(base,3);
            memory.protect(desc,E.WRITE);rejected=false;try{service.plan(op,base);}catch(_){rejected=true;}
            check(rejected,'Unreadable pipeline descriptor prevents compilation');memory.protect(desc,3);
        }
        memory.unmap(desc);
        for(const op of [5,6,49,50,51,52,125]) {
            const size=[49,51].includes(op)?24:16,offset=size-8;memory.writeLoader(base+8n,word(1));
            const query=service.plan(op,base);check(query.input.length===1 && query.input[0].size===size && query.output.length===1 &&
                query.output[0].address===base+BigInt(offset) && query.output[0].size===8,'Exact copied device-query layout '+op);
        }
        const versionPlan=service.plan(111,base);
        check(versionPlan.input.length===1 && versionPlan.input[0].size===24 && versionPlan.output[0].address===base &&
            versionPlan.output[0].size===24,'OS version declares all three complete native words');
        for(const [op,invalid] of [[49,0x100000000n],[51,256n]]) {
            memory.writeLoader(base+8n,word(invalid));rejected=false;try{service.plan(op,base);}catch(_){rejected=true;}
            check(rejected,'Out-of-domain device query rejects before native work');
        }
        memory.writeLoader(base+8n,word(1));memory.protect(base,E.READ);
        for(const op of [5,6,49,50,51,52,125]) {
            rejected=false;try{service.plan(op,base);}catch(_){rejected=true;}check(rejected,'Read-only device output rejects before native work');
        }
        rejected=false;try{service.plan(111,base);}catch(_){rejected=true;}check(rejected,'Read-only OS-version output is rejected before native work');
        memory.unmap(base);
        if(node)check((await transport('stats')).totalCalls===0,'Rejected declarations have no provider side effects');
        report.integration=await S.run(resource,transport);check(report.integration.passed,'Original Wine/DXMT integration');
        check(report.integration.computePipelineCreated && report.integration.threadOwnedPools && report.integration.gpuEventValue===7 &&
            report.integration.startupResourceFactories && report.integration.mutableBufferSynchronization===false,
            'Original factories create a real pipeline and signal a real GPU event through nested guest pools');
        const bulk=new E.GuestMemory(),bulkParam=0x60000000n,bulkData=bulkParam+4096n,payload=131072,
            pattern=Uint8Array.from({length:payload},(_,i)=>(i*29+7)&255),bulkService=new M.MetalServices(bulk,transport);
        bulk.map(0x140000000n,4096,E.READ|E.EXEC,[0x0f,5,0xc3]);bulk.map(bulkParam,4096,3);bulk.map(bulkData,payload,E.READ,pattern);
        const bulkCall=async(op,bytes)=> {
            bulk.writeLoader(bulkParam,bytes);const registers=Array(16).fill(0n);registers[0]=0x7fff0010n;registers[10]=M.TOKEN;registers[2]=BigInt(op);registers[8]=bulkParam;
            bulk.setState({rip:0x140000000n,registers});const region=await E.compile(bulk,0x140000000n,[0x0f,5,0xc3]);
            check(region.run(1)===E.STATUS.HOST_CALL,'Bulk transfer begins at a real original host boundary');return bulkService.call();
        };
        // A distinct test address space uses an explicit fresh native session
        // request range after the original process has completely finished.
        bulkService.channel.sequence=1000000;
        check((await bulkCall(114,[...word(bulkData),...word(payload),...word(0)])).registers[0]===0n,
            'Actual native dispatch storage accepts a shader-sized payload above 64 KiB');
        const storage=new DataView(bulk.read(bulkParam+16n,8).buffer).getBigUint64(0,true);
        check(storage!==0n,'Native bulk transfer returns an owned opaque object');
        check((await bulkCall(1,word(storage))).registers[0]===0n,'Native bulk object releases normally');bulkService.close();
        report.bulkShaderTransfer={bytes:payload,nativeOwnedStorage:true};
        if(node) {
            report.nativeMetalStats=await transport('stats');const s=report.nativeMetalStats;
            const metadata=report.integration.deviceMetadata,evidence=s.deviceEvidence;
            check(evidence && metadata.registryID===evidence.registryID && metadata.workingSet===evidence.workingSet &&
                metadata.bc===Number(evidence.bc) && metadata.unified===Number(evidence.unified) &&
                ['families','samples'].every(key=>Object.keys(metadata[key]).every(k=>metadata[key][k]===Number(evidence[key][k]))) &&
                metadata.osVersion.every((v,i)=>v===evidence.osVersion[i]),
                'Original Windows device queries match independent public Metal readback');
            check(s.liveHandles===0 && s.nativeReferences===0 && s.libraryDataBytes===0,'Native resource ownership released');
            check(s.rejectedHandles===0 && s.rejectedPointers===0 && s.rejectedCodes===0 && s.providerFailures===0 &&
                s.nativeLibraryErrors===0 && s.cleanupFailures===0,'Native bridge rejected no valid workload calls');
            check(s.libraryCreateCalls===2 && s.functionCreateCalls===3 && s.dispatchDataCalls===3 &&
                s.queueCreateCalls===3 && s.commandBufferCalls===3 && s.commitCalls===3 && s.lastCommandBufferStatus===4 &&
                s.poolsCreated===2 && s.poolsDrained===2 && s.computePipelineCreateCalls===1 && !s.nativeComputePipelineErrors &&
                s.sharedEventCreateCalls===1 && s.sharedEventValueCalls===2 && s.signalEventCalls===1 &&
                s.samplerCreateCalls===1 && s.depthStencilCreateCalls===1 && s.bufferCreateCalls===1 &&
                s.bufferUploadCalls===1 && s.bufferUploadedBytes===65536 && !s.bufferDataBytes && s.compilerHintCalls===1 &&
                s.textureCreateCalls===1 && s.renderEncoderCalls===1 && s.endEncodingCalls===1 && s.clearReadbackCalls===1 && !s.clearReadbackFailures,
                'Genuine shader factories and real GPU command completion');
            check(s.clearEvidence?.status===0 && s.clearEvidence?.width===16 && s.clearEvidence?.height===16 &&
                s.clearEvidence?.rgbaBytes===1024 && s.clearEvidence?.redPixels===256 && s.clearEvidence?.nativeReadback===true,
                'Every GPU-rendered RGBA pixel matches the requested clear');
        }
        report.passed=true;
    } catch(error) {
        report.error=String(error);report.stack=error.stack;report.stages=error.startupStages;
        if(error.guestState)report.guestState=JSON.parse(JSON.stringify(error.guestState,(_,v)=>typeof v==='bigint'?v.toString(16):v));
    } finally {
        report.checks=checks;
        if(node) {
            child.stdin.end();const result=await ended;report.nativeHostExit=result.code;
            try{report.nativeFinalStats=JSON.parse(result.stderr.trim());}catch(_){report.passed=false;report.nativeSanitizerOutput=result.stderr;}
            if(result.code || report.nativeFinalStats?.cleanupFailures || report.nativeFinalStats?.nativeReferences)report.passed=false;
            require('fs').writeFileSync(process.argv[4],JSON.stringify(report,null,2)+'\n');
            console.log(JSON.stringify({passed:report.passed,error:report.error,checks,stages:report.integration?.stages}));
            if(!report.passed)process.exitCode=1;
        } else window.webkit.messageHandlers.result.postMessage(JSON.stringify(report));
    }
})().catch(error=>{
    const report={passed:false,error:String(error),stack:error.stack};
    if(typeof process!=='undefined'){console.error(JSON.stringify(report));process.exitCode=1;}
    else window.webkit.messageHandlers.result.postMessage(JSON.stringify(report));
});
