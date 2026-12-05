'use strict';
const E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
 let checks=0,cases=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
 const BASE=0x140000000n,DATA=0x500000000n,FLAGS=0xad7,MXCSR=0x9fa0;
 const xmm=Uint8Array.from({length:E.ABI.xmmBytes},(_,i)=>(i*37+19)&255);
 const registers=Array.from({length:16},(_,i)=>BigInt.asUintN(64,0x123456789abcdef0n+BigInt(i)*0x111111111111111n));
 const unchanged=(s,expected)=>s.registers.every((v,i)=>v===expected[i])&&s.flags===FLAGS&&s.mxcsr===MXCSR&&
  s.xmm.every((v,i)=>v===xmm[i])&&s.fsBase===0x123400000000n&&s.gsBase===0xabcdef000000n;
 const prepare=async bytes=>{
  const memory=new E.GuestMemory();memory.map(BASE,4096,7,bytes);memory.map(DATA,4096,0);
  const region=await E.compile(memory,BASE,bytes);
  const reset=(regs=registers)=>memory.setState({rip:BASE,registers:regs,flags:FLAGS,mxcsr:MXCSR,xmm,
   fsBase:0x123400000000n,gsBase:0xabcdef000000n});reset();return {memory,region,reset};
 };
 // Every defined locality hint, independent REX bits, and each address-length
 // form. Operands include inaccessible, unmapped and noncanonical addresses.
 const forms=[
  {prefix:[],tail:[0x00]},
  {prefix:[],tail:[0x41,0x80]},
  {prefix:[],tail:[0x80,0x78,0x56,0x34,0x12]},
  {prefix:[],tail:[0x44,0x84,0x7f]},
  {prefix:[],tail:[0x04,0x85,0xff,0xff,0xff,0x7f]},
  {prefix:[],tail:[0x05,0xff,0xff,0xff,0x7f]},
  {prefix:[0x43],tail:[0x44,0x88,0xfc]},
  {prefix:[0x41],tail:[0x45,0]},
  {prefix:[0x48],tail:[0]},
  {prefix:[0x44],tail:[0]}
 ];
 for(let hint=0;hint<4;hint++)for(const form of forms){
  const tail=form.tail.slice();tail[0]|=hint<<3;const bytes=Uint8Array.from([...form.prefix,0x0f,0x18,...tail,0x0f,0x05]);
  const {memory,region,reset}=await prepare(bytes),length=bytes.length-2;
  for(const operand of [0n,DATA,0x8000000000000000n]){
   const regs=registers.slice();regs[0]=operand;reset(regs);cases++;
   check(region.run(1)===E.STATUS.BUDGET,'A cache hint retires within the exact instruction budget');
   const s=memory.state();check(s.rip===BASE+BigInt(length)&&s.retired===1,'ModRM/SIB/displacement bytes advance the exact instruction length');
   check(unchanged(s,regs)&&s.faultAccess===0&&s.faultAddress===0n,'Hints preserve all modeled register/vector/control state and raise no operand fault');
   check(region.run(1)===E.STATUS.HOST_CALL&&memory.state().rip===BASE+BigInt(length),'The following real syscall remains observable');
  }
 }
 // Reserved/register encodings and the LOCK #UD remain explicit stops. Other
 // legacy prefixes are outside this intentionally bounded implementation.
 const invalid=[];
 for(let hint=0;hint<8;hint++)invalid.push([0x0f,0x18,0xc0|(hint<<3)]);
 for(let hint=4;hint<8;hint++)invalid.push([0x0f,0x18,hint<<3]);
 for(const prefix of [0xf0,0x66,0x67,0x64,0x65,0xf2,0xf3])invalid.push([prefix,0x0f,0x18,0]);
 for(const bytes of invalid){
  const {memory,region}=await prepare(Uint8Array.from(bytes));cases++;
  check(region.run(1)===E.STATUS.UNSUPPORTED,'Unsupported/reserved prefix or register form never silently retires');
  const s=memory.state();check(s.rip===BASE&&s.retired===0&&unchanged(s,registers),'Unsupported hints preserve the exact pre-instruction state');
 }
 for(const bytes of [[0x0f],[0x0f,0x18],[0x0f,0x18,0x04],[0x0f,0x18,0x04,0x85,1,2,3],[0x0f,0x18,0x80,1,2,3]]){
  const {memory,region}=await prepare(Uint8Array.from(bytes));
  check(region.run(1)===E.STATUS.UNSUPPORTED&&memory.state().retired===0&&memory.state().rip===BASE,'A truncated hint never guesses its length or advances the PC');
 }
 const bytes=Uint8Array.from([0x0f,0x18,0,0x0f,0x18,8,0x0f,0x05]),f=await prepare(bytes);
 check(f.region.run(0)===E.STATUS.BUDGET&&f.memory.state().retired===0&&f.memory.state().rip===BASE,'Zero budget cannot execute a hint');
 check(f.region.run(2)===E.STATUS.BUDGET&&f.memory.state().retired===2&&f.memory.state().rip===BASE+6n,'Two hints consume exactly two instructions');
 f.reset();f.memory.writeLoader(BASE,[0x0f,0x05,0x90]);
 check(f.region.run(1)===E.STATUS.INVALIDATED&&f.memory.state().retired===0,'Modified hint bytes invalidate previously compiled code');
 const p=await prepare(Uint8Array.from([0x0f,0x18,0]));p.memory.protect(BASE,E.READ);
 check(p.region.run(1)===E.STATUS.INVALIDATED&&p.memory.state().retired===0,'Hint support never bypasses revoked instruction-fetch permission');
 const g=await prepare(bytes),graph=await E.compileGraph(g.memory,[
  {base:BASE,bytes:bytes.slice(0,3),entry:BASE},{base:BASE+3n,bytes:bytes.slice(3),entry:BASE+3n}]);
 check(graph.run(2)===E.STATUS.BUDGET&&g.memory.state().retired===2&&g.memory.state().rip===BASE+6n&&unchanged(g.memory.state(),registers),'Linked translation preserves hint state and instruction accounting');
 console.log(JSON.stringify({passed:true,checks,cases,scope:'Bounded unprefixed PREFETCHh /0-/3, state, length, precise unsupported stops and cache invalidation',
  reference:'Intel SDM Volume 2B PREFETCHh: optional hint, no numeric exceptions; LOCK #UD',gameplayQualified:false,physicalIPhoneTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
