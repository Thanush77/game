/* Standalone, bounded CPU-producer snapshot planner. Not connected to the
 * running Metal backend. Native liveness metadata is REQUIRED on each plan;
 * JS guest Release calls are never used to guess native resource retirement.
 * This component acquires no executor lock and performs no native/GPU work.
 */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm);
    if(node)module.exports=api;else root.PCMetalProducerBuffers=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(E) {
    'use strict';
    const U64=1n<<64n,MAX_BUFFER=1024*1024,MAX_TRANSFER=16*1024*1024,MAX_REFS=64;
    const word=(v,name)=> {
        if(typeof v!=='bigint' || v<=0n || v>=U64)throw Error('Invalid '+name);
        return v;
    };
    const integer=(v,min,max,name)=> {
        if(!Number.isSafeInteger(v) || v<min || v>max)throw Error('Invalid '+name);
        return v;
    };
    const overlap=(a,n,b,m)=>a<b+BigInt(m) && b<a+BigInt(n);
    class ProducerBufferPlans {
        constructor(memory,{processToken,maximumBufferBytes=MAX_BUFFER,maximumProducerRanges=15,
            maximumTransferBytes=MAX_TRANSFER,maximumRecords=128,maximumRecordedHandles=4096}={}) {
            if(!(memory instanceof E.GuestMemory) || typeof processToken!=='string' || !processToken || processToken.length>128)
                throw Error('Owned guest memory and process token required');
            this.memory=memory;this.processToken=processToken;
            this.maximumBufferBytes=integer(maximumBufferBytes,1,MAX_BUFFER,'buffer budget');
            this.maximumProducerRanges=integer(maximumProducerRanges,1,15,'producer range budget');
            this.maximumTransferBytes=integer(maximumTransferBytes,8,MAX_TRANSFER,'transfer budget');
            this.maximumRecords=integer(maximumRecords,1,1024,'live producer budget');
            this.maximumRecordedHandles=integer(maximumRecordedHandles,this.maximumRecords,4096,'handle history budget');
            this.records=new Map();this.seen=new Set();this.revision=0;this.nativeRevision=-1;this.closed=false;
            this.plans=new WeakMap();
        }
        mutable() {
            if(this.closed)throw Error('Producer registry is closed');
            this.memory.assertMutable();
        }
        authority(value) {
            if(!value || value.processToken!==this.processToken)throw Error('Foreign native process authority');
            integer(value.revision,0,Number.MAX_SAFE_INTEGER,'native revision');
            if(value.revision<this.nativeRevision)throw Error('Stale native producer authority');
        }
        descriptor(value,registration=false) {
            if(!value)throw Error('Missing authoritative producer');
            const handle=word(value.handle,'producer handle'),device=word(value.device,'producer device'),
                address=word(value.address,'producer backing'),length=integer(value.length,1,this.maximumBufferBytes,'producer length'),
                references=integer(value.references,0,MAX_REFS,'native guest references'),
                internalReferences=integer(value.internalReferences,0,MAX_REFS,'native internal references');
            if(address+BigInt(length)>U64 || handle===device ||
                (registration?references<1:references+internalReferences<1))throw Error('Producer is not authoritatively live');
            return {handle,device,address,length,references,internalReferences};
        }
        backing(address,length) {
            const spans=[];let offset=0;
            while(offset<length) {
                const at=address+BigInt(offset),m=this.memory.mappingAt(at);
                if(!m || (m.permissions&(E.READ|E.WRITE))!==(E.READ|E.WRITE))throw Error('Producer backing requires live READ/WRITE storage');
                const count=Math.min(length-offset,m.size-Number(at-m.base));
                spans.push({mapping:m,base:m.base,size:m.size,linear:m.linear,permissions:m.permissions,
                    address:at,length:count});offset+=count;
            }
            return spans;
        }
        revalidate(record) {
            const spans=this.backing(record.address,record.length);
            if(spans.length!==record.spans.length || spans.some((s,i)=> {
                const old=record.spans[i];
                return s.mapping!==old.mapping || s.base!==old.base || s.size!==old.size ||
                    s.linear!==old.linear || s.permissions!==old.permissions || s.address!==old.address || s.length!==old.length;
            }))throw Error('Producer backing mapping changed; authoritative retirement/re-registration required');
        }
        // Called ONLY with a successful native factory record. No retain,
        // release, pool-drain or command-completion event is inferred here.
        registerOwned(native) {
            this.mutable();this.authority(native);
            const value=this.descriptor(native,true);
            if(this.records.size>=this.maximumRecords || this.seen.size>=this.maximumRecordedHandles)
                throw Error('Bounded producer registry exhausted');
            if(this.seen.has(value.handle))throw Error('Producer handle already recorded');
            for(const prior of this.records.values())
                if(overlap(value.address,value.length,prior.address,prior.length))throw Error('Aliased producer backing');
            const spans=this.backing(value.address,value.length);
            this.records.set(value.handle,{...value,spans});this.seen.add(value.handle);
            this.nativeRevision=native.revision;this.revision++;
        }
        // ONLY a terminal native table retirement can remove the registration.
        // Explicit guest references may be zero while a command/view lease lives.
        retireAuthoritatively(native) {
            this.mutable();this.authority(native);
            const handle=word(native.handle,'retired producer handle'),record=this.records.get(handle);
            if(!record || native.retired!==true || native.references!==0 || native.internalReferences!==0 || native.device!==record.device)
                throw Error('Native terminal producer retirement required');
            this.records.delete(handle);this.nativeRevision=native.revision;this.revision++;
        }
        planCommit(param,native) {
            this.mutable();this.authority(native);param=word(param,'command argument');
            if(param+8n>U64)throw Error('Command argument wraps address space');
            const command=native.command;
            if(!command || command.uncommitted!==true)throw Error('Owned uncommitted native command required');
            const commandHandle=word(command.handle,'command handle'),device=word(command.device,'command device');
            const argument=this.memory.read(param,8,E.READ);
            if(new DataView(argument.buffer).getBigUint64(0,true)!==commandHandle)throw Error('Native command does not match guest argument');
            const expected=[...this.records.values()].filter(r=>r.device===device);
            if(!Array.isArray(native.producers) || native.producers.length!==expected.length ||
                expected.length>this.maximumProducerRanges)throw Error('Exact bounded native producer list required');
            const handles=new Set(),records=[];
            for(const raw of native.producers) {
                const value=this.descriptor(raw),record=this.records.get(value.handle);
                if(handles.has(value.handle) || !record || value.device!==device ||
                    record.device!==value.device || record.address!==value.address || record.length!==value.length)
                    throw Error('Native producer list mismatch or duplicate');
                handles.add(value.handle);records.push(record);
            }
            if(expected.some(r=>!handles.has(r.handle)))throw Error('Omitted live native producer');
            records.sort((a,b)=>a.handle<b.handle?-1:1);
            let totalBytes=8;
            for(const record of records) {
                totalBytes+=record.length;
                if(totalBytes>this.maximumTransferBytes)throw Error('Commit snapshot byte budget exceeded');
                if(overlap(param,8,record.address,record.length))throw Error('Producer backing aliases command arguments');
                this.revalidate(record);
            }
            // Preflight every mapping before copying any evidence. There is no
            // await and no native submission. The caller must immediately pass
            // input to HostCallChannel under its real serialized executor guard.
            const input=[{address:param,size:8},...records.map(r=>({address:r.address,size:r.length}))],
                copies=[argument,...records.map(r=>this.memory.read(r.address,r.length,E.READ))];
            this.nativeRevision=native.revision;
            const plan=Object.freeze({nativeRevision:native.revision,commandHandle,device,totalBytes,
                input:Object.freeze(input.map(r=>Object.freeze(r))),output:Object.freeze([]),
                snapshots:Object.freeze(input.map((r,i)=>Object.freeze({...r,bytes:Uint8Array.from(copies[i])})))});
            this.plans.set(plan,{revision:this.revision,nativeRevision:native.revision,records:records.slice(),
                input:input.map(r=>({...r})),copies:copies.map(b=>Uint8Array.from(b))});
            return plan;
        }
        // Reject delayed/stale plans. This is validation, NOT a lock. No await
        // may separate this check from the real HostCallChannel.invoke boundary.
        validate(plan,nativeRevision) {
            this.mutable();const saved=this.plans.get(plan);
            if(!saved || saved.revision!==this.revision || saved.nativeRevision!==this.nativeRevision ||
                nativeRevision!==saved.nativeRevision)throw Error('Stale or foreign commit snapshot plan');
            for(const record of saved.records)this.revalidate(record);
            for(let i=0;i<saved.input.length;i++) {
                const r=saved.input[i],now=this.memory.read(r.address,r.size,E.READ),before=saved.copies[i];
                if(now.some((b,j)=>b!==before[j]))throw Error('Guest bytes changed after commit snapshot planning');
            }
            return true;
        }
        usage() {
            return {liveRecords:this.records.size,recordedHandles:this.seen.size,revision:this.revision,
                nativeRevision:this.nativeRevision,closed:this.closed};
        }
        close() {
            this.memory.assertMutable();
            this.records.clear();this.seen.clear();this.plans=new WeakMap();this.closed=true;this.revision++;
        }
    }
    return {ProducerBufferPlans};
});
