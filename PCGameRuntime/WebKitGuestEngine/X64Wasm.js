/* Experimental, bounded x64 -> WebAssembly region compiler.
 * Public WebAssembly only: no host executable allocation or native JIT helper.
 * Unsupported instructions stop BEFORE execution with all state published.
 * This is an execution-backend foundation, not a Windows or game runtime.
 */
(function (root) {
    'use strict';
    const U64 = x => BigInt.asUintN(64, BigInt(x));
    const STATUS = Object.freeze({DISPATCH: 0, BUDGET: 1, UNSUPPORTED: 2,
        HOST_CALL: 3, MEMORY_FAULT: 4, INVALIDATED: 5, ALIGNMENT_FAULT: 6, DIVIDE_ERROR: 7});
    const ABI = Object.freeze({registers: 0, rip: 128, flags: 136, status: 140,
        retired: 144, faultAccess: 148, faultAddress: 152, fsBase: 160, gsBase: 168,
        mxcsr: 176, segments: 180, coreBytes: 192, xmm: 4096, xmmBytes: 256, mapCount: 256,
        x87: 512, x87Bytes: 160, maps: 8192, mapStride: 32, dataStart: 65536, version: 5});
    const resetX87=()=>{const bytes=new Uint8Array(ABI.x87Bytes);new DataView(bytes.buffer).setUint16(0,0x37f,true);return bytes;};
    // 1536 descriptors end at57344, below the fixed65536 data boundary.
    // Additional thread mappings must not consume vector/core/data storage.
    const READ = 1, WRITE = 2, EXEC = 4, MAX_MAPS = 1536;
    function uleb(x) {
        x = BigInt(x); if (x < 0n) throw Error('Negative unsigned LEB');
        const out = [];
        do { let n = Number(x & 127n); x >>= 7n; out.push(n | (x ? 128 : 0)); } while (x);
        return out;
    }
    function sleb(x, width) {
        x = BigInt.asIntN(width, BigInt(x)); const out = [];
        for (;;) {
            const n = Number(x & 127n); x >>= 7n;
            const last = (x === 0n && !(n & 64)) || (x === -1n && (n & 64));
            out.push(n | (last ? 0 : 128)); if (last) return out;
        }
    }
    const section = (id, bytes) => [id, ...uleb(bytes.length), ...bytes];
    const name = s => [...uleb(s.length), ...Array.from(s, c => c.charCodeAt(0))];
    class Emit {
        constructor() { this.bytes = []; this.labels = []; }
        op(...bytes) { this.bytes.push(...bytes); return this; }
        i32(x) { return this.op(0x41, ...sleb(x, 32)); }
        i64(x) { return this.op(0x42, ...sleb(x, 64)); }
        get(i) { return this.op(0x20, ...uleb(i)); }
        set(i) { return this.op(0x21, ...uleb(i)); }
        tee(i) { return this.op(0x22, ...uleb(i)); }
        // Function0 is the pure monotonic timestamp import. Internal helper
        // numbering stays stable at call sites and is relocated here.
        call(i) { return this.op(0x10, ...uleb(i+1)); }
        mem(op, offset = 0, align = 0) { return this.op(op, align, ...uleb(offset)); }
        simd(op, ...immediate) { return this.op(0xfd, ...uleb(op), ...immediate); }
        vmem(op, offset = 0) { return this.simd(op, 0, ...uleb(offset)); }
        block(label, loop = false) {
            this.op(loop ? 0x03 : 0x02, 0x40); this.labels.push(label); return this;
        }
        iff() { this.op(0x04, 0x40); this.labels.push(null); return this; }
        otherwise() { return this.op(0x05); }
        end() { this.op(0x0b); this.labels.pop(); return this; }
        depth(label) {
            const i = this.labels.lastIndexOf(label);
            if (i < 0) throw Error('Unknown Wasm label ' + label);
            return this.labels.length - i - 1;
        }
        br(label) { return this.op(0x0c, ...uleb(this.depth(label))); }
        brIf(label) { return this.op(0x0d, ...uleb(this.depth(label))); }
        table(labels, fallback) {
            return this.op(0x0e, ...uleb(labels.length),
                ...labels.flatMap(x => uleb(this.depth(x))), ...uleb(this.depth(fallback)));
        }
        body(groups) {
            if (this.labels.length) throw Error('Unbalanced compiler labels');
            return [...uleb(groups.length), ...groups.flatMap(([n, t]) => [...uleb(n), t]),
                ...this.bytes, 0x0b];
        }
    }

    // Diagnostic metadata only: never keep a strong reference to a memory,
    // instance or buffer. Byte lengths are NOT resident/physical footprints.
    class MemoryDiagnostics {
        constructor({maximumEvents=256,maximumBackings=64,maximumCodeSamples=512,onEvent=null}={}) {
            if(!Number.isInteger(maximumEvents)||maximumEvents<1||maximumEvents>4096||
                !Number.isInteger(maximumBackings)||maximumBackings<1||maximumBackings>1024||
                !Number.isInteger(maximumCodeSamples)||maximumCodeSamples<1||maximumCodeSamples>4096||
                onEvent!==null&&typeof onEvent!=='function')throw Error('Invalid memory diagnostics limits');
            this.maximumEvents=maximumEvents;this.maximumBackings=maximumBackings;this.onEvent=onEvent;
            this.events=[];this.backings=new Map();this.sequence=0;this.nextId=0;this.started=performance.now();
            this.droppedEvents=0;this.droppedBackings=0;this.observerErrors=0;this.growthCalls=0;this.growthFailures=0;
            this.maximumCodeSamples=maximumCodeSamples;this.codeSamples=[];this.compiledRegions=0;this.droppedCodeSamples=0;
        }
        emit(kind,fields) {
            const event={sequence:++this.sequence,kind,elapsedMs:performance.now()-this.started,...fields};
            if(this.events.length===this.maximumEvents){this.events.shift();this.droppedEvents++;}
            this.events.push(event);
            // Observers cannot change the stored record or turn a successful
            // allocation into a guest failure by throwing an exception.
            if(this.onEvent)try{this.onEvent({...event});}catch(_){this.observerErrors++;}
            return event;
        }
        created(memory,maximumPages,owner) {
            const id=++this.nextId,bytes=memory.buffer.byteLength;
            if(this.backings.size===this.maximumBackings){
                const retired=[...this.backings].find(([,r])=>!r.owned);
                if(retired){this.backings.delete(retired[0]);this.droppedBackings++;}
            }
            if(this.backings.size<this.maximumBackings)this.backings.set(id,{id,owner,owned:true,bytes,
                maximumBytes:maximumPages*65536,growthCalls:0,
                weak:typeof WeakRef==='function'?new WeakRef(memory):null});
            else this.droppedBackings++;
            this.emit('memory-created',{id,owner,bytes,maximumBytes:maximumPages*65536});return id;
        }
        beginGrow(id,owner,oldBytes,deltaPages) {
            this.growthCalls++;
            const r=this.backings.get(id);if(r)r.growthCalls++;
            return this.emit('grow-begin',{id,owner,oldBytes,deltaPages,targetBytes:oldBytes+deltaPages*65536});
        }
        endGrow(event,newBytes,error=null) {
            const r=this.backings.get(event.id);if(r)r.bytes=newBytes;
            if(error)this.growthFailures++;
            this.emit(error?'grow-failed':'grow-end',{id:event.id,owner:event.owner,beginSequence:event.sequence,
                oldBytes:event.oldBytes,targetBytes:event.targetBytes,newBytes,durationMs:performance.now()-this.started-event.elapsedMs,
                ...(error?{error:String(error).slice(0,256)}:{})});
        }
        retired(id) {
            const r=this.backings.get(id);if(r)r.owned=false;
            this.emit('backing-retired',{id,owner:r?.owner??null,bytes:r?.bytes??null,
                physicalReclamationProven:false});
        }
        compiled(id,owner,region,instance,module,bytes) {
            this.compiledRegions++;
            if(this.codeSamples.length===this.maximumCodeSamples){this.codeSamples.shift();this.droppedCodeSamples++;}
            // This observer must not become another owner of executable code.
            // Count JS reachability only; native code/RAM reclamation is unknown.
            const weak=value=>typeof WeakRef==='function'?new WeakRef(value):null;
            this.codeSamples.push({id,owner,bytes,region:weak(region),instance:weak(instance),module:weak(module)});
        }
        codeSnapshot() {
            const owners=new Map();
            for(const sample of this.codeSamples){
                let row=owners.get(sample.id);
                if(!row){row={backingId:sample.id,owner:sample.owner,samples:0,bytecodeBytes:0,
                    reachableRegions:0,reachableInstances:0,reachableModules:0};owners.set(sample.id,row);}
                row.samples++;row.bytecodeBytes+=sample.bytes;
                for(const [key,ref] of [['reachableRegions',sample.region],['reachableInstances',sample.instance],['reachableModules',sample.module]])
                    if(ref?.deref())row[key]++;
            }
            return {measurement:'bounded weak JS reachability; not native code or physical memory',
                weakReferencesAvailable:typeof WeakRef==='function',compiledRegions:this.compiledRegions,
                maximumSamples:this.maximumCodeSamples,samples:this.codeSamples.length,droppedSamples:this.droppedCodeSamples,
                owners:[...owners.values()]};
        }
        snapshot() {
            const backings=[...this.backings.values()].map(({weak,...r})=>({...r,
                reachable:weak?!!weak.deref():null}));
            return {schemaVersion:1,measurement:'logical ownership and weak reachability; not process footprint',
                processFootprintBytes:null,nativeCompiledCodeBytes:null,physicalReclamationProven:false,
                ownedBackingBytes:backings.filter(r=>r.owned).reduce((n,r)=>n+r.bytes,0),
                retiredReachableBackingBytes:backings.filter(r=>!r.owned&&r.reachable===true).reduce((n,r)=>n+r.bytes,0),
                ownershipComplete:this.droppedBackings===0,backings,growthCalls:this.growthCalls,growthFailures:this.growthFailures,
                droppedEvents:this.droppedEvents,droppedBackings:this.droppedBackings,observerErrors:this.observerErrors,
                events:this.events.map(r=>({...r})),compilationLifetime:this.codeSnapshot()};
        }
    }

    class GuestMemory {
        constructor(maximumPages = 128,{diagnostics=null,owner='guest',cpuVendor='PCGamesWasm!',processorCount=1}={}) {
            if (!Number.isInteger(maximumPages) || maximumPages < 2 || maximumPages > 32768)
                throw Error('Invalid bounded linear memory size');
            if(diagnostics!==null&&!(diagnostics instanceof MemoryDiagnostics)||typeof owner!=='string'||owner.length>128)
                throw Error('Invalid memory diagnostic owner');
            if(!['PCGamesWasm!','GenuineIntel'].includes(cpuVendor)||!Number.isInteger(processorCount)||processorCount<1||processorCount>8)
                throw Error('Invalid bounded virtual CPU profile');
            Object.defineProperty(this,'cpuModel',{value:Object.freeze({vendor:cpuVendor,processorCount,
                affinityMask:(1n<<BigInt(processorCount))-1n,simultaneousExecutors:1,timestampFrequencyHz:10000000})});
            // One import closure per address space. Never create it in the
            // async compiler scope, where it could retain compiler scratch.
            Object.defineProperty(this,'timestampImport',{value:()=>this.readTimestamp()});
            this.diagnostics=diagnostics;this.diagnosticOwner=owner;
            this.memory = new WebAssembly.Memory({initial: 2, maximum: maximumPages});
            this.maximumBytes = maximumPages * 65536;
            this.mappings = []; this.virtualReservations = []; this.free = []; this.next = ABI.dataStart; this.generation = 0;
            new Uint8Array(this.memory.buffer,ABI.x87,ABI.x87Bytes).set(resetX87());
            this.backingId=this.traceMemory('created',this.memory,maximumPages,owner);
        }
        get view() {
            const buffer=this.memory.buffer;
            // Register reads happen on every dispatch. Retain only the current
            // buffer's view; grow/release replaces it before any further access.
            if(!this.cachedView||this.cachedView.buffer!==buffer)this.cachedView=new DataView(buffer);
            return this.cachedView;
        }
        readTimestamp() {
            // Virtual TSC units are100ns, independently of host CPU frequency.
            // Read on every executed instruction, including within a linked
            // loop. No compilation-time constant or artificial clock speedup.
            return U64(BigInt(Math.floor(performance.now()*10000)));
        }
        traceMemory(method,...args) {
            if(!this.diagnostics)return;
            this.observingMemory=true;
            try{return this.diagnostics[method](...args);}finally{this.observingMemory=false;}
        }
        assertMutable() {
            if(this.observingMemory)throw Error('Memory diagnostic observers must not mutate the address space');
            if (this.hostPending) throw Error('Guest address space is waiting for a host reply');
        }
        sync() {
            this.assertMutable();
            this.recordMemoryUsage();
            this.mappings.sort((a,b)=>a.base<b.base?-1:a.base>b.base?1:0);
            const v = this.view; v.setUint32(ABI.mapCount, this.mappings.length, true);
            this.mappings.forEach((m, i) => {
                const at = ABI.maps + i * ABI.mapStride;
                v.setBigUint64(at, m.base, true); v.setBigUint64(at + 8, BigInt(m.size), true);
                v.setUint32(at + 16, m.linear, true); v.setUint32(at + 20, m.permissions, true);
            });
            ++this.generation;
        }
        map(address, size, permissions, bytes = [], owner = null) {
            this.mapMany([{address, size, permissions, bytes, owner}]);
        }
        // Preflight all new mappings and backing allocations before publishing
        // any of them. Recycled storage is always zeroed before reuse.
        mapMany(ranges, replacingOwner = null) {
            this.assertMutable();
            if (!Array.isArray(ranges) || !ranges.length || ranges.length > MAX_MAPS) throw Error('Invalid mapping batch');
            // Keep an ended worker's bytes and descriptors until its complete
            // replacement has passed validation and backing growth succeeds.
            const replaced = replacingOwner === null ? [] : this.mappings.filter(m => m.owner === replacingOwner),
                mappings = replacingOwner === null ? this.mappings : this.mappings.filter(m => m.owner !== replacingOwner);
            if (replacingOwner !== null && (!replaced.length || this.virtualReservations.includes(replacingOwner)))
                throw Error('Invalid mapping replacement owner');
            const additions = [], spans = [...this.free.map(x => ({...x})), ...replaced.map(m => ({linear:m.linear,size:m.size}))], free = [];
            if (replaced.length) spans.sort((a,b) => a.linear-b.linear);
            for (const span of spans) {
                const previous=free[free.length-1];
                if (previous && previous.linear+previous.size===span.linear) previous.size+=span.size;
                else free.push({...span});
            }
            let next = this.next;
            for (const {address, size, permissions, bytes = [], owner = null} of ranges) {
                const base = U64(address), end = base + BigInt(size);
                if (!Number.isSafeInteger(size) || size <= 0 || end > (1n << 64n) ||
                    !Number.isInteger(permissions) || permissions < 0 || permissions > 7 ||
                    mappings.length + additions.length >= MAX_MAPS || bytes.length > size ||
                    [...mappings, ...additions].some(m => base < m.base + BigInt(m.size) && end > m.base) ||
                    this.virtualReservations.some(r => r !== owner && base < r.end && end > r.base))
                    throw Error('Invalid or overlapping guest mapping');
                let linear = -1;
                for (let i = 0; i < free.length; ++i) {
                    const span = free[i], candidate = Math.ceil(span.linear / 16) * 16, end = span.linear + span.size;
                    if (candidate + size > end) continue;
                    linear = candidate; free.splice(i, 1);
                    if (candidate > span.linear) free.push({linear: span.linear, size: candidate - span.linear});
                    if (candidate + size < end) free.push({linear: candidate + size, size: end - candidate - size});
                    break;
                }
                if (linear < 0) {
                    linear = Math.ceil(next / 16) * 16;
                    if (linear > next) free.push({linear: next, size: linear - next});
                    next = linear + size;
                }
                if (next > this.maximumBytes) throw Error('Linear memory budget exceeded');
                additions.push({base, size, linear, permissions, owner, initial: Uint8Array.from(bytes)});
            }
            const previousBackingBytes = this.memory.buffer.byteLength;
            if (next > previousBackingBytes) {
                const pages=Math.ceil((next-previousBackingBytes)/65536),
                    event=this.traceMemory('beginGrow',this.backingId,this.diagnosticOwner,previousBackingBytes,pages);
                try{this.memory.grow(pages);}catch(error){
                    if(event)this.traceMemory('endGrow',event,this.memory.buffer.byteLength,error);throw error;
                }
                if(event)this.traceMemory('endGrow',event,this.memory.buffer.byteLength);
            }
            for (const m of additions) {
                // WebAssembly guarantees newly grown pages contain zeros.
                // Clear all storage from the previous backing (including
                // recycled spans), but do not fault in untouched new pages
                // merely to write those same zeros again.
                const clearBytes = Math.max(0, Math.min(m.size, previousBackingBytes - m.linear));
                if (clearBytes) new Uint8Array(this.memory.buffer, m.linear, clearBytes).fill(0);
                new Uint8Array(this.memory.buffer, m.linear, m.initial.length).set(m.initial); delete m.initial;
            }
            this.next = next; this.free = free; this.mappings = [...mappings, ...additions]; this.sync();
        }
        protect(address, permissions) {
            this.assertMutable();
            const m = this.mappings.find(x => x.base === U64(address));
            if (!m || !Number.isInteger(permissions) || permissions < 0 || permissions > 7)
                throw Error('Invalid protection change');
            this.protectRange(m.base, m.size, permissions);
        }
        unmap(address) {
            this.assertMutable();
            const i = this.mappings.findIndex(x => x.base === U64(address));
            if (i < 0) throw Error('Unknown mapping');
            this.unmapRange(this.mappings[i].base, this.mappings[i].size);
        }
        rangePlan(address, size, permissions, allowHoles = false) {
            const base = U64(address), end = base + BigInt(size), result = [], released = [];
            if (!Number.isSafeInteger(size) || size <= 0 || end > (1n << 64n) ||
                (permissions !== null && (!Number.isInteger(permissions) || permissions < 0 || permissions > 7)))
                throw Error('Invalid guest range edit');
            let cursor = base;
            for (const m of this.mappings.slice().sort((a,b) => a.base < b.base ? -1 : 1)) {
                const stop = m.base + BigInt(m.size), first = base > m.base ? base : m.base, last = end < stop ? end : stop;
                if (first >= last) { result.push({...m}); continue; }
                if (!allowHoles && first > cursor) throw Error('Guest range includes unmapped storage');
                cursor = last;
                if (m.base < first) result.push({...m, size: Number(first - m.base)});
                const linear = m.linear + Number(first - m.base), length = Number(last - first);
                if (permissions === null) released.push({linear, size: length});
                else result.push({...m, base: first, size: length, linear, permissions});
                if (last < stop) result.push({...m, base: last, size: Number(stop - last), linear: m.linear + Number(last - m.base)});
            }
            if ((!allowHoles && cursor < end) || result.length > MAX_MAPS) throw Error('Unmapped or excessively fragmented guest range');
            return {mappings: result, released, generation: this.generation};
        }
        applyRangePlan(plan) {
            this.assertMutable();
            if (plan.generation !== this.generation) throw Error('Stale guest range edit');
            const spans = [...this.free, ...plan.released].sort((a,b) => a.linear - b.linear), free = [];
            for (const span of spans) {
                const previous = free[free.length - 1];
                if (previous && previous.linear + previous.size === span.linear) previous.size += span.size;
                else free.push({...span});
            }
            let next = this.next;
            while (free.length && free[free.length - 1].linear + free[free.length - 1].size === next) next = free.pop().linear;
            this.free = free; this.next = next; this.mappings = plan.mappings; this.sync();
        }
        protectRange(address, size, permissions) { this.assertMutable(); this.applyRangePlan(this.rangePlan(address, size, permissions)); }
        unmapRange(address, size, allowHoles = false) { this.assertMutable(); this.applyRangePlan(this.rangePlan(address, size, null, allowHoles)); }
        recordMemoryUsage() {
            const owners=new Set(this.virtualReservations),mappedBytes=this.mappings.reduce((n,m)=>n+m.size,0),
                virtualBytes=this.virtualReservations.reduce((n,r)=>n+Number(r.end-r.base),0)+
                    this.mappings.reduce((n,m)=>n+(owners.has(m.owner)?0:m.size),0);
            this.peakMappedBytes=Math.max(this.peakMappedBytes||0,mappedBytes);
            this.peakVirtualBytes=Math.max(this.peakVirtualBytes||0,virtualBytes);
            return {mappedBytes,virtualBytes,peakMappedBytes:this.peakMappedBytes,peakVirtualBytes:this.peakVirtualBytes};
        }
        usage() {
            return {...this.recordMemoryUsage(), backingHighWater: this.next,
                allocatedWasmBytes: this.memory.buffer.byteLength, reusableBytes: this.free.reduce((n,m) => n + m.size, 0)};
        }
        releaseBacking() {
            this.assertMutable();
            if(this.mappings.length||this.virtualReservations.length)
                throw Error('Cannot release a live guest address space');
            const oldId=this.backingId;
            this.memory=new WebAssembly.Memory({initial:2,maximum:this.maximumBytes/65536});
            new Uint8Array(this.memory.buffer,ABI.x87,ABI.x87Bytes).set(resetX87());
            if(this.diagnostics){this.traceMemory('retired',oldId);
                this.backingId=this.traceMemory('created',this.memory,this.maximumBytes/65536,this.diagnosticOwner);}
            this.free=[];this.next=ABI.dataStart;this.peakMappedBytes=0;this.peakVirtualBytes=0;this.sync();
        }
        mappingAt(a) {
            let lo=0,hi=this.mappings.length;
            while(lo<hi){const mid=(lo+hi)>>>1;if(this.mappings[mid].base<=a)lo=mid+1;else hi=mid;}
            const m=this.mappings[lo-1];return m && a-m.base<BigInt(m.size)?m:null;
        }
        pointer(address, permissions = 0) {
            const a = U64(address),m=this.mappingAt(a);
            return m && (m.permissions & permissions) === permissions ?
                m.linear + Number(a - m.base) : -1;
        }
        read(address, size, permissions = READ) {
            if (!Number.isInteger(size) || size < 0 || size > this.maximumBytes || U64(address) + BigInt(size) > (1n << 64n))
                throw Error('Invalid read size');
            const result = new Uint8Array(size), view = new Uint8Array(this.memory.buffer);
            const base=U64(address);
            for (let i = 0; i < size;) {
                const a=base+BigInt(i),m=this.mappingAt(a);
                if(!m || (m.permissions&permissions)!==permissions)throw Error('Guest read permission fault');
                const offset=Number(a-m.base),count=Math.min(size-i,m.size-offset);
                result.set(view.subarray(m.linear+offset,m.linear+offset+count),i);i+=count;
            }
            return result;
        }
        // Loader/debugger writes are explicit host actions; guest writes use Wasm permission checks.
        writeLoader(address, bytes) {
            this.assertMutable();
            if (!Number.isSafeInteger(bytes.length) || U64(address) + BigInt(bytes.length) > (1n << 64n))
                throw Error('Loader write wraps guest address space');
            const spans=[],base=U64(address),source=Uint8Array.from(bytes);
            for(let i=0;i<source.length;) {
                const a=base+BigInt(i),m=this.mappingAt(a);
                if(!m)throw Error('Loader write outside mapping');
                const offset=Number(a-m.base),count=Math.min(source.length-i,m.size-offset);
                spans.push({linear:m.linear+offset,offset:i,count});i+=count;
            }
            const view=new Uint8Array(this.memory.buffer);
            for(const s of spans)view.set(source.subarray(s.offset,s.offset+s.count),s.linear);
        }
        setState({registers = [], rip = 0n, flags = 0x202, fsBase = 0n, gsBase = 0n,
                  mxcsr = 0x1f80, xmm = new Uint8Array(ABI.xmmBytes), x87 = resetX87(),
                  segments = [0x2b,0x33,0x2b,0x2b,0x53,0x2b]} = {}) {
            this.assertMutable();
            if (!(xmm instanceof Uint8Array) || xmm.length !== ABI.xmmBytes ||
                !Number.isInteger(mxcsr) || mxcsr < 0 || mxcsr > 0xffff)
                throw Error('Invalid vector/control state');
            if(!Array.isArray(segments)||segments.length!==6||segments.some(n=>!Number.isInteger(n)||n<0||n>65535))
                throw Error('Invalid virtual segment selectors');
            if(!(x87 instanceof Uint8Array)||x87.length!==ABI.x87Bytes)throw Error('Invalid x87 state');
            const v = this.view;
            for (let i = 0; i < 16; ++i) v.setBigUint64(i * 8, U64(registers[i] || 0n), true);
            v.setBigUint64(ABI.rip, U64(rip), true); v.setUint32(ABI.flags, flags >>> 0, true);
            for (const at of [ABI.status, ABI.retired, ABI.faultAccess]) v.setUint32(at, 0, true);
            v.setBigUint64(ABI.faultAddress, 0n, true);
            v.setBigUint64(ABI.fsBase, U64(fsBase), true); v.setBigUint64(ABI.gsBase, U64(gsBase), true);
            v.setUint32(ABI.mxcsr, mxcsr, true);
            segments.forEach((selector,i)=>v.setUint16(ABI.segments+2*i,selector,true));
            new Uint8Array(this.memory.buffer, ABI.xmm, ABI.xmmBytes).set(xmm);
            new Uint8Array(this.memory.buffer, ABI.x87, ABI.x87Bytes).set(x87);
        }
        state() {
            const v = this.view;
            return {registers: Array.from({length: 16}, (_, i) => v.getBigUint64(i * 8, true)),
                rip: v.getBigUint64(ABI.rip, true), flags: v.getUint32(ABI.flags, true),
                status: v.getUint32(ABI.status, true), retired: v.getUint32(ABI.retired, true),
                faultAccess: v.getUint32(ABI.faultAccess, true), faultAddress: v.getBigUint64(ABI.faultAddress, true),
                fsBase: v.getBigUint64(ABI.fsBase, true), gsBase: v.getBigUint64(ABI.gsBase, true),
                mxcsr: v.getUint32(ABI.mxcsr, true),
                segments:Array.from({length:6},(_,i)=>v.getUint16(ABI.segments+2*i,true)),
                xmm: new Uint8Array(this.memory.buffer.slice(ABI.xmm, ABI.xmm + ABI.xmmBytes)),
                x87: new Uint8Array(this.memory.buffer.slice(ABI.x87, ABI.x87 + ABI.x87Bytes))};
        }
        // The x87 bank stores physical registers and physical abridged tags.
        // Unsupported x87 arithmetic/MMX/AVX still stops explicitly.
        saveContext() {
            return {version: ABI.version, core: new Uint8Array(this.memory.buffer.slice(0, ABI.coreBytes)),
                xmm: new Uint8Array(this.memory.buffer.slice(ABI.xmm, ABI.xmm + ABI.xmmBytes)),
                x87: new Uint8Array(this.memory.buffer.slice(ABI.x87, ABI.x87 + ABI.x87Bytes))};
        }
        restoreContext(context) {
            this.assertMutable();
            if (!context || context.version !== ABI.version || !(context.core instanceof Uint8Array) ||
                context.core.length !== ABI.coreBytes || !(context.xmm instanceof Uint8Array) ||
                context.xmm.length !== ABI.xmmBytes || !(context.x87 instanceof Uint8Array) ||
                context.x87.length !== ABI.x87Bytes) throw Error('Invalid saved CPU context');
            // Copy first, including when the caller supplies overlapping views.
            const core = context.core.slice(), xmm = context.xmm.slice(), x87 = context.x87.slice();
            new Uint8Array(this.memory.buffer, 0, ABI.coreBytes).set(core);
            new Uint8Array(this.memory.buffer, ABI.xmm, ABI.xmmBytes).set(xmm);
            new Uint8Array(this.memory.buffer, ABI.x87, ABI.x87Bytes).set(x87);
        }
    }

    // Bounded asynchronous host-call transport. Native services must explicitly
    // handle the request; failure leaves SYSCALL unexecuted. No Windows service
    // is claimed here. One address space is quiescent during the round trip.
    class HostCallChannel {
        constructor(memory,{maximumTransferBytes=65536,maximumInputRanges=16}={}) {
            if (!(memory instanceof GuestMemory)) throw Error('Guest memory required');
            if(!Number.isInteger(maximumTransferBytes) || maximumTransferBytes<1 || maximumTransferBytes>16*1024*1024+64)
                throw Error('Invalid bounded host transfer capacity');
            this.maximumTransferBytes=maximumTransferBytes;
            if(!Number.isInteger(maximumInputRanges)||maximumInputRanges<1||maximumInputRanges>2049)
                throw Error('Invalid bounded host input count');
            this.maximumInputRanges=maximumInputRanges;
            this.memory = memory; this.sequence = 0;
        }
        begin(wineGate = null) {
            const memory = this.memory;
            memory.assertMutable();
            const state = memory.state();
            let returnAddress = null;
            if (wineGate !== null) {
                // Trusted coordinator opts in to one known Wine dispatcher.
                // Wine's indirect call adds an aligned return slot to Win64.
                if (state.status !== STATUS.DISPATCH || state.rip !== U64(wineGate) || (state.registers[4] & 15n))
                    throw Error('CPU is not at the declared Wine dispatcher');
                memory.read(state.rip, 1, EXEC);
                const frame = memory.read(state.registers[4], 8, READ);
                returnAddress = frame.reduce((v, b, i) => v | BigInt(b) << BigInt(i * 8), 0n);
                memory.read(returnAddress, 1, EXEC);
            } else if (state.status !== STATUS.HOST_CALL || memory.read(state.rip, 2, EXEC).join(',') !== '15,5')
                throw Error('CPU is not stopped at an unexecuted SYSCALL');
            return {state, returnAddress, wineGate};
        }
        finish({state, returnAddress, wineGate}, result) {
            const v = this.memory.view;
            v.setBigUint64(0, U64(result), true);
            if (wineGate !== null) {
                v.setBigUint64(4 * 8, U64(state.registers[4] + 8n), true);
                v.setBigUint64(ABI.rip, returnAddress, true);
            } else {
                v.setBigUint64(8, U64(state.rip + 2n), true);
                v.setBigUint64(11 * 8, BigInt(state.flags), true);
                v.setBigUint64(ABI.rip, U64(state.rip + 2n), true);
            }
            v.setUint32(ABI.status, STATUS.DISPATCH, true); v.setUint32(ABI.retired, wineGate !== null ? 0 : 1, true);
            return this.memory.state();
        }
        // Trusted, synchronous VM services run in the same JS address space.
        // Their plans preflight all side effects; there is no native round trip
        // and no guest execution/reentry between mutation and CPU completion.
        local(operation, {wineGate = null} = {}) {
            if (typeof operation !== 'function' || operation.constructor.name === 'AsyncFunction') throw Error('Synchronous local service required');
            const boundary = this.begin(wineGate), result = operation(boundary.state);
            if (!Number.isInteger(result) || result < 0 || result > 0xffffffff) throw Error('Invalid local NTSTATUS');
            return this.finish(boundary, BigInt(result));
        }
        async invoke(transport, {input = [], output = [], wineGate = null} = {}) {
            if (typeof transport !== 'function' || input.length > this.maximumInputRanges || output.length > 16)
                throw Error('Invalid bounded host transport');
            const memory = this.memory, boundary = this.begin(wineGate), {state} = boundary;
            const encode = x => U64(x).toString(16).padStart(16, '0');
            let size = 0;const destinations=[];
            const ranges = (values, permission) => values.map(range => {
                if (!Number.isInteger(range.size) || range.size < 0 || (size += range.size) > this.maximumTransferBytes)
                    throw Error('Host transfer budget exceeded');
                if (range.partial !== undefined && (permission !== WRITE || range.partial !== true))
                    throw Error('Partial transfers require an explicit output capacity');
                const address = encode(range.address);
                if(permission===READ)return {address,bytes:Array.from(memory.read(range.address,range.size,READ))};
                // Preflight complete writable spans without copying the old
                // output or allocating one pointer per byte. Virtual neighbors
                // may have unrelated linear backing; retain each exact span.
                const base=U64(range.address),spans=[];
                if(base+BigInt(range.size)>(1n<<64n))throw Error('Host output address overflow');
                for(let offset=0;offset<range.size;) {
                    const at=base+BigInt(offset),mapping=memory.mappingAt(at);
                    if(!mapping||(mapping.permissions&WRITE)!==WRITE)throw Error('Guest write permission fault');
                    const within=Number(at-mapping.base),count=Math.min(range.size-offset,mapping.size-within);
                    spans.push({linear:mapping.linear+within,offset,count});offset+=count;
                }
                destinations.push(spans);
                return {address,size:range.size,...(range.partial?{partial:true}:{})};
            });
            const request = {version: 1, id: ++this.sequence, kind: wineGate !== null ? 'wine-nt' : 'syscall',
                state: {registers: state.registers.map(encode), rip: encode(state.rip), flags: state.flags,
                    fsBase: encode(state.fsBase), gsBase: encode(state.gsBase), mxcsr: state.mxcsr, xmm: Array.from(state.xmm)},
                input: ranges(input, READ), output: ranges(output, WRITE)};
            // Pre-resolve every destination before native work; validate all
            // response bytes before publishing any output or CPU state.
            const before = memory.saveContext(), generation = memory.generation;
            const owner = {}; memory.hostPending = owner;
            try {
                const reply = await transport(request);
                if (memory.hostPending !== owner || memory.generation !== generation ||
                    !before.core.every((b, i) => b === new Uint8Array(memory.memory.buffer)[i]) ||
                    !before.xmm.every((b, i) => b === new Uint8Array(memory.memory.buffer)[ABI.xmm + i]) ||
                    !before.x87.every((b, i) => b === new Uint8Array(memory.memory.buffer)[ABI.x87 + i]))
                    throw Error('Guest state changed during host call');
                if (!reply || reply.version !== 1 || reply.id !== request.id || reply.handled !== true ||
                    typeof reply.result !== 'string' || !/^[0-9a-fA-F]{16}$/.test(reply.result) ||
                    !Array.isArray(reply.output) || reply.output.length !== request.output.length)
                    throw Error('Unimplemented service or malformed host reply');
                for (const [i, range] of reply.output.entries()) {
                    const expected = request.output[i];
                    if (!range || range.address !== expected.address || !Array.isArray(range.bytes) ||
                        (expected.partial ? range.bytes.length > expected.size : range.bytes.length !== expected.size) ||
                        !range.bytes.every(b => Number.isInteger(b) && b >= 0 && b <= 255))
                        throw Error('Invalid host output range');
                }
                const snapshots=reply.output.map(range=>Uint8Array.from(range.bytes)),
                    bytes = new Uint8Array(memory.memory.buffer);
                snapshots.forEach((source,i)=>{
                    for(const span of destinations[i]) {
                        const count=Math.min(span.count,source.length-span.offset);
                        if(count>0)bytes.set(source.subarray(span.offset,span.offset+count),span.linear);
                    }
                });
                return this.finish(boundary, BigInt('0x' + reply.result));
            } finally { if (memory.hostPending === owner) memory.hostPending = null; }
        }
    }

    // Legacy SSE/SSE2 integer operations with exact fixed-width Wasm SIMD
    // semantics. Scalar signed-int conversions below construct float bits
    // explicitly; general floating arithmetic still needs its own semantics.
    const SIMD = Object.freeze({
        0xfc: 0x6e, 0xfd: 0x8e, 0xfe: 0xae, 0xd4: 0xce, // PADD b/w/d/q
        0xf8: 0x71, 0xf9: 0x91, 0xfa: 0xb1, 0xfb: 0xd1, // PSUB b/w/d/q
        0xec: 0x6f, 0xed: 0x8f, 0xdc: 0x70, 0xdd: 0x90, // signed/unsigned saturated adds
        0xe8: 0x72, 0xe9: 0x92, 0xd8: 0x73, 0xd9: 0x93, // saturated subtracts
        0xdb: 0x4e, 0xeb: 0x50, 0xef: 0x51, // PAND/POR/PXOR
        0x74: 0x23, 0x75: 0x2d, 0x76: 0x37, // PCMPEQ
        0x64: 0x27, 0x65: 0x31, 0x66: 0x3b, // PCMPGT signed
        0xda: 0x77, 0xde: 0x79, 0xea: 0x96, 0xee: 0x98, // PMIN/PMAX ub/sw
        0xe0: 0x7b, 0xe3: 0x9b, 0xd5: 0x95, // PAVG ub/uw, PMULLW
        0x63: 0x65, 0x67: 0x66, 0x6b: 0x85 // PACKSSWB/PACKUSWB/PACKSSDW
    });

    function decode(bytes, base, allowTruncatedTail) {
        const ops = []; let p = 0;
        const byte = () => { if (p >= bytes.length) throw Error('Truncated'); return bytes[p++]; };
        const immediate = n => { let v = 0n; for (let i = 0; i < n; ++i) v |= BigInt(byte()) << BigInt(8 * i); return v; };
        while (p < bytes.length && ops.length < 256) {
            const start = p, address = U64(base + BigInt(p));
            try {
                let op = byte(), rex = 0, prefix = 0, segment = 0, repeated66 = false, operand66=false, locked=false, address32=false;
                while ([0x66, 0xf2, 0xf3, 0x64, 0x65, 0x2e, 0xf0, 0x67].includes(op)) {
                    if(p-start>=15)throw Error('Instruction too long');
                    if (op === 0x64 || op === 0x65) {
                        if (segment) throw Error('Repeated segment prefix'); segment = op;
                    } else if(op===0x67) {if(address32)throw Error('Repeated address prefix');address32=true;}
                    else if(op===0x2e) {if(segment)throw Error('Repeated segment prefix');segment=op;}
                    else if(op===0xf0) {if(locked)throw Error('Repeated LOCK');locked=true;}
                    else {
                        if(prefix===0x66&&(op===0xf2||op===0xf3)){operand66=true;prefix=op;}
                        else if((prefix===0xf2||prefix===0xf3)&&op===0x66){operand66=true;}
                        else {if (prefix && !(prefix===0x66 && op===0x66)) throw Error('Repeated mandatory prefix');
                            if(prefix)repeated66=true;prefix = op;}
                    }
                    op = byte();
                }
                if (op >= 0x40 && op <= 0x4f) { rex = op; op = byte(); }
                if(address32&&op!==0x8d)throw Error('Address override outside bounded LEA');
                // MPX is not advertised by this virtual CPU. Its F2 BND
                // prefix on short conditional branches therefore has the
                // documented ordinary branch behavior, without bound checks.
                if ([0xf2,0xf3].includes(prefix) && op !== 0x0f &&
                    op!==0xae&&op!==0xaf&&
                    !(prefix===0xf2&&((op>=0x70&&op<=0x7f)||op===0xc3))&&
                    !(prefix===0xf3 && ((op===0x90 && !rex)||op===0xa4||op===0xa5||op===0xaa||op===0xab||op===0xc3))) throw Error('Unsupported legacy prefix');
                const width = rex & 8 ? 64 : prefix===0x66||operand66?16:32;
                const reg = n => ({reg: n});
                const byteReg = operand => operand.reg!==undefined && !rex && operand.reg>=4?
                    {reg:operand.reg-4,byteShift:8}:operand;
                const modrm = () => {
                    const m = byte(), mod = m >> 6, field = (m >> 3) & 7, rm = m & 7;
                    const r = reg(field + (rex & 4 ? 8 : 0));
                    if (mod === 3) return {r, m: reg(rm + (rex & 1 ? 8 : 0)), field};
                    const mem = {base: null, index: null, scale: 1, disp: 0n, relative: false};
                    if (rm === 4) {
                        const sib = byte(), b = sib & 7, index = (sib >> 3) & 7;
                        mem.scale = 1 << (sib >> 6);
                        if (index !== 4 || (rex & 2)) mem.index = index + (rex & 2 ? 8 : 0);
                        if (mod === 0 && b === 5) mem.disp = BigInt.asIntN(32, immediate(4));
                        else mem.base = b + (rex & 1 ? 8 : 0);
                    } else if (mod === 0 && rm === 5) {
                        mem.relative = true; mem.disp = BigInt.asIntN(32, immediate(4));
                    } else mem.base = rm + (rex & 1 ? 8 : 0);
                    if (mod === 1) mem.disp = BigInt.asIntN(8, immediate(1));
                    if (mod === 2) mem.disp = BigInt.asIntN(32, immediate(4));
                    return {r, m: mem, field};
                };
                let d = {address, width, segment, address32};
                const binary = {0x01: 'add', 0x03: 'add', 0x11:'adc',0x13:'adc',0x19:'sbb',0x1b:'sbb',0x29: 'sub', 0x2b: 'sub',
                    0x31: 'xor', 0x33: 'xor', 0x21: 'and', 0x23: 'and', 0x09: 'or', 0x0b: 'or',
                    0x39: 'cmp', 0x3b: 'cmp', 0x85: 'test', 0x89: 'mov', 0x8b: 'mov'};
                const byteBinary={0x00:'add',0x02:'add',0x10:'adc',0x12:'adc',0x18:'sbb',0x1a:'sbb',0x28:'sub',0x2a:'sub',0x30:'xor',0x32:'xor',
                    0x20:'and',0x22:'and',0x08:'or',0x0a:'or',0x38:'cmp',0x3a:'cmp',0x84:'test',0x88:'mov',0x8a:'mov'};
                if([0xd9,0xdb,0xdd].includes(op)&&prefix===0) {
                    const at=p,m=modrm(),register=m.m.reg!==undefined,fpOpcode=((op&7)<<8)|bytes[at];
                    if(!register&&(((op===0xd9||op===0xdd)&&m.field===0)||(op===0xdb&&(m.field===5||m.field===7))))
                        Object.assign(d,{kind:'x87-transfer',operand:m.m,load:op!==0xdb||m.field===5,
                            floatWidth:op===0xd9?32:op===0xdd?64:80,fpOpcode});
                    else if(register&&((op===0xd9&&m.field===0)||(op===0xdd&&m.field===3)))
                        Object.assign(d,{kind:'x87-transfer',load:op===0xd9,stackRegister:m.m.reg&7,fpOpcode});
                    else throw Error('Unsupported x87 operation');
                } else if(byteBinary[op]) {
                    const m=modrm(),reverse=[2,0x12,0x1a,0x2a,0x32,0x22,0x0a,0x3a,0x8a].includes(op);
                    Object.assign(d,{kind:byteBinary[op],width:8,dst:byteReg(reverse?m.r:m.m),src:byteReg(reverse?m.m:m.r)});
                } else if (binary[op]) {
                    const m = modrm(), reverse = [3,0x13,0x1b, 0x2b, 0x33, 0x23, 0x0b, 0x3b, 0x8b].includes(op);
                    Object.assign(d, {kind: binary[op], dst: reverse ? m.r : m.m, src: reverse ? m.m : m.r});
                } else if(op>=0xb0 && op<=0xb7) {
                    Object.assign(d,{kind:'mov',width:8,dst:byteReg(reg(op-0xb0+(rex&1?8:0))),src:{imm:immediate(1)}});
                } else if (op >= 0xb8 && op <= 0xbf) {
                    Object.assign(d, {kind: 'mov', dst: reg(op - 0xb8 + (rex & 1 ? 8 : 0)), src: {imm: immediate(width / 8)}});
                } else if ([0x80,0x81,0x83,0xc6,0xc7].includes(op)) {
                    const m = modrm(), kind = [0xc6,0xc7].includes(op) ? (m.field === 0 ? 'mov' : null) :
                        ['add', 'or', 'adc', 'sbb', 'and', 'sub', 'xor', 'cmp'][m.field];
                    if (!kind) throw Error('Unsupported immediate group');
                    const w=[0x80,0xc6].includes(op)?8:width, n=[0x80,0x83,0xc6].includes(op)?1:w===16?2:4;
                    Object.assign(d, {kind,width:w,dst:w===8?byteReg(m.m):m.m,src:{imm:BigInt.asIntN(n*8,immediate(n))}});
                } else if ([5, 0x0d,0x15,0x1d, 0x25, 0x2d, 0x35, 0x3d].includes(op)) {
                    const kind = {5: 'add', 13: 'or',21:'adc',29:'sbb', 37: 'and', 45: 'sub', 53: 'xor', 61: 'cmp'}[op];
                    Object.assign(d, {kind, dst: reg(0), src: {imm: BigInt.asIntN(width===16?16:32, immediate(width===16?2:4))}});
                } else if([0x04,0x0c,0x14,0x1c,0x24,0x2c,0x34,0x3c,0xa8,0xa9].includes(op)) {
                    const w=op===0xa9?width:8,n=w===8?1:w===16?2:4;
                    Object.assign(d,{kind:({4:'add',12:'or',20:'adc',28:'sbb',36:'and',44:'sub',52:'xor',60:'cmp',168:'test',169:'test'})[op],
                        width:w,dst:reg(0),src:{imm:BigInt.asIntN(n*8,immediate(n))}});
                } else if(op===0x86 || op===0x87) {
                    const m=modrm(),w=op===0x86?8:width;
                    Object.assign(d,{kind:'xchg',width:w,dst:w===8?byteReg(m.m):m.m,src:w===8?byteReg(m.r):m.r});
                } else if (op === 0xfe) {
                    const m=modrm();
                    if(m.field>1)throw Error('Unsupported FE');
                    Object.assign(d,{kind:m.field?'dec':'inc',width:8,dst:byteReg(m.m),src:{imm:1n}});
                } else if (op === 0xff) {
                    const m = modrm();
                    if (m.field <= 1) Object.assign(d, {kind: m.field ? 'dec' : 'inc', dst: m.m, src: {imm: 1n}});
                    else if (m.field === 2 || m.field === 4)
                        Object.assign(d, {kind: m.field === 2 ? 'icall' : 'ijmp', width: 64, src: m.m});
                    else throw Error('Unsupported FF');
                } else if (op === 0xf6 || op===0xf7) {
                    const m = modrm();
                    const w=op===0xf6?8:width,n=w===8?1:w===16?2:4;
                    if(m.field===0)Object.assign(d, {kind:'test',width:w,dst:w===8?byteReg(m.m):m.m,src:{imm:BigInt.asIntN(n*8,immediate(n))}});
                    else if(m.field===2)Object.assign(d,{kind:'not',width:w,dst:w===8?byteReg(m.m):m.m});
                    else if(m.field===3)Object.assign(d,{kind:'neg',width:w,dst:w===8?byteReg(m.m):m.m});
                    else if(m.field===4 || m.field===5)Object.assign(d,{kind:'wide-multiply',width:w,src:w===8?byteReg(m.m):m.m,signed:m.field===5});
                    else if([6,7].includes(m.field) && [16,32,64].includes(w))
                        Object.assign(d,{kind:'divide',width:w,src:m.m,signed:m.field===7});
                    else throw Error('Unsupported integer group');
                } else if([0xc0,0xc1,0xd0,0xd1,0xd2,0xd3].includes(op)) {
                    const m=modrm(),w=[0xc0,0xd0,0xd2].includes(op)?8:width;
                    if(![0,1,4,5,7].includes(m.field))throw Error('Unsupported shift group');
                    Object.assign(d,{kind:m.field<2?'rotate':'shift',width:w,dst:w===8?byteReg(m.m):m.m,shift:m.field,
                        src:[0xc0,0xc1].includes(op)?{imm:immediate(1)}:[0xd0,0xd1].includes(op)?{imm:1n}:{reg:1}});
                } else if(op===0xa4 || op===0xa5) {
                    Object.assign(d,{kind:'movs',width:op===0xa4?8:width,repeat:prefix===0xf3});
                } else if(op===0xaa || op===0xab) {
                    Object.assign(d,{kind:'stos',width:op===0xaa?8:width,repeat:prefix===0xf3});
                } else if(op===0xae || op===0xaf) {
                    if(segment)throw Error('Segment prefix outside bounded SCAS');
                    Object.assign(d,{kind:'scas',width:op===0xae?8:width,repeat:prefix===0xf2?2:prefix===0xf3?3:0});
                } else if(op===0x98) {
                    Object.assign(d,{kind:'extend',dst:reg(0),src:reg(0),sourceWidth:width/2,signed:true});
                } else if(op===0x99) {
                    Object.assign(d,{kind:'high-sign',dst:reg(2)});
                } else if(op===0x63 && width===64) {
                    const m=modrm();Object.assign(d,{kind:'extend',dst:m.r,src:m.m,sourceWidth:32,signed:true});
                } else if(op===0x8c) {
                    const m=modrm();if(m.field>5)throw Error('Invalid segment selector');
                    Object.assign(d,{kind:'segment-read',selector:m.field,dst:m.m,width:m.m.reg===undefined?16:width});
                } else if(op===0x8f) {
                    const m=modrm();if(m.field)throw Error('Invalid POP group');
                    Object.assign(d,{kind:'pop-rm',width:rex&8?64:prefix===0x66?16:64,dst:m.m});
                } else if (op === 0x8d) {
                    const m = modrm(); if (m.m.reg !== undefined) throw Error('Invalid LEA');
                    Object.assign(d, {kind: 'lea', dst: m.r, src: m.m});
                } else if (op === 0x69 || op === 0x6b) {
                    const m = modrm();
                    const n=op===0x6b?1:width===16?2:4;
                    Object.assign(d, {kind:width===32?'imul':'multiply',dst:m.r,src:m.m,
                        multiplier:BigInt.asIntN(n*8,immediate(n))});
                } else if (op >= 0x70 && op <= 0x7f) {
                    Object.assign(d, {kind: 'jcc', cc: op & 15, displacement: BigInt.asIntN(8, immediate(1))});
                } else if (op === 0x0f) {
                    const second = byte();
                    const packedMove = (second === 0x6f || second === 0x7f) && [0x66, 0xf3].includes(prefix);
                    const floatMove = [0x10, 0x11, 0x28, 0x29].includes(second) && [0, 0x66].includes(prefix);
                    if(second===0x1f && [0,0x66].includes(prefix)) {
                        if(modrm().field!==0)throw Error('Invalid multi-byte NOP');d.kind='nop';
                    } else if(second===0xae && prefix===0) {
                        const m=modrm();
                        if(m.m.reg!==undefined || ![0,2,3].includes(m.field))throw Error('Unsupported MXCSR/fence encoding');
                        if(m.field===0)Object.assign(d,{kind:'fxsave',operand:m.m,aligned:true,wide:!!(rex&8)});
                        else Object.assign(d,{kind:'mxcsr',width:32,operand:m.m,store:m.field===3});
                    } else if(second===0x18 && !prefix && !segment) {
                        const m=modrm();
                        if(m.m.reg!==undefined || m.field>3)throw Error('Invalid PREFETCH encoding');
                        // Intel PREFETCHh is an optional cache hint, with no
                        // architectural load or page fault. Consume the whole
                        // address encoding, but never dereference guest memory.
                        Object.assign(d,{kind:'prefetch',hint:m.field,operand:m.m});
                    } else if(second===0xa2 && prefix===0) {
                        d.kind='cpuid';
                    } else if(second===0x31 && prefix===0) {
                        d.kind='timestamp';
                    } else if([0x12,0x13,0x16,0x17].includes(second) && [0,0x66].includes(prefix)) {
                        const m=modrm(),store=!!(second&1),high=!!(second&4),register=m.m.reg!==undefined;
                        if(register && (store || prefix===0x66))throw Error('Invalid partial SSE memory move');
                        // MOVL/HPS/PD m64 preserve the other lane. Register NP
                        // 12/16 encode MOVHLPS/MOVLHPS, rather than m64 loads.
                        Object.assign(d,{kind:'scalar-float-move',width:64,dst:store?m.m:m.r,src:store?m.r:m.m,
                            clearUpper:false,sourceLane:store?(high?1:0):register?(high?0:1):0,destinationLane:high&&!store?1:0});
                    } else if(second===0x2a && [0xf2,0xf3].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'integer-to-float',width:rex&8?64:32,
                            floatWidth:prefix===0xf3?32:64,dst:m.r,src:m.m});
                    } else if(second===0x2c && [0xf2,0xf3].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'float-to-integer',width:rex&8?64:32,
                            floatWidth:prefix===0xf3?32:64,dst:m.r,src:m.m});
                    } else if(second===0x5a && prefix===0) {
                        const m=modrm();Object.assign(d,{kind:'packed-float-promotion',width:64,dst:m.r,src:m.m});
                    } else if(second===0x5a && prefix===0x66) {
                        const m=modrm();Object.assign(d,{kind:'packed-float-narrow',width:32,dst:m.r,src:m.m,aligned:true});
                    } else if(second===0x5a && [0xf2,0xf3].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'scalar-float-width',width:prefix===0xf3?64:32,
                            sourceWidth:prefix===0xf3?32:64,dst:m.r,src:m.m});
                    } else if(second===0x5b && prefix===0) {
                        const m=modrm();Object.assign(d,{kind:'packed-integer-to-float',width:32,dst:m.r,src:m.m,aligned:true});
                    } else if(second===0x5b && prefix===0xf3) {
                        const m=modrm();Object.assign(d,{kind:'packed-float-truncate',width:32,dst:m.r,src:m.m,aligned:true});
                    } else if(second===0xe6 && [0x66,0xf3].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:prefix===0x66?'packed-double-truncate':'packed-integer-to-double',
                            width:prefix===0x66?32:64,dst:m.r,src:m.m,aligned:prefix===0x66});
                    } else if([0x58,0x5c].includes(second) && prefix===0) {
                        const m=modrm();Object.assign(d,{kind:'packed-float-add',width:32,dst:m.r,src:m.m,aligned:true,subtract:second===0x5c});
                    } else if([0x59,0x5d,0x5e,0x5f].includes(second) && prefix===0) {
                        const m=modrm();Object.assign(d,{kind:'packed-float-product-select',width:32,dst:m.r,src:m.m,
                            aligned:true,multiply:second===0x59,divide:second===0x5e,maximum:second===0x5f});
                    } else if([0x10,0x11].includes(second) && [0xf2,0xf3].includes(prefix)) {
                        const m=modrm(),store=second===0x11;
                        Object.assign(d,{kind:'scalar-float-move',width:prefix===0xf3?32:64,
                            dst:store?m.m:m.r,src:store?m.r:m.m,clearUpper:!store && m.m.reg===undefined});
                    } else if([0x58,0x59,0x5c,0x5e].includes(second) && [0xf2,0xf3].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'scalar-float-arithmetic',width:prefix===0xf3?32:64,
                            dst:m.r,src:m.m,multiply:second===0x59,subtract:second===0x5c,divide:second===0x5e});
                    } else if([0x2e,0x2f].includes(second) && [0,0x66].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'scalar-float-compare',width:prefix===0x66?64:32,
                            dst:m.r,src:m.m,signalAllNaN:second===0x2f});
                    } else if(second===0xc2 && [0,0x66,0xf2,0xf3].includes(prefix)) {
                        const m=modrm(),immediate=byte(),scalar=prefix===0xf2||prefix===0xf3;
                        Object.assign(d,{kind:'vector-float-compare',width:prefix===0x66||prefix===0xf2?64:32,
                            dst:m.r,src:m.m,scalar,aligned:!scalar,predicate:immediate&7});
                    } else if((prefix===0x66 && [0x6e,0x7e,0xd6].includes(second)) || (prefix===0xf3 && second===0x7e)) {
                        const m=modrm(),store=prefix===0x66 && second!==0x6e,
                            vectorToVector=prefix===0xf3 || second===0xd6;
                        Object.assign(d,{kind:'scalar-vector',width:vectorToVector || (rex&8)?64:32,
                            dst:store?m.m:m.r,src:store?m.r:m.m,
                            srcVector:store || vectorToVector,dstVector:!store || vectorToVector});
                    } else if([0x14,0x15].includes(second) && [0,0x66].includes(prefix)) {
                        const m=modrm(),lane=prefix===0x66?8:4,first=second===0x15?8:0,shuffle=[];
                        for(let offset=first;offset<first+8;offset+=lane)for(const source of [0,16])
                            for(let b=0;b<lane;b++)shuffle.push(source+offset+b);
                        Object.assign(d,{kind:'simd',width:128,dst:m.r,src:m.m,shuffle,aligned:true});
                    } else if(second===0xc6 && [0,0x66].includes(prefix)) {
                        const m=modrm(),imm=byte(),shuffle=[],lane=prefix===0x66?8:4;
                        for(let i=0;i<16/lane;i++) {
                            const source=i<8/lane?0:16,index=lane===8?((imm>>i)&1):((imm>>(i*2))&3);
                            for(let b=0;b<lane;b++)shuffle.push(source+index*lane+b);
                        }
                        Object.assign(d,{kind:'simd',width:128,dst:m.r,src:m.m,shuffle,aligned:true});
                    } else if(second===0x51 && [0xf2,0xf3].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'scalar-float-sqrt',width:prefix===0xf3?32:64,dst:m.r,src:m.m});
                    } else if(second===0x51 && [0,0x66].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'packed-float-sqrt',width:prefix===0x66?64:32,dst:m.r,src:m.m,aligned:true});
                    } else if([0x52,0x53].includes(second) && [0,0xf3].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'float-rsqrt',width:32,dst:m.r,src:m.m,reciprocal:second===0x53,packed:prefix===0,aligned:prefix===0});
                    } else if(second===0x50 && [0,0x66].includes(prefix)) {
                        const m=modrm();if(m.m.reg===undefined)throw Error('Invalid vector mask source');
                        Object.assign(d,{kind:'vmask',width:32,dst:m.r,src:m.m,simd:prefix===0x66?0xc4:0xa4});
                    } else if(second===0xd7 && prefix===0x66) {
                        const m=modrm();if(m.m.reg===undefined)throw Error('PMOVMSKB requires an XMM register');
                        Object.assign(d,{kind:'vmask',width:32,dst:m.r,src:m.m,simd:0x64});
                    } else if([0xb6,0xb7,0xbe,0xbf].includes(second) && [0,0x66].includes(prefix)) {
                        const m=modrm(),sourceWidth=[0xb6,0xbe].includes(second)?8:16;
                        Object.assign(d,{kind:'extend',dst:m.r,src:sourceWidth===8?byteReg(m.m):m.m,sourceWidth,signed:second>=0xbe});
                    } else if(second>=0x40 && second<=0x4f && [0,0x66].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'cmov',dst:m.r,src:m.m,cc:second&15});
                    } else if(second>=0x90 && second<=0x9f && [0,0x66].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'setcc',width:8,dst:byteReg(m.m),cc:second&15});
                    } else if(second===0xba && [0,0x66].includes(prefix)) {
                        const m=modrm();if(m.field<4)throw Error('Unsupported immediate bit-string operation');
                        Object.assign(d,{kind:'bt',dst:m.m,src:{imm:immediate(1)},bitMutation:({5:'set',6:'reset',7:'complement'})[m.field]});
                    } else if([0xa3,0xab,0xb3,0xbb].includes(second) && [0,0x66].includes(prefix)) {
                        const m=modrm();if(m.m.reg===undefined)throw Error('Memory bit-string BT unsupported');
                        Object.assign(d,{kind:'bt',dst:m.m,src:m.r,bitMutation:({171:'set',179:'reset',187:'complement'})[second]});
                    } else if([0xbc,0xbd].includes(second) && [0,0x66].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'bitscan',dst:m.r,src:m.m,reverse:second===0xbd});
                    } else if([0xc0,0xc1].includes(second) && [0,0x66].includes(prefix)) {
                        const m=modrm(),w=second===0xc0?8:width;
                        Object.assign(d,{kind:'xadd',width:w,dst:w===8?byteReg(m.m):m.m,src:w===8?byteReg(m.r):m.r});
                    } else if(second===0xaf && [0,0x66].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'multiply',dst:m.r,src:m.m});
                    } else if([0x54,0x55,0x56,0x57].includes(second) && [0,0x66].includes(prefix)) {
                        const m=modrm();Object.assign(d,{kind:'simd',width:128,dst:m.r,src:m.m,
                            simd:({84:0x4e,86:0x50,87:0x51})[second],andNot:second===0x55,aligned:true});
                    } else if (packedMove || floatMove) {
                        const m = modrm(), store = [0x7f, 0x11, 0x29].includes(second);
                        Object.assign(d, {kind: 'vmov', width: 128, dst: store ? m.m : m.r, src: store ? m.r : m.m,
                            aligned: packedMove ? prefix === 0x66 : [0x28, 0x29].includes(second)});
                    } else if (prefix === 0x66 && (SIMD[second] !== undefined || second === 0xdf || second === 0xf4)) {
                        const m = modrm(); Object.assign(d, {kind: 'simd', width: 128, dst: m.r, src: m.m,
                            simd: SIMD[second], andNot: second === 0xdf, unsigned32Product:second===0xf4, aligned: true});
                    } else if (prefix === 0x66 && [0x60, 0x61, 0x62, 0x68, 0x69, 0x6a, 0x6c, 0x6d].includes(second)) {
                        const m = modrm(), lane = {0x60: 1, 0x61: 2, 0x62: 4, 0x68: 1, 0x69: 2, 0x6a: 4, 0x6c: 8, 0x6d: 8}[second];
                        const high = [0x68, 0x69, 0x6a, 0x6d].includes(second), shuffle = [];
                        for (let i = high ? 8 : 0; i < (high ? 16 : 8); i += lane)
                            for (const offset of [0, 16]) for (let b = 0; b < lane; ++b) shuffle.push(offset + i + b);
                        Object.assign(d, {kind: 'simd', width: 128, dst: m.r, src: m.m, shuffle, aligned: true});
                    } else if ([0x66,0xf2,0xf3].includes(prefix) && second === 0x70) {
                        const m = modrm(), imm = byte(), shuffle = [];
                        if(prefix===0x66) {
                            for (let i = 0; i < 4; ++i) for (let b = 0; b < 4; ++b) shuffle.push(((imm >> (2 * i)) & 3) * 4 + b);
                        } else for(let i=0;i<8;i++)for(let b=0;b<2;b++) {
                            const high=prefix===0xf3,selected=high?i>=4:i<4,
                                lane=selected?(high?4:0)+((imm>>(2*(i%4)))&3):i;
                            shuffle.push(lane*2+b);
                        }
                        Object.assign(d, {kind: 'vshuffle', width: 128, dst: m.r, src: m.m, shuffle, aligned: true});
                    } else if (prefix === 0x66 && [0x71, 0x72, 0x73].includes(second)) {
                        const m = modrm(), count = byte(), bits = {0x71: 16, 0x72: 32, 0x73: 64}[second];
                        if(m.m.reg!==undefined && second===0x73 && [3,7].includes(m.field)) {
                            // PSRLDQ/PSLLDQ shift the entire XMM by bytes,
                            // inserting zeros, rather than shifting each lane.
                            // The unsigned imm8 is not masked modulo 16.
                            const shuffle=Array.from({length:16},(_,i)=>{
                                const source=m.field===3?i+count:i-count;
                                return source>=0&&source<16?source:16;
                            });
                            Object.assign(d,{kind:'vshift',width:128,dst:m.m,shuffle,zero:count>=16});
                        } else {
                        if (m.m.reg === undefined || ![2, 4, 6].includes(m.field) || (bits === 64 && m.field === 4))
                            throw Error('Unsupported packed shift');
                        const opcode = {16: {2: 0x8d, 4: 0x8c, 6: 0x8b},
                            32: {2: 0xad, 4: 0xac, 6: 0xab}, 64: {2: 0xcd, 6: 0xcb}}[bits][m.field];
                        Object.assign(d, {kind: 'vshift', width: 128, dst: m.m, simd: opcode,
                            count: Math.min(count, bits - 1), zero: count >= bits && m.field !== 4});
                        }
                    } else if(second===0xb0 || second===0xb1) {
                        const m=modrm(),w=second===0xb0?8:width;
                        Object.assign(d,{kind:'cmpxchg',width:w,dst:w===8?byteReg(m.m):m.m,src:w===8?byteReg(m.r):m.r});
                    } else if(second===0xc7 && [0,0x66].includes(prefix)) {
                        const m=modrm();
                        if(m.field!==1 || m.m.reg!==undefined)throw Error('Invalid compare/exchange pair');
                        Object.assign(d,{kind:'cmpxchg-pair',width:rex&8?128:64,dst:m.m,aligned:!!(rex&8)});
                    } else if(second>=0xc8 && second<=0xcf && !prefix) {
                        Object.assign(d,{kind:'bswap',dst:reg((second&7)+(rex&1?8:0))});
                    } else if(prefix===0xf3 && [0xbc,0xbd].includes(second)) {
                        const m=modrm();Object.assign(d,{kind:'bitcount',dst:m.r,src:m.m,reverse:second===0xbd});
                    } else if (second === 5 && !prefix && !segment) d.kind = 'syscall';
                    else if (!prefix && second >= 0x80 && second <= 0x8f)
                        Object.assign(d, {kind: 'jcc', cc: second & 15, displacement: BigInt.asIntN(32, immediate(4))});
                    else throw Error('Unsupported 0F');
                } else if (op === 0xeb || op === 0xe9 || op === 0xe8) {
                    Object.assign(d, {kind: op === 0xe8 ? 'call' : 'jmp', displacement: BigInt.asIntN(op === 0xeb ? 8 : 32, immediate(op === 0xeb ? 1 : 4))});
                } else if (op >= 0x50 && op <= 0x5f) {
                    Object.assign(d, {kind: op < 0x58 ? 'push' : 'pop', width: 64,
                        dst: reg((op & 7) + (rex & 1 ? 8 : 0))});
                } else if(op===0x68||op===0x6a) {
                    const stackWidth=rex&8?64:prefix===0x66?16:64,immediateBits=op===0x6a?8:stackWidth===16?16:32;
                    Object.assign(d,{kind:'push-immediate',width:stackWidth,src:{imm:BigInt.asIntN(immediateBits,immediate(immediateBits/8))}});
                } else if(op===0x9c) {
                    Object.assign(d,{kind:'push-flags',width:rex&8?64:prefix===0x66?16:64});
                } else if(op===0x9d) {
                    Object.assign(d,{kind:'pop-flags',width:rex&8?64:prefix===0x66?16:64});
                } else if (op === 0x90 && !(rex & 1)) d.kind = 'nop';
                else if (op === 0xc3) d.kind = 'ret';
                else if (op === 0xc2 && prefix===0) {d.kind='ret';d.stackAdjust=Number(immediate(2));}
                else throw Error('Unsupported opcode');
                if(operand66&&!['stos','scas','movs'].includes(d.kind))throw Error('Combined repeat/operand prefix outside bounded string instruction');
                if((repeated66 || segment===0x2e) && d.kind!=='nop')throw Error('Padding prefix on non-NOP');
                // This address space has one CPU executor and unshared Wasm
                // memory. An instruction cannot yield between read and write.
                if(locked && (!['add','adc','sub','sbb','and','or','xor','inc','dec','xadd','cmpxchg','cmpxchg-pair','xchg','not','neg'].includes(d.kind) || d.dst.reg!==undefined))
                    throw Error('Invalid or unsupported LOCK instruction');
                if (p - start > 15) throw Error('Instruction too long');
                d.length = p - start; d.next = U64(base + BigInt(p));
                if (d.displacement !== undefined) d.target = U64(d.next + d.displacement);
                ops.push(d);
            } catch (error) {
                // The length of an unknown instruction is deliberately not guessed.
                // A bounded scheduler window may end inside a known instruction.
                // Only a nonempty prefix may yield for a fresh window; a truncated
                // first instruction stays unsupported so it cannot spin forever.
                const kind=allowTruncatedTail && start>0 && error.message==='Truncated'?'continuation':'unsupported';
                ops.push({kind, address, next: address, width: 64, length: 0}); break;
            }
        }
        return ops;
    }

    // resolve(addr,size,permission) returns contiguous linear pointer, -2 for
    // a split access, or -1 for a fault. 64-bit guest addresses never wrap to i32.
    function resolveBody() {
        const e = new Emit();
        // Each instance validates one mapping generation at a time. Two
        // recently used table entries avoid repeated binary searches for
        // stack/data operands. Bounds and permissions remain authoritative;
        // region.run rejects changed generations. Explicit revalidation resets
        // both slots before the same module can accept a new mapping table.
        for(let slot=0;slot<2;slot++){
            e.op(0x23,slot).tee(6).i32(ABI.maps).op(0x4f).iff();
            e.get(6).mem(0x29).set(7);e.get(6).mem(0x29,8).set(8);
            e.get(0).get(7).op(0x5a).get(0).get(7).op(0x7d).tee(9).get(8).op(0x54,0x71).iff();
            e.get(6).mem(0x28,20).get(2).op(0x71).get(2).op(0x47).iff().i32(-1).op(0x0f).end();
            if(slot===1)e.op(0x23,0,0x24,1).get(6).op(0x24,0);
            e.get(1).op(0xad).get(8).get(9).op(0x7d,0x58).iff();
            e.get(6).mem(0x28,16).get(9).op(0xa7,0x6a,0x0f).end();
            e.i32(-2).op(0x0f).end().end();
        }
        // Upper-bound search over the same sorted, non-overlapping table used
        // by JS. A large DLL set must not scan every mapping on every operand.
        e.i32(0).set(3).i32(0).mem(0x28,ABI.mapCount).set(4);
        e.block('done').block('search',true);
        e.get(3).get(4).op(0x4f).brIf('done');
        e.get(3).get(4).op(0x6a).i32(1).op(0x76).tee(5);
        e.i32(ABI.mapStride).op(0x6c).i32(ABI.maps).op(0x6a).tee(6).mem(0x29).set(7);
        e.get(0).get(7).op(0x54).iff().get(5).set(4);
        e.otherwise().get(5).i32(1).op(0x6a).set(3).end().br('search').end().end();
        e.get(3).op(0x45).iff().i32(-1).op(0x0f).end();
        e.get(3).i32(1).op(0x6b).i32(ABI.mapStride).op(0x6c).i32(ABI.maps).op(0x6a).tee(6).mem(0x29).set(7);
        e.get(6).mem(0x29,8).set(8);e.get(0).get(7).op(0x7d).tee(9).get(8).op(0x5a).iff().i32(-1).op(0x0f).end();
        e.get(6).mem(0x28,20).get(2).op(0x71).get(2).op(0x47).iff().i32(-1).op(0x0f).end();
        e.op(0x23,0,0x24,1).get(6).op(0x24,0);
        e.get(1).op(0xad).get(8).get(9).op(0x7d,0x58).iff();
        e.get(6).mem(0x28,16).get(9).op(0xa7,0x6a,0x0f).end();e.i32(-2);
        return e.body([[4,0x7f],[3,0x7e]]);
    }
    function accessBody() {
        const e = new Emit();
        // A guest access may not wrap into an unrelated low-address mapping.
        e.get(0).get(1).i32(1).op(0x6b, 0xad, 0x7c).get(0).op(0x54).iff();
        e.i32(0).get(0).mem(0x37, ABI.faultAddress);
        e.i32(0).get(2).mem(0x36, ABI.faultAccess).i32(-1).op(0x0f).end();
        e.get(0).get(1).get(2).call(0).tee(3).i32(0).op(0x4e).iff().get(3).op(0x0f).end();
        e.i32(0).set(4).block('checked').block('check', true);
        e.get(4).get(1).op(0x4f).brIf('checked');
        e.get(0).get(4).op(0xad, 0x7c).i32(1).get(2).call(0).i32(0).op(0x48).iff();
        e.i32(0).get(0).get(4).op(0xad, 0x7c).mem(0x37, ABI.faultAddress);
        e.i32(0).get(2).mem(0x36, ABI.faultAccess).i32(-1).op(0x0f).end();
        e.get(4).i32(1).op(0x6a).set(4).br('check').end().end().i32(-2);
        return e.body([[2, 0x7f]]);
    }
    function loadBody() {
        const e = new Emit();
        e.get(0).get(1).i32(READ).call(1).tee(2).i32(-1).op(0x46).iff().i64(0).op(0x0f).end();
        e.get(2).i32(0).op(0x4e).iff();
        e.get(1).i32(1).op(0x46).iff().get(2).mem(0x2d).op(0xad, 0x0f).end();
        e.get(1).i32(2).op(0x46).iff().get(2).mem(0x2f).op(0xad, 0x0f).end();
        e.get(1).i32(4).op(0x46).iff().get(2).mem(0x28).op(0xad, 0x0f).end();
        e.get(2).mem(0x29).op(0x0f).end();
        e.i32(0).set(3).i64(0).set(4).block('done').block('bytes', true);
        e.get(3).get(1).op(0x4f).brIf('done');
        e.get(4).get(0).get(3).op(0xad, 0x7c).i32(1).i32(READ).call(0).mem(0x2d).op(0xad);
        e.get(3).i32(8).op(0x6c, 0xad, 0x86, 0x84).set(4);
        e.get(3).i32(1).op(0x6a).set(3).br('bytes').end().end().get(4);
        return e.body([[2, 0x7f], [1, 0x7e]]);
    }
    function storeBody() {
        const e = new Emit();
        e.get(0).get(1).i32(WRITE).call(1).tee(3).i32(-1).op(0x46).iff().op(0x0f).end();
        e.get(3).i32(0).op(0x4e).iff();
        e.get(1).i32(1).op(0x46).iff().get(3).get(2).op(0xa7).mem(0x3a).op(0x0f).end();
        e.get(1).i32(2).op(0x46).iff().get(3).get(2).op(0xa7).mem(0x3b).op(0x0f).end();
        e.get(1).i32(4).op(0x46).iff().get(3).get(2).op(0xa7).mem(0x36).op(0x0f).end();
        e.get(3).get(2).mem(0x37).op(0x0f).end();
        e.i32(0).set(4).block('done').block('bytes', true);
        e.get(4).get(1).op(0x4f).brIf('done');
        e.get(0).get(4).op(0xad, 0x7c).i32(1).i32(WRITE).call(0);
        e.get(2).get(4).i32(8).op(0x6c, 0xad, 0x88, 0xa7).mem(0x3a);
        e.get(4).i32(1).op(0x6a).set(4).br('bytes').end().end();
        return e.body([[2, 0x7f]]);
    }
    function flagsBody() {
        const e = new Emit();
        e.get(5).i32(~0x8d5).op(0x71).set(6);
        const addBit = (shift, emit) => { e.get(6); emit(); e.i32(shift).op(0x74, 0x72).set(6); };
        addBit(6, () => e.get(4).op(0x50));
        addBit(7, () => e.get(4).get(1).i32(1).op(0x6b, 0xad, 0x88, 0xa7).i32(1).op(0x71));
        addBit(2, () => e.get(4).op(0xa7).i32(255).op(0x71, 0x69).i32(1).op(0x71).i32(1).op(0x73));
        e.get(0).i32(2).op(0x47).iff();
        addBit(4, () => e.get(2).get(3).op(0x85).get(4).op(0x85).i64(4).op(0x88, 0xa7).i32(1).op(0x71));
        e.get(0).op(0x45).iff();
        addBit(0, () => e.get(4).get(2).op(0x54));
        addBit(11, () => e.get(2).get(3).op(0x85).i64(-1).op(0x85).get(2).get(4).op(0x85, 0x83)
            .get(1).i32(1).op(0x6b, 0xad, 0x88, 0xa7).i32(1).op(0x71));
        e.otherwise();
        addBit(0, () => e.get(2).get(3).op(0x54));
        addBit(11, () => e.get(2).get(3).op(0x85).get(2).get(4).op(0x85, 0x83)
            .get(1).i32(1).op(0x6b, 0xad, 0x88, 0xa7).i32(1).op(0x71));
        e.end().end().get(6);
        return e.body([[1, 0x7f]]);
    }

    function vectorLoadBody() {
        const e = new Emit(); // (address:i64) -> v128
        e.get(0).i32(16).i32(READ).call(1).tee(1).i32(-1).op(0x46).iff();
        e.simd(0x0c, ...Array(16).fill(0)).op(0x0f).end();
        e.get(1).i32(0).op(0x4e).iff().get(1).vmem(0).op(0x0f).end();
        e.get(0).i32(8).call(2).simd(0x12);
        e.get(0).i64(8).op(0x7c).i32(8).call(2).simd(0x1e, 1);
        return e.body([[1, 0x7f]]);
    }
    function vectorStoreBody() {
        const e = new Emit(); // (address:i64, value:v128) -> void
        // Preflight all sixteen bytes before either half can be written.
        e.get(0).i32(16).i32(WRITE).call(1).tee(2).i32(-1).op(0x46).iff().op(0x0f).end();
        e.get(2).i32(0).op(0x4e).iff().get(2).get(1).vmem(0x0b).op(0x0f).end();
        e.get(0).i32(8).get(1).simd(0x1d, 0).call(3);
        e.get(0).i64(8).op(0x7c).i32(8).get(1).simd(0x1d, 1).call(3);
        return e.body([[1, 0x7f]]);
    }

    function compileBody(ops, base, codeLength, linkedRanges=null,cpuModel) {
        const cuts = new Set([String(base)]), ends = new Set(['jmp', 'jcc', 'call', 'icall', 'ijmp', 'ret', 'syscall', 'unsupported']);
        for (const d of ops) {
            if (d.target !== undefined) cuts.add(String(d.target));
            if (ends.has(d.kind)) cuts.add(String(d.next));
        }
        // Every instruction has an entry label so a budget/fault can resume
        // exactly there. Closing a label falls through as ordinary Wasm code;
        // sequential instructions do NOT re-enter the dispatcher.
        const blocks = ops.map(d => [d]);
        const entries = new Map(blocks.map((b, i) => [String(b[0].address), i]));
        const e = new Emit(), REG = i => 2 + i;
        const IP = 18, A = 19, B = 20, R = 21, ADDRESS = 22, F = 23, REM = 24, COUNT = 25, S = 26, PC = 27;
        const XMM = i => 28 + i, VA = 44, VB = 45, VR = 46, M0=47,M1=48,M2=49,M3=50;
        const F32A=51,F64A=56;
        const vectors = new Set();
        for (const d of ops) if (['vmov', 'simd', 'vshuffle', 'vshift','scalar-float-move','scalar-float-width','scalar-float-sqrt','scalar-float-arithmetic','scalar-float-compare','vector-float-compare','packed-float-promotion','packed-float-narrow','packed-float-truncate','packed-float-add','packed-integer-to-float','packed-float-product-select','packed-double-truncate','packed-integer-to-double','packed-float-sqrt','float-rsqrt'].includes(d.kind))
            for (const operand of [d.dst, d.src]) if (operand && operand.reg !== undefined) vectors.add(operand.reg);
        for(const d of ops)if(d.kind==='scalar-vector')
            for(const [operand,isVector] of [[d.dst,d.dstVector],[d.src,d.srcVector]])
                if(isVector && operand.reg!==undefined)vectors.add(operand.reg);
        for(const d of ops)if(d.kind==='vmask')vectors.add(d.src.reg);
        if(ops.some(d=>d.kind==='fxsave'))for(let i=0;i<16;i++)vectors.add(i);
        for(const d of ops)if(d.kind==='integer-to-float')vectors.add(d.dst.reg);
        for(const d of ops)if(d.kind==='float-to-integer' && d.src.reg!==undefined)vectors.add(d.src.reg);
        const exit = status => e.i32(status).set(S).br('finish');
        const fault = () => { e.i32(0).mem(0x28, ABI.faultAccess).iff(); exit(STATUS.MEMORY_FAULT); e.end(); };
        const normalize = width => {
            if (width === 32) e.op(0xa7, 0xad);
            else if (width === 8) e.i64(255).op(0x83);
            else if (width === 16) e.i64(65535).op(0x83);
        };
        const addr = (operand, d, useSegment = true, rspDelta=0) => {
            e.i64(operand.disp);
            if (operand.relative) e.i64(d.next).op(0x7c);
            if (operand.base !== null) {e.get(REG(operand.base));if(operand.base===4&&rspDelta)e.i64(rspDelta).op(0x7c);e.op(0x7c);}
            if (operand.index !== null) e.get(REG(operand.index)).i64(operand.scale).op(0x7e, 0x7c);
            if (d.address32) normalize(32);
            if (useSegment && d.segment) e.i32(0).mem(0x29, d.segment === 0x64 ? ABI.fsBase : ABI.gsBase).op(0x7c);
        };
        const read = (operand, d, local) => {
            if (operand.reg !== undefined) {
                e.get(REG(operand.reg)); if (operand.byteShift) e.i64(operand.byteShift).op(0x88);
                normalize(d.width); e.set(local);
            }
            else if (operand.imm !== undefined) { e.i64(operand.imm); normalize(d.width); e.set(local); }
            else { addr(operand, d); e.tee(ADDRESS).i32(d.width / 8).call(2).set(local); fault(); }
        };
        const write = (operand, d, local) => {
            if (operand.reg !== undefined) {
                if(d.width<32) {
                    const shift=operand.byteShift||0,mask=((1n<<BigInt(d.width))-1n)<<BigInt(shift);
                    e.get(REG(operand.reg)).i64(~mask).op(0x83).get(local);normalize(d.width);
                    if(shift)e.i64(shift).op(0x86);e.op(0x84).set(REG(operand.reg));
                } else {e.get(local); normalize(d.width); e.set(REG(operand.reg));}
            }
            else { addr(operand, d); e.tee(ADDRESS).i32(d.width / 8).get(local).call(3); fault(); }
        };
        const preflightWrite=(operand,d)=>{
            if(operand.reg!==undefined)return;
            addr(operand,d);e.i32(d.width/8).i32(WRITE).call(1).op(0x1a);fault();
        };
        const vectorAddress = (operand, d, access) => {
            addr(operand, d); e.set(ADDRESS);
            if (d.aligned) {
                e.get(ADDRESS).i64(15).op(0x83, 0x50, 0x45).iff();
                e.i32(0).get(ADDRESS).mem(0x37, ABI.faultAddress);
                e.i32(0).i32(access).mem(0x36, ABI.faultAccess); exit(STATUS.ALIGNMENT_FAULT); e.end();
            }
        };
        const vread = (operand, d, local) => {
            if (operand.reg !== undefined) e.get(XMM(operand.reg)).set(local);
            else { vectorAddress(operand, d, READ); e.get(ADDRESS).call(5).set(local); fault(); }
        };
        const vwrite = (operand, d, local) => {
            if (operand.reg !== undefined) e.get(local).set(XMM(operand.reg));
            else { vectorAddress(operand, d, WRITE); e.get(ADDRESS).get(local).call(6); fault(); }
        };
        const scalarFloatRead=(operand,d,local)=> {
            if(operand.reg===undefined)read(operand,d,local);
            else {e.get(XMM(operand.reg));if(d.width===32)e.simd(0x1b,0).op(0xad);else e.simd(0x1d,d.sourceLane||0);e.set(local);}
        };
        const scalarFloatWrite=(d,local)=> {
            if(d.clearUpper)e.simd(0x0c,...Array(16).fill(0));else e.get(XMM(d.dst.reg));
            e.get(local);if(d.width===32)e.op(0xa7).simd(0x1c,0);else e.simd(0x1e,d.destinationLane||0);
            e.set(XMM(d.dst.reg));
        };
        const defaultFloatMode=()=> {
            // All masks and nearest-even remain required. DAZ/FTZ do not
            // affect the normal/zero subset; each arithmetic caller either
            // models subnormals/tiny results or rejects them before publishing.
            // Preserve both controls and every sticky status flag.
            e.i32(0).mem(0x28,ABI.mxcsr).i32(0x7f80).op(0x71).i32(0x1f80).op(0x47).iff();
            exit(STATUS.UNSUPPORTED);e.end();
        };
        const integerFloatBits=floatWidth=>{
                    const precision=floatWidth===32?24:53,fraction=precision-1,bias=floatWidth===32?127:1023;
                    e.get(A).i64(0).op(0x53).iff().i64(0).get(A).op(0x7d).set(M0);
                    e.otherwise().get(A).set(M0).end();
                    e.i64(0).set(R).i64(0).set(M3);
                    e.get(M0).op(0x50,0x45).iff();
                    e.i64(64).get(M0).op(0x79,0x7d).set(B);
                    e.get(B).i64(precision).op(0x56).iff();
                    e.get(B).i64(precision).op(0x7d).set(M1);
                    e.get(M0).get(M1).op(0x88).set(M2);
                    e.get(M0).i64(1).get(M1).op(0x86).i64(1).op(0x7d,0x83).set(M3);
                    e.get(M3).op(0x50,0x45).iff();
                    e.i32(0).mem(0x28,ABI.mxcsr).i32(0x6000).op(0x71,0x45).iff();
                    // Nearest-even: greater-than-half, or exact tie with odd q.
                    e.i64(1).get(M1).i64(1).op(0x7d,0x86).set(ADDRESS);
                    e.get(M3).get(ADDRESS).op(0x56).get(M3).get(ADDRESS).op(0x51)
                        .get(M2).i64(1).op(0x83,0xa7,0x71,0x72).iff();
                    e.get(M2).i64(1).op(0x7c).set(M2);e.end();
                    e.otherwise();
                    // Directed rounding increments magnitude for negative/down
                    // or positive/up. Toward-zero never increments magnitude.
                    e.i32(0).mem(0x28,ABI.mxcsr).i32(0x6000).op(0x71).i32(0x2000).op(0x46)
                        .get(A).i64(0).op(0x53,0x71);
                    e.i32(0).mem(0x28,ABI.mxcsr).i32(0x6000).op(0x71).i32(0x4000).op(0x46)
                        .get(A).i64(0).op(0x59,0x71,0x72).iff();
                    e.get(M2).i64(1).op(0x7c).set(M2);e.end().end().end();
                    // Rounding may carry out of the significand.
                    e.get(M2).i64(1n<<BigInt(precision)).op(0x51).iff();
                    e.get(M2).i64(1).op(0x88).set(M2);e.get(B).i64(1).op(0x7c).set(B);e.end();
                    e.otherwise();
                    e.get(M0).i64(precision).get(B).op(0x7d,0x86).set(M2);e.end();
                    e.get(B).i64(bias-1).op(0x7c).i64(fraction).op(0x86)
                        .get(M2).i64((1n<<BigInt(fraction))-1n).op(0x83,0x84).set(R);
                    e.get(A).i64(0).op(0x53).iff();e.get(R).i64(1n<<BigInt(floatWidth-1)).op(0x84).set(R);e.end().end();
                    e.get(M3).op(0x50,0x45).iff();
                    e.i32(0).i32(0).mem(0x28,ABI.mxcsr).i32(0x20).op(0x72).mem(0x36,ABI.mxcsr);e.end();
        };
        const rejectSubnormal=(local,exponent,fraction)=> {
            e.get(local).i64(exponent).op(0x83,0x50).get(local).i64(fraction).op(0x83,0x50,0x45,0x71).iff();
            exit(STATUS.UNSUPPORTED);e.end();
        };
        const flushDenormalInput=(local,exponent,sign)=> {
            // CVTT ignores rounding and FTZ; DAZ changes only subnormal
            // input to signed zero, suppressing the resulting precision flag.
            e.get(local).i64(exponent).op(0x83,0x50)
                .i32(0).mem(0x28,ABI.mxcsr).i32(0x40).op(0x71,0x45,0x45,0x71).iff();
            e.get(local).i64(sign).op(0x83).set(local);e.end();
        };
        const floatFlag=flag=>e.i32(0).i32(0).mem(0x28,ABI.mxcsr).i32(flag).op(0x72).mem(0x36,ABI.mxcsr);
        const promoteFloat32=(raw,fp)=> {
            // Expand subnormal encodings with integers. The normal/zero path
            // can use Wasm promotion without depending on native FTZ controls.
            e.get(raw).i64(0x7f800000n).op(0x83,0x50).get(raw).i64(0x7fffffn).op(0x83,0x50,0x45,0x71).iff();
            e.get(raw).i64(0x7fffffn).op(0x83).set(M1);
            e.i64(63).get(M1).op(0x79,0x7d).set(M2);
            e.get(raw).i64(0x80000000n).op(0x83).i64(32).op(0x86)
                .get(M2).i64(874).op(0x7c).i64(52).op(0x86,0x84)
                .get(M1).i64(1).get(M2).op(0x86,0x85).i64(52).get(M2).op(0x7d,0x86,0x84,0xbf).set(fp);
            e.otherwise().get(raw).op(0xa7,0xbe,0xbb).set(fp).end();
        };
        const finishFloat32=(pendingFlag,extra)=> {
            e.get(F64A+2).op(0xb6,0xbc,0xad).set(R);
            const inexact=()=>{
                promoteFloat32(R,F64A+3);
                e.get(F64A+3).get(F64A+2).op(0x62);
                if(extra)e.get(F64A+4).i64(0).op(0xbf,0x62,0x72);
            };
            // Intel tests tininess after precision rounding with an unbounded
            // exponent, even when gradual underflow would round to min-normal.
            e.get(F64A+2).op(0xbd).i64(0x7fffffffffffffffn).op(0x83).set(M0);
            e.get(M0).i64(0xfffffffn).op(0x7c).get(M0).i64(29).op(0x88).i64(1).op(0x83,0x7c)
                .i64(0xffffffffe0000000n).op(0x83).i64(0x3810000000000000n).op(0x54)
                .get(F64A+2).i64(0).op(0xbf,0x62,0x71).iff();
            e.i32(0).mem(0x28,ABI.mxcsr).i32(0x8000).op(0x71).iff();
            e.get(R).i64(0x80000000n).op(0x83).set(R);pendingFlag(0x30);
            e.otherwise();inexact();e.iff();pendingFlag(0x30);e.end().end();
            e.otherwise();
            e.get(R).i64(0x7fffffffn).op(0x83).i64(0x7f800000n).op(0x51).iff();pendingFlag(0x28);
            e.otherwise();inexact();e.iff();pendingFlag(0x20);e.end().end().end();
        };
        const arithmeticFloat32=(d,pendingFlag)=> {
            // Finite products are exact in f64. Addition uses TwoSum to retain
            // discarded low bits for PE. Division's odd integer denominator
            // determines exactness without a rounded multiply-back heuristic.
            // NaN selection/status use guest bits rather than host NaN rules.
            flushDenormalInput(A,0x7f800000n,0x80000000n);
            flushDenormalInput(B,0x7f800000n,0x80000000n);
            const nan=raw=>e.get(raw).i64(0x7fffffffn).op(0x83).i64(0x7f800000n).op(0x56);
            const inf=raw=>e.get(raw).i64(0x7fffffffn).op(0x83).i64(0x7f800000n).op(0x51),
                zero=raw=>e.get(raw).i64(0x7fffffffn).op(0x83,0x50),
                sign=()=>e.get(A).get(B).op(0x85).i64(0x80000000n).op(0x83),
                invalid=()=>{e.i64(0xffc00000n).set(R);pendingFlag(1);},
                finite=()=> {
                    promoteFloat32(A,F64A);promoteFloat32(B,F64A+1);
                    if(d.multiply)e.get(F64A).get(F64A+1).op(0xa2).set(F64A+2);
                    else if(d.divide) {
                        e.get(F64A).get(F64A+1).op(0xa3).set(F64A+2);
                        for(const [raw,tmp] of [[A,M0],[B,M1]]) {
                            e.get(raw).i64(0x7fffffn).op(0x83).set(tmp);
                            e.get(raw).i64(0x7f800000n).op(0x83,0x50,0x45).iff();
                            e.get(tmp).i64(0x800000n).op(0x84).set(tmp);e.end();
                        }
                        // Both integers fit 24 bits; B is nonzero here. Powers
                        // of two only scale the quotient, including subnormals.
                        e.get(M1).get(M1).op(0x7a,0x88).set(M1);
                        e.get(M0).get(M1).op(0x82,0x50,0x45,0xb8).set(F64A+4);
                    } else {
                        e.get(F64A).get(F64A+1).op(0xa0).set(F64A+2);
                        e.get(F64A+2).get(F64A).op(0xa1).set(F64A+3); // bv
                        e.get(F64A+2).get(F64A+3).op(0xa1).set(F64A+4); // av
                        e.get(F64A).get(F64A+4).op(0xa1)
                            .get(F64A+1).get(F64A+3).op(0xa1,0xa0).set(F64A+4);
                    }
                    finishFloat32(pendingFlag,!d.multiply);
                };
            nan(A);nan(B);e.op(0x72).iff();
            for(const raw of [A,B]) {
                nan(raw);e.get(raw).i64(0x400000n).op(0x83,0x50,0x71).iff();pendingFlag(1);e.end();
            }
            nan(A);e.iff().get(A).i64(0x400000n).op(0x84).set(R);
            e.otherwise().get(B).i64(0x400000n).op(0x84).set(R).end();
            e.otherwise();
            for(const raw of [A,B]) {
                e.get(raw).i64(0x7f800000n).op(0x83,0x50).get(raw).i64(0x7fffffn).op(0x83,0x50,0x45,0x71);
                // Divide-by-zero takes precedence over a denormal numerator.
                if(d.divide){zero(B);e.op(0x45,0x71);}
                e.iff();
                pendingFlag(2);e.end();
            }
            if(d.subtract)e.get(B).i64(0x80000000n).op(0x85).set(B);
            if(d.multiply) {
                inf(A);inf(B);e.op(0x72).iff();zero(A);zero(B);e.op(0x72).iff();invalid();
                e.otherwise();sign();e.i64(0x7f800000n).op(0x84).set(R).end();
                e.otherwise();finite();e.end();
            } else if(d.divide) {
                inf(A);inf(B);e.op(0x71);zero(A);zero(B);e.op(0x71,0x72).iff();invalid();
                e.otherwise();inf(A);e.iff();sign();e.i64(0x7f800000n).op(0x84).set(R);
                e.otherwise();inf(B);e.iff();sign();e.set(R);
                e.otherwise();zero(B);e.iff();sign();e.i64(0x7f800000n).op(0x84).set(R);pendingFlag(4);
                e.otherwise();finite();e.end().end().end().end();
            } else {
                inf(A);inf(B);e.op(0x72).iff();
                inf(A);inf(B);e.op(0x71).get(A).get(B).op(0x85).i64(0x80000000n).op(0x83,0x50,0x45,0x71).iff();invalid();
                e.otherwise();inf(A);e.iff().get(A).set(R);e.otherwise().get(B).set(R).end().end();
                e.otherwise();finite();e.end();
            }
            e.end();
        };
        const retire = next => {
            if (next !== undefined) e.i64(next).set(IP);
            e.get(REM).i32(1).op(0x6b).set(REM); e.get(COUNT).i32(1).op(0x6a).set(COUNT);
        };
        const smc = size => {
            // Also handle a store wrapping around the top of the x64 space.
            const ranges=linkedRanges||[{base,size:codeLength}];
            const top=1n<<64n;
            e.get(ADDRESS).i64(size).op(0x7c).get(ADDRESS).op(0x54).iff();
            exit(STATUS.INVALIDATED);e.end();
            if(ranges.length>1){
                // Stack/data writes normally lie outside every code island.
                // Reject that common case once, before testing individual
                // islands. A write inside the envelope still checks every
                // actual span, including gaps and partial overlaps.
                const low=ranges.reduce((v,r)=>r.base<v?r.base:v,ranges[0].base),
                    high=ranges.reduce((v,r)=>r.base+BigInt(r.size)>v?r.base+BigInt(r.size):v,0n);
                if(high===top)e.i32(1);else e.get(ADDRESS).i64(high).op(0x54);
                e.get(ADDRESS).i64(size).op(0x7c).i64(low).op(0x56,0x71).iff();
            }
            ranges.forEach((range,i)=>{
                if(range.base+BigInt(range.size)===top)e.i32(1);
                else e.get(ADDRESS).i64(range.base+BigInt(range.size)).op(0x54);
                e.get(ADDRESS).i64(size).op(0x7c).i64(range.base).op(0x56,0x71);
                if(i)e.op(0x72);
            });
            e.iff();
            exit(STATUS.INVALIDATED); e.end();
            if(ranges.length>1)e.end();
        };
        const jump = target => e.i32(entries.get(String(target)) ?? -1).set(PC).br('dispatch');
        const dynamicJump=()=>{
            if(linkedRanges)e.get(IP).call(8).set(PC).br('dispatch');
            else exit(STATUS.DISPATCH);
        };
        const flagBit = bit => e.get(F).i32(bit).op(0x76).i32(1).op(0x71);
        const condition = cc => {
            switch (cc >> 1) {
            case 0: flagBit(11); break;
            case 1: flagBit(0); break;
            case 2: flagBit(6); break;
            case 3: flagBit(0); flagBit(6); e.op(0x72); break;
            case 4: flagBit(7); break;
            case 5: flagBit(2); break;
            case 6: flagBit(7); flagBit(11); e.op(0x73); break;
            case 7: flagBit(6); flagBit(7); flagBit(11); e.op(0x73, 0x72); break;
            }
            if (cc & 1) e.op(0x45);
        };
        for (let i = 0; i < 16; ++i) e.i32(0).mem(0x29, i * 8).set(REG(i));
        for (const i of vectors) e.i32(0).vmem(0, ABI.xmm + 16 * i).set(XMM(i));
        e.i32(0).mem(0x29, ABI.rip).set(IP); e.i32(0).mem(0x28, ABI.flags).set(F);
        e.get(0).set(REM).get(1).set(PC).i32(0).set(COUNT).i32(0).set(S);
        e.i32(0).i32(0).mem(0x36, ABI.faultAccess);
        e.i32(0).i64(0).mem(0x37, ABI.faultAddress);
        e.block('finish').block('dispatch', true).block('invalid');
        for (let i = blocks.length - 1; i >= 0; --i) e.block('case' + i);
        e.get(PC).table(blocks.map((_, i) => 'case' + i), 'invalid');
        for (let bi = 0; bi < blocks.length; ++bi) {
            e.end();
            for (const d of blocks[bi]) {
                e.get(REM).op(0x45).iff(); exit(STATUS.BUDGET); e.end();
                if (['unsupported','syscall','continuation'].includes(d.kind)) {
                    exit(d.kind === 'syscall' ? STATUS.HOST_CALL : d.kind==='continuation'?STATUS.DISPATCH:STATUS.UNSUPPORTED); break;
                }
                if (d.kind === 'jmp' || d.kind === 'jcc') {
                    if (d.kind === 'jcc') {
                        condition(d.cc); e.iff(); retire(d.target); jump(d.target);
                        e.otherwise(); retire(d.next); jump(d.next); e.end();
                    } else { retire(d.target); jump(d.target); }
                    break;
                }
                if (d.kind === 'icall' || d.kind === 'ijmp') {
                    // Resolve before changing RSP: CALL [rsp] reads the old stack.
                    read(d.src, d, A);
                    if (d.kind === 'icall') {
                        e.get(REG(4)).i64(8).op(0x7d).tee(ADDRESS).i32(8).i64(d.next).call(3); fault();
                        e.get(ADDRESS).set(REG(4));
                    }
                    e.get(A).set(IP); retire();
                    if (d.kind === 'icall') smc(8);
                    dynamicJump(); break;
                }
                if (d.kind === 'push' || d.kind === 'push-immediate' || d.kind==='push-flags' || d.kind === 'call') {
                    const bytes=d.kind==='call'?8:d.width/8;
                    if (d.kind === 'push') e.get(REG(d.dst.reg)).set(R);
                    else if(d.kind==='push-flags')e.get(F).i32(~0x30000).op(0x71,0xad).set(R);
                    else if(d.kind==='push-immediate')read(d.src,d,R);else e.i64(d.next).set(R);
                    e.get(REG(4)).i64(bytes).op(0x7d).tee(ADDRESS).i32(bytes).get(R).call(3); fault();
                    e.get(ADDRESS).set(REG(4)); retire(d.kind === 'call' ? d.target : d.next); smc(bytes);
                    if (d.kind === 'call') { jump(d.target); break; }
                    continue;
                }
                if(d.kind==='pop-flags') {
                    const size=d.width/8,mask=d.width===16?0xcd5:0x200cd5;
                    e.get(REG(4)).tee(ADDRESS).i32(size).call(2).set(R);fault();
                    // User-mode CPL3: IOPL cannot change, and IF changes only
                    // when the existing IOPL is3. RF is cleared by execution;
                    // VM/VIP/VIF retain their prior values. Debug single-step,
                    // alignment-check and nested-task delivery need their own
                    // CPU exceptions; never silently enable them here.
                    e.get(F).i32(0x44100).op(0x71).iff();exit(STATUS.UNSUPPORTED);e.end();
                    e.get(R).i64(d.width===16?0x4100:0x44100).op(0x83,0x50,0x45).iff();exit(STATUS.UNSUPPORTED);e.end();
                    e.get(F).i32(~(mask|0x10000)).op(0x71).get(R).op(0xa7).i32(mask).op(0x71,0x72).i32(2).op(0x72).set(F);
                    e.get(F).i32(0x3000).op(0x71).i32(0x3000).op(0x46).iff();
                    e.get(F).i32(~0x200).op(0x71).get(R).op(0xa7).i32(0x200).op(0x71,0x72).set(F);e.end();
                    e.get(REG(4)).i64(size).op(0x7c).set(REG(4));retire(d.next);continue;
                }
                if (d.kind === 'pop' || d.kind === 'ret') {
                    e.get(REG(4)).i32(8).call(2).set(R); fault();
                    e.get(REG(4)).i64(8+(d.kind==='ret'?(d.stackAdjust||0):0)).op(0x7c).set(REG(4));
                    if (d.kind === 'pop') { e.get(R).set(REG(d.dst.reg)); retire(d.next); }
                    else { e.get(R).set(IP); retire(); dynamicJump(); break; }
                    continue;
                }
                if(d.kind==='pop-rm') {
                    const bytes=d.width/8;e.get(REG(4)).i32(bytes).call(2).set(R);fault();
                    // POP m evaluates its destination using the incremented
                    // stack pointer, but publishes RSP only after a full store.
                    if(d.dst.reg===undefined){
                        addr(d.dst,d,true,bytes);e.tee(ADDRESS).i32(bytes).get(R).call(3);fault();
                        e.get(REG(4)).i64(bytes).op(0x7c).set(REG(4));retire(d.next);smc(bytes);
                    }else{
                        e.get(REG(4)).i64(bytes).op(0x7c).set(REG(4));write(d.dst,d,R);retire(d.next);
                    }
                    continue;
                }
                if(d.kind==='segment-read') {
                    e.i32(0).mem(0x2f,ABI.segments+d.selector*2).op(0xad).set(R);
                    write(d.dst,d,R);retire(d.next);if(d.dst.reg===undefined)smc(2);continue;
                }
                if(d.kind==='x87-transfer') {
                    // Exact 80-bit transport with physical tags and TOP. This
                    // does not approximate extended precision using f64.
                    e.i32(0).mem(0x2f,ABI.x87+2).op(0xad).set(M3);
                    e.get(M3).i64(0x80).op(0x83,0x50,0x45).iff();exit(STATUS.UNSUPPORTED);e.end();
                    e.get(M3).i64(11).op(0x88).i64(7).op(0x83).set(M2);
                    const slot=()=>e.get(M0).op(0xa7),tag=()=>e.i32(0).mem(0x2d,ABI.x87+4).op(0xad),
                        requireTag=(occupied)=>{tag();e.i64(1).get(M0).op(0x86,0x83,0x50);if(!occupied)e.op(0x45);e.iff();exit(STATUS.UNSUPPORTED);e.end();},
                        index=()=>e.get(M0).i64(16).op(0x7e).i64(ABI.x87+32).op(0x7c).set(M0);
                    if(d.load) {
                        e.get(M2).i64(7).op(0x7c).i64(7).op(0x83).set(M0);requireTag(false);
                        if(d.stackRegister!==undefined) {
                            e.get(M2).i64(d.stackRegister).op(0x7c).i64(7).op(0x83).set(M0);requireTag(true);index();
                            slot().mem(0x29).set(A);slot().mem(0x2f,8).op(0xad).set(B);
                            // Raw stack NaNs/unsupported encodings need x87
                            // exception delivery beyond this transfer subset.
                            e.get(B).i64(0x7fff).op(0x83).i64(0x7fff).op(0x51)
                                .get(A).i64(0xc000000000000000n).op(0x83).i64(0x8000000000000000n).op(0x51,0x71)
                                .get(A).i64(0x7fffffffffffffffn).op(0x83,0x50,0x45,0x71).iff();
                            exit(STATUS.UNSUPPORTED);e.end();
                            e.get(B).i64(0x7fff).op(0x83,0x50,0x45)
                                .get(A).i64(0x8000000000000000n).op(0x83,0x50,0x71).iff();exit(STATUS.UNSUPPORTED);e.end();
                        } else {
                            addr(d.operand,d);e.set(ADDRESS);const n=d.floatWidth/8;
                            e.get(ADDRESS).i32(n).i32(READ).call(1).op(0x1a);fault();
                            e.get(ADDRESS).i32(Math.min(n,8)).call(2).set(A);fault();
                            if(d.floatWidth===80){e.get(ADDRESS).i64(8).op(0x7c).i32(2).call(2).set(B);fault();}
                            else {
                                e.i32(0).mem(0x2f,ABI.x87).i32(3).op(0x71).i32(3).op(0x47).iff();exit(STATUS.UNSUPPORTED);e.end();
                                const bits=d.floatWidth,frac=bits===32?23:52,shift=63-frac,bias=bits===32?127:1023,max=bits===32?255:2047,
                                    fraction=(1n<<BigInt(frac))-1n;
                                e.get(A).i64(bits-1).op(0x88).i64(15).op(0x86).set(B);
                                e.get(A).i64(frac).op(0x88).i64(max).op(0x83).set(M1);
                                e.get(A).i64(fraction).op(0x83).set(A);
                                e.get(M1).i64(max).op(0x51).iff();
                                e.get(A).op(0x50,0x45).get(A).i64(1n<<BigInt(frac-1)).op(0x83,0x50,0x71).iff();
                                e.get(M3).i64(1).op(0x84).set(M3);e.get(A).i64(1n<<BigInt(frac-1)).op(0x84).set(A);e.end();
                                e.get(A).i64(shift).op(0x86).i64(0x8000000000000000n).op(0x84).set(A);
                                e.get(B).i64(0x7fff).op(0x84).set(B);
                                e.otherwise().get(M1).op(0x50).iff();
                                e.get(A).op(0x50,0x45).iff();e.get(A).op(0x79).set(M1);
                                e.get(A).get(M1).op(0x86).set(A);e.get(B).i64(16383-bias+1+shift).get(M1).op(0x7d,0x84).set(B);
                                e.get(M3).i64(2).op(0x84).set(M3);e.end();
                                e.otherwise();e.get(A).i64(1n<<BigInt(frac)).op(0x84).i64(shift).op(0x86).set(A);
                                e.get(B).get(M1).i64(16383-bias).op(0x7c,0x84).set(B);e.end().end();
                            }
                        }
                        e.get(M2).i64(7).op(0x7c).i64(7).op(0x83).set(M2);
                        e.get(M2).set(M0);index();slot().get(A).mem(0x37);slot().get(B).mem(0x37,8);
                        e.i32(0);tag();e.i64(1).get(M2).op(0x86,0x84,0xa7).mem(0x3a,ABI.x87+4);
                    } else {
                        e.get(M2).set(M0);requireTag(true);index();slot().mem(0x29).set(A);slot().mem(0x2f,8).op(0xad).set(B);
                        if(d.stackRegister!==undefined) {
                            e.get(M2).i64(d.stackRegister).op(0x7c).i64(7).op(0x83).set(M0);index();
                            slot().get(A).mem(0x37);slot().get(B).mem(0x37,8);
                            e.i32(0);tag();e.i64(1).get(M2).i64(d.stackRegister).op(0x7c).i64(7).op(0x83,0x86,0x84,0xa7).mem(0x3a,ABI.x87+4);
                        } else {
                            addr(d.operand,d);e.set(ADDRESS);e.get(ADDRESS).i32(10).i32(WRITE).call(1).op(0x1a);fault();
                            e.get(ADDRESS).i32(8).get(A).call(3);e.get(ADDRESS).i64(8).op(0x7c).i32(2).get(B).call(3);
                        }
                        e.i32(0);tag();e.i64(1).get(M2).op(0x86).i64(-1).op(0x85,0x83,0xa7).mem(0x3a,ABI.x87+4);
                        e.get(M2).i64(1).op(0x7c).i64(7).op(0x83).set(M2);
                    }
                    e.i32(0).get(M3).i64(~0x3a00).op(0x83).get(M2).i64(11).op(0x86,0x84,0xa7).mem(0x3b,ABI.x87+2);
                    e.i32(0).i32(d.fpOpcode).mem(0x3b,ABI.x87+6);e.i32(0).i64(d.address).mem(0x37,ABI.x87+8);
                    if(d.operand)e.i32(0).get(ADDRESS).mem(0x37,ABI.x87+16);
                    retire(d.next);if(!d.load&&d.operand)smc(10);continue;
                }
                if(d.kind==='fxsave') {
                    // Save real x87 state in logical stack order, with the
                    // physical abridged tags specified by FXSAVE/FXSAVE64.
                    // Intel SDM: software bytes464..511 must remain untouched.
                    vectorAddress(d.operand,d,WRITE);
                    e.get(ADDRESS).i32(416).i32(WRITE).call(1).op(0x1a);fault();
                    for(let offset=0;offset<160;offset+=8){
                        e.get(ADDRESS).i64(offset).op(0x7c).i32(8);
                        if(offset===0)e.i32(0).mem(0x29,ABI.x87);
                        else if(offset===8||offset===16){e.i32(0).mem(0x29,ABI.x87+offset);if(!d.wide)e.i64(0xffffffffn).op(0x83);}
                        else if(offset===24)e.i32(0).mem(0x28,ABI.mxcsr).op(0xad).i64(0xffff00000000n).op(0x84);
                        else {
                            e.i32(0).mem(0x2f,ABI.x87+2).i32(11).op(0x76).i32((offset-32)/16|0).op(0x6a).i32(7).op(0x71)
                                .i32(16).op(0x6c).i32(ABI.x87+32+(offset%16)).op(0x6a).mem(0x29);
                        }
                        e.call(3);
                    }
                    for(let i=0;i<16;i++)e.get(ADDRESS).i64(160+i*16).op(0x7c).get(XMM(i)).call(6);
                    retire(d.next);smc(416);continue;
                }
                if (d.kind === 'nop' || d.kind === 'prefetch') { retire(d.next); continue; }
                if(d.kind==='timestamp') {
                    // Imported function0 returns only virtual ticks. Legacy
                    // RDTSC zero-extends EDX:EAX and preserves every flag.
                    e.op(0x10,0).set(R);e.get(R).i64(0xffffffffn).op(0x83).set(REG(0));
                    e.get(R).i64(32).op(0x88).set(REG(2));retire(d.next);continue;
                }
                if(d.kind==='cpuid') {
                    // A deterministic emulated CPU model. Configured logical
                    // processors are time-sliced by the Windows scheduler;
                    // they never imply parallel WebKit executors. The standard
                    // Intel-compatible profile marks itself as a hypervisor.
                    // No advertised AVX/XSAVE/RDRAND or additional SIMD ISA.
                    // Baseline x64/SSE2 execution is still under development;
                    // unsupported instructions remain explicit CPU faults.
                    e.get(REG(0)).i64(0xffffffffn).op(0x83).set(A);
                    for(const r of [0,1,2,3])e.i64(0).set(REG(r));
                    const vendor=cpuModel.vendor,intel=vendor==='GenuineIntel',count=cpuModel.processorCount,
                        word=(t,at)=>BigInt(t.charCodeAt(at)|t.charCodeAt(at+1)<<8|t.charCodeAt(at+2)<<16|t.charCodeAt(at+3)<<24) & 0xffffffffn,
                        leaves=[[0,[1n,word(vendor,8),word(vendor,4),word(vendor,0)]],
                            [1,[0x601n,intel?0x80000000n:0n,0x06008010n|(count>1?0x10000000n:0n),BigInt(count)<<16n]],
                            [0x80000000,[0x80000008n,0n,0n,0n]],
                            [0x80000001,[0n,0n,0x20100000n,0n]],
                            [0x80000008,[0x3030n,0n,0n,0n]]];
                    if(intel){const hypervisor='HALLOWWASMVM';leaves.push([0x40000000,[0x40000000n,word(hypervisor,4),word(hypervisor,8),word(hypervisor,0)]]);}
                    for(const [leaf,values] of leaves) {
                        e.get(A).i64(leaf).op(0x51).iff();for(let i=0;i<4;i++)e.i64(values[i]).set(REG(i));e.end();
                    }
                    retire(d.next);continue;
                }
                if(d.kind==='extend') {
                    read(d.src,{...d,width:d.sourceWidth},R);
                    if(d.signed) {
                        e.get(R).op(({8:0xc2,16:0xc3,32:0xc4})[d.sourceWidth]);e.set(R);
                    }
                    write(d.dst,d,R);retire(d.next);continue;
                }
                if(d.kind==='high-sign') {
                    e.get(REG(0)).i64(64-d.width).op(0x86).i64(63).op(0x87).set(R);
                    write(d.dst,d,R);retire(d.next);continue;
                }
                if(d.kind==='cmov') {
                    // Intel specifies the memory source is read even if cc is false.
                    read(d.src,d,R);condition(d.cc);e.iff();write(d.dst,d,R);e.end();
                    // A 32-bit destination always clears its upper half.
                    if(d.width===32){e.get(REG(d.dst.reg));normalize(32);e.set(REG(d.dst.reg));}
                    retire(d.next);continue;
                }
                if(d.kind==='setcc') {
                    condition(d.cc);e.op(0xad).set(R);write(d.dst,d,R);retire(d.next);
                    if(d.dst.reg===undefined)smc(1);continue;
                }
                if(d.kind==='bt') {
                    read(d.dst,d,A);read(d.src,d,B);
                    if(d.bitMutation) {
                        e.i64(1).get(B).i64(d.width-1).op(0x83,0x86).set(M0);
                        e.get(A).get(M0);if(d.bitMutation==='reset')e.i64(-1).op(0x85);
                        e.op(d.bitMutation==='set'?0x84:d.bitMutation==='reset'?0x83:0x85).set(R);
                        write(d.dst,d,R);
                    }
                    e.get(F).i32(~1).op(0x71).get(A).get(B).i64(d.width-1).op(0x83,0x88,0xa7).i32(1).op(0x71,0x72).set(F);
                    retire(d.next);
                    if(d.bitMutation&&d.dst.reg===undefined)smc(d.width/8);
                    continue;
                }
                if(d.kind==='bitcount') {
                    read(d.src,d,A);e.get(A).op(d.reverse?0x79:0x7a);
                    if(d.reverse && d.width<64)e.i64(64-d.width).op(0x7d);
                    else if(!d.reverse && d.width<64)e.i64(d.width).get(A).op(0x50,0x45,0x1b);
                    e.set(R);write(d.dst,d,R);
                    e.get(F).i32(~0x41).op(0x71).get(A).op(0x50,0x72).get(R).op(0x50).i32(6).op(0x74,0x72).set(F);
                    retire(d.next);continue;
                }
                if(d.kind==='bitscan') {
                    read(d.src,d,A);e.get(F).i32(~0x40).op(0x71).get(A).op(0x50).i32(6).op(0x74,0x72).set(F);
                    e.get(A).op(0x50,0x45).iff();
                    if(d.reverse)e.i64(63).get(A).op(0x79,0x7d);else e.get(A).op(0x7a);
                    e.set(R);write(d.dst,d,R);e.end();retire(d.next);continue;
                }
                if(d.kind==='scas') {
                    if(d.repeat){e.get(REG(1)).op(0x50).iff();retire(d.next);jump(d.next);e.end();}
                    // Read before changing flags, count or pointer. A fault
                    // preserves the exact restart state of this element.
                    read({base:7,index:null,scale:1,disp:0n,relative:false},{...d,segment:0},B);
                    e.get(REG(0));normalize(d.width);e.set(A);e.get(A).get(B).op(0x7d);normalize(d.width);e.set(R);
                    e.i32(1).i32(d.width).get(A).get(B).get(R).get(F).call(4).set(F);
                    e.get(F).i32(0x400).op(0x71).iff();e.get(REG(7)).i64(d.width/8).op(0x7d).set(REG(7));
                    e.otherwise().get(REG(7)).i64(d.width/8).op(0x7c).set(REG(7));e.end();
                    if(d.repeat){e.get(REG(1)).i64(1).op(0x7d).set(REG(1));
                        e.get(REG(1)).op(0x50).get(F).i32(0x40).op(0x71);if(d.repeat===3)e.op(0x45);e.op(0x72).set(PC);
                        e.get(PC).iff().i64(d.next).set(IP).otherwise().i64(d.address).set(IP).end();retire();
                        e.get(PC).iff();jump(d.next);e.otherwise();jump(d.address);e.end();break;
                    }
                    retire(d.next);continue;
                }
                if(d.kind==='stos') {
                    if(d.repeat) {
                        e.get(REG(1)).op(0x50).iff();retire(d.next);jump(d.next);e.end();
                    }
                    e.get(REG(0));normalize(d.width);e.set(A);
                    write({base:7,index:null,scale:1,disp:0n,relative:false},{...d,segment:0},A);
                    e.get(F).i32(0x400).op(0x71).iff();e.get(REG(7)).i64(d.width/8).op(0x7d).set(REG(7));
                    e.otherwise().get(REG(7)).i64(d.width/8).op(0x7c).set(REG(7));e.end();
                    if(d.repeat) {
                        e.get(REG(1)).i64(1).op(0x7d).set(REG(1));
                        e.get(REG(1)).op(0x50).iff().i64(d.next).set(IP).otherwise().i64(d.address).set(IP).end();
                        // Charge each completed element, preserving restart
                        // RCX/RDI at a budget or fault boundary. No scheduler
                        // quantum can execute an unbounded REP store.
                        retire();smc(d.width/8);e.get(REG(1)).op(0x50).iff();jump(d.next);e.otherwise();jump(d.address);e.end();break;
                    }
                    retire(d.next);smc(d.width/8);continue;
                }
                if(d.kind==='movs') {
                    if(d.repeat){e.get(REG(1)).op(0x50).iff();retire(d.next);jump(d.next);e.end();}
                    const operand=base=>({base,index:null,scale:1,disp:0n,relative:false});
                    read(operand(6),d,A);write(operand(7),{...d,segment:0},A);
                    e.get(F).i32(0x400).op(0x71).iff();
                    for(const r of [6,7])e.get(REG(r)).i64(d.width/8).op(0x7d).set(REG(r));
                    e.otherwise();for(const r of [6,7])e.get(REG(r)).i64(d.width/8).op(0x7c).set(REG(r));e.end();
                    if(d.repeat) {
                        e.get(REG(1)).i64(1).op(0x7d).set(REG(1));
                        e.get(REG(1)).op(0x50).iff().i64(d.next).set(IP).otherwise().i64(d.address).set(IP).end();
                        // Preserve completed element order for overlapping
                        // source/destination, exact restart pointers/count,
                        // and a bounded quantum even for a huge guest RCX.
                        retire();smc(d.width/8);e.get(REG(1)).op(0x50).iff();jump(d.next);e.otherwise();jump(d.address);e.end();break;
                    }
                    retire(d.next);smc(d.width/8);continue;
                }
                if(d.kind==='xchg') {
                    read(d.src,d,A);read(d.dst,d,B);write(d.dst,d,A);write(d.src,d,B);
                    retire(d.next);if(d.dst.reg===undefined)smc(d.width/8);continue;
                }
                if(d.kind==='cmpxchg') {
                    read({reg:0},d,A);read(d.dst,d,B);read(d.src,d,R);
                    e.get(R).get(B).get(A).get(B).op(0x51,0x1b).set(R);
                    // The memory cycle is a write even when comparison fails.
                    // Publish no flags/register effects if that access faults.
                    if(d.dst.reg===undefined)write(d.dst,d,R);
                    else {e.get(A).get(B).op(0x51).iff();write(d.dst,d,R);e.end();}
                    e.get(A).get(B).op(0x52).iff();write({reg:0},d,B);e.end();
                    e.get(A).get(B).op(0x7d);normalize(d.width);e.set(R);
                    e.i32(1).i32(d.width).get(A).get(B).get(R).get(F).call(4).set(F);retire(d.next);
                    if(d.dst.reg===undefined)smc(d.width/8);continue;
                }
                if(d.kind==='cmpxchg-pair') {
                    // One unshared CPU executor: no guest/host scheduler can
                    // run between the complete access preflight and write.
                    // Even a failed comparison performs a memory write cycle.
                    vectorAddress(d.dst,d,READ|WRITE);
                    e.get(ADDRESS).i32(d.width/8).i32(READ|WRITE).call(1).op(0x1a);fault();
                    const half=d.width===128?8:4,registerWidth=d.width===128?64:32;
                    e.get(ADDRESS).i32(half).call(2).set(M0);fault();
                    e.get(ADDRESS).i64(half).op(0x7c).i32(half).call(2).set(M1);fault();
                    e.get(REG(0));normalize(registerWidth);e.get(M0).op(0x51);
                    e.get(REG(2));normalize(registerWidth);e.get(M1).op(0x51,0x71).set(PC);
                    e.get(PC).iff();
                    e.get(REG(3));normalize(registerWidth);e.set(M2);
                    e.get(REG(1));normalize(registerWidth);e.set(M3);
                    e.otherwise().get(M0).set(M2).get(M1).set(M3).end();
                    e.get(ADDRESS).i32(half).get(M2).call(3);fault();
                    e.get(ADDRESS).i64(half).op(0x7c).i32(half).get(M3).call(3);fault();
                    e.get(PC).op(0x45).iff();
                    e.get(M0).set(REG(0));e.get(M1).set(REG(2));e.end();
                    e.get(F).i32(~0x40).op(0x71).get(PC).i32(6).op(0x74,0x72).set(F);
                    retire(d.next);smc(d.width/8);continue;
                }
                if(d.kind==='xadd') {
                    read(d.dst,d,A);read(d.src,d,B);e.get(A).get(B).op(0x7c);normalize(d.width);e.set(R);
                    // Resolve/store memory before changing a source register
                    // which may also contribute to its effective address.
                    write(d.dst,d,R);
                    if(d.dst.reg!==d.src.reg || d.dst.byteShift!==d.src.byteShift)write(d.src,d,A);
                    e.i32(0).i32(d.width).get(A).get(B).get(R).get(F).call(4).set(F);retire(d.next);
                    if(d.dst.reg===undefined)smc(d.width/8);continue;
                }
                if(d.kind==='bswap') {
                    read(d.dst,d,A);e.i64(0).set(R);
                    for(let i=0;i<d.width/8;i++)e.get(R).get(A).i64(i*8).op(0x88).i64(255).op(0x83)
                        .i64(d.width-8-i*8).op(0x86,0x84).set(R);
                    write(d.dst,d,R);retire(d.next);continue;
                }
                if(d.kind==='not') {
                    read(d.dst,d,A);e.get(A).i64(-1).op(0x85);normalize(d.width);e.set(R);
                    write(d.dst,d,R);retire(d.next);if(d.dst.reg===undefined)smc(d.width/8);continue;
                }
                if(d.kind==='rotate') {
                    read(d.dst,d,A);read(d.src,{...d,width:8},B);e.get(B).i64(d.width===64?63:31).op(0x83).set(B);
                    preflightWrite(d.dst,d);
                    e.get(A).set(R);e.get(B).op(0x50,0x45).iff();
                    e.get(A).get(B).i64(d.width-1).op(0x83,d.shift===0?0x86:0x88)
                        .get(A).i64(d.width).get(B).i64(d.width-1).op(0x83,0x7d,d.shift===0?0x88:0x86,0x84);
                    normalize(d.width);e.set(R);
                    e.get(F).i32(~1).op(0x71).get(R);if(d.shift)e.i64(d.width-1).op(0x88);
                    e.op(0xa7).i32(1).op(0x71,0x72).set(F);
                    e.get(B).i64(1).op(0x51).iff();e.get(F).i32(~0x800).op(0x71).get(R).i64(d.width-1).op(0x88,0xa7);
                    if(d.shift)e.get(R).i64(d.width-2).op(0x88,0xa7);else e.get(F);
                    e.op(0x73).i32(1).op(0x71).i32(11).op(0x74,0x72).set(F);e.end();e.end();
                    write(d.dst,d,R);retire(d.next);if(d.dst.reg===undefined)smc(d.width/8);continue;
                }
                if(d.kind==='shift') {
                    read(d.dst,d,A);read(d.src,{...d,width:8},B);
                    preflightWrite(d.dst,d);
                    e.get(B).i64(d.width===64?63:31).op(0x83).set(B);e.get(A).set(R);
                    e.get(B).op(0x50,0x45).iff();
                    if(d.shift===7) {
                        e.get(A);if(d.width<64)e.op(({8:0xc2,16:0xc3,32:0xc4})[d.width]);e.get(B).op(0x87);
                    } else e.get(A).get(B).op(d.shift===4?0x86:0x88);
                    normalize(d.width);e.set(R);
                    // Undefined AF/OF for multi-bit shifts retain their old values.
                    e.i32(2).i32(d.width).get(A).i64(0).get(R).get(F).call(4)
                        .i32(~0x811).op(0x71).get(F).i32(0x810).op(0x71,0x72).set(F);
                    e.get(B).i64(d.width).op(0x58).iff();
                    e.get(A);
                    if(d.shift===4)e.i64(d.width).get(B).op(0x7d,0x88);
                    else e.get(B).i64(1).op(0x7d,0x88);
                    e.op(0xa7).i32(1).op(0x71).get(F).op(0x72).set(F);
                    if(d.shift===7)e.otherwise().get(A).i64(d.width-1).op(0x88,0xa7).i32(1).op(0x71).get(F).op(0x72).set(F);
                    e.end();
                    e.get(B).i64(1).op(0x51).iff();
                    e.get(F).i32(~0x800).op(0x71);
                    if(d.shift===4)e.get(R).i64(d.width-1).op(0x88,0xa7).get(F).i32(1).op(0x71,0x73);
                    else if(d.shift===5)e.get(A).i64(d.width-1).op(0x88,0xa7);
                    else e.i32(0);
                    e.i32(1).op(0x71).i32(11).op(0x74,0x72).set(F);e.end();e.end();
                    write(d.dst,d,R);retire(d.next);if(d.dst.reg===undefined)smc(d.width/8);continue;
                }
                if(d.kind==='wide-multiply') {
                    read({reg:0},d,A);read(d.src,d,B);
                    if(d.width===64) {
                        e.get(A).i64(0xffffffffn).op(0x83).get(B).i64(0xffffffffn).op(0x83,0x7e).set(M0);
                        e.get(A).i64(0xffffffffn).op(0x83).get(B).i64(32).op(0x88,0x7e).set(M1);
                        e.get(A).i64(32).op(0x88).get(B).i64(0xffffffffn).op(0x83,0x7e).set(M2);
                        e.get(A).i64(32).op(0x88).get(B).i64(32).op(0x88,0x7e).set(M3);
                        e.get(M0).i64(32).op(0x88).get(M1).i64(0xffffffffn).op(0x83,0x7c)
                            .get(M2).i64(0xffffffffn).op(0x83,0x7c).set(R);
                        e.get(M0).i64(0xffffffffn).op(0x83).get(R).i64(32).op(0x86,0x84).set(REG(0));
                        e.get(M3).get(M1).i64(32).op(0x88,0x7c).get(M2).i64(32).op(0x88,0x7c)
                            .get(R).i64(32).op(0x88,0x7c).set(R);
                        if(d.signed) {
                            e.get(A).i64(0).op(0x53).iff();e.get(R).get(B).op(0x7d).set(R);e.end();
                            e.get(B).i64(0).op(0x53).iff();e.get(R).get(A).op(0x7d).set(R);e.end();
                        }
                        e.get(R).set(REG(2));
                        if(d.signed)e.get(R).get(REG(0)).i64(63).op(0x87,0x52);else e.get(R).op(0x50,0x45);
                    } else {
                        for(const local of [A,B])if(d.signed)e.get(local).op(({8:0xc2,16:0xc3,32:0xc4})[d.width]).set(local);
                        e.get(A).get(B).op(0x7e).set(R);
                        if(d.width===8)write({reg:0},{...d,width:16},R);
                        else {write({reg:0},d,R);e.get(R).i64(d.width).op(0x88).set(M0);write({reg:2},d,M0);}
                        if(d.signed)e.get(R).get(R).op(({8:0xc2,16:0xc3,32:0xc4})[d.width]).op(0x52);
                        else e.get(R).i64(d.width).op(0x88,0x50,0x45);
                    }
                    e.i32(0x801).op(0x6c).get(F).i32(~0x801).op(0x71,0x72).set(F);retire(d.next);continue;
                }
                if(d.kind==='divide') {
                    read(d.src,d,B);e.get(B).op(0x50).iff();exit(STATUS.DIVIDE_ERROR);e.end();
                    if(d.width===64) {
                        e.get(REG(0)).set(A);e.get(REG(2)).set(R);
                        if(d.signed) {
                            e.get(R).i64(0).op(0x53,0xad).set(M1);e.get(B).i64(0).op(0x53,0xad).get(M1).op(0x85).set(M2);
                            e.get(M1).op(0x50,0x45).iff();e.i64(0).get(A).op(0x7d).set(A);
                            e.get(R).i64(-1).op(0x85).get(A).op(0x50,0xad,0x7c).set(R);e.end();
                            e.get(B).i64(0).op(0x53).iff();e.i64(0).get(B).op(0x7d).set(B);e.end();
                        }
                        e.get(R).get(B).op(0x5a).iff();exit(STATUS.DIVIDE_ERROR);e.end();
                        e.i64(64).set(M0);e.block('wide-division',true);
                        e.get(R).i64(63).op(0x88).set(M3);
                        e.get(R).i64(1).op(0x86).get(A).i64(63).op(0x88,0x84).set(R);e.get(A).i64(1).op(0x86).set(A);
                        e.get(M3).op(0x50,0x45).get(R).get(B).op(0x5a,0x72).iff();
                        e.get(R).get(B).op(0x7d).set(R);e.get(A).i64(1).op(0x84).set(A);e.end();
                        e.get(M0).i64(1).op(0x7d).tee(M0).op(0x50,0x45).brIf('wide-division');e.end();
                        if(d.signed) {
                            e.get(A).i64(1n<<63n).get(M2).i64(1).op(0x85,0x7d,0x56).iff();exit(STATUS.DIVIDE_ERROR);e.end();
                            e.get(M2).op(0x50,0x45).iff();e.i64(0).get(A).op(0x7d).set(A);e.end();
                            e.get(M1).op(0x50,0x45).iff();e.i64(0).get(R).op(0x7d).set(R);e.end();
                        }
                        e.get(A).set(REG(0));e.get(R).set(REG(2));retire(d.next);continue;
                    }
                    e.get(REG(2));normalize(d.width);e.i64(d.width).op(0x86).get(REG(0));normalize(d.width);e.op(0x84).set(A);
                    if(d.signed) {
                        if(d.width===16)e.get(A).op(0xc4).set(A);
                        e.get(B).op(d.width===16?0xc3:0xc4).set(B);
                        e.get(A).i64(-(1n<<63n)).op(0x51).get(B).i64(-1).op(0x51,0x71).iff();exit(STATUS.DIVIDE_ERROR);e.end();
                    }
                    e.get(A).get(B).op(d.signed?0x7f:0x80).set(R);
                    if(d.signed)e.get(R).i64(-(1n<<BigInt(d.width-1))).op(0x53).get(R).i64((1n<<BigInt(d.width-1))-1n).op(0x55,0x72);
                    else e.get(R).i64((1n<<BigInt(d.width))-1n).op(0x56);
                    e.iff();exit(STATUS.DIVIDE_ERROR);e.end();
                    write({reg:0},d,R);e.get(A).get(B).op(d.signed?0x81:0x82).set(R);write({reg:2},d,R);
                    retire(d.next);continue;
                }
                if(d.kind==='mxcsr') {
                    if(d.store) {
                        e.i32(0).mem(0x28,ABI.mxcsr).op(0xad).set(R);
                        write(d.operand,d,R);retire(d.next);smc(4);
                    } else {
                        read(d.operand,d,R);
                        // Reserved high bits would raise #GP on x64. Until
                        // that exception is delivered, reject without changing
                        // state; never silently clear the guest's control bits.
                        e.get(R).i64(0xffff0000n).op(0x83,0x50,0x45).iff();exit(STATUS.UNSUPPORTED);e.end();
                        e.i32(0).get(R).op(0xa7).mem(0x36,ABI.mxcsr);retire(d.next);
                    }
                    continue;
                }
                if (d.kind === 'lea') { addr(d.src, d, false); e.set(R); write(d.dst,d,R); retire(d.next); continue; }
                if(d.kind==='float-rsqrt') {
                    if(d.packed){vread(d.src,d,VB);e.simd(0x0c,...Array(16).fill(0)).set(VR);}
                    else {scalarFloatRead(d.src,d,A);e.get(A).op(0xa7).simd(0x11).set(VB);e.get(XMM(d.dst.reg)).set(VR);}
                    for(let lane=0;lane<(d.packed?4:1);lane++) {
                        e.get(VB).simd(0x1b,lane).op(0xad).set(A);
                        // Intel RSQRT is an approximation with a specified
                        // relative-error bound, not an exact bit sequence.
                        // It ignores RC/DAZ/FTZ and never changes MXCSR flags.
                        e.get(A).i64(0x7f800000n).op(0x83,0x50).iff();
                        // Both zeros and denormals produce signed infinity.
                        e.get(A).i64(0x80000000n).op(0x83).i64(0x7f800000n).op(0x84).set(R);
                        e.otherwise();
                        e.get(A).i64(0x7f800000n).op(0x83).i64(0x7f800000n).op(0x51)
                            .get(A).i64(0x7fffffn).op(0x83,0x50,0x45,0x71).iff();
                        // Quiet an input NaN while retaining its payload/sign.
                        e.get(A).i64(0x400000n).op(0x84).set(R);
                        e.otherwise();
                        if(d.reciprocal){
                            e.get(A).i64(0x7fffffffn).op(0x83).i64(0x7f800000n).op(0x51).iff();
                            e.get(A).i64(0x80000000n).op(0x83).set(R); // Signed infinity gives signed zero.
                            e.otherwise();
                            e.i32(0x3f800000).op(0xbe).get(A).op(0xa7,0xbe,0x95,0xbc,0xad).set(R);
                            // RCP always flushes a tiny result, independently
                            // of the guest's MXCSR FTZ bit, without exceptions.
                            e.get(R).i64(0x7f800000n).op(0x83,0x50).iff();
                            e.get(R).i64(0x80000000n).op(0x83).set(R);e.end().end();
                        }else{
                        e.get(A).i64(0x80000000n).op(0x83,0x50,0x45).iff();
                        e.i64(0xffc00000n).set(R); // Negative nonzero: indefinite QNaN.
                        e.otherwise();
                        e.get(A).i64(0x7f800000n).op(0x51).iff();e.i64(0).set(R);
                        e.otherwise();
                        // Positive finite normal inputs have a normal result.
                        // Two RN binary32 operations give a much tighter
                        // error bound than the architectural 1.5*2^-12 limit.
                        e.i32(0x3f800000).op(0xbe).get(A).op(0xa7,0xbe,0x91,0x95,0xbc,0xad).set(R);
                        e.end().end();
                        }
                        e.end().end();
                        e.get(VR).get(R).op(0xa7).simd(0x1c,lane).set(VR);
                    }
                    e.get(VR).set(XMM(d.dst.reg));retire(d.next);continue;
                }
                if(d.kind==='packed-float-sqrt') {
                    vread(d.src,d,VB);defaultFloatMode();
                    const single=d.width===32,exponent=single?0x7f800000n:0x7ff0000000000000n,
                        fraction=single?0x7fffffn:0xfffffffffffffn,sign=single?0x80000000n:0x8000000000000000n,absolute=sign-1n;
                    e.simd(0x0c,...Array(16).fill(0)).set(VR);
                    e.simd(0x0c,...Array(16).fill(0)).i32(0).mem(0x28,ABI.mxcsr).simd(0x1c,0).set(VA);
                    const precision=()=>e.get(VA).get(VA).simd(0x1b,0).i32(0x20).op(0x72).simd(0x1c,0).set(VA);
                    for(let lane=0;lane<(single?4:2);lane++) {
                        e.get(VB).simd(single?0x1b:0x1d,lane);if(single)e.op(0xad);e.set(A);
                        rejectSubnormal(A,exponent,fraction);
                        e.get(A).i64(exponent).op(0x83).i64(exponent).op(0x51).iff();exit(STATUS.UNSUPPORTED);e.end();
                        e.get(A).i64(sign).op(0x83,0x50,0x45).get(A).i64(absolute).op(0x83,0x50,0x45,0x71).iff();
                        exit(STATUS.UNSUPPORTED);e.end();
                        if(single) {
                            e.get(A).op(0xa7,0xbe).set(F32A);e.get(F32A).op(0x91).set(F32A+1);
                            e.get(F32A+1).op(0xbc,0xad).set(R);
                            // Squaring a binary32 significand is exact in f64.
                            e.get(F32A+1).op(0xbb).get(F32A+1).op(0xbb,0xa2).get(F32A).op(0xbb,0x62).iff();precision();e.end();
                            e.get(VR).get(R).op(0xa7).simd(0x1c,lane).set(VR);
                        } else {
                            e.get(A).op(0xbf).set(F64A);e.get(F64A).op(0x9f).set(F64A+1);
                            e.get(F64A+1).op(0xbd).set(R);
                            e.get(A).i64(absolute).op(0x83,0x50,0x45).iff();
                            // Compare exact odd significands/exponents, rather
                            // than a rounded square that can hide precision loss.
                            e.get(A).i64(fraction).op(0x83).i64(fraction+1n).op(0x84).set(M0);
                            e.get(R).i64(fraction).op(0x83).i64(fraction+1n).op(0x84).set(M1);
                            e.get(M0).op(0x7a).set(M2);e.get(M1).op(0x7a).set(M3);
                            e.get(M0).get(M2).op(0x88).set(M0);e.get(M1).get(M3).op(0x88).set(M1);
                            e.get(A).i64(52).op(0x88).i64(2047).op(0x83).i64(1075).op(0x7d).get(M2).op(0x7c).set(M2);
                            e.get(R).i64(52).op(0x88).i64(2047).op(0x83).i64(1075).op(0x7d).get(M3).op(0x7c).i64(2).op(0x7e).set(M3);
                            e.get(M1).i64(1n<<27n).op(0x5a).iff();precision();
                            e.otherwise().get(M1).get(M1).op(0x7e).get(M0).op(0x52).get(M2).get(M3).op(0x52,0x72).iff();precision();e.end().end().end();
                            e.get(VR).get(R).simd(0x1e,lane).set(VR);
                        }
                    }
                    // Every lane and aggregate sticky flag publishes once.
                    e.i32(0).get(VA).simd(0x1b,0).mem(0x36,ABI.mxcsr);
                    e.get(VR).set(XMM(d.dst.reg));retire(d.next);continue;
                }
                if(d.kind==='packed-double-truncate' || d.kind==='packed-integer-to-double') {
                    const truncate=d.kind==='packed-double-truncate';
                    if(truncate) {
                        vread(d.src,d,VB);
                        e.i32(0).mem(0x28,ABI.mxcsr).i32(0x1f80).op(0x71).i32(0x1f80).op(0x47).iff();
                        exit(STATUS.UNSUPPORTED);e.end();
                    } else {
                        // CVTDQ2PD reads only m64 / the low two signed DWORDs.
                        // Every int32 is exactly representable in binary64,
                        // independent of MXCSR rounding and exception masks.
                        scalarFloatRead(d.src,d,R);e.get(R).simd(0x12).set(VB);
                    }
                    e.simd(0x0c,...Array(16).fill(0)).set(VR);
                    e.simd(0x0c,...Array(16).fill(0)).i32(0).mem(0x28,ABI.mxcsr).simd(0x1c,0).set(VA);
                    const pendingFlag=flag=>e.get(VA).get(VA).simd(0x1b,0).i32(flag).op(0x72).simd(0x1c,0).set(VA);
                    for(let lane=0;lane<2;lane++) {
                        if(!truncate) {
                            e.get(VB).simd(0x1b,lane).op(0xb7,0xbd).set(R);
                            e.get(VR).get(R).simd(0x1e,lane).set(VR);continue;
                        }
                        e.get(VB).simd(0x1d,lane).set(A);
                        flushDenormalInput(A,0x7ff0000000000000n,0x8000000000000000n);
                        e.get(A).op(0xbf).set(F64A);
                        // Wasm f64.trunc has a defined toward-zero result for
                        // all inputs. Validate NaN/range before its trapping
                        // float-to-integer operation; SSE returns indefinite.
                        e.get(F64A).op(0x9d).set(F64A+1);
                        e.get(F64A+1).get(F64A+1).op(0x62)
                            .get(F64A+1).i64(0xc1e0000000000000n).op(0xbf,0x63,0x72)
                            .get(F64A+1).i64(0x41e0000000000000n).op(0xbf,0x66,0x72).iff();
                        e.i64(0x80000000n).set(R);pendingFlag(1);
                        e.otherwise();
                        e.get(F64A+1).op(0xaa,0xad).set(R);
                        e.get(F64A).get(F64A+1).op(0x62).iff();pendingFlag(0x20);e.end().end();
                        e.get(VR).get(R).op(0xa7).simd(0x1c,lane).set(VR);
                    }
                    // Both DWORD results and their aggregate sticky flags are
                    // published together; CVTTPD2DQ clears the upper 64 bits.
                    if(truncate)e.i32(0).get(VA).simd(0x1b,0).mem(0x36,ABI.mxcsr);
                    e.get(VR).set(XMM(d.dst.reg));retire(d.next);continue;
                }
                if(d.kind==='vector-float-compare') {
                    if(d.scalar){scalarFloatRead(d.src,d,R);e.get(R).simd(0x12).set(VB);}
                    else vread(d.src,d,VB);
                    // Comparison ignores rounding/FTZ. Invalid and denormal
                    // traps remain unsupported; stage all masked status bits.
                    e.i32(0).mem(0x28,ABI.mxcsr).i32(0x180).op(0x71).i32(0x180).op(0x47).iff();
                    exit(STATUS.UNSUPPORTED);e.end();
                    if(d.scalar)e.get(XMM(d.dst.reg));else e.simd(0x0c,...Array(16).fill(0));e.set(VR);
                    e.simd(0x0c,...Array(16).fill(0)).i32(0).mem(0x28,ABI.mxcsr).simd(0x1c,0).set(VA);
                    const single=d.width===32,exponent=single?0x7f800000n:0x7ff0000000000000n,
                        fraction=single?0x7fffffn:0xfffffffffffffn,sign=1n<<BigInt(d.width-1),absolute=sign-1n,
                        quiet=single?0x400000n:0x8000000000000n,mask=single?0xffffffffn:0xffffffffffffffffn,
                        nan=raw=>e.get(raw).i64(absolute).op(0x83).i64(exponent).op(0x56),
                        pending=flag=>e.get(VA).get(VA).simd(0x1b,0).i32(flag).op(0x72).simd(0x1c,0).set(VA),
                        value=list=>e.i64(list.includes(d.predicate)?mask:0n).set(R);
                    for(let lane=0;lane<(d.scalar?1:128/d.width);lane++) {
                        for(const [v,raw] of [[XMM(d.dst.reg),A],[VB,B]]) {
                            e.get(v);if(single)e.simd(0x1b,lane).op(0xad);else e.simd(0x1d,lane);e.set(raw);
                            flushDenormalInput(raw,exponent,sign);
                        }
                        nan(A);nan(B);e.op(0x72).iff();
                        if([1,2,5,6].includes(d.predicate))pending(1);
                        else {
                            nan(A);e.get(A).i64(quiet).op(0x83,0x50,0x71);
                            nan(B);e.get(B).i64(quiet).op(0x83,0x50,0x71,0x72).iff();pending(1);e.end();
                        }
                        value([3,4,5,6]);
                        e.otherwise();
                        for(const raw of [A,B]) {
                            e.get(raw).i64(exponent).op(0x83,0x50).get(raw).i64(fraction).op(0x83,0x50,0x45,0x71).iff();pending(2);e.end();
                        }
                        e.get(A).get(B).op(0x51).get(A).get(B).op(0x84).i64(absolute).op(0x83,0x50,0x72).iff();value([0,2,5,7]);
                        e.otherwise();
                        e.get(A).get(B).op(0x85).i64(sign).op(0x83,0x50,0x45).iff();
                        e.get(A).i64(sign).op(0x83,0x50,0x45,0xad).set(M0);
                        e.otherwise().get(A).i64(sign).op(0x83,0x50,0x45).iff();
                        e.get(A).get(B).op(0x56,0xad).set(M0);
                        e.otherwise().get(A).get(B).op(0x54,0xad).set(M0).end().end();
                        e.get(M0).op(0x50,0x45).iff();value([1,2,4,7]);e.otherwise();value([4,5,6,7]);e.end().end().end();
                        e.get(VR).get(R);if(single)e.op(0xa7).simd(0x1c,lane);else e.simd(0x1e,lane);e.set(VR);
                    }
                    e.i32(0).get(VA).simd(0x1b,0).mem(0x36,ABI.mxcsr);e.get(VR).set(XMM(d.dst.reg));retire(d.next);continue;
                }
                if(d.kind==='packed-float-product-select') {
                    vread(d.src,d,VB);
                    if(d.multiply||d.divide)defaultFloatMode();
                    else {
                        // MINPS/MAXPS can raise invalid (including QNaN) and
                        // denormal. Unmasked exception delivery remains outside
                        // this executor; rounding and FTZ do not affect selection.
                        e.i32(0).mem(0x28,ABI.mxcsr).i32(0x180).op(0x71).i32(0x180).op(0x47).iff();
                        exit(STATUS.UNSUPPORTED);e.end();
                    }
                    e.simd(0x0c,...Array(16).fill(0)).set(VR);
                    e.simd(0x0c,...Array(16).fill(0)).i32(0).mem(0x28,ABI.mxcsr).simd(0x1c,0).set(VA);
                    const pendingFlag=flag=>e.get(VA).get(VA).simd(0x1b,0).i32(flag).op(0x72).simd(0x1c,0).set(VA);
                    for(let lane=0;lane<4;lane++) {
                        e.get(XMM(d.dst.reg)).simd(0x1b,lane).op(0xad).set(A);
                        e.get(VB).simd(0x1b,lane).op(0xad).set(B);
                        if(d.multiply||d.divide) {
                            arithmeticFloat32(d,pendingFlag);
                        } else {
                            // Intel chooses the second operand for unordered and
                            // equal comparisons (including signed zeros), preserving
                            // its NaN payload/signaling bit. Wasm min/max differs.
                            const nan=raw=>e.get(raw).i64(0x7fffffffn).op(0x83).i64(0x7f800000n).op(0x56);
                            nan(A);nan(B);e.op(0x72).iff();pendingFlag(1);
                            // DAZ still applies to a selected subnormal source
                            // when the other operand is NaN. Invalid suppresses DE.
                            e.get(B).i64(0x7f800000n).op(0x83,0x50)
                                .i32(0).mem(0x28,ABI.mxcsr).i32(0x40).op(0x71,0x45,0x45,0x71).iff();
                            e.get(B).i64(0x80000000n).op(0x83).set(B);e.end();
                            e.get(B).set(R);
                            e.otherwise();
                            for(const raw of [A,B]) {
                                e.get(raw).i64(0x7f800000n).op(0x83,0x50)
                                    .get(raw).i64(0x7fffffn).op(0x83,0x50,0x45,0x71).iff();
                                e.i32(0).mem(0x28,ABI.mxcsr).i32(0x40).op(0x71).iff();
                                e.get(raw).i64(0x80000000n).op(0x83).set(raw);
                                e.otherwise();pendingFlag(2);e.end().end();
                            }
                            e.get(A).op(0xa7,0xbe).get(B).op(0xa7,0xbe,d.maximum?0x5e:0x5d).iff();
                            e.get(A).set(R);e.otherwise().get(B).set(R).end().end();
                        }
                        e.get(VR).get(R).op(0xa7).simd(0x1c,lane).set(VR);
                    }
                    // A late rejected lane must not publish earlier results/flags.
                    e.i32(0).get(VA).simd(0x1b,0).mem(0x36,ABI.mxcsr);
                    e.get(VR).set(XMM(d.dst.reg));retire(d.next);continue;
                }
                if(d.kind==='packed-float-truncate' || d.kind==='packed-float-add') {
                    vread(d.src,d,VB);
                    if(d.kind==='packed-float-add')defaultFloatMode();
                    else {
                        e.i32(0).mem(0x28,ABI.mxcsr).i32(0x1f80).op(0x71).i32(0x1f80).op(0x47).iff();
                        exit(STATUS.UNSUPPORTED);e.end();
                    }
                    // Stage every lane and all sticky flags in scratch vectors.
                    // A later lane rejection must leave the whole XMM/MXCSR intact.
                    e.simd(0x0c,...Array(16).fill(0)).set(VR);
                    e.simd(0x0c,...Array(16).fill(0)).i32(0).mem(0x28,ABI.mxcsr).simd(0x1c,0).set(VA);
                    const pendingFlag=flag=>e.get(VA).get(VA).simd(0x1b,0).i32(flag).op(0x72).simd(0x1c,0).set(VA);
                    for(let lane=0;lane<4;lane++) {
                        e.get(VB).simd(0x1b,lane).op(0xad).set(A);
                        if(d.kind==='packed-float-truncate') {
                            flushDenormalInput(A,0x7f800000n,0x80000000n);
                            e.i64(0).set(M2).i64(0).set(M3).i64(0).set(R);
                            e.get(A).i64(0x7f800000n).op(0x83).i64(0x7f800000n).op(0x51).iff();e.i64(1).set(M2);
                            e.otherwise();
                            e.get(A).i64(23).op(0x88).i64(255).op(0x83).i64(127).op(0x7d).set(B);
                            e.get(B).i64(0).op(0x53).iff();e.get(A).i64(0x7fffffffn).op(0x83).set(M3);
                            e.otherwise().get(B).i64(32).op(0x59).iff();e.i64(1).set(M2);
                            e.otherwise();
                            e.get(A).i64(0x7fffffn).op(0x83).i64(0x800000n).op(0x84).set(M0);
                            e.get(B).i64(23).op(0x59).iff();e.get(M0).get(B).i64(23).op(0x7d,0x86).set(M1);
                            e.otherwise();e.i64(23).get(B).op(0x7d).set(ADDRESS);
                            e.get(M0).get(ADDRESS).op(0x88).set(M1);
                            e.get(M0).i64(1).get(ADDRESS).op(0x86).i64(1).op(0x7d,0x83).set(M3);e.end();
                            e.get(A).i64(0x80000000n).op(0x83,0x50,0x45).iff();
                            e.get(M1).i64(0x80000000n).op(0x56,0xad).set(M2);e.i64(0).get(M1).op(0x7d).set(R);
                            e.otherwise();e.get(M1).i64(0x7fffffffn).op(0x56,0xad).set(M2);e.get(M1).set(R);e.end();
                            e.end().end().end();
                            e.get(M2).op(0x50,0x45).iff();e.i64(0x80000000n).set(R);pendingFlag(1);
                            e.otherwise().get(M3).op(0x50,0x45).iff();pendingFlag(0x20);e.end().end();
                        } else {
                            e.get(A).set(B);e.get(XMM(d.dst.reg)).simd(0x1b,lane).op(0xad).set(A);
                            arithmeticFloat32(d,pendingFlag);
                        }
                        e.get(VR).get(R).op(0xa7).simd(0x1c,lane).set(VR);
                    }
                    e.i32(0).get(VA).simd(0x1b,0).mem(0x36,ABI.mxcsr);
                    e.get(VR).set(XMM(d.dst.reg));retire(d.next);continue;
                }
                if(d.kind==='packed-float-narrow') {
                    // Legacy CVTPD2PS converts two doubles, clears the upper
                    //64bits, and publishes both lanes/exception flags together.
                    // Wasm demote supplies nearest-even for finite values;
                    // directed modes adjust at most one adjacent float. NaNs
                    // are narrowed as bits so payloads never canonicalize.
                    vread(d.src,d,VA);e.simd(0x0c,...Array(16).fill(0)).set(VR);
                    e.i32(0).mem(0x28,ABI.mxcsr).op(0xad).set(M0);
                    e.get(M0).i64(13).op(0x88).i64(3).op(0x83).set(M1);e.i64(0).set(M2);
                    const pending=bits=>e.get(M2).i64(bits).op(0x84).set(M2),
                        adjacent=down=>{e.get(B).op(0x50).iff();e.get(R).i64(1).op(down?0x7d:0x7c).set(R);
                            e.otherwise().get(R).i64(1).op(down?0x7c:0x7d).set(R).end();};
                    for(let lane=0;lane<2;lane++) {
                        e.get(VA).simd(0x1d,lane).set(A);
                        e.get(A).i64(32).op(0x88).i64(0x80000000n).op(0x83).set(B);
                        e.get(A).i64(0x7ff0000000000000n).op(0x83).i64(0x7ff0000000000000n).op(0x51).iff();
                        e.get(B).i64(0x7f800000n).op(0x84).get(A).i64(0xfffffffffffffn).op(0x83).i64(29).op(0x88,0x84).set(R);
                        e.get(A).i64(0xfffffffffffffn).op(0x83,0x50,0x45).iff();
                        e.get(R).i64(0x400000n).op(0x84).set(R);
                        e.get(A).i64(0x8000000000000n).op(0x83,0x50).iff();pending(1);e.end().end();
                        e.otherwise();
                        e.get(A).i64(0x7ff0000000000000n).op(0x83,0x50)
                            .get(A).i64(0xfffffffffffffn).op(0x83,0x50,0x45,0x71).iff();
                        e.get(M0).i64(0x40).op(0x83,0x50).iff();pending(2);
                        e.otherwise().get(A).i64(0x8000000000000000n).op(0x83).set(A).end().end();
                        e.get(A).op(0xbf).set(F64A);e.get(F64A).op(0xb6).set(F32A);
                        e.get(F32A).op(0xbc,0xad).set(R);e.get(F32A).op(0xbb).set(F64A+1);
                        // Round down, or toward zero for a positive input.
                        e.get(M1).i64(1).op(0x51).get(M1).i64(3).op(0x51).get(B).op(0x50,0x71,0x72)
                            .get(F64A+1).get(F64A).op(0x64,0x71).iff();adjacent(true);e.end();
                        // Round up, or toward zero for a negative input.
                        e.get(M1).i64(2).op(0x51).get(M1).i64(3).op(0x51).get(B).op(0x50,0x45,0x71,0x72)
                            .get(F64A+1).get(F64A).op(0x63,0x71).iff();adjacent(false);e.end();
                        e.get(R).op(0xa7,0xbe,0xbb).set(F64A+1);
                        e.get(F64A+1).get(F64A).op(0x62).iff();pending(0x20);e.end();
                        e.get(R).i64(0x7fffffffn).op(0x83).set(M3);
                        e.get(A).i64(0x7fffffffffffffffn).op(0x83).i64(0x47f0000000000000n).op(0x5a)
                            .get(M3).i64(0x7f800000n).op(0x51,0x72).iff();pending(0x28);
                        e.otherwise();
                        // Intel tests tininess after rounding to24 significant
                        // bits with an unbounded exponent, before limiting the
                        // result to the binary32 subnormal range. A result
                        // rounded up to minnormal can therefore still be tiny.
                        e.get(A).i64(0x7fffffffffffffffn).op(0x83).i64(0x3810000000000000n).op(0x54)
                            .get(A).i64(0x7fffffffffffffffn).op(0x83,0x50,0x45,0x71,0xad).set(ADDRESS);
                        e.get(M1).op(0x50).get(A).i64(0x7fffffffffffffffn).op(0x83).i64(0x380ffffff0000000n).op(0x5a,0x71).iff();
                        e.i64(0).set(ADDRESS);e.end();
                        e.get(M1).i64(1).op(0x51).get(B).op(0x50,0x45,0x71)
                            .get(M1).i64(2).op(0x51).get(B).op(0x50,0x71,0x72)
                            .get(A).i64(0x7fffffffffffffffn).op(0x83).i64(0x380fffffe0000000n).op(0x56,0x71).iff();
                        e.i64(0).set(ADDRESS);e.end();
                        e.get(ADDRESS).op(0x50,0x45).iff();
                        e.get(M0).i64(0x800).op(0x83,0x50).iff();exit(STATUS.UNSUPPORTED);e.end();
                        e.get(F64A+1).get(F64A).op(0x62).iff();pending(0x10);e.end();
                        e.get(M0).i64(0x8000).op(0x83,0x50,0x45).get(M3).op(0x50,0x45,0x71).iff();
                        e.get(B).set(R);pending(0x30);e.end().end().end();
                        e.end();
                        e.get(VR).get(R).op(0xa7).simd(0x1c,lane).set(VR);
                    }
                    // An unmasked generated exception still needs real SIMD
                    // exception delivery. Stop before any architectural write.
                    e.get(M2).get(M0).i64(7).op(0x88).i64(0x3f).op(0x85,0x83,0x50,0x45).iff();exit(STATUS.UNSUPPORTED);e.end();
                    e.i32(0).get(M0).get(M2).op(0x84,0xa7).mem(0x36,ABI.mxcsr);
                    e.get(VR).set(XMM(d.dst.reg));retire(d.next);continue;
                }
                if(d.kind==='packed-float-promotion') {
                    // CVTPS2PD reads only the low m64. Integer bit expansion
                    // preserves signed zero and NaN payloads without depending
                    // on the host's NaN canonicalization or floating controls.
                    scalarFloatRead(d.src,d,R);
                    e.get(R).i64(0xffffffffn).op(0x83).set(A);
                    e.get(R).i64(32).op(0x88).set(B);
                    // Unmasked invalid/denormal traps are outside this executor.
                    e.i32(0).mem(0x28,ABI.mxcsr).i32(0x180).op(0x71).i32(0x180).op(0x47).iff();
                    exit(STATUS.UNSUPPORTED);e.end();
                    e.i64(0).set(M3).simd(0x0c,...Array(16).fill(0)).set(VR);
                    for(const [raw,lane] of [[A,0],[B,1]]) {
                        e.get(raw).i64(0x80000000n).op(0x83).i64(32).op(0x86).set(R);
                        e.get(raw).i64(23).op(0x88).i64(255).op(0x83).set(M1);
                        e.get(raw).i64(0x7fffffn).op(0x83).set(M2);
                        e.get(M1).i64(255).op(0x51).iff();
                        e.get(R).i64(0x7ff0000000000000n).op(0x84).get(M2).i64(29).op(0x86,0x84).set(R);
                        e.get(M2).op(0x50,0x45).iff();
                        e.get(R).i64(0x8000000000000n).op(0x84).set(R);
                        e.get(M2).i64(0x400000n).op(0x83,0x50).iff();
                        e.get(M3).i64(1).op(0x84).set(M3);e.end().end();
                        e.otherwise().get(M1).op(0x50).iff();
                        e.get(M2).op(0x50,0x45).iff();
                        e.i32(0).mem(0x28,ABI.mxcsr).i32(0x40).op(0x71,0x45).iff();
                        e.get(M3).i64(2).op(0x84).set(M3);
                        e.i64(63).get(M2).op(0x79,0x7d).set(ADDRESS);
                        e.get(R).get(ADDRESS).i64(874).op(0x7c).i64(52).op(0x86,0x84)
                            .get(M2).i64(1).get(ADDRESS).op(0x86,0x85).i64(52).get(ADDRESS).op(0x7d,0x86,0x84).set(R);
                        e.end().end();
                        e.otherwise();
                        e.get(R).get(M1).i64(896).op(0x7c).i64(52).op(0x86,0x84)
                            .get(M2).i64(29).op(0x86,0x84).set(R);e.end().end();
                        e.get(VR).get(R).simd(0x1e,lane).set(VR);
                    }
                    e.i32(0).i32(0).mem(0x28,ABI.mxcsr).get(M3).op(0xa7,0x72).mem(0x36,ABI.mxcsr);
                    e.get(VR).set(XMM(d.dst.reg));retire(d.next);continue;
                }
                if(d.kind==='scalar-float-move') {
                    scalarFloatRead(d.src,d,R);
                    if(d.dst.reg!==undefined)scalarFloatWrite(d,R);else write(d.dst,d,R);
                    retire(d.next);if(d.dst.reg===undefined)smc(d.width/8);continue;
                }
                if(d.kind==='scalar-float-width') {
                    scalarFloatRead(d.src,{...d,width:d.sourceWidth},A);defaultFloatMode();
                    const sourceSingle=d.sourceWidth===32,exponent=sourceSingle?0x7f800000n:0x7ff0000000000000n,
                        fraction=sourceSingle?0x7fffffn:0xfffffffffffffn;
                    rejectSubnormal(A,exponent,fraction);
                    e.get(A).i64(exponent).op(0x83).i64(exponent).op(0x51).iff();exit(STATUS.UNSUPPORTED);e.end();
                    if(sourceSingle)e.get(A).op(0xa7,0xbe,0xbb,0xbd).set(R);
                    else {
                        e.get(A).op(0xbf).set(F64A);e.get(F64A).op(0xb6).set(F32A);e.get(F32A).op(0xbc,0xad).set(R);
                        e.get(R).i64(0x7f800000n).op(0x83).i64(0x7f800000n).op(0x51).iff();exit(STATUS.UNSUPPORTED);e.end();
                        rejectSubnormal(R,0x7f800000n,0x7fffffn);
                        e.get(R).i64(0x7f800000n).op(0x83).i64(0x800000n).op(0x51).iff();exit(STATUS.UNSUPPORTED);e.end();
                        e.get(A).i64(0x7fffffffffffffffn).op(0x83,0x50,0x45)
                            .get(R).i64(0x7fffffffn).op(0x83,0x50,0x71).iff();exit(STATUS.UNSUPPORTED);e.end();
                        e.get(F32A).op(0xbb).get(F64A).op(0x62).iff();floatFlag(0x20);e.end();
                    }
                    scalarFloatWrite(d,R);retire(d.next);continue;
                }
                if(d.kind==='scalar-float-sqrt') {
                    scalarFloatRead(d.src,d,A);defaultFloatMode();
                    const single=d.width===32,exponent=single?0x7f800000n:0x7ff0000000000000n,
                        fraction=single?0x7fffffn:0xfffffffffffffn,sign=single?0x80000000n:0x8000000000000000n,
                        absolute=sign-1n;
                    rejectSubnormal(A,exponent,fraction);
                    e.get(A).i64(exponent).op(0x83).i64(exponent).op(0x51).iff();exit(STATUS.UNSUPPORTED);e.end();
                    // Negative zero is valid. Negative nonzero inputs and
                    // special values retain the arithmetic subset's explicit
                    // unsupported result, with no architectural effects.
                    e.get(A).i64(sign).op(0x83,0x50,0x45).get(A).i64(absolute).op(0x83,0x50,0x45,0x71).iff();
                    exit(STATUS.UNSUPPORTED);e.end();
                    if(single) {
                        e.get(A).op(0xa7,0xbe).set(F32A);
                        e.get(F32A).op(0x91).set(F32A+1);
                        e.get(F32A+1).op(0xbc,0xad).set(R);
                        // Squaring a binary32 significand is exact in f64
                        // (at most 48 bits), so this comparison determines
                        // SSE's precision flag without rounded-product loss.
                        e.get(F32A+1).op(0xbb).get(F32A+1).op(0xbb,0xa2).get(F32A).op(0xbb,0x62).iff();
                        floatFlag(0x20);e.end();
                    } else {
                        e.get(A).op(0xbf).set(F64A);e.get(F64A).op(0x9f).set(F64A+1);
                        e.get(F64A+1).op(0xbd).set(R);
                        e.get(A).i64(absolute).op(0x83,0x50,0x45).iff();
                        // Exact integer odd significands and powers of two
                        // avoid incorrectly clearing PE when a rounded f64
                        // product happens to equal the original operand.
                        e.get(A).i64(fraction).op(0x83).i64(fraction+1n).op(0x84).set(M0);
                        e.get(R).i64(fraction).op(0x83).i64(fraction+1n).op(0x84).set(M1);
                        e.get(M0).op(0x7a).set(M2);e.get(M1).op(0x7a).set(M3);
                        e.get(M0).get(M2).op(0x88).set(M0);e.get(M1).get(M3).op(0x88).set(M1);
                        e.get(A).i64(52).op(0x88).i64(2047).op(0x83).i64(1075).op(0x7d).get(M2).op(0x7c).set(M2);
                        e.get(R).i64(52).op(0x88).i64(2047).op(0x83).i64(1075).op(0x7d).get(M3).op(0x7c).i64(2).op(0x7e).set(M3);
                        e.get(M1).i64(1n<<27n).op(0x5a).iff();floatFlag(0x20);
                        e.otherwise().get(M1).get(M1).op(0x7e).get(M0).op(0x52)
                            .get(M2).get(M3).op(0x52,0x72).iff();floatFlag(0x20);e.end().end().end();
                    }
                    scalarFloatWrite(d,R);retire(d.next);continue;
                }
                if(d.kind==='scalar-float-arithmetic' || d.kind==='scalar-float-compare') {
                    scalarFloatRead(d.dst,d,A);scalarFloatRead(d.src,d,B);defaultFloatMode();
                    const single=d.width===32,exponent=single?0x7f800000n:0x7ff0000000000000n,
                        fraction=single?0x7fffffn:0xfffffffffffffn,quiet=single?0x400000n:0x8000000000000n,
                        absolute=single?0x7fffffffn:0x7fffffffffffffffn,fp=single?F32A:F64A,
                        reinterpret=single?0xbe:0xbf,fromFloat=single?0xbc:0xbd,
                        add=single?0x92:0xa0,sub=single?0x93:0xa1,mul=single?0x94:0xa2;
                    if(d.kind==='scalar-float-compare') {
                        // Compare raw IEEE encodings, so host flush-to-zero
                        // behavior cannot erase a guest subnormal. DAZ maps
                        // only those inputs to signed zero; FTZ is irrelevant.
                        const sign=absolute+1n;
                        flushDenormalInput(A,exponent,sign);flushDenormalInput(B,exponent,sign);
                        const nan=local=>e.get(local).i64(exponent).op(0x83).i64(exponent).op(0x51)
                            .get(local).i64(fraction).op(0x83,0x50,0x45,0x71);
                        e.get(F).i32(~0x8d5).op(0x71).set(F);
                        nan(A);nan(B);e.op(0x72).iff();
                        e.get(F).i32(0x45).op(0x72).set(F);
                        if(d.signalAllNaN)floatFlag(1);
                        else {
                            nan(A);e.get(A).i64(quiet).op(0x83,0x50,0x71);
                            nan(B);e.get(B).i64(quiet).op(0x83,0x50,0x71,0x72).iff();floatFlag(1);e.end();
                        }
                        e.otherwise();
                        // Intel invalid/NaN handling takes precedence over DE.
                        // With no NaN, any unflushed subnormal raises masked DE.
                        for(const local of [A,B]){
                            e.get(local).i64(exponent).op(0x83,0x50).get(local).i64(fraction).op(0x83,0x50,0x45,0x71).iff();
                            floatFlag(2);e.end();
                        }
                        e.get(A).get(B).op(0x51).get(A).get(B).op(0x84).i64(absolute).op(0x83,0x50,0x72).iff();
                        e.get(F).i32(0x40).op(0x72).set(F); // Equal encodings or +/-zero.
                        e.otherwise();
                        const below=()=>e.get(F).i32(1).op(0x72).set(F);
                        e.get(A).get(B).op(0x85).i64(sign).op(0x83,0x50,0x45).iff();
                        e.get(A).i64(sign).op(0x83,0x50,0x45).iff();below();e.end();
                        e.otherwise().get(A).i64(sign).op(0x83,0x50,0x45).iff();
                        e.get(A).get(B).op(0x56).iff();below();e.end(); // Both negative: reversed magnitude.
                        e.otherwise().get(A).get(B).op(0x54).iff();below();e.end();
                        e.end().end().end().end();
                        retire(d.next);continue;
                    }
                    if(single) {
                        arithmeticFloat32(d,floatFlag);scalarFloatWrite(d,R);retire(d.next);continue;
                    }
                    rejectSubnormal(A,exponent,fraction);rejectSubnormal(B,exponent,fraction);
                    for(const [integer,local] of [[A,fp],[B,fp+1]]) {
                        e.get(integer);if(single)e.op(0xa7);e.op(reinterpret).set(local);
                    }
                    // No special-value arithmetic or under/overflow is claimed.
                    for(const local of [A,B]) {
                        e.get(local).i64(exponent).op(0x83).i64(exponent).op(0x51).iff();exit(STATUS.UNSUPPORTED);e.end();
                    }
                    if(d.subtract)e.get(fp+1).op(single?0x8c:0x9a).set(fp+1);
                    if(d.divide) {
                        e.get(B).i64(absolute).op(0x83,0x50).iff();exit(STATUS.UNSUPPORTED);e.end();
                    }
                    e.get(fp).get(fp+1).op(d.multiply?mul:d.divide?(single?0x95:0xa3):add).set(fp+2);
                    e.get(fp+2).op(fromFloat);if(single)e.op(0xad);e.set(R);
                    e.get(R).i64(exponent).op(0x83).i64(exponent).op(0x51).iff();exit(STATUS.UNSUPPORTED);e.end();
                    rejectSubnormal(R,exponent,fraction);
                    if(d.multiply || d.divide) {
                        // Intel can flag tininess before rounding even when a
                        // tiny result rounds up to the smallest normal value.
                        // Until that boundary is modeled, reject its complete
                        // exponent bin rather than publish missing UF/PE bits.
                        e.get(R).i64(exponent).op(0x83).i64(fraction+1n).op(0x51).iff();
                        exit(STATUS.UNSUPPORTED);e.end();
                    }
                    e.i64(0).set(M3);
                    if(d.multiply || d.divide) {
                        e.get(A).i64(absolute).op(0x83,0x50,0x45).get(B).i64(absolute).op(0x83,0x50,0x45,0x71).iff();
                        // A nonzero product rounded to zero underflowed.
                        e.get(R).i64(absolute).op(0x83,0x50).iff();exit(STATUS.UNSUPPORTED);e.end();
                        for(const local of [A,B])e.get(local).i64(fraction).op(0x83).i64(fraction+1n).op(0x84).set(local);
                        if(d.divide) {
                            // Powers of two only change the exponent. The
                            // quotient is exact iff the odd denominator divides
                            // the numerator's integer significand.
                            e.get(A).get(B).get(B).op(0x7a,0x88,0x82).set(M3);
                        } else if(single) {
                            e.get(A).get(B).op(0x7e).set(M0);
                            e.i64(64).get(M0).op(0x79,0x7d).i64(24).op(0x7d).set(M1);
                            e.get(M0).i64(1).get(M1).op(0x86).i64(1).op(0x7d,0x83).set(M3);
                        } else {
                            // Exact 106-bit significand product. Discarded bits
                            // occupy only the low 52/53 bits of the low limb.
                            e.get(A).i64(0xffffffffn).op(0x83).get(B).i64(0xffffffffn).op(0x83,0x7e).set(M0);
                            e.get(A).i64(0xffffffffn).op(0x83).get(B).i64(32).op(0x88,0x7e).set(M1);
                            e.get(A).i64(32).op(0x88).get(B).i64(0xffffffffn).op(0x83,0x7e).set(M2);
                            e.get(A).i64(32).op(0x88).get(B).i64(32).op(0x88,0x7e).set(M3);
                            e.get(M0).i64(32).op(0x88).get(M1).i64(0xffffffffn).op(0x83,0x7c)
                                .get(M2).i64(0xffffffffn).op(0x83,0x7c).set(R);
                            e.get(M0).i64(0xffffffffn).op(0x83).get(R).i64(32).op(0x86,0x84).set(ADDRESS);
                            e.get(M3).get(M1).i64(32).op(0x88,0x7c).get(M2).i64(32).op(0x88,0x7c)
                                .get(R).i64(32).op(0x88,0x7c).i64(1n<<41n).op(0x5a,0xad).i64(52).op(0x7c).set(M1);
                            e.get(ADDRESS).i64(1).get(M1).op(0x86).i64(1).op(0x7d,0x83).set(M3);
                        }
                        e.end();
                    } else {
                        // Error-free TwoSum, with every operation at the guest
                        // precision. Nonzero residual means precision loss.
                        e.get(fp+2).get(fp).op(sub).set(fp+3);
                        e.get(fp).get(fp+2).get(fp+3).op(sub,sub)
                            .get(fp+1).get(fp+3).op(sub,add).set(fp+4);
                        e.get(fp+4);if(single)e.i32(0);else e.i64(0);e.op(reinterpret,single?0x5c:0x62,0xad).set(M3);
                    }
                    e.get(M3).op(0x50,0x45).iff();floatFlag(0x20);e.end();
                    e.get(fp+2).op(fromFloat);if(single)e.op(0xad);e.set(R);scalarFloatWrite(d,R);
                    retire(d.next);continue;
                }
                if(d.kind==='float-to-integer') {
                    // CVTTSS/SD2SI ignores RC. Masked invalid conversions return
                    // the signed-indefinite integer; precision is sticky only
                    // for valid conversions that discard fractional bits.
                    scalarFloatRead(d.src,{...d,width:d.floatWidth},A);
                    e.i32(0).mem(0x28,ABI.mxcsr).i32(0x1f80).op(0x71).i32(0x1f80).op(0x47).iff();
                    exit(STATUS.UNSUPPORTED);e.end();
                    const single=d.floatWidth===32,fraction=single?23:52,bias=single?127:1023,
                        exponent=single?0x7f800000n:0x7ff0000000000000n,
                        mantissa=(1n<<BigInt(fraction))-1n,sign=1n<<BigInt(d.floatWidth-1),limit=1n<<BigInt(d.width-1);
                    flushDenormalInput(A,exponent,sign);
                    e.i64(0).set(M2).i64(0).set(M3).i64(0).set(R);
                    e.get(A).i64(exponent).op(0x83).i64(exponent).op(0x51).iff();e.i64(1).set(M2);
                    e.otherwise();
                    e.get(A).i64(exponent).op(0x83).i64(fraction).op(0x88).i64(bias).op(0x7d).set(B);
                    e.get(B).i64(0).op(0x53).iff();e.get(A).i64(sign-1n).op(0x83).set(M3);
                    e.otherwise().get(B).i64(d.width).op(0x59).iff();e.i64(1).set(M2);
                    e.otherwise();
                    e.get(A).i64(mantissa).op(0x83).i64(mantissa+1n).op(0x84).set(M0);
                    e.get(B).i64(fraction).op(0x59).iff();
                    e.get(M0).get(B).i64(fraction).op(0x7d,0x86).set(M1);
                    e.otherwise();
                    e.i64(fraction).get(B).op(0x7d).set(ADDRESS);
                    e.get(M0).get(ADDRESS).op(0x88).set(M1);
                    e.get(M0).i64(1).get(ADDRESS).op(0x86).i64(1).op(0x7d,0x83).set(M3);e.end();
                    e.get(A).i64(sign).op(0x83,0x50,0x45).iff();
                    e.get(M1).i64(limit).op(0x56,0xad).set(M2);e.i64(0).get(M1).op(0x7d).set(R);
                    e.otherwise();e.get(M1).i64(limit-1n).op(0x56,0xad).set(M2);e.get(M1).set(R);e.end();
                    e.end().end().end();
                    e.get(M2).op(0x50,0x45).iff();e.i64(limit).set(R);floatFlag(1);
                    e.otherwise().get(M3).op(0x50,0x45).iff();floatFlag(0x20);e.end().end();
                    write(d.dst,d,R);retire(d.next);continue;
                }
                if(d.kind==='packed-integer-to-float') {
                    vread(d.src,d,VA);
                    e.i32(0).mem(0x28,ABI.mxcsr).i32(0x1000).op(0x71,0x45).iff();exit(STATUS.UNSUPPORTED);e.end();
                    e.simd(0x0c,...Array(16).fill(0)).set(VR);
                    for(let lane=0;lane<4;lane++) {
                        e.get(VA).simd(0x1b,lane).op(0xac).set(A);
                        integerFloatBits(32);
                        e.get(VR).get(R).op(0xa7).simd(0x1c,lane).set(VR);
                    }
                    e.get(VR).set(XMM(d.dst.reg));retire(d.next);continue;
                }
                if(d.kind==='integer-to-float') {
                    // CVTSI2SS/SD: avoid host FP/double-rounding differences by
                    // constructing the IEEE significand/exponent from integer
                    // magnitude. All four MXCSR rounding modes are supported.
                    // Integer conversion can only raise precision; unmasked
                    // precision needs SIMD exception delivery not present here.
                    read(d.src,d,A);if(d.width===32)e.get(A).op(0xc4).set(A);
                    e.i32(0).mem(0x28,ABI.mxcsr).i32(0x1000).op(0x71,0x45).iff();exit(STATUS.UNSUPPORTED);e.end();
                    integerFloatBits(d.floatWidth);
                    // Legacy scalar writes preserve every upper XMM lane.
                    e.get(XMM(d.dst.reg)).get(R);
                    if(d.floatWidth===32)e.op(0xa7).simd(0x1c,0);else e.simd(0x1e,0);
                    e.set(XMM(d.dst.reg));retire(d.next);continue;
                }
                if(d.kind==='scalar-vector') {
                    if(d.srcVector && d.src.reg!==undefined) {
                        e.get(XMM(d.src.reg)).simd(0x1d,0);normalize(d.width);e.set(R);
                    } else read(d.src,d,R);
                    if(d.dstVector && d.dst.reg!==undefined)
                        e.get(R).simd(0x12).i64(0).simd(0x1e,1).set(XMM(d.dst.reg));
                    else write(d.dst,d,R);
                    retire(d.next);if(d.dst.reg===undefined)smc(d.width/8);continue;
                }
                if(d.kind==='vmask') {
                    e.get(XMM(d.src.reg)).simd(d.simd).op(0xad).set(REG(d.dst.reg));retire(d.next);continue;
                }
                if (d.kind === 'vmov') {
                    vread(d.src, d, VR); vwrite(d.dst, d, VR); retire(d.next);
                    if (d.dst.reg === undefined) smc(16); continue;
                }
                if (d.kind === 'simd' || d.kind === 'vshuffle') {
                    vread(d.src, d, VB);
                    e.get(XMM(d.dst.reg)).set(VA);
                    if (d.kind === 'vshuffle') e.get(VB).get(VB).simd(0x0d, ...d.shuffle);
                    else if (d.shuffle) e.get(VA).get(VB).simd(0x0d, ...d.shuffle);
                    else if (d.andNot) e.get(VA).simd(0x4d).get(VB).simd(0x4e);
                    else if(d.unsigned32Product) {
                        // PMULUDQ uses unsigned DWORD lanes 0 and 2, producing
                        // full QWORD products. The upper DWORDs are ignored.
                        const mask=Array.from({length:16},(_,i)=>i%8<4?255:0);
                        e.get(VA).simd(0x0c,...mask).simd(0x4e);
                        e.get(VB).simd(0x0c,...mask).simd(0x4e).simd(0xd5);
                    }
                    else e.get(VA).get(VB).simd(d.simd);
                    e.set(XMM(d.dst.reg)); retire(d.next); continue;
                }
                if (d.kind === 'vshift') {
                    if (d.zero) e.simd(0x0c, ...Array(16).fill(0));
                    else if(d.shuffle)e.get(XMM(d.dst.reg)).simd(0x0c,...Array(16).fill(0)).simd(0x0d,...d.shuffle);
                    else e.get(XMM(d.dst.reg)).i32(d.count).simd(d.simd);
                    e.set(XMM(d.dst.reg)); retire(d.next); continue;
                }
                if (d.kind === 'mov') { read(d.src, d, R); write(d.dst, d, R); retire(d.next);
                    if (d.dst.reg === undefined) smc(d.width / 8); continue; }
                if (d.kind === 'imul') {
                    read(d.src, d, A);
                    e.get(A).op(0xc4).i64(d.multiplier).op(0x7e).set(B);
                    e.get(B); normalize(32); e.set(R); write(d.dst, d, R);
                    e.get(F).i32(~0x801).op(0x71).get(R).op(0xc4).get(B).op(0x52).i32(0x801).op(0x6c, 0x72).set(F);
                    retire(d.next); continue;
                }
                if(d.kind==='multiply') {
                    if(d.multiplier!==undefined){read(d.src,d,A);e.i64(d.multiplier).set(B);}
                    else {read(d.dst,d,A);read(d.src,d,B);}
                    if(d.width<64)for(const local of [A,B])e.get(local).op(d.width===16?0xc3:0xc4).set(local);
                    e.get(A).get(B).op(0x7e).set(R);e.get(F).i32(~0x801).op(0x71).set(F);
                    if(d.width<64) {
                        e.get(R).op(d.width===16?0xc3:0xc4).get(R).op(0x52);
                    } else {
                        // Signed division detects a truncated product. Guard
                        // zero and MIN/-1 before division, both Wasm traps.
                        e.get(B).op(0x50).iff().i32(0).set(PC);
                        e.otherwise().get(B).i64(-1).op(0x51).get(R).i64(-(1n<<63n)).op(0x51,0x71).iff().i32(1).set(PC);
                        e.otherwise().get(R).get(B).op(0x7f).get(A).op(0x52).set(PC);e.end().end().get(PC);
                    }
                    e.i32(0x801).op(0x6c).get(F).op(0x72).set(F);write(d.dst,d,R);retire(d.next);continue;
                }
                if(d.kind==='neg'){read(d.dst,d,B);e.i64(0).set(A);}else {read(d.dst, d, A); read(d.src, d, B);}
                const arithmetic = ['add','adc', 'inc'].includes(d.kind) ? 0 : ['sub','sbb','neg', 'cmp', 'dec'].includes(d.kind) ? 1 : 2;
                const opcode = {add: 0x7c,adc:0x7c, inc: 0x7c, sub: 0x7d,sbb:0x7d,neg:0x7d, cmp: 0x7d, dec: 0x7d,
                    xor: 0x85, and: 0x83, test: 0x83, or: 0x84}[d.kind];
                e.get(A).get(B).op(opcode);
                if(['adc','sbb'].includes(d.kind))e.get(F).i32(1).op(0x71,0xad,opcode);
                normalize(d.width); e.set(R);
                const stores = !['cmp', 'test'].includes(d.kind);
                if (stores) write(d.dst, d, R);
                e.i32(arithmetic).i32(d.width).get(A).get(B).get(R).get(F).call(4);
                if(['adc','sbb'].includes(d.kind)) {
                    e.i32(~1).op(0x71);
                    if(d.kind==='adc')e.get(R).get(A).op(0x54).get(R).get(A).op(0x51);
                    else e.get(A).get(B).op(0x54).get(A).get(B).op(0x51);
                    e.get(F).i32(1).op(0x71,0x71,0x72,0x72);
                }
                if (d.kind === 'inc' || d.kind === 'dec') e.i32(~1).op(0x71).get(F).i32(1).op(0x71, 0x72);
                e.set(F); retire(d.next);
                if (stores && d.dst.reg === undefined) smc(d.width / 8);
            }
            // Linked islands are not adjacent guest bytes. Ordinary fall-
            // through must use the guest's next address, never array order.
            if(linkedRanges&&bi+1<blocks.length&&blocks[bi+1][0].address!==blocks[bi][0].next)
                jump(blocks[bi][0].next);
        }
        jump(ops[ops.length - 1].next);
        e.end(); exit(STATUS.DISPATCH); e.end().end();
        for (let i = 0; i < 16; ++i) e.i32(0).get(REG(i)).mem(0x37, i * 8);
        for (const i of vectors) e.i32(0).get(XMM(i)).vmem(0x0b, ABI.xmm + 16 * i);
        e.i32(0).get(IP).mem(0x37, ABI.rip); e.i32(0).get(F).mem(0x36, ABI.flags);
        e.i32(0).get(COUNT).mem(0x36, ABI.retired); e.i32(0).get(S).mem(0x36, ABI.status); e.get(S);
        return {body: e.body([[21, 0x7e], [5, 0x7f], [19, 0x7b],[4,0x7e],[5,0x7d],[5,0x7c]]), entries,
            blocks: ops.filter(d => cuts.has(String(d.address))).length};
    }

    async function compile(memory, address, input, {allowTruncatedTail=false} = {}) {
        const bytes = Uint8Array.from(input), base = U64(address);
        if (!(memory instanceof GuestMemory) || !bytes.length || bytes.length > 16384 || base + BigInt(bytes.length) > (1n << 64n))
            throw Error('Invalid bounded compilation region');
        if (memory.read(base, bytes.length, EXEC).some((b, i) => b !== bytes[i]))
            throw Error('Compilation bytes differ from executable guest memory');
        const ops = decode(bytes, base, allowTruncatedTail===true);
        return instantiateRegion(memory,[{base,bytes}],ops,false);
    }

    function lookupBody(entries) {
        const e=new Emit(),ordered=[...entries].map(([address,index])=>[BigInt(address),index]).sort((a,b)=>a[0]<b[0]?-1:1);
        e.i32(-1).set(1).block('found');
        const emit=(lo,hi)=>{
            if(lo>=hi)return;
            const mid=(lo+hi)>>>1,[address,index]=ordered[mid];
            e.get(0).i64(address).op(0x51).iff().i32(index).set(1).br('found').end();
            if(hi-lo===1)return;
            e.get(0).i64(address).op(0x54).iff();emit(lo,mid);e.otherwise();emit(mid+1,hi);e.end();
        };
        emit(0,ordered.length);e.end().get(1);return e.body([[1,0x7f]]);
    }

    async function compileGraph(memory,input) {
        if(!(memory instanceof GuestMemory)||!Array.isArray(input)||input.length<2||input.length>32)
            throw Error('Bounded executable graph spans required');
        const decoded=new Map(),ranges=[],roots=[];let total=0;
        for(const item of input){
            const base=U64(item.base),bytes=Uint8Array.from(item.bytes);
            if(!bytes.length||bytes.length>512||(total+=bytes.length)>8192||base+BigInt(bytes.length)>(1n<<64n)||
                memory.read(base,bytes.length,EXEC).some((b,i)=>b!==bytes[i]))throw Error('Invalid executable graph span');
            for(const op of decode(bytes,base,true))if(op.kind!=='continuation')decoded.set(String(op.address),op);
            const entry=item.entry===undefined?base:U64(item.entry);
            if(entry<base||entry>=base+BigInt(bytes.length)||!decoded.has(String(entry)))throw Error('Invalid executable graph entry');
            roots.push(entry);
            ranges.push({base,bytes,entry});
        }
        // Each island was observed at an executable entry. Decode windows
        // may also contain unreachable padding/data after a JMP or RET. Keep
        // only actual control-flow successors; an unobserved indirect target
        // still dispatches normally for a fresh checked translation.
        const reached=new Map(),pending=roots.slice();
        for(let i=0;i<pending.length;i++){
            const key=String(pending[i]);if(reached.has(key))continue;
            const op=decoded.get(key);if(!op)continue;reached.set(key,op);
            if(op.kind==='unsupported'||op.kind==='ret'||op.kind==='ijmp')continue;
            if(op.target!==undefined)pending.push(op.target);
            if(op.kind!=='jmp')pending.push(op.next);
        }
        if(!reached.size||reached.size>768)throw Error('Executable graph instruction limit exceeded');
        ranges.sort((a,b)=>a.base<b.base?-1:1);const merged=[];
        for(const range of ranges){
            const prior=merged.at(-1),end=prior?prior.base+BigInt(prior.bytes.length):0n;
            if(prior&&range.base<=end){
                const length=Number((range.base+BigInt(range.bytes.length)>end?range.base+BigInt(range.bytes.length):end)-prior.base);
                prior.bytes=memory.read(prior.base,length,EXEC);
            }else merged.push({base:range.base,bytes:range.bytes});
        }
        const ops=[...reached.values()].sort((a,b)=>a.address<b.address?-1:1);
        return instantiateRegion(memory,merged,ops,true,ranges);
    }

    function validationBody(spans) {
        const e=new Emit();
        // Compare against constants in the compiled module, never another
        // writable guest buffer. Every original byte is checked on every
        // entry, including padding and unexecuted graph islands.
        for(const r of spans)if(r.contiguous){
            const v=new DataView(r.bytes.buffer,r.bytes.byteOffset,r.bytes.byteLength);
            for(let at=0;at<r.bytes.length;){
                const remaining=r.bytes.length-at,n=remaining>=8?8:remaining>=4?4:remaining>=2?2:1;
                e.i32(r.linear+at);
                if(n===8)e.mem(0x29).i64(v.getBigInt64(at,true)).op(0x52);
                else e.mem(n===4?0x28:n===2?0x2f:0x2d).i32(n===4?v.getInt32(at,true):n===2?v.getUint16(at,true):v.getUint8(at)).op(0x47);
                e.iff().i32(0).op(0x0f).end();at+=n;
            }
        }
        e.i32(1);return e.body([]);
    }

    async function instantiateRegion(memory,ranges,ops,linked,graphSources=null) {
        const generation=memory.generation,backing=memory.memory;
        const spans=ranges.map(({base,bytes})=>{
            const linear=memory.pointer(base,EXEC),contiguous=linear>=0&&
                memory.pointer(base+BigInt(bytes.length-1),EXEC)===linear+bytes.length-1;
            return {base,bytes,linear,contiguous};
        });
        const base=ops[0].address,generated=compileBody(ops,base,ranges[0].bytes.length,
            linked?ranges.map(r=>({base:r.base,size:r.bytes.length})):null,memory.cpuModel);
        const type = (params, results) => [0x60, ...uleb(params.length), ...params, ...uleb(results.length), ...results];
        const types = [type([0x7e, 0x7f, 0x7f], [0x7f]), type([0x7e, 0x7f], [0x7e]),
            type([0x7e, 0x7f, 0x7e], []), type([0x7f, 0x7f, 0x7e, 0x7e, 0x7e, 0x7f], [0x7f]),
            type([0x7e], [0x7b]), type([0x7e, 0x7b], []), type([0x7f, 0x7f], [0x7f]),type([0x7e],[0x7f]),type([],[0x7f]),type([],[]),type([],[0x7e])];
        const bodies = [resolveBody(), accessBody(), loadBody(), storeBody(), flagsBody(), vectorLoadBody(), vectorStoreBody(), generated.body];
        if(linked)bodies.push(lookupBody(generated.entries));
        const validationIndex=bodies.length;bodies.push(validationBody(spans));
        const resetIndex=bodies.length,reset=new Emit();
        reset.i32(0).op(0x24,0).i32(0).op(0x24,1);bodies.push(reset.body([]));
        const moduleBytes = Uint8Array.from([0, 97, 115, 109, 1, 0, 0, 0,
            ...section(1, [types.length, ...types.flat()]),
            ...section(2, [2, ...name('host'), ...name('memory'), 2, 0, 2,
                ...name('host'), ...name('timestamp'),0,10]),
            ...section(3, [bodies.length, 0, 0, 1, 2, 3, 4, 5, 6,...(linked?[7]:[]),8,9]),
            ...section(6, [2, 0x7f, 1, 0x41, 0, 0x0b, 0x7f, 1, 0x41, 0, 0x0b]),
            ...section(7, [3, ...name('run'), 0, 8,...name('validate'),0,validationIndex+1,...name('resetResolution'),0,resetIndex+1]),
            ...section(10, [bodies.length, ...bodies.flatMap(b => [...uleb(b.length), ...b])])]);
        const start = performance.now(), module = await WebAssembly.compile(moduleBytes);
        const instance = await WebAssembly.instantiate(module, {host: {memory: memory.memory,timestamp:memory.timestampImport}});
        // Runtime closures belong to a separate scope. Keeping `generated`
        // here kept its large JS byte array alive for every cached region;
        // async compiler scratch must not become part of the execution cache.
        const region=executableRegion(memory,generation,backing,spans,instance,generated.entries,graphSources,
            {instructionCount:ops.length,blockCount:generated.blocks,wasmBytes:moduleBytes.length,
                compileMs:performance.now()-start,linkedGraph:linked},
            ops.filter(d=>d.kind!=='continuation').map(d=>d.address));
        memory.traceMemory('compiled',memory.backingId,memory.diagnosticOwner,region,instance,module,moduleBytes.length);
        return region;
    }

    function executableRegion(memory,generation,backing,spans,instance,entries,graphSources,metadata,entryPoints) {
        const region = {...metadata,
            // Reuse machine code only when every original instruction still
            // has execute permission and the exact backing expected by its
            // validator. Mapping-table indices used by operand lookups must
            // be reset before accepting the new generation. No guest state
            // changes and no fault or instruction can be skipped here.
            revalidateMappings() {
                memory.assertMutable();
                if(memory.generation===generation||memory.memory!==backing)return false;
                try {
                    for(const r of spans) {
                        if(r.contiguous) {
                            let address=r.base,linear=r.linear,remaining=r.bytes.length;
                            while(remaining) {
                                const m=memory.mappingAt(address);
                                if(!m||(m.permissions&EXEC)!==EXEC)return false;
                                const offset=Number(address-m.base);
                                if(m.linear+offset!==linear)return false;
                                const count=Math.min(remaining,m.size-offset);
                                address+=BigInt(count);linear+=count;remaining-=count;
                            }
                        } else if(memory.read(r.base,r.bytes.length,EXEC).some((b,i)=>b!==r.bytes[i]))return false;
                    }
                    if(!instance.exports.validate())return false;
                } catch(_) {return false;}
                instance.exports.resetResolution();generation=memory.generation;return true;
            },
            sourceRanges:()=>(graphSources||spans).map(r=>({base:r.base,bytes:r.bytes.slice(),...(r.entry===undefined?{}:{entry:r.entry})})),
            run(budget) {
                memory.assertMutable();
                if (!Number.isInteger(budget) || budget < 0 || budget > 0x7fffffff) throw Error('Invalid instruction budget');
                const v = memory.view, ip = v.getBigUint64(ABI.rip, true);
                const stop = status => { v.setUint32(ABI.status, status, true); v.setUint32(ABI.retired, 0, true);
                    v.setUint32(ABI.faultAccess, 0, true); v.setBigUint64(ABI.faultAddress, 0n, true); return status; };
                // No shared Wasm memory: host changes cannot race a synchronous run.
                // A matching generation preserves the preflighted span and
                // its permissions. Wasm loads use the current memory buffer,
                // including after growth. Split spans keep the checked slow
                // path; no byte comparison or generation check is omitted.
                if (memory.generation !== generation || !instance.exports.validate() ||
                    spans.some(r=>!r.contiguous&&memory.read(r.base,r.bytes.length,EXEC).some((b,i)=>b!==r.bytes[i])))
                    return stop(STATUS.INVALIDATED);
                const index = entries.get(String(ip));
                if (index === undefined) {
                    return stop(STATUS.DISPATCH);
                }
                return instance.exports.run(budget, index);
            }};
        // Publish decoded entries, excluding the truncated-tail dispatch
        // marker: it must fetch a fresh region to decode the full instruction.
        // Keep the public list independent of the private dispatch map.
        Object.defineProperty(region, 'entryPoints', {enumerable: true,
            value: Object.freeze(entryPoints)});
        return region;
    }
    const api = {GuestMemory, MemoryDiagnostics, HostCallChannel, compile, compileGraph, STATUS, ABI, READ, WRITE, EXEC};
    if (typeof module !== 'undefined' && module.exports) module.exports = api;
    root.PCX64Wasm = api;
})(globalThis);
