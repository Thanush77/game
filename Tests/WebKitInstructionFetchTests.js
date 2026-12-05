'use strict';
const assert=require('assert'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js');
(async()=>{
 let checks=0;const check=(value,message)=>{checks++;assert(value,message);},
  base=0x140000000n,limit=1n<<64n,m=new E.GuestMemory(),
  pattern=Uint8Array.from({length:4096},(_,i)=>(i*37+19)&255);
 for(const [address,permissions]of [[base,5],[base+4096n,4],[base+8192n,3],[base+16384n,7],[limit-4096n,5]])
  m.map(address,4096,permissions,pattern);
 const runner=new W.RegionRunner(m,{returnAddress:0x7fff000000n}),
  original=address=>{
   const bytes=[];
   for(let i=0;i<96;i++){
    const a=address+BigInt(i);if(a>=limit)break;
    const p=m.pointer(a,E.EXEC);if(p<0)break;
    bytes.push(new Uint8Array(m.memory.buffer)[p]);
   }return bytes;
  };
 for(const start of [base,base+4096n,base+8192n,base+12288n,base+16384n,limit-4096n])
  for(let offset=-100;offset<=100;offset++){
   const address=start+BigInt(offset);
   check(JSON.stringify(runner.instructionBytes(address))===JSON.stringify(original(address)),
    'Exact bytes across mapping, permission, hole and VA boundaries');
  }
 for(let offset=1;offset<=100;offset++)
  check(JSON.stringify(runner.instructionBytes(limit-BigInt(offset)))===JSON.stringify(original(limit-BigInt(offset))),
   '64-bit address wrap stops before zero');
 let lookups=0;const mappingAt=m.mappingAt.bind(m);m.mappingAt=a=>{lookups++;return mappingAt(a);};
 runner.instructionBytes(base);check(lookups===1,'One executable span needs one lookup, not 96');
 lookups=0;runner.instructionBytes(base+4080n);check(lookups===2,'Separate executable mappings remain separate spans');
 const saved=runner.instructionBytes(base);m.writeLoader(base,[0xb8,42,0,0,0,0xc3]);
 check(saved[0]===pattern[0]&&runner.instructionBytes(base)[0]===0xb8,'Fetch owns bytes and observes later code writes');
 const stack=0x7000000000n;m.map(stack,4096,3);m.writeLoader(stack+2048n,W.wordBytes(runner.returnAddress));
 const regs=Array(16).fill(0n);regs[4]=stack+2048n;m.setState({rip:base,registers:regs});
 check((await runner.run()).value===42n,'Cold fetched bytes execute through real Wasm');
 m.writeLoader(base+4093n,[0xb8,43,0,0,0,0xc3]);m.setState({rip:base+4093n,registers:regs});
 const crossing=new W.RegionRunner(m,{returnAddress:runner.returnAddress});
 check((await crossing.run()).value===43n,'Instruction spanning two executable mappings executes exactly');
 m.setState({rip:base+8192n,registers:regs});
 try{await new W.RegionRunner(m,{returnAddress:runner.returnAddress}).step();check(false,'Nonexecutable fetch must fail');}
 catch(e){check(e.message.includes('instruction-fetch fault'),'Nonexecutable mapping remains a real fetch fault');}
 const loops=10000,timing=fn=>{const t=performance.now();let sum=0;for(let i=0;i<loops;i++)sum+=fn(base+BigInt(i%3900))[0];return {ms:performance.now()-t,sum};};
 timing(runner.instructionBytes.bind(runner));timing(original);
 const old=timing(original),updated=timing(runner.instructionBytes.bind(runner));
 check(old.sum===updated.sum,'Benchmark fetched content remains identical');
 console.log(JSON.stringify({passed:true,checks,benchmark:{iterations:loops,originalMs:old.ms,updatedMs:updated.ms},
  scope:'Cold instruction fetch only; not GTA startup timing'}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
