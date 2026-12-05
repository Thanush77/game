'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    const ref=JSON.parse(fs.readFileSync(process.argv[2])),B=0x1000n,D=0x180000003n;
    let checks=0,executed=0,rejected=0;const check=(ok,m)=>{checks++;if(!ok)throw Error(m);},bytes=s=>Uint8Array.from(Buffer.from(s,'hex')),hex=b=>Buffer.from(b).toString('hex');
    check(ref.architecture==='x86_64'&&ref.reference==='native flush-control scalar SSE'&&ref.caseCount===6144&&ref.cases.length===6144,'Independent native scalar flush controls');
    for(const width of [32,64])for(const op of ['add','multiply','compare','subtract','divide','truncate']) {
        const trunc=op==='truncate',code=op==='compare'?[...(width===64?[0x66]:[]),15,0x2e,0xc1]:
            [width===32?0xf3:0xf2,...(trunc?[0x48]:[]),15,({add:0x58,multiply:0x59,subtract:0x5c,divide:0x5e,truncate:0x2c})[op],0xc1],
            m=new E.GuestMemory();m.map(B,4096,5,code);const r=await E.compile(m,B,code),sign=1n<<BigInt(width-1),exp=width===32?0x7f800000n:0x7ff0000000000000n,
            denorm=b=>{const v=new DataView(b.buffer,b.byteOffset,b.byteLength),raw=width===32?BigInt(v.getUint32(0,true)):v.getBigUint64(0,true);return(raw&exp)===0n&&(raw&(sign-1n))!==0n;};
        for(const c of ref.cases.filter(c=>c.floatWidth===width&&c.op===op)) {
            const regs=Array(16).fill(0n),xmm=new Uint8Array(256).fill(0x36),a=bytes(c.a),b=bytes(c.b);xmm.set(a);xmm.set(b,16);
            m.setState({rip:B,registers:regs,xmm,flags:c.initialFlags,mxcsr:c.initialCSR});const before=m.state(),expected=xmm.slice();
            if(!trunc)expected.set(bytes(c.value));
            const zeroB=width===32?(new DataView(b.buffer).getUint32(0,true)&0x7fffffff)===0:(new DataView(b.buffer).getBigUint64(0,true)&(sign-1n))===0n,
                allowed=trunc||op==='compare'||width===32||(!denorm(a)&&!denorm(b)&&!(op==='divide'&&zeroB)),status=r.run(1),s=m.state();
            if(!allowed){check(status===E.STATUS.UNSUPPORTED&&!s.retired&&s.rip===B&&s.mxcsr===before.mxcsr&&s.flags===before.flags&&hex(s.xmm)===hex(xmm),'Unsupported value remains atomic under every flush mode');rejected++;continue;}
            check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===B+BigInt(code.length),'Normal-value arithmetic executes under requested controls '+width+'/'+op+'/'+c.initialCSR);
            check(hex(s.xmm)===hex(expected),'Native vector bits '+width+'/'+op);
            check(s.mxcsr===c.csr&&s.flags===c.flags,'Native sticky flags/control bits/EFLAGS '+width+'/'+op+' '+s.mxcsr+'/'+c.csr);
            check(s.registers.every((x,i)=>x===(trunc&&i===0?BigInt('0x'+c.scalarResult):regs[i])),'Native integer result and unrelated registers');executed++;
        }
    }
    console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:6144,executed,rejected,binary32ArithmeticSubnormalsSupported:true,binary64ArithmeticSubnormalsSupported:false,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
