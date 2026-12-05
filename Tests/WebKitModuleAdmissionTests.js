/* Authored bounded module admission, loader layout, TLS and owned cleanup. */
(function(root,factory) {
 const node=typeof module==='object' && module.exports;
 const directory=node?((require.main===module&&process.argv[2])||require('path').join(__dirname,'../PCGameRuntime/WebKitGuestEngine')):null;
 const api=factory(node?require(require('path').resolve(directory,'WindowsProcess.js')):root.PCWindowsProcess,
  node?require(require('path').resolve(directory,'X64Wasm.js')):root.PCX64Wasm,
  node?require(require('path').resolve(directory,'WindowsThreads.js')):root.PCWindowsThreads);
 if(node){module.exports=api;if(require.main===module){const r=api.run();process.stdout.write(JSON.stringify(r)+'\n');if(!r.passed)process.exitCode=1;}}
 else root.PCModuleAdmissionTests=api;
})(globalThis,function(P,E,T){'use strict';function run(){
const PAGE=4096,MIB=1048576,ENV=0x73000000n;
function fixture(i,{tls=false,longName=false}={}) {
 const name=i===0?'main.exe':(longName?'a'.repeat(110)+String(i):'module'+i)+'.dll',bytes=new Uint8Array(2048),v=new DataView(bytes.buffer),base=0x180000000n+BigInt(i)*65536n,o=0x98,s=o+240;
 v.setUint16(0,0x5a4d,true);v.setUint32(60,0x80,true);v.setUint32(0x80,0x4550,true);v.setUint16(0x84,0x8664,true);v.setUint16(0x86,1,true);
 v.setUint16(0x94,240,true);v.setUint16(0x96,i?0x2022:0x22,true);v.setUint16(o,0x20b,true);v.setUint32(o+16,i?0:PAGE,true);v.setBigUint64(o+24,base,true);
 v.setUint32(o+32,PAGE,true);v.setUint32(o+36,512,true);v.setUint32(o+56,2*PAGE,true);v.setUint32(o+60,1024,true);v.setUint32(o+108,16,true);
 v.setUint32(s+8,PAGE,true);v.setUint32(s+12,PAGE,true);v.setUint32(s+16,1024,true);v.setUint32(s+20,1024,true);v.setUint32(s+36,0xe0000020,true);bytes[1024]=0xc3;
 if(tls) {
  v.setUint32(o+112+9*8,0x1100,true);v.setUint32(o+116+9*8,40,true);
  v.setBigUint64(1280,base+0x1180n,true);v.setBigUint64(1288,base+0x1184n,true);v.setBigUint64(1296,base+0x1200n,true);v.setUint32(1312,12,true);
  bytes.set([i&255,0x41,0x42,0x43],1408);
 }
 return {name,bytes};
}
let checks=0;const failures=[],groups=[];
function check(ok,message){checks++;if(!ok)throw Error(message);}
function rejected(body,message,fragment=null){let error;try{body();}catch(e){error=e;}check(error && (!fragment||String(error).includes(fragment)),message);}
function group(name,body){const before=checks;try{body();}catch(e){failures.push({group:name,error:String(e),stack:e.stack});}groups.push({name,checks:checks-before});}
function make(count,opts={}){const modules=Array.from({length:count},(_,i)=>fixture(i,opts));return {modules,p:new P.WindowsProcess({modules,main:'main.exe',preload:modules.slice(1).map(x=>x.name),maximumModules:count,maximumPages:128,...(count>32?{moduleAdmissionLimit:128}:{}),...opts})};}
function u64(p,a){return new DataView(p.memory.read(a,8).buffer).getBigUint64(0,true);}
function u16(p,a){return new DataView(p.memory.read(a,2).buffer).getUint16(0,true);}
group('explicit expansion preserves default admission limits',()=>{
 check(new P.WindowsProcess({modules:[fixture(0)],main:'main.exe'}).maximumModules===8,'Default eight-module mode remains');
 for(const limit of [0,8,64,129,128.5,'128',null])rejected(()=>make(1,{moduleAdmissionLimit:limit}),'Invalid explicit admission cap rejected');
 for(const max of [0,33,129,1.5])rejected(()=>new P.WindowsProcess({modules:[fixture(0)],main:'main.exe',maximumModules:max}),'Default cap rejects invalid or expanded count');
 rejected(()=>make(129),'Explicit expansion remains capped at 128');
 rejected(()=>make(33,{moduleAdmissionLimit:32}),'Expanded collection requires coordinator opt-in');
});
group('all reciprocal LDR lists remain owned and disjoint through 128 modules',()=>{
 for(const count of [8,32,33,85,86,128]) {
  const {p,modules}=make(count,{longName:true});try {
   p.prepare();const expected=count<=8?65536:Math.max(131072,Math.ceil((0x10000+count*0x300)/PAGE)*PAGE);
   check(p.environmentBytes===expected,'ENV is exactly bounded and page-rounded');
   const env=p.memory.mappings.find(m=>m.base===ENV);check(env && env.size===expected,'Actual ENV mapping matches aggregate preflight');
   check(p.sourceBytes===count*2048 && p.sources.size===count && p.modules.size===count,'Owned source sum and admitted modules are exact');
   for(let list=0;list<3;list++) {
    const head=ENV+0x1010n+BigInt(list*16),seen=new Set();let previous=head,at=u64(p,head);
    while(at!==head) {
     check(!seen.has(at) && seen.size<count,'LDR traversal stays bounded without cycles');seen.add(at);
     check(u64(p,at+8n)===previous,'Forward loader link has an exact reciprocal backlink');
     const entry=at-BigInt(list*16),index=Number((entry-(ENV+BigInt(count>8?0x10000:0x5000)))/0x300n);
     check(index>=0 && index<count && entry+0x300n<=ENV+BigInt(expected),'Loader record fits its exclusive arena');
     const length=u16(p,entry+0x58n),text=p.memory.read(u64(p,entry+0x60n),length);
     check(new TextDecoder('utf-16le').decode(text)===modules[index].name,'Long owned module name survives separate record storage');
     check(u64(p,entry+0x30n)===0x180000000n+BigInt(index)*65536n,'LDR image identity matches its authored image');
     previous=at;at=u64(p,at);
    }
    check(seen.size===count && u64(p,head+8n)===previous,'Full list closes with exact count and reciprocal tail');
   }
   check(new TextDecoder('utf-16le').decode(p.memory.read(ENV+0x8000n,22))==='C:\\main.exe','LDR storage never overlaps process path');
   check(u64(p,ENV+0xb000n)===(1n<<64n)-1n,'Expanded records preserve fast-PEB lock');
  } finally {p.close();}
  check(!p.sources.size && !p.modules.size && !p.memory.mappings.length && p.sourceBytes===0,'Close retires raw sources, records and guest maps');
 }
});
group('128 static TLS slots fit main and private thread vector storage',()=>{
 const {p}=make(128,{tls:true});try {
  p.prepare();let index=0;
  for(const r of p.order) {
   check(r.tls.index===index,'Static TLS indices are unique and below 128');
   const target=u64(p,ENV+0x3000n+BigInt(index)*8n);
   check(target===0x74000000n+BigInt(r.tls.offset),'Main static TLS pointer stays in dedicated vector');
   check(p.memory.read(target,4)[0]===index && p.memory.read(target+4n,12).every(x=>x===0),'TLS template and zero-fill are real');index++;
  }
  check(u64(p,ENV+0x20n)===ENV+0x4000n,'TLS vector does not overlap process parameters');
  const scheduler=new T.WindowsScheduler(p),thread=scheduler.create(p.modules.get(p.main).image.base+4096n,0n,{suspended:true});p.scheduler=scheduler;
  const vector=u64(p,thread.teb+0x58n);
  for(const r of p.order) {
   const target=u64(p,vector+BigInt(r.tls.index)*8n);
   check(target!==u64(p,ENV+0x3000n+BigInt(r.tls.index)*8n),'Thread TLS allocation is private');
   check(p.memory.read(target,4)[0]===r.tls.index,'Thread vector preserves all 128 original templates');
  }
 } finally {p.close();}
});
group('aggregate source validation happens before any copy',()=>{
 for(const limit of [0,PAGE-1,PAGE+1,512*MIB+PAGE,-PAGE,NaN,Infinity,'134217728',128n,null])
  rejected(()=>make(1,{maximumSourceBytes:limit}),'Invalid aggregate raw budget fails');
 let indexed=0,iterated=0;
 const sparse=[];sparse.length=64*MIB;Object.defineProperty(sparse,0,{get(){indexed++;return 0x4d;}});sparse[Symbol.iterator]=()=>{iterated++;throw Error('Iterator called');};
 rejected(()=>new P.WindowsProcess({modules:[{name:'main.exe',bytes:sparse},{name:'a.dll',bytes:sparse},{name:'b.dll',bytes:sparse}],main:'main.exe',maximumImageBytes:256*MIB}),
  'Default aggregate source limit cannot become image limit times module count','Aggregate owned source');
 check(indexed===0 && iterated===0,'Entire raw-sum failure precedes source reads or iteration');
 rejected(()=>new P.WindowsProcess({modules:[{name:'main.exe',bytes:sparse},{name:'MAIN.EXE',bytes:sparse}],main:'main.exe',maximumImageBytes:256*MIB}),
  'Duplicate ownership rejected before any copies','Duplicate module');
 check(indexed===0 && iterated===0,'Duplicate identity also precedes source reads');
 const {p,modules}=make(2,{maximumSourceBytes:PAGE});modules[0].bytes[1024]=0x90;
 check(p.sources.get('main.exe')[1024]===0xc3 && p.sourceBytes===PAGE,'Exact total raw budget is admitted with independent source ownership');p.close();
 rejected(()=>make(3,{maximumSourceBytes:PAGE}),'One source beyond aggregate raw budget fails','Aggregate owned source');
 const volatile=fixture(0).bytes;let lengthReads=0;
 Object.defineProperty(volatile,'length',{get(){lengthReads++;return lengthReads===1?2048:256*MIB;}});
 const stable=new P.WindowsProcess({modules:[{name:'main.exe',bytes:volatile}],main:'main.exe',maximumImageBytes:256*MIB,maximumSourceBytes:PAGE});
 check(lengthReads===1 && stable.sources.get('main.exe').length===2048 && stable.sourceBytes===2048,
  'Mutable public typed-array length cannot enlarge the already admitted allocation');stable.close();

});
group('expanded backing admission still enforces Wasm budget before publication',()=>{
 const {p}=make(128,{maximumPages:8});const initial=p.memory.memory.buffer.byteLength;let called=false;
 p.memory.mapMany=()=>{called=true;throw Error('Unexpected publication');};
 rejected(()=>p.prepare(),'Expanded images and enlarged ENV cannot exceed process VM budget','backing exceeds');
 check(!called && p.state==='failed' && !p.memory.mappings.length && p.memory.memory.buffer.byteLength===initial,'Failed expanded admission is atomic before maps and growth');p.close();
});
group('relocatable DLL placement crosses large occupied image extents',()=>{
 const main=fixture(0),dll=fixture(1),mv=new DataView(main.bytes.buffer),dv=new DataView(dll.bytes.buffer),o=0x98,s=o+240;
 // Real PE metadata: a large zero-fill main image and a DIR64-capable DLL
 // with an empty relocation block. No guest mappings or execution needed.
 mv.setUint32(o+56,80*MIB+PAGE,true);mv.setUint32(s+8,80*MIB,true);
 dv.setBigUint64(o+24,0x180000000n,true);dv.setUint32(o+112+5*8,0x1100,true);dv.setUint32(o+116+5*8,8,true);
 dv.setUint32(1280,0x1000,true);dv.setUint32(1284,8,true);
 const p=new P.WindowsProcess({modules:[main,dll],main:main.name,maximumImageBytes:128*MIB});
 try {
  const a=p.load(main.name),b=p.load(dll.name),end=(a.image.base+BigInt(a.image.mappedSize)+65535n)&~65535n;
  check(b.image.base===end,'Actual relocated PE uses the earliest aligned slot after an 80 MiB owner');
  check(b.image.base-a.image.base>64n*BigInt(MIB),'Placement is not limited to the old 64 MiB scan span');
  check(b.image.preferredBase===0x180000000n&&!p.memory.mappings.length,'Original preferred address is retained without guest publication');
 } finally {p.close();}
 check(!p.sources.size&&!p.modules.size,'Large placement admission retires every source and record');
});
return {passed:failures.length===0,checks,failures,groups,guestCPUExecuted:false,gpuExecuted:false,gtaVTested:false,fpsMeasured:false};
}return {run};});
