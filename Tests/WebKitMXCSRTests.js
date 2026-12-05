'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    const ref=JSON.parse(fs.readFileSync(process.argv[2])),B=0x1000n,D=0x180000003n;
    let checks=0;const check=(ok,m)=>{checks++;if(!ok)throw Error(m);},hex=x=>Buffer.from(x).toString('hex'),
        word=x=>{const b=new Uint8Array(4);new DataView(b.buffer).setUint32(0,x,true);return b;},
        registers=()=>Array.from({length:16},(_,i)=>0xdead123400000000n+BigInt(i)),xmm=Uint8Array.from({length:256},(_,i)=>(i*29+17)&255);
    check(ref.architecture==='x86_64'&&ref.reference==='native LDMXCSR STMXCSR'&&ref.caseCount===65536&&ref.values.length===65536,'Complete native control-register reference');
    for(const store of [false,true])for(const form of ['base','high','stack','split','fs','rip']) {
        const field=store?3:2,mem=form==='rip'?0x7003n:D,
            tail=form==='high'?[0x40|(field<<3)|5,0]:form==='stack'?[0x80|(field<<3)|4,0x24,0x80,0,0,0]:
                form==='rip'?[(field<<3)|5,0xfc,0x5f,0,0]:[field<<3],
            code=[...(form==='fs'?[0x64]:[]),...(form==='high'?[0x41]:[]),15,0xae,...tail],m=new E.GuestMemory();
        m.map(B,4096,5,code);m.map(mem,form==='split'?3:4,3);if(form==='split')m.map(mem+3n,1,3);
        const r=await E.compile(m,B,code),regs=registers();regs[form==='high'?13:form==='stack'?4:0]=mem-(form==='stack'?0x80n:form==='fs'?0x100000000n:0n);
        for(let value=0;value<65536;value+=form==='base'?1:131) {
            const initial=store?value:0xa5d7;m.writeLoader(mem,word(store?0xfedcba98:value));
            m.setState({rip:B,registers:regs,xmm,flags:0xad7,mxcsr:initial,fsBase:0x100000000n});
            const status=r.run(1),s=m.state();
            check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===B+BigInt(code.length),'Control instruction retires once '+store+'/'+form+'/'+value);
            check(s.mxcsr===(store?initial:ref.values[value]),'Control load preserves all supported bits');
            check(new DataView(m.read(mem,4).buffer).getUint32(0,true)===(store?ref.values[value]:value),'Store writes exactly the native DWORD');
            check(s.flags===0xad7&&hex(s.xmm)===hex(xmm)&&s.registers.every((x,i)=>x===regs[i])&&s.fsBase===0x100000000n,'Integer/vector/segment state is untouched');
        }
    }
    for(const store of [false,true])for(const fault of ['missing','short','denied','split-denied','reserved','lock','prefix','register','other-group','truncated','budget']) {
        if(store&&fault==='reserved')continue;
        const field=store?3:2,code=[...(fault==='lock'?[0xf0]:fault==='prefix'?[0xf3]:[]),15,0xae,
            // /0 is now implemented FXSAVE; /1 FXRSTOR stays unsupported.
            ...(fault==='truncated'?[]:[fault==='register'?0xc0|(field<<3):fault==='other-group'?8:field<<3])],
            m=new E.GuestMemory(),regs=registers();regs[0]=D;m.map(B,4096,5,code);
        if(fault!=='missing') {
            const size=fault==='short'?3:fault==='split-denied'?2:4;
            m.map(D,size,fault==='denied'?(store?1:2):3,new Uint8Array(size).fill(0x80));
            if(fault==='split-denied')m.map(D+2n,2,store?1:2,[0x81,0x82]);
            if(fault==='reserved')m.writeLoader(D,word(0x10000));
        }
        m.setState({rip:B,registers:regs,xmm,flags:0xad7,mxcsr:0x9fc5});
        const r=await E.compile(m,B,code),before=fault==='missing'?null:m.read(D,fault==='short'?3:4,0),
            expected=fault==='budget'?E.STATUS.BUDGET:['reserved','lock','prefix','register','other-group','truncated'].includes(fault)?E.STATUS.UNSUPPORTED:E.STATUS.MEMORY_FAULT,
            status=r.run(fault==='budget'?0:1),s=m.state();
        check(status===expected&&!s.retired&&s.rip===B,'Exact control-register memory/encoding/budget rejection '+store+'/'+fault);
        check(s.mxcsr===0x9fc5&&s.flags===0xad7&&hex(s.xmm)===hex(xmm)&&s.registers.every((x,i)=>x===regs[i]),'Failed control operation is architecturally atomic');
        if(before)check(hex(m.read(D,before.length,0))===hex(before),'Failed store has no partial memory effects');
    }
    // A completed store into its own code must leave the translated region.
    {const m=new E.GuestMemory(),code=[15,0xae,0x18,0x90,0x90,0x90],regs=registers();m.map(B,4096,7,code);regs[0]=B+2n;
        m.setState({rip:B,registers:regs,mxcsr:0x9fc5});const r=await E.compile(m,B,code);
        check(r.run(1)===E.STATUS.INVALIDATED&&m.state().retired===1&&m.state().rip===B+3n,'Self-modifying store completes then invalidates');
        check(hex(m.read(B+2n,4))===hex(word(0x9fc5)),'Self-modifying store writes exact CSR');}
    // Interleaving independent CPU contexts must not leak a native/JS global CSR.
    {const a=new E.GuestMemory(),b=new E.GuestMemory(),code=[15,0xae,0x10],regs=registers();regs[0]=D;
        for(const [m,v]of [[a,0x1f80],[b,0xffc5]]){m.map(B,4096,5,code);m.map(D,4,1,word(v));m.setState({rip:B,registers:regs});}
        const ar=await E.compile(a,B,code),br=await E.compile(b,B,code);ar.run(1);br.run(1);
        check(a.state().mxcsr===0x1f80&&b.state().mxcsr===0xffc5,'Per-thread/process control storage stays private');}
    console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:65536,reservedBitsGPDelivered:false,physicalIPhoneTested:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
