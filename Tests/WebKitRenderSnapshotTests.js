/* Compare JS transfer plans with sizes emitted from the pinned native ABI. */
'use strict';
const assert=require('assert'),fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
    R=require('../PCGameRuntime/WebKitGuestEngine/WindowsRenderCommands.js'),native=JSON.parse(fs.readFileSync(process.argv[2]));
assert.strictEqual(native.passed,true);
let checks=0;
const check=fn=>{fn();checks++;},memory=new E.GuestMemory(128),param=0x1000n,node=0x3000n,side=0x5000n;
for(const address of [param,node,side])memory.map(address,4096,E.READ|E.WRITE);
function word(address,value){const b=new Uint8Array(8);new DataView(b.buffer).setBigUint64(0,value,true);memory.writeLoader(address,b);}
word(param+8n,node);
check(()=>assert.deepStrictEqual(Object.fromEntries(R.sizes),native.commandBytes));
check(()=>assert.deepStrictEqual(Object.fromEntries(R.blitSizes),native.blitCommandBytes));
for(const [opText,size] of Object.entries(native.blitCommandBytes)) {
    const bytes=new Uint8Array(size);new DataView(bytes.buffer).setUint16(0,Number(opText),true);memory.writeLoader(node,bytes);
    check(()=>assert.deepStrictEqual(R.plan(memory,param,{blit:true}),{input:[{address:param,size:16},{address:node,size}],output:[]}));
    word(node+8n,node);check(()=>assert.throws(()=>R.plan(memory,param,{blit:true}),/Cyclic/));
}
for(const [opText,size] of Object.entries(native.commandBytes)) {
    const op=Number(opText),bytes=new Uint8Array(size);new DataView(bytes.buffer).setUint16(0,op,true);memory.writeLoader(node,bytes);
    const expected=[{address:param,size:16},{address:node,size}];
    if([11,13,14].includes(op)) {
        word(node+16n,side);word(node+24n,1n);
        expected.push({address:side,size:op===11?1:op===13?48:32});
    }
    const before=memory.read(node,size);
    check(()=>assert.deepStrictEqual(R.plan(memory,param),{input:expected,output:[]}));
    check(()=>assert.deepStrictEqual(memory.read(node,size),before));
    word(node+8n,node);
    check(()=>assert.throws(()=>R.plan(memory,param),/Cyclic/));
}
memory.writeLoader(node,new Uint8Array(40));memory.writeLoader(node,[11,0]);word(node+16n,side);word(node+24n,4096n);
check(()=>assert.strictEqual(R.plan(memory,param).input.at(-1).size,4096));
for(const size of [0n,4097n,1n<<63n]) {
    word(node+24n,size);check(()=>assert.throws(()=>R.plan(memory,param),/Bounded/));
}
word(node+24n,8n);word(node+16n,node+24n);
check(()=>assert.throws(()=>R.plan(memory,param),/alias/));
word(node+16n,side);memory.protect(side,E.WRITE);
check(()=>assert.throws(()=>R.plan(memory,param)));memory.protect(side,E.READ|E.WRITE);
word(node+8n,0n);word(param+8n,0n);
check(()=>assert.deepStrictEqual(R.plan(memory,param),{input:[{address:param,size:16}],output:[]}));
check(()=>assert.strictEqual(R.maximumNodes,native.maximumNodes));
check(()=>assert.strictEqual(R.maximumRanges,native.maximumRanges));
for(let i=0;i<=R.maximumNodes;i++) {
    const address=0x10000n+BigInt(i*4096);memory.map(address,4096,E.READ|E.WRITE);
    const bytes=new Uint8Array(16);new DataView(bytes.buffer).setBigUint64(8,i+1===R.maximumNodes?0n:address+4096n,true);memory.writeLoader(address,bytes);
}
word(param+8n,0x10000n);
check(()=>assert.strictEqual(R.plan(memory,param).input.length,R.maximumNodes+1));
word(0x10000n+BigInt((R.maximumNodes-1)*4096)+8n,0x10000n+BigInt(R.maximumNodes*4096));
check(()=>assert.throws(()=>R.plan(memory,param),/budget/));
for(let i=0;i<R.maximumNodes;i++){
 const a=0x10000n+BigInt(i*4096);memory.writeLoader(a,new Uint8Array(40));memory.writeLoader(a,[11,0]);
 word(a+8n,i+1===R.maximumNodes?0n:a+4096n);word(a+16n,a+64n);word(a+24n,1n);
}
check(()=>assert.strictEqual(R.plan(memory,param).input.length,R.maximumRanges));
memory.writeLoader(node,[255,0]);word(param+8n,node);
check(()=>assert.throws(()=>R.plan(memory,param),/Unimplemented/));
console.log(JSON.stringify({passed:true,checks,nativeChecks:native.checks,
    scope:'Copied WMT graph plans against pinned native ABI',gpuExecuted:false,gtaVTested:false}));
