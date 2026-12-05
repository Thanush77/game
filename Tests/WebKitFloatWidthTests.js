/* Real native Intel results, exact state and atomic failure checks. */
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm);
    if(node){module.exports=api;if(require.main===module)api.run(async()=>new Uint8Array(require('fs').readFileSync(process.argv[2])))
        .then(r=>console.log(JSON.stringify(r))).catch(e=>{console.error(e.stack);process.exitCode=1;});}
    else root.PCWebKitFloatWidthTests=api;
})(globalThis,function(E){'use strict';
const bytes=t=>Uint8Array.from(t.match(/../g),x=>parseInt(x,16)),hex=b=>Array.from(b,x=>x.toString(16).padStart(2,'0')).join(''),DATA=0x10000000n;
async function run(resource) {
    const started=performance.now(),reference=JSON.parse(new TextDecoder().decode(await resource('sqrt-reference.json')));
    let checks=0,executed=0,rejected=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
    check(reference.architecture==='x86_64'&&reference.reference==='native SQRTSS and SQRTSD'&&reference.caseCount===1024&&reference.widthConversionCases.length===1024,'Complete actual Intel scalar width conversion reference');
    for(const width of [32,64])for(const form of [0,1,2,3]) {
        const m=new E.GuestMemory(),dst=form>=2?15:0,src=form===2?15:form===3?8:1,base=form===3?9:0,
            memory=form===1||form===3,rm=memory?base:src,rex=0x40|(dst>=8?4:0)|(rm>=8?1:0),
            code=[width===32?0xf3:0xf2,...(rex===0x40?[]:[rex]),0x0f,0x5a,(memory?0:0xc0)|((dst&7)<<3)|(rm&7)];
        m.map(0x1000n,4096,E.READ|E.EXEC,code);if(memory)m.map(DATA+3n,width/8,E.READ);
        const r=await E.compile(m,0x1000n,code);
        for(const [i,c] of reference.widthConversionCases.entries())if(c.width===width) {
            const gpr=Array.from({length:16},(_,j)=>0xdeadbeef12340000n+BigInt(j)),xmm=Uint8Array.from({length:256},(_,j)=>(j*13+47)&255),b=bytes(c.b);
            xmm.set(bytes(c.a),dst*16);if(memory){gpr[base]=DATA+3n;m.writeLoader(DATA+3n,b.slice(0,width/8));}else xmm.set(b,src*16);
            m.setState({rip:0x1000n,registers:gpr,xmm,flags:c.initialFlags,mxcsr:c.initialCSR});const before=m.state(),v=new DataView(b.buffer),
                bits=width===32?BigInt(v.getUint32(0,true)):v.getBigUint64(0,true),sign=1n<<BigInt(width-1),fraction=width===32?0x7fffffn:0xfffffffffffffn,
                exp=width===32?0x7f800000n:0x7ff0000000000000n,
                outBits=new DataView(bytes(c.value).buffer).getUint32(0,true),outExp=outBits&0x7f800000,
                supported=(c.initialCSR&0x7f80)===0x1f80&&(bits&exp)!==exp&&(!(!(bits&exp)&&!!(bits&fraction)))&&
                    (width===32||(outExp!==0x7f800000&&outExp!==0x800000&&!(outExp===0&&(outBits&0x7fffff))&&(!(bits&(sign-1n))||!!(outBits&0x7fffffff)))),
                status=r.run(1),after=m.state(),label=width+'/'+form+'/'+i;
            check(after.registers.every((x,j)=>x===before.registers[j])&&after.flags===before.flags,'All GPRs and flags preserved '+label);
            if(!supported) {
                check(status===E.STATUS.UNSUPPORTED&&after.retired===0&&after.rip===before.rip&&hex(after.xmm)===hex(before.xmm)&&after.mxcsr===before.mxcsr,'Unsupported controls/value leaves exact state intact '+label);rejected++;continue;
            }
            const expected=before.xmm.slice();expected.set(bytes(c.value).slice(0,(96-width)/8),dst*16);
            check(status===E.STATUS.DISPATCH&&after.retired===1&&after.rip===0x1000n+BigInt(code.length),'Exact one-instruction retirement '+label);
            check(hex(after.xmm)===hex(expected),'Result, aliased source and all untouched vector lanes match Intel '+label);
            check(after.mxcsr===c.csr,'Precision/sticky MXCSR matches Intel '+label+' got '+after.mxcsr+' expected '+c.csr);executed++;
        }
    }
    for(const width of [32,64])for(const readable of [width/8-1,width/8]) {
        const m=new E.GuestMemory(),code=[width===32?0xf3:0xf2,0x0f,0x5a,0x00];m.map(0x1000n,4096,E.READ|E.EXEC,code);m.map(DATA+3n,readable,E.READ);
        const data=new Uint8Array(width/8);new DataView(data.buffer)[width===32?'setUint32':'setBigUint64'](0,width===32?0x40800000:0x4010000000000000n,true);
        m.writeLoader(DATA+3n,data.slice(0,readable));const registers=Array(16).fill(0n);registers[0]=DATA+3n;
        m.setState({rip:0x1000n,registers,xmm:new Uint8Array(256).fill(0x55),flags:0xad7,mxcsr:0x1fa5});const before=m.state(),r=await E.compile(m,0x1000n,code),status=r.run(1),after=m.state();
        if(readable<width/8)check(status===E.STATUS.MEMORY_FAULT&&after.retired===0&&after.rip===before.rip&&hex(after.xmm)===hex(before.xmm)&&after.mxcsr===before.mxcsr,'Short scalar memory faults before architectural effects');
        else check(status===E.STATUS.DISPATCH&&after.retired===1,'Exact scalar memory width succeeds without overread');
    }
    return {passed:true,checks,executed,rejected,referenceCases:1024,elapsedMs:performance.now()-started,gtaVTested:false};
}return {run};});
