/* Original pinned Wine module records and attach coordinator for preloaded
 * images. Filesystem-backed dynamic loading and full LdrInitializeThunk are
 * deliberately not represented by this bounded initialization mode. */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,
        node?require('./WindowsRuntime.js'):root.PCWindowsWasm,node);
    if(node)module.exports=api;else root.PCWinePreloadedLoader=api;
})(globalThis,function(E,W,node) {
    'use strict';
    const PIN='2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',PEB=0x73000000n,
        SCRATCH=PEB+0xe000n,RVA=Object.freeze({allocate:0x35f20,version:0x69a60,hash:0x9e420,
            nodeKernel32:0x9e628,nodeNtdll:0x9e640,dependency:0x34c20,attach:0x2e3e0});
    async function digest(bytes) {
        if(node)return require('crypto').createHash('sha256').update(bytes).digest('hex');
        if(!globalThis.crypto?.subtle)throw Error('Original module hash verification unavailable');
        return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
    }
    class PreloadedLoader {
        constructor(process,{modulePaths=new Map()}={}) {
            if(!(modulePaths instanceof Map) || modulePaths.size>process.modules.size)
                throw Error('Bounded preloaded module path map required');
            this.modulePaths=new Map();
            for(const [name,path] of modulePaths) {
                if(typeof name!=='string' || W.moduleName(name)!==name || !process.modules.has(name) ||
                    typeof path!=='string' || !path.startsWith('\\??\\C:\\') || path.length>1023 ||
                    path.includes('\0') || path.includes('/') ||
                    path.slice(7).split('\\').some(part=>!part || part==='.' || part==='..' || part.includes(':')) ||
                    path.split('\\').at(-1).toLowerCase()!==name)
                    throw Error('Invalid owned preloaded module identity');
                this.modulePaths.set(name,path);
            }
            this.process=process;this.records=new Map();this.stages=[];this.state='new';
        }
        read64(address){return new DataView(this.process.memory.read(address,8).buffer).getBigUint64(0,true);}
        close(){
            if(this.process.busy||!['prepared','exited','failed','closed'].includes(this.process.state))
                throw Error('Cannot retire an active original loader');
            this.records.clear();this.modulePaths.clear();this.ntdll=null;this.state='closed';
        }
        write64(address,value){this.process.memory.read(address,8,E.WRITE);this.process.memory.writeLoader(address,W.wordBytes(value));}
        write32(address,value){this.process.memory.read(address,4,E.WRITE);this.process.memory.writeLoader(address,W.wordBytes(BigInt(value)).slice(0,4));}
        address(key){return this.ntdll.image.base+BigInt(RVA[key]);}
        async initialize() {
            const p=this.process;
            if(this.state!=='new' || p.busy || p.state!=='prepared' || p.wineLoader || !p.unixChannel || !p.nls)
                throw Error('Original preloaded loader requires one idle prepared Wine process');
            if(await digest(p.sources.get('ntdll.dll')||new Uint8Array())!==PIN)throw Error('Unsupported original NTDLL build');
            this.ntdll=p.modules.get('ntdll.dll');
            for(const key of ['allocate','version','dependency','attach'])p.memory.read(this.address(key),1,E.EXEC);
            for(const [key,length] of [['hash',512],['nodeKernel32',8],['nodeNtdll',8]])p.memory.read(this.address(key),length,E.WRITE);
            // Publish a single-use coordinator before any original code runs.
            p.wineLoader=this;this.state='initializing';
            try {
                await p.initializeNls();
                if(!(await p.dllMain(this.ntdll,1)&0xffffffffn))throw Error('Original NTDLL attach failed');
                await p.initializeProcessHeap();
                await p.initializeHeapEnvironment();
                // Actual dynamic TLS bitmaps, separate from PE static TLS.
                p.memory.writeLoader(PEB+0x80n,new Uint8Array(8));p.memory.writeLoader(PEB+0x240n,new Uint8Array(128));
                await p.procedure(p.resolve('ntdll.dll','RtlInitializeBitMap'),[PEB+0xd000n,PEB+0x80n,64n]);
                await p.procedure(p.resolve('ntdll.dll','RtlInitializeBitMap'),[PEB+0xd020n,PEB+0x240n,1024n]);
                await p.procedure(p.resolve('ntdll.dll','RtlSetBits'),[PEB+0xd000n,0n,1n]);
                this.write64(PEB+0x78n,PEB+0xd000n);this.write64(PEB+0x238n,PEB+0xd020n);
                await p.procedure(this.address('version'));this.stages.push('original NLS, heap, version and dynamic TLS initialization');
                const records=[p.modules.get(p.main),...p.order.filter(r=>r.name!==p.main)];
                for(let i=0;i<32;i++) {
                    const head=this.address('hash')+BigInt(i*16);this.write64(head,head);this.write64(head+8n,head);
                }
                for(let i=0;i<3;i++) {
                    const head=PEB+0x1010n+BigInt(i*16);this.write64(head,head);this.write64(head+8n,head);
                }
                for(const record of records) {
                    const path=this.modulePaths.get(record.name)||'\\??\\C:\\'+record.name,descriptor=new Uint8Array(16),v=new DataView(descriptor.buffer);
                    v.setUint16(0,path.length*2,true);v.setUint16(2,(path.length+1)*2,true);v.setBigUint64(8,SCRATCH+32n,true);
                    p.memory.writeLoader(SCRATCH,descriptor);p.memory.writeLoader(SCRATCH+32n,
                        Array.from({length:path.length+1},(_,i)=>i===path.length?[0,0]:[path.charCodeAt(i)&255,path.charCodeAt(i)>>8]).flat());
                    const entry=await p.procedure(this.address('allocate'),[record.image.base,SCRATCH,1n]);
                    if(!entry || this.read64(entry+0x30n)!==record.image.base)throw Error('Original Wine module registration failed: '+record.name);
                    const nodeAddress=this.read64(entry+0x98n);p.memory.read(nodeAddress,48,E.READ|E.WRITE);
                    const flags=new DataView(p.memory.read(entry+0x68n,4).buffer).getUint32(0,true);
                    this.write32(entry+0x68n,((flags&~2)|(record===this.ntdll?0x80000:0))>>>0);
                    // Imports are pinned, relocated and bound by prepare().
                    // Pin mapped images, but mark attached only after actual
                    // attach. Wine's private TLS marker enables real callbacks.
                    p.memory.writeLoader(entry+0x6cn,[255,255,...(record.tls?[255,255]:[0,0])]);
                    record.wineLdr=entry;this.records.set(record.name,{entry,node:nodeAddress,record});
                    if(record.name==='ntdll.dll')this.write64(this.address('nodeNtdll'),nodeAddress);
                    if(record.name==='kernel32.dll')this.write64(this.address('nodeKernel32'),nodeAddress);
                }
                if(!this.read64(this.address('nodeNtdll')) || !this.read64(this.address('nodeKernel32')))
                    throw Error('Original Wine core module records missing');
                if(await p.procedure(p.resolve('ntdll.dll','LdrDisableThreadCalloutsForDll'),[this.ntdll.image.base]))
                    throw Error('Original NTDLL thread-callout state was not registered');
                for(const {node,record} of this.records.values())for(const dependency of record.dependencies) {
                    const target=this.records.get(dependency.name);
                    if(!target || !(await p.procedure(this.address('dependency'),[node,target.node,this.read64(node+40n)])))
                        throw Error('Original Wine dependency registration failed');
                }
                this.stages.push('original Wine module allocator, basename hashes, address tree and dependency graph');
                this.state='ready';return this;
            } catch(error){this.state='failed';error.loaderStages=this.stages.slice();throw error;}
        }
        async attach(name) {
            if(this.state!=='ready')throw Error('Original preloaded loader is not ready');
            const record=this.records.get(W.moduleName(name));if(!record)throw Error('Image not registered with original Wine');
            if(record.record.name===this.process.main) {
                // Wine's LdrInitializeThunk marks the EXE attached, walks its
                // DLL dependencies and invokes EXE TLS callbacks. It never
                // calls the EXE entry as DllMain. process_attach() alone does
                // call a non-null EntryPoint, even for an EXE, so forwarding
                // the main image to that private DLL routine starts it twice
                // and starts its first invocation outside the scheduler.
                const flags=new DataView(this.process.memory.read(record.entry+0x68n,4).buffer).getUint32(0,true);
                if(flags&0x80000)return 0n;
                this.write32(record.entry+0x68n,(flags|0x80000)>>>0);record.attached=true;
                for(const dependency of record.record.dependencies)await this.attach(dependency.name);
                await this.process.callbacks(record.record,1);
                this.stages.push(name+' original dependency attach and EXE TLS; main entry deferred');
                return 0n;
            }
            const status=await this.process.procedure(this.address('attach'),[record.node,1n]);
            if(status&0xffffffffn)throw Error('Original Wine attach returned 0x'+status.toString(16)+' for '+name);
            // Report only flags published by Wine's real process_attach.
            for(const r of this.records.values()) {
                const flags=new DataView(this.process.memory.read(r.entry+0x68n,4).buffer).getUint32(0,true);
                r.attached=!!(flags&0x80000);
            }
            this.stages.push(name+' original dependency/TLS/DllMain attach');
            return status;
        }
        threadModules(reason) {
            if(this.state!=='ready' || ![2,3].includes(reason) || this.process.state==='closed')
                throw Error('Thread notifications require ready original Wine records');
            const reverse=reason===3,head=PEB+0x1030n,link=reverse?8n:0n,back=reverse?0n:8n,
                byEntry=new Map([...this.records.values()].map(r=>[r.entry,r.record])),result=[],seen=new Set();
            let previous=head,current=this.read64(head+link);
            while(current!==head) {
                if(seen.has(current) || seen.size>=this.records.size || this.read64(current+back)!==previous)
                    throw Error('Invalid original Wine initialization list');
                seen.add(current);const entry=current-0x20n,record=byEntry.get(entry);
                if(!record)throw Error('Unregistered original Wine thread notification module');
                const flags=new DataView(this.process.memory.read(entry+0x68n,4).buffer).getUint32(0,true);
                if((flags&0x80000) && !(flags&0x40000))result.push(record);
                previous=current;current=this.read64(current+link);
            }
            if(this.read64(head+back)!==previous)throw Error('Invalid original Wine initialization list tail');
            return result;
        }
    }
    return {PreloadedLoader,NTDLL_SHA256:PIN};
});
