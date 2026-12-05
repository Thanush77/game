/* Standalone component tests, runnable in Node or a public WKWebView harness.
 * No native upload, GPU completion, GTA execution or performance is claimed.
 */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/MetalProducerBuffers.js'):root.PCMetalProducerBuffers);
    if(node) {
        module.exports=api;
        if(require.main===module)api.run().then(r=>{process.stdout.write(JSON.stringify(r)+'\n');if(!r.passed)process.exitCode=1;})
            .catch(e=>{process.stderr.write(String(e.stack||e)+'\n');process.exitCode=1;});
    } else root.PCWebKitProducerBufferPlanTests=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(E,B) {
    'use strict';
    const PARAM=0x100000n,DATA=0x200000n,CODE=0x400000n,DEVICE=0x111n,OTHER_DEVICE=0x222n,COMMAND=0x333n,
        TOKEN='independent-process-A';
    const word=x=> {const b=new Uint8Array(8);new DataView(b.buffer).setBigUint64(0,x,true);return b;};
    async function run() {
        let checks=0;const groups=[],failures=[];
        const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
        const throws=(fn,message,fragment=null)=> {
            let error=null;try{fn();}catch(e){error=e;}
            check(!!error && (!fragment || String(error).includes(fragment)),message+(error?' ['+error+']':''));
        };
        const group=async(name,body)=> {
            const before=checks;
            try{await body();}catch(error){failures.push({group:name,error:String(error),stack:error.stack});}
            groups.push({name,checks:checks-before});
        };
        function fixture(options={}) {
            const memory=new E.GuestMemory(512);memory.map(PARAM,4096,E.READ|E.WRITE,word(COMMAND));
            memory.map(DATA,65536,E.READ|E.WRITE,Uint8Array.from({length:65536},(_,i)=>(i*37+11)&255));
            const registry=new B.ProducerBufferPlans(memory,{processToken:TOKEN,...options});
            return {memory,registry};
        }
        const owned=(handle=0x1001n,address=DATA,length=64,device=DEVICE,revision=1)=>
            ({processToken:TOKEN,revision,handle,device,address,length,references:1,internalReferences:0});
        const authority=(producers=[],revision=1,device=DEVICE)=>
            ({processToken:TOKEN,revision,command:{handle:COMMAND,device,uncommitted:true},producers});
        const retired=(record,revision=record.revision)=>
            ({processToken:TOKEN,revision,handle:record.handle,device:record.device,retired:true,references:0,internalReferences:0});

        await group('registration requires native ownership and bounded RW guest backing',()=> {
            const {registry}=fixture();
            for(const change of [{processToken:'foreign'}, {revision:-1}, {handle:0n}, {handle:-1n}, {handle:1n<<64n},
                {device:0n},{handle:DEVICE},{address:0n},{address:(1n<<64n)-32n},{length:0},{length:1.5},
                {length:1024*1024+1},{references:0},{references:65},{references:1.5},{internalReferences:-1}])
                throws(()=>registry.registerOwned({...owned(),...change}),'invalid registration rejected atomically');
            check(!registry.usage().liveRecords && !registry.usage().recordedHandles,'failed registrations never acquire registry ownership');
            const record=owned();registry.registerOwned(record);
            throws(()=>registry.registerOwned(record),'duplicate live handle rejected');
            throws(()=>registry.registerOwned(owned(0x1002n,DATA+32n,64)),'overlapping producer rejected');
            throws(()=>registry.registerOwned(owned(0x1003n,DATA+32n,64,OTHER_DEVICE)),'cross-device aliases still rejected');
            check(registry.usage().liveRecords===1,'failed duplicate/alias registration preserves original record');registry.close();
        });
        await group('post-factory CPU writes are copied without stale creation bytes',()=> {
            const {memory,registry}=fixture(),record=owned();registry.registerOwned(record);
            memory.writeLoader(DATA,new Uint8Array(64));
            const plan=registry.planCommit(PARAM,authority([record]));
            check(plan.input.length===2 && plan.input[0].address===PARAM && plan.input[0].size===8 &&
                plan.input[1].address===DATA && plan.input[1].size===64,'commit input spans match command and original producer backing');
            check(plan.output.length===0 && plan.totalBytes===72,'commit has no guest output and precise byte accounting');
            check(plan.snapshots[1].bytes.every(b=>b===0),'post-factory memset copied current bytes');
            check(registry.validate(plan,1),'fresh plan validates');
            memory.writeLoader(DATA,Uint8Array.of(0x5a));
            check(plan.snapshots[1].bytes[0]===0,'plan evidence is an independent copy');
            throws(()=>registry.validate(plan,1),'changed CPU bytes invalidate delayed plan','changed');
            const fresh=registry.planCommit(PARAM,authority([record]));
            check(fresh.snapshots[1].bytes[0]===0x5a && registry.validate(fresh,1),'fresh plan captures subsequent legitimate CPU stores');
            fresh.snapshots[1].bytes[0]=0;
            check(registry.validate(fresh,1),'caller cannot poison private validation evidence by editing exposed bytes');registry.close();
        });
        await group('exact authoritative producer list and device isolation',()=> {
            const {registry}=fixture(),a=owned(),b=owned(0x1002n,DATA+128n,32),other=owned(0x1003n,DATA+256n,16,OTHER_DEVICE);
            registry.registerOwned(a);registry.registerOwned(b);registry.registerOwned(other);
            for(const list of [[a],[a,a],[a,other],[a,owned(0x999n,DATA+128n,32)],[a,{...b,length:31}],
                [a,{...b,address:DATA+129n}],[a,{...b,device:OTHER_DEVICE}],[a,{...b,references:0,internalReferences:0}]])
                throws(()=>registry.planCommit(PARAM,authority(list)),'mismatched authoritative list rejects before native work');
            const plan=registry.planCommit(PARAM,authority([b,a]));
            check(plan.input.length===3 && plan.input[1].address===a.address && plan.input[2].address===b.address,
                'every same-device producer included in deterministic handle order');
            check(!plan.input.some(r=>r.address===other.address),'other-device producer absent from commit');
            const otherPlan=registry.planCommit(PARAM,authority([other],1,OTHER_DEVICE));
            check(otherPlan.input.length===2 && otherPlan.input[1].address===other.address,'other native command selects only its device');
            registry.close();
        });
        await group('native internal leases survive zero explicit guest references',()=> {
            const {registry}=fixture(),record=owned();registry.registerOwned(record);
            const leased={...record,references:0,internalReferences:1};
            check(registry.planCommit(PARAM,authority([leased])).input.length===2,'native command/view lease retains registered producer');
            throws(()=>registry.retireAuthoritatively({...retired(record),internalReferences:1}),'cannot retire while native internal lease survives');
            throws(()=>registry.planCommit(PARAM,authority([])),'omitting a record is not guessed native retirement');
            registry.retireAuthoritatively(retired(record,2));
            check(!registry.usage().liveRecords && registry.planCommit(PARAM,authority([],2)).input.length===1,
                'terminal native retirement removes only the dead producer');
            throws(()=>registry.registerOwned({...record,revision:2}),'retired capability never revives');
            throws(()=>registry.retireAuthoritatively(retired(record,2)),'stale retirement rejected');registry.close();
        });
        await group('stale mapping and backing permissions fail before commit',()=> {
            for(const edit of ['unmap','remap-reused-linear','read-only','no-read','split-unmap']) {
                const {memory,registry}=fixture(),record=owned();registry.registerOwned(record);
                if(edit==='unmap')memory.unmap(DATA);
                if(edit==='remap-reused-linear') {
                    const before=memory.pointer(DATA);memory.unmap(DATA);memory.map(DATA,65536,E.READ|E.WRITE);
                    check(memory.pointer(DATA)===before,'fixture actually recycles original linear address');
                }
                if(edit==='read-only')memory.protect(DATA,E.READ);
                if(edit==='no-read')memory.protect(DATA,E.WRITE);
                if(edit==='split-unmap')memory.unmapRange(DATA+32n,16);
                throws(()=>registry.planCommit(PARAM,authority([record])),'stale/rights-changed backing rejected: '+edit);
                check(registry.usage().liveRecords===1,'failed plan never guesses native resource retirement');registry.close();
            }
        });
        await group('unrelated map addition and mapping fragmentation',()=> {
            const {memory,registry}=fixture(),record=owned();registry.registerOwned(record);
            memory.map(0x900000n,4096,E.READ|E.WRITE);
            check(registry.planCommit(PARAM,authority([record])).snapshots[1].bytes.length===64,
                'unrelated mapping addition does not invalidate producer');registry.close();
            const f=fixture();f.memory.unmap(DATA);f.memory.map(DATA,32,E.READ|E.WRITE,new Uint8Array(32).fill(7));
            f.memory.map(DATA+32n,32,E.READ|E.WRITE,new Uint8Array(32).fill(8));f.registry.registerOwned(record);
            const plan=f.registry.planCommit(PARAM,authority([record]));
            check(plan.snapshots[1].bytes.slice(0,32).every(b=>b===7) && plan.snapshots[1].bytes.slice(32).every(b=>b===8),
                'producer spans contiguous distinct checked mappings correctly');f.registry.close();
        });
        await group('command ownership, frame, aliases and read-only input',()=> {
            const {memory,registry}=fixture(),record=owned();registry.registerOwned(record);
            throws(()=>registry.planCommit(PARAM,{...authority([record]),command:{handle:COMMAND,device:DEVICE,uncommitted:false}}),
                'committed native command cannot plan a duplicate commit');
            throws(()=>registry.planCommit(PARAM,{...authority([record]),command:{handle:COMMAND+1n,device:DEVICE,uncommitted:true}}),
                'authoritative command must match actual guest argument');
            throws(()=>registry.planCommit(PARAM,{...authority([record]),processToken:'peer'}),'foreign process list rejected');
            throws(()=>registry.planCommit(0n,authority([record])),'NULL command argument rejected');
            throws(()=>registry.planCommit((1n<<64n)-4n,authority([record])),'wrapping command input rejected');
            throws(()=>registry.planCommit(PARAM+4092n,authority([record])),'short command input rejected');
            memory.writeLoader(DATA,word(COMMAND));
            throws(()=>registry.planCommit(DATA,authority([record])),'producer/argument alias rejected');
            memory.protect(PARAM,E.READ);
            // Existing mapping objects are conservatively invalidated by any
            // protectRange clone; a fresh registry explicitly registers after
            // this completed mapping change instead of pretending to track IDs.
            registry.close();const r=new B.ProducerBufferPlans(memory,{processToken:TOKEN});r.registerOwned(record);
            check(r.planCommit(PARAM,authority([record])).output.length===0,'read-only command argument needs no WRITE permission');r.close();
        });
        await group('strict count and byte budgets with no omitted backing',()=> {
            const {registry}=fixture({maximumProducerRanges:2,maximumTransferBytes:72});
            const a=owned(),b=owned(0x1002n,DATA+128n,16);registry.registerOwned(a);
            check(registry.planCommit(PARAM,authority([a])).totalBytes===72,'exact byte budget accepted');registry.registerOwned(b);
            throws(()=>registry.planCommit(PARAM,authority([a,b])),'one extra snapshot exceeds byte budget');registry.close();
            const f=fixture(),records=[];
            for(let i=0;i<16;i++){const r=owned(0x2000n+BigInt(i),DATA+BigInt(i*128),16);f.registry.registerOwned(r);records.push(r);}
            throws(()=>f.registry.planCommit(PARAM,authority(records)),'sixteen producer ranges exceed HostCallChannel fifteen plus argument cap');
            throws(()=>f.registry.planCommit(PARAM,authority(records.slice(0,15))),'cannot omit live sixteenth producer to fit budget');
            f.registry.retireAuthoritatively(retired(records[15],2));
            check(f.registry.planCommit(PARAM,authority(records.slice(0,15),2)).input.length===16,'fifteen producers plus command fits exact range cap');f.registry.close();
        });
        await group('registry ownership changes and native revisions invalidate old plans',()=> {
            const {registry}=fixture(),record=owned();registry.registerOwned(record);
            const plan=registry.planCommit(PARAM,authority([record],3));
            throws(()=>registry.planCommit(PARAM,authority([record],2)),'native revision cannot move backwards');
            throws(()=>registry.validate(plan,2),'caller must supply the plan native revision');
            throws(()=>registry.validate({input:plan.input},3),'forged or other-registry plans rejected');
            const second=owned(0x1002n,DATA+128n,32,DEVICE,4);registry.registerOwned(second);
            throws(()=>registry.validate(plan,3),'registration invalidates prior resource plan');
            const next=registry.planCommit(PARAM,authority([record,second],4));
            registry.retireAuthoritatively(retired(second,5));
            throws(()=>registry.validate(next,4),'retirement invalidates prior resource plan');registry.close();
        });
        await group('bounded lifetime history, close and pending host guard',()=> {
            const {memory,registry}=fixture({maximumRecords:1,maximumRecordedHandles:2}),a=owned(),b=owned(0x1002n,DATA+128n,16,DEVICE,2);
            registry.registerOwned(a);throws(()=>registry.registerOwned(b),'live record budget checked before registration');
            registry.retireAuthoritatively(retired(a,2));registry.registerOwned(b);registry.retireAuthoritatively(retired(b,3));
            throws(()=>registry.registerOwned(owned(0x1003n,DATA+256n,16,DEVICE,3)),'bounded terminal-handle history fails closed');
            check(!registry.usage().liveRecords && registry.usage().recordedHandles===2,'retired handles cannot exhaust unbounded memory');
            memory.hostPending={};throws(()=>registry.close(),'pending real host call blocks cleanup');delete memory.hostPending;
            registry.close();check(registry.usage().closed && !registry.usage().recordedHandles && !registry.usage().liveRecords,
                'component close clears every CPU-side registration and saved plan');
            throws(()=>registry.registerOwned(a),'closed registry rejects registration');throws(()=>registry.planCommit(PARAM,authority([])),
                'closed registry rejects planning');
            const f=fixture();f.registry.registerOwned(a);const plan=f.registry.planCommit(PARAM,authority([a]));f.memory.hostPending={};
            throws(()=>f.registry.planCommit(PARAM,authority([a])),'planning during host boundary rejected');
            throws(()=>f.registry.validate(plan,1),'validation during host boundary rejected');
            throws(()=>f.registry.retireAuthoritatively(retired(a)),'retirement during host boundary rejected');
            delete f.memory.hostPending;f.registry.close();
        });
        await group('configuration and native process isolation',()=> {
            const memory=new E.GuestMemory();
            for(const options of [{}, {processToken:''},{processToken:TOKEN,maximumBufferBytes:1024*1024+1},
                {processToken:TOKEN,maximumProducerRanges:16},{processToken:TOKEN,maximumTransferBytes:16*1024*1024+1},
                {processToken:TOKEN,maximumRecords:0},{processToken:TOKEN,maximumRecords:2,maximumRecordedHandles:1}])
                throws(()=>new B.ProducerBufferPlans(memory,options),'invalid bounded configuration rejected');
            const parent=fixture(),child=fixture();child.registry.close();
            child.registry=new B.ProducerBufferPlans(child.memory,{processToken:'independent-process-B'});
            const record=owned();parent.registry.registerOwned(record);
            throws(()=>child.registry.planCommit(PARAM,authority([record])),'peer cannot borrow parent process authority');
            check(!child.registry.usage().liveRecords && parent.registry.usage().liveRecords===1,'peer ownership table remains empty and independent');
            child.registry.close();check(parent.registry.planCommit(PARAM,authority([record])).input.length===2,'peer teardown preserves parent registry');
            parent.registry.close();
        });
        await group('planned spans pass existing HostCallChannel without simulated GPU work',async()=> {
            const {memory,registry}=fixture(),record=owned();registry.registerOwned(record);
            memory.map(CODE,4096,E.READ|E.EXEC,[0x0f,0x05]);memory.setState({rip:CODE});
            const region=await E.compile(memory,CODE,[0x0f,0x05]);
            check(region.run(1)===E.STATUS.HOST_CALL,'real authored CPU stops at original host boundary');
            const plan=registry.planCommit(PARAM,authority([record]));check(registry.validate(plan,1),'plan checked immediately before actual channel');
            let captured=null;
            const transport=async request=> {
                captured=request;check(!!memory.hostPending,'existing channel owns its actual pending boundary');
                throws(()=>registry.planCommit(PARAM,authority([record])),'pending channel prevents concurrent plan');
                return {version:1,id:request.id,handled:true,result:'0000000000000000',output:[]};
            };
            const channel=new E.HostCallChannel(memory,{maximumTransferBytes:16*1024*1024});
            await channel.invoke(transport,{input:plan.input,output:plan.output});
            check(captured.input.length===2 && captured.input[0].bytes.length===8 && captured.input[1].bytes.length===64,
                'existing HostCallChannel copies every planned span');
            check(captured.input[1].bytes.every((b,i)=>b===plan.snapshots[1].bytes[i]),'channel sees the same current CPU producer data');
            check(!memory.hostPending,'existing channel releases its actual pending boundary');registry.close();
        });
        return {passed:!failures.length,checks,groups,failures,
            scope:'Standalone native-authority producer snapshot PLAN only; no native upload, GPU writeback, GTA or FPS qualification',
            nativeIntegrated:false,physicalIPhoneTested:false,gtaVTested:false,gpuSynchronizationProven:false};
    }
    return {run};
});
