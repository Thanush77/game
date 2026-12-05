/* Bounded original DXMT Unix-call adapter. Only copied guest data and opaque
 * handles cross to the existing native Metal bridge. No GPU success is
 * synthesized here. Larger resources and rendering need their own bindings. */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,
        node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsMetal=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(E,W) {
    'use strict';
    const TOKEN=0x5043474d4554414cn;
    let listenerSerial=1n;
    const iosSettings=new WeakMap();
    class IOSDisplaySettings {
        constructor(){iosSettings.set(this,Array.from({length:2},()=>({version:0n,colorspace:0,metadata:new Uint8Array(28)})));}
    }
    const layouts=new Map([
        [0,[8,0,0]],[1,[8,0,0]],[2,[24,16,8]],[3,[16,8,8]],[7,[16,8,8]],[8,[40,32,4]],
        [4,[8,0,8]],[9,[24,16,8]],[10,[8,0,8]],[11,[16,8,8]],[12,[8,0,0]],[13,[8,0,0]],
        [15,[16,8,8]],[16,[16,8,8]],[17,[24,0,0]],
        [18,[24,16,8]],[19,[24,16,8]],[20,[24,16,8]],[86,[16,0,0]],[87,[16,0,0]],[107,[32,0,0]],
        [14,[16,8,8]],[21,[24,16,8]],[22,[40,32,8]],[24,[24,16,8]],[25,[32,16,16]],[26,[24,16,8]],
        [29,[32,16,16]],[34,[32,16,16]],[30,[16,8,8]],[32,[24,16,8]],[33,[8,0,0]],[36,[16,0,0]],[38,[16,0,0]],
        [40,[16,8,8]],[41,[16,8,8]],[102,[24,0,0]],[114,[24,16,8]],
        [5,[16,8,8]],[6,[16,8,8]],[49,[24,16,8]],[50,[16,8,8]],
        [51,[24,16,8]],[52,[16,8,8]],[125,[16,8,8]],[111,[24,0,24]],
        [90,[16,8,8]],[91,[40,32,8]],[27,[24,16,8]],[60,[24,16,8]],[61,[24,16,8]],
        [70,[16,0,0]],[71,[16,0,0]],[72,[32,16,16]],[73,[8,0,0]],[101,[40,8,32]],
        [66,[16,8,8]],[67,[16,8,8]],[47,[16,0,0]],[48,[24,0,0]]
    ]);
    class MetalServices {
        constructor(memory,transport,{scheduler=()=>null,windowQuery=()=>null}={}) {
            if(!(memory instanceof E.GuestMemory) || typeof transport!=='function')throw Error('Metal host transport required');
            if(typeof scheduler!=='function'||typeof windowQuery!=='function')throw Error('Metal scheduler and owned-window bindings required');
            this.memory=memory;this.transport=transport;this.channel=new E.HostCallChannel(memory,{maximumTransferBytes:16*1024*1024+64,maximumInputRanges:2049});this.calls=[];
            this.scheduler=scheduler;this.listeners=new Map();this.closed=false;
            this.windowQuery=windowQuery;
            this.shaders=null;
            this.copiedBuffers=false;this.buffers=new Map();this.writebacks=[];
        }
        enableBufferMapping() {
            this.memory.assertMutable();
            if(this.closed || this.copiedBuffers || !(this.memory.vmManager instanceof W.NTVirtualMemory))
                throw Error('Buffer mapping requires the process VM manager');
            this.copiedBuffers=true;
        }
        bufferAddress(record) {
            if(record.mapping) {
                if(!record.base || this.memory.vmManager.find(record.base,record.base)!==record.reservation)
                    throw Error('Metal buffer shadow owner changed');
                return record.base;
            }
            return record.source;
        }
        enableShaderParsing() {
            this.memory.assertMutable();
            if(this.closed)throw Error('Metal service is closed');
            if(!this.shaders) {
                const S=typeof module==='object' && module.exports?require('./WindowsShaders.js'):globalThis.PCWindowsShaders;
                if(!S)throw Error('Original shader adapter unavailable');
                this.shaders=new S.ShaderServices(this.memory,this.transport,this.channel);
            }
        }
        enableIOSDisplayQueries(settings=null) {
            this.memory.assertMutable();if(this.closed||this.iosDisplayQueries)throw Error('Idle iOS display binding required');
            // Match the pinned iOS winemetal single-display implementation.
            // These values describe its SDR display contract, not GPU work,
            // HDR support, native screen geometry or frame-rate capability.
            if(settings!==null&&!iosSettings.has(settings))throw Error('Owned iOS display preferences required');
            this.iosDisplaySettings=settings||new IOSDisplaySettings();this.iosDisplayQueries=true;
        }
        iosDisplayCall(op,param) {
            const result=this.channel.local(()=>{
                if(op===94||op===95) {
                    try{this.memory.read(param,8,E.WRITE);}catch(_){return W.NT.ACCESS_VIOLATION;}
                    this.memory.writeLoader(param,W.wordBytes(op===94?1n:0n));return W.NT.SUCCESS;
                }
                if(op===97) {
                    let target;
                    try {
                        target=new DataView(this.memory.read(param,16,E.READ).buffer).getBigUint64(8,true);
                        if(!target||target+8n>(1n<<64n))return W.NT.ACCESS_VIOLATION;
                        if(target<param+16n&&param<target+8n)return W.NT.INVALID_PARAMETER;
                        this.memory.read(target,8,E.WRITE);
                    }catch(_){return W.NT.ACCESS_VIOLATION;}
                    // Pinned TARGET_OS_IOS branch sets precisely these two
                    // SDR fields; no layer/native screen query is performed.
                    const bytes=new Uint8Array(8),v=new DataView(bytes.buffer);
                    v.setFloat32(0,1,true);v.setFloat32(4,1,true);
                    this.memory.writeLoader(target,bytes);return W.NT.SUCCESS;
                }
                if(op===99||op===100) {
                    let args,slot,metadata,bytes;
                    try {
                        args=new DataView(this.memory.read(param,op===99?32:24,E.READ).buffer);
                        slot=iosSettings.get(this.iosDisplaySettings)[args.getBigUint64(0,true)===1n?1:0];metadata=args.getBigUint64(16,true);
                        if(op===100)bytes=metadata?this.memory.read(metadata,28,E.READ):null;
                        else {
                            this.memory.read(param+24n,1,E.WRITE);
                            if(slot.version) {
                                if(!metadata||metadata+28n>(1n<<64n))return W.NT.ACCESS_VIOLATION;
                                if(metadata<param+32n&&param<metadata+28n)return W.NT.INVALID_PARAMETER;
                                this.memory.read(param+8n,4,E.WRITE);this.memory.read(metadata,28,E.WRITE);
                            }
                        }
                    }catch(_){return W.NT.ACCESS_VIOLATION;}
                    if(op===100) {
                        if(bytes){slot.metadata=bytes;slot.colorspace=args.getUint32(8,true);slot.version=BigInt.asUintN(64,slot.version+1n);}
                        else slot.version=0n;
                    }else {
                        if(slot.version){this.memory.writeLoader(metadata,slot.metadata);this.memory.writeLoader(param+8n,W.wordBytes(BigInt(slot.colorspace)).slice(0,4));}
                        this.memory.writeLoader(param+24n,[slot.version?1:0]);
                    }
                    return W.NT.SUCCESS;
                }
                let target;
                try {
                    const args=new DataView(this.memory.read(param,16,E.READ).buffer);target=args.getBigUint64(8,true);
                    if(!target||target+44n>(1n<<64n))return W.NT.ACCESS_VIOLATION;
                    if(target+32n<param+16n&&param<target+44n)return W.NT.INVALID_PARAMETER;
                    this.memory.read(target+32n,12,E.WRITE);
                }catch(_){return W.NT.ACCESS_VIOLATION;}
                const bytes=new Uint8Array(12),v=new DataView(bytes.buffer);v.setFloat32(0,1,true);v.setFloat32(4,1,true);v.setFloat32(8,0,true);
                // The original iOS branch writes only its three EDR fields.
                // Preserve caller-owned gamut values and every surrounding byte.
                this.memory.writeLoader(target+32n,bytes);return W.NT.SUCCESS;
            });
            this.calls.push({op,status:Number(result.registers[0]),kind:'ios-display'});return result;
        }
        plan(op,param) {
            if(op===36 || op===38) {
                const R=typeof module==='object'&&module.exports?require('./WindowsRenderCommands.js'):globalThis.PCWMTCommands;
                if(!R)throw Error('Copied Metal command adapter unavailable');
                return {...R.plan(this.memory,param,{blit:op===36}),bufferMappings:[]};
            }
            const layout=layouts.get(op);if(!layout)throw Error('Unimplemented Metal transfer operation '+op);
            const [size,offset,outBytes]=layout,bytes=this.memory.read(param,size,E.READ),v=new DataView(bytes.buffer),
                input=[{address:param,size}],output=outBytes?[{address:param+BigInt(offset),size:outBytes}]:[];
            for(const range of output)this.memory.read(range.address,range.size,E.WRITE);
            const bufferMappings=[];let bufferSnapshots,window;
            if(op===72) {
                const handle=v.getBigUint64(0,true),w=this.windowQuery(handle);
                if(!w||w.handle!==handle||![w.width,w.height].every(n=>Number.isInteger(n)&&n>=1&&n<=4096))
                    throw Error('Metal surface requires a live owned bounded window');
                window={handle:handle.toString(16).padStart(16,'0'),width:w.width,height:w.height};
            }
            if(op===70||op===71) {
                const address=v.getBigUint64(8,true);
                if(!address||address+40n>(1n<<64n)||(address<param+16n&&param<address+40n))throw Error('Invalid disjoint Metal layer properties');
                this.memory.read(address,40,E.READ|(op===71?E.WRITE:0));input.push({address,size:40});
                if(op===71)output.push({address,size:40});
            }
            if(op===60||op===61) {
                const address=v.getBigUint64(0,true),encoding=v.getBigUint64(8,true);
                if(!address||![1n,4n].includes(encoding))throw Error('Unsupported bounded Metal CString input');
                let length=0;
                for(;length<4096;length++) {
                    const at=address+BigInt(length);
                    if(at>=(1n<<64n))throw Error('Wrapping Metal CString input');
                    if(this.memory.read(at,1,E.READ)[0]===0){length++;break;}
                }
                if(!length||length>4096||this.memory.read(address+BigInt(length-1),1,E.READ)[0])throw Error('Unterminated bounded Metal CString input');
                if(address<param+24n&&param<address+BigInt(length))throw Error('Metal CString aliases arguments');
                input.push({address,size:length});
            }
            if(op===8) {
                const address=v.getBigUint64(8,true),length=v.getBigUint64(16,true);
                if(length>4096n || (length && (!address || address+length>(1n<<64n) ||
                   (address<param+40n && param<address+length))))throw Error('Invalid bounded Metal string destination');
                // Preserve bytes Foundation does not write, including tails
                // and the actual contents on an insufficient-size conversion.
                if(length) {
                    this.memory.read(address,Number(length),E.READ|E.WRITE);
                    input.push({address,size:Number(length)});output.push({address,size:Number(length)});
                }
            }
            if(op===91) {
                const count=v.getBigUint64(16,true),start=v.getBigUint64(8,true),address=v.getBigUint64(24,true);
                if(count>32n || start+count>0xffffffffffffffffn || (count && (!address || address+count*8n>(1n<<64n) ||
                   (address<param+40n && param<address+count*8n))))throw Error('Invalid bounded Metal log enumeration');
                // Nonempty logs are explicitly unsupported by this binding;
                // only the scalar count of an actually empty container writes.
                if(count){this.memory.read(address,Number(count*8n),E.READ|E.WRITE);input.push({address,size:Number(count*8n)});output.push({address,size:Number(count*8n)});}
            }
            const declaration=record=>({handle:record.handle.toString(16).padStart(16,'0'),
                mapping:record.mapping.toString(16).padStart(16,'0'),address:this.bufferAddress(record).toString(16).padStart(16,'0')});
            if((op===13 || op===14)&&this.copiedBuffers) {
                const command=v.getBigUint64(0,true);
                for(const w of this.writebacks.filter(w=>w.command===command)) {
                    if(!w.committed)throw Error('Uncommitted GPU readback');
                    const record=this.buffers.get(w.buffer);if(!record)throw Error('Retired GPU readback buffer');
                    const address=this.bufferAddress(record)+BigInt(w.offset),n=w.length;
                    if(input.some(r=>address<r.address+BigInt(r.size)&&r.address<address+BigInt(n)))throw Error('GPU readback aliases arguments');
                    this.memory.read(address,n,E.READ|E.WRITE);input.push({address,size:n});output.push({address,size:n});
                    if(record.mapping)bufferMappings.push(declaration(record));
                }
            }
            if(op===107) {
                if(!this.copiedBuffers)throw Error('Copied buffer updates require explicit mapping mode');
                const record=this.buffers.get(v.getBigUint64(0,true)),offset=v.getBigUint64(8,true),source=v.getBigUint64(16,true),n=v.getBigUint64(24,true);
                if(!record || !record.references || (!record.mapping&&!record.source) || offset>BigInt(record.length) || n>BigInt(record.length)-offset)
                {
                    this.calls.push({op,status:null,kind:'invalid-owned-buffer-update',
                        handle:v.getBigUint64(0,true).toString(16),offset:offset.toString(16),
                        source:source.toString(16),length:n.toString(16),
                        owner:record?{length:record.length,references:record.references,
                            mapping:record.mapping.toString(16),source:record.source.toString(16)}:null});
                    throw Error('Invalid owned Metal buffer update');
                }
                const address=this.bufferAddress(record)+offset;
                if(record.mapping)bufferMappings.push(declaration(record));
                if(n) {
                    if(!source || source+n>(1n<<64n) || (source<param+32n&&param<source+n) || (address<param+32n&&param<address+n))throw Error('Buffer update aliases its arguments');
                    this.memory.read(source,Number(n),E.READ);this.memory.read(address,Number(n),E.READ|E.WRITE);
                    input.push({address:source,size:Number(n)},{address,size:Number(n)});output.push({address,size:Number(n)});
                }
            }
            const commitRecords=op===12&&this.copiedBuffers?[...this.buffers.values()].filter(r=>(r.references||r.internalReferences)&&(r.mapping||r.source)):[];
            const compactCommit=commitRecords.reduce((n,r)=>n+r.length,0)>1024*1024;
            let nonzeroBytes=0;
            if(compactCommit)bufferSnapshots=[];
            for(const record of commitRecords) {
                if((!record.references&&!record.internalReferences)||(!record.mapping&&!record.source))continue;
                const address=this.bufferAddress(record),n=record.length;
                if(input.some(r=>address<r.address+BigInt(r.size)&&r.address<address+BigInt(n)))throw Error('Overlapping pre-commit buffer shadows');
                if(compactCommit) {
                    const chunks=[];
                    // The complete current shadow is represented. Omitted
                    // pages mean zero, never "keep the previous GPU bytes".
                    // Base64 avoids millions of NSNumber objects in native
                    // JSON for a large, mostly empty DXMT staging allocation.
                    for(let offset=0;offset<n;offset+=16384) {
                        const bytes=this.memory.read(address+BigInt(offset),Math.min(16384,n-offset),E.READ);
                        if(!bytes.some(b=>b!==0))continue;
                        if((nonzeroBytes+=bytes.length)>16*1024*1024)throw Error('Compact commit nonzero-byte budget exceeded');
                        const data=typeof Buffer!=='undefined'?Buffer.from(bytes).toString('base64'):btoa(String.fromCharCode(...bytes));
                        chunks.push({offset,data});
                    }
                    bufferSnapshots.push({handle:record.handle.toString(16).padStart(16,'0'),length:n,chunks});
                } else {this.memory.read(address,n,E.READ);input.push({address,size:n});}
                if(record.mapping)bufferMappings.push(declaration(record));
            }
            if(([24,49].includes(op) && v.getBigUint64(8,true)>0xffffffffn) || (op===51 && v.getBigUint64(8,true)>255n))
                throw Error('Metal device query argument exceeds native domain');
            if(op===114) {
                const address=v.getBigUint64(0,true),length=v.getBigUint64(8,true);
                if(!address || !length || length>16n*1024n*1024n)throw Error('Metal shader transfer budget');
                const n=Number(length);this.memory.read(address,n,E.READ);input.push({address,size:n});
            } else if(op===26) {
                const address=v.getBigUint64(8,true);if(!address)throw Error('NULL Metal function name');
                let size=0;
                for(;size<1024;size++)if(!this.memory.read(address+BigInt(size),1,E.READ)[0])break;
                if(!size || size===1024)throw Error('Invalid bounded Metal function name');
                input.push({address,size:size+1});
            } else if([18,19,20,21,22,32,29,34].includes(op)) {
                const address=v.getBigUint64(8,true),length=op===18 || op===19 || op===29?32:op===20?16:op===34?168:(op===21 || op===22)?48:664;
                if(!address || address+BigInt(length)>(1n<<64n) ||
                    (address<param+BigInt(size) && param<address+BigInt(length)))throw Error('Invalid disjoint Metal descriptor');
                this.memory.read(address,length,E.READ);input.push({address,size:length});
                if(op===21 || op===22){this.memory.read(address+36n,12,E.WRITE);output.push({address:address+36n,size:12});}
                if(op===19) {
                    this.memory.read(address+24n,8,E.WRITE);output.push({address:address+24n,size:8});
                }
                if(op===18) {
                    const buffer=new DataView(this.memory.read(address,32,E.READ).buffer),bytes=buffer.getBigUint64(0,true),source=buffer.getBigUint64(16,true),options=buffer.getBigUint64(8,true),mapped=this.copiedBuffers&&!source&&!(options&0x30n);
                    if(!bytes || bytes>(!source&&this.copiedBuffers?64n*1024n*1024n:8n*1024n*1024n) || (!source&&!this.copiedBuffers) || source+bytes>(1n<<64n) ||
                        (source&&(options&0x30n)!==0n) ||
                        (source && ((source<param+BigInt(size) && param<source+bytes) || (source<address+32n && address<source+bytes))))
                        throw Error('Metal buffer requires bounded disjoint guest backing');
                    this.memory.read(address+(mapped?16n:24n),mapped?16:8,E.WRITE);output.push({address:address+(mapped?16n:24n),size:mapped?16:8});
                    if(source){this.memory.read(source,Number(bytes),E.READ);input.push({address:source,size:Number(bytes)});}
                }
            }
            if(input.length>16)throw Error('Pre-commit buffer range budget exceeded');
            return {input,output,bufferMappings,...(bufferSnapshots?{bufferSnapshots}:{}),...(window?{window}:{})};
        }
        readBufferStates(records) {
            if(!Array.isArray(records)||records.length>1024)throw Error('Invalid native buffer ownership inventory');
            const next=new Map(),mappings=new Set(),word=value=>{if(typeof value!=='string'||! /^[0-9a-f]{16}$/.test(value))throw Error('Invalid buffer identity');return BigInt('0x'+value);};
            for(const r of records) {
                const handle=word(r.handle),source=word(r.source),mapping=word(r.mapping);
                if((handle>>56n)!==0x4dn || next.has(handle) || (mapping&&((mapping>>56n)!==0x43n || (mapping&4095n) || mappings.has(mapping))) || (source&&mapping) ||
                    !Number.isSafeInteger(r.length)||r.length<1||r.length>(source?8*1024*1024:64*1024*1024)||
                    (source&&source+BigInt(r.length)>(1n<<64n)) ||
                    ![r.references,r.internalReferences].every(n=>Number.isInteger(n)&&n>=0&&n<=65536))throw Error('Invalid native buffer record');
                const old=this.buffers.get(handle);
                if(old&&(old.source!==source||old.mapping!==mapping||old.length!==r.length))throw Error('Native buffer owner changed');
                next.set(handle,{...old,handle,source,mapping,length:r.length,references:r.references,internalReferences:r.internalReferences});
                if(mapping)mappings.add(mapping);
            }
            return next;
        }
        readWritebackStates(records,buffers) {
            if(!Array.isArray(records)||records.length>256)throw Error('Invalid native GPU writeback inventory');
            const seen=new Set(),word=v=>{if(typeof v!=='string'||!/^[0-9a-f]{16}$/.test(v))throw Error('Invalid writeback identity');return BigInt('0x'+v);};
            return records.map(r=>{
                const command=word(r.command),buffer=word(r.buffer),record=buffers.get(buffer),key=r.command+':'+r.buffer;
                if((command>>56n)!==0x4dn || !record || !record.internalReferences || seen.has(key) ||
                   !Number.isSafeInteger(r.offset)||r.offset<0||!Number.isSafeInteger(r.length)||r.length<1||
                   r.offset>record.length||r.length>record.length-r.offset||![0,1].includes(r.committed))throw Error('Invalid owned writeback range');
                seen.add(key);return {command,buffer,offset:r.offset,length:r.length,committed:r.committed};
            });
        }
        async bufferCall(op,param,plan) {
            const context=this.memory.saveContext(),outputs=plan.output.map(r=>this.memory.read(r.address,r.size));
            let next=null,allocation=null,writebacks=null;
            const result=await this.channel.invoke(async request=>{
                const reply=await this.transport({...request,bufferMappings:plan.bufferMappings,
                    ...(plan.bufferSnapshots?{bufferSnapshots:plan.bufferSnapshots}:{}),...(plan.window?{window:plan.window}:{})});
                // Validate the ordinary envelope before trusting auxiliary owners.
                if(reply?.version!==1||reply.id!==request.id||reply.handled!==true||!Array.isArray(reply.output)||reply.output.length!==request.output.length)
                    throw Error('Invalid copied buffer reply');
                next=this.readBufferStates(reply.bufferStates);
                writebacks=this.readWritebackStates(reply.writebackStates,next);
                const added=[...next.values()].filter(r=>!this.buffers.has(r.handle));
                if(added.length && (op!==18||reply.result!=='0000000000000000'||added.length!==1))throw Error('Unrequested native buffer owner');
                if(added.length) {
                    const record=added[0],out=reply.output[0];
                    if(!out||out.address!==request.output[0].address||!Array.isArray(out.bytes)||out.bytes.length!==8||
                        !out.bytes.every(x=>Number.isInteger(x)&&x>=0&&x<=255)||new DataView(Uint8Array.from(out.bytes).buffer).getBigUint64(0,true)!==record.handle)
                        throw Error('Buffer handle differs from inventory');
                    if(record.mapping) {
                        const desc=reply.output[1],original=new DataView(this.memory.read(plan.input[1].address,32).buffer),length=original.getBigUint64(0,true);
                        if(!desc||desc.address!==request.output[1].address||!Array.isArray(desc.bytes)||desc.bytes.length!==16||
                            !desc.bytes.every(x=>Number.isInteger(x)&&x>=0&&x<=255)||new DataView(Uint8Array.from(desc.bytes).buffer).getBigUint64(0,true)!==record.mapping||
                            record.length!==Number((length+16383n)&~16383n)||original.getBigUint64(16,true)!==0n)throw Error('Invalid native shared-buffer publication');
                        record.base=this.memory.vmManager.choose(0n,BigInt(record.length));allocation=record;
                        return {...reply,output:[out,{...desc,bytes:[...W.wordBytes(record.base),...desc.bytes.slice(8)]}]};
                    }
                }
                return reply;
            },plan);
            try {
                if(allocation) {
                    const vm=this.memory.vmManager,a=vm.allocate(allocation.base,BigInt(allocation.length),0x3000,4);
                    allocation.size=a.size;allocation.reservation=vm.find(a.base,a.base);
                }
                for(const [handle,old] of this.buffers)if(!next.has(handle)&&old.mapping)this.dropBuffer(old);
                this.buffers=next;this.writebacks=writebacks;
            } catch(error) {
                if(allocation?.reservation)this.dropBuffer(allocation);
                plan.output.forEach((r,i)=>this.memory.writeLoader(r.address,outputs[i]));this.memory.restoreContext(context);throw error;
            }
            return result;
        }
        dropBuffer(record) {
            const vm=this.memory.vmManager;if(vm.find(record.base,record.base)!==record.reservation)throw Error('Metal shadow owner changed at cleanup');
            if(this.memory.mappings.some(m=>m.base<record.base+record.size&&record.base<m.base+BigInt(m.size)&&m.owner!==record.reservation))throw Error('Foreign mapping in Metal shadow');
            this.memory.unmapRange(record.base,Number(record.size),true);vm.reservations.splice(vm.reservations.indexOf(record.reservation),1);vm.reservedBytes-=Number(record.size);
        }
        async call() {
            if(this.closed)throw Error('Metal service is closed');
            const state=this.memory.state(),token=state.registers[10],op=Number(state.registers[2]&0xffffffffn),param=state.registers[8];
            if(token!==TOKEN)throw Error('Unregistered Metal module token');
            if(op>=62&&op<=65)return this.unavailableHUDCall(op,param);
            if(this.iosDisplayQueries&&[94,95,96,97,99,100].includes(op))return this.iosDisplayCall(op,param);
            if(this.shaders && [74,75,76,77,78,79,80,88].includes(op)) {
                const result=await this.shaders.call();this.calls.push({op,status:Number(result.registers[0])});return result;
            }
            if([108,109,110].includes(op))return this.listenerCall(op,param);
            const plan=this.plan(op,param),result=this.copiedBuffers?await this.bufferCall(op,param,plan):
                await this.channel.invoke(request=>this.transport({...request,...(plan.window?{window:plan.window}:{})}),plan);
            this.calls.push({op,status:Number(result.registers[0])});return result;
        }
        unavailableHUDCall(op,param) {
            // Public-API-only provider has no developer HUD. Never look up
            // Apple's private class or invent a HUD object. Original DXMT
            // thunks consume NULL/false and continue their ordinary fallback.
            const result=this.channel.local(()=>{
                const size=op===62?8:op===63?32:op===64?24:16;
                try {
                    const bytes=this.memory.read(param,size,E.READ),v=new DataView(bytes.buffer);
                    if(op!==62&&v.getBigUint64(0,true))return W.NT.INVALID_HANDLE;
                    if(op===62||op===63) {
                        const at=param+BigInt(op===62?0:24);
                        this.memory.read(at,8,E.WRITE);this.memory.writeLoader(at,W.wordBytes(0n));
                    }
                } catch(_){return W.NT.ACCESS_VIOLATION;}
                return W.NT.NOT_SUPPORTED;
            });
            this.calls.push({op,status:Number(result.registers[0]),kind:'unavailable-developer-hud'});return result;
        }
        listenerCall(op,param) {
            const scheduler=this.scheduler();let park=null;
            const result=this.channel.local(()=> {
                if(!scheduler || !scheduler.running || !scheduler.current)return W.NT.NOT_SUPPORTED;
                try {
                    if(op===108) {
                        this.memory.read(param,8,E.WRITE);
                        if(this.listeners.size>=16 || listenerSerial>0x00ffffffffffffffn) {
                            this.memory.writeLoader(param,W.wordBytes(0n));return W.NT.NO_MEMORY;
                        }
                        const handle=0x4c00000000000000n|listenerSerial;
                        this.memory.writeLoader(param,W.wordBytes(handle));listenerSerial++;
                        this.listeners.set(handle,{thread:null});return W.NT.SUCCESS;
                    }
                    const handle=new DataView(this.memory.read(param,8,E.READ).buffer).getBigUint64(0,true);
                    if(!handle)return W.NT.SUCCESS;
                    const listener=this.listeners.get(handle);if(!listener)return W.NT.INVALID_HANDLE;
                    if(op===109) {
                        if(listener.thread)return W.NT.SUCCESS;
                        const t=scheduler.current;
                        if(t.state!=='ready' || t.wait)return W.NT.INVALID_PARAMETER;
                        listener.thread=t;park=t;return W.NT.SUCCESS;
                    }
                    const t=listener.thread;
                    if(t && t.state==='waiting' && t.wait?.metalListener===handle) {t.wait=null;t.state='ready';}
                    this.listeners.delete(handle);return W.NT.SUCCESS;
                } catch(error) {
                    // Only guest range faults become NTSTATUS. Internal
                    // lifecycle defects must remain explicit failures.
                    try{this.memory.read(param,8,op===108?E.WRITE:E.READ);}catch(_){return W.NT.ACCESS_VIOLATION;}
                    throw error;
                }
            });
            this.calls.push({op,status:Number(result.registers[0])});
            if(park) {
                // Advance only the completed Unix call. Save the waiting
                // thread at its real return instruction; destroy resumes it.
                const handle=[...this.listeners].find(([,l])=>l.thread===park)[0];
                park.wait={objects:[],all:false,time:{relative:Infinity},delay:true,metalListener:handle};
                park.state='waiting';return {schedulerAction:'blocked'};
            }
            return result;
        }
        close(){this.memory.assertMutable();if(this.shaders)this.shaders.close();for(const record of this.buffers.values())if(record.mapping)this.dropBuffer(record);this.buffers.clear();this.writebacks=[];this.listeners.clear();this.iosDisplaySettings=null;this.iosDisplayQueries=false;this.closed=true;}
    }
    return {MetalServices,TOKEN,IOSDisplaySettings};
});
