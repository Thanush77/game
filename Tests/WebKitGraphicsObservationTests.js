'use strict';
const assert=require('assert'),{GraphicsCallObserver}=require('../Reports/local/webkit-graphics-startup-20261018/GraphicsCallObserver.js');
let checks=0;const check=(ok,message)=>{checks++;assert(ok,message);};
const names=[['d3d11.dll',['D3D11CreateDevice','D3D11CreateDeviceAndSwapChain']],
 ['d3d10_1.dll',['D3D10CreateDevice1','D3D10CreateDeviceAndSwapChain1']],
 ['dxgi.dll',['CreateDXGIFactory','CreateDXGIFactory1','CreateDXGIFactory2']]];
function fixture(){
 const bytes=new Uint8Array(65536),v=new DataView(bytes.buffer),modules=new Map(),addresses=new Map();let next=0x1000n;
 for(const [dll,functions]of names){const base=next;next+=0x1000n;
  modules.set(dll,{image:{base,exportEntry(name){const i=functions.indexOf(name);if(i<0)throw Error('absent');return {rva:i*16};}}});
  functions.forEach((name,i)=>addresses.set(name,base+BigInt(i*16)));}
 let state={registers:Array(16).fill(0n),gsBase:0x8000n};const p={processId:1003n,main:'fixture.exe',modules,
  memory:{state:()=>state,read(address,length){const a=Number(address);if(a<0||a+length>bytes.length)throw Error('unmapped');return bytes.slice(a,a+length);}}};
 const frame=(fn,args,ret=0x7000n,rsp=0x9000n)=>{
  state={rip:addresses.get(fn),registers:Array(16).fill(0n),gsBase:0x8000n};state.registers[4]=rsp;
  v.setBigUint64(Number(rsp),ret,true);args.forEach((x,i)=>{if(i<4)state.registers[[1,2,8,9][i]]=x;else v.setBigUint64(Number(rsp+40n+BigInt(i-4)*8n),x,true);});return state;};
 return {p,bytes,v,addresses,frame,get state(){return state;}};
}
const f=fixture();let previous=0;f.p.traceInstructionPointer=()=>previous++;
const before=f.bytes.slice(),o=new GraphicsCallObserver(f.p,{now:()=>123}).install();
check(o.entries.size===7&&f.bytes.every((b,i)=>b===before[i]),'Installing observes existing exports without changing guest bytes');
f.v.setUint32(0x6000,0xb000,true);f.v.setUint32(0x6004,0xa100,true);
let s=f.frame('D3D11CreateDevice',[0n,1n,2n,3n,0x6000n,2n,7n,0x6100n,0x6108n,0x6110n]);
const allBefore=f.bytes.slice(),registers=s.registers.slice();f.p.traceInstructionPointer(s.rip);
check(previous===1&&o.calls.length===1&&f.bytes.every((b,i)=>b===allBefore[i])&&s.registers.every((r,i)=>r===registers[i]),'Chained callback and observation preserve memory/registers');
check(o.calls[0].args.join(',')==='0,1,2,3,6000,2,7,6100,6108,6110'&&o.calls[0].requestedFeatureLevels.join(',')==='b000,a100','Win64 shadow-space arguments and feature levels are read exactly');
f.p.traceInstructionPointer(s.rip);check(o.calls.length===1,'Repeated entry dispatch is deduplicated while pending');
s.registers[4]+=8n;s.registers[0]=0xffffffff80070057n;s.gsBase=0x8888n;o.sample(0x7000n);
check(!o.calls[0].returned,'An unrelated thread cannot complete the observed call');
s.gsBase=0x8000n;s.registers[4]+=16n;o.sample(0x7000n);check(!o.calls[0].returned,'A different stack frame cannot complete the observed call');
s.registers[4]-=16n;f.v.setBigUint64(0x6100,0x123456789n,true);f.v.setUint32(0x6108,0xb000,true);f.v.setBigUint64(0x6110,0x45678n,true);o.sample(0x7000n);
check(o.calls[0].returned&&o.calls[0].hresult==='80070057'&&o.calls[0].outputs.device==='123456789'&&o.calls[0].outputs.feature==='b000'&&o.calls[0].outputs.context==='45678','Return capture preserves the real low HRESULT and all typed outputs');
check(o.active.size===0&&o.returns.size===0,'A matched return releases its observation state');
const copy=o.snapshot();copy.calls[0].outputs.device='changed';check(o.calls[0].outputs.device==='123456789','Snapshots have detached ownership');
for(const [fn,args]of [
 ['D3D11CreateDeviceAndSwapChain',[0n,1n,0n,0n,0x6000n,2n,7n,0x6200n,0x6300n,0x6308n,0x6310n,0x6318n]],
 ['D3D10CreateDevice1',[0n,1n,0n,0n,0xa100n,0x20n,0x6300n]],
 ['D3D10CreateDeviceAndSwapChain1',[0n,1n,0n,0n,0xa000n,0x20n,0x6200n,0x6300n,0x6308n]],
 ['CreateDXGIFactory',[0x6400n,0x6300n]],['CreateDXGIFactory1',[0x6400n,0x6300n]],['CreateDXGIFactory2',[3n,0x6400n,0x6300n]]]){
 f.v.setUint32(0x6200,1280,true);f.v.setUint32(0x6204,720,true);f.v.setBigUint64(0x6230,0xabcden,true);
 s=f.frame(fn,args);o.sample(s.rip);const r=o.calls.at(-1);
 check(r.function===fn&&r.args.join(',')===args.map(a=>a.toString(16)).join(','),'Original ABI argument count: '+fn);
 if(fn.includes('SwapChain'))check(r.swapchain.width===1280&&r.swapchain.height===720&&r.swapchain.hwnd==='abcde','Bounded 64-bit DXGI swapchain descriptor: '+fn);
 if(fn.startsWith('D3D10'))check(r.requestedFeatureLevel===args[4].toString(16),'D3D10.1 feature level location: '+fn);
 s.registers[4]+=8n;s.registers[0]=0n;o.sample(0x7000n);check(r.returned&&r.hresult==='00000000','Actual return matching: '+fn);
}
const g=fixture(),bounded=new GraphicsCallObserver(g.p,{maximumCalls:1});
g.frame('CreateDXGIFactory',[0n,0n]);bounded.sample(g.state.rip);g.frame('CreateDXGIFactory1',[0n,0n]);bounded.sample(g.state.rip);
check(bounded.calls.length===1&&bounded.dropped===1,'Call storage is strictly bounded');
const h=fixture(),unreadable=new GraphicsCallObserver(h.p);h.frame('D3D11CreateDevice',Array(10).fill(0n));h.state.registers[4]=0xffffn;unreadable.sample(h.state.rip);
check(unreadable.observationErrors===1&&unreadable.calls.length===0,'Unreadable stack is diagnostic only and never escapes');
const d=fixture();d.p.modules.set('user32.dll',{name:'user32.dll',image:{base:0x4000n,exportEntry:()=>({rva:0})}});
for(const [name,r]of d.p.modules){r.name=name;r.image.sections=[{permissions:4,rva:0,size:4096}];}
const diag=new GraphicsCallObserver(d.p);d.frame('CreateDXGIFactory',[0n,0n],0x1200n);const originalBytes=d.bytes.slice();
diag.sample(0x4000n);let captured=diag.snapshot().dialogCallers;
check(captured.callers.length===1&&captured.callers[0].module==='d3d11.dll'&&captured.callers[0].base==='1100'&&captured.callers[0].bytes.length===1024,'First-dialog evidence copies a bounded original executable caller window');
check(d.bytes.every((b,i)=>b===originalBytes[i]),'Caller collection never alters guest memory');
captured.callers[0].bytes[0]^=255;check(diag.snapshot().dialogCallers.callers[0].bytes[0]===originalBytes[0x1100],'Caller snapshots own their copied bytes');
d.v.setBigUint64(0x9000,0x2200n,true);diag.sample(0x4000n);check(diag.snapshot().dialogCallers.callers[0].module==='d3d11.dll','Repeated dialogs cannot replace the first failure evidence');
const crowded=fixture();crowded.p.modules.set('user32.dll',{name:'user32.dll',image:{base:0x4000n,exportEntry:()=>({rva:0})}});
for(const [name,r]of crowded.p.modules){r.name=name;r.image.sections=[{permissions:4,rva:0,size:4096}];}
crowded.frame('CreateDXGIFactory',[0n,0n]);for(let i=0;i<20;i++)crowded.v.setBigUint64(0x9000+i*8,0x1200n+BigInt(i*16),true);
const capped=new GraphicsCallObserver(crowded.p);capped.sample(0x4000n);check(capped.snapshot().dialogCallers.callers.length===8,'Caller storage stops at eight executable windows');
let originalError=Error('original callback error');h.p.traceInstructionPointer=()=>{throw originalError;};unreadable.install();
try{h.p.traceInstructionPointer(0n);check(false,'Original exception expected');}catch(e){check(e===originalError,'Original callback exceptions retain their semantics');}
console.log(JSON.stringify({passed:true,checks,scope:'Bounded read-only Win64 D3D/DXGI dispatch observation, not graphics execution or GTA'}));
