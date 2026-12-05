'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    const ref=JSON.parse(fs.readFileSync(process.argv[2])),B=0x1000n,D=0x180000000n;
    let checks=0,executed=0,rejected=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);},hex=b=>Buffer.from(b).toString('hex'),bytes=s=>Uint8Array.from(Buffer.from(s,'hex'));
    check(ref.architecture==='x86_64'&&ref.reference==='native SQRTPS SQRTPD'&&ref.caseCount===4096&&ref.cases.length===4096,'Complete Intel packed square-root reference');
    for(const width of [32,64])for(const form of ['low','high','alias','memory','split']) {
        const dst=form==='low'?0:15,src=form==='alias'?dst:form==='low'?1:8,mem=['memory','split'].includes(form),rm=mem?9:src,
            rex=0x40|(dst>=8?4:0)|(rm>=8?1:0),code=[...(width===64?[0x66]:[]),...(rex===0x40?[]:[rex]),15,0x51,(mem?0:0xc0)|((dst&7)<<3)|(rm&7)],m=new E.GuestMemory();
        m.map(B,4096,5,code);if(mem){m.map(D,form==='split'?7:16,1);if(form==='split')m.map(D+7n,9,1);}
        const r=await E.compile(m,B,code);
        for(const c of ref.cases.filter(c=>c.width===width)) {
            const regs=Array.from({length:16},(_,i)=>0xdead123400000000n+BigInt(i)),xmm=Uint8Array.from({length:256},(_,i)=>(i*23+31)&255),input=bytes(c.input),v=new DataView(input.buffer);
            if(mem){regs[9]=D;m.writeLoader(D,input);}else xmm.set(input,src*16);
            m.setState({rip:B,registers:regs,xmm,mxcsr:c.initialCSR,flags:0xad7});let allowed=(c.initialCSR&0x7f80)===0x1f80;
            const exponent=width===32?0x7f800000n:0x7ff0000000000000n,fraction=width===32?0x7fffffn:0xfffffffffffffn,sign=1n<<BigInt(width-1);
            for(let lane=0;lane<128/width;lane++){const raw=width===32?BigInt(v.getUint32(lane*4,true)):v.getBigUint64(lane*8,true);
                if((raw&exponent)===exponent||((raw&exponent)===0n&&(raw&fraction)!==0n)||((raw&sign)!==0n&&(raw&(sign-1n))!==0n))allowed=false;}
            const status=r.run(1),s=m.state(),expected=xmm.slice();expected.set(bytes(c.output),dst*16);
            if(!allowed){check(status===E.STATUS.UNSUPPORTED&&!s.retired&&s.rip===B&&s.mxcsr===c.initialCSR&&hex(s.xmm)===hex(xmm),'Any unsupported lane rejects the entire operation atomically');rejected++;}
            else{check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===B+BigInt(code.length),'Packed sqrt precise retirement');
                check(hex(s.xmm)===hex(expected),'All sqrt lane bits match Intel '+width+'/'+form);
                check(s.mxcsr===c.csr,'Aggregate precision sticky flags match Intel');executed++;}
            check(s.flags===0xad7&&s.registers.every((x,i)=>x===regs[i]),'Packed sqrt preserves all integer state');
        }
    }
    for(const width of [32,64])for(const fault of ['missing','short','denied','alignment','lock','truncated']) {
        const code=[...(fault==='lock'?[0xf0]:[]),...(width===64?[0x66]:[]),15,0x51,...(fault==='truncated'?[]:[0])],m=new E.GuestMemory(),regs=Array(16).fill(0n),xmm=new Uint8Array(256).fill(0x43),address=D+(fault==='alignment'?1n:0n);
        m.map(B,4096,5,code);if(fault!=='missing')m.map(address,fault==='short'?15:16,fault==='denied'?E.WRITE:E.READ);regs[0]=address;
        m.setState({rip:B,registers:regs,xmm,flags:0xad7,mxcsr:0x1f80});const r=await E.compile(m,B,code),status=r.run(1),s=m.state();
        check(status===(['lock','truncated'].includes(fault)?E.STATUS.UNSUPPORTED:fault==='alignment'?E.STATUS.ALIGNMENT_FAULT:E.STATUS.MEMORY_FAULT)&&!s.retired&&s.rip===B,'Packed sqrt exact memory or encoding fault');
        check(hex(s.xmm)===hex(xmm)&&s.mxcsr===0x1f80&&s.flags===0xad7&&s.registers.every((x,i)=>x===regs[i]),'Packed sqrt fault preserves complete architectural state');
    }
    console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:4096,executed,rejected,specialValuesSupported:false,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
