/* Authored PE admission/backing tests only. No guest CPU, GPU or game runs.
 * Node may receive an isolated engine-root directory as its first argument.
 * The combined qualification harness also exercises this authored admission
 * path. This suite itself executes no guest CPU or graphics workload. */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    let W,P;
    if(node) {
        const path=require('path'),directory=(require.main===module && process.argv[2]) || path.join(__dirname,'../PCGameRuntime/WebKitGuestEngine');
        W=require(path.resolve(directory,'WindowsRuntime.js'));
        P=require(path.resolve(directory,'WindowsProcess.js'));
    } else {W=root.PCWindowsWasm;P=root.PCWindowsProcess;}
    const api=factory(W,P);
    if(node) {
        module.exports=api;
        if(require.main===module) {
            const report=api.run();process.stdout.write(JSON.stringify(report)+'\n');
            if(!report.passed)process.exitCode=1;
        }
    } else root.PCWebKitLargeImageAdmissionTests=api;
})(globalThis,function(W,P) {
    'use strict';
    const PAGE=4096,MIB=1024*1024,DEFAULT=16*MIB,EXPLICIT=32*MIB,BASE=0x140000000n;
    // One original section, no imports/exports/TLS, no executable invocation.
    function image({rawLength=2048,virtualBytes=PAGE,imageBytes=null,base=BASE}={}) {
        const bytes=new Uint8Array(rawLength),v=new DataView(bytes.buffer),o=0x98,s=o+240;
        v.setUint16(0,0x5a4d,true);v.setUint32(60,0x80,true);v.setUint32(0x80,0x4550,true);
        v.setUint16(0x84,0x8664,true);v.setUint16(0x86,1,true);v.setUint16(0x94,240,true);
        v.setUint16(0x96,0x22,true);v.setUint16(o,0x20b,true);v.setUint32(o+16,PAGE,true);
        v.setBigUint64(o+24,base,true);v.setUint32(o+32,PAGE,true);v.setUint32(o+36,512,true);
        const rawSize=rawLength-1024,sectionSize=Math.ceil(Math.max(virtualBytes,rawSize)/PAGE)*PAGE;
        v.setUint32(o+56,imageBytes===null?PAGE+sectionSize:imageBytes,true);
        v.setUint32(o+60,1024,true);v.setUint32(o+108,16,true);
        bytes.set(new TextEncoder().encode('.text'),s);
        v.setUint32(s+8,virtualBytes,true);v.setUint32(s+12,PAGE,true);
        v.setUint32(s+16,rawSize,true);v.setUint32(s+20,1024,true);v.setUint32(s+36,0x60000020,true);
        bytes[1024]=0xc3;bytes[rawLength-1]=0x5a;return bytes;
    }
    function run() {
        let checks=0;const failures=[],groups=[];
        const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
        const reject=(body,message,fragment=null)=> {
            let error;try{body();}catch(e){error=e;}
            check(!!error && (!fragment || String(error).includes(fragment)),message);
        };
        const group=(name,body)=> {
            const before=checks;try{body();}catch(e){failures.push({group:name,error:String(e),stack:e.stack});}
            groups.push({name,checks:checks-before});
        };
        const makeProcess=(bytes,options={})=>new P.WindowsProcess({modules:[{name:'large.exe',bytes}],main:'large.exe',...options});
        group('default admission remains unchanged and explicit budgets are bounded',()=> {
            check(typeof W.imageByteLimit==='function' && typeof W.copyImageBytes==='function','Budget helpers exist only in the reviewed proposal');
            check(W.imageByteLimit()===DEFAULT,'Default image admission is exactly 16 MiB');
            for(const budget of [PAGE,DEFAULT,EXPLICIT,256*MIB])check(W.imageByteLimit(budget)===budget,'Page-aligned explicit image budget accepted');
            for(const budget of [0,PAGE-1,PAGE+1,DEFAULT+1,256*MIB+PAGE,-PAGE,1.5,NaN,Infinity,'33554432',32n,null]) {
                reject(()=>new W.PortableImage(image(),{maximumImageBytes:budget}),'Invalid image budget rejected');
                reject(()=>makeProcess(image(),{maximumImageBytes:budget}),'Invalid process image budget rejected');
            }
            const small=new W.PortableImage(image());check(small.maximumImageBytes===DEFAULT && small.size===2*PAGE,'Default small image preserves real metadata');
            const bounded=image({virtualBytes:DEFAULT-PAGE});
            check(new W.PortableImage(bounded).size===DEFAULT,'Exact default virtual limit remains admitted');
            reject(()=>new W.PortableImage(image({virtualBytes:DEFAULT})),'One page beyond default virtual limit is rejected');
        });
        group('raw admission is checked before copying or consuming an iterator',()=> {
            const oversized=[];oversized.length=DEFAULT+1;let indexed=0,iterated=0;
            Object.defineProperty(oversized,0,{get(){indexed++;return 0x4d;}});
            oversized[Symbol.iterator]=()=>{iterated++;throw Error('Unexpected source iteration');};
            reject(()=>new W.PortableImage(oversized),'Oversized raw PortableImage input rejected');
            reject(()=>makeProcess(oversized),'Oversized process source rejected');
            check(indexed===0 && iterated===0,'Oversized inputs are never indexed or iterated');
            const fake={length:1024,[Symbol.iterator](){iterated++;throw Error('Unexpected iterable');}};
            for(const input of [fake,null,undefined,new ArrayBuffer(1024),new DataView(new ArrayBuffer(1024)),new Uint16Array(1024),[]])
                reject(()=>new W.PortableImage(input),'Unsupported or too-short raw input rejected');
            check(iterated===0,'Arbitrary iterable cannot bypass fixed-capacity input admission');
            const original=image(),array=Array.from(original);array[Symbol.iterator]=()=>{iterated++;throw Error('Unexpected byte iterator');};
            const admitted=new W.PortableImage(array);
            check(admitted.bytes.length===original.length && admitted.bytes[1024]===0xc3 && iterated===0,
                'Valid byte-array input uses its bounded indexed data');
        });
        group('larger authored raw and virtual images require explicit admission',()=> {
            const bytes=image({rawLength:DEFAULT+PAGE,virtualBytes:DEFAULT});
            reject(()=>new W.PortableImage(bytes),'Larger raw image is rejected by default');
            reject(()=>makeProcess(bytes),'Larger process source is rejected by default');
            const admitted=new W.PortableImage(bytes,{maximumImageBytes:EXPLICIT});
            check(admitted.bytes.length===DEFAULT+PAGE && admitted.size===DEFAULT+2*PAGE,'Explicit larger raw and virtual image retains exact sizes');
            bytes[1024]=0x90;
            check(admitted.bytes[1024]===0xc3,'Admitted image owns an independent source copy');
            const moved=admitted.relocated(BASE);
            check(moved.maximumImageBytes===EXPLICIT && moved.size===admitted.size && moved.bytes!==admitted.bytes,
                'Relocation copy retains explicit admission and independent bytes');
            const sparse=new W.PortableImage(image({virtualBytes:17*MIB}),{maximumImageBytes:EXPLICIT});
            check(sparse.bytes.length===2048 && sparse.sections[0].size===17*MIB && sparse.size===17*MIB+PAGE,
                'Large zero-fill metadata is distinct from raw size');
            const relocationBytes=image({virtualBytes:17*MIB}),r=new DataView(relocationBytes.buffer);
            r.setUint32(0x98+112+5*8,0x1100,true);r.setUint32(0x98+116+5*8,12,true);
            r.setUint32(0x500,PAGE,true);r.setUint32(0x504,12,true);r.setUint16(0x508,0xa080,true);
            r.setBigUint64(0x480,BASE+0x1234n,true);
            const relocated=new W.PortableImage(relocationBytes,{maximumImageBytes:EXPLICIT}).relocated(BASE+65536n);
            check(relocated.maximumImageBytes===EXPLICIT && relocated.relocationCount===1 &&
                new DataView(relocated.bytes.buffer).getBigUint64(0x480,true)===BASE+65536n+0x1234n,
                'Actual large-image DIR64 relocation preserves explicit admission');
            check(r.getBigUint64(0x480,true)===BASE+0x1234n,'Relocation cannot modify its caller-owned raw image');
            check(new W.PortableImage(image({virtualBytes:256*MIB-PAGE}),{maximumImageBytes:256*MIB}).size===256*MIB,
                'Maximum explicit image size is parsed without allocating virtual backing');
            reject(()=>new W.PortableImage(image({virtualBytes:256*MIB}),{maximumImageBytes:256*MIB}),
                'One page beyond maximum explicit image size fails');
        });
        group('larger admission preserves truncation, section and address checks',()=> {
            const original=image({virtualBytes:17*MIB}),s=0x188,o=0x98;
            const malformed=[
                [s+20,32,0xffffffff],[s+16,32,0x1000],[s+8,32,32*MIB],[s+12,32,PAGE+1],
                [o+56,32,17*MIB+PAGE+1],[o+56,32,2*PAGE],[o+32,32,8192],
                [o+16,32,17*MIB+PAGE],[o+60,32,original.length+PAGE],[s+36,32,0x40000040]
            ];
            for(const [offset,width,value] of malformed) {
                const bytes=original.slice(),v=new DataView(bytes.buffer);v.setUint32(offset,value,true);
                reject(()=>new W.PortableImage(bytes,{maximumImageBytes:EXPLICIT}),'Malformed larger image fails original layout checks');
            }
            reject(()=>new W.PortableImage(original.slice(0,1025),{maximumImageBytes:EXPLICIT}),
                'Truncated initialized bytes still fail under explicit larger budget');
            reject(()=>new W.PortableImage(image({virtualBytes:17*MIB,base:(1n<<64n)-65536n}),{maximumImageBytes:EXPLICIT}),
                'Preferred image address overflow fails before mapping');
            const admitted=new W.PortableImage(original,{maximumImageBytes:EXPLICIT});
            for(const base of [0n,BASE+1n,(1n<<64n)-65536n])reject(()=>admitted.relocated(base),'Invalid relocated load address rejected');
        });
        group('process load propagates the explicit limit and owns source data',()=> {
            const bytes=image({virtualBytes:17*MIB}),p=makeProcess(bytes,{maximumImageBytes:EXPLICIT,maximumPages:384});
            bytes[1024]=0x90;
            try {
                const loaded=p.load('large.exe');
                check(loaded.image.maximumImageBytes===EXPLICIT && loaded.image.bytes[1024]===0xc3,'Process load uses explicit limit and owned original data');
                p.prepare();
                check(p.state==='prepared' && p.memory.maximumBytes===24*MIB,'Explicit image admission does not increase the separate VM budget');
                const base=loaded.image.base;
                check(p.memory.read(base+BigInt(PAGE),1)[0]===0xc3,'Prepared image maps actual original entry bytes without execution');
                check(p.memory.read(base+BigInt(PAGE+17*MIB-1),1)[0]===0,'Large authored virtual tail is genuinely zero-filled');
            } finally {p.close();}
            check(p.memory.mappings.length===0 && p.memory.usage().mappedBytes===0,'Process cleanup frees all admitted backing');
        });
        group('aggregate process backing preflight rejects before mapping or growth',()=> {
            const p=makeProcess(image({virtualBytes:17*MIB}),{maximumImageBytes:EXPLICIT,maximumPages:128});
            const initial=p.memory.memory.buffer.byteLength;let mapCalled=false;
            p.memory.mapMany=()=>{mapCalled=true;throw Error('Unexpected mapping call');};
            reject(()=>p.prepare(),'Per-image admission cannot override the 8 MiB process VM budget','backing exceeds');
            check(!mapCalled && p.state==='failed' && !p.memory.mappings.length && p.memory.memory.buffer.byteLength===initial,
                'Too-large backing fails before any mapping publication or Wasm growth');p.close();
            // Image backing fits alone; fixed process structures must also fit.
            const small=makeProcess(image({virtualBytes:124*65536-PAGE}),{maximumPages:126});
            check(small.memory.next+124*65536<=small.memory.maximumBytes,
                'Authored image alone genuinely fits the existing linear backing budget');
            let smallMapped=false;small.memory.mapMany=()=>{smallMapped=true;throw Error('Unexpected mapping call');};
            reject(()=>small.prepare(),'Image and environment combined must fit the process budget','backing exceeds');
            check(!smallMapped && !small.memory.mappings.length,'Startup structure overhead is included before mapping');small.close();
        });
        return {passed:failures.length===0,checks,groups,failures,
            scope:'Authored bounded PE admission and owned process backing only',
            defaultMaximumImageBytes:DEFAULT,largestExplicitMaximumImageBytes:256*MIB,
            nativeExecutableAllocation:false,guestCPUExecuted:false,graphicsIntegrated:false,
            physicalIPhoneTested:false,gtaVTested:false,fpsMeasured:false};
    }
    return {run};
});
