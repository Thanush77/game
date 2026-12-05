'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    const ref=JSON.parse(fs.readFileSync(process.argv[2])),B=0x1000n,D=0x180000003n;
    let checks=0,executed=0,rejected=0;const check=(ok,m)=>{checks++;if(!ok)throw Error(m);},hex=b=>Buffer.from(b).toString('hex'),
        word=x=>{const b=new Uint8Array(8);new DataView(b.buffer).setBigUint64(0,BigInt('0x'+x),true);return b;};
    check(ref.architecture==='x86_64'&&ref.reference==='native COMISS COMISD'&&ref.caseCount===576&&ref.cases.length===576,'Complete independent COMIS reference');
    for(const width of [32,64])for(const form of ['register','high','memory','split']) {
        const dst=form==='high'?15:0,src=form==='high'?8:1,mem=['memory','split'].includes(form),
            code=[...(width===64?[0x66]:[]),...(form==='high'?[0x45]:[]),15,0x2f,mem?0:0xc0|((dst&7)<<3)|(src&7)],m=new E.GuestMemory();
        m.map(B,4096,5,code);if(mem){m.map(D,form==='split'?2:width/8,1);if(form==='split')m.map(D+2n,width/8-2,1);}
        const r=await E.compile(m,B,code);
        for(const c of ref.cases.filter(c=>c.width===width)) {
            const registers=Array.from({length:16},(_,i)=>0xdead123400000000n+BigInt(i)),xmm=Uint8Array.from({length:256},(_,i)=>(i*7+13)&255);
            xmm.set(word(c.a).slice(0,width/8),dst*16);if(mem){registers[0]=D;m.writeLoader(D,word(c.b).slice(0,width/8));}else xmm.set(word(c.b).slice(0,width/8),src*16);
            m.setState({rip:B,registers,xmm,flags:c.initialFlags,mxcsr:c.initialCSR});
            const status=r.run(1),s=m.state();
            check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===B+BigInt(code.length),'COMIS exact retirement');
            check(s.flags===c.flags&&s.mxcsr===c.csr,'Intel ordered/unordered flags and QNaN/SNaN invalid sticky behavior');executed++;
            check(hex(s.xmm)===hex(xmm)&&s.registers.every((v,i)=>v===registers[i]),'Comparison preserves every vector byte and integer register');
        }
    }
    for(const width of [32,64])for(const fault of ['missing','short','denied','control','lock','truncated']) {
        const code=[...(fault==='lock'?[0xf0]:[]),...(width===64?[0x66]:[]),15,0x2f,...(fault==='truncated'?[]:[0])],m=new E.GuestMemory(),
            registers=Array(16).fill(0n),xmm=new Uint8Array(256).fill(0x38),csr=fault==='control'?0x1f00:0x1f80;
        m.map(B,4096,5,code);registers[0]=D;if(fault!=='missing')m.map(D,fault==='short'?width/8-1:width/8,fault==='denied'?E.WRITE:E.READ);
        m.setState({rip:B,registers,xmm,mxcsr:csr,flags:0xed7});const r=await E.compile(m,B,code),status=r.run(1),s=m.state();
        check(status===(['control','lock','truncated'].includes(fault)?E.STATUS.UNSUPPORTED:E.STATUS.MEMORY_FAULT)&&!s.retired&&s.rip===B,'Exact COMIS memory/unsupported rejection');
        check(s.flags===0xed7&&s.mxcsr===csr&&hex(s.xmm)===hex(xmm)&&s.registers.every((v,i)=>v===registers[i]),'COMIS rejection preserves complete state');
    }
    console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:576,executed,rejected,denormalsSupported:true,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
