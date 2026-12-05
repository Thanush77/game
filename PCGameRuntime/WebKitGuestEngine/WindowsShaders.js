/* Original DXMT parser/compiler with bounded, read-only copied bitcode.
 * Native copy tokens never become guest or native executable pointers. */
(function(root,factory){const node=typeof module==='object'&&module.exports;
 const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
 if(node)module.exports=api;else root.PCWindowsShaders=api;
})(globalThis,function(E,W){'use strict';
 const TOKEN=0x5043474d4554414cn,operations=new Set([74,75,76,77,78,79,80,88]),sizes=new Map([[74,48],[75,8],[76,48],[77,16],[78,8],[79,32],[80,8],[88,24]]);
 const overlap=(a,n,b,m)=>a<b+BigInt(m)&&b<a+BigInt(n);
 class ShaderServices {
  constructor(memory,transport,channel){
   if(!(memory instanceof E.GuestMemory)||typeof transport!=='function'||!(channel instanceof E.HostCallChannel)||channel.memory!==memory)
    throw Error('Shader service requires the shared process host channel');
   this.memory=memory;this.transport=transport;this.channel=channel;this.shaders=new Map();this.bitcodes=new Map();this.calls=[];this.closed=false;
  }
  plan(op,param){
   const size=sizes.get(op);if(!size)throw Error('Unimplemented shader transfer operation '+op);
   const bytes=this.memory.read(param,size,E.READ),v=new DataView(bytes.buffer),words=Array.from({length:size/8},(_,i)=>v.getBigUint64(i*8,true));
   const input=[{address:param,size}],output=[];
   const add=(address,n,{partial=false}={})=>{
    if(!address||!Number.isSafeInteger(n)||n<=0||address+BigInt(n)>(1n<<64n)||overlap(address,n,param,size))throw Error('Invalid disjoint shader output');
    this.memory.read(address,n,E.READ|E.WRITE);
    if(output.some(r=>overlap(address,n,r.address,r.size)))throw Error('Overlapping shader outputs');
    input.push({address,size:n});output.push({address,size:n,...(partial?{partial:true}:{})});
   };
   if(op===74){
    const n=words[1],limit=Math.min(16*1024*1024,this.channel.maximumTransferBytes-228);
    if(!words[0]||!n||n>BigInt(limit)||words[0]+n>(1n<<64n)||overlap(words[0],Number(n),param,size))throw Error('Bounded disjoint DXBC required');
    this.memory.read(words[0],Number(n),E.READ);input.push({address:words[0],size:Number(n)});
    add(words[2],8);add(words[3],72);add(words[4],8);
    if(output.some(r=>overlap(words[0],Number(n),r.address,r.size)))throw Error('DXBC aliases shader output');
    this.memory.read(param+40n,4,E.READ|E.WRITE);output.push({address:param+40n,size:4});
   }else if(op===76){
    const append=(address,n)=>{
     if(!address||!Number.isSafeInteger(n)||n<=0||address+BigInt(n)>(1n<<64n)||input.length>=16||input.some(r=>overlap(address,n,r.address,r.size)))throw Error('Invalid disjoint compiler input');
     const data=this.memory.read(address,n,E.READ);input.push({address,size:n});return data;
    };
    if(!words[2])throw Error('Compiler entry name required');
    let nameBytes=0;for(;nameBytes<1024;nameBytes++)if(this.memory.read(words[2]+BigInt(nameBytes),1,E.READ)[0]===0)break;
    if(!nameBytes||nameBytes===1024)throw Error('Bounded nonempty compiler entry name required');
    append(words[2],nameBytes+1);
    let node=words[1],nodes=0;const seen=new Set(),nodeSizes=[0,48,16,24,32,24,16,16,32];
    while(node){
     if(++nodes>16||seen.has(node))throw Error('Cyclic or excessive compiler argument chain');seen.add(node);
     const header=new DataView(this.memory.read(node,16,E.READ).buffer),type=header.getUint32(8,true),n=nodeSizes[type];
     if(!n)throw Error('Unknown compiler argument kind');
     const v=new DataView(append(node,n).buffer);let pointer=0n,count=0,stride=0;
     if(type===1){if(v.getUint32(12,true)>4||(count=v.getUint32(16,true))>256)throw Error('Invalid stream output argument');pointer=v.getBigUint64(40,true);stride=16;}
     if(type===4){if(v.getUint32(12,true)>2||(count=v.getUint32(20,true))>32)throw Error('Invalid input layout argument');pointer=v.getBigUint64(24,true);stride=20;}
     if(type===8){count=v.getUint32(24,true);if(count>16*1024*1024)throw Error('Excessive geometry bytecode');pointer=v.getBigUint64(16,true);stride=1;}
     if(count)append(pointer,count*stride);
     node=v.getBigUint64(0,true);
    }
    add(words[3],8);add(words[4],8);
    for(const out of output)for(const read of input.slice(1,-2))if(overlap(out.address,out.size,read.address,read.size))throw Error('Compiler input aliases output');
    this.memory.read(param+40n,4,E.READ|E.WRITE);output.push({address:param+40n,size:4});
   }else if(op===77){
    if(!(this.memory.vmManager instanceof W.NTVirtualMemory))throw Error('Compiled data requires the process VM manager');
    add(words[1],16);
   }else if(op===79){
    const n=words[2];if(!n||n>65536n)throw Error('Bounded compiler error capacity required');
    add(words[1],Number(n),{partial:true});this.memory.read(param+24n,8,E.READ|E.WRITE);output.push({address:param+24n,size:8});
   }else if(op===88){
    const counts=this.shaders.get(words[0]);
    if(counts){if(words[1]&&counts.constants)add(words[1],counts.constants*16);if(words[2]&&counts.arguments)add(words[2],counts.arguments*16);}
    // Unknown/retired/wrong-kind IDs carry only their bounded argument block;
    // the native owner returns INVALID_HANDLE without touching output memory.
   }
   if(input.length>16)throw Error('Excessive compiler transfer ranges');
   return {input,output,words};
  }
  async call(){
   if(this.closed)throw Error('Shader service is closed');
   const state=this.memory.state(),op=Number(state.registers[2]),param=state.registers[8];
   if(state.registers[10]!==TOKEN||!operations.has(op))throw Error('Unregistered shader operation');
   const plan=this.plan(op,param);let payload=null;
   const previousContext=op===77?this.memory.saveContext():null,previousOutput=op===77?this.memory.read(plan.words[1],16):null;
   const transport=op!==77?this.transport:async request=>{
    const reply=await this.transport(request);
    if(reply?.result!=='0000000000000000'){
     if(reply?.compiledData!==undefined)throw Error('Failed bitcode call supplied data');return reply;
    }
    const data=reply.compiledData,out=reply.output?.[0];
    if(reply.id!==request.id||reply.version!==1||reply.handled!==true||reply.output.length!==1||
       !out||out.address!==request.output[0].address||!Array.isArray(out.bytes)||out.bytes.length!==16||!out.bytes.every(x=>Number.isInteger(x)&&x>=0&&x<=255)||
       !data||typeof data.token!=='string'||!/^42[0-9a-f]{14}$/.test(data.token)||!Number.isSafeInteger(data.size)||data.size<1||data.size>32*1024*1024||
       typeof data.base64!=='string'||data.base64.length!==4*Math.ceil(data.size/3))throw Error('Invalid copied bitcode metadata');
    const view=new DataView(Uint8Array.from(out.bytes).buffer);
    if(view.getBigUint64(0,true)!==BigInt('0x'+data.token)||view.getBigUint64(8,true)!==BigInt(data.size))throw Error('Bitcode metadata does not match declared output');
    let bytes;
    if(typeof Buffer!=='undefined'){bytes=Uint8Array.from(Buffer.from(data.base64,'base64'));if(Buffer.from(bytes).toString('base64')!==data.base64)throw Error('Noncanonical bitcode encoding');}
    else{const binary=atob(data.base64);if(btoa(binary)!==data.base64)throw Error('Noncanonical bitcode encoding');bytes=Uint8Array.from(binary,c=>c.charCodeAt(0));}
    if(bytes.length!==data.size)throw Error('Truncated compiled bitcode');
    const old=this.bitcodes.get(plan.words[0]),vm=this.memory.vmManager;
    if(old&&(old.token!==data.token||old.bytes.length!==bytes.length||!old.bytes.every((b,i)=>b===bytes[i])||vm.find(old.base,old.base)!==old.reservation))throw Error('Compiled data owner changed');
    const base=old?old.base:vm.choose(0n,BigInt(Math.ceil(data.size/4096)*4096));
    payload={base,bytes,token:data.token,old};
    return {...reply,output:[{...out,bytes:[...W.wordBytes(base),...out.bytes.slice(8)]}]};
   };
   const result=await this.channel.invoke(transport,plan),status=Number(result.registers[0]);
   if(!status&&op===77){
    if(!payload)throw Error('Missing native compiled data');
    if(!payload.old){const vm=this.memory.vmManager;let allocation;
     try{allocation=vm.allocate(payload.base,BigInt(payload.bytes.length),0x3000,2);
      this.memory.writeLoader(allocation.base,payload.bytes);
      this.bitcodes.set(plan.words[0],{...payload,reservation:vm.find(allocation.base,allocation.base),size:allocation.size});
     }catch(error){
      if(allocation)this.dropBitcode({base:allocation.base,size:allocation.size,reservation:vm.find(allocation.base,allocation.base)});
      this.memory.writeLoader(plan.words[1],previousOutput);this.memory.restoreContext(previousContext);throw error;
     }
    }
   }else if(!status&&op===78){const old=this.bitcodes.get(plan.words[0]);if(old){this.dropBitcode(old);this.bitcodes.delete(plan.words[0]);}}
   if(!status&&op===74){
    const ret=new DataView(this.memory.read(param+40n,4).buffer).getInt32(0,true);
    const handle=new DataView(this.memory.read(plan.words[2],8).buffer).getBigUint64(0,true);
    if(!ret&&handle){
     const reflection=new DataView(this.memory.read(plan.words[3],72).buffer),constants=reflection.getUint32(8,true),argumentsCount=reflection.getUint32(12,true);
     if(constants>256||argumentsCount>1024||this.shaders.has(handle))throw Error('Invalid native shader reflection publication');
     this.shaders.set(handle,Object.freeze({constants,arguments:argumentsCount}));
    }
   }else if(!status&&op===75)this.shaders.delete(plan.words[0]);
   this.calls.push({op,status});return result;
  }
  dropBitcode(mapping){
   const vm=this.memory.vmManager;if(vm.find(mapping.base,mapping.base)!==mapping.reservation)return;
   if(this.memory.mappings.some(m=>m.base<mapping.base+mapping.size&&mapping.base<m.base+BigInt(m.size)&&m.owner!==mapping.reservation))throw Error('Compiled data mapping ownership changed');
   this.memory.unmapRange(mapping.base,Number(mapping.size),true);
   vm.reservations.splice(vm.reservations.indexOf(mapping.reservation),1);vm.reservedBytes-=Number(mapping.size);
  }
  close(){this.memory.assertMutable();for(const m of this.bitcodes.values())this.dropBitcode(m);this.bitcodes.clear();this.shaders.clear();this.closed=true;}
 }
 return {ShaderServices,operations,TOKEN};
});
