'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
 const ref=JSON.parse(fs.readFileSync(process.argv[2]));let checks=0;
 const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},code=0x1000n,data=0x4000n,
       bytes64=n=>Uint8Array.from({length:8},(_,i)=>Number(n>>BigInt(i*8)&255n)),
       encoding=(width,field,relative=false)=>{
        const bytes=[...(width===16?[0x66]:width===64?[0x48]:[]),15,186,
          relative?(field<<3)|5:0x43|(field<<3)];
        if(relative){const displacement=Number(data-code-BigInt(bytes.length+5));bytes.push(...Array.from({length:4},(_,i)=>displacement>>i*8&255));}
        else bytes.push(24);
        return bytes;
       };
 check(ref.architecture==='x86_64'&&ref.reference==='native BTS BTR BTC memory imm8'&&ref.caseCount===720&&ref.cases.length===720,
       'Complete independently executed Intel bit-mutation reference');
 for(const c of ref.cases)for(const relative of [false,true]){
  const field={bts:5,btr:6,btc:7}[c.operation],bytes=[...encoding(c.width,field,relative),c.immediate],
    m=new E.GuestMemory(),input=bytes64(BigInt('0x'+c.value)),expected=bytes64(BigInt('0x'+c.after)),
    registers=Array.from({length:16},(_,i)=>0xabc0000000000000n+BigInt(i));registers[3]=data-24n;
  m.map(code,4096,5,bytes);m.map(data,8,3,input);m.setState({rip:code,registers,flags:0xa96});
  const region=await E.compile(m,code,bytes),status=region.run(1),s=m.state();
  check([E.STATUS.BUDGET,E.STATUS.DISPATCH].includes(status)&&s.retired===1&&s.rip===code+BigInt(bytes.length),'Original memory bit-mutation instruction retires once');
  check(m.read(data,8).every((v,i)=>v===expected[i]),'All memory bytes match independent Intel results, including unchanged adjacent bytes');
  check((s.flags&1)===c.carry&&(s.flags&0x40)===(0xa96&0x40),'Original carry matches Intel and defined ZF remains unchanged');
  check(s.registers.every((v,i)=>v===registers[i]),'Memory form preserves every general-purpose register');
 }
 for(const width of [16,32,64])for(const field of [5,6,7])for(const split of [false,true]){
  const m=new E.GuestMemory(),bytes=[...encoding(width,field),15],input=bytes64(0x915adfeb32144711n),registers=Array(16).fill(0n);
  registers[3]=data-24n;m.map(code,4096,5,bytes);m.map(data,split?width/8-1:8,split?3:1,input.slice(0,split?width/8-1:8));
  const before=m.read(data,split?width/8-1:8);m.setState({rip:code,registers,flags:0xa97});const region=await E.compile(m,code,bytes);
  check(region.run(1)===E.STATUS.MEMORY_FAULT&&m.state().rip===code&&m.state().retired===0&&m.state().flags===0xa97,
    'Read-only and truncated memory mutation faults before flags or retirement');
  check(m.read(data,before.length).every((v,i)=>v===before[i])&&m.state().registers.every((v,i)=>v===registers[i]),
    'Failed mutation preserves all operand bytes and registers');
 }
 // A write into the currently translated code must retire, then invalidate
 // that region before it executes the modified instruction bytes.
 const m=new E.GuestMemory(),smc=[15,186,45,0xf8,0xff,0xff,0xff,7],registers=Array(16).fill(0n);
 m.map(code,4096,7,smc);m.setState({rip:code,registers,flags:0x202});const region=await E.compile(m,code,smc);
 check(region.run(1)===E.STATUS.INVALIDATED&&m.state().retired===1&&m.state().rip===code+8n&&m.read(code,1)[0]===0x8f,
       'Self-modifying immediate BTS retires precisely and invalidates its translated source');
 console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:720,gtaTested:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
