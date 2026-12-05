'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js');
(async()=>{
    const ref=JSON.parse(fs.readFileSync(process.argv[2])),code=0x1000n,data=0x4000n;
    let checks=0,executed=0,rejected=0;
    const check=(ok,label)=>{checks++;if(!ok)throw Error(label);},
        bytes=s=>Uint8Array.from(s.match(/../g),v=>parseInt(v,16)),
        hex=b=>Buffer.from(b).toString('hex');
    check(ref.architecture==='x86_64'&&ref.reference==='native DIVPS'&&ref.caseCount===2048&&ref.cases.length===2048,'Complete Intel packed arithmetic reference');
    for(const op of ['divide'])for(const form of ['register','observed','high','memory','split','rip']) {
        const dst=form==='high'?15:form==='observed'?4:0,src=form==='high'?8:1,memory=['memory','split','rip'].includes(form),
            opcode=0x5e,
            encoding=form==='rip'?[15,opcode,5,0xf9,0x2f,0,0]:[...(form==='high'?[0x45]:[]),15,opcode,memory?0:0xc0|((dst&7)<<3)|(src&7)],
            m=new E.GuestMemory();
        m.map(code,4096,5,encoding);
        if(memory) {m.map(data,form==='split'?8:16,1);if(form==='split')m.map(data+8n,8,1);}
        const region=await E.compile(m,code,encoding);
        for(const [index,c] of ref.cases.entries())if(c.op===op) {
            const registers=Array.from({length:16},(_,i)=>0xdead123400000000n+BigInt(i)),
                xmm=Uint8Array.from({length:256},(_,i)=>(i*13+19)&255),a=bytes(c.a),b=bytes(c.b),output=bytes(c.output);
            xmm.set(a,dst*16);if(memory){registers[0]=data;m.writeLoader(data,b);}else xmm.set(b,src*16);
            m.setState({rip:code,registers,xmm,flags:0xad7,mxcsr:c.initialCSR});
            const before=m.state(),expected=xmm.slice();expected.set(output,dst*16);
            let allowed=(c.initialCSR&0x7f80)===0x1f80;
            const status=region.run(1),after=m.state(),label=op+'/'+form+'/'+index;
            if(!allowed) {
                check(status===E.STATUS.UNSUPPORTED&&after.retired===0&&after.rip===code,'Explicit arithmetic bounds '+label);
                check(hex(after.xmm)===hex(before.xmm)&&after.mxcsr===before.mxcsr,'Late-lane rejection publishes no partial state '+label);rejected++;
            }else {
                check(status===E.STATUS.DISPATCH&&after.retired===1&&after.rip===code+BigInt(encoding.length),'Exact retirement '+label);
                check(hex(after.xmm)===hex(expected),'Native lane bits '+label+' got '+hex(after.xmm.slice(dst*16,dst*16+16))+' expected '+c.output);
                check(after.mxcsr===c.csr,'Native sticky flags '+label+' got '+after.mxcsr+' expected '+c.csr);executed++;
            }
            check(after.flags===before.flags&&after.registers.every((v,i)=>v===registers[i]),'Integer state preserved '+label);
            if(memory)check(hex(m.read(data,16))===c.b,'Read-only source preserved '+label);
        }
    }
    // Aliasing selects the original source for every lane; zero budget does no work.
    for(const opcode of [0x5e]) {
        const encoding=[0x45,15,opcode,0xff],m=new E.GuestMemory();m.map(code,4096,5,encoding);
        const xmm=new Uint8Array(256),v=new DataView(xmm.buffer);
        [1,2,-3,4].forEach((x,i)=>v.setFloat32(15*16+i*4,x,true));m.setState({rip:code,xmm});
        const r=await E.compile(m,code,encoding);
        check(r.run(0)===E.STATUS.BUDGET&&hex(m.state().xmm)===hex(xmm),'Zero-budget alias unchanged');
        check(r.run(1)===E.STATUS.DISPATCH,'Aliased high XMM executes');
        if(opcode===0x5e)[1,1,1,1].forEach((x,i)=>v.setFloat32(15*16+i*4,x,true));
        check(hex(m.state().xmm)===hex(xmm),'Alias preserves original lanes');
    }
    for(const opcode of [0x5e])for(const fault of ['missing','short','denied','split-denied','alignment','unmasked','lock','prefix']) {
        const encoding=[...(fault==='lock'?[0xf0]:fault==='prefix'?[0x66,0xf3]:[]),15,opcode,0],m=new E.GuestMemory(),
            address=data+(fault==='alignment'?1n:0n),registers=Array(16).fill(0n),xmm=new Uint8Array(256).fill(0x32),
            csr=fault==='unmasked'?0x1f00:0x1f80;
        m.map(code,4096,5,encoding);registers[0]=address;
        if(fault!=='missing')m.map(address,fault==='short'?15:fault==='split-denied'?8:16,fault==='denied'?E.WRITE:E.READ);
        if(fault==='split-denied')m.map(address+8n,8,0);
        m.setState({rip:code,registers,xmm,flags:0xad7,mxcsr:csr});const r=await E.compile(m,code,encoding),status=r.run(1),s=m.state();
        const expected=['lock','prefix','unmasked'].includes(fault)?E.STATUS.UNSUPPORTED:fault==='alignment'?E.STATUS.ALIGNMENT_FAULT:E.STATUS.MEMORY_FAULT;
        check(status===expected&&s.retired===0&&s.rip===code,'Exact memory/control fault '+opcode+'/'+fault);
        check(hex(s.xmm)===hex(xmm)&&s.mxcsr===csr&&s.flags===0xad7&&s.registers.every((v,i)=>v===registers[i]),'Fault preserves full architectural state');
    }
    console.log(JSON.stringify({passed:true,checks,nativeReferenceCases:ref.caseCount,executed,rejected,
        specialValues:true,nonDefaultRounding:false,gameplayQualified:false}));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
