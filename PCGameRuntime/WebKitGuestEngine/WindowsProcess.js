/* Bounded Windows PE process bootstrap for the Wasm backend.
 * Loads original images into guest memory; never prepares native executable
 * pages. Native-service libraries can be explicitly marked preinitialized by
 * the coordinator. That mode does NOT claim Wine's own LdrInitializeThunk ran.
 * Dynamic loading, SEH and child processes remain out
 * of scope; unsupported metadata fails before publishing an address space.
 */
(function(root) {
    'use strict';
    const W=typeof module!=='undefined' && module.exports?require('./WindowsRuntime.js'):root.PCWindowsWasm;
    const E=typeof module!=='undefined' && module.exports?require('./X64Wasm.js'):root.PCX64Wasm;
    const T=typeof module!=='undefined' && module.exports?require('./WindowsThreads.js'):root.PCWindowsThreads;
    const {READ,WRITE,EXEC}=E, PAGE=4096, STACK=0x7ffff00000n, STACK_BYTES=65536,
        GATES=0x71000000n, TEB=0x72000000n, ENV=0x73000000n, TLS_DATA=0x74000000n, SHARED=0x7ffe0000n,
        NLS=0x75000000n, NLS_BYTES=0x40000;
    const round=n=>Math.ceil(n/PAGE)*PAGE, align=(n,a)=>Math.ceil(n/a)*a;
    const moduleName=W.moduleName, API_SET=0x77e00000n;
    // Only bounded SBCS code pages are integrated here. Validate every address
    // that Wine's init_codepage_table/casemap can derive before mapping data.
    function nlsTables(input) {
        if(input===null)return null;
        if(!input || Object.keys(input).sort().join(',')!=='ansi,case,oem')throw Error('Three NLS tables required');
        const copy={};
        for(const name of ['ansi','oem','case']) {
            const source=input[name];
            if(!(source instanceof Uint8Array) || source.length<32 || source.length>131072 || source.length%2)
                throw Error('Invalid bounded NLS resource');
            copy[name]=Uint8Array.from(source);
        }
        const cp=(bytes,id)=> {
            const view=new DataView(bytes.buffer), word=i=> {
                if(!Number.isInteger(i) || i<0 || i*2+2>bytes.length)throw Error('Truncated NLS table');
                return view.getUint16(i*2,true);
            }, header=word(0);
            if(header!==13 || word(1)!==id || word(2)!==1 || bytes.slice(14,26).some(b=>b))
                throw Error('Unsupported NLS code page');
            const wide=header+word(header)+1;
            let dbcs=header+257;if(word(dbcs++))dbcs+=256;
            if(word(dbcs)!==0 || wide<dbcs+1 || wide*2+65536>bytes.length)
                throw Error('Invalid SBCS translation table');
        };
        cp(copy.ansi,1252);cp(copy.oem,437);
        const view=new DataView(copy.case.buffer), total=copy.case.length/2, upper=2, lower=view.getUint16(2,true)+2;
        if(view.getUint16(0,true)!==1 || lower<258 || lower>=total)throw Error('Invalid Unicode case table');
        for(const [base,end] of [[upper,lower],[lower,total]]) {
            const word=i=> {
                if(i<0 || base+i>=end)throw Error('Unicode case index outside table');
                return view.getUint16((base+i)*2,true);
            };
            for(let hi=0;hi<256;hi++)for(let mid=0;mid<16;mid++) {
                const at=word(word(hi)+mid);word(at);word(at+15);
            }
        }
        return copy;
    }
    class WindowsProcess {
        constructor({modules,main,mainBase=null,preinitialized=[],transport,useWineGate=true,physicalMemoryBytes=null,cpuVendor='PCGamesWasm!',processorCount=1,
            maximumPages=512,maximumModules=8,moduleAdmissionLimit=32,maximumImageBytes=16*1024*1024,maximumSourceBytes=128*1024*1024,roundImageExtent=false,apiSet=null,preload=[],allowImportCycles=false,commandLine=null,imagePath=null,currentDirectory='C:\\',processId=1001n,threadId=1002n,initializeHeap=false,nls=null,threading=false,schedulerOptions={},preserveDelayImports=false,extraNls=[],memoryDiagnostics=null,procedureLimits={budget:100000,timeoutMs:5000}}={}) {
            if(![32,128].includes(moduleAdmissionLimit) || !Number.isInteger(maximumModules) || maximumModules<1 || maximumModules>moduleAdmissionLimit ||
                !Array.isArray(modules) || !modules.length || modules.length>maximumModules)throw Error('Bounded module set required');
            this.maximumModules=maximumModules;this.moduleAdmissionLimit=moduleAdmissionLimit;
            this.maximumImageBytes=W.imageByteLimit(maximumImageBytes);
            if(typeof roundImageExtent!=='boolean')throw Error('Invalid image extent compatibility mode');
            this.roundImageExtent=roundImageExtent;
            if(!Number.isSafeInteger(maximumSourceBytes) || maximumSourceBytes<PAGE || maximumSourceBytes>512*1024*1024 || maximumSourceBytes%PAGE)
                throw Error('Invalid aggregate owned source byte budget');
            this.maximumSourceBytes=maximumSourceBytes;
            // Validate the entire immutable admission plan before copying any
            // source. A per-image opt-in does not multiply the raw RAM budget.
            const admission=[],names=new Set();let sourceBytes=0;
            for(const {name,bytes} of modules) {
                const key=moduleName(name);if(names.has(key))throw Error('Duplicate module');names.add(key);
                if(!(bytes instanceof Uint8Array) && !Array.isArray(bytes))throw Error('Bounded image byte array required');
                const length=bytes.length;
                if(!Number.isSafeInteger(length) || length<256 || length>this.maximumImageBytes)throw Error('Invalid bounded DOS image');
                sourceBytes+=length;
                if(sourceBytes>maximumSourceBytes)throw Error('Aggregate owned source byte budget exceeded');
                admission.push({key,bytes,length});
            }
            this.sourceBytes=sourceBytes;this.sources=new Map();
            for(const {key,bytes,length} of admission) {
                // Use the already admitted fixed capacity, not a second
                // mutable length lookup in the copying helper. Typed-array
                // set uses its actual internal size; growth fails bounded.
                const copy=new Uint8Array(length);copy.set(bytes);
                this.sources.set(key,copy);
            }
            // Keep the qualified <=32-module layout byte-for-byte. Expanded
            // admission adds only page-rounded storage above its record arena.
            this.environmentBytes=maximumModules<=8?65536:Math.max(131072,round(0x10000+maximumModules*0x300));
            this.main=moduleName(main);this.mainBase=mainBase;this.preinitialized=new Set(preinitialized.map(moduleName));
            if([...this.preinitialized].some(n=>!this.sources.has(n) || n===this.main))throw Error('Invalid preinitialized library');
            if(!Array.isArray(preload) || preload.length>maximumModules)throw Error('Invalid preloaded module set');
            this.preload=preload.map(moduleName);
            if(new Set(this.preload).size!==this.preload.length || this.preload.some(n=>!this.sources.has(n) || n===this.main))
                throw Error('Invalid preloaded library');
            this.apiSet=apiSet===null?null:new W.APISetNamespace(apiSet);
            if(typeof allowImportCycles!=='boolean')throw Error('Invalid import-cycle mode');
            this.allowImportCycles=allowImportCycles;this.importCycles=[];
            this.commandLine=commandLine===null?'C:\\'+main:commandLine;
            if(typeof this.commandLine!=='string' || this.commandLine.length>1024 || this.commandLine.includes('\0'))throw Error('Invalid command line');
            const path=value=>typeof value==='string'&&value.length<=1023&&/^C:\\/i.test(value)&&
                !/[\x00-\x1f/]/.test(value)&&value.slice(3).split('\\').every((part,i,list)=>
                    (!part&&i===list.length-1)||!!part&&part!=='.'&&part!=='..'&&!/[:*?"<>|]/.test(part));
            this.imagePath=imagePath===null?'C:\\'+this.main:imagePath;
            if(!path(this.imagePath)||this.imagePath.split('\\').at(-1).toLowerCase()!==this.main||!path(currentDirectory))
                throw Error('Invalid owned process image or current directory');
            this.currentDirectory=currentDirectory.endsWith('\\')?currentDirectory:currentDirectory+'\\';
            if(typeof processId!=='bigint' || typeof threadId!=='bigint' || processId<=0n || threadId<=0n ||
                processId>0xffffffffn || threadId>0xffffffffn)throw Error('Invalid process identity');
            this.processId=processId;this.threadId=threadId;this.useWineGate=useWineGate;
            if(typeof initializeHeap!=='boolean')throw Error('Invalid process heap mode');
            this.initializeHeap=initializeHeap;this.processHeap=0n;
            this.nls=nlsTables(nls);this.nlsInitialized=false;
            if(!Array.isArray(extraNls) || extraNls.length>8)throw Error('Invalid additional NLS resources');
            this.extraNls=extraNls.map(({type,id,bytes})=>{
                if(!Number.isInteger(type) || ![0,9,10,11,12].includes(type) || !Number.isInteger(id) || id<0 || id>65535 ||
                    !(bytes instanceof Uint8Array) || bytes.length<32 || bytes.length>4194304)throw Error('Invalid NLS section');
                return {type,id,bytes:Uint8Array.from(bytes)};
            });
            if(new Set(this.extraNls.map(r=>r.type+':'+r.id)).size!==this.extraNls.length)throw Error('Duplicate NLS section');
            if(this.nls && this.extraNls.some(r=>r.type===11 && [1252,437].includes(r.id)))throw Error('Duplicate core code page');
            if(this.extraNls.reduce((n,r)=>n+round(r.bytes.length),0)>0xf00000)throw Error('Combined NLS section budget');
            if(typeof threading!=='boolean')throw Error('Invalid threading mode');
            this.threading=threading;this.schedulerOptions=schedulerOptions;this.scheduler=null;
            if(typeof preserveDelayImports!=='boolean')throw Error('Invalid delayed-import mode');
            this.preserveDelayImports=preserveDelayImports;
            this.memory=new E.GuestMemory(maximumPages,{diagnostics:memoryDiagnostics,owner:String(processId)+':'+this.main,cpuVendor,processorCount});this.vm=new W.NTVirtualMemory(this.memory);
            if(!procedureLimits || Object.keys(procedureLimits).sort().join(',')!=='budget,timeoutMs')throw Error('Explicit procedure limits required');
            new W.RegionRunner(this.memory,procedureLimits);this.procedureLimits={...procedureLimits};
            this.clocks=new W.NTClockServices(this.memory,transport);this.files=new W.NTFileServices(this.memory,transport);
            this.startup=new W.NTStartupServices(this.memory,{physicalMemoryBytes});
            this.modules=new Map();this.events=[];this.initialized=[];this.state='new';this.metrics=[];this.procedureCache=new W.TranslationCache();
            // Pinned ntdll/unix/system.c uses a process-local static advisory
            // state, initially SYSTEM_REQUIRED | DISPLAY_REQUIRED | USER_PRESENT.
            // This does not acquire native iOS power/background privileges.
            this.executionState=7;
            this.continuations={calls:0,restored:0,failures:0,recent:[]};
        }
        place(image,requested) {
            const fixed=[{base:GATES,size:PAGE},{base:TEB,size:20480},{base:ENV,size:Math.max(131072,this.environmentBytes)},{base:0x76000000n,size:0x8000000},
                {base:TLS_DATA,size:8*1024*1024},{base:NLS,size:0x1000000},{base:SHARED,size:8192},{base:STACK,size:STACK_BYTES}];
            const occupied=[...fixed,...[...this.modules.values()].map(m=>({base:m.image.base,size:m.image.mappedSize}))];
            const fits=base=>base>=65536n && !(base&65535n) && base+BigInt(image.mappedSize)<=0x7fffffff0000n &&
                occupied.every(m=>base>=m.base+BigInt(m.size) || base+BigInt(image.mappedSize)<=m.base);
            let base=requested===null?image.base:BigInt(requested);
            if(!fits(base)) {
                if(requested!==null)throw Error('Requested main image address conflicts');
                base=0x180000000n;
                // Advance across occupied extents, rather than spending the
                // entire search budget stepping through the first 64 MiB.
                // Large ordinary dependency sets legitimately exceed that
                // span. This still selects the first fitting 64 KiB slot,
                // bounded by the number of owned obstacles, not RAM size.
                for(let attempts=0;!fits(base);attempts++) {
                    if(attempts>occupied.length)throw Error('No bounded image address available');
                    const overlaps=occupied.filter(m=>base<m.base+BigInt(m.size)&&base+BigInt(image.mappedSize)>m.base);
                    if(!overlaps.length)throw Error('No bounded image address available');
                    const end=overlaps.reduce((n,m)=>m.base+BigInt(m.size)>n?m.base+BigInt(m.size):n,base);
                    base=(end+65535n)&~65535n;
                }
            }
            return image.relocated(base);
        }
        load(name,host=null) {
            name=moduleName(name);
            if(this.apiSet && W.apiSetPrefix(name)) {
                const target=this.apiSet.resolve(name,host);
                if(target===null)throw Error('API-set host not available: '+name);
                if(target!==undefined)name=moduleName(target);
                if(W.apiSetPrefix(name) && target!==undefined)throw Error('API-set host must be a physical module');
            }
            if(this.modules.has(name))return this.modules.get(name);
            if(this.state!=='new')throw Error('Dynamic module loading is not integrated');
            if(this.modules.size>=this.maximumModules)throw Error('Prepared module budget exceeded');
            const bytes=this.sources.get(name);if(!bytes)throw Error('Missing module: '+name);
            const source=new W.PortableImage(bytes,{maximumImageBytes:this.maximumImageBytes,roundImageExtent:this.roundImageExtent});
            if(name!==this.main && !source.isDLL)throw Error('Dependency is not a DLL');
            if(source.directories[14].rva)throw Error('Managed images unsupported');
            if(source.directories[13].rva && !this.preserveDelayImports)throw Error('Delay imports unsupported');
            const delayedImports=this.preserveDelayImports?source.delayImports():[];
            const image=this.place(source,name===this.main?this.mainBase:null);
            // place() produced a separately owned relocated image. The
            // admission parse is now dead even if the JS collector has not
            // run yet; detach only this private temporary backing.
            W.releaseOwnedImageBytes(source.bytes);
            const record={name,image,dependencies:new Set(),preinitialized:this.preinitialized.has(name),tls:null,delayedImports};
            this.modules.set(name,record);return record;
        }
        resolve(name,symbol,requester=null,chain=[]) {
            const target=this.load(name,requester?requester.name:null), key=target.name+'!'+typeof symbol+':'+symbol;
            if(chain.includes(key) || chain.length>=32)throw Error('Forwarded export cycle/budget');
            if(requester && requester!==target)requester.dependencies.add(target);
            const entry=target.image.exportEntry(symbol);
            if(!entry.forward)return target.image.base+BigInt(entry.rva);
            const match=/^([a-zA-Z0-9_.-]+)\.([a-zA-Z0-9_?$@-]+|#[0-9]+)$/.exec(entry.forward);
            if(!match)throw Error('Invalid forwarded export');
            const library=/\.(dll|exe|drv|asi)$/i.test(match[1])?match[1]:match[1]+'.dll';
            const alias=match[2][0]==='#'?Number(match[2].slice(1)):match[2];
            if(typeof alias==='number' && (!Number.isSafeInteger(alias) || alias<0 || alias>0xffffffff))throw Error('Invalid forwarded ordinal');
            return this.resolve(library,alias,target,[...chain,key]);
        }
        tls(image,index) {
            const directory=image.directories[9];if(!directory.rva)return null;
            if(directory.size<40)throw Error('Truncated TLS directory');
            const at=image.raw(directory.rva,40), start=image.u64(at), end=image.u64(at+8), indexAddress=image.u64(at+16),
                callbacksAddress=image.u64(at+24), zero=image.u32(at+32), encoded=(image.u32(at+36)>>>20)&15;
            const rva=(address,bytes)=> {
                if(address<image.base || address+BigInt(bytes)>image.base+BigInt(image.size))throw Error('TLS address outside owning image');
                return Number(address-image.base);
            };
            if(end<start || end-start>1048576n || zero>1048576 || encoded>14)throw Error('TLS size/alignment budget');
            const size=Number(end-start), alignment=encoded?2**(encoded-1):1;
            if((!start)!==(!end))throw Error('Invalid empty TLS template');
            const template=size?image.bytes.slice(image.raw(rva(start,size),size),image.raw(rva(start,size),size)+size):new Uint8Array();
            const slot=rva(indexAddress,4);
            if(!image.sections.some(s=>(s.permissions&WRITE) && slot>=s.rva && slot+4<=s.rva+s.size))throw Error('TLS index is not writable');
            // AddressOfIndex may point into a writable section's zero-fill
            // tail. It is mapped memory, not necessarily file-backed bytes.
            const callbacks=[];
            if(callbacksAddress) for(let i=0;;i++) {
                if(i>=64)throw Error('Unterminated TLS callback list');
                const callback=image.u64(image.raw(rva(callbacksAddress+BigInt(i*8),8),8));if(!callback)break;
                const offset=rva(callback,1);
                if(!image.sections.some(s=>(s.permissions&EXEC) && offset>=s.rva && offset<s.rva+s.size))throw Error('TLS callback is not executable');
                callbacks.push(callback);
            }
            return {index,indexRVA:slot,template,zero,alignment,callbacks,size:size+zero};
        }
        prepare() {
            if(this.state!=='new')throw Error('Process can be prepared only once');
            try {
                const main=this.load(this.main);if(main.image.isDLL || !main.image.entry)throw Error('Executable entry point required');
                for(const name of this.preload)this.load(name);
                // Map iteration includes dependencies discovered by forwarding.
                for(const record of this.modules.values())for(const binding of record.image.imports()) {
                    const address=this.resolve(binding.library,binding.symbol,record);
                    record.image.bytes.set(W.wordBytes(address),record.image.raw(binding.iat,8));
                }
                const order=[], active=new Set(), visited=new Set();
                const visit=record=> {
                    if(active.has(record)) {
                        if(!this.allowImportCycles)throw Error('Cyclic DLL initialization unsupported');
                        // Wine also skips a dependency whose attach is already
                        // in progress. This orders our explicit static attach
                        // coordinator; it does not create Wine DDAG records.
                        this.importCycles.push(record.name);return;
                    }
                    if(visited.has(record))return;
                    active.add(record);for(const dependency of record.dependencies)visit(dependency);
                    active.delete(record);visited.add(record);order.push(record);
                };visit(main);for(const record of this.modules.values())visit(record);this.order=order;
                let tlsSize=0,index=0;
                for(const record of order) {
                    record.tls=this.tls(record.image,index);
                    if(record.tls) {
                        if(record.preinitialized)throw Error('Preinitialized library TLS must be supplied explicitly');
                        record.tls.offset=align(tlsSize,record.tls.alignment);tlsSize=record.tls.offset+record.tls.size;index++;
                    }
                }
                if(tlsSize>8*1024*1024)throw Error('Combined TLS budget exceeded');
                // Preflight actual backing before constructing image snapshots
                // or growing Wasm. Sparse image gaps do not consume backing.
                const startupSizes=[STACK_BYTES,PAGE,8192,2*PAGE,PAGE,
                    this.environmentBytes,round(Math.max(tlsSize,1)),8192];
                if(this.apiSet)startupSizes.push(round(this.apiSet.bytes.length));
                if(this.nls)for(const name of ['ansi','oem','case'])startupSizes.push(round(this.nls[name].length));
                for(const resource of this.extraNls)startupSizes.push(round(resource.bytes.length));
                let requiredBacking=this.memory.next;
                const addBacking=size=>{
                    requiredBacking=align(requiredBacking,16)+size;
                    if(requiredBacking>this.memory.maximumBytes)throw Error('Prepared process backing exceeds linear memory budget');
                };
                for(const record of this.modules.values()) {
                    addBacking(round(record.image.headerSize));
                    for(const section of record.image.sections)addBacking(section.size);
                }
                for(const size of startupSizes)addBacking(size);
                const environment=new Uint8Array(this.environmentBytes), env=new DataView(environment.buffer), teb=new Uint8Array(8192), tv=new DataView(teb.buffer),
                    tlsBytes=new Uint8Array(round(Math.max(tlsSize,1))), shared=new Uint8Array(8192), sv=new DataView(shared.buffer),
                    activation=new Uint8Array(PAGE),av=new DataView(activation.buffer);
                const u64=(view,at,value)=>view.setBigUint64(at,value,true);
                u64(tv,0x08,STACK+BigInt(STACK_BYTES));u64(tv,0x10,STACK);u64(tv,0x30,TEB);
                u64(tv,0x40,this.processId);u64(tv,0x48,this.threadId);u64(tv,0x58,ENV+0x3000n);u64(tv,0x60,ENV);
                // Wine's native TEB constructor initializes this private
                // scratch descriptor before any ANSI Win32 API runs.
                // Zero capacity makes file/module-name conversion fail
                // before the filesystem is even queried.
                tv.setUint16(0x125a,522,true);u64(tv,0x1260,TEB+0x1268n);
                u64(tv,0x2c8,TEB+0x4000n);u64(tv,0x1478,STACK);
                u64(av,8,TEB+0x4008n);u64(av,16,TEB+0x4008n);av.setUint32(28,1,true);
                // Wine reserves PEB+0x2000 for debug options on x64. Keep the
                // process parameters elsewhere; a zero default disables logs.
                u64(env,0x10,main.image.base);u64(env,0x18,ENV+0x1000n);u64(env,0x20,ENV+0x4000n);
                if(this.apiSet)u64(env,0x68,API_SET);
                // Private fast-PEB critical section, initially unlocked. Its
                // layout matches Wine's RTL_CRITICAL_SECTION, not a host lock.
                u64(env,0x38,ENV+0xb000n);u64(env,0xb000,(1n<<64n)-1n);env.setUint32(0xb008,0xffffffff,true);
                env.setUint32(0xb8,this.memory.cpuModel.processorCount,true);
                u64(env,0x138,this.memory.cpuModel.affinityMask);
                const unicode=(at,offset,string)=> {
                    env.setUint16(at,string.length*2,true);env.setUint16(at+2,(string.length+1)*2,true);u64(env,at+8,ENV+BigInt(offset));
                    for(let i=0;i<string.length;i++)env.setUint16(offset+2*i,string.charCodeAt(i),true);
                };
                env.setUint32(0x1000,0x58,true);environment[0x1004]=1;
                env.setUint32(0x4000,0x1000,true);env.setUint32(0x4004,0x1000,true);env.setUint32(0x4008,1,true);
                unicode(0x4060,0x8000,this.imagePath);unicode(0x4070,0x9000,this.commandLine);
                unicode(0x4038,0xc100,this.currentDirectory);u64(env,0x4080,ENV+0xc000n);u64(env,0x43f0,4n);
                const records=[main,...order.filter(r=>r!==main)], entry=record=>(this.maximumModules>8?0x10000:0x5000)+records.indexOf(record)*0x300;
                for(let list=0;list<3;list++) {
                    const sequence=list===2?order:records, head=0x1010+16*list;let previous=head;
                    for(const record of sequence) {
                        const current=entry(record)+list*16;u64(env,previous,ENV+BigInt(current));u64(env,current+8,ENV+BigInt(previous));previous=current;
                    }
                    u64(env,previous,ENV+BigInt(head));u64(env,head+8,ENV+BigInt(previous));
                }
                for(const record of records) {
                    const at=entry(record), image=record.image;u64(env,at+0x30,image.base);
                    u64(env,at+0x38,image.entry?image.base+BigInt(image.entry):0n);env.setUint32(at+0x40,image.size,true);
                    unicode(at+0x48,at+0x100,record.name);unicode(at+0x58,at+0x100,record.name);
                    env.setUint32(at+0x68,image.isDLL?4:0,true);env.setUint16(at+0x6c,0xffff,true);
                    if(record.tls) {
                        const tls=record.tls;env.setUint16(at+0x6e,tls.index,true);tlsBytes.set(tls.template,tls.offset);
                        u64(env,0x3000+tls.index*8,TLS_DATA+BigInt(tls.offset));
                    }
                }
                shared[0x274+8]=1; // PF_RDTSC_INSTRUCTION_AVAILABLE matches CPUID/NT.
                shared[0x308]=this.useWineGate?1:0;u64(sv,0x1000,GATES+0x100n);
                const ranges=[...[...this.modules.values()].flatMap(r=>r.image.mappingRanges(false)),
                    {address:STACK,size:STACK_BYTES,permissions:READ|WRITE,owner:this},
                    {address:GATES,size:PAGE,permissions:READ|EXEC,bytes:[0x90],owner:this},
                    {address:TEB,size:8192,permissions:READ|WRITE,bytes:teb,owner:this},
                    // Wine's TEB32 reserve and debug_info occupy +0x2000 and
                    // +0x3000. Activation storage must not alias either.
                    {address:TEB+0x2000n,size:2*PAGE,permissions:READ|WRITE,owner:this},
                    {address:TEB+0x4000n,size:PAGE,permissions:READ|WRITE,bytes:activation,owner:this},
                    {address:ENV,size:environment.length,permissions:READ|WRITE,bytes:environment,owner:this},
                    {address:TLS_DATA,size:tlsBytes.length,permissions:READ|WRITE,bytes:tlsBytes,owner:this},
                    {address:SHARED,size:shared.length,permissions:READ,bytes:shared,owner:this}];
                if(this.apiSet)ranges.push({address:API_SET,size:round(this.apiSet.bytes.length),permissions:READ,bytes:this.apiSet.bytes,owner:this});
                if(this.nls) {
                    this.nlsAddresses={};let offset=0;
                    for(const name of ['ansi','oem','case']) {
                        const bytes=this.nls[name],address=NLS+BigInt(offset);
                        this.nlsAddresses[name]=address;
                        ranges.push({address,size:round(bytes.length),permissions:READ,bytes,owner:this});offset+=round(bytes.length);
                    }
                    if(offset>NLS_BYTES)throw Error('Combined NLS mapping budget');
                    // Writable NLSTABLEINFO is separate from read-only source data.
                    this.nlsAddresses.info=ENV+0xa000n;
                }
                let extraOffset=0x100000;
                for(const resource of this.extraNls) {
                    const address=NLS+BigInt(extraOffset);ranges.push({address,size:round(resource.bytes.length),permissions:READ,bytes:resource.bytes,owner:this});
                    this.startup.nlsSections.push({type:resource.type,id:resource.id,address,length:resource.bytes.length});extraOffset+=round(resource.bytes.length);
                }
                if(this.nls)for(const [name,id] of [['ansi',1252],['oem',437]])
                    this.startup.nlsSections.push({type:11,id,address:this.nlsAddresses[name],length:this.nls[name].length});
                this.memory.mapMany(ranges);
                this.updateSharedTime();
                for(const record of order)if(record.tls)
                    this.memory.writeLoader(record.image.base+BigInt(record.tls.indexRVA),W.wordBytes(BigInt(record.tls.index)).slice(0,4));
                this.state='prepared';return this;
            } catch(error){this.state='failed';throw error;}
        }
        updateSharedTime() {
            // Wine's tick exports read KUSER_SHARED_DATA directly. A clock
            // syscall is therefore insufficient for CPU-only timer polling.
            const now=performance.now(),millis=Math.floor(now);
            if(this.sharedClockMs!==undefined&&millis<=this.sharedClockMs)return;
            this.memory.assertMutable();
            const mapping=this.memory.mappingAt(SHARED);
            if(!mapping||mapping.owner!==this||mapping.permissions!==READ||mapping.size<0x330)
                throw Error('Owned read-only shared Windows clock required');
            const view=new DataView(this.memory.memory.buffer,mapping.linear+Number(SHARED-mapping.base),0x330),
                ticks=BigInt(millis),interrupt=BigInt(Math.floor(now*10000)),
                system=BigInt(Date.now())*10000n+116444736000000000n,
                publish=(offset,value)=>{
                    const high=Number(value>>32n&0xffffffffn);
                    // Pinned Wine publishes high2, low, then high1. No guest
                    // executes concurrently with this synchronous host update.
                    view.setUint32(offset+8,high,true);view.setUint32(offset,Number(value&0xffffffffn),true);
                    view.setUint32(offset+4,high,true);
                };
            publish(8,interrupt);publish(0x14,system);publish(0x320,ticks);
            view.setUint32(0,Number(ticks&0xffffffffn),true);view.setUint32(4,0x1000000,true);
            view.setBigUint64(0x300,10000000n,true);this.sharedClockMs=millis;
        }
        service(gate) {
            const number=Number(this.memory.state().registers[0]&0xffffffffn);
            if(number===0x7fff0010)return this.unixCall(gate);
            if([0x43,0x75].includes(number))return this.continueContext(gate);
            if(number===0x0d&&Number(this.memory.state().registers[2]&0xffffffffn)===10)return this.zeroTlsSlots(gate);
            if(this.user && this.user.supports(number))return this.user.call(gate);
            if(this.scheduler && this.scheduler.handlesCall(number))return this.scheduler.call(gate);
            if(this.startup.handlesCall(number,[this.memory.state().registers[10]]) ||
                ([15,0x49].includes(number) && !this.files.transport))return this.startup.call(gate);
            if(number===0x23 && this.unixChannel && Number(this.memory.state().registers[8]&0xffffffffn)===1000)
                return this.queryUnixModule(gate);
            if([0x18,0x1e,0x23,0x50].includes(number))return this.vm.call(gate);
            if([0x31,0x5a].includes(number))return this.clocks.call(gate);
            if(number===0xef)return this.setThreadExecutionState(gate);
            if(number===0x93)return this.vm.channel.local(()=>{
                const {args:a}=W.ntArguments(this.memory,3,gate);
                if(a[0]!==BigInt.asUintN(64,-1n))return W.NT.INVALID_HANDLE;
                if(a[1]+a[2]>(1n<<64n))return W.NT.INVALID_PARAMETER;
                // Translated regions are the guest instruction cache. Retire
                // their aliases before the next dispatch; no native memory
                // permission or executable allocation is involved.
                this.procedureCache.clear();this.scheduler?.cache.clear();return W.NT.SUCCESS;
            },{wineGate:gate});
            if([0x33,0x35,0x55,0x3d,0xbe,6,15,17,39].includes(number))return this.files.call(gate);
            if(number===0x58) {
                const context={};
                try {
                    const {args:a}=W.ntArguments(this.memory,3,gate),attributes=new DataView(this.memory.read(a[2],48).buffer),
                        nameAddress=attributes.getBigUint64(16,true),objectNameAddress=nameAddress?new DataView(this.memory.read(nameAddress,16).buffer):null;
                    context.output=a[0].toString(16);context.desiredAccess=a[1].toString(16);
                    context.rootDirectory=attributes.getBigUint64(8,true).toString(16);
                    context.attributes=attributes.getUint32(24,true);
                    if(objectNameAddress) {
                        const length=objectNameAddress.getUint16(0,true),maximum=objectNameAddress.getUint16(2,true),buffer=objectNameAddress.getBigUint64(8,true);
                        if(length>4096||length%2||length>maximum)throw Error('Invalid bounded directory name');
                        context.objectName=length?new TextDecoder('utf-16le').decode(this.memory.read(buffer,length)):'';
                    } else context.objectName=null;
                } catch(error) { context.captureError=String(error).slice(0,160); }
                throw Error('Unimplemented process NT service 0x58 '+JSON.stringify(context));
            }
            throw Error('Unimplemented process NT service 0x'+number.toString(16));
        }
        setThreadExecutionState(gate) {
            return this.vm.channel.local(()=>{
                const {args:a}=W.ntArguments(this.memory,2,gate),next=Number(a[0]&0xffffffffn);
                // Validate the complete ULONG destination before changing
                // state. A bad pointer must not leave a partial write/update.
                try{if(!a[1])return W.NT.ACCESS_VIOLATION;this.memory.read(a[1],4,WRITE);}
                catch(_){return W.NT.ACCESS_VIOLATION;}
                this.memory.writeLoader(a[1],W.wordBytes(BigInt(this.executionState)).slice(0,4));
                // Match Wine's advisory stub, including its process-global
                // (not per-thread) persistence and accepted ULONG flag bits.
                if(!(this.executionState&0x80000000)||(next&0x80000000))this.executionState=next;
                return W.NT.SUCCESS;
            },{wineGate:gate});
        }
        continueContext(gate) {
            const memory=this.memory,channel=this.vm.channel,boundary=channel.begin(gate),
                {args:a}=W.ntArguments(memory,2,gate),number=Number(boundary.state.registers[0]&0xffffffffn),
                record={number,pointer:a[0].toString(16),argument:a[1].toString(16),flags:null,rip:null,mxcsr:null,restored:false},
                history=this.continuations;
            history.calls++;
            const publish=()=>{if(history.recent.length===4)history.recent.shift();history.recent.push(record);},
                reject=(status,reason)=>{record.status=status;record.reason=reason;history.failures++;publish();return channel.finish(boundary,BigInt(status));};
            let bytes,view;
            try {
                let alert=number===0x43?Number(a[1]&255n):Number(a[1]);
                if(number===0x75&&a[1]>255n) {
                    const k=new DataView(memory.read(a[1],24,READ).buffer);
                    if(k.getUint32(0,true)>3||k.getUint32(4,true)&~3||k.getBigUint64(8,true)||k.getBigUint64(16,true))
                        return reject(W.NT.INVALID_PARAMETER,'Invalid KCONTINUE_ARGUMENT');
                    alert=k.getUint32(4,true);
                }
                // User APC delivery is not implemented by this scheduler.
                if(alert)return reject(W.NT.NOT_SUPPORTED,'Alert/APC continuation is unavailable');
                if(!a[0])return reject(W.NT.ACCESS_VIOLATION,'NULL CONTEXT');
                // Snapshot the full fixed AMD64 CONTEXT before changing any
                // state, including when it aliases the old syscall stack.
                bytes=memory.read(a[0],0x4d0,READ);view=new DataView(bytes.buffer);
            }catch(_){return reject(W.NT.ACCESS_VIOLATION,'Unreadable continuation input');}
            const flags=view.getUint32(0x30,true);record.flags=flags;record.rip=view.getBigUint64(0xf8,true).toString(16);record.mxcsr=view.getUint32(0x34,true);
            if((flags&0x00ff0000)!==0x00100000)return reject(W.NT.INVALID_PARAMETER,'Only AMD64 CONTEXT is accepted');
            // Unwind/exception reporting bits are metadata. Debug registers,
            // extended state and unsupported architecture bits are not ignored.
            if(flags&~0xf810000f)return reject(W.NT.NOT_SUPPORTED,'Unsupported CONTEXT group');
            if(flags&1) {
                const eflags=view.getUint32(0x44,true);
                if((eflags&~0x210ed7)||!(eflags&2)||!(eflags&0x200))
                    return reject(W.NT.NOT_SUPPORTED,'Unsupported privilege/trap flag state');
            }
            const selectors=[[1,0x38,1],[2,0x42,1],[3,0x3a,4],[0,0x3c,4],[4,0x3e,4],[5,0x40,4]];
            for(const [index,offset,group]of selectors)if((flags&group)&&view.getUint16(offset,true)!==boundary.state.segments[index])
                return reject(W.NT.NOT_SUPPORTED,'Segment descriptor changes are unavailable');
            if(flags&8) {
                if(record.mxcsr>0xffff)return reject(W.NT.INVALID_PARAMETER,'Reserved MXCSR bits');
                // Full x87 CONTEXT restoration remains unsupported. Accept
                // only an explicitly reset bank, never discard a live bank.
                if(view.getUint16(0x100,true)!==0x37f||view.getUint16(0x102,true)||view.getUint8(0x104)||view.getUint16(0x106,true)||
                    [0x108,0x10c,0x110,0x114].some(o=>view.getUint32(o,true)))
                    return reject(W.NT.NOT_SUPPORTED,'Non-reset x87 context is unavailable');
            }
            const context=memory.saveContext(),core=new DataView(context.core.buffer),set=(r,n)=>core.setBigUint64(r*8,n,true);
            // Start from the ordinary syscall return, then overlay precisely
            // the requested groups. Successful NtContinue must not go through
            // HostCallChannel.finish: that would overwrite restored RAX/RIP/RSP.
            set(0,0n);
            if(gate!==null){set(4,boundary.state.registers[4]+8n);core.setBigUint64(E.ABI.rip,boundary.returnAddress,true);}
            else {set(1,boundary.state.rip+2n);set(11,BigInt(boundary.state.flags));core.setBigUint64(E.ABI.rip,boundary.state.rip+2n,true);}
            if(flags&2)for(const [i,offset]of [0x78,0x80,0x88,0x90,0x98,0xa0,0xa8,0xb0,0xb8,0xc0,0xc8,0xd0,0xd8,0xe0,0xe8,0xf0].entries())
                if(i!==4)set(i,view.getBigUint64(offset,true));
            if(flags&1) {
                set(4,view.getBigUint64(0x98,true));core.setBigUint64(E.ABI.rip,view.getBigUint64(0xf8,true),true);
                core.setUint32(E.ABI.flags,view.getUint32(0x44,true),true);
            }
            if(flags&8){core.setUint32(E.ABI.mxcsr,record.mxcsr,true);context.xmm.set(bytes.subarray(0x1a0,0x2a0));
                context.x87.fill(0);new DataView(context.x87.buffer).setUint16(0,0x37f,true);}
            for(const offset of [E.ABI.status,E.ABI.retired,E.ABI.faultAccess])core.setUint32(offset,0,true);
            core.setBigUint64(E.ABI.faultAddress,0n,true);
            memory.restoreContext(context);record.restored=true;record.status=0;history.restored++;publish();return memory.state();
        }
        continuationSnapshot(){return {...this.continuations,recent:this.continuations.recent.map(r=>({...r}))};}
        zeroTlsSlots(gate) {
            return this.vm.channel.local(()=>{
                const {args:a}=W.ntArguments(this.memory,4,gate);
                // Wine ThreadZeroTlsCell is a process-wide clear requested on
                // the current thread, including during original DLL attach.
                if(a[0]!==BigInt.asUintN(64,-2n))return W.NT.NOT_SUPPORTED;
                if(Number(a[3]&0xffffffffn)!==4)return W.NT.INVALID_PARAMETER;
                let index,outputs=[];
                try {
                    index=new DataView(this.memory.read(a[2],4,READ).buffer).getUint32(0,true);
                    if(index>=1088)return W.NT.INVALID_PARAMETER;
                    const tebs=new Set([TEB,this.memory.state().gsBase,...(this.scheduler?.threads||[]).map(t=>t.teb)]);
                    for(const teb of tebs){if(!teb)return W.NT.INVALID_PARAMETER;
                        const data=new DataView(this.memory.read(teb,8192,READ).buffer);
                        if(data.getBigUint64(0x30,true)!==teb||data.getBigUint64(0x40,true)!==this.processId||data.getBigUint64(0x60,true)!==ENV)
                            return W.NT.INVALID_PARAMETER;
                        const expansion=data.getBigUint64(0x1780,true),at=index<64?teb+0x1480n+BigInt(index)*8n:expansion?expansion+BigInt(index-64)*8n:0n;
                        if(at){this.memory.read(at,8,WRITE);outputs.push(at);}
                    }
                }catch(_){return W.NT.ACCESS_VIOLATION;}
                // All live thread destinations pass before the first write.
                for(const at of outputs)this.memory.writeLoader(at,W.wordBytes(0n));return W.NT.SUCCESS;
            },{wineGate:gate});
        }
        installUnixBridge() {
            if(this.busy || this.unixChannel || this.state!=='prepared')throw Error('Unix bridge requires an idle prepared process');
            const ntdll=this.modules.get('ntdll.dll');if(!ntdll)throw Error('Original Wine NTDLL required');
            const dispatcher=ntdll.image.base+BigInt(ntdll.image.exportEntry('__wine_unix_call_dispatcher').rva),
                handle=ntdll.image.base+BigInt(ntdll.image.exportEntry('__wine_unixlib_handle').rva),
                address=GATES+0x200n,token=0x50434e54444c4cn;
            this.memory.read(dispatcher,8,WRITE);this.memory.read(handle,8,WRITE);
            // Ordinary guest Win64 call -> private, checked SYSCALL boundary.
            // This is x64 data in Wasm memory, never native executable memory.
            this.memory.writeLoader(address,[0x4c,0x8b,0xd1,0xb8,0x10,0,0xff,0x7f,0x0f,5,0xc3]);
            this.memory.writeLoader(dispatcher,W.wordBytes(address));this.memory.writeLoader(handle,W.wordBytes(token));
            this.unixToken=token;this.unixAddress=address;this.unixChannel=new E.HostCallChannel(this.memory);this.unixCalls=[];this.droppedUnixCalls=0;this.unixBindings=[];
            this.debugOutput={calls:0,failedCalls:0,bytes:0,droppedChunks:0,chunks:[]};
        }
        enableMetal(transport) {
            if(this.busy || !this.unixChannel || this.metal || this.state!=='prepared')throw Error('Metal binding requires an idle Unix bridge');
            const record=this.modules.get('winemetal.dll');if(!record)throw Error('Original Winemetal module required');
            const M=typeof module==='object' && module.exports?require('./WindowsMetal.js'):globalThis.PCWindowsMetal;
            if(!M)throw Error('Metal services unavailable');
            this.metal=new M.MetalServices(this.memory,transport,{scheduler:()=>this.scheduler,
                windowQuery:handle=>this.windows?.query(handle)||null});this.metalToken=M.TOKEN;this.metalBase=record.image.base;
        }
        enableAtoms(namespace=null) {
            if(this.busy||this.state!=='prepared'||this.atoms||!this.nls)throw Error('Idle owned NLS process required for atoms');
            const A=typeof module==='object'&&module.exports?require('./WindowsAtoms.js'):globalThis.PCWindowsAtoms;
            if(!A)throw Error('NT atom services unavailable');this.ownsAtomNamespace=!namespace;
            return new A.AtomServices(this,namespace||new A.AtomNamespace(this.nls.case));
        }
        enableUser(options={}) {
            if(this.busy || !this.unixChannel || this.user || this.state!=='prepared')throw Error('USER binding requires an idle Unix bridge');
            const client=this.modules.get('user32.dll'),driver=this.modules.get('win32u.dll');
            if(!client || !driver)throw Error('Original USER32 and Win32u modules required');
            const U=typeof module==='object' && module.exports?require('./WindowsUser.js'):globalThis.PCWindowsUser;
            if(!U)throw Error('USER services unavailable');
            // The service owns its configured module identity; callers cannot
            // replace it through display options.
            if(Object.keys(options).some(k=>!['width','height','dpi'].includes(k)))throw Error('Invalid USER display options');
            this.user=new U.UserServices(this.memory,{...options,user32Base:client.image.base});
            this.userToken=U.TOKEN;this.userBase=driver.image.base;
        }
        enableDisplay(){
            const D=typeof module==='object'&&module.exports?require('./WindowsDisplay.js'):globalThis.PCWindowsDisplay;
            if(!D)throw Error('Owned display DC provider unavailable');
            return new D.DisplayServices(this);
        }
        enableWinsock(options={}) {
            if(this.busy||!this.unixChannel||this.winsock||this.state!=='prepared')throw Error('Winsock requires idle owned Unix bridge');
            const record=this.modules.get('ws2_32.dll');if(!record)throw Error('Original Winsock module required');
            const S=typeof module==='object'&&module.exports?require('./WindowsWinsock.js'):globalThis.PCWindowsWinsock;
            if(!S)throw Error('Owned Winsock resolver unavailable');
            this.winsock=new S.Resolver(this.memory,options);this.winsockToken=S.TOKEN;this.winsockBase=record.image.base;
        }
        enableCertificateBackend(){
            if(this.busy||!this.unixChannel||this.certificateBackend||this.state!=='prepared')throw Error('Certificate backend requires idle owned Unix bridge');
            const record=this.modules.get('crypt32.dll');if(!record)throw Error('Original crypt32 module required');
            const C=typeof module==='object'&&module.exports?require('./WindowsCertificateBackend.js'):globalThis.PCWindowsCertificateBackend;
            if(!C)throw Error('Owned certificate fallback unavailable');
            this.certificateBackend=new C.CertificateBackend(this.memory);this.certificateToken=C.TOKEN;this.certificateBase=record.image.base;
        }
        enableOpenGLBootstrap(){
            if(this.busy||!this.unixChannel||this.openGLBootstrap||this.state!=='prepared')throw Error('OpenGL lifecycle requires idle owned Unix bridge');
            const record=this.modules.get('opengl32.dll');if(!record)throw Error('Original OpenGL module required');
            const G=typeof module==='object'&&module.exports?require('./WindowsOpenGLBootstrap.js'):globalThis.PCWindowsOpenGLBootstrap;
            if(!G)throw Error('Owned OpenGL lifecycle unavailable');
            this.openGLBootstrap=new G.OpenGLBootstrap(this);this.openGLToken=G.TOKEN;this.openGLBase=record.image.base;
        }
        queryUnixModule(gate) {
            return this.unixChannel.local(()=>{
                const {args:a}=W.ntArguments(this.memory,6,gate);
                // Wine MemoryWineLoadUnixLib ignores ReturnLength. The only
                // allowed libraries are explicitly registered service modules.
                if(a[0]!==BigInt.asUintN(64,-1n))return W.NT.INVALID_HANDLE;
                if(a[4]!==8n)return W.NT.INFO_LENGTH;
                const token=this.metal && a[1]===this.metalBase?this.metalToken:
                    this.user && a[1]===this.userBase?this.userToken:
                    this.winsock && a[1]===this.winsockBase?this.winsockToken:
                    this.certificateBackend && a[1]===this.certificateBase?this.certificateToken:
                    this.openGLBootstrap && a[1]===this.openGLBase?this.openGLToken:null;
                if(token===null)return W.NT.NOT_SUPPORTED;
                try{this.memory.read(a[3],8,WRITE);}catch(_){return W.NT.ACCESS_VIOLATION;}
                this.memory.writeLoader(a[3],W.wordBytes(token));
                this.unixBindings.push({base:a[1].toString(16),token:token.toString(16)});return W.NT.SUCCESS;
            },{wineGate:gate});
        }
        unixCall(gate) {
            if(gate!==null || !this.unixChannel || this.memory.state().rip!==this.unixAddress+8n)throw Error('Invalid Unix call boundary');
            const s=this.memory.state();
            if((s.registers[4]&15n)!==8n)throw Error('Invalid Win64 Unix call stack');
            const frame=new DataView(this.memory.read(s.registers[4],40).buffer);this.memory.read(frame.getBigUint64(0,true),1,EXEC);
            if(this.metal && s.registers[10]===this.metalToken)return this.metal.call();
            if(this.winsock && s.registers[10]===this.winsockToken)return this.winsock.call();
            if(this.certificateBackend && s.registers[10]===this.certificateToken)return this.certificateBackend.call();
            if(this.openGLBootstrap && s.registers[10]===this.openGLToken)return this.openGLBootstrap.call();
            return this.unixChannel.local(state=>{
                const token=state.registers[10],op=Number(state.registers[2]&0xffffffffn),param=state.registers[8];
                if(token!==this.unixToken)throw Error('Unregistered Unix module token');
                if(op===2) {
                    // Original __wine_dbg_write returns an int byte count,
                    // not NTSTATUS. Its actual sink is this bounded diagnostic
                    // stream. Large writes can be short, as POSIX write allows.
                    const output=this.debugOutput;let bytes;
                    try {
                        const v=new DataView(this.memory.read(param,12,READ).buffer),
                            source=v.getBigUint64(0,true),length=Math.min(v.getUint32(8,true),4096);
                        bytes=length?this.memory.read(source,length,READ):new Uint8Array();
                    }catch(_){output.failedCalls++;return 0xffffffff;}
                    output.calls++;output.bytes+=bytes.length;
                    if(bytes.length){
                        if(output.chunks.length===8){output.chunks.shift();output.droppedChunks++;}
                        output.chunks.push(Array.from(bytes));
                    }
                    return bytes.length;
                }
                if(op!==10)throw Error('Unimplemented NTDLL Unix operation '+op);
                let status=W.NT.SUCCESS;
                try {
                    const bytes=this.memory.read(param,88,READ|WRITE),v=new DataView(bytes.buffer);
                    if(v.getUint32(0,true)!==88 || v.getUint32(4,true)!==1)status=W.NT.INVALID_PARAMETER;
                    // This execution backend has no native JIT alias mappings.
                    // The real query therefore returns an empty alias result.
                    else this.memory.writeLoader(param+16n,new Uint8Array(72));
                }catch(_){status=W.NT.ACCESS_VIOLATION;}
                if(this.unixCalls.length===128){this.unixCalls.shift();this.droppedUnixCalls++;}
                this.unixCalls.push({op,status});return status;
            });
        }
        debugOutputSnapshot() {
            const output=this.debugOutput;if(!output)return null;
            return {...output,chunks:output.chunks.map(bytes=>({bytes:[...bytes],text:new TextDecoder().decode(Uint8Array.from(bytes))})),
                maximumChunkBytes:4096,maximumChunks:8,retainedBytes:output.chunks.reduce((n,b)=>n+b.length,0)};
        }
        async procedure(address,args=[]) {
            if(this.busy || this.state==='closed' || !Array.isArray(args) || args.length>16 || args.some(a=>typeof a!=='bigint'))
                throw Error('One bounded guest procedure may execute at a time');
            this.busy=true;
            try {
            // Win64: return address, 32-byte shadow space, then arguments 5+.
            // Align the caller's RSP to 16 bytes before the simulated CALL.
            const frameBytes=align(32+Math.max(0,args.length-4)*8,16)+8,
                rsp=STACK+BigInt(STACK_BYTES-frameBytes), done=GATES+0xff0n, registers=Array(16).fill(0n),
                frame=new Uint8Array(frameBytes);
            frame.set(W.wordBytes(done));
            for(let i=4;i<args.length;i++)frame.set(W.wordBytes(args[i]),40+(i-4)*8);
            this.memory.writeLoader(rsp,frame);registers[4]=rsp;
            for(const [i,r] of [1,2,8,9].entries())registers[r]=args[i]||0n;
            this.memory.setState({rip:address,registers,gsBase:TEB});
            const runner=new W.RegionRunner(this.memory,{...this.procedureLimits,returnAddress:done,wineGate:GATES+0x100n,
                service:g=>this.service(g),traceDispatch:this.traceDispatch||null,
                beforeDispatch:rip=>{this.updateSharedTime();this.traceInstructionPointer?.(rip);}});
            // Module initialization repeatedly calls the same Wine heap,
            // string and loader routines. Reuse translated regions across
            // calls; RegionRunner still validates bytes and mapping rights.
            runner.cache=this.procedureCache;const result=await runner.run();
            if(this.memory.state().registers[4]!==rsp+8n)throw Error('Procedure returned with unbalanced Win64 stack');
            this.metrics.push({...result,value:String(result.value)});return result.value;
            } finally {this.busy=false;if(this.procedureCache.size>65536)this.procedureCache.clear();}
        }
        async callbacks(record,reason) {
            if(record.tls)for(const callback of record.tls.callbacks) {
                this.events.push({module:record.name,kind:'TLS',reason});await this.procedure(callback,[record.image.base,BigInt(reason),0n]);
            }
        }
        async dllMain(record,reason) {
            if(!record.image.isDLL || !record.image.entry)return 1n;
            this.events.push({module:record.name,kind:'DllMain',reason});
            return this.procedure(record.image.base+BigInt(record.image.entry),[record.image.base,BigInt(reason),1n]);
        }
        async initializeProcessHeap() {
            if(this.busy || !['prepared','initializing'].includes(this.state))throw Error('Heap initialization requires an idle prepared process');
            if(this.processHeap)return this.processHeap;
            const address=this.resolve('ntdll.dll','RtlCreateHeap'), heap=await this.procedure(address,[2n,0n,0n,0n,0n,0n]);
            if(!heap)throw Error('Wine process heap allocation failed');
            this.memory.writeLoader(ENV+0x30n,W.wordBytes(heap));this.processHeap=heap;return heap;
        }
        async initializeNls() {
            if(this.busy || !['prepared','initializing'].includes(this.state) || !this.nls)
                throw Error('NLS initialization requires idle prepared tables');
            if(this.nlsInitialized)return;
            const {ansi,oem,case:cases,info}=this.nlsAddresses;
            await this.procedure(this.resolve('ntdll.dll','RtlInitNlsTables'),[ansi,oem,cases,info]);
            await this.procedure(this.resolve('ntdll.dll','RtlResetRtlTranslations'),[info]);
            this.memory.writeLoader(ENV+0xa0n,[...W.wordBytes(ansi),...W.wordBytes(oem),...W.wordBytes(cases)]);
            this.nlsInitialized=true;
        }
        async detach() {
            for(const record of this.initialized.splice(0).reverse()) {
                await this.callbacks(record,0);await this.dllMain(record,0);
            }
        }
        async run() {
            if(this.busy)throw Error('Cannot start a process during a guest procedure');
            if(this.state==='new')this.prepare();if(this.state!=='prepared')throw Error('Process is not ready to start');
            const start=performance.now();this.state='initializing';
            try {
                if(this.nls)await this.initializeNls();
                if(this.initializeHeap)await this.initializeProcessHeap();
                for(const record of this.order) {
                    if(record.preinitialized)continue;
                    await this.callbacks(record,1);
                    if((await this.dllMain(record,1)&0xffffffffn)===0n)throw Error('DLL_PROCESS_ATTACH failed: '+record.name);
                    this.initialized.push(record);
                }
                this.state='running';const main=this.modules.get(this.main);
                let execution=null,value;
                if(this.threading) {
                    this.scheduler=new T.WindowsScheduler(this,this.schedulerOptions);
                    execution=await this.scheduler.run(main.image.base+BigInt(main.image.entry),[ENV]);value=execution.value;
                } else value=await this.procedure(main.image.base+BigInt(main.image.entry),[ENV]);
                await this.detach();this.state='exited';
                return {exited:true,exitCode:value&0xffffffffn,elapsedMs:performance.now()-start,
                    initializationOrder:this.order.map(r=>r.name),events:this.events.slice(),procedures:this.metrics.slice(),
                    modules:[...this.modules.values()].map(r=>({name:r.name,base:r.image.base.toString(16),preferredBase:r.image.preferredBase.toString(16),
                        relocated:r.image.base!==r.image.preferredBase,preinitialized:r.preinitialized})),
                    execution,nlsInitialized:this.nlsInitialized,wineLoaderInitialization:false,graphicsIntegrated:false,gtaVTested:false};
            } catch(error) {
                this.state='failed';try{await this.detach();}catch(cleanup){error.cleanupError=String(cleanup);}throw error;
            }
        }
        discardPreparedSources() {
            // The immutable input copies are needed for import preparation
            // and the original NTDLL hash check. Once that one-use loader is
            // ready, execution reads the separately owned relocated images
            // and guest mappings. Dynamic loading remains unsupported.
            if(this.busy || this.state!=='prepared' || this.wineLoader?.state!=='ready')
                throw Error('Original loader must be ready before releasing source copies');
            const released=this.sourceBytes;
            for(const bytes of this.sources.values())W.releaseOwnedImageBytes(bytes);
            this.sources.clear();this.sourceBytes=0;return released;
        }
        discardMappedImageSources() {
            if(this.busy||this.state!=='prepared'||this.wineLoader?.state!=='ready')
                throw Error('Original loader must be ready before releasing mapped image sources');
            let removedBytes=0,detachedBytes=0;
            for(const {image} of this.modules.values()) {
                const retired=image.retireMappedSource(this.memory);
                removedBytes+=retired.removedBytes;detachedBytes+=retired.detachedBytes;
            }
            return {removedBytes,detachedBytes};
        }
        async initializeHeapEnvironment() {
            if(this.busy||this.state!=='prepared'||this.environmentHeapBase||!this.processHeap)
                throw Error('One idle original process heap required for environment initialization');
            const parameters=new DataView(this.memory.read(ENV+0x20n,8,READ).buffer).getBigUint64(0,true),
                old=new DataView(this.memory.read(parameters+0x80n,8,READ).buffer).getBigUint64(0,true),
                size=new DataView(this.memory.read(parameters+0x3f0n,8,READ).buffer).getBigUint64(0,true);
            if(size<4n||size>65536n||size%2n)throw Error('Invalid owned original environment size');
            const bytes=this.memory.read(old,Number(size),READ);
            if(bytes.slice(-4).some(b=>b))throw Error('Original environment must have a complete double terminator');
            this.memory.read(parameters+0x80n,8,WRITE);this.memory.read(parameters+0x3f0n,8,WRITE);
            const heap=new DataView(this.memory.read(ENV+0x30n,8,READ).buffer).getBigUint64(0,true),
                allocated=await this.procedure(this.resolve('ntdll.dll','RtlAllocateHeap'),[heap,0n,size]);
            if(!allocated)throw Error('Original Wine heap environment allocation failed');
            this.memory.read(allocated,Number(size),WRITE);this.memory.writeLoader(allocated,bytes);
            this.memory.writeLoader(parameters+0x80n,W.wordBytes(allocated));this.environmentHeapBase=allocated;
            // The bootstrap source belongs to its existing mapping/VM owner;
            // process teardown retires it. Never HeapFree a static or VM block.
            return {bytes:Number(size),source:old,heap:allocated};
        }
        memoryInventory() {
            // Count distinct buffers/compiled regions, not cache aliases. The
            // categories overlap and must not be added to estimate resident RAM.
            const sources=[...this.sources.values()],images=[...this.modules.values()].map(r=>r.image.bytes),
                buffers=new Set([...sources,...images].map(b=>b.buffer)),
                caches=new Set([this.procedureCache,this.scheduler?.cache].filter(Boolean)),
                regions=new Set([...caches].flatMap(cache=>[...cache.values()])),usage=this.memory.usage();
            return {processId:String(this.processId),main:this.main,state:this.state,backingId:this.memory.backingId??null,
                ...usage,reservedVirtualBytes:this.vm.reservedBytes,reservations:this.vm.reservations.length,
                sourceBytes:sources.reduce((n,b)=>n+b.byteLength,0),imageBytes:images.reduce((n,b)=>n+b.byteLength,0),
                uniqueImageSourceBuffers:buffers.size,uniqueImageSourceBufferBytes:[...buffers].reduce((n,b)=>n+b.byteLength,0),
                cacheAliasEntries:[...caches].reduce((n,cache)=>n+cache.size,0),uniqueCachedRegions:regions.size,
                cachedWasmBytecodeBytes:[...regions].reduce((n,r)=>n+(r.wasmBytes||0),0),
                translationCaches:[...caches].map(cache=>cache.statistics?.()||{bounded:false}),
                retiredProcedureRegions:this.retiredProcedureRegions||0,
                retiredProcedureBytecodeBytes:this.retiredProcedureBytecodeBytes||0,
                nativeCompiledCodeBytes:null,processFootprintBytes:null};
        }
        close() {
            if(this.busy || !['new','prepared','exited','failed'].includes(this.state))throw Error('Cannot close an executing process');
            if(this.atoms){this.atoms.close();if(this.ownsAtomNamespace)this.atoms.namespace.close();}
            if(this.display)this.display.close();
            if(this.sections)this.sections.close();
            if(this.processInfo)this.processInfo.close();
            this.memory.assertMutable();while(this.memory.mappings.length)this.memory.unmap(this.memory.mappings[0].base);
            if(this.scheduler)this.scheduler.close();
            if(this.user)this.user.close();
            if(this.metal)this.metal.close();
            if(this.certificateBackend)this.certificateBackend.close();
            if(this.openGLBootstrap)this.openGLBootstrap.close();
            this.wineLoader?.close();
            this.procedureCache.clear();
            this.startup.handles.clear();this.startup.keys.clear();this.startup.nlsSections=[];
            this.vm.reservations.splice(0);this.vm.reservedBytes=0;
            for(const bytes of this.sources.values())W.releaseOwnedImageBytes(bytes);
            for(const record of this.modules.values())W.releaseOwnedImageBytes(record.image.bytes);
            if(this.debugOutput)this.debugOutput.chunks=[];
            this.continuations.recent=[];
            this.sources.clear();this.modules.clear();this.order=[];this.initialized=[];this.sourceBytes=0;this.state='closed';
            // Unmapping alone cannot shrink a Wasm memory. Drop the retired
            // backing so an exited launcher cannot retain hundreds of MiB.
            this.memory.releaseBacking();
        }
    }
    const api={WindowsProcess};if(typeof module!=='undefined' && module.exports)module.exports=api;
    root.PCWindowsProcess=api;
})(globalThis);
