/* Cooperative NT threads for the bounded, preinitialized-service-DLL process.
 * One CPU executor; CPU/GPR/XMM/segment contexts are private per thread. This
 * does not implement Wine's RtlUserThreadStart/SEH/APCs or native parallelism.
 */
(function(root){
    'use strict';
    const E=typeof module!=='undefined' && module.exports?require('./X64Wasm.js'):root.PCX64Wasm,
        W=typeof module!=='undefined' && module.exports?require('./WindowsRuntime.js'):root.PCWindowsWasm;
    const {READ,WRITE,EXEC}=E,NT=W.NT,END=0x71000ff0n,GATE=0x71000100n,
        ARENA=0x76000000n,STRIDE=0x1000000n,CURRENT_PROCESS=(1n<<64n)-1n,CURRENT_THREAD=CURRENT_PROCESS-1n,
        HANDLE_PREFIX=0x60000000n,EPOCH=116444736000000000n;
    const IDS=Object.freeze({createEvent:0x48,setEvent:0x0e,resetEvent:0xd7,waitSingle:4,waitMultiple:0x5b,
        delay:0x34,createThread:0x85,terminateThread:0x53,resumeThread:0x52,yield:0x46,close:15,queryThread:0x25,
        alertMultiple:0x64,alertThread:0x67,waitAlert:0xff,setThreadInformation:0x0d,createSemaphore:0x83,releaseSemaphore:0x0a,openThread:0xb8,
        createMutant:0x7e,releaseMutant:0x20,queryMutant:0xc5,openDirectory:0x58});
    const COUNTS={72:5,14:2,215:2,4:3,91:5,52:2,133:11,83:2,82:2,70:0,15:1,37:5,100:4,103:1,255:2,13:4,131:5,10:3,184:4,126:4,32:2,197:5,88:3};
    class Failure extends Error {constructor(status){super('NTSTATUS '+status.toString(16));this.status=status;}}
    const fail=status=>{throw new Failure(status);},round=n=>Math.ceil(n/4096)*4096;
    class WindowsScheduler {
        constructor(process,{quantum=256,maximumThreads=8,maximumHandles=64,budget=1000000,timeoutMs=10000}={}) {
            if(!process || !(process.memory instanceof E.GuestMemory) || !Number.isInteger(quantum) || quantum<1 || quantum>2000 ||
                !Number.isInteger(maximumThreads) || maximumThreads<1 || maximumThreads>32 ||
                !Number.isInteger(maximumHandles) || maximumHandles<1 || maximumHandles>4096 ||
                !Number.isInteger(budget) || budget<1 || budget>10000000000 || !Number.isInteger(timeoutMs) || timeoutMs<1 || timeoutMs>60000)
                throw Error('Invalid bounded scheduler');
            this.process=process;this.memory=process.memory;this.quantum=quantum;this.maximumThreads=maximumThreads;this.maximumHandles=maximumHandles;
            // Keep all worker slots inside the already reserved128MiB arena.
            // Existing <=8-thread fixtures keep their original16MiB spacing;
            // larger bounded pools use4MiB slots, allocated only on creation.
            this.threadStride=maximumThreads<=8?STRIDE:0x400000n;
            this.budget=budget;this.timeoutMs=timeoutMs;this.channel=new E.HostCallChannel(this.memory);
            this.threads=[];this.nextThreadId=process.threadId+1n;this.objects=new Map();this.handleAccess=new Map();this.ownedMutants=new Set();this.nextHandle=HANDLE_PREFIX+8n;this.cache=new W.TranslationCache();
            this.handleActivity={published:0,closed:0,cleanupReleased:0,peak:0,byKind:{}};this.creationFailures=[];this.reusedThreadSlots=0;this.calls=[];this.switches=0;this.idleSleeps=0;this.retired=0;this.running=false;this.current=null;
        }
        canonicalHandle(handle){return BigInt.asUintN(32,handle);}
        owns(handle){const h=this.canonicalHandle(handle);return h>=HANDLE_PREFIX && h<HANDLE_PREFIX+0x100000n;}
        handlesCall(number){return this.running && (Object.values(IDS).includes(number) &&
            (number!==IDS.close || this.owns(this.memory.state().registers[10])));}
        cell(address,size,permission=WRITE) {
            try{if(!address)fail(NT.ACCESS_VIOLATION);return this.memory.read(address,size,permission);}
            catch(error){if(error instanceof Failure)throw error;fail(NT.ACCESS_VIOLATION);}
        }
        object(handle,kind=null,right=0) {
            const canonical=this.canonicalHandle(handle),obj=canonical===0xfffffffen?this.current:this.objects.get(canonical);
            if(!obj)fail(NT.INVALID_HANDLE);
            if(kind && obj.kind!==kind)fail(0xc0000024);
            if(right && (this.grantedAccess(handle,obj)&right)!==right)fail(0xc0000022);
            return obj;
        }
        grantedAccess(handle,object){const h=this.canonicalHandle(handle);return this.handleAccess.has(h)?this.handleAccess.get(h):object.access;}
        publishObject(object,access=null) {
            if(this.objects.size>=this.maximumHandles || this.nextHandle>=HANDLE_PREFIX+0x100000n)fail(NT.NO_MEMORY);
            const handle=this.nextHandle;this.nextHandle+=8n;this.objects.set(handle,object);
            if(access===null)object.handle=handle;else this.handleAccess.set(handle,access);
            const a=this.handleActivity;a.published++;a.peak=Math.max(a.peak,this.objects.size);a.byKind[object.kind]=(a.byKind[object.kind]||0)+1;
            return handle;
        }
        setupCall(thread,address,args) {
            const regs=Array(16).fill(0n),rsp=thread.stack+BigInt(thread.stackBytes)-40n,frame=new Uint8Array(40);frame.set(W.wordBytes(END));
            this.memory.writeLoader(rsp,frame);regs[4]=rsp;for(const [i,r] of [1,2,8,9].entries())regs[r]=args[i]||0n;
            this.memory.setState({rip:address,registers:regs,gsBase:thread.teb});thread.context=this.memory.saveContext();
        }
        threadTasks(reason) {
            const initialized=this.process.wineLoader?this.process.wineLoader.threadModules(reason):
                reason===2?this.process.order:this.process.initialized.slice().reverse();
            const records=initialized.filter(r=>r.name!==this.process.main),tasks=[];
            // Wine notifies initialized DLLs first, then the executable's TLS
            // callbacks for both thread attach and thread detach.
            records.push(this.process.modules.get(this.process.main));
            for(const r of records) {
                if(r.preinitialized)continue;
                if(r.tls)for(const callback of r.tls.callbacks)tasks.push({address:callback,args:[r.image.base,BigInt(reason),0n],module:r.name,kind:'TLS',reason});
                if(r.image.isDLL && r.image.entry)tasks.push({address:r.image.base+BigInt(r.image.entry),args:[r.image.base,BigInt(reason),0n],module:r.name,kind:'DllMain',reason});
            }
            return tasks;
        }
        nextTask(thread) {
            const task=thread.tasks.shift();
            if(!task){this.finishThread(thread,thread.exitCode||0n);return;}
            if(task.module)this.process.events.push({module:task.module,kind:task.kind,reason:task.reason,threadId:String(thread.id)});
            thread.phase=task.kind||'entry';this.setupCall(thread,task.address,task.args);thread.state='ready';
        }
        handleInventory() {
            const byKind={},unique=new Set(this.objects.values());
            for(const object of this.objects.values())byKind[object.kind]=(byKind[object.kind]||0)+1;
            return {live:this.objects.size,uniqueObjects:unique.size,aliases:this.objects.size-unique.size,byKind,
                activity:{...this.handleActivity,byKind:{...this.handleActivity.byKind}}};
        }
        recordCreationFailure(reason,details={}) {
            // Keep values only, never memory/CPU objects or compiled regions.
            const previous=this.creationFailures[this.creationFailures.length-1];
            if(previous&&previous.reason===reason&&previous.threadCount===this.threads.length){previous.count++;return;}
            if(this.creationFailures.length===8)this.creationFailures.shift();
            this.creationFailures.push({reason,count:1,threadCount:this.threads.length,maximumThreads:this.maximumThreads,maximumHandles:this.maximumHandles,
                objects:this.objects.size,handleInventory:this.handleInventory(),mappings:this.memory.mappings.length,...this.memory.usage(),...details});
        }
        canRecycle(thread,protectedRanges) {
            if(thread===this.current || thread.state!=='exited' || !Number.isInteger(thread.slot))return false;
            const end=thread.teb+this.threadStride;
            if(protectedRanges.some(r=>r.size&&r.address<end&&r.address+BigInt(r.size)>thread.teb))return false;
            return [this.process.user,this.process.windows,this.process.display,this.process.openGLBootstrap]
                .every(service=>!service || typeof service.canRetireThread==='function'&&service.canRetireThread(thread));
        }
        create(address,param,{suspended=false,access=0x1fffff,stackBytes=65536,protectedRanges=[]}={}) {
            const reuse=this.threads.length>=this.maximumThreads?this.threads.findIndex(t=>this.canRecycle(t,protectedRanges)):-1,
                previous=reuse<0?null:this.threads[reuse];
            if(this.threads.length>=this.maximumThreads && !previous || this.objects.size>=this.maximumHandles || this.nextHandle>=HANDLE_PREFIX+0x100000n){
                this.recordCreationFailure(this.threads.length>=this.maximumThreads?'thread-count':this.objects.size>=this.maximumHandles?'handle-count':'handle-arena');fail(NT.NO_MEMORY);
            }
            if(this.nextThreadId>0xffffffffn){this.recordCreationFailure('thread-id');fail(NT.NO_MEMORY);}
            if(!Number.isInteger(stackBytes) || stackBytes<65536 || stackBytes>0x100000 || stackBytes%4096)fail(NT.NOT_SUPPORTED);
            if(this.memory.pointer(address,EXEC)<0)fail(NT.ACCESS_VIOLATION);
            const index=previous?previous.slot:this.threads.length-1,stride=this.threadStride,base=ARENA+BigInt(index)*stride,
                thread={kind:'thread',access,id:this.nextThreadId,slot:index,teb:base,stack:base+stride-BigInt(stackBytes),stackBytes,
                    state:'ready',suspendCount:suspended?1:0,exitCode:null,wait:null,tasks:[],owner:null,startAddress:address};
            const initial=this.memory.read(0x72000000n,8192),teb=Uint8Array.from(initial),v=new DataView(teb.buffer);
            v.setBigUint64(8,thread.stack+BigInt(stackBytes),true);v.setBigUint64(16,thread.stack,true);v.setBigUint64(0x30,thread.teb,true);
            v.setBigUint64(0x48,thread.id,true);v.setBigUint64(0x58,base+0x5000n,true);v.setUint32(0x68,0,true);
            // Rebase and clear the per-thread ANSI-to-Unicode scratch space;
            // copying the parent's pointer aliases its transient filename.
            v.setUint16(0x1258,0,true);v.setUint16(0x125a,522,true);v.setBigUint64(0x1260,thread.teb+0x1268n,true);
            teb.fill(0,0x1268,0x1268+522);
            v.setBigUint64(0x2c8,base+0x4000n,true);v.setBigUint64(0x1478,thread.stack,true);
            v.setUint32(0x1250,0,true);teb.fill(0,0x1480,0x1680); // Private last-status and dynamic TLS slots.
            v.setBigUint64(0x1780,0n,true); // Expansion TLS belongs to this thread, never its parent's array.
            // COM's TLS data owns reference-counted interfaces and is freed by
            // combase!DllMain on thread detach. A worker must not release the
            // parent's apartment/context through an inherited pointer.
            v.setBigUint64(0x1758,0n,true);
            const activation=new Uint8Array(4096),av=new DataView(activation.buffer);
            av.setBigUint64(8,base+0x4008n,true);av.setBigUint64(16,base+0x4008n,true);av.setUint32(28,1,true);
            const vector=new Uint8Array(4096),vv=new DataView(vector.buffer);let size=0;
            for(const r of this.process.order)if(r.tls)size=Math.max(size,r.tls.offset+r.tls.size);
            const tls=new Uint8Array(round(Math.max(1,size)));
            if(base+0x6000n+BigInt(tls.length)>thread.stack){
                this.recordCreationFailure('thread-layout',{base:base.toString(16),stackBytes,tlsBytes:tls.length,stride:stride.toString(16)});fail(NT.NO_MEMORY);
            }
            for(const r of this.process.order)if(r.tls){tls.set(r.tls.template,r.tls.offset);vv.setBigUint64(r.tls.index*8,base+0x6000n+BigInt(r.tls.offset),true);}
            try{this.memory.mapMany([{address:base,size:8192,permissions:READ|WRITE,bytes:teb,owner:thread},
                {address:base+0x2000n,size:8192,permissions:READ|WRITE,owner:thread},
                {address:base+0x4000n,size:4096,permissions:READ|WRITE,bytes:activation,owner:thread},
                {address:base+0x5000n,size:4096,permissions:READ|WRITE,bytes:vector,owner:thread},
                {address:base+0x6000n,size:tls.length,permissions:READ|WRITE,bytes:tls,owner:thread},
                {address:thread.stack,size:stackBytes,permissions:READ|WRITE,owner:thread}],previous);}
            catch(error){
                const low=base,high=base+stride;
                this.recordCreationFailure('mapping',{message:String(error.message),base:base.toString(16),stackBytes,tlsBytes:tls.length,
                    nearbyMappings:this.memory.mappings.filter(m=>m.base<high&&m.base+BigInt(m.size)>low)
                        .slice(0,16).map(m=>({base:m.base.toString(16),bytes:m.size,ownerKind:m.owner?.kind||null})),
                    nearbyReservations:this.memory.virtualReservations.filter(r=>r.base<high&&r.end>low)
                        .slice(0,16).map(r=>({base:r.base.toString(16),end:r.end.toString(16)}))});
                fail(NT.NO_MEMORY);
            }
            const saved=this.memory.saveContext();
            thread.tasks=[...this.threadTasks(2),{address,args:[param],kind:'entry'}];this.nextTask(thread);
            this.memory.restoreContext(saved);if(suspended)thread.state='suspended';
            if(previous){
                for(const service of [this.process.user,this.process.windows,this.process.display,this.process.openGLBootstrap])service?.retireThread?.(previous);
                previous.context=null;previous.resourcesReleased=true;this.threads[reuse]=thread;this.reusedThreadSlots++;
            }else this.threads.push(thread);
            this.nextThreadId++;this.publishObject(thread);return thread;
        }
        finishThread(thread,code) {
            for(const object of this.ownedMutants)if(object.owner===thread.id){
                object.owner=null;object.count=0;object.abandoned=true;this.ownedMutants.delete(object);
            }
            thread.exitCode=code&0xffffffffn;thread.state='exited';thread.wait=null;thread.tasks=[];
        }
        timeout(address) {
            if(!address)return {relative:Infinity};
            const value=new DataView(this.cell(address,8,READ).buffer).getBigInt64(0,true);
            if(value===0x7fffffffffffffffn)return {relative:Infinity};
            return value<0n?{relative:performance.now()+Number(-value)/10000}:{absolute:value};
        }
        expired(time) {return time.absolute!==undefined?BigInt(Date.now())*10000n+EPOCH>=time.absolute:performance.now()>=time.relative;}
        readyWait(wait) {
            if(wait.alertThread) {
                if(wait.alertThread.alerted){wait.alertThread.alerted=false;return 0x101;}
                return this.expired(wait.time)?0x102:null;
            }
            if(wait.delay)return this.expired(wait.time)?0:null;
            const ready=o=>o.kind==='thread'?o.state==='exited':o.kind==='semaphore'?o.count>0:
                o.kind==='mutant'?o.owner===null||o.owner===wait.threadId:o.signaled;
            const index=wait.all?(wait.objects.every(ready)?0:-1):wait.objects.findIndex(ready);
            if(index>=0) {
                const acquired=wait.all?wait.objects:[wait.objects[index]];let abandoned=false;
                if(acquired.some(o=>o.kind==='mutant'&&o.count>=0x7fffffff))return 0xc0000191;
                for(const o of acquired){
                    if(o.kind==='event' && !o.manual)o.signaled=false;
                    else if(o.kind==='semaphore')o.count--;
                    else if(o.kind==='mutant'){
                        abandoned ||= o.abandoned;o.abandoned=false;o.owner=wait.threadId;o.count++;this.ownedMutants.add(o);
                    }
                }
                return index+(abandoned?0x80:0);
            }
            return this.expired(wait.time)?0x102:null;
        }
        completeWaits(beforeRestore=null) {
            for(const t of this.threads)if(t.state==='waiting') {
                const status=this.readyWait(t.wait);if(status===null)continue;
                // Most parked threads remain asleep. Preserve the live owner
                // only when a completed wait will actually replace its CPU.
                if(beforeRestore)beforeRestore();
                this.memory.restoreContext(t.context);this.channel.local(()=>status,{wineGate:t.wait.gate});
                if(t.wait.gate===null)this.retired++;t.context=this.memory.saveContext();t.wait=null;t.state=t.suspendCount?'suspended':'ready';
            }
        }
        distinctOutputs(outputs,inputs=[]) {
            for(let i=0;i<outputs.length;i++) {
                const a=outputs[i];if(!a.size)continue;this.cell(a.address,a.size);
                for(const b of [...outputs.slice(0,i),...inputs])
                    if(a.address<b.address+BigInt(b.size) && a.address+BigInt(a.size)>b.address)fail(NT.INVALID_PARAMETER);
            }
        }
        anonymousAttributes(address,allowedAttributes=0x80) {
            if(!address)return [];
            const v=new DataView(this.cell(address,48,READ).buffer);
            if(v.getUint32(0,true)!==48)fail(NT.INVALID_PARAMETER);
            // Wine's CreateEventW sets OBJ_OPENIF even for an anonymous
            // object. With no name it has no namespace lookup to perform.
            const root=v.getBigUint64(8,true),nameAt=v.getBigUint64(16,true);
            if(root||nameAt) {
                const evidence={rootDirectory:root.toString(16),attributes:v.getUint32(24,true),objectName:null};
                try {
                    if(nameAt) {
                        const u=new DataView(this.cell(nameAt,16,READ).buffer),length=u.getUint16(0,true),maximum=u.getUint16(2,true),buffer=u.getBigUint64(8,true);
                        if(length%2||length>maximum||length>1024)throw Error('Invalid bounded name');
                        const bytes=length?this.cell(buffer,length,READ):new Uint8Array(),d=new DataView(bytes.buffer),units=[];
                        for(let at=0;at<length;at+=2)units.push(d.getUint16(at,true));evidence.objectName=String.fromCharCode(...units);
                    }
                }catch(error){evidence.captureError=String(error).slice(0,120);}
                this.recordCreationFailure('named-object-namespace-unimplemented',evidence);fail(NT.NOT_SUPPORTED);
            }
            if((v.getUint32(24,true)&~allowedAttributes) || v.getBigUint64(32,true) || v.getBigUint64(40,true))fail(NT.NOT_SUPPORTED);
            return [{address,size:48}];
        }
        directoryNamespace() {
            if(this.objectDirectoryRoot)return this.objectDirectoryRoot;
            const directory=()=>({kind:'directory',entries:new Map()}),root=directory(),global=directory(),sessions=directory(),
                sessionId=new DataView(this.cell(0x730002c0n,4,READ).buffer).getUint32(0,true);
            root.entries.set('BaseNamedObjects',global);root.entries.set('Sessions',sessions);
            for(const id of new Set([0,sessionId])) {
                const session=directory(),local=id===0?global:directory();sessions.entries.set(String(id),session);
                session.entries.set('BaseNamedObjects',local);local.entries.set('Local',local);local.entries.set('Global',global);
            }
            this.objectDirectoryRoot=root;return root;
        }
        openDirectory(a) {
            const input=[],output={address:a[0],size:8};this.distinctOutputs([output]);
            // NtOpenDirectoryObject publishes a null handle on failure. Capture
            // and validate all aliased inputs before writing any output.
            if(!a[2]){this.memory.writeLoader(a[0],W.wordBytes(0n));return NT.INVALID_PARAMETER;}
            const v=new DataView(this.cell(a[2],48,READ).buffer);input.push({address:a[2],size:48});
            const rootHandle=v.getBigUint64(8,true),nameAt=v.getBigUint64(16,true),attributes=v.getUint32(24,true);
            let name=null,invalidName=0;
            if(nameAt) {
                const u=new DataView(this.cell(nameAt,16,READ).buffer),length=u.getUint16(0,true),maximum=u.getUint16(2,true),address=u.getBigUint64(8,true);
                input.push({address:nameAt,size:16});
                if(address&1n)invalidName=0x80000002;
                else if(length%2||length>maximum)invalidName=0xc0000033;
                else if(length>4096)invalidName=NT.NOT_SUPPORTED;
                else {
                    const bytes=length?this.cell(address,length,READ):new Uint8Array(),u16=new DataView(bytes.buffer),units=[];
                    if(length)input.push({address,size:length});
                    for(let i=0;i<length;i+=2)units.push(u16.getUint16(i,true));name=String.fromCharCode(...units);
                }
            }
            this.distinctOutputs([output],input);this.memory.writeLoader(a[0],W.wordBytes(0n));
            if(v.getUint32(0,true)!==48)return NT.INVALID_PARAMETER;
            if(attributes&~0x40||v.getBigUint64(32,true)||v.getBigUint64(40,true))return NT.NOT_SUPPORTED;
            if(invalidName)return invalidName;
            if(rootHandle&&name===null)return 0xc0000033;
            let object=rootHandle?this.object(rootHandle,'directory'):this.directoryNamespace();
            if(rootHandle?name?.startsWith('\\'):!name?.startsWith('\\'))return 0xc000003b;
            const remaining=rootHandle?name:name.slice(1);
            if(remaining) {
                const parts=remaining.split('\\');
                for(let i=0;i<parts.length;i++) {
                    const part=parts[i];if(!part)return 0xc0000033;
                    if(attributes&0x40&&/[^\x00-\x7f]/.test(part))return NT.NOT_SUPPORTED;
                    const key=attributes&0x40?[...object.entries.keys()].find(k=>k.toUpperCase()===part.toUpperCase()):part;
                    object=object.entries.get(key);
                    if(!object)return i===parts.length-1?0xc0000034:0xc000003a;
                }
            }
            let access=Number(a[1]&0xffffffffn);
            for(const [flag,mapped] of [[0x80000000,0x20003],[0x40000000,0x2000c],[0x20000000,0x20003],[0x10000000,0xf000f]])
                if(access&flag)access=((access&~flag)|mapped)>>>0;
            if(access&~0xf000f)return NT.NOT_SUPPORTED;
            const handle=this.publishObject(object,access);this.memory.writeLoader(a[0],W.wordBytes(handle));return 0;
        }
        creationOutputs(handle,attributes,list) {
            const outputs=[{address:handle,size:8,kind:'handle'}],inputs=this.anonymousAttributes(attributes);
            if(list) {
                const length=new DataView(this.cell(list,8,READ).buffer).getBigUint64(0,true);
                if(length<8n || length>72n || (length-8n)%32n)fail(NT.INVALID_PARAMETER);
                const v=new DataView(this.cell(list,Number(length),READ).buffer),seen=new Set();inputs.push({address:list,size:Number(length)});
                for(let at=8;at<Number(length);at+=32) {
                    const kind=v.getBigUint64(at,true),size=v.getBigUint64(at+8,true),address=v.getBigUint64(at+16,true),ret=v.getBigUint64(at+24,true);
                    if(![0x10003n,0x10004n].includes(kind))fail(NT.NOT_SUPPORTED);
                    if(seen.has(kind))fail(NT.INVALID_PARAMETER);seen.add(kind);
                    const capacity=kind===0x10003n?16n:8n,written=size<capacity?size:capacity;
                    outputs.push({address,size:Number(written),kind:kind===0x10003n?'clientId':'teb'});
                    if(ret)outputs.push({address:ret,size:8,kind:'length',value:written});
                }
            }
            this.distinctOutputs(outputs,inputs);return {outputs,inputs};
        }
        queryThread(a) {
            const t=this.object(a[0],'thread');
            const type=Number(a[1]&0xffffffffn),size=type===0?48:type===9?8:type===20?4:0;
            if(!size)return NT.INVALID_INFO_CLASS;
            if(type===9 && !(this.grantedAccess(a[0],t)&0x40))return 0xc0000022;
            const length=Number(a[3]&0xffffffffn),written=Math.min(size,length);
            if(type===20 && length!==size)return NT.INFO_LENGTH;
            const outputs=[];if(a[2] && written)outputs.push({address:a[2],size:written});
            if(type===20 && !a[2])return NT.ACCESS_VIOLATION;
            if(a[4])outputs.push({address:a[4],size:4});this.distinctOutputs(outputs);
            const bytes=new Uint8Array(size),v=new DataView(bytes.buffer),exited=t.state==='exited';
            if(type===0) {
                v.setUint32(0,exited?Number(t.exitCode):0x103,true);v.setBigUint64(8,t.teb,true);
                v.setBigUint64(16,this.process.processId,true);v.setBigUint64(24,t.id,true);
                v.setBigUint64(32,this.memory.cpuModel.affinityMask,true);v.setInt32(40,8,true);v.setInt32(44,0,true);
            } else if(type===9)v.setBigUint64(0,t.startAddress,true);
            else v.setUint32(0,exited?1:0,true);
            if(a[2] && written)this.memory.writeLoader(a[2],bytes.slice(0,written));
            if(a[4])this.memory.writeLoader(a[4],W.wordBytes(BigInt(written)).slice(0,4));return 0;
        }
        operate(number,a,gate) {
            if(number===IDS.openDirectory)return this.openDirectory(a);
            if(number===IDS.createMutant){
                this.distinctOutputs([{address:a[0],size:8}],this.anonymousAttributes(a[2]));
                const access=Number(a[1]&0xffffffffn);if(access&~0x1f0001)return NT.NOT_SUPPORTED;
                const owned=!!(a[3]&255n),object={kind:'mutant',access,owner:owned?(this.current?.id??this.process.threadId):null,
                    count:owned?1:0,abandoned:false};
                const h=this.publishObject(object);if(owned)this.ownedMutants.add(object);
                this.memory.writeLoader(a[0],W.wordBytes(h));return 0;
            }
            if(number===IDS.releaseMutant){
                const object=this.object(a[0],'mutant');if(a[1])this.cell(a[1],4);
                const previous=1-object.count,owner=this.current?.id??this.process.threadId;
                if(a[1])this.memory.writeLoader(a[1],W.wordBytes(BigInt(previous)).slice(0,4));
                if(object.owner!==owner||!object.count)return 0xc0000046;
                if(!--object.count){object.owner=null;this.ownedMutants.delete(object);}return 0;
            }
            if(number===IDS.queryMutant){
                if((a[1]&0xffffffffn)!==0n)return NT.INVALID_INFO_CLASS;
                if((a[3]&0xffffffffn)!==8n)return NT.INFO_LENGTH;
                const object=this.object(a[0],'mutant',1),outputs=[{address:a[2],size:8}];
                if(a[4])outputs.push({address:a[4],size:4});this.distinctOutputs(outputs);
                const bytes=new Uint8Array(6),v=new DataView(bytes.buffer);v.setInt32(0,1-object.count,true);
                bytes[4]=Number(object.owner===(this.current?.id??this.process.threadId));bytes[5]=Number(object.abandoned);
                this.memory.writeLoader(a[2],bytes);if(a[4])this.memory.writeLoader(a[4],[8,0,0,0]);return 0;
            }
            if(number===IDS.createSemaphore){
                const initial=Number(BigInt.asIntN(32,a[3])),maximum=Number(BigInt.asIntN(32,a[4])),access=Number(a[1]&0xffffffffn);
                this.distinctOutputs([{address:a[0],size:8}],this.anonymousAttributes(a[2]));
                if(initial<0||maximum<=0||initial>maximum)return NT.INVALID_PARAMETER;
                if(access>0x1fffff)return NT.NOT_SUPPORTED;
                const h=this.publishObject({kind:'semaphore',access,count:initial,maximum});
                this.memory.writeLoader(a[0],W.wordBytes(h));return 0;
            }
            if(number===IDS.releaseSemaphore){
                const o=this.object(a[0],'semaphore',2),count=Number(BigInt.asIntN(32,a[1]));if(a[2])this.cell(a[2],4);
                if(count<=0)return NT.INVALID_PARAMETER;if(count>o.maximum-o.count)return 0xc0000047;
                const old=o.count;o.count+=count;if(a[2])this.memory.writeLoader(a[2],W.wordBytes(BigInt(old)).slice(0,4));return 0;
            }
            if(number===IDS.createEvent) {
                const type=a[3]&0xffffffffn,access=a[1]&0xffffffffn;
                this.distinctOutputs([{address:a[0],size:8}],this.anonymousAttributes(a[2]));if(type>1n)return NT.INVALID_PARAMETER;
                if(access>0x1fffffn)return NT.NOT_SUPPORTED;
                const object={kind:'event',access:Number(access),manual:type===0n,signaled:!!(a[4]&255n)};
                const h=this.publishObject(object);this.memory.writeLoader(a[0],W.wordBytes(h));return 0;
            }
            if(number===IDS.setEvent || number===IDS.resetEvent) {
                const object=this.object(a[0],'event',2);if(a[1])this.cell(a[1],4);
                const previous=object.signaled;object.signaled=number===IDS.setEvent;
                if(a[1])this.memory.writeLoader(a[1],W.wordBytes(previous?1n:0n).slice(0,4));return 0;
            }
            if(number===IDS.close) {
                const h=this.canonicalHandle(a[0]);
                if(!this.objects.has(h))return NT.INVALID_HANDLE; // Pseudo/stale handles cannot be closed.
                this.objects.delete(h);this.handleAccess.delete(h);this.handleActivity.closed++;return 0;
            }
            if(number===IDS.openThread) {
                const access=Number(a[1]&0xffffffffn),client=new DataView(this.cell(a[3],16,READ).buffer);
                this.distinctOutputs([{address:a[0],size:8}],
                    [...this.anonymousAttributes(a[2],0xc2),{address:a[3],size:16}]);
                if(access>0x1fffff)return NT.NOT_SUPPORTED;
                // Pinned Wine opens by the low DWORD thread ID. Only threads
                // actually owned by this scheduler exist in this namespace.
                const id=BigInt(client.getUint32(8,true)),thread=this.threads.find(t=>t.id===id) ||
                    [...this.objects.values()].find(t=>t.kind==='thread'&&t.id===id);
                this.memory.writeLoader(a[0],W.wordBytes(0n));
                if(!thread)return 0xc000000b; // STATUS_INVALID_CID
                // Aliases share thread state, with independent granted rights.
                // Publishing one must not replace the thread's primary handle.
                const handle=this.publishObject(thread,access);
                this.memory.writeLoader(a[0],W.wordBytes(handle));return 0;
            }
            if(number===IDS.createThread) {
                const access=a[1]&0xffffffffn,flags=a[6]&0xffffffffn;
                if(BigInt.asIntN(32,a[3])!==-1n || flags>1n || a[7] || a[8]>0x100000n || a[9]>0x100000n || access>0x1fffffn)
                    return NT.NOT_SUPPORTED;
                const {outputs,inputs}=this.creationOutputs(a[0],a[2],a[10]);
                // Eagerly back the bounded requested stack. Stack growth and
                // guard-page exceptions remain outside this cooperative mode.
                const stackBytes=round(Math.max(65536,Number(a[8]),Number(a[9])));
                const thread=this.create(a[4],a[5],{suspended:!!flags,access:Number(access),stackBytes,protectedRanges:[...outputs,...inputs]});
                for(const output of outputs) {
                    const bytes=output.kind==='clientId'?[...W.wordBytes(this.process.processId),...W.wordBytes(thread.id)]:
                        W.wordBytes(output.kind==='handle'?thread.handle:output.kind==='teb'?thread.teb:output.value);
                    if(output.size)this.memory.writeLoader(output.address,bytes.slice(0,output.size));
                }
                return 0;
            }
            if(number===IDS.queryThread)return this.queryThread(a);
            if(number===IDS.setThreadInformation) {
                const t=this.object(a[0],'thread'),type=Number(a[1]&0xffffffffn);
                if(type!==38)return NT.NOT_SUPPORTED;
                if(!(this.grantedAccess(a[0],t)&0x420))return 0xc0000022;
                if(Number(a[3]&0xffffffffn)!==16)return NT.INFO_LENGTH;
                const v=new DataView(this.cell(a[2],16,READ).buffer),length=v.getUint16(0,true),maximum=v.getUint16(2,true),address=v.getBigUint64(8,true);
                if(length%2 || length>maximum)return NT.INVALID_PARAMETER;
                if(length>4096)return NT.NOT_SUPPORTED;
                const bytes=length?this.cell(address,length,READ):new Uint8Array(),text=new DataView(bytes.buffer),units=[];
                for(let i=0;i<length;i+=2)units.push(text.getUint16(i,true));t.name=String.fromCharCode(...units);return 0;
            }
            if(number===IDS.resumeThread) {
                const t=this.object(a[0],'thread',2);if(a[1])this.cell(a[1],4);const previous=t.suspendCount;
                if(previous && t.state!=='exited'){t.suspendCount--;if(!t.suspendCount)t.state=t.wait?'waiting':'ready';}
                if(a[1])this.memory.writeLoader(a[1],W.wordBytes(BigInt(previous)).slice(0,4));return 0;
            }
            if(number===IDS.terminateThread) {
                const t=this.object(a[0]||CURRENT_THREAD,'thread',1);this.finishThread(t,a[1]);
                return t===this.current?{schedulerAction:'exited'}:0;
            }
            if(number===IDS.yield)return 0;
            if(number===IDS.alertThread) {
                const target=this.threads.find(t=>t.id===a[0] && t.state!=='exited');
                if(!target)return 0xc000000b;
                target.alerted=true;return 0;
            }
            if(number===IDS.alertMultiple) {
                const count=Number(a[1]&0xffffffffn);if(count>256 || a[2] || a[3])return NT.NOT_SUPPORTED;
                if(!count)return 0;
                const bytes=this.cell(a[0],count*8,READ),v=new DataView(bytes.buffer),targets=[];
                for(let i=0;i<count;i++) {
                    const id=v.getBigUint64(i*8,true),target=this.threads.find(t=>t.id===id && t.state!=='exited');
                    if(!target)return 0xc000000b;targets.push(target);
                }
                for(const target of targets)target.alerted=true;return 0;
            }
            if(number===IDS.waitAlert) {
                // The address is a diagnostic hint, never dereferenced by
                // this NT operation. Alerts persist until one wait consumes.
                if(this.current.alerted){this.current.alerted=false;return 0x101;}
                const wait={objects:[],all:false,delay:false,time:this.timeout(a[1]),gate,alertThread:this.current},
                    status=this.readyWait(wait);
                if(status!==null)return status;
                this.current.wait=wait;this.current.state='waiting';return {schedulerAction:'blocked'};
            }
            let handles,all=false,alertable,time,delay=false;
            if(number===IDS.waitSingle){handles=[a[0]];alertable=a[1]&255n;time=this.timeout(a[2]);}
            else if(number===IDS.waitMultiple) {
                const count=Number(a[0]&0xffffffffn),type=a[2]&0xffffffffn;if(!count || count>64 || type>1n)return NT.INVALID_PARAMETER;
                const bytes=this.cell(a[1],count*8,READ),v=new DataView(bytes.buffer);
                handles=Array.from({length:count},(_,i)=>v.getBigUint64(i*8,true));all=type===0n;alertable=a[3]&255n;time=this.timeout(a[4]);
                if(handles.includes(CURRENT_THREAD) || handles.includes(CURRENT_PROCESS))return NT.INVALID_HANDLE;
            } else if(number===IDS.delay){handles=[];delay=true;alertable=a[0]&255n;time=this.timeout(a[1]);}
            else return NT.NOT_SUPPORTED;
            if(alertable)return NT.NOT_SUPPORTED; // APC delivery is not fabricated.
            if(new Set(handles).size!==handles.length)return NT.INVALID_PARAMETER;
            const objects=handles.map(h=>this.object(h,null,0x100000)),wait={objects,all,time,delay,gate,threadId:this.current.id};
            const result=this.readyWait(wait);if(result!==null)return result;
            this.current.wait=wait;this.current.state='waiting';return {schedulerAction:'blocked'};
        }
        call(gate) {
            const number=Number(this.memory.state().registers[0]&0xffffffffn),decoded=W.ntArguments(this.memory,COUNTS[number],gate);
            // Validate the boundary before mutating handles or guest outputs.
            this.channel.begin(gate);let result;
            try{result=this.operate(number,decoded.args,gate);}catch(e){if(!(e instanceof Failure))throw e;result=e.status;}
            this.calls.push({number,threadId:String(this.current.id),status:typeof result==='number'?result:null,kind:gate===null?'syscall':'wine-nt'});
            return typeof result==='number'?this.channel.local(()=>result,{wineGate:gate}):result;
        }
        async run(address,args) {
            if(this.running || this.process.busy || this.process.state!=='running')throw Error('One running process scheduler required');
            // Loader/DllMain procedure execution has finished. Its separate
            // compilation cache is not used by this main-thread executor.
            // Retire cold translations, preserving every guest byte and handle.
            // A later procedure call recompiles its still-validated code on demand.
            const cold=new Set(this.process.procedureCache.values());
            this.process.retiredProcedureRegions=(this.process.retiredProcedureRegions||0)+cold.size;
            this.process.retiredProcedureBytecodeBytes=(this.process.retiredProcedureBytecodeBytes||0)+
                [...cold].reduce((n,r)=>n+(r.wasmBytes||0),0);
            this.process.procedureCache.clear();cold.clear();
            this.running=true;this.process.busy=true;const start=performance.now();let lastYield=start;
            const main={kind:'thread',access:0x1fffff,id:this.process.threadId,teb:0x72000000n,stack:0x7ffff00000n,stackBytes:65536,
                state:'ready',suspendCount:0,wait:null,exitCode:null,tasks:[],phase:'main',startAddress:address};
            this.setupCall(main,address,args);this.threads.push(main);this.publishObject(main);let cursor=0,resident=main,retainedContextQuanta=0;
            const materialize=()=>{if(resident){resident.context=this.memory.saveContext();resident=null;}};
            const runner=new W.RegionRunner(this.memory,{returnAddress:END,wineGate:GATE,service:g=>this.process.service(g),
                traceDispatch:this.process.traceDispatch||null,
                beforeDispatch:rip=>{this.process.updateSharedTime?.();this.process.traceInstructionPointer?.(rip);},linkHotRegions:true});runner.cache=this.cache;
            try {
                while(this.threads.some(t=>t.state!=='exited')) {
                    const elapsed=performance.now()-start;
                    if(this.retired>=this.budget || elapsed>=this.timeoutMs) {
                        materialize();
                        const error=Error('Thread scheduler instruction/time limit exceeded');
                        error.schedulerState={reason:this.retired>=this.budget?'instruction budget':'wall-clock deadline',
                            elapsedMs:elapsed,retired:this.retired,budget:this.budget,timeoutMs:this.timeoutMs,
                            switches:this.switches,idleSleeps:this.idleSleeps,retainedContextQuanta,linkedGraphs:runner.linkedGraphs,linkedGraphShapes:runner.linkedGraphShapes,compilations:runner.compilations,mappingReuses:runner.mappingReuses,
                            cacheEntries:this.cache.size,uniqueRegions:new Set(this.cache.values()).size,
                            threads:this.threads.map(t=>({id:String(t.id),state:t.state,phase:t.phase,
                                rip:t.context?String(new DataView(t.context.core.buffer,t.context.core.byteOffset).getBigUint64(E.ABI.rip,true)):null,
                                wait:t.wait?{delay:t.wait.delay,all:t.wait.all,
                                    relativeMs:Number.isFinite(t.wait.time.relative)?t.wait.time.relative:null,
                                    absolute:t.wait.time.absolute===undefined?null:String(t.wait.time.absolute),
                                    objects:t.wait.objects.map(o=>({handle:String(o.handle),kind:o.kind,state:o.state||null,signaled:o.signaled===true}))}:null})),
                            recentCalls:this.calls.slice(-16)};
                        throw error;
                    }
                    this.completeWaits(materialize);let thread=null;
                    for(let i=0;i<this.threads.length;i++){const index=(cursor+i)%this.threads.length;if(this.threads[index].state==='ready'){thread=this.threads[index];cursor=(index+1)%this.threads.length;break;}}
                    if(!thread) {
                        const finite=this.threads.some(t=>t.state==='waiting' && (t.wait.time.absolute!==undefined || Number.isFinite(t.wait.time.relative)));
                        if(!finite)throw Error('Thread scheduler deadlock: no runnable thread or timed wake');
                        this.idleSleeps++;await new Promise(resolve=>setTimeout(resolve,1));continue;
                    }
                    if(resident!==thread){materialize();this.memory.restoreContext(thread.context);}
                    this.current=thread;this.switches++;
                    const result=await runner.step(Math.min(this.quantum,this.budget-this.retired));this.retired+=result.retired;
                    // Keep the selected ready thread's CPU live across region
                    // boundaries. Retained exited slots and sleeping waiters
                    // do not require a context copy; a real switch does.
                    if(result.reason==='dispatch'&&thread.state==='ready'){
                        resident=thread;retainedContextQuanta++;
                    }else{thread.context=this.memory.saveContext();resident=null;}
                    if(result.reason==='returned') {
                        if(thread===main){this.finishThread(main,result.value);for(const t of this.threads)if(t!==main && t.state!=='exited')this.finishThread(t,0n);}
                        else if(thread.phase==='entry') {thread.exitCode=result.value;thread.tasks=this.threadTasks(3);this.nextTask(thread);}
                        else this.nextTask(thread);
                    } else if(!['dispatch','blocked','exited'].includes(result.reason))throw Error('Unexpected scheduling action');
                    // Yield according to actual CPU time. Short dispatches
                    // must not incur a platform timer delay every 32 steps.
                    // A quantum remains bounded and every iteration still
                    // checks the independent wall-clock/instruction limits.
                    if(performance.now()-lastYield>=16){await new Promise(resolve=>setTimeout(resolve,0));lastYield=performance.now();}
                }
                return {value:main.exitCode,retired:this.retired,switches:this.switches,idleSleeps:this.idleSleeps,reusedThreadSlots:this.reusedThreadSlots,retainedContextQuanta,elapsedMs:performance.now()-start,
                    compilations:runner.compilations,mappingReuses:runner.mappingReuses,linkedGraphs:runner.linkedGraphs,linkedGraphShapes:runner.linkedGraphShapes,cacheEntries:this.cache.size,uniqueRegions:new Set(this.cache.values()).size,
                    threads:this.threads.map(t=>({id:String(t.id),exitCode:String(t.exitCode),state:t.state})),
                    ntCalls:this.calls.slice(),nativeParallelism:false,wineUserThreadStart:false};
            } catch(error) {
                // A fatal CPU or host-service failure needs the same wait/thread
                // evidence as a diagnostic deadline. Do not alter the fault or
                // continue execution past it.
                if(this.current)this.current.context=this.memory.saveContext();resident=null;
                if(!error.schedulerState)error.schedulerState={reason:'execution failure',compilations:runner.compilations,mappingReuses:runner.mappingReuses,handleInventory:this.handleInventory(),elapsedMs:performance.now()-start,
                    retired:this.retired,reusedThreadSlots:this.reusedThreadSlots,maximumThreads:this.maximumThreads,maximumHandles:this.maximumHandles,creationFailures:this.creationFailures.map(f=>({...f})),
                    threads:this.threads.map(t=>({id:String(t.id),state:t.state,phase:t.phase,teb:t.teb.toString(16),
                        rip:t.context?new DataView(t.context.core.buffer,t.context.core.byteOffset).getBigUint64(E.ABI.rip,true).toString(16):null,
                        wait:t.wait?{delay:!!t.wait.delay,all:!!t.wait.all,
                            objects:(t.wait.objects||[]).map(o=>({kind:o.kind,state:o.state||null,signaled:o.signaled===true})),
                            relativeMs:Number.isFinite(t.wait.time.relative)?t.wait.time.relative:null}:null})),recentCalls:this.calls.slice(-16)};
                else error.schedulerState.creationFailures=this.creationFailures.map(f=>({...f}));
                throw error;
            } finally {if(resident)resident.context=this.memory.saveContext();this.running=false;this.current=null;this.process.busy=false;}
        }
        close(){if(this.running)throw Error('Cannot close an active scheduler');this.handleActivity.cleanupReleased+=this.objects.size;this.objects.clear();this.handleAccess.clear();this.ownedMutants.clear();this.objectDirectoryRoot=null;this.threads.splice(0);this.cache.clear();}
    }
    const api={WindowsScheduler,IDS};if(typeof module!=='undefined' && module.exports)module.exports=api;
    root.PCWindowsThreads=api;
})(globalThis);
