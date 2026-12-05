'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    const ref=JSON.parse(fs.readFileSync(process.argv[2])),base=0x1000n;
    let checks=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
        bytes=s=>Uint8Array.from(Buffer.from(s,'hex')),hex=x=>Buffer.from(x).toString('hex');
    check(ref.architecture==='x86_64'&&ref.reference==='native PSRLDQ PSLLDQ'&&ref.caseCount===2048&&ref.cases.length===2048,'Complete independent native byte-shift reference');
    for(const dst of [0,7,8,15])for(const left of [false,true])for(let count=0;count<256;count++) {
        const encoding=[0x66,...(dst>=8?[0x41]:[]),15,0x73,0xc0+8*(left?7:3)+(dst&7),count],m=new E.GuestMemory();
        m.map(base,4096,5,encoding);const r=await E.compile(m,base,encoding);
        for(const c of ref.cases.filter(c=>c.left===left&&c.count===count)) {
            const xmm=Uint8Array.from({length:256},(_,i)=>(i*31+19)&255),registers=Array.from({length:16},(_,i)=>0xdead123400000000n+BigInt(i));
            xmm.set(bytes(c.input),dst*16);m.setState({rip:base,xmm,registers,flags:0xad7,mxcsr:0xffe5});
            check(r.run(0)===E.STATUS.BUDGET&&!m.state().retired&&hex(m.state().xmm)===hex(xmm),'Zero budget has no byte-shift effects');
            const status=r.run(1),s=m.state(),expected=xmm.slice();expected.set(bytes(c.output),dst*16);
            check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===base+BigInt(encoding.length),'Byte shift retires exactly once');
            check(hex(s.xmm)===hex(expected),'Every shifted and preserved XMM byte agrees with Intel '+dst+'/'+left+'/'+count);
            check(s.mxcsr===0xffe5&&s.flags===0xad7&&s.registers.every((v,i)=>v===registers[i]),'Byte shift preserves integer and floating controls');
        }
    }
    for(const encoding of [[0x66,15,0x73,0x18,12],[0x66,15,0x73,0x38,12],
        [0x66,15,0x73,0xd8],[0xf0,0x66,15,0x73,0xd8,12],[0xf3,15,0x73,0xd8,12],
        [0x66,15,0x73,0xe8,12]]) {
        const m=new E.GuestMemory(),xmm=new Uint8Array(256).fill(0x9d);
        m.map(base,4096,5,encoding);m.setState({rip:base,xmm,flags:0xad7,mxcsr:0xffe5});
        const r=await E.compile(m,base,encoding),s0=r.run(1),s=m.state();
        check(s0===E.STATUS.UNSUPPORTED&&s.rip===base&&!s.retired&&hex(s.xmm)===hex(xmm)&&s.flags===0xad7&&s.mxcsr===0xffe5,
            'Invalid byte-shift encoding stops before architectural changes');
    }
    const sequence=[0x66,15,0x73,0xd8,12,0x66,15,0x7e,0xc0],m=new E.GuestMemory(),xmm=new Uint8Array(256);
    xmm.set([0x78,0x56,0x34,0x12],12);m.map(base,4096,5,sequence);m.setState({rip:base,xmm});
    const r=await E.compile(m,base,sequence);check(r.run(2)===E.STATUS.DISPATCH&&m.state().registers[0]===0x12345678n,'Byte shift followed by MOVD extracts the original high DWORD');
    console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:2048,fullImm8Covered:true,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
