// Reproduce the observed real NT reserve+commit request independently of GTA.
// This proves the memory boundary only, not startup, rendering, or performance.
'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
      W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
function run(pages) {
 const m=new E.GuestMemory(pages),vm=new W.NTVirtualMemory(m),initial=183812096,
       requested=0x1d201000,stack=0x7000000000n,baseCell=stack+128n,sizeCell=stack+136n;
 m.map(0x140000000n,initial,3);m.map(stack,4096,3);
 const set=(p,v)=>{const b=new Uint8Array(8);new DataView(b.buffer).setBigUint64(0,v,true);m.writeLoader(p,b);},
       get=p=>new DataView(m.read(p,8).buffer).getBigUint64(0,true);
 set(baseCell,0n);set(sizeCell,BigInt(requested));const before=m.usage();
 const status=vm.operate(24,[0xffffffffffffffffn,baseCell,0n,sizeCell,0x3000n,4n]);
 if(pages===8192) {
  check(status===0xc0000017,'Original 512 MiB cap rejects the observed large reserve+commit');
  check(get(baseCell)===0n&&get(sizeCell)===BigInt(requested)&&vm.reservations.length===0&&
        m.usage().mappedBytes===before.mappedBytes,'Failed allocation is atomic and preserves its pointer outputs');
 } else {
  check(status===0,'1.5 GiB maximum admits the same real NT request');
  const base=get(baseCell);check(base!==0n&&get(sizeCell)===BigInt(requested),'Successful NT allocation publishes the committed range');
  check(m.read(base,16).every(x=>x===0)&&m.read(base+BigInt(requested)-16n,16).every(x=>x===0),
        'First and last bytes of the full committed allocation are zero initialized');
  const end=base+BigInt(requested)-8n;set(end,0x8172635445362718n);
  check(get(end)===0x8172635445362718n,'The end of the large allocation is real writable guest memory');
  check(m.usage().mappedBytes===before.mappedBytes+requested,'Only the requested range is committed, not the whole maximum');
  set(sizeCell,0n);check(vm.operate(30,[0xffffffffffffffffn,baseCell,sizeCell,0x8000n])===0,
        'Normal NT release retires the large committed allocation');
  check(m.usage().mappedBytes===before.mappedBytes&&vm.reservedBytes===0,'Release restores the original mapped memory and reservation count');
 }
 return {pages,maximumBytes:pages*65536,status,initialMappedBytes:before.mappedBytes,requestedBytes:requested};
}
try {
 const m=new E.GuestMemory(128),base=0x100000n,extent=256*1024,
       initial=new Uint8Array(4096).fill(0x9b),before=m.memory.buffer.byteLength;
 m.map(base,extent,3,initial);
 check(m.memory.buffer.byteLength>before,'Mapping crosses the original and newly grown WebAssembly backing');
 check(m.read(base,initial.length).every(v=>v===0x9b),'Supplied initial data is preserved across backing growth');
 check(m.read(base+BigInt(initial.length),extent-initial.length).every(v=>v===0),
       'Every other byte is zero on both sides of the old backing boundary');
 m.writeLoader(base,new Uint8Array(extent).fill(0x73));m.unmap(base);
 m.map(base,extent,3);
 check(m.read(base,extent).every(v=>v===0),'Every byte of dirty recycled storage is cleared on reuse');
 m.unmap(base);
 m.mapMany([{address:base,size:extent,permissions:3,bytes:[7]},
            {address:base+0x100000n,size:1024*1024,permissions:3,bytes:[11]}]);
 check(m.read(base,extent).every((v,i)=>v===(i?0:7))&&
       m.read(base+0x100000n,1024*1024).every((v,i)=>v===(i?0:11)),
       'Mixed recycled and freshly grown mappings retain independent complete zero initialization');
 const old=run(8192);if(global.gc)global.gc();const updated=run(24576);
 console.log(JSON.stringify({passed:true,checks,old,updated,gtaTested:false,frameRateTested:false}));
} catch(e){console.error(e.stack);process.exitCode=1;}
