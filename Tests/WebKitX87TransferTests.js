'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
 const ref=JSON.parse(fs.readFileSync('Reports/local/webkit-x87-transfer-20261018/reference.json')),
  B=0x1000n,D=0x180000000n,hex=b=>Buffer.from(b).toString('hex'),bytes=s=>Uint8Array.from(Buffer.from(s,'hex'));
 let checks=0;const check=(ok,m)=>{checks++;if(!ok)throw Error(m);},u16=(b,o)=>new DataView(b.buffer,b.byteOffset).getUint16(o,true);
 check(ref.architecture==='x86_64'&&ref.caseCount===1692&&ref.cases.length===1692,'Independent native Intel x87 reference');
 for(const bits of [32,64,80])for(const form of ['base','high','fs','rip','split']){
  const data=form==='rip'?0x8000n:D,n=bits/8,opcode=bits===32?0xd9:bits===64?0xdd:0xdb,
   code=[...(form==='fs'?[0x64]:form==='high'?[0x41]:[]),opcode,
    form==='rip'?(bits===80?0x2d:5):form==='high'?(bits===80?0x2f:7):(bits===80?0x28:0)];
  if(form==='rip'){const rel=Number(data-B-BigInt(code.length+4));code.push(rel&255,rel>>>8&255,rel>>>16&255,rel>>>24&255);}
  const loadLength=code.length;code.push(0x48,15,0xae,2,0xdb,0x39,0x48,15,0xae,3);
  const m=new E.GuestMemory(),r=Array.from({length:16},(_,i)=>0x11220000n+BigInt(i)),before=data+512n,after=data+1024n,out=data+256n;
  m.map(B,4096,5,code);if(form==='split'){m.map(data,Math.floor(n/2),1);m.map(data+BigInt(Math.floor(n/2)),n-Math.floor(n/2),1);}else m.map(data,n,1);
  m.map(out,10,3);m.map(before,512,3);m.map(after,512,3);
  r[form==='high'?15:0]=form==='fs'?0n:data;r[1]=out;r[2]=before;r[3]=after;
  const region=await E.compile(m,B,code),xmm=Uint8Array.from({length:256},(_,i)=>(i*37)&255);
  for(const [i,c] of ref.cases.entries())if(c.bits===bits){
   m.writeLoader(data,bytes(c.input));m.writeLoader(before,new Uint8Array(512).fill(0xa5));m.writeLoader(after,new Uint8Array(512).fill(0xa5));
   m.writeLoader(out,new Uint8Array(10).fill(0xa5));m.setState({rip:B,registers:r,xmm,flags:0xad7,fsBase:form==='fs'?data:0n,mxcsr:0x9fb2});
   m.view.setUint16(E.ABI.x87,c.cw,true);const label=bits+'/'+form+'/'+i;
   check(region.run(2)===E.STATUS.BUDGET,'FLD and FXSAVE retire '+label);
   const first=m.read(before,512),native=bytes(c.before),state=m.state();
   check([0,1,2,3,4].every(j=>first[j]===native[j]),'Native x87 control/status/TOP/physical tags '+label);
   check(hex(first.slice(32,42))===hex(native.slice(32,42)),'Native exact ST0 extended representation '+label);
   check(new DataView(first.buffer).getBigUint64(8,true)===B,'Virtual x87 instruction pointer '+label);
   check(hex(first.slice(160,416))===hex(xmm)&&state.mxcsr===0x9fb2&&state.flags===0xad7&&state.registers.every((v,j)=>v===r[j]),'XMM/MXCSR/EFLAGS/GPR preservation '+label);
   check(region.run(2)===E.STATUS.DISPATCH,'FSTP80 and FXSAVE retire '+label);
   const last=m.read(after,512),nativeLast=bytes(c.after);
   check(hex(m.read(out,10))===c.output,'Native exact 80-bit output '+label);
   check([0,1,2,3,4].every(j=>last[j]===nativeLast[j]),'Native pop/empty tags/sticky status '+label);
   check(hex(m.read(data,n))===c.input,'Read-only x87 source unchanged '+label);
   check(last.slice(464).every(b=>b===0xa5)&&first.slice(464).every(b=>b===0xa5),'FXSAVE software bytes preserved '+label);
   check(m.state().rip===B+BigInt(code.length)&&loadLength>0,'Precise instruction boundary '+label);
  }
 }
 for(const c of ref.stackCases){
  const m=new E.GuestMemory(),code=[0xdd,0,0xdd,0x40,8,0xdd,0x40,16,0xdd,0x40,24,0xd9,0xc0+c.duplicate,
   0x48,15,0xae,1,0xdd,0xd8+c.pop,0x48,15,0xae,2],r=Array(16).fill(0n),input=new Uint8Array(32);
  for(let i=0;i<4;i++)new DataView(input.buffer).setFloat64(i*8,i+1,true);
  r[0]=D;r[1]=D+512n;r[2]=D+1024n;m.map(B,4096,5,code);m.map(D,2048,3,input);m.setState({rip:B,registers:r});
  check((await E.compile(m,B,code)).run(8)===E.STATUS.DISPATCH,'Native stack transfer sequence');
  for(const [address,expected] of [[D+512n,c.before],[D+1024n,c.after]]){
   const got=m.read(address,160),native=bytes(expected),top=(u16(native,2)>>11)&7,tag=native[4];
   check([0,1,2,3,4].every(i=>got[i]===native[i]),'Native physical tag and stack pop ordering');
   for(let i=0;i<8;i++)if(tag&(1<<((top+i)&7)))check(hex(got.slice(32+i*16,42+i*16))===hex(native.slice(32+i*16,42+i*16)),'Native live logical register '+i);
  }
 }
 // Live x87 register state must follow the guest thread, including when a
 // budget expires between the load and store. No ambient host FPU state.
 {
  const code=[0xdd,0,0xdb,0x39],m=new E.GuestMemory(),r=Array(16).fill(0n);r[0]=D;r[1]=D+32n;
  m.map(B,4096,5,code);m.map(D,64,3,bytes('000000000000f03f'));m.setState({rip:B,registers:r});const p=await E.compile(m,B,code);
  check(p.run(1)===E.STATUS.BUDGET,'Live x87 budget');const first=m.saveContext();
  m.setState({rip:B,registers:r});m.writeLoader(D,bytes('0000000000000040'));check(p.run(1)===E.STATUS.BUDGET,'Second guest thread load');const second=m.saveContext();
  m.restoreContext(first);check(p.run(1)===E.STATUS.DISPATCH&&hex(m.read(D+32n,10))==='0000000000000080ff3f','First thread exact bank restored');
  m.restoreContext(second);check(p.run(1)===E.STATUS.DISPATCH&&hex(m.read(D+32n,10))==='00000000000000800040','Second thread exact bank restored');
  first.x87.fill(255);check(hex(m.state().x87)!==hex(first.x87),'Context has independent x87 ownership');
  const before=m.saveContext();for(const bad of [{...before,x87:new Uint8Array(159)},{...before,x87:null},{...before,version:4}]){
   let failed=false;try{m.restoreContext(bad);}catch(_){failed=true;}check(failed&&hex(m.state().x87)===hex(before.x87),'Malformed x87 restore is atomic');
  }
 }
 for(const kind of ['missing','short','denied','split-denied','store-short','store-denied','lock','unmasked','empty','full']){
  const store=kind.startsWith('store')||kind==='empty',code=[...(kind==='lock'?[0xf0]:[]),store?0xdb:0xdd,store?0x38:0],m=new E.GuestMemory(),r=Array(16).fill(0n);r[0]=D;
  m.map(B,4096,5,code);const n=store?10:8;
  if(kind!=='missing'){
   const size=kind==='short'||kind==='store-short'?n-1:kind==='split-denied'?4:n;
   m.map(D,size,kind==='denied'||kind==='store-denied'?0:3,new Uint8Array(size).fill(0xa5));if(kind==='split-denied')m.map(D+4n,4,0);
  }
  m.setState({rip:B,registers:r});
  if(store&&kind!=='empty'){m.view.setUint16(E.ABI.x87+2,7<<11,true);m.view.setUint8(E.ABI.x87+4,0x80);}
  if(kind==='full')m.view.setUint8(E.ABI.x87+4,255);
  if(kind==='unmasked')m.view.setUint16(E.ABI.x87,0x37e,true);
  const before=m.saveContext(),p=await E.compile(m,B,code),s=p.run(1),expected=['lock','unmasked','empty','full'].includes(kind)?E.STATUS.UNSUPPORTED:E.STATUS.MEMORY_FAULT;
  check(s===expected&&m.state().retired===0&&m.state().rip===B,'Precise x87 transfer rejection '+kind);
  check(hex(m.state().x87)===hex(before.x87),'Fault preserves x87 stack and metadata '+kind);
 }
 {
  const m=new E.GuestMemory();m.map(B,4096,E.READ|E.EXEC,[15,5]);m.setState({rip:B});m.view.setUint32(E.ABI.status,E.STATUS.HOST_CALL,true);
  let failed=false;try{await new E.HostCallChannel(m).invoke(async r=>{
   m.view.setUint8(E.ABI.x87+32,1);return {version:1,id:r.id,handled:true,result:'0000000000000000',output:[]};
  });}catch(e){failed=/state changed/.test(String(e));}
  check(failed&&m.state().rip===B&&!m.hostPending,'Host boundary rejects x87 bank mutation before returning to guest');
 }
 console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:ref.caseCount+ref.stackCaseCount,forms:['FLD32','FLD64','FLD80','FSTP80','FLD-STi','FSTP-STi'],threadIsolation:true,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
