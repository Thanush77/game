/* Authored Windows-compatible mapped-extent checks. No guest CPU or GPU runs. */
(function(root,factory){const node=typeof module==='object'&&module.exports;
 const directory=node?((require.main===module&&process.argv[2])||require('path').join(__dirname,'../PCGameRuntime/WebKitGuestEngine')):null;
 const api=factory(node?require(require('path').resolve(directory,'WindowsRuntime.js')):root.PCWindowsWasm,
 node?require(require('path').resolve(directory,'WindowsProcess.js')):root.PCWindowsProcess);
 if(node){module.exports=api;if(require.main===module){const r=api.run();process.stdout.write(JSON.stringify(r)+'\n');if(!r.passed)process.exitCode=1;}}
 else root.PCImageRoundingTests=api;
})(globalThis,function(W,P){'use strict';function run(){
const PAGE=4096,MIB=1048576,BASE=0x140000000n,HASH='e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7';
const hash=b=>{let h=2166136261;for(const x of b)h=Math.imul(h^x,16777619)>>>0;return h;};
function fixture({size=6144,base=BASE,virtualSize=4096,rawSize=1024}={}) {
 const b=new Uint8Array(2048),v=new DataView(b.buffer),o=0x98,s=o+240;
 v.setUint16(0,0x5a4d,true);v.setUint32(60,0x80,true);v.setUint32(0x80,0x4550,true);v.setUint16(0x84,0x8664,true);v.setUint16(0x86,1,true);
 v.setUint16(0x94,240,true);v.setUint16(0x96,0x22,true);v.setUint16(o,0x20b,true);v.setUint32(o+16,PAGE,true);v.setBigUint64(o+24,base,true);
 v.setUint32(o+32,PAGE,true);v.setUint32(o+36,512,true);v.setUint32(o+56,size,true);v.setUint32(o+60,1024,true);v.setUint32(o+108,16,true);
 v.setUint32(s+8,virtualSize,true);v.setUint32(s+12,PAGE,true);v.setUint32(s+16,rawSize,true);v.setUint32(s+20,1024,true);v.setUint32(s+36,0x60000020,true);b[1024]=0xc3;
 return b;
}
let checks=0;const failures=[],groups=[];let realImage=null;
function check(ok,text){checks++;if(!ok)throw Error(text);}
function reject(body,text,fragment=null){let e;try{body();}catch(error){e=error;}check(e&&(!fragment||String(e).includes(fragment)),text);}
function group(name,body){const before=checks;try{body();}catch(e){failures.push({group:name,error:String(e),stack:e.stack});}groups.push({name,checks:checks-before});}
function parse(b,options={}){return new W.PortableImage(b,{roundImageExtent:true,...options});}
function processFor(b,options={}){return new P.WindowsProcess({modules:[{name:'main.exe',bytes:b}],main:'main.exe',roundImageExtent:true,...options});}
group('strict defaults and aligned layouts remain unchanged',()=>{
 reject(()=>new W.PortableImage(fixture()),'Unaligned declared extent is still rejected by default');
 reject(()=>new P.WindowsProcess({modules:[{name:'main.exe',bytes:fixture()}],main:'main.exe'}).prepare(),'Default process mode keeps strict admission');
 for(const mode of [0,1,'true',null,{},[]]) {
  reject(()=>new W.PortableImage(fixture({size:8192}),{roundImageExtent:mode}),'Invalid image compatibility mode fails');
  reject(()=>processFor(fixture({size:8192}),{roundImageExtent:mode}),'Invalid process compatibility mode fails');
 }
 for(const size of [8192,12288,16384]) {
  const b=fixture({size}),strict=new W.PortableImage(b),compat=parse(b);
  check(strict.size===size && compat.size===size && strict.mappedSize===size && compat.mappedSize===size,'Aligned sizes keep identical declared/mapped extents');
  check(hash(strict.bytes)===hash(compat.bytes) && hash(b)===hash(compat.bytes),'Aligned compatibility mode preserves original bytes');
 }
});
group('rounded final page is bounded independently of declared metadata',()=>{
 for(const size of [4097,6144,8191]) {
  const b=fixture({size}),before=hash(b),p=parse(b);
  check(p.size===size && p.mappedSize===8192,'Declared size remains original while mapped extent rounds to next page');
  check(p.view.getUint32(0x98+56,true)===size && hash(p.bytes)===before && hash(b)===before,'Original SizeOfImage field is never patched');
  check(p.sections[0].size===PAGE && p.mappingRanges()[1].size===PAGE,'Full bounded final section page is mapped');
  const copy=p.relocated(BASE);
  check(copy!==p && copy.bytes!==p.bytes && copy.roundImageExtent && copy.size===size && copy.mappedSize===8192 && hash(copy.bytes)===before,
    'Independent relocation copy carries compatibility mode without editing bytes');
 }
 reject(()=>parse(fixture({size:6144,virtualSize:4097})),'Rounded last section cannot exceed rounded image extent');
 reject(()=>parse(fixture({size:6144,rawSize:4097})),'Raw section size cannot bypass mapped extent and file truncation');
 reject(()=>parse(fixture({size:0})),'Zero declared size remains invalid');
 reject(()=>parse(fixture({size:4096})),'Complete second section page cannot fit one-page image');
 reject(()=>parse(fixture({size:8193}),{maximumImageBytes:8192}),'Rounded extent remains subject to explicit image admission');
 const p=parse(fixture({size:8191}),{maximumImageBytes:8192});check(p.mappedSize===8192,'Exact rounded image budget remains admitted');
});
group('malformed sections, headers, alignment and overflow still fail',()=>{
 const o=0x98,s=o+240;
 for(const [at,value] of [[s+12,PAGE+1],[s+12,0],[s+20,0xffffffff],[s+16,2048],[s+8,0xffffffff],[o+60,4096],[o+32,8192],[o+32,512],[o+16,8192]]) {
  const b=fixture();new DataView(b.buffer).setUint32(at,value,true);reject(()=>parse(b),'Malformed original layout cannot use compatibility rounding');
 }
 reject(()=>parse(fixture().slice(0,1025)),'Truncated raw section remains rejected');
 reject(()=>parse(fixture({base:(1n<<64n)-6144n})),'Preferred declared end fitting exactly cannot conceal rounded-extent address overflow');
 const p=parse(fixture());
 for(const base of [0n,BASE+1n,(1n<<64n)-4096n])reject(()=>p.relocated(base),'Relocation copy preserves bounded load-address checks');
 const b=fixture(),v=new DataView(b.buffer);v.setUint32(o+112+5*8,0x1100,true);v.setUint32(o+116+5*8,12,true);
 v.setUint32(1280,PAGE,true);v.setUint32(1284,12,true);v.setUint16(1288,0xa080,true);v.setBigUint64(1152,BASE+0x1234n,true);
 const before=hash(b),moved=parse(b).relocated(BASE+65536n);
 check(moved.size===6144 && moved.mappedSize===8192 && moved.view.getBigUint64(1152,true)===BASE+65536n+0x1234n,
  'Authored DIR64 relocation works with bounded rounded extent');
 check(hash(b)===before,'Authored relocation leaves its caller-owned original bytes unchanged');
});
group('process placement, VM preflight and LDR preserve distinct sizes',()=>{
 const p=processFor(fixture());try {
  p.prepare();const r=p.modules.get('main.exe'),v=new DataView(p.memory.read(0x73005040n,4).buffer);
  check(r.image.size===6144 && r.image.mappedSize===8192,'Process load and relocation propagate extent mode');
  check(v.getUint32(0,true)===6144,'Synthetic LDR SizeOfImage reports original declared size');
  check(p.memory.read(BASE+8191n,1)[0]===0,'Actual last rounded mapped page is safely zero-filled');
  check(p.vm.query(BASE+8191n).type===0x1000000,'VM query classifies the last mapped byte as an image');
  const declared=new DataView(p.memory.read(BASE+0x98n+56n,4).buffer).getUint32(0,true);check(declared===6144,'Mapped header retains original declared field');
 } finally {p.close();}
 const small=processFor(fixture(),{maximumPages:2});const initial=small.memory.memory.buffer.byteLength;let published=false;
 small.memory.mapMany=()=>{published=true;throw Error('Unexpected publication');};
 reject(()=>small.prepare(),'Rounded compatibility cannot bypass process backing budget','backing exceeds');
 check(!published && small.state==='failed' && !small.memory.mappings.length && small.memory.memory.buffer.byteLength===initial,
  'Process fails before mappings and growth');small.close();
});
return {passed:!failures.length,checks,groups,failures,guestCPUExecuted:false,gpuExecuted:false,physicalIPhoneTested:false,gtaVTested:false,fpsMeasured:false};
}return {run};});
