/* Bounded PE/import/NT-clock integration for the WebKit execution backend.
 * Runs original PE code and Wine NTDLL export stubs. This is a component
 * runtime, not the full Windows loader, scheduler, or graphics integration.
 */
(function (root) {
    'use strict';
    const E = typeof module !== 'undefined' && module.exports ? require('./X64Wasm.js') : root.PCX64Wasm;
    const {READ, WRITE, EXEC, STATUS} = E;
    const MAX_IMAGE = 16 * 1024 * 1024, PAGE = 4096;
    const round = n => Math.ceil(n / PAGE) * PAGE;
    // Default admission remains 16 MiB. A trusted coordinator may opt into
    // larger owned images without changing the process's separate VM budget.
    function imageByteLimit(value = MAX_IMAGE) {
        if (!Number.isSafeInteger(value) || value < PAGE || value > 256 * 1024 * 1024 || value % PAGE)
            throw Error('Invalid explicit image byte budget');
        return value;
    }
    function copyImageBytes(input, maximumImageBytes = MAX_IMAGE) {
        const limit = imageByteLimit(maximumImageBytes);
        if (!(input instanceof Uint8Array) && !Array.isArray(input))
            throw Error('Bounded image byte array required');
        const length = input.length;
        if (!Number.isSafeInteger(length) || length < 256 || length > limit)
            throw Error('Invalid bounded DOS image');
        // Fixed-capacity copy ignores custom iterators. No oversized source
        // can allocate an unbounded copy before its length is checked.
        const bytes = new Uint8Array(length); bytes.set(input); return bytes;
    }
    // Only complete, exclusively owned source copies may be released here.
    // Detachment makes their backing immediately disposable instead of
    // waiting for GC while a large guest allocation touches new RAM.
    function releaseOwnedImageBytes(bytes) {
        if(!(bytes instanceof Uint8Array) || bytes.byteOffset!==0 || bytes.byteLength!==bytes.buffer.byteLength)
            throw Error('One complete owned image buffer required');
        const length=bytes.byteLength,transfer=ArrayBuffer.prototype.transfer;
        if(!length || typeof transfer!=='function')return 0;
        try{Reflect.apply(transfer,bytes.buffer,[0]);}catch(_){return 0;}
        return bytes.byteLength===0?length:0;
    }
    const wordBytes = value => Uint8Array.from({length: 8}, (_, i) => Number(value >> BigInt(8 * i) & 255n));
    const moduleName = name => {
        if(typeof name!=='string' || !/^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,119}\.(dll|exe|drv|asi)$/i.test(name))
            throw Error('Invalid module name');
        return name.toLowerCase();
    };
    const apiSetPrefix = name => /^(api|ext)-/i.test(name);
    // The version-6 namespace is data from the original Wine distribution.
    // Validate the same offset/hash/string invariants as the native backend
    // before either JS or Wine can read it. No fabricated contract aliases.
    class APISetNamespace {
        constructor(input) {
            const limit=1048576;
            if(!(input instanceof Uint8Array) || input.length<28 || input.length>limit)
                throw Error('Invalid API-set resource');
            const bytes=Uint8Array.from(input),v=new DataView(bytes.buffer),u32=at=>v.getUint32(at,true),
                size=u32(4),count=u32(12),entries=u32(16),hashes=u32(20),factor=u32(24);
            const span=(offset,length,alignment)=>offset>=28 && offset%alignment===0 && offset<=size && length<=size-offset;
            if(u32(0)!==6 || size<28 || size>bytes.length || !count || count>32768 || !factor ||
                !span(entries,count*24,4) || !span(hashes,count*8,4))throw Error('Invalid API-set namespace');
            const wide=(offset,length,empty)=> {
                if(!length) {
                    if(empty && (!offset || span(offset,0,2)))return '';
                    throw Error('Invalid empty API-set string');
                }
                if(length>65534 || length%2 || !span(offset,length,2))throw Error('Invalid API-set string span');
                let text='';
                for(let i=0;i<length;i+=2) {
                    const ch=v.getUint16(offset+i,true);
                    if(!ch)throw Error('Embedded API-set NUL');
                    text+=String.fromCharCode(ch);
                    if(ch>=0xd800 && ch<=0xdbff) {
                        if(i+2>=length)throw Error('Truncated API-set surrogate');
                        const low=v.getUint16(offset+(i+=2),true);
                        if(low<0xdc00 || low>0xdfff)throw Error('Invalid API-set surrogate');
                        text+=String.fromCharCode(low);
                    } else if(ch>=0xdc00 && ch<=0xdfff)throw Error('Unpaired API-set surrogate');
                }
                return text;
            };
            const rows=[],seen=new Set();let previous=0,totalValues=0,totalText=0;
            for(let i=0;i<count;i++) {
                const at=hashes+i*8,hash=u32(at),index=u32(at+4);
                if((i && hash<previous) || index>=count || seen.has(index))throw Error('Invalid API-set hash index');
                previous=hash;seen.add(index);
                const e=entries+index*24,length=u32(e+8),hashed=u32(e+12),values=u32(e+16),valueCount=u32(e+20),
                    name=wide(u32(e+4),length,false);
                totalText+=length;totalValues+=valueCount;
                if(totalText>4*limit || totalValues>Math.floor(limit/20) || !hashed || hashed%2 || hashed>length ||
                    !span(values,valueCount*20,4))throw Error('API-set entry budget/layout');
                const prefix=name.split('.')[0],lastDash=prefix.lastIndexOf('-');
                if(lastDash*2!==hashed)throw Error('Invalid API-set hashed length');
                let expected=0;
                for(let j=0;j<hashed/2;j++) {
                    let ch=name.charCodeAt(j);if(ch>=65 && ch<=90)ch+=32;
                    expected=(Math.imul(expected,factor)+ch)>>>0;
                }
                if(expected!==hash)throw Error('API-set hash does not match contract');
                const targets=[];
                for(let j=0;j<valueCount;j++) {
                    const a=values+j*20,aliasBytes=u32(a+8),targetBytes=u32(a+16);
                    totalText+=aliasBytes+targetBytes;if(totalText>4*limit)throw Error('API-set text budget');
                    targets.push(Object.freeze({alias:wide(u32(a+4),aliasBytes,true),
                        target:wide(u32(a+12),targetBytes,true),targetOffset:u32(a+12)}));
                }
                rows.push(Object.freeze({hash,name,hashed,targets:Object.freeze(targets)}));
            }
            this.bytes=bytes.slice(0,size);this.rows=Object.freeze(rows);this.factor=factor;
        }
        entry(name) {
            if(typeof name!=='string' || name.length>256 || !apiSetPrefix(name))return null;
            const prefix=name.split('.')[0],length=prefix.lastIndexOf('-');let hash=0;
            for(let i=0;i<length;i++) {
                let ch=name.charCodeAt(i);if(ch>=65 && ch<=90)ch+=32;
                hash=(Math.imul(hash,this.factor)+ch)>>>0;
            }
            // Match the pinned Wine loader's binary search and version-prefix
            // comparison, including its treatment of the final version digit.
            let min=0,max=this.rows.length-1;
            while(min<=max) {
                const pos=(min+max)>>>1,row=this.rows[pos];
                if(row.hash<hash)min=pos+1;else if(row.hash>hash)max=pos-1;
                else return row.hashed===length*2 && row.name.slice(0,length).toLowerCase()===name.slice(0,length).toLowerCase()?row:null;
            }
            return null;
        }
        resolve(name,host=null) {
            const row=this.entry(name);if(!row)return undefined;
            if(!row.targets.length)return null;
            const target=(host===null?null:row.targets.slice(1).find(t=>t.alias.toLowerCase()===host.toLowerCase()))||row.targets[0];
            return target.targetOffset && target.target?target.target:null;
        }
    }
    class PortableImage {
        constructor(input, {maximumImageBytes = MAX_IMAGE, roundImageExtent = false} = {}) {
            this.maximumImageBytes = imageByteLimit(maximumImageBytes);
            if(typeof roundImageExtent!=='boolean')throw Error('Invalid image extent compatibility mode');
            this.roundImageExtent=roundImageExtent;
            this.bytes = copyImageBytes(input, this.maximumImageBytes); this.view = new DataView(this.bytes.buffer);
            this.sourceLength=this.bytes.length;this.sourceRetired=false;
            if (this.u16(0) !== 0x5a4d)
                throw Error('Invalid bounded DOS image');
            const nt = this.u32(60), o = nt + 24;
            if (this.u32(nt) !== 0x4550 || this.u16(nt + 4) !== 0x8664 || this.u16(nt + 20) < 240 || this.u16(o) !== 0x20b)
                throw Error('AMD64 PE32+ required');
            const count = this.u16(nt + 6), sectionTable = o + this.u16(nt + 20);
            this.characteristics=this.u16(nt+22); this.isDLL=!!(this.characteristics&0x2000);
            this.base = this.u64(o + 24); this.size = this.u32(o + 56); this.headerSize = this.u32(o + 60);
            this.entry = this.u32(o + 16);
            this.preferredBase=this.base;
            // Wine rounds the VM extent while preserving the declared header
            // value in its original LDR record. No input bytes are rewritten.
            this.mappedSize=roundImageExtent?round(this.size):this.size;
            if (!count || count > 32 || !this.size || this.size > this.maximumImageBytes || (roundImageExtent && this.mappedSize > this.maximumImageBytes) || (!roundImageExtent && this.size % PAGE) ||
                this.headerSize < sectionTable + count * 40 || this.headerSize > this.bytes.length ||
                round(this.headerSize) > this.mappedSize || this.u32(o + 32) !== PAGE || this.u32(o + 108) < 16 ||
                this.base + BigInt(this.mappedSize) > (1n << 64n)) throw Error('Unsupported PE layout');
            this.directories = Array.from({length: 16}, (_, i) => ({rva: this.u32(o + 112 + i * 8), size: this.u32(o + 116 + i * 8)}));
            this.sections = [];
            for (let i = 0; i < count; ++i) {
                const s = sectionTable + i * 40, virtualSize = this.u32(s + 8), rva = this.u32(s + 12),
                    rawSize = this.u32(s + 16), raw = this.u32(s + 20), flags = this.u32(s + 36), size = round(Math.max(virtualSize, rawSize));
                if (!size) continue;
                if (rva % PAGE || rva < round(this.headerSize) || rva + size > this.mappedSize ||
                    raw + rawSize > this.bytes.length || this.sections.some(v => rva < v.rva + v.size && rva + size > v.rva))
                    throw Error('Overlapping or truncated PE section');
                const permissions = (flags & 0x40000000 ? READ : 0) | (flags & 0x80000000 ? WRITE : 0) | (flags & 0x20000000 ? EXEC : 0);
                this.sections.push({rva, size, raw, rawSize, permissions});
            }
            if (this.entry && !this.sections.some(s => (s.permissions & EXEC) && this.entry >= s.rva && this.entry < s.rva + s.size))
                throw Error('Entry point outside executable section');
        }
        u16(at) { return this.view.getUint16(at, true); }
        u32(at) { return this.view.getUint32(at, true); }
        u64(at) { return this.view.getBigUint64(at, true); }
        raw(rva, size) {
            if (!Number.isInteger(rva) || !Number.isInteger(size) || rva < 0 || size < 0) throw Error('Invalid RVA');
            if (rva + size <= this.headerSize) return rva;
            if(this.sourceRetired)throw Error('Mapped image source has retired');
            const section = this.sections.find(s => rva >= s.rva && rva + size <= s.rva + s.rawSize);
            if (!section) throw Error('RVA outside initialized image');
            return section.raw + rva - section.rva;
        }
        string(rva) {
            let text = '';
            for (let i = 0; i < 256; ++i) {
                const b = this.bytes[this.raw(rva + i, 1)]; if (!b) return text;
                if (b < 32 || b > 126) throw Error('Unsupported PE symbol'); text += String.fromCharCode(b);
            }
            throw Error('Unterminated PE symbol');
        }
        exportEntry(name) {
            if(this.sourceRetired) {
                if(this.retiredExportError)throw Error(this.retiredExportError);
                const table=this.exportTable,ordinal=Number.isInteger(name)?name-table.ordinalBase:(table.symbols.get(name)??-1);
                if(ordinal<0||ordinal>=table.functions)throw Error('Export not found or invalid ordinal: '+name);
                const entry=table.entries[ordinal];
                if(entry.empty)throw Error('Empty export: '+name);
                if(entry.error)throw Error(entry.error);
                return {rva:entry.rva,forward:entry.forward};
            }
            if(!this.exportTable) {
                const directory=this.directories[0];if(!directory.rva || directory.size<40)throw Error('Invalid export directory');
                const at=this.raw(directory.rva,40), count=this.u32(at+24), functions=this.u32(at+20);
                if(count>65536 || functions>65536)throw Error('Export budget exceeded');
                const names=this.u32(at+32),ordinals=this.u32(at+36),symbols=new Map();
                for(let i=0;i<count;i++) {
                    const key=this.string(this.u32(this.raw(names+4*i,4))),ordinal=this.u16(this.raw(ordinals+2*i,2));
                    if(ordinal>=functions || symbols.has(key))throw Error('Invalid/duplicate named export');symbols.set(key,ordinal);
                }
                this.exportTable={directory,functions,symbols,ordinalBase:this.u32(at+16),addresses:this.u32(at+28)};
            }
            const {directory,functions,symbols,ordinalBase,addresses}=this.exportTable;
            const ordinal=Number.isInteger(name)?name-ordinalBase:(symbols.get(name)??-1);
            if(ordinal<0 || ordinal>=functions)throw Error('Export not found or invalid ordinal: '+name);
            const rva=this.u32(this.raw(addresses+4*ordinal,4));
            if(!rva)throw Error('Empty export: '+name);
            if(rva>=directory.rva && rva<directory.rva+directory.size) {
                const forward=this.string(rva);
                if(rva+forward.length+1>directory.rva+directory.size)throw Error('Forwarder exceeds export directory');
                return {forward,rva};
            }
            if(!this.sections.some(s=>rva>=s.rva && rva<s.rva+s.size))throw Error('Export outside mapped section');
            return {rva,forward:null};
        }
        export(name) {
            const target=this.exportEntry(name);
            if(target.forward || !this.sections.some(s=>(s.permissions&EXEC) && target.rva>=s.rva && target.rva<s.rva+s.size))
                throw Error('Forwarded or non-executable export unsupported');
            return this.base+BigInt(target.rva);
        }
        relocated(address) {
            if(this.sourceRetired)throw Error('Mapped image source has retired');
            const base=BigInt(address), copy=new PortableImage(this.bytes,{maximumImageBytes:this.maximumImageBytes,roundImageExtent:this.roundImageExtent}), delta=base-this.base;
            if(base<65536n || (base&65535n) || base+BigInt(this.mappedSize)>(1n<<64n))throw Error('Invalid image load address');
            copy.base=base;copy.preferredBase=this.preferredBase;copy.relocationCount=0;
            if(!delta)return copy;
            const dir=this.directories[5], patches=[], seen=new Set();
            if((this.characteristics&1) || !dir.rva || dir.size<8)throw Error('Image cannot relocate');
            for(let offset=0;offset<dir.size;) {
                if(dir.size-offset<8)throw Error('Truncated relocation block');
                const at=this.raw(dir.rva+offset,8), page=this.u32(at), size=this.u32(at+4);
                if(size<8 || size%2 || size>dir.size-offset || page%4096)throw Error('Invalid relocation block');
                for(let i=8;i<size;i+=2) {
                    const entry=this.u16(this.raw(dir.rva+offset+i,2)), type=entry>>>12, rva=page+(entry&4095);
                    if(!type)continue;
                    if(type!==10 || seen.has(rva) || patches.length>=65536)throw Error('Unsupported or duplicate relocation');
                    const target=this.raw(rva,8), value=this.u64(target)+delta;
                    if(value<0n || value>=(1n<<64n))throw Error('Relocation overflow');
                    seen.add(rva);patches.push({target,value});
                }
                offset+=size;
            }
            const ordered=patches.slice().sort((a,b)=>a.target-b.target);
            for(let i=1;i<ordered.length;i++)if(ordered[i].target<ordered[i-1].target+8)throw Error('Overlapping relocations');
            for(const {target,value} of patches)copy.view.setBigUint64(target,value,true);
            copy.base=base;copy.preferredBase=this.preferredBase;copy.relocationCount=patches.length;return copy;
        }
        imports() {
            if(this.sourceRetired)throw Error('Mapped image source has retired');
            const directory = this.directories[1], result = [];
            if (!directory.rva) return result;
            for (let i = 0; i < 128; ++i) {
                if ((i + 1) * 20 > directory.size) throw Error('Unterminated import directory');
                const at = this.raw(directory.rva + i * 20, 20);
                if (![0, 4, 8, 12, 16].some(offset => this.u32(at + offset))) return result;
                const library = this.string(this.u32(at + 12)).toLowerCase(), first = this.u32(at + 16), lookup = this.u32(at) || first;
                moduleName(library);if (!first) throw Error('Unsupported import library');
                for (let j = 0; j < 1024; ++j) {
                    const thunk = this.u64(this.raw(lookup + 8 * j, 8)); if (!thunk) break;
                    if (j === 1023) throw Error('Import thunk budget exceeded');
                    let symbol;
                    if(thunk&(1n<<63n)) {
                        if(thunk&0x7fffffffffff0000n)throw Error('Invalid ordinal import');symbol=Number(thunk&65535n);
                    } else {
                        if(thunk>=BigInt(this.size))throw Error('Oversized import');symbol=this.string(Number(thunk)+2);
                    }
                    const iat = first + 8 * j;
                    if (!this.sections.some(s => iat >= s.rva && iat + 8 <= s.rva + s.size)) throw Error('Invalid import destination');
                    result.push({library, symbol, iat});
                }
            }
            throw Error('Import budget exceeded');
        }
        // Preserve original delayed-import thunks only after validating their
        // descriptor and pointer tables. This does not resolve the imports;
        // calling an unimplemented delay helper still fails explicitly.
        delayImports() {
            if(this.sourceRetired)throw Error('Mapped image source has retired');
            const directory=this.directories[13],result=[];
            if(!directory.rva)return result;
            const writable=(rva,size)=>this.sections.some(s=>(s.permissions&WRITE) && rva>=s.rva && rva+size<=s.rva+s.size);
            for(let i=0;i<128;i++) {
                if((i+1)*32>directory.size)throw Error('Unterminated delay-import directory');
                const at=this.raw(directory.rva+i*32,32),d=Array.from({length:8},(_,j)=>this.u32(at+j*4));
                if(d.every(x=>!x))return result;
                if(d[0]!==1 || !d[1] || !d[2] || !d[3] || !d[4])throw Error('Unsupported delay-import descriptor');
                const library=this.string(d[1]).toLowerCase();
                moduleName(library);if(!writable(d[2],8))throw Error('Invalid delay-import module slot');
                // The helper writes the HMODULE after loading. Its storage
                // may be zero-initialized virtual data with no file bytes
                // (for example Bink's .data tail). Only name/thunk tables
                // require initialized file storage; the slot requires a
                // complete writable mapped range, checked above.
                let count=0;
                for(;count<1024;count++) {
                    const value=this.u64(this.raw(d[4]+8*count,8));
                    this.raw(d[3]+8*count,8);
                    if(!writable(d[3]+8*count,8))throw Error('Invalid delay-import destination');
                    if(!value)break;
                    if(value&(1n<<63n)) {
                        if(value&0x7fffffffffff0000n)throw Error('Invalid delayed ordinal');
                    } else {
                        if(value>=BigInt(this.size))throw Error('Oversized delayed import');
                        this.raw(Number(value),2);this.string(Number(value)+2);
                    }
                }
                if(count===1024)throw Error('Delay-import thunk budget exceeded');
                for(const optional of [d[5],d[6]])if(optional)this.raw(optional,(count+1)*8);
                result.push({library,moduleSlot:d[2],iat:d[3],lookup:d[4],count});
            }
            throw Error('Delay-import descriptor budget exceeded');
        }
        mappingRanges(copyBytes=true) {
            if(this.sourceRetired)throw Error('Mapped image source has retired');
            if(typeof copyBytes!=='boolean')throw Error('Explicit image mapping ownership required');
            // mapMany synchronously stages its own private input copies before
            // growing or publishing memory. Borrowing this already-owned PE
            // here avoids another full executable-sized staging allocation.
            const bytes=(start,end)=>copyBytes?this.bytes.slice(start,end):this.bytes.subarray(start,end);
            return [{address: this.base, size: round(this.headerSize), permissions: READ, bytes: bytes(0, this.headerSize), owner: this},
                ...this.sections.map(s => ({address: this.base + BigInt(s.rva), size: s.size, permissions: s.permissions,
                    bytes: bytes(s.raw, s.raw + s.rawSize), owner: this}))];
        }
        map(memory) {
            memory.mapMany(this.mappingRanges(false));
        }
        bind(memory, resolve) {
            for (const binding of this.imports()) memory.writeLoader(this.base + BigInt(binding.iat), wordBytes(resolve(binding.library, binding.symbol)));
        }
        retireMappedSource(memory) {
            // Only the process coordinator may call this after import/TLS
            // preparation and original-loader registration. Guest image pages
            // remain authoritative; host lookup keeps headers and exact export
            // metadata, not another complete executable-sized byte buffer.
            if(this.sourceRetired)return {removedBytes:0,detachedBytes:0};
            memory.assertMutable();
            for(const range of this.mappingRanges(false)) {
                const mapping=memory.mappings.find(m=>m.owner===this&&m.base===range.address&&m.size===range.size);
                if(!mapping)throw Error('Complete owned mapped image required before source retirement');
            }
            let table,error=null;
            try {
                // Initialize the same validated named-export table as lookup.
                try{this.exportEntry(-1);}catch(e){if(!this.exportTable)throw e;}
                table=this.exportTable;
                const entries=[];
                for(let i=0;i<table.functions;i++) {
                    // Invalid unused ordinals stay invalid without making
                    // eager retirement stricter than a later normal lookup.
                    try {
                        const rva=this.u32(this.raw(table.addresses+4*i,4));
                        entries.push(rva?this.exportEntry(table.ordinalBase+i):{empty:true});
                    }
                    catch(e){entries.push({error:String(e.message)});}
                }
                table={functions:table.functions,symbols:table.symbols,ordinalBase:table.ordinalBase,entries};
            }catch(e){error=String(e.message);table=null;}
            const old=this.bytes,headers=old.slice(0,this.headerSize);
            this.bytes=headers;this.view=new DataView(headers.buffer);this.exportTable=table;
            this.retiredExportError=error;this.sourceRetired=true;
            return {removedBytes:old.length-headers.length,detachedBytes:releaseOwnedImageBytes(old)};
        }
    }

    // Translation is an expendable cache, not guest state. Bound distinct
    // modules, bytecode and aliases; evict every alias of an owned region.
    // Clock replacement avoids reordering maps on every hot guest branch.
    class TranslationCache extends Map {
        constructor({maximumRegions=2048,maximumBytecodeBytes=8*1024*1024,maximumAliases=65536}={}) {
            super();
            if(!Number.isInteger(maximumRegions)||maximumRegions<1||maximumRegions>65536||
                !Number.isInteger(maximumBytecodeBytes)||maximumBytecodeBytes<1||maximumBytecodeBytes>256*1024*1024||
                !Number.isInteger(maximumAliases)||maximumAliases<1||maximumAliases>1048576)throw Error('Invalid translation cache budget');
            this.maximumRegions=maximumRegions;this.maximumBytecodeBytes=maximumBytecodeBytes;this.maximumAliases=maximumAliases;
            this.regions=new Map();this.bytecodeBytes=0;this.evictedRegions=0;this.oversizedAliases=0;this.retirementEpoch=0;
        }
        get(key){const region=super.get(key);if(region){const row=this.regions.get(region);if(row)row.referenced=true;}return region;}
        hasRegion(region){return this.regions.has(region);}
        delete(key){const region=super.get(key);if(!super.delete(key))return false;
            const row=this.regions.get(region);row.aliases.delete(key);
            if(!row.aliases.size){this.regions.delete(region);this.bytecodeBytes-=row.bytes;this.retirementEpoch++;}return true;
        }
        clear(){if(this.regions.size)this.retirementEpoch++;super.clear();this.regions.clear();this.bytecodeBytes=0;}
        set(key,region){
            const bytes=region?.wasmBytes;
            if(!Number.isSafeInteger(bytes)||bytes<1)throw Error('Compiled translation bytecode size required');
            if(super.has(key)&&super.get(key)!==region)this.delete(key);
            if(bytes>this.maximumBytecodeBytes){this.oversizedAliases++;return this;}
            let row=this.regions.get(region);
            if(!row){row={bytes,aliases:new Set(),referenced:true};this.regions.set(region,row);this.bytecodeBytes+=bytes;}
            row.aliases.add(key);row.referenced=true;super.set(key,region);
            while(this.regions.size>this.maximumRegions||this.bytecodeBytes>this.maximumBytecodeBytes||this.size>this.maximumAliases){
                const [old,owned]=this.regions.entries().next().value;
                if(owned.referenced){owned.referenced=false;this.regions.delete(old);this.regions.set(old,owned);continue;}
                for(const alias of owned.aliases)super.delete(alias);
                this.regions.delete(old);this.bytecodeBytes-=owned.bytes;this.evictedRegions++;this.retirementEpoch++;
            }return this;
        }
        statistics(){return {bounded:true,maximumRegions:this.maximumRegions,maximumBytecodeBytes:this.maximumBytecodeBytes,
            maximumAliases:this.maximumAliases,retainedRegions:this.regions.size,wasmBytecodeBytes:this.bytecodeBytes,
            aliasEntries:this.size,evictedRegions:this.evictedRegions,oversizedAliases:this.oversizedAliases};}
    }
    class RegionRunner {
        constructor(memory, {returnAddress, wineGate = null, service, budget = 100000, timeoutMs = 5000, traceDispatch = null,beforeDispatch=null,linkHotRegions=false} = {}) {
            if (!(memory instanceof E.GuestMemory) || !Number.isInteger(budget) || budget <= 0 || budget > 10000000 ||
                !Number.isInteger(timeoutMs) || timeoutMs <= 0 || timeoutMs > 60000 ||
                traceDispatch!==null&&typeof traceDispatch!=='function'||beforeDispatch!==null&&typeof beforeDispatch!=='function'||typeof linkHotRegions!=='boolean') throw Error('Invalid execution limits');
            this.memory = memory; this.returnAddress = returnAddress; this.wineGate = wineGate;
            this.service = service; this.budget = budget; this.timeoutMs = timeoutMs; this.cache = new TranslationCache(); this.compilations = 0;this.mappingReuses=0;
            this.traceDispatch=traceDispatch;
            this.beforeDispatch=beforeDispatch;
            this.linkHotRegions=linkHotRegions;this.hotEntries=new Map();this.recentRegions=new Map();this.linkedGraphs=0;this.linkedGraphShapes=[];this.linkedShapes=new Set();this.liveLinkedGraphs=new Map();this.retiredLinkedGraphs=0;
        }
        retireEvictedMetadata(){
            if(!(this.cache instanceof TranslationCache)||this.cacheEpoch===this.cache.retirementEpoch)return;
            this.cacheEpoch=this.cache.retirementEpoch;
            for(const region of this.recentRegions.keys())if(!this.cache.hasRegion(region))this.recentRegions.delete(region);
            for(const [shape,graph] of this.liveLinkedGraphs)if(!this.cache.hasRegion(graph)){
                const index=[...this.liveLinkedGraphs.keys()].indexOf(shape);
                this.liveLinkedGraphs.delete(shape);this.linkedShapes.delete(shape);
                this.linkedGraphShapes.splice(index,1);this.retiredLinkedGraphs++;
            }
        }
        instructionBytes(rip) {
            // Copy each contiguous executable span once. Looking up all 96
            // bytes separately repeats the same mapping search on cold code.
            // Stop at the exact first hole, permission boundary or VA wrap.
            const bytes=[],limit=1n<<64n,view=new Uint8Array(this.memory.memory.buffer);
            while(bytes.length<96) {
                const address=rip+BigInt(bytes.length);if(address>=limit)break;
                const mapping=this.memory.mappingAt(address);
                if(!mapping || !(mapping.permissions&EXEC))break;
                const offset=Number(address-mapping.base),count=Math.min(96-bytes.length,mapping.size-offset,Number(limit-address));
                bytes.push(...view.subarray(mapping.linear+offset,mapping.linear+offset+count));
            }
            return bytes;
        }
        // One bounded scheduling quantum. Blocking NT calls retain the exact
        // unexecuted syscall/gate context until the coordinator resumes them.
        async step(quantum=2000) {
            if(!Number.isInteger(quantum) || quantum<1 || quantum>2000)throw Error('Invalid CPU quantum');
            const rip=this.memory.view.getBigUint64(E.ABI.rip,true);
            if(this.beforeDispatch)this.beforeDispatch(rip);
            if(this.traceDispatch)this.traceDispatch(this.memory.state());
            if(rip===this.returnAddress)return {reason:'returned',value:this.memory.view.getBigUint64(0,true),retired:0};
            const host=async gate=> {
                if(!this.service)throw Error('No NT service');
                const action=await this.service(gate);
                if(action && action.schedulerAction)return {reason:action.schedulerAction,retired:0,hostCalls:1,...action};
                return {reason:'dispatch',retired:gate===null?1:0,hostCalls:1};
            };
            if(this.wineGate!==null && rip===this.wineGate)return host(this.wineGate);
            const key=String(rip);let region=this.cache.get(key);
            if(!region) {
                const bytes=this.instructionBytes(rip);
                if(!bytes.length)throw Error('Guest instruction-fetch fault at '+rip.toString(16));
                this.compilations++;
                region=await E.compile(this.memory,rip,bytes,{allowTruncatedTail:true});
                // A quantum may stop at any decoded instruction. Reuse the
                // module there instead of compiling overlapping byte windows.
                // Existing regions retain their aliases and validate on run.
                for(const address of region.entryPoints) {
                    const entry=String(address);if(!this.cache.has(entry))this.cache.set(entry,region);
                }
            }
            this.retireEvictedMetadata();
            // Keep at most64 live linked graphs while allowing subsequent
            // hot phases to replace cold or fully shadowed translations.
            if(this.linkHotRegions&&(!(this.cache instanceof TranslationCache)||this.cache.hasRegion(region))){
                this.recentRegions.delete(region);this.recentRegions.set(region,rip);
                if(this.recentRegions.size>8)this.recentRegions.delete(this.recentRegions.keys().next().value);
                if(!this.hotEntries.has(key)&&this.hotEntries.size>=4096)this.hotEntries.delete(this.hotEntries.keys().next().value);
                const visits=(this.hotEntries.get(key)||0)+1;this.hotEntries.set(key,visits);
                if(visits===128&&this.recentRegions.size>=2){
                    // Include previously linked regions so a hot chain can
                    // grow across real observed successors. Disjoint early
                    // graphs otherwise keep dispatching between each other.
                    const unique=new Map();let bytes=0;
                    // A large graph from an earlier phase must not prevent
                    // the new hot path from being linked. Admit fresh regions
                    // first, then merge existing graphs only when they fit.
                    const candidates=[...this.recentRegions].reverse().sort((a,b)=>Number(a[0].linkedGraph)-Number(b[0].linkedGraph));
                    for(const [r,entry] of candidates){
                        const additions=new Map();
                        for(const s of r.sourceRanges()){
                            const source={...s,entry:s.entry===undefined?entry:s.entry},id=String(source.base)+':'+String(source.entry);
                            if(!unique.has(id))additions.set(id,source);
                        }
                        const extra=[...additions.values()].reduce((n,s)=>n+s.bytes.length,0);
                        if(unique.size+additions.size>32||bytes+extra>8192)continue;
                        for(const [id,s] of additions)unique.set(id,s);bytes+=extra;
                    }
                    const spans=[...unique.values()],shape=[...unique.keys()].sort().join(',');
                    let current=true;
                    for(const s of spans)try{if(this.memory.read(s.base,s.bytes.length,EXEC).some((v,i)=>v!==s.bytes[i]))current=false;}catch(_){current=false;}
                    if(current&&!this.linkedShapes.has(shape)&&spans.length>=2&&spans.length<=32&&spans.reduce((n,s)=>n+s.bytes.length,0)<=8192){
                        let graph;
                        try{graph=await E.compileGraph(this.memory,spans);}catch(e){if(e.message!=='Executable graph instruction limit exceeded')throw e;}
                        if(graph){
                            // Only a bounded live set is retained. Cold phases
                            // must not permanently prevent later hot paths.
                            if(this.liveLinkedGraphs.size===64){
                                const [oldShape,oldGraph]=this.liveLinkedGraphs.entries().next().value;
                                for(const [entry,cached] of this.cache)if(cached===oldGraph)this.cache.delete(entry);
                                this.liveLinkedGraphs.delete(oldShape);this.linkedShapes.delete(oldShape);
                                this.linkedGraphShapes.shift();this.retiredLinkedGraphs++;
                            }
                            this.liveLinkedGraphs.set(shape,graph);this.linkedShapes.add(shape);
                            this.linkedGraphs++;this.linkedGraphShapes.push({instructions:graph.instructionCount,wasmBytes:graph.wasmBytes,
                                sources:spans.map(s=>({base:s.base.toString(16),entry:s.entry.toString(16),bytes:s.bytes.length}))});
                            for(const entry of graph.entryPoints)this.cache.set(String(entry),graph);
                            this.retireEvictedMetadata();
                            // A newer graph can replace all aliases of an older
                            // graph. Do not keep that otherwise dead code alive
                            // only for admission accounting or diagnostics.
                            const visible=new Set(this.cache.values());
                            for(const [oldShape,oldGraph] of this.liveLinkedGraphs)if(!visible.has(oldGraph)){
                                const index=[...this.liveLinkedGraphs.keys()].indexOf(oldShape);
                                this.liveLinkedGraphs.delete(oldShape);this.linkedShapes.delete(oldShape);
                                this.linkedGraphShapes.splice(index,1);this.retiredLinkedGraphs++;
                            }
                            // A fresh neighborhood can be promoted while the
                            // current PC remains in an older, larger graph.
                            // Never execute that PC through an unrelated graph.
                            if(graph.entryPoints.includes(rip))region=graph;
                        }
                    }
                    this.recentRegions.clear();this.hotEntries.clear();
                }
            }
            let status=region.run(quantum);
            if(status===STATUS.INVALIDATED&&region.revalidateMappings()){this.mappingReuses++;status=region.run(quantum);}
            const retired=this.memory.view.getUint32(E.ABI.retired,true);
            if(status===STATUS.HOST_CALL) {const result=await host(null);result.retired+=retired;return result;}
            if(status===STATUS.INVALIDATED) {
                for(const [entry,cached] of this.cache)if(cached===region)this.cache.delete(entry);
                for(const [shape,graph] of this.liveLinkedGraphs)if(graph===region){
                    const index=[...this.liveLinkedGraphs.keys()].indexOf(shape);
                    this.liveLinkedGraphs.delete(shape);this.linkedShapes.delete(shape);
                    this.linkedGraphShapes.splice(index,1);this.retiredLinkedGraphs++;
                }
                this.recentRegions.clear();this.hotEntries.clear();
                return {reason:'dispatch',retired,invalidations:1};
            }
            if([STATUS.DISPATCH,STATUS.BUDGET].includes(status))return {reason:'dispatch',retired};
            const fault=this.memory.state();
            throw Error('CPU stop '+status+' at '+fault.rip.toString(16)+' address '+fault.faultAddress.toString(16));
        }
        async run() {
            const start = performance.now(); let retired = 0, slices = 0, hostCalls = 0, invalidations = 0,lastYield=start;
            while (retired < this.budget && performance.now() - start < this.timeoutMs) {
                const result=await this.step(Math.min(2000,this.budget-retired));
                retired+=result.retired;slices++;hostCalls+=result.hostCalls||0;invalidations+=result.invalidations||0;
                if (result.reason==='returned') return {returned: true, value: result.value, retired, slices, hostCalls,
                    compilations: this.compilations, mappingReuses:this.mappingReuses, cacheEntries: this.cache.size, uniqueRegions: new Set(this.cache.values()).size,
                    invalidations, elapsedMs: performance.now() - start};
                if(result.reason!=='dispatch')throw Error('Blocked/exited guest requires a thread scheduler');
                if(performance.now()-lastYield>=16){await new Promise(resolve=>setTimeout(resolve,0));lastYield=performance.now();}
            }
            throw Error('Guest execution instruction/time limit exceeded');
        }
    }

    class NTClockServices {
        constructor(memory, transport) { this.memory = memory; this.transport = transport; this.channel = new E.HostCallChannel(memory); this.calls = []; }
        async call(wineGate) {
            const state = this.memory.state(), number = Number(state.registers[0] & 0xffffffffn), output = [];
            if (![0x31, 0x5a].includes(number)) throw Error('Unsupported NT call ' + number.toString(16));
            const addresses = [state.registers[10]];
            if (number === 0x31 && state.registers[2]) addresses.push(state.registers[2]);
            try {
                for (const address of addresses) { if (!address) throw Error('NULL clock output');
                    this.memory.read(address, 8, WRITE); output.push({address, size: 8}); }
            } catch (_) { output.length = 0; } // Native service returns ACCESS_VIOLATION without reading the clock.
            const result = await this.channel.invoke(this.transport, {output, wineGate});
            this.calls.push({number, status: Number(result.registers[0]), kind: wineGate === null ? 'syscall' : 'wine-nt'});
            return result;
        }
    }
    // Pinned Wine x64 syscall ABI: four register arguments, then Win64 stack
    // arguments. The Wine dispatcher adds one return slot to the SYSCALL frame.
    function ntArguments(memory, count, wineGate) {
        const state = memory.state(), args = [state.registers[10], state.registers[2], state.registers[8], state.registers[9]].slice(0, count);
        const input = [];
        if (count > 4) {
            const address = state.registers[4] + BigInt(wineGate === null ? 40 : 48), size = (count - 4) * 8;
            const bytes = memory.read(address, size), view = new DataView(bytes.buffer);
            input.push({address, size});
            for (let i = 0; i < count - 4; ++i) args.push(view.getBigUint64(i * 8, true));
        }
        return {args, input};
    }
    class NTFileServices {
        constructor(memory, transport) { this.memory = memory; this.transport = transport;
            this.channel = new E.HostCallChannel(memory,{maximumTransferBytes:8*1024*1024+256}); this.calls = []; }
        async call(wineGate) {
            const memory = this.memory, number = Number(memory.state().registers[0] & 0xffffffffn);
            const count = ({15: 1, 17:5,39:5, 51: 6,53:11, 85:11, 61:2,190:2, 6: 9})[number];
            if (!count) throw Error('Unsupported NT file call ' + number.toString(16));
            // An invalid ABI stack is a guest fault, not a fabricated NT reply.
            const decoded = ntArguments(memory, count, wineGate), a = decoded.args;
            if (number === 6 && (a[6] & 0xffffffffn) > 8n*1024n*1024n) throw Error('Bounded file transfer exceeds 8 MiB');
            if (number === 17 && (a[3] & 0xffffffffn) > 60000n) throw Error('Bounded file information exceeds 60000 bytes');
            if (number === 39 && (a[3] & 0xffffffffn) > 60000n) throw Error('Bounded file position information exceeds 60000 bytes');
            if (number === 53 && (a[6] & 0xffffffffn) > 60000n) throw Error('Bounded directory information exceeds 60000 bytes');
            let input = decoded.input, output = [];
            const read = (address, size) => { const bytes = memory.read(address, size); input.push({address, size}); return new DataView(bytes.buffer); };
            const write = (address, size, partial = false) => {
                if (!address && size) throw Error('NULL file output'); memory.read(address, size, WRITE);
                output.push({address, size, ...(partial ? {partial: true} : {})});
            };
            try {
                if(number===53) {
                    write(a[4],16,true);write(a[5],Number(a[6]&0xffffffffn),true);
                    if(a[9]) {
                        if(a[9]%8n)throw Error('Unaligned directory mask');
                        const mask=read(a[9],16),length=mask.getUint16(0,true),buffer=mask.getBigUint64(8,true);
                        if(length>510||length%2||length>mask.getUint16(2,true))throw Error('Invalid directory mask');
                        if(length){if(!buffer||buffer%2n)throw Error('Invalid directory mask buffer');read(buffer,length);}
                    }
                    const ranges=[...input,...output];
                    for(let i=0;i<ranges.length;i++)for(let j=0;j<i;j++)
                        if(ranges[i].size&&ranges[j].size&&ranges[i].address<ranges[j].address+BigInt(ranges[j].size)&&
                            ranges[j].address<ranges[i].address+BigInt(ranges[i].size))throw Error('Aliased directory information');
                } else if(number===39) {
                    write(a[1],16,true);
                    if((a[4]&0xffffffffn)===14n&&(a[3]&0xffffffffn)>=8n)read(a[2],8);
                    const ranges=[...input,...output];
                    for(let i=0;i<ranges.length;i++)for(let j=0;j<i;j++)
                        if(ranges[i].size&&ranges[j].size&&ranges[i].address<ranges[j].address+BigInt(ranges[j].size)&&
                           ranges[j].address<ranges[i].address+BigInt(ranges[i].size))throw Error('Aliased file position information');
                } else if (number === 17) {
                    write(a[1],16,true);write(a[2],Number(a[3]&0xffffffffn),true);
                    // Snapshot/control words and both outputs are disjoint.
                    // No native fstat or position access follows a bad range.
                    const ranges=[...input,...output];
                    for(let i=0;i<ranges.length;i++)for(let j=0;j<i;j++)
                        if(ranges[i].size && ranges[j].size && ranges[i].address<ranges[j].address+BigInt(ranges[j].size) &&
                           ranges[j].address<ranges[i].address+BigInt(ranges[i].size))throw Error('Aliased file information');
                } else if (number === 0x3d || number===0xbe) {
                    if(!a[0] || a[0]%8n || !a[1] || a[1]%8n)throw Error('Unaligned file attributes');
                    write(a[1],number===0xbe?56:40,true);
                    const object=read(a[0],48),name=object.getBigUint64(16,true);
                    if(!name || name%8n)throw Error('Unaligned attribute filename');
                    const string=read(name,16),length=string.getUint16(0,true),buffer=string.getBigUint64(8,true);
                    if(!length || length>2048 || length%2 || length>string.getUint16(2,true) || !buffer || buffer%2n)
                        throw Error('Invalid attribute filename');
                    read(buffer,length);
                    const ranges=[...input,...output];
                    for(let i=0;i<ranges.length;i++)for(let j=0;j<i;j++)
                        if(ranges[i].address<ranges[j].address+BigInt(ranges[j].size) &&
                            ranges[j].address<ranges[i].address+BigInt(ranges[i].size))throw Error('Aliased file attributes');
                } else if (number === 0x33 || number===0x55) {
                    write(a[0], 8, true); write(a[3], 16, true);
                    const object = read(a[2], 48), name = object.getBigUint64(16, true), string = read(name, 16),
                        length = string.getUint16(0, true), buffer = string.getBigUint64(8, true);
                    if (length > 2048) throw Error('Bounded NT filename exceeded'); read(buffer, length);
                    if(number===0x55 && a[4])read(a[4],8);
                } else if (number === 6) {
                    write(a[4], 16, true); write(a[5], Number(a[6] & 0xffffffffn), true);
                    if (a[7]) read(a[7], 8);
                }
            } catch (_) { input = []; output = []; } // Native adapter returns ACCESS_VIOLATION, with no I/O side effects.
            const result = await this.channel.invoke(this.transport, {input, output, wineGate});
            this.calls.push({number, status: Number(result.registers[0]), kind: wineGate === null ? 'syscall' : 'wine-nt'});
            return result;
        }
    }
    const NT = Object.freeze({SUCCESS:0, INVALID_HANDLE:0xc0000008, INVALID_PARAMETER:0xc000000d,
        ACCESS_VIOLATION:0xc0000005, NO_MEMORY:0xc0000017, CONFLICT:0xc0000018, NOT_COMMITTED:0xc000002d,
        INVALID_PROTECTION:0xc0000045, MEMORY_NOT_ALLOCATED:0xc00000a0, NOT_SUPPORTED:0xc00000bb,
        INFO_LENGTH:0xc0000004, INVALID_INFO_CLASS:0xc0000003});
    class NTFailure extends Error { constructor(status) { super('NTSTATUS '+status.toString(16)); this.status=status; } }
    const fail = status => { throw new NTFailure(status); };
    const ADDRESS_END=0x7fffffff0000n, GRANULARITY=65536n, PAGE64=4096n, CURRENT_PROCESS=(1n<<64n)-1n;
    const down = (n, alignment=PAGE64) => n & ~(alignment-1n), up = (n, alignment=PAGE64) => (n+alignment-1n)&~(alignment-1n);
    const protections = new Map([[1,0],[2,READ],[4,READ|WRITE],[16,EXEC],[32,READ|EXEC],[64,READ|WRITE|EXEC]]);
    // Process-local registry and virtual-user identity. This namespace has no
    // access to the host registry/accounts. Unconfigured values are absent;
    // unsupported information classes fail explicitly, never return success.
    const absentFileHandle=h=>h===0n || h===0xffffffffn || h===0xffffffffffffffffn,
        absentFileOperationCounts=Object.freeze({7:10,8:9,57:10,75:2});
    class NTStartupServices {
        constructor(memory,{wineVersion='11.4',build='PCGameRuntime WebKit x64',host='WebKit',release='unknown',physicalMemoryBytes=null}={}) {
            if(physicalMemoryBytes!==null&&(!Number.isSafeInteger(physicalMemoryBytes)||physicalMemoryBytes<4096||
                physicalMemoryBytes>1024**4||physicalMemoryBytes%4096))throw Error('Invalid physical memory capacity');
            this.memory=memory;this.channel=new E.HostCallChannel(memory);this.calls=[];
            // Hardware RAM and this executor's allocation ceiling are different
            // quantities. A supplied value comes from the native host; it never
            // raises Wasm limits or promises additional allocatable backing.
            this.physicalMemoryBytes=physicalMemoryBytes??memory.maximumBytes;
            const parts=[wineVersion,build,host,release];
            if(parts.some(s=>typeof s!=='string' || s.length>128 || !/^[\x20-\x7e]*$/.test(s)))throw Error('Invalid runtime identity');
            this.version=Uint8Array.from(parts.join('\0')+'\0',c=>c.charCodeAt(0));
            this.keys=new Set(['\\registry','\\registry\\user','\\registry\\machine']);
            this.handles=new Map();this.nextHandle=0x6b000000n;
            this.nlsSections=[];this.locale=0x409;this.uiLanguage=0x409;
        }
        writable(address,size) {
            try {if(!address)fail(NT.ACCESS_VIOLATION);this.memory.read(address,size,WRITE);}
            catch(_){fail(NT.ACCESS_VIOLATION);}return {address,size};
        }
        distinct(outputs) {
            for(let i=0;i<outputs.length;i++)for(let j=0;j<i;j++)if(outputs[i].address<outputs[j].address+BigInt(outputs[j].size) &&
                outputs[j].address<outputs[i].address+BigInt(outputs[i].size))fail(NT.INVALID_PARAMETER);
        }
        unicode(address) {
            try {
                const v=new DataView(this.memory.read(address,16).buffer),n=v.getUint16(0,true),cap=v.getUint16(2,true),p=v.getBigUint64(8,true);
                if(n%2 || n>cap || n>2048)fail(NT.INVALID_PARAMETER);
                const b=this.memory.read(p,n),dv=new DataView(b.buffer);let s='';
                for(let i=0;i<n;i+=2){const c=dv.getUint16(i,true);if(!c)fail(NT.INVALID_PARAMETER);s+=String.fromCharCode(c);}return s;
            }catch(e){if(e instanceof NTFailure)throw e;fail(NT.ACCESS_VIOLATION);}
        }
        keyPath(address) {
            let v;try {v=new DataView(this.memory.read(address,48).buffer);}catch(_){fail(NT.ACCESS_VIOLATION);}
            if(v.getUint32(0,true)!==48 || v.getBigUint64(32,true) || v.getBigUint64(40,true))fail(NT.NOT_SUPPORTED);
            const root=v.getBigUint64(8,true),name=this.unicode(v.getBigUint64(16,true)),attributes=v.getUint32(24,true);
            if(attributes&~0x240)fail(NT.NOT_SUPPORTED);
            let key=name;if(root){const h=this.handles.get(root);if(!h)fail(NT.INVALID_HANDLE);if(name.startsWith('\\'))fail(NT.INVALID_PARAMETER);key=h.path+'\\'+name;}
            key=key.toLowerCase();
            if(!key.startsWith('\\registry\\') || key.endsWith('\\') || key.includes('\\\\'))fail(NT.INVALID_PARAMETER);
            return key;
        }
        operate(number,a) {
            try {
                // No attached console/file object can be addressed by NULL or
                // INVALID_HANDLE_VALUE. Return the NT error; do not publish a
                // window/device or touch IOSB/data buffers on this failure.
                if(absentFileOperationCounts[number])return absentFileHandle(a[0])?NT.INVALID_HANDLE:NT.NOT_SUPPORTED;
                if(number===0x49)return NT.INVALID_HANDLE; // No file provider exists on this route.
                if(number===0x1c) {
                    if(a[0]!==CURRENT_PROCESS)return NT.INVALID_HANDLE;
                    if(Number(a[1]&0xffffffffn)!==34)return NT.INVALID_INFO_CLASS;
                    if(Number(a[3]&0xffffffffn)!==4)return NT.INFO_LENGTH;
                    try{this.memory.read(a[2],4,READ);}catch(_){return NT.ACCESS_VIOLATION;}
                    // Process-wide DEP overrides are not supported by this
                    // interpreter. Preserve per-mapping guest EXEC checks.
                    return NT.NOT_SUPPORTED;
                }
                if(number===0x15){this.writable(a[1],4);this.memory.writeLoader(a[1],wordBytes(BigInt(this.locale)).slice(0,4));return NT.SUCCESS;}
                if(number===0xc1 || number===0x44){
                    // Pinned Wine env.c: install language is LANGIDFROMLCID
                    // of the system locale; default UI language is separate.
                    // LANGID is a WORD, including when its output is unaligned.
                    const language=(number===0xc1?this.locale:this.uiLanguage)&0xffff;
                    this.writable(a[0],2);this.memory.writeLoader(a[0],wordBytes(BigInt(language)).slice(0,2));return NT.SUCCESS;
                }
                if(number===0x9e || number===0x9b) {
                    const init=number===0x9e,type=init?0:Number(a[0]&0xffffffffn),id=init?0:Number(a[1]&0xffffffffn),
                        pointer=init?a[0]:a[3],size=init?a[2]:a[4];
                    if(!init && a[2])return NT.INVALID_PARAMETER;
                    const outputs=[this.writable(pointer,8),this.writable(size,8)];if(init)outputs.push(this.writable(a[1],4));this.distinct(outputs);
                    const section=this.nlsSections.find(s=>s.type===type && s.id===id);if(!section)return 0xc0000034;
                    this.memory.writeLoader(pointer,wordBytes(section.address));this.memory.writeLoader(size,wordBytes(BigInt(section.length)));
                    if(init)this.memory.writeLoader(a[1],wordBytes(BigInt(this.locale)).slice(0,4));return NT.SUCCESS;
                }
                if(number===0x19) {
                    if(a[0]!==CURRENT_PROCESS)return NT.INVALID_HANDLE;
                    if(Number(a[1]&0xffffffffn)===3){
                        // Pinned Wine VM_COUNTERS (88 bytes) / EX (96 bytes).
                        // These describe owned guest mappings/reservations,
                        // never native WebContent RSS or host physical RAM.
                        const n=Number(a[3]&0xffffffffn),count=n>=88?Math.min(n,96):0,
                            required=n===88?88:96,outputs=[];
                        if(count)outputs.push(this.writable(a[2],count));
                        if(a[4])outputs.push(this.writable(a[4],4));this.distinct(outputs);
                        if(count){const u=this.memory.usage(),bytes=new Uint8Array(96),v=new DataView(bytes.buffer);
                            for(const [at,value]of [[0,u.peakVirtualBytes],[8,u.virtualBytes],[24,u.peakMappedBytes],
                                [32,u.mappedBytes],[72,u.mappedBytes],[80,u.peakMappedBytes],[88,u.mappedBytes]])
                                v.setBigUint64(at,BigInt(value),true);
                            this.memory.writeLoader(a[2],bytes.slice(0,count));}
                        if(a[4])this.memory.writeLoader(a[4],wordBytes(BigInt(required)).slice(0,4));
                        return n===88||n===96?NT.SUCCESS:NT.INFO_LENGTH;
                    }
                    if(Number(a[1]&0xffffffffn)!==26)return NT.INVALID_INFO_CLASS;
                    const outputs=[];if(a[4])outputs.push(this.writable(a[4],4));
                    if(Number(a[3]&0xffffffffn)!==8){if(a[4])this.memory.writeLoader(a[4],wordBytes(8n).slice(0,4));return NT.INFO_LENGTH;}
                    outputs.push(this.writable(a[2],8));this.distinct(outputs);this.memory.writeLoader(a[2],wordBytes(0n));
                    if(a[4])this.memory.writeLoader(a[4],wordBytes(8n).slice(0,4));return NT.SUCCESS;
                }
                if(number===0xcb) {
                    const info=Number(a[0]&0xffffffffn),n=Number(a[4]&0xffffffffn),length=a[5];
                    if(info!==181) {
                        if(length){this.writable(length,4);this.memory.writeLoader(length,wordBytes(0n).slice(0,4));}
                        return 0xc0000002; // Pinned Wine: STATUS_NOT_IMPLEMENTED.
                    }
                    if(!a[1]||Number(a[2]&0xffffffffn)<8)return NT.INVALID_PARAMETER;
                    let process;
                    try{process=new DataView(this.memory.read(a[1],8,READ).buffer).getBigUint64(0,true);}
                    catch(_){return NT.ACCESS_VIOLATION;}
                    // The advertised CPU is the existing virtual AMD64 CPU,
                    // not the host ARM CPU. This executor cannot load x86 or
                    // ARM Windows images, so advertise no WOW64 containers.
                    if(process&&BigInt.asUintN(32,process)!==0xffffffffn)return NT.INVALID_HANDLE;
                    const outputs=[];
                    if(n>=8)outputs.push(this.writable(a[3],8));
                    if(length)outputs.push(this.writable(length,4));this.distinct(outputs);
                    if(n>=8){
                        const bytes=new Uint8Array(8),v=new DataView(bytes.buffer);
                        // DWORD Machine:16, KernelMode/UserMode/Native/Process
                        // bits16..19; a second zero DWORD terminates the list.
                        v.setUint32(0,0x78664|(process?0x80000:0),true);this.memory.writeLoader(a[3],bytes);
                    }
                    if(length)this.memory.writeLoader(length,wordBytes(8n).slice(0,4));
                    return n<8?0xc0000023:NT.SUCCESS;
                }
                if(number===0x36) {
                    const info=Number(a[0]&0xffffffffn);let bytes=this.version;
                    if(info===0 || info===114) {
                        bytes=new Uint8Array(64);const v=new DataView(bytes.buffer),pages=this.physicalMemoryBytes/4096;
                        v.setUint32(8,4096,true);v.setUint32(12,pages,true);v.setUint32(16,0,true);v.setUint32(20,pages-1,true);
                        v.setBigUint64(24,65536n,true);v.setBigUint64(32,65536n,true);v.setBigUint64(40,ADDRESS_END-1n,true);
                        v.setBigUint64(48,this.memory.cpuModel.affinityMask,true);bytes[56]=this.memory.cpuModel.processorCount;
                    } else if(info===1) {
                        // SYSTEM_CPU_INFORMATION for the virtual CPU, not the
                        // host's ARM/Intel hardware. Original GetSystemInfo
                        // requires BOTH basic and CPU queries before filling
                        // any caller fields, including its page-size stride.
                        bytes=new Uint8Array(12);const v=new DataView(bytes.buffer);
                        v.setUint16(0,9,true);v.setUint16(2,6,true);v.setUint16(4,1,true);v.setUint16(6,this.memory.cpuModel.processorCount,true);
                        // Pinned Wine KF bits: CMOV, SSE, SSE2, NX. Do not
                        // advertise MMX/FXSAVE/AVX or native parallelism. TSC
                        // is the compiler's monotonic100ns virtual counter.
                        v.setUint32(8,0x2001200a,true);
                    } else if(info===2){
                        // Match Wine's zero-initialized performance structure;
                        // only modeled guest memory counters are populated.
                        // There is no guest swap or kernel pool. Available and
                        // commit totals stay within the executor's actual
                        // backing ceiling even when host hardware RAM is larger.
                        bytes=new Uint8Array(312);const v=new DataView(bytes.buffer),u=this.memory.usage(),
                            pages=this.memory.maximumBytes/4096,committed=Math.ceil(u.mappedBytes/4096);
                        v.setUint32(44,Math.min(this.physicalMemoryBytes/4096,pages-committed),true);v.setUint32(48,committed,true);
                        v.setUint32(52,pages,true);v.setUint32(56,Math.ceil(u.peakMappedBytes/4096),true);
                    } else if(info!==1000)return NT.INVALID_INFO_CLASS;
                    const n=Number(a[2]&0xffffffffn),variable=info===1||info===2,
                        count=info===1000?Math.min(n,bytes.length):variable?(n>=bytes.length?bytes.length:0):n===64?64:0,outputs=[];
                    if(count)outputs.push(this.writable(a[1],count));if(a[3])outputs.push(this.writable(a[3],4));this.distinct(outputs);
                    if(count){const b=bytes.slice(0,count);if(info===1000)b[count-1]=0;this.memory.writeLoader(a[1],b);}
                    if(a[3])this.memory.writeLoader(a[3],wordBytes(BigInt(bytes.length)).slice(0,4));
                    return (info===1000||variable?n<bytes.length:n!==64)?NT.INFO_LENGTH:NT.SUCCESS;
                }
                if(number===0x21) {
                    if(a[0]!==BigInt.asUintN(64,-6n))return NT.INVALID_HANDLE;
                    if(Number(a[1]&0xffffffffn)!==1)return NT.INVALID_INFO_CLASS;
                    const length=this.writable(a[4],4),n=Number(a[3]&0xffffffffn);
                    if(n<32){this.memory.writeLoader(a[4],wordBytes(32n).slice(0,4));return 0xc0000023;}
                    const output=this.writable(a[2],32);this.distinct([length,output]);
                    const b=new Uint8Array(32),v=new DataView(b.buffer);v.setBigUint64(0,a[2]+16n,true);
                    b[16]=1;b[17]=2;b[23]=5;v.setUint32(24,21,true);v.setUint32(28,1001,true);
                    this.memory.writeLoader(a[2],b);this.memory.writeLoader(a[4],wordBytes(32n).slice(0,4));return NT.SUCCESS;
                }
                if(number===15) {
                    if(!this.handles.has(a[0]))return NT.INVALID_HANDLE;this.handles.delete(a[0]);return NT.SUCCESS;
                }
                if(number===0x17) {
                    const handle=this.handles.get(a[0]);if(!handle)return NT.INVALID_HANDLE;
                    if(!(handle.access&1))return 0xc0000022;this.unicode(a[1]);return 0xc0000034;
                }
                if(number!==0x12 && number!==0x1d && number!==0xb0)throw Error('Unknown startup service');
                const output=this.writable(a[0],8),access=Number(a[1]&0xffffffffn),key=this.keyPath(a[2]),create=number===0x1d;
                if(access&~0x12ff003f)fail(NT.NOT_SUPPORTED);
                if(number===0xb0 && (a[3]&0xffffffffn))fail(NT.NOT_SUPPORTED);
                const outputs=[output];if(create){if(a[4])this.unicode(a[4]);if((a[5]&0xffffffffn)>1n)fail(NT.NOT_SUPPORTED);if(a[6])outputs.push(this.writable(a[6],4));}
                this.distinct(outputs);const exists=this.keys.has(key);
                if(!exists && !create)return 0xc0000034;
                if(!exists && !this.keys.has(key.slice(0,key.lastIndexOf('\\'))))return 0xc000003a;
                if(this.handles.size>=256 || (!exists && this.keys.size>=256))return NT.NO_MEMORY;
                const handle=this.nextHandle++;if(!exists)this.keys.add(key);this.handles.set(handle,{path:key,access:access&0x2000000?0xf003f:access});
                this.memory.writeLoader(a[0],wordBytes(handle));
                if(create && a[6])this.memory.writeLoader(a[6],wordBytes(exists?2n:1n).slice(0,4));return NT.SUCCESS;
            }catch(e){if(e instanceof NTFailure)return e.status;throw e;}
        }
        handlesCall(number,args) {return !!absentFileOperationCounts[number]&&absentFileHandle(args[0]) || [0xcb,0x36,0x19,0x1c,0x21,0x12,0x1d,0x17,0xb0,0x9e,0x9b,0x15,0x44,0xc1].includes(number) || (number===15 && this.handles.has(args[0]));}
        call(wineGate) {
            return this.channel.local(state=>{
                const number=Number(state.registers[0]&0xffffffffn),count=({203:6,7:10,8:9,57:10,75:2,54:4,25:5,28:4,33:5,18:3,29:7,23:6,176:4,15:1,73:5,158:3,155:5,21:2,68:1,193:1})[number];
                if(!count)throw Error('Unsupported startup service');const {args}=ntArguments(this.memory,count,wineGate),status=this.operate(number,args);
                this.calls.push({number,status,args:args.map(x=>x.toString(16))});return status;
            },{wineGate});
        }
    }
    class NTVirtualMemory {
        constructor(memory, {maximumReservedBytes=16*1024**3} = {}) {
            if (!(memory instanceof E.GuestMemory) || memory.vmManager || !Number.isSafeInteger(maximumReservedBytes) || maximumReservedBytes<4096)
                throw Error('One bounded VM manager required per address space');
            this.memory=memory; this.reservations=memory.virtualReservations; memory.vmManager=this;
            this.maximumReservedBytes=maximumReservedBytes; this.reservedBytes=0; this.channel=new E.HostCallChannel(memory); this.calls=[];
        }
        range(address, size) {
            if (!size || address<0n || address>=ADDRESS_END || size>ADDRESS_END-address) fail(NT.INVALID_PARAMETER);
            const base=down(address), end=up(address+size);
            if (end>ADDRESS_END || end<=base || end-base>BigInt(Number.MAX_SAFE_INTEGER)) fail(NT.INVALID_PARAMETER);
            return {base,end};
        }
        find(base,end) { return this.reservations.find(r=>base>=r.base && base<r.end && end>=base && end<=r.end); }
        obstacles() {
            const images=[...new Set(this.memory.mappings.map(m=>m.owner).filter(o=>o instanceof PortableImage))];
            return [...this.reservations,...images.map(i=>({base:i.base,end:i.base+BigInt(i.size)})),
                ...this.memory.mappings.filter(m=>!this.reservations.includes(m.owner)).map(m=>({base:m.base,end:m.base+BigInt(m.size)}))];
        }
        choose(requested,length) {
            const ranges=this.obstacles().sort((a,b)=>a.base<b.base?-1:1); let base=requested||0x300000000n;
            for (const r of ranges) if (base<r.end && base+length>r.base) {
                if (requested) fail(NT.CONFLICT); base=up(r.end,GRANULARITY);
            }
            if (base<GRANULARITY || base+length>ADDRESS_END) fail(requested?NT.CONFLICT:NT.NO_MEMORY);
            return base;
        }
        commit(reservation,base,end,protection) {
            let cursor=base; const additions=[];
            const maps=this.memory.mappings.filter(m=>m.base<end && m.base+BigInt(m.size)>base).sort((a,b)=>a.base<b.base?-1:1);
            for (const m of maps) {
                if (m.owner!==reservation) fail(NT.CONFLICT);
                if (m.base>cursor) additions.push({address:cursor,size:Number(m.base-cursor),permissions:protections.get(protection),owner:reservation});
                const stop=m.base+BigInt(m.size); if (stop>cursor) cursor=stop;
            }
            if (cursor<end) additions.push({address:cursor,size:Number(end-cursor),permissions:protections.get(protection),owner:reservation});
            try { if (additions.length) this.memory.mapMany(additions); } catch (_) { fail(NT.NO_MEMORY); }
        }
        allocate(address,size,flags,protection,zeroBits=0n) {
            if (zeroBits) fail(NT.NOT_SUPPORTED);
            if (![0x1000,0x2000,0x3000].includes(flags)) fail(NT.NOT_SUPPORTED);
            if (!protections.has(protection)) fail(NT.INVALID_PROTECTION);
            let {base,end}=this.range(address,size);
            if ((flags&0x2000)||!address) {
                if (address) base=down(address,GRANULARITY);
                const length=end-base;
                if (this.reservations.length>=256 || length>BigInt(this.maximumReservedBytes-this.reservedBytes)) fail(NT.NO_MEMORY);
                base=this.choose(address?base:0n,length); end=base+length;
                const reservation={base,end,allocationProtect:protection};
                if (flags&0x1000) this.commit(reservation,base,end,protection);
                else this.memory.sync();
                this.reservations.push(reservation); this.reservedBytes+=Number(length);
                this.memory.recordMemoryUsage();
            } else {
                const reservation=this.find(base,end); if (!reservation) fail(NT.CONFLICT);
                this.commit(reservation,base,end,protection);
            }
            return {base,size:end-base};
        }
        query(address) {
            if (address<0n || address>=ADDRESS_END) fail(NT.INVALID_PARAMETER);
            const base=down(address), r=this.find(base,base), maps=this.memory.mappings;
            const image=[...new Set(maps.map(m=>m.owner))].find(o=>o instanceof PortableImage && base>=o.base && base<o.base+BigInt(o.size));
            const m=maps.find(m=>base>=m.base && base<m.base+BigInt(m.size));
            if (!r && !image && !m) {
                const next=this.obstacles().filter(o=>o.base>base).reduce((n,o)=>o.base<n?o.base:n,ADDRESS_END);
                return {base,allocationBase:0n,allocationProtect:0,size:next-base,state:0x10000,protect:1,type:0};
            }
            const limit=r?r.end:image?image.base+BigInt(image.mappedSize):m.base+BigInt(m.size);
            const winProtection = p => { const entry=[...protections].find(([,bits])=>bits===p);
                if(!entry)fail(NT.NOT_SUPPORTED);return entry[0]; };
            let end=m?m.base+BigInt(m.size):maps.filter(m=>m.base>base && m.base<limit).reduce((n,m)=>m.base<n?m.base:n,limit);
            if (m) for (;;) {
                const next=maps.find(n=>n.base===end && n.owner===m.owner && n.permissions===m.permissions);
                if (!next || end>=limit) break; end=next.base+BigInt(next.size);
            }
            return {base,allocationBase:r?r.base:image?image.base:m.base,allocationProtect:r?r.allocationProtect:image?2:winProtection(m.permissions),
                size:(end<limit?end:limit)-base,state:m?0x1000:0x2000,protect:m?winProtection(m.permissions):0,
                type:r?0x20000:image?0x1000000:0x40000};
        }
        operate(number,a) {
            this.memory.assertMutable();
            if (a[0]!==CURRENT_PROCESS) return NT.INVALID_HANDLE;
            const outputs=[];
            const cell=(address,size,permissions=READ|WRITE)=> {
                try {if (!address) fail(NT.ACCESS_VIOLATION); const bytes=this.memory.read(address,size,permissions);
                    const pointers=Array.from({length:size},(_,i)=>this.memory.pointer(address+BigInt(i),WRITE));
                    outputs.push({address,size,pointers});return new DataView(bytes.buffer);
                } catch (_) {fail(NT.ACCESS_VIOLATION);}
            };
            const publish=values=> {const bytes=new Uint8Array(this.memory.memory.buffer);
                values.forEach((value,i)=>value.forEach((byte,j)=>{bytes[outputs[i].pointers[j]]=byte;}));};
            const overlap=(base,end)=>outputs.some(o=>o.address<end && o.address+BigInt(o.size)>base);
            try {
                if (number===0x23) {
                    if (a[2]!==0n) fail(NT.INVALID_INFO_CLASS);
                    if (a[4]<48n) fail(NT.INFO_LENGTH);
                    cell(a[3],48,WRITE); if(a[5])cell(a[5],8,WRITE);
                    if(outputs.length===2 && outputs[0].address<outputs[1].address+8n && outputs[1].address<outputs[0].address+48n) fail(NT.INVALID_PARAMETER);
                    const q=this.query(a[1]), data=new Uint8Array(48), view=new DataView(data.buffer);
                    view.setBigUint64(0,q.base,true);view.setBigUint64(8,q.allocationBase,true);view.setUint32(16,q.allocationProtect,true);
                    view.setBigUint64(24,q.size,true);view.setUint32(32,q.state,true);view.setUint32(36,q.protect,true);view.setUint32(40,q.type,true);
                    publish(outputs.length===2?[data,wordBytes(48n)]:[data]);return NT.SUCCESS;
                }
                const sizePointer=number===0x18?a[3]:a[2], address=cell(a[1],8).getBigUint64(0,true), size=cell(sizePointer,8).getBigUint64(0,true);
                if (outputs[0].address<outputs[1].address+8n && outputs[1].address<outputs[0].address+8n) fail(NT.INVALID_PARAMETER);
                let result;
                if(number===0x18)result=this.allocate(address,size,Number(a[4]&0xffffffffn),Number(a[5]&0xffffffffn),a[2]);
                else if(number===0x50) {
                    cell(a[4],4,WRITE);
                    if(outputs.slice(0,2).some(o=>a[4]<o.address+8n && a[4]+4n>o.address))fail(NT.INVALID_PARAMETER);
                    const protection=Number(a[3]&0xffffffffn);if(!protections.has(protection))fail(NT.INVALID_PROTECTION);
                    const {base,end}=this.range(address,size), r=this.find(base,end)||
                        this.memory.mappings.map(m=>m.owner).find(owner=>owner instanceof PortableImage&&
                            base>=owner.base&&end<=owner.base+BigInt(owner.mappedSize));
                    if(!r)fail(NT.MEMORY_NOT_ALLOCATED);
                    if(overlap(base,end))fail(NT.NOT_SUPPORTED);
                    let cursor=base;
                    for(const m of this.memory.mappings.filter(m=>m.base<end && m.base+BigInt(m.size)>base).sort((a,b)=>a.base<b.base?-1:1)) {
                        if(m.owner!==r || m.base>cursor)fail(NT.NOT_COMMITTED);cursor=m.base+BigInt(m.size);
                    }
                    if(cursor<end)fail(NT.NOT_COMMITTED);
                    const old=this.query(base).protect;
                    try{this.memory.protectRange(base,Number(end-base),protections.get(protection));}catch(_){fail(NT.NO_MEMORY);}
                    result={base,size:end-base,old};
                } else if(number===0x1e) {
                    const flags=Number(a[3]&0xffffffffn);if(![0x4000,0x8000].includes(flags))fail(NT.INVALID_PARAMETER);
                    let r,base,end;
                    if(flags===0x8000 || !size) {
                        r=this.find(address,address);if(!r)fail(NT.MEMORY_NOT_ALLOCATED);
                        if(address!==r.base || (flags===0x8000 && size))fail(NT.INVALID_PARAMETER);
                        ({base,end}=r);
                    } else {({base,end}=this.range(address,size));r=this.find(base,end);if(!r)fail(NT.MEMORY_NOT_ALLOCATED);}
                    if(overlap(base,end))fail(NT.NOT_SUPPORTED);
                    try{this.memory.unmapRange(base,Number(end-base),true);}catch(_){fail(NT.NO_MEMORY);}
                    if(flags===0x8000){this.reservations.splice(this.reservations.indexOf(r),1);this.reservedBytes-=Number(r.end-r.base);this.memory.recordMemoryUsage();result={base:0n,size:0n};}
                    else result={base,size:end-base};
                } else fail(NT.NOT_SUPPORTED);
                const values=[wordBytes(result.base),wordBytes(result.size)];
                if(result.old!==undefined)values.push(wordBytes(BigInt(result.old)).slice(0,4));publish(values);return NT.SUCCESS;
            } catch(error) {if(error instanceof NTFailure)return error.status;throw error;}
        }
        call(wineGate) {
            return this.channel.local(state=> {
                const number=Number(state.registers[0]&0xffffffffn), count=({24:6,30:4,80:5,35:6})[number];
                if(!count)throw Error('Unsupported NT VM call '+number.toString(16));
                const {args}=ntArguments(this.memory,count,wineGate), status=this.operate(number,args);
                this.calls.push({number,status,kind:wineGate===null?'syscall':'wine-nt'});return status;
            },{wineGate});
        }
    }
    const api = {PortableImage, imageByteLimit, copyImageBytes, releaseOwnedImageBytes, APISetNamespace, moduleName, apiSetPrefix, TranslationCache, RegionRunner, NTClockServices, NTFileServices, NTStartupServices, NTVirtualMemory, NT, ntArguments, wordBytes};
    if (typeof module !== 'undefined' && module.exports) module.exports = api;
    root.PCWindowsWasm = api;
})(globalThis);
