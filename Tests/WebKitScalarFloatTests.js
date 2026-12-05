/* Scalar SSE correctness against independent Intel x64 instructions.
 * Resource callback receives scalar-float-reference.json (UTF-8 bytes).
 * Binary32 models masked nearest-even special/denormal/underflow/overflow.
 * Binary64 arithmetic keeps its bounded finite subset; unsupported controls
 * remain explicit rather than claiming unmasked exception delivery.
 */
(function(root,factory) {
    const node=typeof module==='object' && module.exports,
        api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm);
    if(node) {
        module.exports=api;
        if(require.main===module)api.run(async()=>new Uint8Array(require('fs').readFileSync(process.argv[2])))
            .then(report=>console.log(JSON.stringify(report))).catch(error=>{console.error(error.stack);process.exitCode=1;});
    } else root.PCScalarFloatTests=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(E) {
    'use strict';
    const DATA=0x10000000n,hex=bytes=>Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join(''),
        bytes=text=>Uint8Array.from(text.match(/../g)||[],x=>parseInt(x,16)),word=value=>
            Uint8Array.from({length:8},(_,i)=>Number(value>>BigInt(i*8)&255n));
    function scalar(vector,width) {
        const v=new DataView(vector.buffer,vector.byteOffset,vector.byteLength);
        return width===32?BigInt(v.getUint32(0,true)):v.getBigUint64(0,true);
    }
    function shape(c,high) {
        const dst=high?15:0,src=high?8:1,base=high?9:0,memory=c.source===1 || c.source===3,
            store=c.op==='move' && c.source>=2;
        let prefix=c.floatWidth===32?0xf3:0xf2,opcode=({convert:0x2a,truncate:0x2c,move:store?0x11:0x10,
            add:0x58,multiply:0x59,subtract:0x5c,divide:0x5e,compare:0x2e})[c.op];
        if(c.op==='compare')prefix=c.floatWidth===32?0:0x66;
        let field=store?src:dst,rm=memory?base:store?dst:c.op==='convert'?base:src,
            rex=0x40|((c.op==='convert' || c.op==='truncate') && c.width===64?8:0)|(field>=8?4:0)|(rm>=8?1:0);
        return {dst,src,base,memory,store,code:[...(prefix?[prefix]:[]),...(rex!==0x40?[rex]:[]),0x0f,opcode,
            (memory?0:0xc0)|((field&7)<<3)|(rm&7)]};
    }
    function classify(raw,width) {
        const fraction=width===32?0x7fffffn:0xfffffffffffffn,exp=width===32?0x7f800000n:0x7ff0000000000000n,
            absolute=width===32?0x7fffffffn:0x7fffffffffffffffn;
        return {finite:(raw&exp)!==exp,denormal:!(raw&exp) && !!(raw&fraction),zero:!(raw&absolute)};
    }
    function supported(c) {
        if(['convert','truncate','move'].includes(c.op))return true;
        const a=classify(scalar(bytes(c.a),c.floatWidth),c.floatWidth),b=classify(scalar(bytes(c.b),c.floatWidth),c.floatWidth),
            c2=classify(scalar(bytes(c.value),c.floatWidth),c.floatWidth);
        if(c.op==='compare')return true;
        if(c.floatWidth===32)return true;
        if(a.denormal || b.denormal)return false;
        if(!a.finite || !b.finite || !c2.finite || c2.denormal)return false;
        if(c.op==='divide' && b.zero)return false;
        if(['multiply','divide'].includes(c.op)) {
            const raw=scalar(bytes(c.value),c.floatWidth),exp=c.floatWidth===32?0x7f800000n:0x7ff0000000000000n,
                smallestExponent=c.floatWidth===32?0x800000n:0x10000000000000n;
            if((raw&exp)===smallestExponent)return false;
        }
        if(['multiply','divide'].includes(c.op) && !a.zero && !b.zero && c2.zero)return false;
        return true;
    }
    async function run(resource) {
        if(typeof resource!=='function')throw Error('Native scalar reference resource required');
        const started=performance.now(),reference=JSON.parse(new TextDecoder().decode(await resource('scalar-float-reference.json')));
        let checks=0,executed=0,rejected=0;const byOperation={};
        const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
        check(reference.architecture==='x86_64' && reference.reference==='native legacy scalar SSE instructions' &&
            Array.isArray(reference.cases) && reference.cases.length===reference.caseCount && reference.caseCount===14336,
            'Complete independent native x64 scalar reference');
        const memory=new E.GuestMemory(256),plans=new Map();memory.map(DATA,8192,E.READ|E.WRITE);
        for(const c of reference.cases)for(const high of [false,true]) {
            const s=shape(c,high),key=s.code.join(',');if(!plans.has(key))plans.set(key,{...s,address:0x1000n+BigInt(plans.size*4096)});
        }
        // Map all code first: mapping generations deliberately invalidate
        // compiled regions. No mappings change during the vector comparison.
        memory.mapMany([...plans.values()].map(s=>({address:s.address,size:4096,permissions:E.READ|E.EXEC,bytes:s.code})));
        for(const s of plans.values())s.region=await E.compile(memory,s.address,s.code);
        for(const [i,c] of reference.cases.entries()) {
            const high=!!(i&1),s=plans.get(shape(c,high).code.join(',')),registers=Array.from({length:16},(_,r)=>
                0x1020304050607080n+BigInt(r)),xmm=Uint8Array.from({length:256},(_,j)=>(j*17+37)&255),
                a=bytes(c.a),b=bytes(c.b),integer=BigInt('0x'+c.integer),address=DATA+BigInt(i%9);
            xmm.set(a,s.dst*16);
            if(c.op!=='convert')xmm.set(b,s.src*16);
            if(c.op==='convert')registers[s.base]=integer;
            if(c.op==='truncate')registers[s.dst]=integer;
            if(s.memory)registers[s.base]=address;
            memory.writeLoader(address,c.op==='convert'?word(integer):s.store?a:b);
            memory.setState({rip:s.address,registers,xmm,mxcsr:c.initialCSR,flags:c.initialFlags});
            const before=memory.state(),expectedSupported=supported(c),status=s.region.run(1),state=memory.state(),
                label=c.op+'/'+c.width+'/'+c.floatWidth+'/'+c.source+'/'+i;
            if(!expectedSupported) {
                check(status===E.STATUS.UNSUPPORTED && state.rip===before.rip && state.retired===0,'Explicit arithmetic bound '+label);
                check(hex(state.xmm)===hex(before.xmm) && state.registers.every((v,r)=>v===before.registers[r]) &&
                    state.mxcsr===before.mxcsr && state.flags===before.flags,'Unsupported operation has no architectural effects '+label);rejected++;continue;
            }
            check(status===E.STATUS.DISPATCH && state.rip===s.address+BigInt(s.code.length) && state.retired===1,
                'One scalar instruction executes precisely '+label);
            check(state.mxcsr===c.csr,'MXCSR rounding/sticky exception flags match native '+label+' got '+state.mxcsr+' expected '+c.csr);
            check(state.flags===c.flags,'EFLAGS match native '+label);
            const expectedXmm=before.xmm.slice();
            if(!['compare','truncate'].includes(c.op) && !(c.op==='move' && c.source===3))expectedXmm.set(bytes(c.value),s.dst*16);
            check(hex(state.xmm)===hex(expectedXmm),'Destination and all upper/other XMM lanes match native '+label);
            const expectedRegisters=before.registers.slice();if(c.op==='truncate')expectedRegisters[s.dst]=BigInt('0x'+c.scalarResult);
            check(state.registers.every((v,r)=>v===expectedRegisters[r]),'All GPRs match native '+label);
            if(c.op==='move' && c.source===3)check(hex(memory.read(address,16))===c.value,'Only scalar memory destination bytes changed '+label);
            executed++;byOperation[c.op]=(byOperation[c.op]||0)+1;
        }
        check(reference.wordShuffleCases?.length===512,'Every immediate for original native PSHUFLW/PSHUFHW');
        const shuffleMemory=new E.GuestMemory(16),shuffleBase=0x2000n,shuffleData=0x100000n,
            shuffleCode=new Uint8Array(8192),shufflePlans=[];
        for(const [i,c] of reference.wordShuffleCases.entries()) {
            const highRegister=!!(i&2),fromMemory=!!(i&1),dst=highRegister?15:0,src=highRegister?8:1,
                base=highRegister?9:0,rm=fromMemory?base:src,rex=0x40|(dst>=8?4:0)|(rm>=8?1:0),
                code=[c.high?0xf3:0xf2,...(rex===0x40?[]:[rex]),0x0f,0x70,
                    (fromMemory?0:0xc0)|((dst&7)<<3)|(rm&7),c.immediate];
            shuffleCode.set(code,i*16);shufflePlans.push({dst,src,base,fromMemory,code,address:shuffleBase+BigInt(i*16),c});
        }
        shuffleMemory.map(shuffleBase,8192,E.READ|E.EXEC,shuffleCode);shuffleMemory.map(shuffleData,4096,E.READ|E.WRITE);
        for(const s of shufflePlans) {
            const region=await E.compile(shuffleMemory,s.address,s.code),registers=Array.from({length:16},(_,i)=>BigInt(i+17)),
                xmm=Uint8Array.from({length:256},(_,i)=>(i*13+5)&255),input=bytes(s.c.input);
            xmm.set(input,s.src*16);registers[s.base]=shuffleData;shuffleMemory.writeLoader(shuffleData,input);
            shuffleMemory.setState({rip:s.address,registers,xmm,flags:0xad7,mxcsr:0x3fa5});
            check(region.run(1)===E.STATUS.DISPATCH,'Native word shuffle executes');
            const state=shuffleMemory.state(),expected=xmm.slice();expected.set(bytes(s.c.value),s.dst*16);
            check(hex(state.xmm)===hex(expected) && state.flags===0xad7 && state.mxcsr===0x3fa5 &&
                state.registers.every((v,i)=>v===registers[i]),'Native word shuffle lanes and preserved architectural state');
        }
        for(const high of [false,true]) {
            const m=new E.GuestMemory(),code=high?[0x66,0x45,0x0f,0xd7,0xf8]:[0x66,0x0f,0xd7,0xc1],dst=high?15:0,src=high?8:1;
            m.map(0x1000n,4096,5,code);const r=await E.compile(m,0x1000n,code);
            for(const c of reference.wordShuffleCases) {
                const registers=Array(16).fill(0xdeadbeef12345678n),xmm=new Uint8Array(256).fill(0xa5);
                xmm.set(bytes(c.input),src*16);m.setState({rip:0x1000n,registers,xmm,flags:0xad7,mxcsr:0x1fa5});
                check(r.run(1)===E.STATUS.DISPATCH && m.state().registers[dst]===BigInt(c.byteSignMask),
                    'Native PMOVMSKB sign bits and zero-extended destination');
                const after=m.state();check(hex(after.xmm)===hex(xmm) && after.flags===0xad7 && after.mxcsr===0x1fa5 &&
                    after.registers.every((v,i)=>i===dst || v===registers[i]),'PMOVMSKB preserves all other state');
            }
        }
        check(reference.packedPromotionCases?.length===512,'Complete native CVTPS2PD reference');
        let promotionExecutions=0;
        for(const form of [0,1,2]) {
            const m=new E.GuestMemory(),dst=form===2?15:0,src=form===2?15:7,
                code=form===1?[0x0f,0x5a,0x00]:form===2?[0x45,0x0f,0x5a,0xff]:[0x0f,0x5a,0xc7];
            m.map(0x1000n,4096,E.READ|E.EXEC,code);
            // Exactly eight readable bytes, deliberately unaligned, proves
            // this instruction doesn't overread the m64 operand as m128.
            if(form===1)m.map(DATA+3n,8,E.READ);
            const r=await E.compile(m,0x1000n,code);
            for(const c of reference.packedPromotionCases) {
                const registers=Array.from({length:16},(_,i)=>0x1234567800000000n+BigInt(i)),
                    xmm=Uint8Array.from({length:256},(_,i)=>(i*11+29)&255);
                xmm.set(bytes(c.input),src*16);registers[0]=DATA+3n;
                if(form===1)m.writeLoader(DATA+3n,bytes(c.input).slice(0,8));
                m.setState({rip:0x1000n,registers,xmm,mxcsr:c.initialCSR,flags:c.initialFlags});
                const before=m.state(),status=r.run(1),after=m.state(),expected=xmm.slice();
                expected.set(bytes(c.value),dst*16);
                check(status===E.STATUS.DISPATCH && after.retired===1 && after.rip===0x1000n+BigInt(code.length),
                    'Packed promotion exact retirement');
                check(hex(after.xmm)===hex(expected),'Native packed promotion lane bits, NaN payload and signed zero');
                check(after.mxcsr===c.csr && after.flags===c.flags && after.registers.every((v,i)=>v===before.registers[i]),
                    'Native packed promotion DAZ/FTZ/rounding/sticky flags and preserved GPRs');
                promotionExecutions++;
            }
            m.setState({rip:0x1000n});const prior=m.state();
            check(r.run(0)===E.STATUS.BUDGET && hex(m.state().xmm)===hex(prior.xmm) && !m.state().retired,
                'Zero budget leaves packed promotion untouched');
        }
        check(reference.packedViewportCases?.length===1536,'Native packed viewport arithmetic and conversion vectors');
        let viewportExecuted=0,viewportRejected=0;
        for(const form of [0,1,2])for(const op of ['truncate','add','subtract']) {
            const m=new E.GuestMemory(),dst=form===2?15:0,src=form===2?8:7,
                opcode=op==='truncate'?0x5b:op==='add'?0x58:0x5c,
                code=[...(op==='truncate'?[0xf3]:[]),...(form===2?[0x45]:[]),0x0f,opcode,
                    form===1?0:0xc0|((dst&7)<<3)|(src&7)];
            m.map(0x1000n,4096,E.READ|E.EXEC,code);if(form===1)m.map(DATA,16,E.READ);
            const r=await E.compile(m,0x1000n,code);
            for(const c of reference.packedViewportCases.filter(c=>c.op===op)) {
                const registers=Array.from({length:16},(_,i)=>0x1234567800000000n+BigInt(i)),
                    xmm=Uint8Array.from({length:256},(_,i)=>(i*11+29)&255),a=bytes(c.a),b=bytes(c.b),value=bytes(c.value);
                xmm.set(a,dst*16);xmm.set(b,src*16);registers[0]=DATA;
                if(form===1)m.writeLoader(DATA,b);
                m.setState({rip:0x1000n,registers,xmm,mxcsr:c.initialCSR,flags:c.initialFlags});
                let allowed=(c.initialCSR&(op==='truncate'?0x1f80:0x7f80))===0x1f80;
                const before=m.state(),status=r.run(1),after=m.state();
                if(!allowed) {
                    check(status===E.STATUS.UNSUPPORTED && after.rip===before.rip && !after.retired,
                        'Explicit packed floating bound');
                    check(hex(after.xmm)===hex(before.xmm) && after.mxcsr===before.mxcsr && after.flags===before.flags &&
                        after.registers.every((v,i)=>v===before.registers[i]),'Whole packed instruction rejection is atomic');
                    viewportRejected++;continue;
                }
                const expected=xmm.slice();expected.set(value,dst*16);
                check(status===E.STATUS.DISPATCH && after.retired===1 && after.rip===0x1000n+BigInt(code.length),
                    'Packed viewport instruction precise retirement');
                check(hex(after.xmm)===hex(expected),'Native packed arithmetic/conversion exact lanes');
                check(after.mxcsr===c.csr && after.flags===c.flags && after.registers.every((v,i)=>v===before.registers[i]),
                    'Native packed arithmetic/conversion sticky flags and preserved state');viewportExecuted++;
            }
        }
        check(reference.partialMoveCases?.length===640,'Native partial SSE move reference');
        for(const [i,c] of reference.partialMoveCases.entries()) {
            const high=!!(i&1),dst=high?15:0,src=c.alias?dst:high?8:1,base=high?9:0,
                rm=c.fromRegister?src:base,rex=0x40|(dst>=8?4:0)|(rm>=8?1:0),
                code=[...(c.prefix?[c.prefix]:[]),...(rex!==0x40?[rex]:[]),0x0f,c.opcode,
                    (c.fromRegister?0xc0:0)|((dst&7)<<3)|(rm&7)],m=new E.GuestMemory();
            m.map(0x1000n,4096,E.READ|E.EXEC,code);m.map(DATA+3n,16,E.READ|E.WRITE,bytes(c.b));
            const registers=Array.from({length:16},(_,j)=>0x1234567800000000n+BigInt(j)),
                xmm=Uint8Array.from({length:256},(_,j)=>(j*11+29)&255);
            xmm.set(bytes(c.a),dst*16);if(c.fromRegister)xmm.set(bytes(c.b),src*16);registers[base]=DATA+3n;
            m.setState({rip:0x1000n,registers,xmm,mxcsr:c.initialCSR,flags:c.initialFlags});
            const r=await E.compile(m,0x1000n,code),status=r.run(1),s=m.state(),expected=xmm.slice();
            expected.set(bytes(c.value),dst*16);
            check(status===E.STATUS.DISPATCH && s.retired===1 && s.rip===0x1000n+BigInt(code.length),
                'Partial move exact retirement');
            check(hex(s.xmm)===hex(expected) && hex(m.read(DATA+3n,16))===c.memory,
                'Native partial move chosen lane and preserved adjacent memory');
            check(s.flags===c.flags && s.mxcsr===c.csr && s.registers.every((v,j)=>v===registers[j]),
                'Partial moves preserve native flags, MXCSR and GPRs');
        }
        check(reference.packedUnpackCases?.length===256,'Native packed floating unpack reference');
        for(const c of reference.packedUnpackCases)for(const form of ['low','high','memory']) {
            const dst=form==='high'?15:0,src=c.alias&&form!=='memory'?dst:form==='high'?8:1,base=9,
                rm=form==='memory'?base:src,rex=0x40|(dst>=8?4:0)|(rm>=8?1:0),
                code=[...(c.prefix?[c.prefix]:[]),...(rex!==0x40?[rex]:[]),0x0f,c.opcode,(form==='memory'?0:0xc0)|((dst&7)<<3)|(rm&7)],m=new E.GuestMemory();
            m.map(0x1000n,4096,E.READ|E.EXEC,code);m.map(DATA,16,E.READ,bytes(c.b));
            const registers=Array.from({length:16},(_,j)=>0x7654321000000000n+BigInt(j)),xmm=Uint8Array.from({length:256},(_,j)=>(j*7+13)&255);
            xmm.set(bytes(c.a),dst*16);if(form!=='memory')xmm.set(bytes(c.b),src*16);registers[base]=DATA;
            m.setState({rip:0x1000n,registers,xmm,mxcsr:c.initialCSR,flags:c.initialFlags});const r=await E.compile(m,0x1000n,code);
            check(r.run(0)===E.STATUS.BUDGET&&hex(m.state().xmm)===hex(xmm),'Packed unpack zero budget preserves vectors');
            const status=r.run(1),s=m.state(),expected=xmm.slice();expected.set(bytes(c.value),dst*16);
            check(status===E.STATUS.DISPATCH&&s.retired===1&&s.rip===0x1000n+BigInt(code.length),'Packed unpack exact retirement');
            check(hex(s.xmm)===hex(expected)&&hex(m.read(DATA,16))===c.b,'Packed unpack native lane order, aliasing and preserved memory');
            check(s.mxcsr===c.csr&&s.flags===c.flags&&s.registers.every((v,j)=>v===registers[j]),'Packed unpack preserves native floating state and registers');
        }
        async function witness(code,{width=32,address=DATA,value=1n,mxcsr=0x1f80,permissions=E.READ|E.WRITE,
            bytesAvailable=16,expected=E.STATUS.MEMORY_FAULT,secondPermissions=null}={}) {
            const m=new E.GuestMemory(),base=0x1000n;m.map(base,4096,E.READ|E.EXEC,code);
            if(bytesAvailable)m.map(address,bytesAvailable,permissions,word(value).slice(0,Math.min(bytesAvailable,8)));
            if(secondPermissions!==null)m.map(address+BigInt(bytesAvailable),16,secondPermissions);
            const regs=Array(16).fill(0n),xmm=Uint8Array.from({length:256},(_,i)=>(i*7+11)&255);regs[0]=address;regs[9]=address;
            m.setState({rip:base,registers:regs,xmm,mxcsr,flags:0xad7,gsBase:0x400000n});
            const prior=m.state(),region=await E.compile(m,base,code),status=region.run(1),after=m.state();
            check(status===expected && after.rip===base && !after.retired,'Precise scalar rejection/fault '+code.join(','));
            check(hex(prior.xmm)===hex(after.xmm) && prior.registers.every((v,i)=>v===after.registers[i]) &&
                prior.flags===after.flags && prior.mxcsr===after.mxcsr,'No partial scalar effects '+code.join(','));
            if(expected===E.STATUS.MEMORY_FAULT)check(after.faultAccess===E.READ || after.faultAccess===E.WRITE,'Scalar fault records access');
            return {m,region,after,width};
        }
        const faultForms=[[0xf3,0x0f,0x2a,0x00],[0xf2,0x48,0x0f,0x2a,0x00],[0xf3,0x0f,0x10,0x00],
            [0xf2,0x0f,0x11,0x00],[0xf3,0x0f,0x58,0x00],[0xf2,0x0f,0x59,0x00],
            [0xf3,0x0f,0x5c,0x00],[0xf2,0x0f,0x5e,0x00],[0x0f,0x2e,0x00],[0x66,0x0f,0x2e,0x00],
            [0xf3,0x48,0x0f,0x2c,0x00],[0xf2,0x0f,0x2c,0x00],[0xf2,0x0f,0x70,0x00,0],[0xf3,0x0f,0x70,0x00,0xff],
            [0x0f,0x5a,0x00],[0xf3,0x0f,0x5b,0x00],[0x0f,0x5c,0x00],[0x0f,0x58,0x00]];
        for(const code of faultForms) {
            await witness(code,{bytesAvailable:0});
            await witness(code,{permissions:code.includes(0x11)?E.READ:E.WRITE});
            await witness(code,{bytesAvailable:2,secondPermissions:0});
        }
        for(const prefix of [0,0x66])for(const opcode of [0x12,0x13,0x16,0x17]) {
            const code=[...(prefix?[prefix]:[]),0x0f,opcode,0];
            await witness(code,{bytesAvailable:0});
            await witness(code,{permissions:opcode&1?E.READ:E.WRITE});
            await witness(code,{bytesAvailable:2,secondPermissions:0});
            if((opcode&1)||prefix)await witness([...code.slice(0,-1),0xc0],{expected:E.STATUS.UNSUPPORTED});
        }
        // Legacy packed shuffle m128 operands require 16-byte alignment:
        // Intel SDM Vol.2B, PSHUFLW/PSHUFHW/PSHUFD exception conditions.
        for(const prefix of [0x66,0xf2,0xf3])await witness([prefix,0x0f,0x70,0x00,0],
            {address:DATA+3n,expected:E.STATUS.ALIGNMENT_FAULT});
        for(const code of [[0xf3,0x0f,0x5b,0x00],[0x0f,0x5c,0x00],[0x0f,0x58,0x00]])
            await witness(code,{address:DATA+3n,expected:E.STATUS.ALIGNMENT_FAULT});
        for(const prefix of [0,0x66])for(const opcode of [0x14,0x15]) {
            const code=[...(prefix?[prefix]:[]),0x0f,opcode,0];
            await witness(code,{bytesAvailable:0});await witness(code,{permissions:E.WRITE});
            await witness(code,{bytesAvailable:8,secondPermissions:0});
            await witness(code,{address:DATA+3n,expected:E.STATUS.ALIGNMENT_FAULT});
        }
        // Memory source can cross separately backed readable mappings.
        for(const code of [[0xf3,0x0f,0x2a,0x00],[0xf2,0x48,0x0f,0x2a,0x00]]) {
            const m=new E.GuestMemory();m.map(0x1000n,4096,5,code);m.map(DATA,2,1,[1,0]);m.map(DATA+2n,6,1);
            const registers=Array(16).fill(0n);registers[0]=DATA;m.setState({rip:0x1000n,registers});
            const c=await E.compile(m,0x1000n,code);check(c.run(1)===E.STATUS.DISPATCH,'Split readable integer conversion source succeeds');
        }
        // Controls outside the supported floating exception model stop first.
        for(const mxcsr of [0x0f80,0x1f00,0x3f80,0x5f80,0x7f80])
            await witness([0xf3,0x0f,0x58,0xc1],{mxcsr,expected:E.STATUS.UNSUPPORTED});
        await witness([0xf3,0x48,0x0f,0x2a,0xc0],{mxcsr:0x0f80,expected:E.STATUS.UNSUPPORTED});
        await witness([0xf2,0x48,0x0f,0x2c,0xc0],{mxcsr:0x1f00,expected:E.STATUS.UNSUPPORTED});
        for(const mxcsr of [0x1f00,0x1e80])await witness([0x0f,0x5a,0xc7],{mxcsr,expected:E.STATUS.UNSUPPORTED});
        for(const code of [[0xf0,0xf3,0x0f,0x2a,0xc0],[0x66,0xf3,0x0f,0x2a,0xc0],[0xf3,0x0f,0x2a],
            [0x0f,0x2a,0xc0],[0xf2,0x0f,0x52,0xc1],[0x66,0x0f,0xd7,0x00],
            [0xf0,0x0f,0x5a,0xc7],[0x0f,0x5a]])await witness(code,{expected:E.STATUS.UNSUPPORTED});
        // Budget zero must not perform even a valid conversion.
        const sample=plans.values().next().value,registers=Array(16).fill(0n);registers[0]=16777217n;
        memory.setState({rip:sample.address,registers,mxcsr:0x1f80});const prior=memory.state();
        check(sample.region.run(0)===E.STATUS.BUDGET && hex(memory.state().xmm)===hex(prior.xmm) &&
            memory.state().mxcsr===prior.mxcsr && memory.state().rip===prior.rip,'Zero budget leaves scalar instruction unexecuted');
        return {passed:true,scope:'bounded scalar SSE against actual Intel x64 instructions',checks,nativeCases:reference.caseCount,
            executedCases:executed,explicitlyRejectedCases:rejected,byOperation,compiledForms:plans.size,nativeWordShuffleCases:512,nativeByteMaskCases:1024,
            nativePackedPromotionCases:512,packedPromotionExecutions:promotionExecutions,
            nativePackedViewportCases:1536,packedViewportExecuted:viewportExecuted,packedViewportRejected:viewportRejected,
            nativePartialMoveCases:640,nativePackedUnpackCases:256,
            elapsedMs:performance.now()-started,roundingModes:4,precisionUnmasked:false,
            arithmeticSpecialValues:false,arithmeticDenormals:false,fullFloatingPointISA:false,gtaVTested:false};
    }
    return {run};
});
