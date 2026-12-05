/* Owned, cooperative Windows child processes. Each executable has a separate
 * Wasm address space. Handles refer only to processes that actually exist;
 * creation, suspension, completion and failure never imply a game frame.
 * This bounded mode does not implement handle inheritance or remote injection.
 */
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsChildProcesses=api;
})(globalThis,function(E,W){'use strict';
const FIRST=0x5b100000n,LAST=FIRST+0x100000n,CURRENT=(1n<<64n)-1n,
    COUNTS=new Map([[0x89,11],[0x52,2],[0x19,5],[0x25,5],[0x3f,5],[4,3],[15,1],[0x2c,2]]),
    DENIED=0xc0000022,INVALID_CID=0xc000000b,TYPE_MISMATCH=0xc0000024;
class Failure extends Error{constructor(status){super('Child NTSTATUS '+status.toString(16));this.status=status;}}
class ProcessExit extends Error{constructor(p,code){super('Guest process '+p.processId+' exited with '+code);this.processId=p.processId;this.exitCode=code;}}
const fail=n=>{throw new Failure(n);},view=b=>new DataView(b.buffer,b.byteOffset,b.byteLength),
    word=n=>W.wordBytes(BigInt(n)),round=n=>Math.ceil(n/4096)*4096;
class ChildProcesses {
    constructor({createProcess,runProcess,maximumProcesses=4,waitLimitMs=60000}={}){
        if(typeof createProcess!=='function'||typeof runProcess!=='function'||!Number.isInteger(maximumProcesses)||maximumProcesses<2||maximumProcesses>4||
            !Number.isInteger(waitLimitMs)||waitLimitMs<1||waitLimitMs>60000)throw Error('Bounded real child process factories required');
        this.createProcess=createProcess;this.runProcess=runProcess;this.maximumProcesses=maximumProcesses;this.waitLimitMs=waitLimitMs;
        this.records=new Map();this.bindings=new Map();this.nextId=2000n;this.calls=[];this.closed=false;this.creating=0;
    }
    bind(p,parentId=0n){
        if(this.closed||p.state!=='prepared'||p.busy||this.records.size>=this.maximumProcesses||this.records.has(p.processId))
            throw Error('Idle uniquely owned child address space required');
        const record={process:p,parentId,state:'ready',suspendCount:0,exitCode:null,error:null,execution:null,created:BigInt(Date.now())*10000n+116444736000000000n},
            b={p,m:p.memory,channel:new E.HostCallChannel(p.memory),handles:new Map(),next:FIRST,record};
        this.records.set(p.processId,record);this.bindings.set(p,b);return record;
    }
    owns(h){return h>=FIRST&&h<LAST;}
    supports(p,n){const b=this.bindings.get(p),h=b?.m.state().registers[10];return !!b&&(n===0x89||
        n===0x2c&&(h===0n||h===CURRENT)||COUNTS.has(n)&&this.owns(h));}
    cell(b,address,size,permission=E.READ){try{if(!address)fail(W.NT.ACCESS_VIOLATION);return b.m.read(address,size,permission);}
        catch(e){if(e instanceof Failure)throw e;fail(W.NT.ACCESS_VIOLATION);}}
    distinct(b,outputs,inputs=[]){for(let i=0;i<outputs.length;i++){
        const a=outputs[i];if(!a.size)continue;this.cell(b,a.address,a.size,E.WRITE);
        for(const c of [...outputs.slice(0,i),...inputs])if(a.address<c.address+BigInt(c.size)&&c.address<a.address+BigInt(a.size))fail(W.NT.INVALID_PARAMETER);
    }}
    attributes(b,address){if(!address)return [];const v=view(this.cell(b,address,48));
        if(v.getUint32(0,true)!==48)fail(W.NT.INVALID_PARAMETER);
        if(v.getBigUint64(8,true)||v.getBigUint64(16,true)||v.getBigUint64(32,true)||v.getBigUint64(40,true)||v.getUint32(24,true))fail(W.NT.NOT_SUPPORTED);
        return [{address,size:48}];}
    decode(b,a){
        const processFlags=Number(a[6]&0xffffffffn),threadFlags=Number(a[7]&0xffffffffn),
            processAccess=Number(a[2]&0xffffffffn),threadAccess=Number(a[3]&0xffffffffn);
        if(processFlags||threadFlags&~1||processAccess&~0x1fffff||threadAccess&~0x1fffff)fail(W.NT.NOT_SUPPORTED);
        const base=a[8],v=view(this.cell(b,base,0x90)),normal=!!(v.getUint32(8,true)&1),
            inputs=[{address:base,size:0x90},...this.attributes(b,a[4]),...this.attributes(b,a[5])],
            outputs=[{address:a[0],size:8,kind:'process'},{address:a[1],size:8,kind:'thread'}];
        // This pinned Wine Unix implementation does not read or publish
        // PS_CREATE_INFO. Preserve that contract; do not fabricate its state.
        const string=at=>{const length=v.getUint16(at,true),maximum=v.getUint16(at+2,true),raw=v.getBigUint64(at+8,true),pointer=normal?raw:base+raw;
            if(length>maximum||length%2||length>2048)fail(W.NT.INVALID_PARAMETER);
            if(!length)return '';const bytes=this.cell(b,pointer,length);inputs.push({address:pointer,size:length});
            const text=new TextDecoder('utf-16le').decode(bytes);if(text.includes('\0'))fail(W.NT.INVALID_PARAMETER);return text;};
        const imagePath=string(0x60),currentDirectory=string(0x38),commandLine=string(0x70),
            path=s=>/^C:\\/i.test(s)&&s.length<=1023&&!/[\x00-\x1f/*?"<>|]/.test(s)&&
                s.slice(3).split('\\').every((part,i,list)=>(!part&&i===list.length-1)||!!part&&part!=='.'&&part!=='..'&&!part.includes(':'));
        if(!path(imagePath)||!path(currentDirectory))fail(W.NT.INVALID_PARAMETER);
        let main;try{main=W.moduleName(imagePath.split('\\').at(-1));}catch(_){fail(W.NT.INVALID_PARAMETER);}
        if(!main.endsWith('.exe'))fail(W.NT.INVALID_PARAMETER);
        // Inheriting a console or foreign standard-handle table is outside
        // this mode. A zero/invalid standard handle requires no object copy.
        for(const at of [0x10,0x20,0x28,0x30])if(![0n,CURRENT].includes(v.getBigUint64(at,true)))fail(W.NT.NOT_SUPPORTED);
        let environment=new Uint8Array([0,0,0,0]),env=v.getBigUint64(0x80,true);
        if(env){env=normal?env:base+env;const bytes=[];let ended=false;
            for(let i=0;i<32768;i+=2){const pair=this.cell(b,env+BigInt(i),2);bytes.push(...pair);
                if(i>=2&&!pair[0]&&!pair[1]&&!bytes[i-2]&&!bytes[i-1]){ended=true;break;}}
            if(!ended)fail(W.NT.NOT_SUPPORTED);environment=Uint8Array.from(bytes);inputs.push({address:env,size:bytes.length});}
        if(a[10]){const length=view(this.cell(b,a[10],8)).getBigUint64(0,true);
            if(length<8n||length>168n||(length-8n)%32n)fail(W.NT.INVALID_PARAMETER);
            const d=view(this.cell(b,a[10],Number(length))),seen=new Set();inputs.push({address:a[10],size:Number(length)});
            for(let at=8;at<Number(length);at+=32){const type=d.getBigUint64(at,true),size=d.getBigUint64(at+8,true),address=d.getBigUint64(at+16,true),ret=d.getBigUint64(at+24,true);
                if(seen.has(type))fail(W.NT.INVALID_PARAMETER);seen.add(type);
                if(type===0x20005n){if(size>2056n||size%2n)fail(W.NT.INVALID_PARAMETER);const bytes=this.cell(b,address,Number(size));
                    inputs.push({address,size:Number(size)});if(new TextDecoder('utf-16le').decode(bytes).toLowerCase()!==('\\??\\'+imagePath).toLowerCase())fail(W.NT.INVALID_PARAMETER);}
                else if(type===0x10003n||type===6n||type===0x10004n){const capacity=type===0x10003n?16:type===6n?64:8;
                    outputs.push({address,size:Number(size<BigInt(capacity)?size:BigInt(capacity)),kind:type===0x10003n?'clientId':type===6n?'imageInfo':'teb'});
                    if(ret)outputs.push({address:ret,size:8,kind:'length',value:BigInt(Math.min(Number(size),capacity))});}
                else fail(W.NT.NOT_SUPPORTED);
            }}
        this.distinct(b,outputs,inputs);return {main,imagePath,currentDirectory,commandLine,environment,threadFlags,processAccess,threadAccess,outputs};
    }
    async guarded(b,operation){const before=b.m.saveContext(),generation=b.m.generation,owner={};b.m.assertMutable();b.m.hostPending=owner;
        try{const result=await operation();const bytes=new Uint8Array(b.m.memory.buffer);
            if(b.m.hostPending!==owner||b.m.generation!==generation||!before.core.every((v,i)=>bytes[i]===v)||
                !before.xmm.every((v,i)=>bytes[E.ABI.xmm+i]===v))throw Error('Parent context changed during child service');return result;
        }finally{if(b.m.hostPending===owner)b.m.hostPending=null;}}
    imageInfo(p){const image=p.modules.get(p.main).image,nt=image.u32(60),o=nt+24,b=new Uint8Array(64),d=view(b);
        d.setBigUint64(0,image.base+BigInt(image.entry),true);d.setBigUint64(16,image.u64(o+72),true);d.setBigUint64(24,image.u64(o+80),true);
        d.setUint32(32,image.u16(o+68),true);d.setUint16(36,image.u16(o+50),true);d.setUint16(38,image.u16(o+48),true);
        d.setUint16(40,image.u16(o+40),true);d.setUint16(42,image.u16(o+42),true);d.setUint16(44,image.characteristics,true);
        d.setUint16(46,image.u16(o+70),true);d.setUint16(48,0x8664,true);d.setUint8(50,image.sections.some(s=>s.permissions&E.EXEC)?1:0);
        d.setUint8(51,image.base!==image.preferredBase?4:0);d.setUint32(52,image.u32(o+104),true);d.setUint32(56,image.sourceLength,true);d.setUint32(60,image.u32(o+64),true);return b;
    }
    async create(b,a){const c=this.decode(b,a);
        if(this.records.size+this.creating>=this.maximumProcesses||b.handles.size>30||b.next+16n>=LAST)return W.NT.NO_MEMORY;
        let id=this.nextId;while(this.records.has(id)||[...this.records.values()].some(r=>r.process.threadId===id||r.process.processId===id+1n))id+=2n;
        this.nextId=id+2n;this.creating++;let p,r;
        try{
            p=await this.guarded(b,()=>this.createProcess({...c,outputs:undefined,processId:id,threadId:id+1n,parentProcess:b.p}));
            if(!p||p.memory===b.m||p.state!=='prepared'||p.busy||p.processId!==id||p.threadId!==id+1n||p.main!==c.main||
                p.imagePath.toLowerCase()!==c.imagePath.toLowerCase()||p.commandLine!==c.commandLine)throw Error('Child factory did not prepare the requested real executable');
            const allocation=p.vm.allocate(0n,BigInt(round(c.environment.length)),0x3000,4);
            p.memory.writeLoader(allocation.base,c.environment);p.memory.writeLoader(0x73004080n,word(allocation.base));
            p.memory.writeLoader(0x730043f0n,word(c.environment.length));
            r=this.bind(p,b.p.processId);r.state=c.threadFlags?'suspended':'ready';r.suspendCount=c.threadFlags?1:0;
            const processHandle=b.next,threadHandle=b.next+8n;b.next+=16n;
            b.handles.set(processHandle,{record:r,kind:'process',access:c.processAccess});b.handles.set(threadHandle,{record:r,kind:'thread',access:c.threadAccess});
            for(const output of c.outputs){const bytes=output.kind==='process'?word(processHandle):output.kind==='thread'?word(threadHandle):
                output.kind==='clientId'?Uint8Array.from([...word(id),...word(id+1n)]):output.kind==='teb'?word(0x72000000n):
                output.kind==='imageInfo'?this.imageInfo(p):word(output.value);if(output.size)b.m.writeLoader(output.address,bytes.slice(0,output.size));}
            if(!r.suspendCount)this.start(r);return 0;
        }catch(e){if(r){this.records.delete(p.processId);this.bindings.delete(p);}if(p&&!p.busy&&p.state!=='closed'){p.state='failed';p.close();}
            if(e instanceof Failure)return e.status;throw e;
        }finally{this.creating--;}
    }
    start(r){if(r.execution||r.suspendCount||r.state==='exited')return;r.state='running';
        r.execution=Promise.resolve().then(()=>this.runProcess(r.process)).then(result=>{
            const code=result?.exitCode??result?.value;if(typeof code!=='bigint'||r.process.busy)throw Error('Child did not finish with its real exit status');
            r.exitCode=code&0xffffffffn;r.state='exited';this.reclaimCompletedTranslations();return result;
        }).catch(e=>{if(e instanceof ProcessExit&&e.processId===r.process.processId){r.exitCode=e.exitCode;r.state='exited';this.reclaimCompletedTranslations();return {value:e.exitCode,terminatedByGuest:true};}
            r.error=String(e);const s=r.process.memory.state();r.fault={rip:s.rip.toString(16),number:(s.registers[0]&0xffffffffn).toString(16),address:s.faultAddress.toString(16),
                arguments:[10,2,8,9].map(i=>s.registers[i].toString(16))};
            r.fault.registers=s.registers.map(value=>value.toString(16));r.fault.stackCandidates=[];
            r.fault.mxcsr=s.mxcsr;
            r.fault.xmm=Array.from(s.xmm);
            if(e.schedulerState)r.fault.schedulerState=e.schedulerState;
            // Candidate return addresses are observations, not an unwind.
            // Preserve the actual failing state and every API result.
            try{const stack=new DataView(r.process.memory.read(s.registers[4],512).buffer);
                for(let at=0;at<512;at+=8){const address=stack.getBigUint64(at,true),module=[...r.process.modules.values()].find(v=>address>=v.image.base&&address<v.image.base+BigInt(v.image.mappedSize));
                    if(module)r.fault.stackCandidates.push({offset:at,module:module.name,rva:(address-module.image.base).toString(16)});}}
            catch(_){}
            r.fault.startupCalls=r.process.startup.calls.slice(-12);r.fault.display=r.process.display?.stats();
            r.fault.displayCalls=r.process.display?.calls.slice(-12);
            r.fault.ntdllDebugOutput=r.process.debugOutputSnapshot();
            r.fault.continuations=r.process.continuationSnapshot();
            // Observe the original guest call site without changing execution.
            try{const gate=s.rip===0x71000100n,returnAddress=new DataView(r.process.memory.read(s.registers[4]+(gate?8n:0n),8).buffer).getBigUint64(0,true),
                owner=[...r.process.modules.values()].find(v=>returnAddress>=v.image.base&&returnAddress<v.image.base+BigInt(v.image.mappedSize));
                r.fault.returnSite=owner?{module:owner.name,rva:(returnAddress-owner.image.base).toString(16)}:{address:returnAddress.toString(16)};
            }catch(_){}
            r.fault.access=s.faultAccess;
            const owner=[...r.process.modules.values()].find(v=>s.rip>=v.image.base&&s.rip<v.image.base+BigInt(v.image.mappedSize));
            if(owner)r.fault.module={name:owner.name,rva:(s.rip-owner.image.base).toString(16)};
            try{r.fault.bytes=Array.from(r.process.memory.read(s.rip,16));}catch(_){}
            const mapping=r.process.memory.mappingAt(s.faultAddress);
            if(mapping)r.fault.mapping={base:mapping.base.toString(16),size:mapping.size,permissions:mapping.permissions};
            r.fault.virtualMemoryCalls=r.process.vm.calls.slice(-16);
            // Copied scalar diagnostics survive child cleanup. Keep bounded
            // histories for the actual failed child, rather than only root
            // launcher statistics, without retaining its service instances.
            r.fault.metalCalls=r.process.metal?.calls.slice(-16).map(c=>({...c}));
            r.fault.iosDisplayCalls=r.process.metal?.calls.filter(c=>c.kind==='ios-display').slice(-16).map(c=>({...c}));
            r.fault.displayTopology=r.process.user?.stats().displayTopology;
            r.state='failed';if(!r.process.busy)r.process.state='failed';this.reclaimCompletedTranslations();});
    }
    reclaimCompletedTranslations(){
        for(const r of this.records.values())if(['exited','failed'].includes(r.state)&&!r.process.busy&&!r.process.memory.hostPending){
            // Exit metadata and readable address spaces remain available to
            // existing process handles. Completed executors will never use
            // their compiled regions again; retain no Wasm code cache.
            const caches=new Set([r.process.procedureCache,r.process.scheduler?.cache].filter(Boolean));
            for(const cache of caches){r.reclaimedCompiledBlocks=(r.reclaimedCompiledBlocks||0)+cache.size;cache.clear();}
        }
    }
    retireExitedRoot(){
        const record=[...this.records.values()].find(r=>!r.parentId),p=record?.process;
        if(!p||record.state!=='exited'||p.busy||p.memory.hostPending||p.state==='closed')return null;
        // Exit metadata stays on the real process object. Its owned handles,
        // mappings and graphics resources no longer belong to a live process.
        // Failed diagnostic children retain their addresses for inspection.
        const bytes=p.memory.memory.buffer.byteLength,
            image=p.modules.get(p.main).image;record.startAddress=image.base+BigInt(image.entry);
        p.windows?.close();p.userCallbacks?.close();p.close();
        this.bindings.get(p).handles.clear();record.retiredAddressSpaceBytes=bytes;
        return {processId:String(p.processId),releasedBackingBytes:bytes-p.memory.memory.buffer.byteLength,
            retainedBackingBytes:p.memory.memory.buffer.byteLength,exitCode:String(record.exitCode)};
    }
    handle(b,h,kind,right=0){const o=b.handles.get(h);if(!o)fail(W.NT.INVALID_HANDLE);if(kind&&o.kind!==kind)fail(TYPE_MISMATCH);
        if(right&&(o.access&right)!==right)fail(DENIED);return o;}
    async operate(b,n,a){
        if(n===0x89)return this.create(b,a);
        if(n===0x2c){
            if(a[0]!==0n&&a[0]!==CURRENT)return W.NT.NOT_SUPPORTED; // Remote termination is not represented.
            const p=b.p,code=a[1]&0xffffffffn;
            if(a[0]===0n){
                // Wine's first ExitProcess call ends the other threads, but
                // lets this thread run LdrShutdownProcess before self-exit.
                for(const thread of p.scheduler?.threads||[])if(thread!==p.scheduler.current&&thread.state!=='exited')p.scheduler.finishThread(thread,code);
                return 0;
            }
            b.record.exitCode=code;b.record.state='exited';p.state='exited';
            for(const thread of p.scheduler?.threads||[])if(thread.state!=='exited')p.scheduler.finishThread(thread,code);
            throw new ProcessExit(p,code);
        }
        if(n===15){this.handle(b,a[0]);b.handles.delete(a[0]);return 0;}
        const o=this.handle(b,a[0]),r=o.record,p=r.process;
        if(n===0x52){this.handle(b,a[0],'thread',2);if(a[1])this.cell(b,a[1],4,E.WRITE);
            const previous=r.suspendCount;if(previous)r.suspendCount--;if(a[1])b.m.writeLoader(a[1],word(previous).slice(0,4));this.start(r);return 0;}
        if(n===4){this.handle(b,a[0],null,0x100000);if(a[1]&255n)return W.NT.NOT_SUPPORTED;
            const raw=a[2]?view(this.cell(b,a[2],8)).getBigInt64(0,true):null,start=performance.now(),
                due=raw===null?Infinity:raw<0n?start+Number(-raw)/10000:performance.now()+Number(raw-(BigInt(Date.now())*10000n+116444736000000000n))/10000;
            const status=()=>r.state==='exited'?0:r.state==='failed'?null:performance.now()>=due?0x102:undefined;
            if(status()!==undefined){if(status()===null)throw Error('Real child execution failed: '+r.error);return status();}
            return this.guarded(b,async()=>{while(status()===undefined){if(performance.now()-start>=this.waitLimitMs)throw Error('Real child wait exceeded the diagnostic deadline');await new Promise(resolve=>setTimeout(resolve,1));}
                if(status()===null)throw Error('Real child execution failed: '+r.error);return status();});}
        if(n===0x19||n===0x25){this.handle(b,a[0],n===0x19?'process':'thread');if(!(o.access&(n===0x19?0x1400:0x840)))return DENIED;
            const type=Number(a[1]&0xffffffffn),text=type===27?'\\??\\'+p.imagePath:p.imagePath,
                size=n===0x25?(type===0?48:type===9?8:0):(type===0?48:type===26?8:[27,43].includes(type)?16+(text.length+1)*2:0);
            if(!size)return W.NT.INVALID_INFO_CLASS;const length=Number(a[3]&0xffffffffn),outputs=[];
            if(length>=size)outputs.push({address:a[2],size});if(a[4])outputs.push({address:a[4],size:4});this.distinct(b,outputs);
            if(length<size){if(a[4])b.m.writeLoader(a[4],word(size).slice(0,4));return W.NT.INFO_LENGTH;}
            const bytes=new Uint8Array(size),d=view(bytes),exited=r.state==='exited';
            if(n===0x19&&type===0){d.setUint32(0,exited?Number(r.exitCode):0x103,true);d.setBigUint64(8,0x73000000n,true);d.setBigUint64(16,1n,true);
                d.setInt32(24,8,true);d.setBigUint64(32,p.processId,true);d.setBigUint64(40,r.parentId,true);}
            else if(n===0x25&&type===0){d.setUint32(0,exited?Number(r.exitCode):0x103,true);d.setBigUint64(8,0x72000000n,true);
                d.setBigUint64(16,p.processId,true);d.setBigUint64(24,p.threadId,true);d.setBigUint64(32,1n,true);d.setInt32(40,8,true);d.setInt32(44,8,true);}
            else if(n===0x25&&type===9)d.setBigUint64(0,r.startAddress??(p.modules.get(p.main).image.base+BigInt(p.modules.get(p.main).image.entry)),true);
            else if(type!==26){d.setUint16(0,text.length*2,true);d.setUint16(2,(text.length+1)*2,true);d.setBigUint64(8,a[2]+16n,true);
                for(let i=0;i<text.length;i++)d.setUint16(16+i*2,text.charCodeAt(i),true);}
            b.m.writeLoader(a[2],bytes);if(a[4])b.m.writeLoader(a[4],word(size).slice(0,4));return 0;}
        if(n===0x3f){this.handle(b,a[0],'process',0x10);if(a[3]>1048576n)return W.NT.NOT_SUPPORTED;
            const outputs=[{address:a[2],size:Number(a[3])}];if(a[4])outputs.push({address:a[4],size:8});this.distinct(b,outputs);
            let end=a[1];for(const mapping of p.memory.mappings.slice().sort((a,b)=>a.base<b.base?-1:1)){
                const last=mapping.base+BigInt(mapping.size);if(end>=last)continue;if(end<mapping.base||!(mapping.permissions&E.READ))break;
                end=last<a[1]+a[3]?last:a[1]+a[3];if(end===a[1]+a[3])break;}
            const count=Number(end-a[1]);if(count)b.m.writeLoader(a[2],p.memory.read(a[1],count));if(a[4])b.m.writeLoader(a[4],word(count));
            return count===Number(a[3])?0:0x8000000d;}
        return W.NT.NOT_SUPPORTED;
    }
    async call(p,gate){const b=this.bindings.get(p);if(!b||this.closed)throw Error('Owned child service binding required');
        const n=Number(b.m.state().registers[0]&0xffffffffn),boundary=b.channel.begin(gate),decoded=W.ntArguments(b.m,COUNTS.get(n),gate);
        let status;try{status=await this.operate(b,n,decoded.args);}catch(e){if(!(e instanceof Failure))throw e;status=e.status;}
        if(!Number.isInteger(status)||status<0||status>0xffffffff)throw Error('Invalid real child status');
        this.calls.push({processId:String(p.processId),number:n,status});return b.channel.finish(boundary,BigInt(status));
    }
    stats(){return {processes:this.records.size,handles:[...this.bindings.values()].reduce((n,b)=>n+b.handles.size,0),
        children:[...this.records.values()].filter(r=>r.parentId).map(r=>({processId:String(r.process.processId),parentId:String(r.parentId),
            main:r.process.main,state:r.state,suspended:r.suspendCount,exitCode:r.exitCode===null?null:String(r.exitCode),error:r.error,fault:r.fault||null,
            reclaimedCompiledBlocks:r.reclaimedCompiledBlocks||0,retiredAddressSpaceBytes:r.retiredAddressSpaceBytes||0}))};}
    async settle(){for(;;){this.reclaimCompletedTranslations();const active=[...this.records.values()].filter(r=>r.execution&&r.state==='running');if(!active.length)return;
        await Promise.all(active.map(r=>r.execution));}}
    async close(){if(this.creating||[...this.records.values()].some(r=>!r.parentId&&r.process.busy))throw Error('Cannot close executing root processes');
        await Promise.all([...this.records.values()].map(r=>r.execution));
        if([...this.records.values()].some(r=>r.process.busy))throw Error('Child executor has not released its context');
        for(const r of this.records.values())if(r.parentId&&r.process.state!=='closed'){if(r.process.state==='running')r.process.state='failed';r.process.close();}
        for(const b of this.bindings.values())b.handles.clear();this.records.clear();this.bindings.clear();this.closed=true;}
}
return {ChildProcesses,ProcessExit};});
