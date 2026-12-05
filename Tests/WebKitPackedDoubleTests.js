'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    const ref=JSON.parse(fs.readFileSync(process.argv[2])),B=0x1000n,D=0x180000000n;
    let checks=0,executed=0,rejected=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);},hex=b=>Buffer.from(b).toString('hex'),bytes=s=>Uint8Array.from(Buffer.from(s,'hex'));
    check(ref.architecture==='x86_64'&&ref.reference==='native CVTTPD2DQ CVTDQ2PD'&&ref.caseCount===4096&&ref.cases.length===4096,'Complete Intel packed double conversion reference');
    for(const op of ['truncate','promote'])for(const form of ['low','high','alias','memory','split']) {
        const dst=form==='low'?0:15,src=form==='alias'?dst:form==='low'?1:8,mem=['memory','split'].includes(form),rm=mem?9:src,
            rex=0x40|(dst>=8?4:0)|(rm>=8?1:0),encoding=[op==='truncate'?0x66:0xf3,...(rex===0x40?[]:[rex]),15,0xe6,(mem?0:0xc0)|((dst&7)<<3)|(rm&7)],
            address=D+(op==='promote'?3n:0n),length=op==='truncate'?16:8,m=new E.GuestMemory();
        m.map(B,4096,5,encoding);if(mem){m.map(address,form==='split'?3:length,1);if(form==='split')m.map(address+3n,length-3,1);}
        const r=await E.compile(m,B,encoding);
        for(const c of ref.cases.filter(c=>c.op===op)) {
            const registers=Array.from({length:16},(_,i)=>0xdead123400000000n+BigInt(i)),xmm=Uint8Array.from({length:256},(_,i)=>(i*19+31)&255),input=bytes(c.input);
            if(mem){registers[9]=address;m.writeLoader(address,input.slice(0,length));}else xmm.set(input,src*16);
            m.setState({rip:B,registers,xmm,mxcsr:c.initialCSR,flags:0xad7});const prior=m.state(),expected=xmm.slice();expected.set(bytes(c.output),dst*16);
            const allowed=op==='promote'||(c.initialCSR&0x1f80)===0x1f80,status=r.run(1),s=m.state();
            if(!allowed){check(status===E.STATUS.UNSUPPORTED&&!s.retired&&s.rip===B&&hex(s.xmm)===hex(xmm)&&s.mxcsr===prior.mxcsr,'Explicit unsupported control is atomic');rejected++;}
            else{check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===B+BigInt(encoding.length),'Packed double conversion exact retirement');
                check(hex(s.xmm)===hex(expected),'All output and preserved XMM bits match Intel '+op+'/'+form);
                check(s.mxcsr===c.csr,'Sticky invalid/precision and RC-independent truncation agree with Intel');executed++;}
            check(s.flags===0xad7&&s.registers.every((v,i)=>v===registers[i]),'Conversions preserve every integer register and EFLAGS');
            if(mem)check(hex(m.read(address,length))===c.input.slice(0,length*2),'Conversion does not change or overread the memory operand');
        }
    }
    for(const op of ['truncate','promote'])for(const fault of ['missing','short','denied','control','lock','truncated']) {
        if(op==='promote'&&fault==='control')continue;
        const code=[...(fault==='lock'?[0xf0]:[]),op==='truncate'?0x66:0xf3,15,0xe6,...(fault==='truncated'?[]:[0])],m=new E.GuestMemory(),length=op==='truncate'?16:8,
            regs=Array(16).fill(0n),xmm=new Uint8Array(256).fill(0x9b),csr=fault==='control'?0xf80:0x1f80;
        m.map(B,4096,5,code);if(fault!=='missing')m.map(D,fault==='short'?length-1:length,fault==='denied'?E.WRITE:E.READ);regs[0]=D;
        m.setState({rip:B,registers:regs,xmm,mxcsr:csr,flags:0xad7});const r=await E.compile(m,B,code),status=r.run(1),s=m.state();
        check(status===(['control','lock','truncated'].includes(fault)?E.STATUS.UNSUPPORTED:E.STATUS.MEMORY_FAULT)&&!s.retired&&s.rip===B,'Exact packed conversion memory/control fault');
        check(hex(s.xmm)===hex(xmm)&&s.mxcsr===csr&&s.flags===0xad7&&s.registers.every((v,i)=>v===regs[i]),'Packed conversion fault has no partial architectural effects');
    }
    for(const csr of [0,0x40,0x6000,0x8000,0xffff]) {
        const m=new E.GuestMemory(),code=[0xf3,15,0xe6,0xc1],xmm=new Uint8Array(256),v=new DataView(xmm.buffer);
        v.setInt32(16,-2147483648,true);v.setInt32(20,2147483647,true);m.map(B,4096,5,code);m.setState({rip:B,xmm,mxcsr:csr});const r=await E.compile(m,B,code);
        check(r.run(0)===E.STATUS.BUDGET&&!m.state().retired,'Zero budget performs no exact promotion');
        check(r.run(1)===E.STATUS.DISPATCH&&m.state().mxcsr===csr&&new DataView(m.state().xmm.buffer).getFloat64(0,true)===-2147483648,'Int32 to double is exact even with unmasked exceptions and other controls');
    }
    console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:4096,executed,rejected,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
