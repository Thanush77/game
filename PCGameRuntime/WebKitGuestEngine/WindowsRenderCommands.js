/* Copied original WMT command graphs. No native address is accepted.
 * The native bridge independently resolves resource ownership and validates
 * values before a complete batch reaches Metal. */
(function(root,factory){const node=typeof module==='object'&&module.exports;
 const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm);
 if(node)module.exports=api;else root.PCWMTCommands=api;
})(globalThis,function(E){'use strict';
 const sizes=new Map([[0,16],[1,32],[2,40],[3,32],[4,40],[5,32],[10,32],[11,40],[12,32],[13,32],[14,32],
  [15,24],[16,32],[17,40],[19,48],[20,64],[21,40],[22,56],[35,64],[36,48]]);
 const blitSizes=new Map([[0,16],[1,56],[2,104],[3,112],[4,120],[5,24],[8,48]]);
 const maximumNodes=1024,maximumRanges=2*maximumNodes+1,maximumBytes=1024*1024;
 function plan(memory,param,{blit=false}={}){
  if(!(memory instanceof E.GuestMemory))throw Error('Owned guest memory required');
  const input=[],seen=new Set();let total=0;
  const add=(address,n)=>{
   if(!address||!Number.isSafeInteger(n)||n<1||address+BigInt(n)>1n<<64n||input.length>=maximumRanges||total+n>maximumBytes)
    throw Error('Command graph transfer budget: '+input.length+' ranges, '+total+' bytes');
   if(input.some(r=>address<r.address+BigInt(r.size)&&r.address<address+BigInt(n)))throw Error('Ambiguous command graph alias');
   const bytes=memory.read(address,n,E.READ);input.push({address,size:n});total+=n;return new DataView(bytes.buffer);
  };
  let at=add(param,16).getBigUint64(8,true);
  while(at){
   if(seen.has(at))throw Error('Cyclic render command graph');
   if(seen.size===maximumNodes)throw Error('Command graph node budget: '+seen.size);seen.add(at);
   const header=new DataView(memory.read(at,16,E.READ).buffer),op=header.getUint16(0,true),n=(blit?blitSizes:sizes).get(op);
   if(!n)throw Error('Unimplemented render command '+op);
   const v=add(at,n);at=v.getBigUint64(8,true);
   if(!blit&&op===11){const bytes=v.getBigUint64(24,true);if(!bytes||bytes>4096n)throw Error('Bounded inline fragment data required');add(v.getBigUint64(16,true),Number(bytes));}
   if(!blit&&(op===13||op===14)){const count=v.getUint8(24);if(!count||count>16)throw Error('Bounded viewport/scissor array required');add(v.getBigUint64(16,true),count*(op===13?48:32));}
  }
  return {input,output:[]};
 }
 return {plan,sizes,blitSizes,maximumNodes,maximumRanges,maximumBytes};
});
