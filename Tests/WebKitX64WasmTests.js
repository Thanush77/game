/* Runs identically in Node and public WKWebView. Independent native vectors
 * are supplied by WebKitX64NativeOracle.c. No game code is used here. */
(async function () {
    'use strict';
    const node = typeof process !== 'undefined' && process.versions && process.versions.node;
    const selectedGroup = node ? process.env.PC_TEST_GROUP || null : null;
    const E = node ? require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js') : PCX64Wasm;
    const W = node ? require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js') : PCWindowsWasm;
    const P = node ? require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js') : PCWindowsProcess;
    const T = node ? require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js') : PCWindowsThreads;
    const M = node ? require('../PCGameRuntime/WebKitGuestEngine/WindowsMetal.js') : PCWindowsMetal;
    const L = node ? require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js') : PCWinePreloadedLoader;
    const UTests = node ? require('./WebKitWindowsUserTests.js') : PCWindowsUserTests;
    const DTests = node ? require('./WebKitD3DDeviceTests.js') : PCWindowsD3DDeviceTests;
    const ATests = node ? require('./WebKitFileAttributeTests.js') : PCWindowsFileAttributeTests;
    const APITests = node ? require('./WebKitApiSetModuleLookupTests.js') : PCWindowsApiSetModuleLookupTests;
    const ImageTests = node ? require('./WebKitLargeImageAdmissionTests.js') : PCWebKitLargeImageAdmissionTests;
    const ModuleTests = node ? require('./WebKitModuleAdmissionTests.js') : PCModuleAdmissionTests;
    const RoundingTests = node ? require('./WebKitImageRoundingTests.js') : PCImageRoundingTests;
    const SFTests = node ? require('./WebKitScalarFloatTests.js') : PCScalarFloatTests;
    const vectors = node ? JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8')) : PC_NATIVE_VECTORS;
    const {GuestMemory, compile, STATUS, READ, WRITE, EXEC} = E;
    const BASE = 0x140000000n, DATA = 0x7000000000n, STACK = 0x7ffff00000n;
    let checks = 0;
    const failures = [];
    function check(ok, message) { ++checks; if (!ok) throw Error(message); }
    const hex = x => BigInt('0x' + x);
    const bytes64 = x => Array.from({length: 8}, (_, i) => Number(BigInt.asUintN(64, x) >> BigInt(i * 8) & 255n));
    async function fixture(code, permissions = READ | EXEC) {
        const memory = new GuestMemory(); memory.map(BASE, 4096, permissions, code);
        memory.setState({rip: BASE}); const region = await compile(memory, BASE, code);
        return {memory, region};
    }
    async function group(name, body) {
        try { await body(); } catch (e) { failures.push({group: name, error: String(e), stack: e.stack,...(e.schedulerState?{schedulerState:e.schedulerState}:{})}); }
    }
    const report = {scope: 'authored x64-to-Wasm backend tests', abiVersion: E.ABI.version,
        gtaVTested: false, windowsIntegrated: false, physicalIPhoneTested: false,
        environment: node ? 'Node (correctness only)' : navigator.userAgent,
        origin: node ? null : location.origin,
        secureContext: !node && globalThis.isSecureContext === true,
        nativeReferenceCases: vectors.caseCount, nativeSIMDReferenceCases: vectors.simdCaseCount,
        nativeByteTestReferenceCases: vectors.byteTestCaseCount,nativeByteUnaryReferenceCases:vectors.byteUnaryCaseCount,nativeLoaderReferenceCases:vectors.loaderCaseCount,
        nativeStartupReferenceCases:vectors.startupCaseCount,nativeStartupSIMDReferenceCases:vectors.startupSIMDCaseCount,
        nativeWideReferenceCases:vectors.wideCaseCount,nativeAtomicPairReferenceCases:vectors.atomicPairCaseCount,
        nativeHighSignReferenceCases:vectors.highSignCaseCount,groups: [], benchmarks: []};
    async function suite(name, body) {
        if(selectedGroup && selectedGroup!==name)return;
        const before = checks, start = performance.now(); await group(name, body);
        report.groups.push({name, checks: checks - before, elapsedMs: performance.now() - start});
    }
    await suite('native arithmetic and flags, exact resume', async () => {
        const encodings = {add: [1, 0xc8], sub: [0x29, 0xc8], cmp: [0x39, 0xc8],
            xor: [0x31, 0xc8], and: [0x21, 0xc8], or: [9, 0xc8], test: [0x85, 0xc8],
            inc: [0xff, 0xc0], dec: [0xff, 0xc8], mov: [0x89, 0xc8], imul: [0x69, 0xc0, 7, 0, 0, 0]};
        const cached = new Map();
        for (const [i, t] of vectors.cases.entries()) {
            const key = t.op + t.width;
            if (!cached.has(key)) cached.set(key, await fixture([...(t.width === 64 ? [0x48] : []), ...encodings[t.op], 0x0f, 5]));
            const {memory, region} = cached.get(key), regs = Array.from({length: 16}, (_, r) => BigInt(r + 17) << 40n);
            regs[0] = hex(t.a); regs[1] = hex(t.b);
            memory.setState({registers: regs, rip: BASE, flags: t.initialFlags});
            check(region.run(0) === STATUS.BUDGET && memory.state().retired === 0, key + ' zero budget');
            check(region.run(1) === STATUS.BUDGET, key + ' exact budget');
            const s = memory.state();
            check(s.registers[0] === hex(t.value), key + ' value vector ' + i);
            check((s.flags & t.flagMask) === (t.flags & t.flagMask), key + ' flags vector ' + i);
            check(s.retired === 1 && s.rip === BASE + BigInt(encodings[t.op].length + (t.width === 64 ? 1 : 0)), key + ' RIP/retirement');
            check(s.registers.slice(1).every((x, r) => x === regs[r + 1]), key + ' untouched registers');
            check(region.run(8) === STATUS.HOST_CALL && memory.state().retired === 0 && memory.state().rip === s.rip,
                key + ' syscall must remain unexecuted');
        }
        for(const t of vectors.byteTestCases) for(const [prefix,rm,index,shift] of [[[],0,0,0],[[],4,0,8],[[0x40],4,4,0],[[0x41],0,8,0]]) {
            const code=[...prefix,0xf6,0xc0+rm,t.b,0x0f,5], f=await fixture(code), regs=Array.from({length:16},(_,i)=>0xabcdef0000000000n+BigInt(i));
            regs[index]=(regs[index]&~(255n<<BigInt(shift)))|(BigInt(t.a)<<BigInt(shift));
            f.memory.setState({rip:BASE,registers:regs,flags:t.initialFlags});
            check(f.region.run(1)===STATUS.BUDGET,'byte TEST budget');
            const state=f.memory.state();
            check((state.flags&0x8c5)===(t.flags&0x8c5),'byte TEST native flags including high byte/REX');
            check(state.registers.every((x,i)=>x===regs[i]) && state.retired===1,'byte TEST preserves registers');
        }
        check(vectors.byteUnaryCaseCount===1024&&vectors.byteUnaryCases.length===1024,'Exhaustive native INC/DEC byte and carry references');
        const unaryCache=new Map();
        for(const t of vectors.byteUnaryCases)for(const [form,prefix,rm,index,shift] of
            [['low',[],0,0,0],['high',[],4,0,8],['rex', [0x40],4,4,0],['extended',[0x41],0,8,0],['memory',[],3,-1,0],['locked',[0xf0],3,-1,0]]) {
            const key=t.op+form,field=t.op==='dec'?8:0;
            if(!unaryCache.has(key)) {
                const code=[...prefix,0xfe,(index<0?0:0xc0)+field+rm,0x0f,5],f=await fixture(code);
                if(index<0){f.memory.map(DATA,4096,READ|WRITE);f.region=await compile(f.memory,BASE,code);}
                unaryCache.set(key,f);
            }
            const f=unaryCache.get(key),regs=Array.from({length:16},(_,i)=>0xabcdef1234560000n+BigInt(i)),mask=255n<<BigInt(shift);
            if(index<0){regs[3]=DATA+1n;f.memory.writeLoader(DATA,[0x71,Number(hex(t.a)&255n),0x72]);}
            else regs[index]=(hex(t.a)&~mask)|((hex(t.a)&255n)<<BigInt(shift));
            f.memory.setState({rip:BASE,registers:regs,flags:t.initialFlags});
            check(f.region.run(0)===STATUS.BUDGET&&f.memory.state().retired===0,'Byte unary zero budget leaves instruction pending');
            check(f.region.run(1)===STATUS.BUDGET,'Byte unary exact instruction budget');const state=f.memory.state();
            const expected=regs.map((r,i)=>i===index?(r&~mask)|((hex(t.value)&255n)<<BigInt(shift)):r);
            check(state.registers.every((r,i)=>r===expected[i]),'Byte INC/DEC changes only the addressed register byte');
            if(index<0)check(f.memory.read(DATA,3).join(',')===`113,${Number(hex(t.value)&255n)},114`,'Byte INC/DEC memory width and neighbors');
            check((state.flags&0x8d5)===(t.flags&0x8d5)&&((state.flags^t.initialFlags)&~0x8d4)===0,'Byte INC/DEC native arithmetic flags and preserved carry');
            check(state.retired===1&&state.rip===BASE+BigInt(prefix.length+2),'Byte INC/DEC exact RIP and retirement');
        }
        for(const decrement of [false,true])for(const permissions of [READ,WRITE,0]) {
            const f=await fixture([0xfe,decrement?0x0b:0x03,0x0f,5]),regs=Array(16).fill(0x1122334455667788n);
            regs[3]=DATA;f.memory.map(DATA,4096,READ|WRITE,[0x7f]);f.memory.protect(DATA,permissions);f.region=await compile(f.memory,BASE,[0xfe,decrement?0x0b:0x03,0x0f,5]);f.memory.setState({rip:BASE,registers:regs,flags:0xad7});
            check(f.region.run(1)===STATUS.MEMORY_FAULT,'Byte INC/DEC preflights read and write permissions');const s=f.memory.state();
            check(s.retired===0&&s.rip===BASE&&s.flags===0xad7&&s.registers.every((r,i)=>r===regs[i]),'Faulting byte unary leaves CPU state unchanged');
            f.memory.protect(DATA,READ|WRITE);check(f.memory.read(DATA,1)[0]===0x7f,'Faulting byte unary preserves destination');
        }
        for(const field of [2,3,4,5,6,7]) {
            const f=await fixture([0xfe,0xc0+field*8,0x0f,5]);
            check(f.region.run(1)===STATUS.UNSUPPORTED&&f.memory.state().retired===0,'Reserved FE encodings remain unsupported');
        }
        const invalidLock=await fixture([0xf0,0xfe,0xc0]);
        check(invalidLock.region.run(1)===STATUS.UNSUPPORTED&&invalidLock.memory.state().retired===0,'LOCK on byte register INC stays invalid');
    });
    await suite('all short and near conditions against native setcc', async () => {
        for (const near of [false, true]) for (let cc = 0; cc < 16; ++cc) {
            const jcc = near ? [0x0f, 0x80 + cc, 7, 0, 0, 0] : [0x70 + cc, 7];
            const {memory, region} = await fixture([...jcc, 0xb8, 0x11, 0, 0, 0, 0xeb, 5, 0xb8, 0x22, 0, 0, 0, 0x0f, 5]);
            for (const t of vectors.cases.slice(0, 128)) {
                memory.setState({rip: BASE, flags: t.initialFlags});
                check(region.run(16) === STATUS.HOST_CALL, 'Jcc host call');
                check(memory.state().registers[0] === (t.conditions & (1 << cc) ? 0x22n : 0x11n), 'Jcc ' + cc);
            }
        }
    });
    await suite('64-bit addressing, REX, SIB, RIP and immediate forms', async () => {
        const cases = [
            {code: [0x48, 0x8b, 3], regs: {3: DATA}, at: DATA, expected: 0x8877665544332211n},
            {code: [0x4f, 0x8b, 0x44, 0xac, 0x10], regs: {12: DATA, 13: 3n}, at: DATA + 28n, dst: 8, expected: 0x8877665544332211n},
            {code: [0x48, 0x8b, 0x43, 0xf8], regs: {3: DATA + 8n}, at: DATA, expected: 0x8877665544332211n},
            {code: [0x48, 0x8b, 5, 0x79, 0, 0, 0], regs: {}, at: BASE + 128n, expected: 0x8877665544332211n},
            {code: [0x4f, 0x8d, 0x44, 0xac, 0x10], regs: {12: DATA, 13: 3n}, dst: 8, expected: DATA + 28n},
            {code: [0x49, 0xb8, ...bytes64(0xfedcba9876543210n)], regs: {}, dst: 8, expected: 0xfedcba9876543210n},
            {code: [0x48, 0xc7, 0xc0, 0xff, 0xff, 0xff, 0xff], regs: {}, expected: 0xffffffffffffffffn},
            {code: [0x48, 0x83, 0xe8, 0xff], regs: {0: 10n}, expected: 11n},
            {code: [0x48, 0x81, 0xc0, 0xff, 0xff, 0xff, 0xff], regs: {0: 10n}, expected: 9n}
        ];
        for (const t of cases) {
            const {memory, region} = await fixture([...t.code, 0x0f, 5]);
            memory.map(DATA, 4096, READ | WRITE); memory.map(DATA & 0xffffffffn, 4096, READ | WRITE, bytes64(0xbadn));
            if (t.at !== undefined) memory.writeLoader(t.at, bytes64(t.expected));
            const regs = Array(16).fill(0n); Object.entries(t.regs).forEach(([r, x]) => { regs[+r] = x; });
            memory.setState({rip: BASE, registers: regs});
            // Mapping changed after compilation: recompile before executing.
            const ready = await compile(memory, BASE, [...t.code, 0x0f, 5]);
            check(region.run(10) === STATUS.INVALIDATED, 'mapping generation invalidation');
            check(ready.run(10) === STATUS.HOST_CALL, 'addressing host call');
            check(memory.state().registers[t.dst || 0] === t.expected, 'addressing result');
        }
    });
    await suite('memory permission, cross-mapping preflight and precise faults', async () => {
        for (const writing of [false, true]) for (const split of [false, true]) for (const permission of [0, READ, WRITE, READ | WRITE]) {
            const code = [0x48, writing ? 0x89 : 0x8b, 3, 0x0f, 5], {memory} = await fixture(code);
            if (split) { memory.map(DATA, 4, READ | WRITE, [1, 2, 3, 4]); memory.map(DATA + 4n, 4, permission, [5, 6, 7, 8]); }
            else memory.map(DATA, 8, permission, [1, 2, 3, 4, 5, 6, 7, 8]);
            const region = await compile(memory, BASE, code), regs = Array(16).fill(0n);
            regs[0] = 0x1122334455667788n; regs[3] = DATA;
            memory.setState({registers: regs, rip: BASE, flags: 0xad7});
            const allowed = !!(permission & (writing ? WRITE : READ)), before = memory.read(DATA, 8, 0);
            check(region.run(10) === (allowed ? STATUS.HOST_CALL : STATUS.MEMORY_FAULT), 'permission outcome');
            const s = memory.state();
            if (allowed) check(writing ? memory.read(DATA, 8, 0).every((v, i) => v === bytes64(regs[0])[i]) :
                s.registers[0] === 0x0807060504030201n, 'cross-region data');
            else {
                check(s.rip === BASE && s.retired === 0 && s.flags === 0xad7 && s.registers.every((x, i) => x === regs[i]), 'precise fault state');
                check(s.faultAccess === (writing ? WRITE : READ) && s.faultAddress === DATA + (split ? 4n : 0n), 'precise fault address');
                check(memory.read(DATA, 8, 0).every((v, i) => v === before[i]), 'no partial write');
            }
        }
        // RMW has read permission but lacks write permission; flags must not commit.
        const code = [0x48, 0x01, 3, 0x0f, 5], {memory} = await fixture(code);
        memory.map(DATA, 8, READ, bytes64(0x7fffffffffffffffn));
        const region = await compile(memory, BASE, code), regs = Array(16).fill(0n); regs[0] = 1n; regs[3] = DATA;
        memory.setState({rip: BASE, registers: regs, flags: 0x203});
        check(region.run(10) === STATUS.MEMORY_FAULT && memory.state().flags === 0x203 && memory.state().retired === 0, 'RMW atomic fault');
        // Repair a fault and resume at the same instruction.
        memory.protect(DATA, READ | WRITE);
        check(region.run(10) === STATUS.INVALIDATED, 'permission mutation invalidates old code');
        const repaired = await compile(memory, BASE, code);
        check(repaired.run(10) === STATUS.HOST_CALL && memory.state().retired === 1, 'fault restart');
        const overflowCode = [0x48, 0x89, 3, 0x0f, 5], overflow = await fixture(overflowCode);
        const high = 0xfffffffffffffffen;
        overflow.memory.map(high, 2, READ | WRITE, [1, 2]);
        overflow.memory.map(0n, 8, READ | WRITE, [3, 4, 5, 6, 7, 8, 9, 10]);
        const overflowRegion = await compile(overflow.memory, BASE, overflowCode);
        regs[3] = high; overflow.memory.setState({rip: BASE, registers: regs});
        check(overflowRegion.run(10) === STATUS.MEMORY_FAULT && overflow.memory.state().retired === 0, 'address overflow fault');
        check(overflow.memory.read(high, 2).join(',') === '1,2' && overflow.memory.read(0n, 8).join(',') === '3,4,5,6,7,8,9,10',
            'overflow cannot partially write high/low mappings');
    });
    await suite('stack, call/return and pop rsp ordering', async () => {
        const code = [0xe8, 2, 0, 0, 0, 0x0f, 5, 0xb8, 42, 0, 0, 0, 0xc3], {memory} = await fixture(code);
        memory.map(STACK, 4096, READ | WRITE); const region = await compile(memory, BASE, code);
        const regs = Array(16).fill(0n); regs[4] = STACK + 4096n;
        memory.setState({rip: BASE, registers: regs});
        check(region.run(10) === STATUS.DISPATCH && memory.state().registers[0] === 42n && memory.state().rip === BASE + 5n,
            'call/return external dispatch');
        check(memory.state().registers[4] === regs[4] && memory.state().retired === 3, 'call/return stack');
        check(region.run(10) === STATUS.HOST_CALL, 'return resumes host call');
        for (const op of [0x58, 0x5c]) {
            const other = [op, 0x0f, 5]; memory.writeLoader(BASE, other);
            memory.writeLoader(STACK, bytes64(0x12345678n)); regs[4] = STACK;
            memory.setState({rip: BASE, registers: regs}); const r = await compile(memory, BASE, other);
            check(r.run(10) === STATUS.HOST_CALL, 'POP stop');
            check(memory.state().registers[op === 0x5c ? 4 : 0] === 0x12345678n, 'POP destination');
            if (op === 0x58) check(memory.state().registers[4] === STACK + 8n, 'POP increments stack');
        }
        for(const encoding of [[0xff,0xd0],[0xff,0x14,0x24]]) {
            const code=[...encoding,0x0f,5], f=await fixture(code); f.memory.map(STACK,4096,READ|WRITE);
            f.memory.map(DATA,16,READ|EXEC,[0xc3]); const regs=Array(16).fill(0n);regs[0]=DATA;regs[4]=STACK+32n;
            f.memory.writeLoader(regs[4],bytes64(DATA)); f.memory.setState({rip:BASE,registers:regs});
            const region=await compile(f.memory,BASE,code);
            check(region.run(1)===STATUS.DISPATCH && f.memory.state().rip===DATA && f.memory.state().registers[4]===STACK+24n,
                'indirect CALL target resolved before RSP mutation');
            const callee=await compile(f.memory,DATA,[0xc3]);check(callee.run(1)===STATUS.DISPATCH && f.memory.state().rip===BASE+BigInt(encoding.length),
                'indirect CALL return address and stack');
            check(region.run(1)===STATUS.HOST_CALL && f.memory.state().registers[4]===regs[4],'indirect CALL exact resume');
        }
        for(const writing of [false,true]) {
            const code=[0xff,0x13],f=await fixture(code),regs=Array(16).fill(0n);regs[3]=DATA;regs[4]=STACK+16n;
            f.memory.map(STACK,32,writing?READ:READ|WRITE);
            if(writing)f.memory.map(DATA,8,READ,bytes64(BASE));
            f.memory.setState({rip:BASE,registers:regs,flags:0xad7});const r=await compile(f.memory,BASE,code);
            check(r.run(1)===STATUS.MEMORY_FAULT && f.memory.state().retired===0 && f.memory.state().rip===BASE &&
                f.memory.state().registers.every((x,i)=>x===regs[i]) && f.memory.state().flags===0xad7,'indirect CALL precise target/stack fault');
        }
        const j=await fixture([0x41,0xff,0xe0]);const jr=Array(16).fill(0n);jr[8]=DATA;jr[4]=STACK;
        j.memory.setState({rip:BASE,registers:jr});
        check(j.region.run(1)===STATUS.DISPATCH && j.memory.state().rip===DATA && j.memory.state().registers[4]===STACK,
            'REX indirect JMP preserves stack');
    });
    await suite('self modification, unsupported code and unmapped access', async () => {
        const code = [0x89, 3, 0xb8, 1, 0, 0, 0, 0x0f, 5], {memory} = await fixture(code, 7);
        const regs = Array(16).fill(0n); regs[0] = 9n; regs[3] = BASE + 3n;
        memory.setState({rip: BASE, registers: regs}); const r = await compile(memory, BASE, code);
        check(r.run(100) === STATUS.INVALIDATED, 'SMC must stop before stale MOV');
        check(memory.state().rip === BASE + 2n && memory.state().retired === 1 && memory.state().registers[0] === 9n, 'SMC retirement');
        const changed = memory.read(BASE, code.length, EXEC), fresh = await compile(memory, BASE, changed);
        check(fresh.run(100) === STATUS.HOST_CALL && memory.state().registers[0] === 9n, 'SMC recompilation');
        check(r.run(100) === STATUS.INVALIDATED && memory.state().retired === 0, 'stale snapshot rejection');
        for (const unknown of [[0x0f, 0x0b], [0x48], [0xf0, 0x01, 0xc8], [0x66, 0x66, 0x89, 0xc8], [0x0f,0x38,0xf0,0xc0]]) {
            const f = await fixture([0x90, ...unknown]);
            check(f.region.run(100) === STATUS.UNSUPPORTED && f.memory.state().rip === BASE + 1n && f.memory.state().retired === 1,
                'unsupported instruction must not be skipped');
        }
        const missing = await fixture([0x48, 0x8b, 3]);
        const v = Array(16).fill(0n); v[3] = DATA; missing.memory.setState({rip: BASE, registers: v});
        check(missing.region.run(10) === STATUS.MEMORY_FAULT && missing.memory.state().faultAddress === DATA, 'unmapped read');
        let rejected = 0;
        for (const bad of [-1, 1.2, 0x80000000, NaN]) { try { missing.region.run(bad); } catch (_) { ++rejected; } }
        check(rejected === 4, 'bounded budget validation');
        const long = await fixture([...Array(128).fill(0x90), 0x0f, 5]);
        let retired = 0;
        for (let i = 0; i < 128; ++i) {
            check(long.region.run(1) === STATUS.BUDGET, 'resume entry inside long region');
            retired += long.memory.state().retired;
        }
        check(retired === 128 && long.region.run(1) === STATUS.HOST_CALL, 'all interior resume entries');
        // A one-instruction scheduler may enter an already compiled region at
        // another decoded boundary. Reuse must preserve execution and SMC.
        const reusable=await fixture([0xb8,1,0,0,0,0x83,0xc0,2,0x31,0xc9,0xff,0xc1,0x83,0xf9,3,0x72,0xf9,0x0f,5]);
        const runner=new W.RegionRunner(reusable.memory,{returnAddress:BASE+17n});
        let executed=0;
        for(let i=0;i<12;i++){const step=await runner.step(1);check(step.reason==='dispatch' && step.retired===1,'cached interior entry retains exact instruction quantum');executed+=step.retired;}
        const completed=await runner.step(1),cached=runner.cache.get(String(BASE));
        check(completed.reason==='returned' && completed.value===3n && reusable.memory.state().registers[1]===3n &&
            executed===12 && (reusable.memory.state().flags&0x41)===0x40,'interior entries execute real branch loop with exact state');
        check(runner.compilations===1 && new Set(runner.cache.values()).size===1,'one compiled region serves every decoded interior entry');
        check(Object.isFrozen(cached.entryPoints) && cached.entryPoints.every(a=>typeof a==='bigint') &&
            cached.entryPoints.includes(BASE+5n) && !cached.entryPoints.includes(BASE+1n) && !runner.cache.has(String(BASE+1n)),
            'only immutable decoded instruction boundaries become cache aliases');
        const descriptor=Object.getOwnPropertyDescriptor(cached,'entryPoints');
        check(descriptor.writable===false && descriptor.configurable===false,'entry labels cannot be replaced by a caller');
        // Bypass the normal generation update deliberately: code-byte checking
        // must still notice a changed immediate through an interior alias.
        new Uint8Array(reusable.memory.memory.buffer)[reusable.memory.pointer(BASE+7n,EXEC)]=9;
        const registers=Array(16).fill(0n);registers[0]=1n;reusable.memory.setState({rip:BASE+5n,registers});
        const invalidated=await runner.step(1);
        check(invalidated.invalidations===1 && invalidated.retired===0 && ![...runner.cache.values()].includes(cached),
            'changed code at an interior entry evicts every alias before retirement');
        await runner.step(1);check(reusable.memory.state().registers[0]===10n && runner.compilations===2,'invalidated aliases recompile changed instructions');
        const refreshed=runner.cache.get(String(BASE+5n));
        reusable.memory.protect(BASE,READ);reusable.memory.setState({rip:BASE+5n});
        const revoked=await runner.step(1);
        check(revoked.invalidations===1 && revoked.retired===0 && ![...runner.cache.values()].includes(refreshed),
            'executable permission revocation invalidates all aliases');
        let denied=false;try{await runner.step(1);}catch(e){denied=String(e).includes('instruction-fetch fault');}
        check(denied,'cache reuse cannot execute through revoked permissions');
        reusable.memory.protect(BASE,READ|EXEC);reusable.memory.setState({rip:BASE+5n});await runner.step(1);
        const unmapped=runner.cache.get(String(BASE+5n));reusable.memory.unmap(BASE);
        reusable.memory.setState({rip:BASE+5n});const removed=await runner.step(1);
        check(removed.invalidations===1 && removed.retired===0 && ![...runner.cache.values()].includes(unmapped),
            'unmapped code invalidates interior aliases without retirement');
        const crossing=await fixture([...Array(94).fill(0x90),0xb8,42,0,0,0,0x0f,5]);
        const sliced=new W.RegionRunner(crossing.memory,{returnAddress:BASE+99n});
        const tail=await sliced.step(2000);
        check(tail.reason==='dispatch' && tail.retired===94 && crossing.memory.state().rip===BASE+94n &&
            !sliced.cache.has(String(BASE+94n)),'truncated-tail dispatch marker never becomes a runnable cached instruction');
        const full=await sliced.step(1),end=await sliced.step(1);
        check(full.retired===1 && sliced.compilations===2 && end.reason==='returned' && end.value===42n,
            'instruction crossing the compilation window is decoded from its actual entry');
    });
    const vectorBytes = text => Uint8Array.from(text.match(/../g), x => parseInt(x, 16));
    const same = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
    await suite('SSE2 integer operations against native x64', async () => {
        const opcode = {paddb:0xfc,paddw:0xfd,paddd:0xfe,paddq:0xd4,psubb:0xf8,psubw:0xf9,psubd:0xfa,psubq:0xfb,
            paddsb:0xec,paddsw:0xed,paddusb:0xdc,paddusw:0xdd,psubsb:0xe8,psubsw:0xe9,psubusb:0xd8,psubusw:0xd9,
            pand:0xdb,por:0xeb,pxor:0xef,pandn:0xdf,pcmpeqb:0x74,pcmpeqw:0x75,pcmpeqd:0x76,
            pcmpgtb:0x64,pcmpgtw:0x65,pcmpgtd:0x66,pminub:0xda,pmaxub:0xde,pminsw:0xea,pmaxsw:0xee,
            pavgb:0xe0,pavgw:0xe3,pmullw:0xd5,pmuludq:0xf4,packsswb:0x63,packuswb:0x67,packssdw:0x6b,
            punpcklbw:0x60,punpcklwd:0x61,punpckldq:0x62,punpcklqdq:0x6c,
            punpckhbw:0x68,punpckhwd:0x69,punpckhdq:0x6a,punpckhqdq:0x6d};
        const shifts = {psllw:[0x71,6],pslld:[0x72,6],psllq:[0x73,6],psrlw:[0x71,2],
            psrld:[0x72,2],psrlq:[0x73,2],psraw:[0x71,4],psrad:[0x72,4]};
        const cache = new Map();
        for (const [i,t] of vectors.simdCases.entries()) {
            let code;
            if (opcode[t.op] !== undefined) code = [0x66,0x45,0x0f,opcode[t.op],0xc1]; // xmm8,xmm9
            else if (t.op === 'pshufd') code = [0x66,0x45,0x0f,0x70,0xc1,[0x1b,0xe4,0xff,0,0x39][t.count]];
            else { const [op,field] = shifts[t.op]; code = [0x66,0x41,0x0f,op,0xc0+8*field,t.count]; }
            const key = code.join(',');
            if (!cache.has(key)) cache.set(key, await fixture([...code,0x0f,5]));
            const {memory,region} = cache.get(key), xmm = Uint8Array.from({length:256},(_,n)=>(n*37+i)&255);
            xmm.set(vectorBytes(t.a),8*16); xmm.set(vectorBytes(t.b),9*16);
            memory.setState({rip:BASE,flags:0xad7,mxcsr:0x5fc0,xmm});
            check(region.run(1) === STATUS.BUDGET, t.op+' vector budget');
            const state = memory.state(), expected = xmm.slice(); expected.set(vectorBytes(t.value),8*16);
            check(same(state.xmm,expected),t.op+' native result/preserved XMM '+i);
            check(state.flags === 0xad7 && state.mxcsr === 0x5fc0 && state.retired === 1 && state.rip === BASE+BigInt(code.length),
                t.op+' exact control state');
            check(region.run(1) === STATUS.HOST_CALL && same(memory.state().xmm,expected),t.op+' vector state after resume');
            if(['pand','pandn','por','pxor'].includes(t.op) && i%128<16)for(const prefix of [[],[0x66]]) {
                const logical=[...prefix,0x45,0x0f,({pand:0x54,pandn:0x55,por:0x56,pxor:0x57})[t.op],0xc1,0x0f,5],f=await fixture(logical);
                f.memory.setState({rip:BASE,xmm,flags:0xad7,mxcsr:0x5fc0});
                check(f.region.run(1)===STATUS.BUDGET && same(f.memory.state().xmm,expected) && f.memory.state().flags===0xad7 &&
                    f.memory.state().mxcsr===0x5fc0,'SSE logical PS/PD aliases match independent native bit-vector results');
            }
            if (i % 128 === 32 && !shifts[t.op]) {
                const memoryCode=code.slice(); memoryCode[1]=0x44; memoryCode[4]=3;
                const f=await fixture([...memoryCode,0x0f,5]); f.memory.map(DATA,16,READ,vectorBytes(t.b));
                const regs=Array(16).fill(0n); regs[3]=DATA;
                f.memory.setState({rip:BASE,registers:regs,xmm});
                const r=await compile(f.memory,BASE,[...memoryCode,0x0f,5]);
                check(r.run(10)===STATUS.HOST_CALL && same(f.memory.state().xmm,expected),t.op+' native memory source');
            }
        }
    });
    await suite('SIMD moves, alignment, split faults and self modification', async () => {
        const moves = [[0xf3,0x0f,0x6f],[0x66,0x0f,0x6f],[0x0f,0x10],[0x0f,0x28],[0x66,0x0f,0x10],[0x66,0x0f,0x28]];
        const bytes = Uint8Array.from({length:256},(_,i)=>(i*41+19)&255);
        for(const load of moves) for(const store of [false,true]) for(const split of [false,true])
        for(const perm of [0,READ,WRITE,READ|WRITE]) {
            const encoding=load.slice(); if(store) encoding[encoding.length-1] += load[load.length-1]===0x6f ? 0x10 : 1;
            const code=[...encoding,3,0x0f,5], {memory}=await fixture(code);
            const initial=bytes.map(b=>b^0xa5);
            memory.map(DATA,split?8:16,split?3:perm,initial.slice(0,split?8:16));
            if(split) memory.map(DATA+8n,8,perm,initial.slice(8,16));
            const regs=Array(16).fill(0n); regs[3]=DATA;
            memory.setState({rip:BASE,registers:regs,xmm:bytes,flags:0xad7});
            const region=await compile(memory,BASE,code), before=memory.read(DATA,16,0), allowed=!!(perm&(store?WRITE:READ));
            check(region.run(10)===(allowed?STATUS.HOST_CALL:STATUS.MEMORY_FAULT),'vector permission result');
            const state=memory.state();
            if(allowed) check(same(store?memory.read(DATA,16,0):state.xmm.slice(0,16),(store?bytes:initial).slice(0,16)),'vector split payload');
            else {
                check(state.retired===0 && state.rip===BASE && same(state.xmm,bytes) && state.flags===0xad7,'vector precise fault state');
                check(state.faultAddress===DATA+(split?8n:0n) && state.faultAccess===(store?WRITE:READ),'vector fault address');
                check(same(memory.read(DATA,16,0),before),'vector write preflight no partial write');
            }
        }
        for(const code of [[0x66,0x0f,0x6f,3],[0x0f,0x29,3],[0x66,0x0f,0xfc,3],
            [0x66,0x0f,0x70,3,0xe4],[0xf2,0x0f,0x70,3,0xe4],[0xf3,0x0f,0x70,3,0xe4]]) {
            const {memory}=await fixture([...code,0x0f,5]); memory.map(DATA,32,3);
            const regs=Array(16).fill(0n); regs[3]=DATA+1n;
            memory.setState({rip:BASE,registers:regs,xmm:bytes});
            const region=await compile(memory,BASE,[...code,0x0f,5]);
            check(region.run(10)===STATUS.ALIGNMENT_FAULT && memory.state().retired===0 && memory.state().rip===BASE,
                'aligned SSE memory operand cannot execute misaligned');
            check(same(memory.state().xmm,bytes) && memory.state().faultAddress===DATA+1n,'alignment preserves state');
        }
        for(const code of [[0xf3,0x0f,0x6f,3],[0x0f,0x10,3]]) {
            const {memory}=await fixture([...code,0x0f,5]); memory.map(DATA,32,3,Uint8Array.from({length:32},(_,i)=>i));
            const regs=Array(16).fill(0n); regs[3]=DATA+1n; memory.setState({rip:BASE,registers:regs,xmm:bytes});
            const region=await compile(memory,BASE,[...code,0x0f,5]);
            check(region.run(10)===STATUS.HOST_CALL && memory.state().xmm.slice(0,16).every((x,i)=>x===i+1),'unaligned SIMD load');
        }
        // Vector stores also invalidate an overlapping compiled region.
        const code=[0xf3,0x0f,0x7f,3,0xb8,1,0,0,0,0x0f,5], {memory}=await fixture(code,7);
        const regs=Array(16).fill(0n); regs[3]=BASE+4n;
        memory.setState({rip:BASE,registers:regs,xmm:bytes}); const region=await compile(memory,BASE,code);
        check(region.run(10)===STATUS.INVALIDATED && memory.state().retired===1 && memory.state().rip===BASE+4n,'SIMD self modification stops stale code');
        const first=[0x66,0x0f,0xef,0xc0,0xf3,0x0f,0x6f,3,0x0f,5], f=await fixture(first);
        const otherRegs=Array(16).fill(0n); otherRegs[3]=DATA;
        f.memory.setState({rip:BASE,registers:otherRegs,xmm:bytes});
        check(f.region.run(10)===STATUS.MEMORY_FAULT && f.memory.state().retired===1 && f.memory.state().rip===BASE+4n,
            'fault publishes previous successful vector instruction');
        const published=bytes.slice(); published.fill(0,0,16);
        check(same(f.memory.state().xmm,published),'fault cannot overwrite vector register from failed load');
        f.memory.map(DATA,16,READ,bytes.slice(0,16));
        const resumed=await compile(f.memory,BASE,first);
        check(resumed.run(10)===STATUS.HOST_CALL && same(f.memory.state().xmm,bytes),'vector load fault repair and exact restart');
    });
    await suite('thread contexts, FS/GS and exact state restoration', async () => {
        const code=[0x65,0x48,0x8b,3,0x66,0x0f,0xfc,0xc1,0x0f,5], {memory}=await fixture(code);
        memory.map(DATA,4096,3,bytes64(0x12345678n)); const region=await compile(memory,BASE,code);
        const xmm=Uint8Array.from({length:256},(_,i)=>i), regs=Array.from({length:16},(_,i)=>BigInt(i+23)); regs[3]=0n;
        memory.setState({registers:regs,rip:BASE,flags:0xad7,fsBase:DATA+64n,gsBase:DATA,mxcsr:0x5fc0,xmm});
        const initial=memory.saveContext(), generation=memory.generation;
        check(region.run(1)===STATUS.BUDGET && memory.state().registers[0]===0x12345678n,'GS addressing');
        const suspended=memory.saveContext();
        memory.setState({rip:BASE,gsBase:DATA+8n,xmm:new Uint8Array(256).fill(91)});
        check(region.run(10)===STATUS.HOST_CALL,'second thread runs');
        memory.restoreContext(suspended);
        check(region.run(10)===STATUS.HOST_CALL && memory.state().registers[0]===0x12345678n,'thread resumes at next instruction');
        const expected=xmm.slice(); for(let i=0;i<16;i++) expected[i]=(xmm[i]+xmm[16+i])&255;
        check(same(memory.state().xmm,expected) && memory.state().fsBase===DATA+64n && memory.state().gsBase===DATA && memory.state().mxcsr===0x5fc0,
            'full supported vector and thread-local state retained');
        memory.restoreContext(initial);
        check(same(memory.saveContext().core,initial.core) && same(memory.saveContext().xmm,initial.xmm) && memory.generation===generation,
            'context restore does not mutate address-space mappings');
        initial.core[0]^=255; check(memory.saveContext().core[0]!==initial.core[0],'snapshot has independent ownership');
        const before=memory.saveContext(); let rejected=0;
        for(const invalid of [null,{...before,version:1},{...before,xmm:new Uint8Array(255)},{...before,core:new Uint8Array(1)}]) {
            try {memory.restoreContext(invalid);} catch(_){++rejected;}
        }
        check(rejected===4 && same(memory.saveContext().core,before.core),'invalid context restore is atomic');
        for(const [prefix,op,expectedValue] of [[0x64,0x8b,0x778899n],[0x65,0x8b,0x12345678n],[0x64,0x8d,0n]]) {
            const code=[prefix,0x48,op,3,0x0f,5]; memory.writeLoader(BASE,code); memory.writeLoader(DATA+64n,bytes64(0x778899n));
            memory.setState({registers:regs,rip:BASE,fsBase:DATA+64n,gsBase:DATA}); const r=await compile(memory,BASE,code);
            check(r.run(10)===STATUS.HOST_CALL && memory.state().registers[0]===expectedValue,'segment prefix / LEA semantics');
        }
        // Operations outside the implemented scalar slice stay unexecuted.
        for(const unsupported of [[0xf2,0x0f,0x52,0xc1],[0x66,0x0f,0x58,0xc1],[0x66,0x0f,0x71,3,4]]) {
            const f=await fixture(unsupported); check(f.region.run(5)===STATUS.UNSUPPORTED && f.memory.state().retired===0,'unimplemented SIMD remains unexecuted');
        }
    });
    await suite('async native host boundary, rejection and atomic completion', async () => {
        const code=[0x0f,5,0x48,0x89,0xc2,0x0f,5], {memory}=await fixture(code);
        memory.map(DATA,8192,3); const region=await compile(memory,BASE,code);
        const input=Uint8Array.from({length:257},(_,i)=>(i*79)&255), xmm=Uint8Array.from({length:256},(_,i)=>255-i);
        memory.writeLoader(DATA,input);
        const regs=Array.from({length:16},(_,i)=>BigInt(i+31)); regs[0]=0x7fff0001n;
        const prepare=()=> {memory.setState({rip:BASE,registers:regs,flags:0xad7,fsBase:DATA,gsBase:DATA+16n,mxcsr:0x5fc0,xmm});
            check(region.run(1)===STATUS.HOST_CALL,'stop at service boundary');};
        const channel=new E.HostCallChannel(memory), ranges={input:[{address:DATA,size:input.length}],output:[{address:DATA+4096n,size:input.length}]};
        const localReply=request=>({version:1,id:request.id,handled:true,result:'000000001234abcd',
            output:request.output.map(r=>({address:r.address,bytes:Array(r.size).fill(83)}))});
        prepare(); let deliver;
        const pending=channel.invoke(request=>new Promise(resolve=> {deliver=()=>resolve(localReply(request));}),ranges);
        let blocked=0;
        for(const action of [()=>region.run(1),()=>memory.setState(),()=>memory.restoreContext(memory.saveContext()),
            ()=>memory.writeLoader(DATA,[1]),()=>memory.protect(DATA,READ),()=>memory.unmap(DATA),()=>memory.map(DATA+10000n,1,3)]) {
            try{action();}catch(_){++blocked;}
        }
        check(blocked===7 && memory.state().rip===BASE && memory.state().retired===0,'no guest progress before host completion');
        deliver(); const completed=await pending;
        check(completed.rip===BASE+2n && completed.retired===1 && completed.status===STATUS.DISPATCH &&
            completed.registers[0]===0x1234abcdn && completed.registers[1]===BASE+2n && completed.registers[11]===0xad7n,
            'SYSCALL result and architectural clobbers');
        check(completed.registers.every((x,i)=>[0,1,11].includes(i)||x===regs[i]) && same(completed.xmm,xmm) &&
            completed.fsBase===DATA && completed.gsBase===DATA+16n && completed.mxcsr===0x5fc0,'nonvolatile service state');
        check(memory.read(DATA+4096n,input.length).every(b=>b===83),'output published after reply');
        check(region.run(2)===STATUS.HOST_CALL && memory.state().registers[2]===0x1234abcdn,'resume after asynchronous service');
        for(const corrupt of [r=>null,r=>({...r,id:r.id+1}),r=>({...r,handled:false}),r=>({...r,result:'0'}),
            r=>({...r,output:[]}),r=>({...r,output:[{...r.output[0],address:'0000000000000000'}]}),
            r=>({...r,output:[{...r.output[0],bytes:[256]}]})]) {
            prepare(); const before=memory.saveContext(), previous=memory.read(DATA+4096n,input.length); let rejected=false;
            try{await channel.invoke(request=>Promise.resolve(corrupt(localReply(request))),ranges);}catch(_){rejected=true;}
            check(rejected && same(memory.saveContext().core,before.core) && same(memory.saveContext().xmm,before.xmm) &&
                same(memory.read(DATA+4096n,input.length),previous),'malformed service response cannot commit state or memory');
        }
        prepare(); let rejected=false;
        try{await channel.invoke(()=>Promise.reject(Error('native service failed')),ranges);}catch(_){rejected=true;}
        check(rejected && memory.state().rip===BASE && !memory.hostPending,'transport failure leaves restartable SYSCALL');
        // Validate every output before committing the first one.
        prepare(); const previous=memory.read(DATA+4096n,8);
        try{await channel.invoke(request=>({...localReply(request),output:[{address:request.output[0].address,bytes:[1,2,3,4]},
            {address:request.output[1].address,bytes:[1,2,3,999]}]}),{output:[{address:DATA+4096n,size:4},{address:DATA+4100n,size:4}]});}
        catch(_){}
        check(same(memory.read(DATA+4096n,8),previous) && memory.state().rip===BASE,'multi-range outputs commit atomically');
        prepare();const allocationBefore=memory.saveContext(),savedFrom=Uint8Array.from;
        let allocations=0,allocationRejected=false;
        try {
            Uint8Array.from=function(...args){if(++allocations===2)throw RangeError('Injected output snapshot allocation failure');
                return savedFrom.apply(this,args);};
            await channel.invoke(localReply,{output:[{address:DATA+4096n,size:4},{address:DATA+4100n,size:4}]});
        }catch(_){allocationRejected=true;}finally{Uint8Array.from=savedFrom;}
        check(allocationRejected&&allocations===2&&same(memory.read(DATA+4096n,8),previous)&&
            same(memory.saveContext().core,allocationBefore.core)&&!memory.hostPending,
            'All response snapshots allocate before any range or CPU state is published');
        prepare(); let called=false;
        for(const bad of [{input:[{address:DATA,size:65537}]},{output:[{address:0xdeadc0den,size:16}]}]) {
            try{await channel.invoke(()=>{called=true;return null;},bad);}catch(_){}
        }
        check(!called && !memory.hostPending,'bounds/permissions checked before host side effects');
        prepare(); let detected=false;
        try {await channel.invoke(request=>{memory.view.setUint32(E.ABI.flags,0,true);return localReply(request);},ranges);}catch(_){detected=true;}
        check(detected && memory.state().rip===BASE,'out-of-band CPU mutation detected');
        // Capacity is preflighted in full, but short reads publish only the
        // returned prefix. Existing exact-output services stay strict.
        for(const count of [0,1,17,64]) {
            prepare(); memory.writeLoader(DATA+4096n,new Uint8Array(64).fill(0xa5));
            await channel.invoke(request=>({...localReply(request),output:[{address:request.output[0].address,bytes:Array(count).fill(0x36)}]}),
                {output:[{address:DATA+4096n,size:64,partial:true}]});
            check(memory.read(DATA+4096n,64).every((b,i)=>b===(i<count?0x36:0xa5)),'partial output preserves unwritten tail');
        }
        prepare(); const partialBefore=memory.saveContext(), partialBytes=memory.read(DATA+4096n,64); let partialRejected=false;
        try{await channel.invoke(request=>({...localReply(request),output:[{address:request.output[0].address,bytes:Array(65).fill(9)}]}),
            {output:[{address:DATA+4096n,size:64,partial:true}]});}catch(_){partialRejected=true;}
        check(partialRejected && same(memory.saveContext().core,partialBefore.core) && same(memory.read(DATA+4096n,64),partialBytes),
            'oversized partial output is rejected atomically');
        prepare(); called=false;
        for(const bad of [{input:[{address:DATA,size:1,partial:true}]},{output:[{address:DATA,size:1,partial:false}]},
            {output:[{address:DATA+8190n,size:64,partial:true}]}]) {
            try{await channel.invoke(()=>{called=true;return null;},bad);}catch(_){}
        }
        check(!called && memory.state().rip===BASE,'partial range schema and full destination checked before service');
        const native = !node && window.webkit.messageHandlers.hostService;
        report.nativeHostBoundaryTested = !!native;
        if(native) {
            prepare(); const start=performance.now();
            const completed=await channel.invoke(request=>native.postMessage(request),ranges);
            let expected=2166136261; for(const b of input) expected=Math.imul(expected^b,16777619)>>>0;
            check(completed.registers[0]===BigInt(expected),'actual native service result');
            check(same(memory.read(DATA+4096n,input.length),input.slice().reverse()),'actual native output transfer');
            report.hostBoundaryRoundTripMs=performance.now()-start;
            prepare(); const unknown=regs.slice(); unknown[0]=0x7fff0002n; memory.setState({rip:BASE,registers:unknown}); region.run(1);
            let rejected=false; try{await channel.invoke(request=>native.postMessage(request),ranges);}catch(_){rejected=true;}
            check(rejected && memory.state().rip===BASE,'native unknown service cannot silently succeed');
        }
    });
    await suite('Windows PE imports through original Wine NTDLL and native clocks', async () => {
        const resource=async name=>node ? new Uint8Array(require('fs').readFileSync(require('path').join(process.argv[3],name))) :
            new Uint8Array(await (await fetch(name)).arrayBuffer());
        const clientBytes=await resource('clocks.exe'), ntdllBytes=await resource('ntdll.dll');
        const client=new W.PortableImage(clientBytes), ntdll=new W.PortableImage(ntdllBytes);
        check(client.base===BASE && client.entry===0x1000 && client.imports().length===2,'original PE metadata and imports');
        check(ntdll.export('NtQueryPerformanceCounter')===0x170055e30n && ntdll.export('NtQuerySystemTime')===0x170056350n,
            'original hash-pinned NTDLL exported entry points');
        const native=!node && window.webkit.messageHandlers.hostService;
        let counter=1000000n;
        const transport=native ? request=>native.postMessage(request) : request=> {
            const number=BigInt('0x'+request.state.registers[0]), pointer=BigInt('0x'+request.state.registers[10]);
            const expected=[pointer]; if(number===0x31n && BigInt('0x'+request.state.registers[2])) expected.push(BigInt('0x'+request.state.registers[2]));
            if(!pointer || request.output.length!==expected.length) return {version:1,id:request.id,handled:true,result:'00000000c0000005',output:[]};
            const value=number===0x31n ? ++counter : BigInt(Date.now())*10000n+116444736000000000n;
            return {version:1,id:request.id,handled:true,result:'0000000000000000',output:request.output.map((r,i)=>
                ({address:r.address,bytes:Array.from(W.wordBytes(i===0?value:10000000n))}))};
        };
        const executions=[];
        for(const useWineGate of [false,true]) {
            const memory=new GuestMemory(512), gate=0x71000100n, done=0x71000ff0n, stack=STACK+4088n;
            client.map(memory); ntdll.map(memory);
            client.bind(memory,(library,symbol)=> {if(library!=='ntdll.dll')throw Error('Unexpected fixture DLL');return ntdll.export(symbol);});
            memory.map(STACK,4096,READ|WRITE); memory.writeLoader(stack,W.wordBytes(done));
            memory.map(0x71000000n,4096,READ|EXEC,[0x90]);
            memory.map(0x7ffe0000n,8192,READ);
            memory.writeLoader(0x7ffe0308n,[useWineGate?1:0]); memory.writeLoader(0x7ffe1000n,W.wordBytes(gate));
            const regs=Array.from({length:16},(_,i)=>BigInt(0x210+i)); regs[4]=stack;
            const xmm=Uint8Array.from({length:256},(_,i)=>(13*i+1)&255);
            memory.setState({rip:BASE+BigInt(client.entry),registers:regs,xmm,gsBase:0x72000000n});
            const service=new W.NTClockServices(memory,transport), before=Date.now();
            const runner=new W.RegionRunner(memory,{returnAddress:done,wineGate:useWineGate?gate:null,service:g=>service.call(g)});
            const execution=await runner.run(), after=Date.now(), state=memory.state();
            check(execution.returned && execution.value===0n && execution.hostCalls===4,'original Windows PE returns success');
            check(state.registers[4]===STACK+4096n && state.registers.slice(12).every((x,i)=>x===regs[12+i]) &&
                same(state.xmm,xmm) && state.gsBase===0x72000000n,'Win64 stack and preserved thread state');
            const values=new DataView(memory.read(BASE+0x2000n,40).buffer), first=values.getBigUint64(0,true),
                frequency=values.getBigUint64(8,true), second=values.getBigUint64(16,true),
                time1=values.getBigUint64(24,true),time2=values.getBigUint64(32,true);
            check(first>0n && second>=first && frequency===10000000n,'real monotonically advancing Wine performance clock');
            const epoch=116444736000000000n;
            check(time2>=time1 && time1>=BigInt(before-2000)*10000n+epoch && time2<=BigInt(after+2000)*10000n+epoch,'real Windows UTC epoch and units');
            check(service.calls.map(c=>c.number).join(',')==='49,90,49,90' && service.calls.every(c=>c.status===0 && c.kind===(useWineGate?'wine-nt':'syscall')),
                'unmodified Wine stub follows selected syscall/dispatcher route');
            executions.push({...execution,value:String(execution.value),route:useWineGate?'Wine dispatcher':'SYSCALL',counterFrequency:String(frequency)});
            // Invalid pointer returns ACCESS_VIOLATION without partially publishing output or sampling a clock.
            const invalidRegs=regs.slice(); invalidRegs[0]=0x31n;invalidRegs[10]=0xdeadc0den;invalidRegs[2]=BASE+0x2008n;invalidRegs[4]=stack-40n;
            const instruction=0x71000080n; memory.writeLoader(instruction,[0x0f,5]);
            memory.setState({rip:instruction,registers:invalidRegs,xmm}); const region=await compile(memory,instruction,[0x0f,5]); region.run(1);
            const previous=memory.read(BASE+0x2008n,8);
            await service.call(null);
            check(memory.state().registers[0]===0xc0000005n && same(memory.read(BASE+0x2008n,8),previous),'NT bad pointer failure without output mutation');
            // A declared dispatcher must validate frame alignment and executable return target before any service side effects.
            const channel=new E.HostCallChannel(memory); let called=false, rejected=0;
            for(const sp of [STACK+1n,STACK+4096n,STACK+32n]) {
                invalidRegs[4]=sp; memory.setState({rip:gate,registers:invalidRegs});
                try {await channel.invoke(()=>{called=true;return null;},{wineGate:gate});} catch(_){++rejected;}
            }
            check(rejected===3 && !called,'invalid Wine return frames rejected before native work');
        }
        let rejected=0;
        const mutate=(at,size,value)=> {const data=clientBytes.slice(), view=new DataView(data.buffer); if(size===2)view.setUint16(at,value,true);else view.setUint32(at,value,true);return data;};
        for(const bad of [clientBytes.slice(0,100), mutate(0,2,0), mutate(0x84,2,0x14c), mutate(0x98,2,0x10b),
            mutate(0x86,2,65),mutate(0x98+56,4,0x4000000),mutate(0x98+16,4,0x800000),
            mutate(0x98+240+40+12,4,0x1000),mutate(0x98+240+20,4,clientBytes.length)]) {
            try{new W.PortableImage(bad);}catch(_){++rejected;}
        }
        check(rejected===9,'PE machine/layout/overlap/truncation validation');
        let missing=false;try{ntdll.export('DefinitelyNotAWineExport');}catch(_){missing=true;}
        check(missing,'missing import does not get a fabricated address');
        report.windowsComponent={passed:true,originalPE:true,originalNTDLL:true,nativeWineClocks:!!native,executions,
            fullWindowsLoader:false,graphicsIntegrated:false,gtaVTested:false};
    });
    await suite('Windows PE reads real sandbox files through Wine entry points', async () => {
        const resource=async name=>node ? new Uint8Array(require('fs').readFileSync(require('path').join(process.argv[3],name))) :
            new Uint8Array(await (await fetch(name)).arrayBuffer());
        const ntdll=new W.PortableImage(await resource('ntdll.dll'));
        const native=!node && window.webkit.messageHandlers.hostService, executions=[];
        for(const create of [false,true])for(const useWineGate of [false,true]) {
            const client=new W.PortableImage(await resource(create?'create-files.exe':'files.exe'));
            check(client.imports().map(i=>i.symbol).join(',')===(create?'NtCreateFile':'NtOpenFile')+',NtReadFile,NtClose',
                'file PE imports genuine Wine entry points');
            const memory=new GuestMemory(512), gate=0x71000100n, done=0x71000ff0n, stack=STACK+4088n;
            client.map(memory); ntdll.map(memory);
            client.bind(memory,(library,symbol)=>{if(library!=='ntdll.dll')throw Error('Unexpected file fixture DLL');return ntdll.export(symbol);});
            memory.map(STACK,4096,READ|WRITE); memory.writeLoader(stack,W.wordBytes(done));
            memory.map(0x71000000n,4096,READ|EXEC,[0x90]); memory.map(0x7ffe0000n,8192,READ);
            memory.writeLoader(0x7ffe0308n,[useWineGate?1:0]); memory.writeLoader(0x7ffe1000n,W.wordBytes(gate));
            const regs=Array(16).fill(0n); regs[4]=stack;
            memory.setState({rip:client.base+BigInt(client.entry),registers:regs});
            // Node exercises marshalling against an explicitly simulated service;
            // Mac/iPhone use the same serial native fd-based file adapter.
            let position=0, live=false;
            const transport=native ? request=>native.postMessage(request) : request=> {
                const registers=request.state.registers.map(x=>BigInt('0x'+x)), number=Number(registers[0]),
                    args=[registers[10],registers[2],registers[8],registers[9]];
                if(!request.input.length && !request.output.length && number!==15)
                    return {version:1,id:request.id,handled:true,result:'00000000c0000005',output:[]};
                const word=(address)=> {const key=address.toString(16).padStart(16,'0'), range=request.input.find(r=>
                    address>=BigInt('0x'+r.address) && address+8n<=BigInt('0x'+r.address)+BigInt(r.bytes.length));
                    if(!range)throw Error('Missing simulated stack input '+key);
                    return BigInt(new DataView(Uint8Array.from(range.bytes).buffer).getBigUint64(Number(address-BigInt('0x'+range.address)),true));};
                const count=number===0x33?6:number===0x55?11:number===6?9:1;
                for(let i=4;i<count;i++)args.push(word(registers[4]+BigInt(request.kind==='wine-nt'?16:8)+BigInt(i*8)));
                let status=0, values=[];
                if(number===0x33 || number===0x55){live=true;position=0;values=[Array.from(W.wordBytes(0x100000000n)),[...bytes64(0n),...bytes64(1n)]];}
                else if(number===6){check(live && args[0]===0x100000000n,'simulated opaque handle');
                    if(args[7])position=Number(word(args[7]));
                    const data=Array.from(new TextEncoder().encode('123456789')).slice(position,position+Number(args[6]));
                    position+=data.length;status=data.length?0:0xc0000011;
                    values=[[...bytes64(BigInt(status)),...bytes64(BigInt(data.length))],data];
                } else {check(live && args[0]===0x100000000n,'simulated close');live=false;}
                return {version:1,id:request.id,handled:true,result:BigInt(status).toString(16).padStart(16,'0'),
                    output:request.output.map((r,i)=>({address:r.address,bytes:values[i]}))};
            };
            const service=new W.NTFileServices(memory,transport);
            const execution=await new W.RegionRunner(memory,{returnAddress:done,wineGate:useWineGate?gate:null,service:g=>service.call(g)}).run();
            check(execution.returned && execution.value===0n && execution.hostCalls===5,'Windows open/read/EOF/close program returns success');
            const first=memory.read(BASE+0x2040n,16),second=memory.read(BASE+0x2050n,16),eof=memory.read(BASE+0x2060n,16);
            check(first.slice(0,4).join(',')==='49,50,51,52' && first.slice(4).every(b=>b===0xa5),'sequential read and untouched tail');
            check(second.slice(0,5).join(',')==='53,54,55,56,57' && second.slice(5).every(b=>b===0xa5),'explicit offset and partial read');
            check(eof.every(b=>b===0xa5),'EOF leaves buffer unchanged');
            const status=new DataView(memory.read(BASE+0x2010n,16).buffer);
            check(status.getBigUint64(0,true)===0xc0000011n && status.getBigUint64(8,true)===0n,'EOF NTSTATUS and 64-bit information');
            check(service.calls.map(c=>c.number).join(',')===(create?'85':'51')+',6,6,6,15' && service.calls.map(c=>c.status).join(',')==='0,0,0,3221225489,0',
                'real Wine stub service sequence and failure status');
            check(memory.state().registers[4]===STACK+4096n,'file call stack restored');
            executions.push({...execution,value:String(execution.value),route:useWineGate?'Wine dispatcher':'SYSCALL'});
            // Invalid guest pointers are caught before file creation/read, not
            // hidden by an invalid handle or by copying only a valid prefix.
            const instruction=0x71000080n; memory.writeLoader(instruction,[0x0f,5]);
            const syscall=await compile(memory,instruction,[0x0f,5]), bad=regs.slice(); bad[4]=STACK+3072n;
            for(const number of [create?0x55:0x33,6]) {
                const opening=number!==6;
                bad[0]=BigInt(number); bad[10]=opening?0xdeadc0den:0x100000000n;
                bad[2]=opening?0x100001n:0n;bad[8]=opening?BASE+0x2080n:0n;bad[9]=opening?BASE+0x2010n:0n;
                const extra=number===0x55?[0n,0x80n,3n,1n,0x60n,0n,0n]:opening?[1n,0x60n]:[BASE+0x2010n,0xdeadc0den,16n,0n,0n];
                memory.writeLoader(bad[4]+40n,extra.flatMap(bytes64));
                memory.setState({rip:instruction,registers:bad});syscall.run(1);
                const previous=memory.read(BASE+0x2010n,16);await service.call(null);
                check(memory.state().registers[0]===0xc0000005n && same(memory.read(BASE+0x2010n,16),previous),
                    'invalid file pointers fail without partial IO_STATUS_BLOCK publication');
            }
        }
        report.windowsFiles={passed:true,nativeFileAdapter:!!native,originalNTDLL:true,executions,
            originalNtCreateFile:true,readOnlySynchronousSubset:true,fullWindowsLoader:false,graphicsIntegrated:false,gtaVTested:false};
        const attributes=await ATests.run(resource,native?request=>native.postMessage(request):null);
        check(attributes.passed && attributes.originalNTDLL && attributes.gtaVTested===false,
            'Original Wine file attribute queries use checked copied ranges and preserve failure outputs');
        report.windowsFiles.attributes=attributes;
    });
    await suite('Windows virtual memory: sparse reservations, page rights and backing reuse', async () => {
        const memory=new GuestMemory(32), vm=new W.NTVirtualMemory(memory), N=W.NT, process=(1n<<64n)-1n;
        memory.map(DATA,4096,READ|WRITE);memory.map(BASE,4096,READ|EXEC,[0xc7,0,7,0,0,0,0x0f,5]);
        const get=address=>new DataView(memory.read(address,8).buffer).getBigUint64(0,true);
        const put=(address,value)=>memory.writeLoader(address,W.wordBytes(value));
        const call=(number,address,size,extra=[],handle=process)=> {
            put(DATA,address);put(DATA+8n,size);put(DATA+16n,0xddddddddddddddddn);
            const args=number===0x18?[handle,DATA,0n,DATA+8n,...extra]:
                number===0x50?[handle,DATA,DATA+8n,...extra,DATA+16n]:[handle,DATA,DATA+8n,...extra];
            const status=vm.operate(number,args);
            return {status,base:get(DATA),size:get(DATA+8n),old:Number(get(DATA+16n)&0xffffffffn)};
        };
        const before=memory.usage(), reserved=call(0x18,0n,256n*1024n*1024n,[0x2000n,4n]), base=reserved.base;
        check(reserved.status===0 && base%65536n===0n && reserved.size===256n*1024n*1024n,'64K-aligned sparse address reservation');
        check(memory.usage().allocatedWasmBytes===before.allocatedWasmBytes && memory.usage().mappedBytes===before.mappedBytes,
            'reserving virtual addresses allocates no Wasm backing');
        check(vm.query(base).state===0x2000 && vm.query(base).size===reserved.size,'uncommitted query reports reserved extent');
        let collision=false;try{memory.map(base,4096,READ);}catch(_){collision=true;}
        check(collision && memory.usage().mappedBytes===before.mappedBytes,'loader cannot overwrite an owned reservation');
        let result=call(0x18,base+17n,9000n,[0x1000n,4n]);
        check(result.status===0 && result.base===base && result.size===12288n,'commit rounds start and extent to 4K guest pages');
        check(memory.read(base,12288).every(b=>b===0),'newly committed pages are zero');
        memory.writeLoader(base,[0x61]);memory.writeLoader(base+4096n,[0x62]);memory.writeLoader(base+8192n,[0x63]);
        result=call(0x50,base+4099n,10n,[32n]);
        check(result.status===0 && result.base===base+4096n && result.size===4096n && result.old===4,'partial protection returns original rights and rounded extent');
        check(vm.query(base).protect===4 && vm.query(base).size===4096n && vm.query(base+4096n).protect===32 &&
            vm.query(base+8192n).protect===4,'partial protection splits the range without altering adjacent pages');
        const store=await compile(memory,BASE,[0xc7,0,7,0,0,0,0x0f,5]), regs=Array(16).fill(0n);regs[0]=base+4096n;
        memory.setState({rip:BASE,registers:regs});check(store.run(1)===STATUS.MEMORY_FAULT && memory.state().retired===0 &&
            memory.state().faultAddress===base+4096n && memory.read(base+4096n,1)[0]===0x62,'translated guest store obeys new page permissions before writing');
        result=call(0x18,base+4096n,4096n,[0x1000n,4n]);
        check(result.status===0 && vm.query(base+4096n).protect===32 && memory.read(base+4096n,1)[0]===0x62,
            'recommit retains the existing page contents and protection');
        const failed=(number,address,size,extra,status,handle=process)=> {
            const generation=memory.generation, usage=JSON.stringify(memory.usage()), reserved=vm.reservedBytes;
            const r=call(number,address,size,extra,handle);
            check(r.status===status && r.base===address && r.size===size && r.old===0xdddddddd,
                'failing NT call leaves every output unchanged: '+status.toString(16));
            check(memory.generation===generation && JSON.stringify(memory.usage())===usage && vm.reservedBytes===reserved,
                'failing NT call leaves mapping and backing ownership unchanged');
        };
        failed(0x50,base+8192n,8192n,[2n],N.NOT_COMMITTED);
        failed(0x18,base,4096n,[0x3000n,4n],N.CONFLICT);
        failed(0x18,0n,4096n,[0x8000n,4n],N.NOT_SUPPORTED);
        failed(0x18,0n,4096n,[0x3000n,0x104n],N.INVALID_PROTECTION);
        failed(0x18,0n,0n,[0x3000n,4n],N.INVALID_PARAMETER);
        failed(0x18,0n,4096n,[0x3000n,4n],N.INVALID_HANDLE,0n);
        failed(0x1e,base+4096n,0n,[0x8000n],N.INVALID_PARAMETER);
        failed(0x1e,base,4096n,[0x8000n],N.INVALID_PARAMETER);
        const generation=memory.generation;
        put(DATA,0n);put(DATA+8n,4096n);
        check(vm.operate(0x18,[process,DATA,0n,DATA+4093n,0x3000n,4n])===N.ACCESS_VIOLATION && get(DATA)===0n &&
            memory.generation===generation,'cross-boundary size pointer fails before allocation');
        check(vm.operate(0x18,[process,DATA,0n,DATA,0x3000n,4n])===N.INVALID_PARAMETER && memory.generation===generation,
            'overlapping in/out cells fail before mutation');
        check(vm.operate(0x18,[process,DATA,1n,DATA+8n,0x3000n,4n])===N.NOT_SUPPORTED && memory.generation===generation,
            'unsupported ZeroBits request is explicit and atomic');
        put(base,base);put(DATA+8n,4096n);
        check(vm.operate(0x1e,[process,base,DATA+8n,0x4000n])===N.NOT_SUPPORTED && memory.generation===generation,
            'decommit cannot invalidate its output cells');
        result=call(0x1e,base+3n,10n,[0x4000n]);
        check(result.status===0 && result.base===base && result.size===4096n && memory.pointer(base)<0 &&
            vm.query(base).state===0x2000 && memory.read(base+8192n,1)[0]===0x63,'partial decommit preserves reservation and adjacent data');
        result=call(0x18,base,4096n,[0x1000n,4n]);
        check(result.status===0 && memory.read(base,4096).every(b=>b===0),'decommit then recommit never exposes recycled bytes');
        // Actual AMD64 MEMORY_BASIC_INFORMATION layout, with a separate 64-bit ReturnLength.
        memory.writeLoader(DATA+64n,new Uint8Array(64).fill(0xa5));
        check(vm.operate(0x23,[process,base+4097n,0n,DATA+64n,48n,DATA+120n])===0,'MemoryBasicInformation query succeeds');
        const info=new DataView(memory.read(DATA+64n,48).buffer);
        check(info.getBigUint64(0,true)===base+4096n && info.getBigUint64(8,true)===base && info.getUint32(16,true)===4 &&
            info.getBigUint64(24,true)===4096n && info.getUint32(32,true)===0x1000 && info.getUint32(36,true)===32 &&
            info.getUint32(40,true)===0x20000 && get(DATA+120n)===48n,'48-byte AMD64 query fields and return length');
        const queryBefore=memory.read(DATA+64n,64);
        for(const args of [[process,base,1n,DATA+64n,48n,0n],[process,base,0n,DATA+64n,47n,0n],
            [process,base,0n,DATA+64n,48n,DATA+4089n]])
            check(vm.operate(0x23,args)!==0 && same(memory.read(DATA+64n,64),queryBefore),'failed query publishes no partial output');
        result=call(0x1e,base,0n,[0x8000n]);
        check(result.status===0 && result.base===0n && result.size===0n && vm.reservedBytes===0 &&
            vm.query(base).state===0x10000 && memory.usage().mappedBytes===before.mappedBytes,'release removes commitment and address reservation');
        const highWater=memory.usage().allocatedWasmBytes;
        for(let i=0;i<128;i++) {
            const r=call(0x18,0n,16384n,[0x3000n,4n]);
            check(r.status===0 && memory.read(r.base,16384).every(b=>b===0),'repeated allocation has clean contents');
            memory.writeLoader(r.base,new Uint8Array(16384).fill(0xa5));
            check(call(0x1e,r.base,0n,[0x8000n]).status===0 && vm.reservedBytes===0,'repeated release frees ownership');
        }
        check(memory.usage().allocatedWasmBytes===highWater && memory.usage().backingHighWater===before.backingHighWater,
            '128 allocation cycles reuse bounded backing without growth');
        const tiny=new GuestMemory(2), tinyBefore=tiny.usage();let rejected=false;
        try{tiny.mapMany([{address:BASE,size:65536,permissions:READ},{address:DATA,size:4096,permissions:READ}]);}catch(_){rejected=true;}
        check(rejected && tiny.mappings.length===0 && JSON.stringify(tiny.usage())===JSON.stringify(tinyBefore),
            'multi-map backing budget failure publishes no prefix');
        const fixed=call(0x18,0x500001003n,17n,[0x2000n,4n]);
        check(fixed.status===0 && fixed.base===0x500000000n && fixed.size===8192n,'fixed reserve includes the 64K alignment prefix');
        check(call(0x18,fixed.base+4096n,1n,[0x1000n,4n]).status===0 && vm.query(fixed.base).size===4096n &&
            vm.query(fixed.base).state===0x2000,'commit within a sparse reservation leaves the preceding page reserved');
        const dataPointer=memory.pointer(DATA), fixedPointer=memory.pointer(fixed.base+4096n);
        check(dataPointer!==fixedPointer,'recycled committed backing cannot alias live output storage');
        check(call(0x1e,fixed.base,0n,[0x4000n]).status===0 && vm.query(fixed.base).size===8192n &&
            vm.query(fixed.base).state===0x2000,'zero-size whole-reservation decommit retains its address range');
        check(call(0x1e,fixed.base,0n,[0x8000n]).status===0,'sparse fixed reservation released');
        // A bounded decode window may split a valid instruction, but it must
        // never retire that incomplete instruction or loop on a genuine fault.
        const tail=[0x90,0x41,0xb9,0x20], at=BASE+256n;memory.writeLoader(at,[...tail,0,0,0,0x0f,5]);
        const short=await compile(memory,at,tail,{allowTruncatedTail:true});memory.setState({rip:at});
        check(short.run(8)===STATUS.DISPATCH && memory.state().rip===at+1n && memory.state().retired===1 &&
            memory.state().registers[9]===0n,'incomplete trailing instruction yields without changing its destination');
        const resumed=await compile(memory,at+1n,[0x41,0xb9,32,0,0,0,15,5],{allowTruncatedTail:true});
        check(resumed.run(8)===STATUS.HOST_CALL && memory.state().registers[9]===32n && memory.state().retired===1,
            'fresh window executes the complete instruction exactly once');
        const incomplete=await compile(memory,at+1n,[0x41,0xb9],{allowTruncatedTail:true});memory.setState({rip:at+1n});
        check(incomplete.run(8)===STATUS.UNSUPPORTED && memory.state().retired===0,'truncated first instruction cannot produce an endless continuation');
        const limitedMemory=new GuestMemory(4), limited=new W.NTVirtualMemory(limitedMemory,{maximumReservedBytes:4096});
        limited.allocate(0n,4096n,0x2000,4);let budgetStatus;
        try{limited.allocate(0n,4096n,0x2000,4);}catch(error){budgetStatus=error.status;}
        check(budgetStatus===N.NO_MEMORY && limited.reservations.length===1 && limitedMemory.usage().mappedBytes===0,
            'explicit virtual address budget rejects reservations atomically');
        const syscallAt=BASE+512n;memory.writeLoader(syscallAt,[15,5]);
        const syscall=await compile(memory,syscallAt,[15,5]), channel=new E.HostCallChannel(memory), sentinel=0xabcdef0123456789n;
        const localRegs=Array(16).fill(sentinel);localRegs[0]=0x18n;memory.setState({rip:syscallAt,registers:localRegs,flags:0x246});syscall.run(1);
        channel.local(()=>N.INVALID_HANDLE);
        let state=memory.state();
        check(state.registers[0]===BigInt(N.INVALID_HANDLE) && state.registers[1]===syscallAt+2n && state.registers[11]===0x246n &&
            state.registers.slice(2).every((x,i)=>i===9||x===sentinel) && state.rip===syscallAt+2n && state.retired===1,
            'local SYSCALL completion has exact RCX/R11 clobbers and one retirement');
        memory.map(STACK,4096,READ|WRITE);localRegs[4]=STACK+2048n;memory.writeLoader(localRegs[4],W.wordBytes(BASE));
        memory.setState({rip:syscallAt,registers:localRegs,flags:0x246});channel.local(()=>0,{wineGate:syscallAt});state=memory.state();
        check(state.registers[1]===sentinel && state.registers[11]===sentinel && state.registers[4]===STACK+2056n &&
            state.rip===BASE && state.retired===0,'local Wine completion pops only the dispatcher return and preserves RCX/R11');
        let called=false;localRegs[4]++;memory.setState({rip:syscallAt,registers:localRegs});let invalidFrame=false;
        try{channel.local(()=>{called=true;return 0;},{wineGate:syscallAt});}catch(_){invalidFrame=true;}
        check(invalidFrame && !called && memory.state().rip===syscallAt,'bad local Wine frame rejected before service mutation');
        report.virtualMemory={passed:true,guestPageBytes:4096,allocationGranularity:65536,sparseReservationBytes:Number(reserved.size),
            backingReusedCycles:128,nativeExecutableMemory:false};
    });
    await suite('original Windows PE allocates, protects, executes guest code and releases through Wine', async () => {
        const resource=async name=>node ? new Uint8Array(require('fs').readFileSync(require('path').join(process.argv[3],name))) :
            new Uint8Array(await (await fetch(name)).arrayBuffer());
        const client=new W.PortableImage(await resource('memory.exe')), ntdll=new W.PortableImage(await resource('ntdll.dll'));
        check(client.imports().map(i=>i.symbol).join(',')==='NtAllocateVirtualMemory,NtProtectVirtualMemory,NtFreeVirtualMemory',
            'unchanged PE imports original Wine memory stubs');
        const native=!node && window.webkit.messageHandlers.hostService, executions=[];
        let counter=100000000n;
        const transport=native?request=>native.postMessage(request):request=> {
            const number=BigInt('0x'+request.state.registers[0]), value=number===0x31n?++counter:BigInt(Date.now())*10000n+116444736000000000n;
            return {version:1,id:request.id,handled:true,result:'0000000000000000',output:request.output.map((r,i)=>
                ({address:r.address,bytes:bytes64(i?10000000n:value)}))};
        };
        for(const useWineGate of [false,true]) {
            const memory=new GuestMemory(512), gate=0x71000100n, done=0x71000ff0n, stack=STACK+4088n, teb=0x72000000n;
            client.map(memory);ntdll.map(memory);client.bind(memory,(library,symbol)=>{
                if(library!=='ntdll.dll')throw Error('Unexpected memory fixture DLL');return ntdll.export(symbol);});
            memory.map(STACK,4096,READ|WRITE);memory.writeLoader(stack,W.wordBytes(done));
            memory.map(teb,4096,READ|WRITE);memory.map(0x71000000n,4096,READ|EXEC,[0x90]);memory.map(0x7ffe0000n,8192,READ);
            memory.writeLoader(0x7ffe0308n,[useWineGate?1:0]);memory.writeLoader(0x7ffe1000n,W.wordBytes(gate));
            const regs=Array(16).fill(0n);regs[4]=stack;memory.setState({rip:client.base+BigInt(client.entry),registers:regs,gsBase:teb});
            const vm=new W.NTVirtualMemory(memory), clocks=new W.NTClockServices(memory,transport), channel=new E.HostCallChannel(memory);
            const execution=await new W.RegionRunner(memory,{returnAddress:done,wineGate:gate,service:g=>{
                const number=Number(memory.state().registers[0]&0xffffffffn);
                if(number===0x31 || number===0x5a)return clocks.call(g);
                if(number===0xffff)return channel.local(()=>0xc0000002,{wineGate:g});
                return vm.call(g);
            }}).run();
            check(execution.returned && execution.value===0n && execution.hostCalls===7,'original PE memory/clock program returns success');
            check(new DataView(memory.read(BASE+0x2018n,4).buffer).getUint32(0,true)===42,'guest-generated x64 function returns 42 through Wasm');
            check(new DataView(memory.read(teb+0x68n,4).buffer).getUint32(0,true)===123,'NT services preserve Win32 LastError');
            check(vm.reservations.length===0 && vm.reservedBytes===0 && vm.calls.map(c=>c.number).join(',')==='24,80,30,24' &&
                vm.calls.map(c=>c.status).join(',')==='0,0,0,3221225480','original Wine allocation/protection/release and invalid-handle status');
            check(vm.calls.every(c=>c.kind===(useWineGate?'wine-nt':'syscall')),'actual NTDLL branch selects the requested call ABI');
            check(memory.state().registers[4]===STACK+4096n,'Win64 stack restored after memory services');
            check(vm.query(client.base).type===0x1000000 && vm.query(client.base+0x1000n).protect===32,'image queries preserve PE ownership and section rights');
            executions.push({...execution,value:String(execution.value),route:useWineGate?'Wine dispatcher':'SYSCALL'});
            // Invoke the unchanged QueryVirtualMemory export as a second genuine PE entry path.
            const queryRegs=Array(16).fill(0n);queryRegs[1]=(1n<<64n)-1n;queryRegs[2]=client.base;
            queryRegs[8]=0n;queryRegs[9]=BASE+0x2040n;queryRegs[4]=stack-64n;
            memory.writeLoader(queryRegs[4],W.wordBytes(done));memory.writeLoader(queryRegs[4]+40n,W.wordBytes(48n));
            memory.writeLoader(queryRegs[4]+48n,W.wordBytes(BASE+0x2080n));
            memory.setState({rip:ntdll.export('NtQueryVirtualMemory'),registers:queryRegs,gsBase:teb});
            const query=await new W.RegionRunner(memory,{returnAddress:done,wineGate:gate,service:g=>vm.call(g)}).run();
            check(query.value===0n && query.hostCalls===1 && vm.calls[4].number===0x23,'original Wine QueryVirtualMemory export succeeds');
            const info=new DataView(memory.read(BASE+0x2040n,48).buffer);
            check(info.getBigUint64(0,true)===client.base && info.getUint32(40,true)===0x1000000 &&
                new DataView(memory.read(BASE+0x2080n,8).buffer).getBigUint64(0,true)===48n,'genuine query publishes image information and length');
        }
        report.windowsMemory={passed:true,originalPE:true,originalNTDLL:true,nativeWineClocks:!!native,executions,
            nativeExecutableMemory:false,fullWindowsLoader:false,graphicsIntegrated:false,gtaVTested:false};
    });
    const processResource=async name=>node?new Uint8Array(require('fs').readFileSync(require('path').join(process.argv[3],name))):
        new Uint8Array(await(await fetch(name)).arrayBuffer());
    const processNative=!node && window.webkit.messageHandlers.hostService;
    let processCounter=1000000n;
    const processTransport=processNative?request=>processNative.postMessage(request):request=> {
        const number=BigInt('0x'+request.state.registers[0]),value=number===0x31n?++processCounter:BigInt(Date.now())*10000n+116444736000000000n;
        return {version:1,id:request.id,handled:true,result:'0000000000000000',output:request.output.map((r,i)=>
            ({address:r.address,bytes:bytes64(i?10000000n:value)}))};
    };
    const processModules=async names=>Promise.all(names.map(async name=>({name,bytes:await processResource(name)})));
    await suite('PE process dependency linking, relocated DLL initialization and cleanup',async()=> {
        const modulesAdmission=ModuleTests.run(),roundedAdmission=RoundingTests.run();
        check(modulesAdmission.passed && modulesAdmission.checks===6312 && !modulesAdmission.failures.length &&
            modulesAdmission.guestCPUExecuted===false && modulesAdmission.gpuExecuted===false,
            'Expanded module arenas, TLS, source budgets and owned cleanup remain bounded');
        check(roundedAdmission.passed && roundedAdmission.checks===61 && !roundedAdmission.failures.length &&
            roundedAdmission.guestCPUExecuted===false && roundedAdmission.gpuExecuted===false,
            'Windows-compatible mapped extent preserves original image metadata and VM bounds');
        const admission=ImageTests.run();
        check(admission.passed && admission.checks===80 && admission.groups.length===6 &&
            admission.failures.length===0 && admission.defaultMaximumImageBytes===16777216 &&
            admission.largestExplicitMaximumImageBytes===268435456 &&
            ['nativeExecutableAllocation','guestCPUExecuted','graphicsIntegrated','physicalIPhoneTested','gtaVTested','fpsMeasured']
                .every(key=>admission[key]===false),'Explicit larger PE admission and aggregate backing remain bounded');
        const modules=await processModules(['modules.exe','forward.dll','math.dll','ntdll.dll']), executions=[];
        const original=modules.map(m=>m.bytes.slice());
        for(const useWineGate of [false,true]) {
            const p=new P.WindowsProcess({modules,main:'modules.exe',preinitialized:['ntdll.dll'],transport:processTransport,useWineGate});
            const result=await p.run(), math=p.modules.get('math.dll').image, main=p.modules.get('modules.exe').image;
            check(result.exited && result.exitCode===0n && p.state==='exited','original multi-module program starts and exits successfully');
            check(result.initializationOrder.join(',')==='ntdll.dll,math.dll,forward.dll,modules.exe','dependencies initialize before their importers');
            check(result.events.map(e=>e.module+':'+e.kind+':'+e.reason).join(',')==='math.dll:DllMain:1,math.dll:DllMain:0',
                'DLL attach/detach executes once through its actual x64 entry point');
            const data=new DataView(p.memory.read(math.base+0x2000n,32).buffer);
            check(data.getUint32(0,true)===0 && data.getUint32(4,true)===1 && data.getUint32(8,true)===1 && data.getUint32(12,true)===42,
                'DLL sees initialized state during imports and clears it during detach');
            check(math.base!==math.preferredBase && new DataView(p.memory.read(math.base+0x2080n,8).buffer).getBigUint64(0,true)===math.base+0x2000n,
                'DIR64 relocation rebases absolute data pointers');
            check(p.resolve('forward.dll','ViaName')===math.base+0x1100n && p.resolve('forward.dll','ViaOrdinal')===math.base+0x1100n &&
                p.resolve('forward.dll','SharedState')===math.base+0x2000n,'forwarded names, ordinals and data exports resolve to real image addresses');
            const iat=new DataView(p.memory.read(main.base+0x3060n,24).buffer);
            check(iat.getBigUint64(0,true)===math.base+0x1100n && iat.getBigUint64(16,true)===math.base+0x2000n,'IAT contains resolved executable and data addresses');
            check(p.clocks.calls.length===2 && p.clocks.calls.every(c=>c.kind===(useWineGate?'wine-nt':'syscall')),'DLL calls genuine Wine clock imports using the chosen ABI');
            const teb=new DataView(p.memory.read(0x72000000n,0x70).buffer),peb=new DataView(p.memory.read(0x73000000n,0x28).buffer);
            check(teb.getBigUint64(0x30,true)===0x72000000n && teb.getBigUint64(0x60,true)===0x73000000n &&
                peb.getBigUint64(0x10,true)===main.base,'TEB self, PEB and main image identity agree');
            const head=0x73001010n, first=new DataView(p.memory.read(head,16).buffer).getBigUint64(0,true);
            check(new DataView(p.memory.read(first+8n,8).buffer).getBigUint64(0,true)===head &&
                new DataView(p.memory.read(first+0x30n,8).buffer).getBigUint64(0,true)===main.base,'loader list has a main-image entry and reciprocal links');
            let duplicate=false;try{await p.run();}catch(_){duplicate=true;}check(duplicate,'an exited process cannot accidentally run initialization twice');
            const region=await compile(p.memory,main.base+0x1000n,p.memory.read(main.base+0x1000n,32));p.close();
            check(p.memory.mappings.length===0 && p.memory.usage().mappedBytes===0 && p.vm.reservedBytes===0 && region.run(1)===STATUS.INVALIDATED,
                'closing a process frees all guest mappings and invalidates compiled entries');
            executions.push({...result,exitCode:String(result.exitCode),route:useWineGate?'Wine dispatcher':'SYSCALL'});
        }
        check(modules.every((m,i)=>same(m.bytes,original[i])),'loader relocation/binding never changes its source files');
        const ordinal=modules[0].bytes.slice();new DataView(ordinal.buffer).setBigUint64(0xa40,(1n<<63n)|100n,true);
        check(new W.PortableImage(ordinal).imports()[0].symbol===100,'PE ordinal import decoding preserves the actual ordinal');
        report.windowsProcess={passed:true,authoredDLLLifecycle:true,originalNTDLL:true,executions,
            explicitlyPreinitializedLibraries:['ntdll.dll'],wineLoaderInitialization:false,graphicsIntegrated:false,gtaVTested:false};
        const schemaBytes=await processResource('apiset.bin'),schema=new W.APISetNamespace(schemaBytes),
            schemaReference=JSON.parse(new TextDecoder().decode(await processResource('apiset-reference.json')));
        check(schemaReference.contracts.length===672 && schema.rows.length===672,'original namespace has independently decoded 672 contracts');
        for(const {name,targets} of schemaReference.contracts) {
            const expected=targets.length?targets[0].target:null;
            check(schema.resolve(name+'.dll')===expected,'original API-set default resolves to the real host or absence');
            check(schema.resolve(name.toUpperCase()+'.DLL')===expected,'original API-set lookup is ASCII case insensitive');
            for(const alias of targets.slice(1))check(schema.resolve(name,alias.alias)===alias.target,'host-specific API-set target follows original namespace');
        }
        check(schema.resolve('api-ms-win-crt-runtime-l1-1-0.dll')==='ucrtbase.dll' &&
            schema.resolve('api-ms-win-crt-runtime-l1-1-9.dll')==='ucrtbase.dll',
            'version-prefix lookup agrees with pinned Wine loader rather than a fabricated DLL');
        check(schema.resolve('api-not-present-l1-1-0.dll')===undefined && schema.resolve('kernel32.dll')===undefined,
            'missing contracts and physical DLLs are distinct from unavailable hosts');
        const dv=new DataView(schemaBytes.buffer),entry=dv.getUint32(16,true),hashes=dv.getUint32(20,true),
            values=dv.getUint32(entry+16,true),nameOffset=dv.getUint32(entry+4,true);
        for(const [offset,value] of [[0,5],[4,27],[4,schemaBytes.length+1],[12,0],[12,32769],[16,29],[16,0xffffffff],
            [20,0xffffffff],[24,0],[hashes+4,672],[entry+4,0xffffffff],[entry+8,1],[entry+12,2],
            [entry+16,0xffffffff],[entry+20,65536],[values+8,1],[values+12,0xffffffff],[values+16,65536]]) {
            const bad=schemaBytes.slice();new DataView(bad.buffer).setUint32(offset,value,true);let rejected=false;
            try{new W.APISetNamespace(bad);}catch(_){rejected=true;}
            check(rejected,'malformed namespace offset, hash, count or UTF-16 fails before publication');
        }
        for(const ch of [0,0xd800,0xdc00]) {
            const bad=schemaBytes.slice();new DataView(bad.buffer).setUint16(nameOffset,ch,true);let rejected=false;
            try{new W.APISetNamespace(bad);}catch(_){rejected=true;}check(rejected,'malformed namespace string is rejected');
        }
        const changed=schemaBytes.slice(),owned=new W.APISetNamespace(changed);changed.fill(0);
        check(owned.resolve('api-ms-win-crt-runtime-l1-1-0.dll')==='ucrtbase.dll','namespace privately copies the supplied resource');
        const originals=await processModules(['process.exe','ntdll.dll','kernelbase.dll','kernel32.dll']);
        const nls={ansi:await processResource('c_1252.nls'),oem:await processResource('c_437.nls'),case:await processResource('l_intl.nls')};
        const ap=new P.WindowsProcess({modules:originals,main:'process.exe',preinitialized:['ntdll.dll','kernelbase.dll','kernel32.dll'],
            apiSet:schemaBytes,nls,transport:processTransport}).prepare();
        try {
            const pointer=new DataView(ap.memory.read(0x73000068n,8).buffer).getBigUint64(0,true);
            check(pointer===0x77e00000n && same(ap.memory.read(pointer,schema.bytes.length),schema.bytes) &&
                ap.memory.pointer(pointer,WRITE)<0 && ap.memory.pointer(pointer,EXEC)<0,
                'PEB publishes the validated original namespace as read-only data');
            await ap.initializeNls();const scratch=0x7300e000n;
            const cases=[['api-ms-win-crt-runtime-l1-1-0',true,true],['API-MS-WIN-CRT-HEAP-L1-1-0',true,true],
                ['api-ms-win-crt-runtime-l1-1-9',true,false],['api-not-present-l1-1-0',false,false]];
            for(const [name,present,exact] of cases) {
                const descriptor=new Uint8Array(16),v=new DataView(descriptor.buffer);v.setUint16(0,name.length*2,true);
                v.setUint16(2,name.length*2,true);v.setBigUint64(8,scratch+32n,true);
                ap.memory.writeLoader(scratch,descriptor);ap.memory.writeLoader(scratch+32n,
                    Array.from(name,c=>[c.charCodeAt(0)&255,c.charCodeAt(0)>>8]).flat());
                ap.memory.writeLoader(scratch+1024n,[0xa5,0xa5]);
                check(await ap.procedure(ap.resolve('ntdll.dll','ApiSetQueryApiSetPresence'),[scratch,scratch+1024n])===0n &&
                    ap.memory.read(scratch+1024n,1)[0]===Number(present),'unchanged Wine query agrees with JS contract presence');
                check(await ap.procedure(ap.resolve('ntdll.dll','ApiSetQueryApiSetPresenceEx'),[scratch,scratch+1024n,scratch+1025n])===0n &&
                    ap.memory.read(scratch+1024n,2).every(b=>b===Number(exact)),'unchanged Wine exact-version query retains separate semantics');
            }
            check(ap.resolve('api-ms-win-core-processthreads-l1-1-3.dll','GetCurrentProcessId')===ap.resolve('kernel32.dll','GetCurrentProcessId'),
                'schema host resolution reaches original exports only');
        } finally {ap.close();}
        const mathSource=modules.find(m=>m.name==='math.dll').bytes,aliases=Array.from({length:28},(_,i)=>({name:'alias'+i+'.dll',bytes:mathSource}));
        const many=new P.WindowsProcess({modules:[...originals,...aliases],main:'process.exe',maximumModules:32,maximumPages:1024,
            preload:aliases.map(m=>m.name),preinitialized:['ntdll.dll','kernelbase.dll','kernel32.dll']}).prepare();
        try {
            const head=0x73001010n,read64=a=>new DataView(many.memory.read(a,8).buffer).getBigUint64(0,true),names=[];
            for(let at=read64(head);at!==head;at=read64(at)) {
                check(names.length<32 && at>=0x73010000n && at<0x73016000n,'expanded loader records stay in their private arena');
                const d=new DataView(many.memory.read(at+0x58n,16).buffer),text=many.memory.read(d.getBigUint64(8,true),d.getUint16(0,true));
                names.push(new TextDecoder('utf-16le').decode(text));
            }
            check(names.length===32 && new Set(names).size===32,'explicit 32-module budget preserves all reciprocal loader entries');
            check(new TextDecoder('utf-16le').decode(many.memory.read(0x73008000n,28))==='C:\\process.exe',
                'expanded loader records do not corrupt the process path');
        } finally {many.close();}
        for(const maximumModules of [0,33,1.5]) {
            let rejected=false;try{new P.WindowsProcess({modules:originals,main:'process.exe',maximumModules});}catch(_){rejected=true;}
            check(rejected,'invalid or exceeded module budgets are rejected');
        }
        const bssModules=await processModules(['tls.exe','ntdll.dll']),bssImage=new W.PortableImage(bssModules[0].bytes),
            tlsDir=bssImage.raw(bssImage.directories[9].rva,40);
        new DataView(bssModules[0].bytes.buffer).setBigUint64(tlsDir+16,bssImage.base+0x2300n,true);
        const bss=new P.WindowsProcess({modules:bssModules,main:'tls.exe',preinitialized:['ntdll.dll']}).prepare();
        check(bss.memory.pointer(bssImage.base+0x2300n,WRITE)>=0 &&
            new DataView(bss.memory.read(bssImage.base+0x2300n,4).buffer).getUint32(0,true)===0,
            'TLS index can be initialized in a real writable zero-fill section');bss.close();
        report.windowsProcess.apiSets={passed:true,originalContracts:672,originalWineQueryCases:4,maximumModules:32,bssTLSIndex:true};
        const extraNls=await Promise.all([['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]]
            .map(async([name,type,id])=>({type,id,bytes:await processResource(name)})));
        const loaded=new P.WindowsProcess({modules:[...originals,...await processModules(['math.dll','forward.dll'])],main:'process.exe',
            preload:['forward.dll','math.dll'],nls,extraNls,procedureLimits:{budget:1000000,timeoutMs:30000}}).prepare();
        try {
            loaded.clocks.transport=processTransport;loaded.installUnixBridge();
            const loader=await new L.PreloadedLoader(loaded).initialize();
            const flags=name=>new DataView(loaded.memory.read(loader.records.get(name).entry+0x68n,4).buffer).getUint32(0,true);
            check((flags('ntdll.dll')&0x80000)!==0 && (flags('ntdll.dll')&0x40000)!==0 && (flags('process.exe')&0x80000)===0,
                'original Wine records mark actual NTDLL attached and leave the unstarted main unattached');
            // An export-only forwarder has no static imports. Explicitly
            // attach its preloaded target and check repeated attach calls.
            await loader.attach('kernel32.dll');await loader.attach('math.dll');
            await loader.attach('forward.dll');await loader.attach('math.dll');
            const math=loaded.modules.get('math.dll').image,attachCount=()=>new DataView(loaded.memory.read(math.base+0x2004n,4).buffer).getUint32(0,true);
            check(attachCount()===1 && (flags('math.dll')&0x80000)!==0,'original Wine attach executes DLL initialization exactly once');
            const scratch=0x7300e000n;
            loaded.memory.writeLoader(scratch,Array.from('math.dll\0',c=>[c.charCodeAt(0),0]).flat());
            check(await loaded.procedure(loaded.resolve('kernel32.dll','GetModuleHandleW'),[scratch])===math.base,
                'original GetModuleHandle finds original registered Wine records');
            check(await loaded.procedure(loaded.resolve('kernel32.dll','LoadLibraryW'),[scratch])===math.base && attachCount()===1,
                'original LoadLibrary finds preloaded module without duplicate DLL attach');
            loaded.memory.writeLoader(scratch,Array.from(new TextEncoder().encode('ViaName\0')));
            const address=await loaded.procedure(loaded.resolve('kernel32.dll','GetProcAddress'),[loaded.modules.get('forward.dll').image.base,scratch]);
            check(address===math.base+0x1100n && await loaded.procedure(address,[20n,22n])===42n,
                'original GetProcAddress resolves a forwarded export and executes its original guest function');
            check(await loaded.procedure(loaded.resolve('kernel32.dll','FreeLibrary'),[math.base])===1n && attachCount()===1,
                'original FreeLibrary retains a pinned preloaded image');
            const scheduler=new T.WindowsScheduler(loaded);
            check(scheduler.threadTasks(2).some(t=>t.module==='math.dll') && scheduler.threadTasks(3).some(t=>t.module==='math.dll') &&
                !scheduler.threadTasks(2).some(t=>t.module==='ntdll.dll'),
                'Original Wine initialization list supplies eligible forward/reverse thread notifications');
            check(await loaded.procedure(loaded.resolve('ntdll.dll','LdrDisableThreadCalloutsForDll'),[math.base])===0n &&
                !scheduler.threadTasks(2).some(t=>t.module==='math.dll') && !scheduler.threadTasks(3).some(t=>t.module==='math.dll'),
                'Original LdrDisableThreadCalloutsForDll suppresses cooperative thread notifications');scheduler.close();
            let repeated=false;try{await loader.initialize();}catch(_){repeated=true;}
            check(repeated,'preloaded record registration is single-use');
            const code=0x71000240n;
            loaded.memory.writeLoader(code,[0xb8,42,0,0,0,0xc3]);
            check(await loaded.procedure(code)===42n && loaded.metrics.at(-1).compilations>0 &&
                await loaded.procedure(code)===42n && loaded.metrics.at(-1).compilations===0,
                'Repeated process procedures reuse checked translated regions');
            loaded.memory.writeLoader(code+1n,[43]);
            check(await loaded.procedure(code)===43n && loaded.metrics.at(-1).invalidations>0,
                'Procedure cache revalidates changed guest code before executing it');
            report.windowsProcess.preloadedWine={passed:true,originalModuleAllocator:true,originalDependencyGraph:true,
                originalDLLAttach:true,attachCount:attachCount(),originalModuleLookup:true,originalForwardedExport:true,
                originalThreadCalloutFlags:true,checkedProcedureCache:true,fullDynamicLoader:false,clockCalls:loaded.clocks.calls.length};
        } finally {loaded.close();check(loaded.procedureCache.size===0,'Process close drops cached translation references');}
        const lookup=await APITests.run(processResource);
        check(lookup.passed && lookup.checks===24 && lookup.originalCalls===18 && lookup.fileRequests.length===0,
            'Original canonical API-set module lookup reaches actual synchronization exports without file fallback');
        report.windowsProcess.canonicalModuleLookup=lookup;
        report.windowsProcess.largeImageAdmission=admission;
        report.windowsProcess.moduleAdmission=modulesAdmission;
        report.windowsProcess.roundedImageAdmission=roundedAdmission;
        const user=await UTests.run(processResource);
        check(user.passed && user.checks===513 && user.originalCalls===242,'Original Win32u callback/session/DPI service checks');
        report.windowsProcess.virtualUser=user;
        const d3dDevices=await DTests.run(processResource);
        check(d3dDevices.passed && d3dDevices.checks===341 && d3dDevices.originalCalls===154 && d3dDevices.nativeGPUResources===false,
            'Original Win32u D3DKMT device handles have independent owned lifetimes');
        report.windowsProcess.d3dDevices=d3dDevices;
        const userProcess=new P.WindowsProcess({main:'process.exe',modules:await processModules(['process.exe','ntdll.dll',
            'kernel32.dll','kernelbase.dll','user32.dll','gdi32.dll','win32u.dll','ucrtbase.dll','msvcrt.dll','advapi32.dll','sechost.dll','imm32.dll']),
            maximumModules:16,maximumPages:1024,preload:['user32.dll','imm32.dll'],allowImportCycles:true,apiSet:schemaBytes,
            nls,extraNls,preserveDelayImports:true,procedureLimits:{budget:1000000,timeoutMs:30000}}).prepare();
        try {
            userProcess.clocks.transport=processTransport;userProcess.installUnixBridge();userProcess.enableUser({dpi:144});
            const original=await new L.PreloadedLoader(userProcess).initialize();
            await original.attach('user32.dll');await original.attach('user32.dll');
            const stats=userProcess.user.stats(),driver=userProcess.modules.get('win32u.dll').image,
                u32=userProcess.modules.get('user32.dll').image,callback=new DataView(userProcess.memory.read(0x73000058n,8).buffer).getBigUint64(0,true);
            check(stats.initializations===1 && stats.registrations===1 && stats.callbacks.unicode.length===17,
                'Original USER32 attach registers real client callbacks once');
            check(original.records.get('user32.dll').attached && original.records.get('gdi32.dll').attached &&
                original.records.get('imm32.dll').attached && userProcess.importCycles.includes('user32.dll'),
                'Original Wine resolves USER/GDI import cycle and original USER32 dynamically locates preloaded IMM32');
            check(callback>=u32.base && callback<u32.base+BigInt(u32.size) && userProcess.memory.read(callback,8).length===8,
                'Original USER32 publishes its actual kernel callback table');
            check(userProcess.unixBindings.some(b=>b.base===driver.base.toString(16) && b.token===userProcess.userToken.toString(16)),
                'Original Win32u DllMain successfully binds only its registered Unix module token');
            const output=0x7300e800n,length=output+16n,
                query=(handle,base,size=8n,buffer=output)=>userProcess.procedure(userProcess.resolve('ntdll.dll','NtQueryVirtualMemory'),
                    [handle,base,1000n,buffer,size,length]);
            userProcess.memory.writeLoader(output,new Uint8Array(24).fill(0xa5));
            check(await query((1n<<64n)-1n,driver.base)===0n &&
                new DataView(userProcess.memory.read(output,8).buffer).getBigUint64(0,true)===userProcess.userToken &&
                userProcess.memory.read(length,8).every(x=>x===0xa5),'Original Unix module binding writes exact token and preserves unused ReturnLength');
            const snapshot=userProcess.memory.read(output,24),bindings=userProcess.unixBindings.length;
            for(const [handle,base,size,buffer,status] of [[0n,driver.base,8n,output,W.NT.INVALID_HANDLE],
                [(1n<<64n)-1n,u32.base,8n,output,W.NT.NOT_SUPPORTED],
                [(1n<<64n)-1n,driver.base+1n,8n,output,W.NT.NOT_SUPPORTED],
                [(1n<<64n)-1n,driver.base,7n,output,W.NT.INFO_LENGTH],
                [(1n<<64n)-1n,driver.base,8n,0x77e00000n,W.NT.ACCESS_VIOLATION]])
                check(await query(handle,base,size,buffer)===BigInt(status) &&
                    userProcess.memory.read(output,24).every((x,i)=>x===snapshot[i]) && userProcess.unixBindings.length===bindings,
                    'Failed original Unix module query is atomic and exact');
            check(await userProcess.procedure(userProcess.resolve('user32.dll','GetDpiForSystem'))===96n &&
                await userProcess.procedure(userProcess.resolve('user32.dll','SetProcessDpiAwarenessContext'),[(1n<<64n)-2n])===1n &&
                await userProcess.procedure(userProcess.resolve('user32.dll','GetDpiForSystem'))===144n,
                'Original USER32 DPI-unaware and system-aware behavior observes configured display');
            const request=0x7300e900n,read32=a=>new DataView(userProcess.memory.read(a,4).buffer).getUint32(0,true),
                open=userProcess.resolve('gdi32.dll','D3DKMTOpenAdapterFromLuid'),close=userProcess.resolve('gdi32.dll','D3DKMTCloseAdapter');
            for(const useWineGate of [false,true]) {
                userProcess.memory.writeLoader(0x7ffe0308n,[useWineGate?1:0]);
                const handles=[];
                for(const luid of [0n,0xfedcba9876543210n,0xfedcba9876543210n]) {
                    userProcess.memory.writeLoader(request,[...bytes64(luid),...Array(8).fill(0xa5)]);
                    check(await userProcess.procedure(open,[request])===0n,'Original GDI/Win32u opens a bounded Wine adapter object');
                    const handle=read32(request+8n);handles.push(handle);
                    check(handle!==0 && !handles.slice(0,-1).includes(handle) && read32(request+12n)===0xa5a5a5a5 &&
                        userProcess.user.stats().adapters.some(a=>a.handle===handle && a.luid===luid.toString(16).padStart(16,'0')),
                        'Adapter owns full LUID, fresh DWORD handle and exact output width');
                }
                check(await userProcess.procedure(open,[0n])===BigInt(W.NT.INVALID_PARAMETER) &&
                    await userProcess.procedure(close,[0n])===BigInt(W.NT.INVALID_PARAMETER),'NULL adapter descriptors are rejected');
                for(const handle of handles) {
                    userProcess.memory.writeLoader(request,bytes64(BigInt(handle)));
                    check(await userProcess.procedure(close,[request])===0n &&
                        await userProcess.procedure(close,[request])===BigInt(W.NT.INVALID_PARAMETER),'Adapter closes once and stale handles never succeed');
                }
                check(userProcess.user.stats().adapters.length===0,'All opened adapters released through original GDI wrapper');
                const broken=0x76010000n,m=userProcess.memory;
                m.map(broken,8,READ|WRITE,bytes64(0x1122334455667788n));m.map(broken+8n,4,READ,Array(4).fill(0xa5));
                const before=userProcess.user.stats().adapterAllocations;
                check(await userProcess.procedure(open,[broken])===BigInt(W.NT.ACCESS_VIOLATION) &&
                    m.read(broken+8n,4).every(b=>b===0xa5) && userProcess.user.stats().adapterAllocations===before &&
                    userProcess.user.stats().adapters.length===0,'Inaccessible adapter output is atomic before allocation');
                m.unmap(broken);m.unmap(broken+8n);
                check(await userProcess.procedure(open,[broken])===BigInt(W.NT.ACCESS_VIOLATION) &&
                    await userProcess.procedure(close,[broken])===BigInt(W.NT.ACCESS_VIOLATION),'Unmapped adapter descriptors are rejected');
                for(let i=0;i<16;i++) {
                    m.writeLoader(request,[...bytes64(BigInt(i)),...Array(8).fill(0xa5)]);
                    check(await userProcess.procedure(open,[request])===0n,'Bounded adapter allocation');handles.push(read32(request+8n));
                }
                m.writeLoader(request,[...bytes64(99n),...Array(8).fill(0xa5)]);
                check(await userProcess.procedure(open,[request])===0xc000009an && read32(request+8n)===0xa5a5a5a5 &&
                    userProcess.user.stats().adapters.length===16,'Adapter limit fails without publishing a handle');
                for(const handle of handles.slice(3)) {m.writeLoader(request,bytes64(BigInt(handle)));check(await userProcess.procedure(close,[request])===0n,'Adapter budget cleanup');}
                check(userProcess.user.stats().adapters.length===0 && userProcess.user.stats().lastCall.kind===(useWineGate?'wine-nt':'syscall'),
                    'Original adapter wrappers use the selected actual NT route');
            }
            report.windowsProcess.originalUserStartup={passed:true,originalModuleCount:userProcess.modules.size,
                originalDLLAttach:true,originalUserCallbacks:true,originalWin32uBinding:true,originalImm32Load:true,
                cyclicGDIUserImports:true,registrations:stats.registrations,adapterLifecycle:true,
                adapterAllocations:userProcess.user.stats().adapterAllocations,adapterCloses:userProcess.user.stats().adapterCloses,
                windowRendering:false,gtaVTested:false};
        } finally {userProcess.close();}
    });
    await suite('relocated static TLS template, zero fill and process callbacks',async()=> {
        const modules=await processModules(['tls.exe','ntdll.dll']), executions=[];
        for(const useWineGate of [false,true]) {
            const p=new P.WindowsProcess({modules,main:'tls.exe',mainBase:0x150000000n,preinitialized:['ntdll.dll'],transport:processTransport,useWineGate}).prepare();
            const record=p.modules.get('tls.exe'),tls=record.tls,read64=a=>new DataView(p.memory.read(a,8).buffer).getBigUint64(0,true);
            check(record.image.relocationCount===5 && tls.alignment===16 && read64(0x73003000n)===0x74000000n,
                'TLS directory and callback pointers relocate; vector contains aligned guest storage');
            check(read64(0x74000000n)===7n && read64(0x74000008n)===0x5566778899aabbccn && read64(0x74000010n)===0n,
                'TLS template is copied and zero-filled before any callback');
            const result=await p.run(),base=record.image.base;
            check(result.exitCode===0n && read64(base+0x2028n)===42n && read64(base+0x2030n)===8n &&
                read64(base+0x2038n)===0x5566778899aabbccn,'executable observes changes made by TLS process-attach callback');
            check(read64(base+0x2048n)===base && read64(base+0x2060n)===0n && read64(base+0x2070n)===42n,
                'callbacks receive actual module identity and retain TLS through detach');
            check(result.events.map(e=>e.kind+':'+e.reason).join(',')==='TLS:1,TLS:0' && p.clocks.calls.length===4,
                'TLS attach runs before main, detach after main, and calls original Wine clocks');
            check(new DataView(p.memory.read(base+0x2068n,8).buffer).getUint32(4,true)===1,'one TLS detach callback');
            executions.push({...result,exitCode:String(result.exitCode),route:useWineGate?'Wine dispatcher':'SYSCALL'});p.close();
        }
        report.windowsTLS={passed:true,executions,staticInitialThreadOnly:true,threadsIntegrated:false};
        const combined=new P.WindowsProcess({modules:await processModules(['lifecycle.exe','lifecycle.dll']),main:'lifecycle.exe'});
        const lifecycle=await combined.run(), dll=combined.modules.get('lifecycle.dll').image;
        check(lifecycle.exitCode===0n && new DataView(combined.memory.read(dll.base+0x2000n,4).buffer).getUint32(0,true)===4,
            'executed DLL code verifies TLS precedes DllMain on attach and detach');
        check(lifecycle.events.map(e=>e.kind+':'+e.reason).join(',')==='TLS:1,DllMain:1,TLS:0,DllMain:0',
            'combined TLS/DllMain sequence matches Wine lifecycle');combined.close();
    });
    await suite('original Wine identity APIs and atomic process startup failures',async()=> {
        const modules=await processModules(['process.exe','kernel32.dll','kernelbase.dll','ntdll.dll']);
        const p=new P.WindowsProcess({modules,main:'process.exe',preinitialized:['ntdll.dll','kernelbase.dll','kernel32.dll'],initializeHeap:true}).prepare();
        const first=p.procedure(p.resolve('kernel32.dll','GetCurrentProcessId')),
            concurrent=p.procedure(p.resolve('kernel32.dll','GetCurrentThreadId'));let closeBlocked=false;
        try{p.close();}catch(_){closeBlocked=true;}
        const completion=await Promise.allSettled([first,concurrent]);
        check(completion[0].status==='fulfilled' && completion[0].value===1001n && completion[1].status==='rejected',
            'a concurrent procedure cannot overwrite another CPU context during asynchronous compilation');
        check(closeBlocked && p.state==='prepared','process teardown cannot race a pending guest procedure');
        const result=await p.run();
        check(result.exitCode===0n && result.procedures[0].hostCalls===0,'real Wine process/thread/current-process functions consume the guest TEB correctly');
        check(await p.procedure(p.resolve('kernel32.dll','GetProcessHeap'))===p.processHeap && p.processHeap!==0n,
            'original Wine GetProcessHeap consumes the actual initialized PEB heap');
        check(result.modules.filter(m=>m.preinitialized).length===3 && result.events.length===0 && result.wineLoaderInitialization===false,
            'service-library initialization exemption is explicit and does not claim full Wine startup');p.close();
        const originals=await processModules(['modules.exe','forward.dll','math.dll','ntdll.dll']);
        const reject=options=> {
            const process=new P.WindowsProcess({modules:originals,main:'modules.exe',preinitialized:['ntdll.dll'],...options});let error;
            try{process.prepare();}catch(e){error=e;}
            check(!!error && process.state==='failed' && process.memory.mappings.length===0 && process.memory.usage().mappedBytes===0,
                'invalid process plan fails without a published mapping prefix');process.close();return error;
        };
        reject({modules:originals.filter(m=>m.name!=='math.dll')});reject({maximumPages:2});
        const badReloc=originals.map(m=>({name:m.name,bytes:m.bytes.slice()}));
        new DataView(badReloc[2].bytes.buffer).setUint16(0x1008,0x3080,true);reject({modules:badReloc});
        const overlap=originals.map(m=>({name:m.name,bytes:m.bytes.slice()})), relocation=new DataView(overlap[2].bytes.buffer);
        relocation.setUint32(0x98+116+5*8,14,true);relocation.setUint32(0x1004,14,true);
        relocation.setUint16(0x100a,0xa081,true);relocation.setUint16(0x100c,0,true);reject({modules:overlap});
        const cycle=originals.map(m=>({name:m.name,bytes:m.bytes.slice()}));
        new DataView(cycle[2].bytes.buffer).setUint32(0xca0,0x42b0,true);cycle[2].bytes.set(new TextEncoder().encode('math.Add\0'),0xeb0);
        check(String(reject({modules:cycle})).includes('cycle'),'forwarder cycle detected before initialization');
        const badTLS=await processModules(['tls.exe','ntdll.dll']);new DataView(badTLS[0].bytes.buffer).setBigUint64(0xc40,BASE+0x2000n,true);
        reject({modules:badTLS,main:'tls.exe',mainBase:0x150000000n});
        const failure=originals.map(m=>({name:m.name,bytes:m.bytes.slice()}));
        new DataView(failure[1].bytes.buffer).setUint32(0x98+16,0x1000,true);failure[1].bytes.set([0x31,0xc0,0xc3],0x400);
        const failed=new P.WindowsProcess({modules:failure,main:'modules.exe',preinitialized:['ntdll.dll'],transport:processTransport});let attachError;
        try{await failed.run();}catch(e){attachError=e;}
        const math=failed.modules.get('math.dll').image,data=new DataView(failed.memory.read(math.base+0x2000n,12).buffer);
        check(String(attachError).includes('DLL_PROCESS_ATTACH failed') && failed.state==='failed' && failed.clocks.calls.length===0,
            'false DLL attach aborts before executable entry');
        check(data.getUint32(0,true)===0 && data.getUint32(4,true)===1 && data.getUint32(8,true)===1,
            'previously initialized dependency receives detach on startup failure');failed.close();
        report.windowsIdentity={passed:true,originalWineAPIs:true,explicitlyPreinitializedLibraries:['ntdll.dll','kernelbase.dll','kernel32.dll'],
            wineLoaderInitialization:false,execution:{...result,exitCode:String(result.exitCode)}};
    });
    await suite('native Wine loader instruction semantics and exact memory faults',async()=> {
        const encodings={add:[1,0xc8],sub:[0x29,0xc8],cmp:[0x39,0xc8],xor:[0x31,0xc8],and:[0x21,0xc8],or:[9,0xc8],test:[0x85,0xc8],
            mov:[0x89,0xc8],inc:[0xff,0xc0],dec:[0xff,0xc8],shl:[0xd3,0xe0],shr:[0xd3,0xe8],sar:[0xd3,0xf8],multiply:[0x0f,0xaf,0xc1],
            xadd:[0x0f,0xc1,0xc8],bsf:[0x0f,0xbc,0xc1],bsr:[0x0f,0xbd,0xc1],bt:[0x0f,0xa3,0xc8],bts:[0x0f,0xab,0xc8],btr:[0x0f,0xb3,0xc8],btc:[0x0f,0xbb,0xc8],zx8:[0x0f,0xb6,0xc1],
            zx16:[0x0f,0xb7,0xc1],sx8:[0x0f,0xbe,0xc1],sx16:[0x0f,0xbf,0xc1],sx32:[0x63,0xc1],div:[0xf7,0xf1],idiv:[0xf7,0xf9],not:[0xf7,0xd0]},cache=new Map();
        for(const t of vectors.loaderCases) {
            let code=t.op==='cmov'?[0x0f,0x40+Number(hex(t.b)&15n),0xc1]:encodings[t.op].slice();
            if(['bts','btr','btc'].includes(t.op)&&t.a===t.b)code[code.length-1]=0xc0;
            if(t.width===8) {if(code[0]===0x0f)code[1]--;else code[0]--;}
            if(t.width===16)code.unshift(0x66);else if(t.width===64)code.unshift(0x48);
            const key=code.join(',');if(!cache.has(key))cache.set(key,await fixture([...code,0x0f,5]));
            const {memory,region}=cache.get(key),registers=Array.from({length:16},(_,i)=>BigInt(i+1)<<48n);
            registers[0]=hex(t.a);registers[1]=hex(t.b);registers[2]=hex(t.high);memory.setState({rip:BASE,registers,flags:t.initialFlags});
            check(region.run(1)===STATUS.BUDGET,'loader '+t.op+' executes one exact instruction');const s=memory.state();
            const scanZero=['bsf','bsr'].includes(t.op) && (hex(t.b)&((1n<<BigInt(t.width))-1n))===0n;
            if(!scanZero)check(s.registers[0]===hex(t.value),'native loader '+t.op+' '+t.width+' value');
            check((s.flags&t.flagMask)===(t.flags&t.flagMask),'native loader '+t.op+' '+t.width+' defined flags');
            check(s.rip===BASE+BigInt(code.length) && s.retired===1,'loader instruction RIP and retirement');
            check(s.registers[1]===(t.op==='xadd'?hex(t.other):registers[1]) &&
                s.registers[2]===(['div','idiv'].includes(t.op)?hex(t.other):registers[2]) &&
                s.registers.slice(3).every((v,i)=>v===registers[i+3]),'loader instruction preserves unrelated registers');
            if(['bt','bts','btr','btc'].includes(t.op)) {
                const group=({bt:4,bts:5,btr:6,btc:7})[t.op],immediate=Number(hex(t.b)&255n),
                    immediateCode=[...(t.width===16?[0x66]:t.width===64?[0x48]:[]),0x0f,0xba,0xc0|(group<<3),immediate],
                    witness=await fixture([...immediateCode,0x0f,5]);
                witness.memory.setState({rip:BASE,registers,flags:t.initialFlags});
                check(witness.region.run(1)===STATUS.BUDGET&&witness.memory.state().registers[0]===hex(t.value),
                    'Immediate bit index modulo operand width matches actual Intel reference');
                const v=witness.memory.state();check((v.flags&t.flagMask)===(t.flags&t.flagMask)&&v.registers.slice(1).every((x,i)=>x===registers[i+1]),
                    'Immediate bit operation preserves native defined flags and unrelated GPRs');
            }
        }
        for(const t of vectors.cases.slice(0,32))for(let cc=0;cc<16;cc++) {
            const f=await fixture([0x0f,0x90+cc,0xc4,0x0f,5]),regs=Array(16).fill(0n);regs[0]=hex(t.a);
            f.memory.setState({rip:BASE,registers:regs,flags:t.initialFlags});check(f.region.run(1)===STATUS.BUDGET,'SETcc AH');
            const s=f.memory.state(),value=BigInt((t.conditions>>>cc)&1);
            check(s.registers[0]===((regs[0]&~0xff00n)|(value<<8n)),'SETcc preserves both sides of AH');
            check(s.flags===t.initialFlags,'SETcc preserves flags');
        }
        for(const size of [1,2])for(const split of [false,true]) {
            const memory=new GuestMemory();memory.map(BASE,4096,READ|EXEC);
            if(split){memory.map(DATA,1,READ|WRITE,[0xa5]);memory.map(DATA+1n,15,READ|WRITE,Array(15).fill(0xa5));}
            else memory.map(DATA,16,READ|WRITE,Array(16).fill(0xa5));
            const code=[...(size===2?[0x66]:[]),0xc6+(size===2?1:0),0x03,0x5a,...(size===2?[0x3c]:[]),0x0f,5];
            memory.writeLoader(BASE,code);const region=await compile(memory,BASE,code),regs=Array(16).fill(0n);regs[3]=DATA;
            memory.setState({rip:BASE,registers:regs});check(region.run(1)===STATUS.BUDGET,'narrow memory store');
            const bytes=memory.read(DATA,16);check(bytes[0]===0x5a && (size===1 || bytes[1]===0x3c) &&
                bytes.slice(size).every(b=>b===0xa5),'byte/word stores retain neighboring storage across mapping boundaries');
            if(size===2 && split) {
                memory.protect(DATA+1n,READ);memory.writeLoader(DATA,[0xa5]);memory.setState({rip:BASE,registers:regs,flags:0xa93});
                check(region.run(1)===STATUS.INVALIDATED,'mapping edit invalidates narrow-store region');
                const checked=await compile(memory,BASE,code);check(checked.run(1)===STATUS.MEMORY_FAULT && memory.read(DATA,1)[0]===0xa5 &&
                    memory.state().rip===BASE && memory.state().retired===0 && memory.state().flags===0xa93,'split word store faults before any byte or CPU state is committed');
            }
        }
        const missing=await fixture([0x0f,0x44,0x03,0x0f,5]),r=Array(16).fill(0n);r[0]=0xabcdefn;r[3]=DATA;
        missing.memory.setState({rip:BASE,registers:r,flags:0x202});
        check(missing.region.run(1)===STATUS.MEMORY_FAULT && missing.memory.state().registers[0]===r[0] &&
            missing.memory.state().retired===0,'false CMOV still faults on an inaccessible memory source');
        const alias=await fixture([0xf0,0x48,0x0f,0xc1,0x09,0x0f,5]),ar=Array(16).fill(0n);ar[1]=DATA;
        alias.memory.map(DATA,16,READ|WRITE,bytes64(7n));alias.memory.setState({rip:BASE,registers:ar});
        const aliasRegion=await compile(alias.memory,BASE,[0xf0,0x48,0x0f,0xc1,0x09,0x0f,5]);
        check(aliasRegion.run(1)===STATUS.BUDGET && alias.memory.state().registers[1]===7n &&
            new DataView(alias.memory.read(DATA,8).buffer).getBigUint64(0,true)===DATA+7n,'LOCK XADD resolves memory before overwriting its addressing register');
        for(const bytes of [[0xf0,0x90],[0xf0,0xff,0xc0],[0xf0,0x0f,0x44,0x03],[0x41,0x90],[0x66,0x66,0x89,0xc0]]) {
            const f=await fixture(bytes);check(f.region.run(1)===STATUS.UNSUPPORTED && f.memory.state().retired===0,'invalid/unsupported LOCK or padding stops before execution');
        }
        for(const bytes of [[0xf3,0x90],[0x66,0x90],[0x66,0x66,0x2e,0x0f,0x1f,0x84,0,0,0,0,0]]) {
            const f=await fixture([...bytes,0x0f,5]);check(f.region.run(1)===STATUS.BUDGET && f.memory.state().rip===BASE+BigInt(bytes.length),'Wine multi-byte NOP does not access its encoded memory operand');
            if(bytes[0]===0xf3)check(f.memory.state().flags===0x202 && f.memory.state().registers.every(v=>v===0n),
                'PAUSE preserves all architectural integer state while retiring once');
        }
        for(const [code,a,hi,b] of [[[0xf7,0xf1],1n,0n,0n],[[0xf7,0xf1],0n,1n,1n],[[0xf7,0xf9],0x80000000n,0xffffffffn,0xffffffffn]]) {
            const f=await fixture(code),regs=Array(16).fill(0n);regs[0]=a;regs[1]=b;regs[2]=hi;
            f.memory.setState({rip:BASE,registers:regs,flags:0xa93});check(f.region.run(1)===STATUS.DIVIDE_ERROR &&
                f.memory.state().registers.every((v,i)=>v===regs[i]) && f.memory.state().flags===0xa93 &&
                f.memory.state().rip===BASE && f.memory.state().retired===0,'zero divisor/overflow returns precise #DE without a Wasm trap');
        }
        report.loaderInstructions={passed:true,nativeReferenceCases:vectors.loaderCaseCount,unsharedSingleExecutor:true};
    });
    await suite('unmodified Wine process heap allocation, resize and cleanup',async()=> {
        const modules=await processModules(['heap.exe','ntdll.dll']),executions=[];
        const abi=new P.WindowsProcess({modules,main:'heap.exe',preinitialized:['ntdll.dll']}).prepare();
        for(const count of [0,4,5,6,16]) {
            const code=[0x48,0x89,0xc8],args=Array.from({length:count},(_,i)=>BigInt(i+1));
            for(const encoding of [[0x48,1,0xd0],[0x4c,1,0xc0],[0x4c,1,0xc8]])code.push(...encoding);
            for(let i=4;i<count;i++)code.push(0x48,3,0x84,0x24,40+(i-4)*8,0,0,0);code.push(0xc3);
            abi.memory.writeLoader(0x71000200n,code);
            check(await abi.procedure(0x71000200n,args)===BigInt(count*(count+1)/2) && (abi.memory.state().registers[4]&15n)===0n,
                'Win64 register/shadow-space/stack arguments and post-return alignment for '+count+' parameters');
        }
        let over=false;try{await abi.procedure(0x71000200n,Array(17).fill(1n));}catch(_){over=true;}
        check(over && !abi.busy,'oversized call frame is rejected before execution');
        // The prepared process admission size is the heap-exhaustion limit.
        // close() now relinquishes that allocation rather than retaining it.
        const minimumPages=Math.ceil(abi.memory.usage().allocatedWasmBytes/65536);abi.close();
        const limited=new P.WindowsProcess({modules,main:'heap.exe',preinitialized:['ntdll.dll'],initializeHeap:true,maximumPages:minimumPages});
        let exhausted=false;try{await limited.run();}catch(e){exhausted=String(e).includes('heap allocation failed');}
        check(exhausted && limited.state==='failed' && limited.processHeap===0n &&
            new DataView(limited.memory.read(0x73000030n,8).buffer).getBigUint64(0,true)===0n,'heap backing exhaustion aborts startup without publishing an invalid heap');
        limited.close();check(limited.memory.usage().mappedBytes===0 && limited.vm.reservedBytes===0,'failed heap startup releases its outstanding virtual reservation');
        for(const useWineGate of [false,true]) {
            const p=new P.WindowsProcess({modules,main:'heap.exe',preinitialized:['ntdll.dll'],initializeHeap:true,useWineGate});
            const result=await p.run();check(result.exitCode===0n,'guest verifies real Wine allocation, size, preservation, zero-fill and BOOLEAN free');
            check(p.processHeap>0xffffffffn && new DataView(p.memory.read(0x73000030n,8).buffer).getBigUint64(0,true)===p.processHeap,
                'actual original RtlCreateHeap publishes a 64-bit PEB.ProcessHeap');
            check(p.vm.calls.length===3 && p.vm.calls.every(c=>c.status===0 && c.kind===(useWineGate?'wine-nt':'syscall')),
                'original Wine allocator uses actual reserve/commit services with correct stack argument ABI');
            check(p.memory.read(0x73002000n,4096).every(b=>b===0),'Wine private PEB debug options cannot overlap process parameters');
            executions.push({...result,exitCode:String(result.exitCode),processHeap:p.processHeap.toString(16),route:useWineGate?'Wine dispatcher':'SYSCALL'});
            p.close();check(p.memory.usage().mappedBytes===0 && p.vm.reservedBytes===0,'process cleanup releases the heap and all its backing');
        }
        report.windowsHeap={passed:true,originalWineAllocator:true,executions,wineLoaderInitialization:false,threadsIntegrated:false};
    });
    await suite('original Wine NLS initialization, Unicode casing and code-page conversion',async()=> {
        const modules=await processModules(['heap.exe','ntdll.dll']),
            tables={ansi:await processResource('c_1252.nls'),oem:await processResource('c_437.nls'),case:await processResource('l_intl.nls')},
            reference=JSON.parse(new TextDecoder().decode(await processResource('nls-reference.json')));
        const options={modules,main:'heap.exe',preinitialized:['ntdll.dll'],initializeHeap:true};
        for(const [table,at,value] of [['ansi',0,0xffff],['ansi',2,65001],['ansi',4,2],['ansi',26,0xffff],
            ['oem',14,1],['case',0,0],['case',2,0xffff],['case',4,0xffff],['case',2870,0xffff]]) {
            const nls={...tables,[table]:Uint8Array.from(tables[table])};new DataView(nls[table].buffer).setUint16(at,value,true);
            let rejected=false;try{new P.WindowsProcess({...options,nls});}catch(_){rejected=true;}
            check(rejected,'malformed NLS '+table+' offset '+at+' rejected before mapping');
        }
        for(const name of ['ansi','oem','case']) {
            const nls={...tables,[name]:tables[name].slice(0,32)};let rejected=false;
            try{new P.WindowsProcess({...options,nls});}catch(_){rejected=true;}
            check(rejected,'truncated NLS '+name+' rejected before mapping');
        }
        const original=Uint8Array.from(tables.ansi),p=new P.WindowsProcess({...options,nls:tables}).prepare();
        tables.ansi.fill(0);check(p.memory.read(p.nlsAddresses.ansi,original.length).every((b,i)=>b===original[i]),
            'source mutation cannot change private NLS snapshot');tables.ansi.set(original);
        for(const name of ['ansi','oem','case']) {
            let rejected=false;try{p.memory.read(p.nlsAddresses[name],1,WRITE);}catch(_){rejected=true;}
            check(rejected,'NLS source '+name+' is read-only');
        }
        await p.initializeNls();const metrics=p.metrics.length;
        await p.initializeNls();check(p.nlsInitialized && p.metrics.length===metrics && metrics===2,'original init/reset runs exactly once');
        const pointers=new DataView(p.memory.read(0x730000a0n,24).buffer);
        check(['ansi','oem','case'].every((name,i)=>pointers.getBigUint64(i*8,true)===p.nlsAddresses[name]),'PEB publishes the actual NLS guest addresses');
        const get=name=>p.resolve('ntdll.dll',name), scratch=0x7300b000n, output=scratch+0x400n, length=scratch+0x800n,
            utf16=points=>{const b=new Uint8Array(points.length*2),v=new DataView(b.buffer);points.forEach((c,i)=>v.setUint16(i*2,c,true));return b;},
            readLength=()=>new DataView(p.memory.read(length,4).buffer).getUint32(0,true);
        const cases={};
        for(const direction of ['upper','lower']) {
            const address=get(direction==='upper'?'RtlUpcaseUnicodeChar':'RtlDowncaseUnicodeChar');
            for(const c of reference.case)check(Number((await p.procedure(address,[BigInt(c.input)]))&65535n)===c[direction],
                'original Wine '+direction+' U+'+c.input.toString(16)+' matches independent UCD');
            cases[direction]=reference.case.length;
        }
        for(const [name,toUnicode,toByte] of [['cp1252','RtlMultiByteToUnicodeN','RtlUnicodeToMultiByteN'],
            ['cp437','RtlOemToUnicodeN','RtlUnicodeToOemN']]) {
            p.memory.writeLoader(scratch,Uint8Array.from({length:256},(_,i)=>i));p.memory.writeLoader(output,new Uint8Array(520).fill(0xa5));
            const result=await p.procedure(get(toUnicode),[output,512n,length,scratch,256n]);
            check((result&0xffffffffn)===0n && readLength()===512,'original '+name+' conversion reports exact byte count');
            const unicode=p.memory.read(output,512),view=new DataView(unicode.buffer);
            for(let i=0;i<256;i++)check(view.getUint16(i*2,true)===reference.codePages[name][i],name+' independent byte mapping '+i);
            check(p.memory.read(output+512n,8).every(b=>b===0xa5),'conversion preserves destination tail');
            p.memory.writeLoader(scratch,unicode);p.memory.writeLoader(output,new Uint8Array(260).fill(0xa5));
            check((await p.procedure(get(toByte),[output,256n,length,scratch,512n])&0xffffffffn)===0n && readLength()===256,
                name+' reverse conversion reports byte count');
            check(p.memory.read(output,256).every((b,i)=>b===i),'all256 '+name+' bytes round-trip through original Wine');
            check(p.memory.read(output+256n,4).every(b=>b===0xa5),'reverse conversion preserves destination tail');
            p.memory.writeLoader(scratch,[65,66,67]);p.memory.writeLoader(output,new Uint8Array(8).fill(0xa5));
            await p.procedure(get(toUnicode),[output,5n,length,scratch,3n]);
            check(readLength()===4 && p.memory.read(output,8).every((b,i)=>b===[65,0,66,0,0xa5,0xa5,0xa5,0xa5][i]),
                name+' short odd-byte destination publishes complete WCHARs only');
            await p.procedure(get(toUnicode),[output,0n,length,scratch,3n]);check(readLength()===0,'zero output capacity '+name);
            p.memory.writeLoader(scratch,utf16([0x4e2d]));await p.procedure(get(toByte),[output,1n,length,scratch,2n]);
            check(readLength()===1 && p.memory.read(output,1)[0]===63,name+' unmappable Unicode uses original default character');
        }
        // Real five-argument case-insensitive compare exercises the same table
        // through the Windows string API, including non-ASCII and embedded NUL.
        const left=utf16([0x47,0xe9,0x3c9,0x44f,0,65]),right=utf16([0x67,0xc9,0x3a9,0x42f,0,97]);
        p.memory.writeLoader(scratch,left);p.memory.writeLoader(scratch+0x100n,right);
        check((await p.procedure(get('RtlCompareUnicodeStrings'),[scratch,6n,scratch+0x100n,6n,1n])&0xffffffffn)===0n,
            'Wine case-insensitive string comparison covers accented/Greek/Cyrillic and embedded NUL');
        check((await p.procedure(get('RtlCompareUnicodeStrings'),[scratch,6n,scratch+0x100n,6n,0n])&0xffffffffn)!==0n,
            'case-sensitive comparison remains distinct');
        const result=await p.run();check(result.exitCode===0n && result.nlsInitialized,'NLS stays initialized throughout actual Wine heap startup');
        p.close();check(p.memory.usage().mappedBytes===0 && p.vm.reservedBytes===0,'NLS process teardown releases tables and heap');
        const automatic=new P.WindowsProcess({...options,nls:tables});const startup=await automatic.run();
        check(startup.exitCode===0n && automatic.nlsInitialized && automatic.metrics.length===4,'automatic NLS init precedes Wine heap and entry');automatic.close();
        report.windowsNls={passed:true,originalWineCode:true,originalWineTables:true,caseReference:reference.source,
            unicodeVersion:reference.unicodeVersion,caseCharacters:cases,codePageCharacters:512,
            execution:{...startup,exitCode:String(startup.exitCode)},wineLoaderInitialization:false,fullLocaleServices:false};
    });
    await suite('original Wine NT threads, event waits and private CPU/TLS contexts',async()=> {
        const original=await processResource('ntdll.dll'),exports=new W.PortableImage(original);
        for(const [name,key] of [['NtCreateEvent','createEvent'],['NtSetEvent','setEvent'],['NtResetEvent','resetEvent'],
            ['NtWaitForSingleObject','waitSingle'],['NtWaitForMultipleObjects','waitMultiple'],['NtDelayExecution','delay'],
            ['NtCreateThreadEx','createThread'],['NtTerminateThread','terminateThread'],['NtResumeThread','resumeThread'],['NtYieldExecution','yield'],['NtClose','close'],['NtQueryInformationThread','queryThread']]) {
            const at=exports.raw(exports.exportEntry(name).rva,8);
            check(exports.u32(at+4)===T.IDS[key],'service ID agrees with original pinned Wine export '+name);
        }
        const executions=[];
        for(const useWineGate of [false,true])for(const [name,quantum,expected] of [['threads.exe',64,'42'],['threads.exe',1,'42'],
            ['suspended.exe',64,'42'],['exit-thread.exe',64,'77']]) {
            const p=new P.WindowsProcess({modules:[{name,bytes:await processResource(name)},{name:'ntdll.dll',bytes:original}],
                main:name,preinitialized:['ntdll.dll'],useWineGate,threading:true,schedulerOptions:{quantum}});
            const r=await p.run(),e=r.execution;
            check(r.exitCode===0n && e.threads.length===2 && e.threads[1].exitCode===expected,'original Windows PE checks parent/child state and worker exit '+name);
            check(e.threads.every(t=>t.state==='exited') && e.switches>8 && e.idleSleeps>0,'cooperative threads terminate and timed waits sleep without polling');
            // With single-instruction quanta the parent can signal before the
            // child enters its wait. That is legal; its timed wait must still
            // block. Larger quanta additionally exercise the blocked join/event.
            check(e.ntCalls.some(c=>c.number===0x34 && c.status===null) &&
                (quantum===1 || e.ntCalls.some(c=>c.number===4 && c.status===null)) &&
                e.ntCalls.every(c=>c.kind===(useWineGate?'wine-nt':'syscall')),
                'real NTDLL waits resume at the original NT boundary under either legal thread ordering');
            check(p.scheduler.objects.size===1,'guest closes its event and worker handles while coordinator retains main identity');
            const callbacks=new DataView(p.memory.read(p.modules.get(name).image.base+0x2040n,16).buffer);
            check([0,1,2,3].every(reason=>callbacks.getUint32(reason*4,true)===(reason===3 && name==='exit-thread.exe'?0:1)) &&
                r.events.filter(event=>event.threadId==='1003').map(event=>event.reason).join(',')===(name==='exit-thread.exe'?'2':'2,3'),
                'executable TLS runs in the worker context; forced termination skips DLL_THREAD_DETACH');
            executions.push({...r,exitCode:String(r.exitCode),execution:{...e,value:String(e.value)},fixture:name,quantum,route:useWineGate?'Wine dispatcher':'SYSCALL'});
            p.close();check(p.memory.usage().mappedBytes===0 && p.scheduler.objects.size===0,'thread teardown releases mappings and handles');
        }
        for(const useWineGate of [false,true]) {
            const options={modules:await processModules(['deadlock.exe','ntdll.dll']),main:'deadlock.exe',preinitialized:['ntdll.dll'],useWineGate,threading:true};
            const p=new P.WindowsProcess(options);let deadlocked=false;
            try{await p.run();}catch(e){deadlocked=String(e).includes('deadlock');}
            check(deadlocked && p.state==='failed' && p.scheduler.threads.every(t=>t.state==='waiting'),
                'unsignaled infinite wait is diagnosed without fabricated success or a spin loop');p.close();
            const limited=new P.WindowsProcess({...options,main:'deadlock.exe',schedulerOptions:{maximumThreads:1}});
            const r=await limited.run();check(r.exitCode===1n && limited.scheduler.threads.length===1 &&
                limited.scheduler.calls.some(c=>c.number===0x85 && c.status===W.NT.NO_MEMORY),'thread-capacity failure publishes no partial child');limited.close();
        }
        // Exercise event semantics through original NTDLL wrappers as isolated
        // local services, with zero timeouts so no scheduler ownership is lent.
        for(const useWineGate of [false,true]) {
            const p=new P.WindowsProcess({modules:await processModules(['heap.exe','ntdll.dll']),main:'heap.exe',preinitialized:['ntdll.dll'],useWineGate}).prepare(),
                s=new T.WindowsScheduler(p),at=0x7300b000n,zero=at+0x100n,list=at+0x120n,previous=at+0x140n;
            p.scheduler=s;s.running=true;s.current={id:p.threadId,kind:'thread',access:0x1fffff,state:'ready'};
            const call=async(name,args)=>(await p.procedure(p.resolve('ntdll.dll',name),args))&0xffffffffn,
                word=address=>new DataView(p.memory.read(address,8).buffer).getBigUint64(0,true),
                create=async(type,state,access=0x1f0003n)=> {
                    check(await call('NtCreateEvent',[at,access,0n,BigInt(type),BigInt(state)])===0n,'NT event creation');return word(at);
                },wait=handle=>call('NtWaitForSingleObject',[handle,0n,zero]),
                multi=async(handles,all)=> {p.memory.writeLoader(list,handles.flatMap(h=>bytes64(h)));return call('NtWaitForMultipleObjects',[BigInt(handles.length),list,all?0n:1n,0n,zero]);};
            const a=await create(1,1),b=await create(1,0),manual=await create(0,1);
            check(await multi([a,b],true)===0x102n && s.object(a).signaled,'WaitAll timeout never consumes a partially ready auto-reset event');
            check(await call('NtSetEvent',[b,previous])===0n && word(previous)===0n,'SetEvent reports previous clear state');
            check(await multi([a,b],true)===0n && !s.object(a).signaled && !s.object(b).signaled,'WaitAll atomically consumes all ready auto-reset events');
            await call('NtSetEvent',[b,0n]);check(await multi([a,b],false)===1n && await multi([a,b],false)===0x102n,'WaitAny reports the ready index and consumes only that event');
            await call('NtSetEvent',[a,0n]);await call('NtSetEvent',[b,0n]);
            check(await multi([a,b],false)===0n && s.object(b).signaled && await multi([a,b],false)===1n,'WaitAny preserves the other ready event');
            check(await wait(manual)===0n && await wait(manual)===0n,'manual reset releases repeated waits');
            check(await call('NtResetEvent',[manual,previous])===0n && word(previous)===1n && await wait(manual)===0x102n,
                'ResetEvent reports prior state and clears a manual event');
            const count=s.objects.size;
            check(await call('NtCreateEvent',[0xdead0000n,0x1f0003n,0n,0n,0n])===BigInt(W.NT.ACCESS_VIOLATION) && s.objects.size===count,
                'invalid event output cannot publish a handle');
            check(await call('NtSetEvent',[manual,0xdead0000n])===BigInt(W.NT.ACCESS_VIOLATION) && !s.object(manual).signaled,
                'invalid previous-state output cannot signal an event');
            check(await multi([a,a],true)===BigInt(W.NT.INVALID_PARAMETER),'duplicate wait handles rejected');
            check(await call('NtWaitForSingleObject',[manual,1n,zero])===BigInt(W.NT.NOT_SUPPORTED),'APC/alertable behavior is explicitly unsupported');
            const restricted=await create(0,1,2n);check(await wait(restricted)===0xc0000022n,'waiting requires SYNCHRONIZE access');
            for(const h of [a,b,manual,restricted])check(await call('NtClose',[h])===0n,'event handle closes');
            check(await call('NtClose',[a])===BigInt(W.NT.INVALID_HANDLE),'stale handles never close another object');
            const replaced=await create(1,0);check(replaced!==a && await call('NtSetEvent',[a,0n])===BigInt(W.NT.INVALID_HANDLE),'closed handle IDs never recycle');
            await call('NtClose',[replaced]);
            s.nextHandle=0x60100000n;check(await call('NtCreateEvent',[at,0x1f0003n,0n,0n,0n])===BigInt(W.NT.NO_MEMORY),
                'handle namespace exhaustion fails before publication');
            s.running=false;s.current=null;p.close();check(p.memory.usage().mappedBytes===0,'service-only event harness releases all backing');
        }
        report.windowsThreads={passed:true,originalNTDLL:true,executions,cooperativeOnly:true,privateTEBAndTLS:true,executableTlsLifecycle:true,
            nativeParallelism:false,wineUserThreadStart:false,fullWineLoader:false,graphicsIntegrated:false};
    });
    await suite('original Wine Win32 and RTL thread creation, attributes and query services',async()=> {
        const executions=[];
        const executionLimits=[];
        for(const [options,reason] of [[{budget:1},'instruction budget'],[{timeoutMs:1,budget:1000000000},'wall-clock deadline']]) {
            const p=new P.WindowsProcess({modules:await processModules(['threads.exe','ntdll.dll']),main:'threads.exe',
                preinitialized:['ntdll.dll'],threading:true,schedulerOptions:options});
            let failure=null;try{await p.run();}catch(e){failure=e;}
            const d=failure && failure.schedulerState;
            check(d && d.reason===reason && p.state==='failed' && p.scheduler.running===false && p.busy===false,
                'scheduler independently enforces its original instruction and wall-clock safeguards');
            check(reason==='instruction budget'?d.retired===1 && d.budget===1:d.elapsedMs>=1 && d.retired<d.budget,
                'execution limit reports actual retirement and elapsed time without a fabricated completion');
            check(d.threads.length>0 && d.threads.every(t=>t.rip!==null) && d.recentCalls.length<=16,
                'bounded failure state identifies the affected guest threads');
            if(reason==='instruction budget')for(const budget of [0,-1,1.5,10000000001,Infinity,NaN]){
                let rejected=false;try{new T.WindowsScheduler(p,{budget});}catch(_){rejected=true;}
                check(rejected,'Invalid or excessive scheduler instruction limit is rejected');
            }
            executionLimits.push(d);p.close();check(p.memory.usage().mappedBytes===0 && p.scheduler.objects.size===0,
                'limited execution releases guest mappings and handles');
        }
        for(const useWineGate of [false,true])for(const [name,quantum] of [['rtl-threads.exe',64],['rtl-suspended.exe',64],
            ['win32-threads.exe',64],['win32-suspended.exe',64],['win32-threads.exe',1]]) {
            const libraries=['ntdll.dll',...(name.startsWith('win32')?['kernel32.dll','kernelbase.dll']:[])],
                p=new P.WindowsProcess({modules:await processModules([name,...libraries]),main:name,preinitialized:libraries,
                    useWineGate,threading:true,schedulerOptions:{quantum}}),r=await p.run(),e=r.execution;
            check(r.exitCode===0n && e.threads.length===2 && e.threads[1].exitCode==='42' && e.threads.every(t=>t.state==='exited'),
                'original '+name+' creates, identifies, waits for and closes its worker');
            check(e.ntCalls.some(c=>c.number===T.IDS.createThread && c.status===0) && e.idleSleeps>0 &&
                e.ntCalls.every(c=>c.kind===(useWineGate?'wine-nt':'syscall')),'full Wine wrappers reach the selected NT boundary');
            check(!name.startsWith('win32') || e.ntCalls.some(c=>c.number===T.IDS.queryThread && c.status===0),
                'GetExitCodeThread/GetThreadId/GetProcessIdOfThread use original NtQueryInformationThread');
            const main=p.scheduler.threads[0],worker=p.scheduler.threads[1],m=p.memory,
                word=a=>new DataView(m.read(a,8).buffer).getBigUint64(0,true),activation=t=>word(t.teb+0x2c8n);
            check(activation(main)===main.teb+0x4000n && activation(worker)===worker.teb+0x4000n &&
                activation(main)!==activation(worker) && word(activation(main))===0n && word(activation(worker))===0n,
                'each thread has a private, initialized empty activation-context stack');
            check(word(main.teb+0x1478n)===main.stack && word(worker.teb+0x1478n)===worker.stack,
                'private TEB DeallocationStack agrees with each guest stack allocation');
            const counts=new DataView(m.read(p.modules.get(name).image.base+0x2040n,16).buffer);
            check([0,1,2,3].every(reason=>counts.getUint32(reason*4,true)===1),'full wrappers preserve executable TLS notifications');
            const out=0x7300b000n;
            m.writeLoader(out,Array(16).fill(0xa5));
            check(await p.procedure(p.resolve('ntdll.dll','RtlGetActiveActivationContext'),[out])===0n && word(out)===0n,
                'unmodified activation-context query safely reads the empty main-thread stack');
            if(name.startsWith('win32')) {
                await p.procedure(p.resolve('kernel32.dll','GetCurrentThreadStackLimits'),[out,out+8n]);
                check(word(out)===main.stack && word(out+8n)===main.stack+65536n,'original Win32 stack-limit query reads real TEB bounds');
            }
            executions.push({...r,exitCode:String(r.exitCode),execution:{...e,value:String(e.value)},fixture:name,quantum,
                route:useWineGate?'Wine dispatcher':'SYSCALL'});
            p.close();check(m.usage().mappedBytes===0 && p.scheduler.objects.size===0,'Win32 thread cleanup releases all handles and backing');
        }
        for(const useWineGate of [false,true]) {
            const p=new P.WindowsProcess({modules:await processModules(['heap.exe','ntdll.dll']),main:'heap.exe',preinitialized:['ntdll.dll'],useWineGate}).prepare(),
                s=new T.WindowsScheduler(p),m=p.memory,at=0x7300b000n,oa=at+0x80n,list=at+0x100n,cid=at+0x200n,teb=cid+0x20n,length=cid+0x40n,
                main={id:p.threadId,teb:0x72000000n,stack:0x7ffff00000n,stackBytes:65536,kind:'thread',access:0x1fffff,state:'ready',exitCode:null,startAddress:BASE+0x1000n};
            p.scheduler=s;s.running=true;s.current=main;s.threads.push(main);
            const call=async(name,args)=>(await p.procedure(p.resolve('ntdll.dll',name),args))&0xffffffffn,
                word=a=>new DataView(m.read(a,8).buffer).getBigUint64(0,true),
                attrs=(items,flags=0)=> {
                    const object=new Uint8Array(48),v=new DataView(object.buffer);v.setUint32(0,48,true);v.setUint32(24,flags,true);m.writeLoader(oa,object);
                    m.writeLoader(list,[...bytes64(BigInt(8+32*items.length)),...items.flatMap(item=>item.flatMap(bytes64))]);
                },create=(output=at,object=oa,attributes=list)=>call('NtCreateThreadEx',[output,0x1fffffn,object,(1n<<64n)-1n,BASE+0x1000n,0n,1n,0n,0n,0n,attributes]),
                valid=()=>attrs([[0x10003n,16n,cid,length],[0x10004n,8n,teb,length+8n]]),
                atomicFailure=async(status,action)=> {
                    m.writeLoader(at,Array(8).fill(0xa5));m.writeLoader(cid,Array(80).fill(0xa5));
                    const before=m.read(cid,80),generation=m.generation,threads=s.threads.length,objects=s.objects.size;
                    check(await action()===BigInt(status) && m.generation===generation && s.threads.length===threads && s.objects.size===objects &&
                        word(at)===0xa5a5a5a5a5a5a5a5n && m.read(cid,80).every((b,i)=>b===before[i]),
                        'invalid creation metadata/output is rejected before mapping a child or publishing any output');
                };
            valid();m.writeLoader(oa,bytes64(40n));await atomicFailure(W.NT.INVALID_PARAMETER,()=>create());
            valid();m.writeLoader(oa+16n,bytes64(1n));await atomicFailure(W.NT.NOT_SUPPORTED,()=>create());
            valid();m.writeLoader(oa+24n,bytes64(2n));await atomicFailure(W.NT.NOT_SUPPORTED,()=>create());
            valid();m.writeLoader(list,bytes64(9n));await atomicFailure(W.NT.INVALID_PARAMETER,()=>create());
            attrs([[0x10003n,16n,cid,length],[0x10003n,16n,teb,length+8n]]);await atomicFailure(W.NT.INVALID_PARAMETER,()=>create());
            attrs([[0x60003n,16n,cid,length]]);await atomicFailure(W.NT.NOT_SUPPORTED,()=>create());
            attrs([[0x10003n,16n,at,length]]);await atomicFailure(W.NT.INVALID_PARAMETER,()=>create());
            attrs([[0x10003n,16n,list,length]]);await atomicFailure(W.NT.INVALID_PARAMETER,()=>create());
            attrs([[0x10003n,16n,cid,length],[0x10004n,8n,0xdead0000n,length+8n]]);
            await atomicFailure(W.NT.ACCESS_VIOLATION,()=>create());
            valid();await atomicFailure(W.NT.ACCESS_VIOLATION,()=>create(at,oa,0xdead0000n));
            valid();m.writeLoader(cid,Array(80).fill(0xa5));
            check(await create()===0n,'valid original NtCreateThreadEx consumes anonymous attributes and two output attributes');
            const handle=word(at),worker=s.object(handle,'thread');
            check(word(cid)===p.processId && word(cid+8n)===worker.id && word(teb)===worker.teb && word(length)===16n && word(length+8n)===8n &&
                m.read(cid+16n,16).every(b=>b===0xa5),'CLIENT_ID/TEB attributes and ReturnLength write only checked spans');
            const empty=m.read(worker.teb+0x4000n,40),av=new DataView(empty.buffer);
            check(av.getBigUint64(0,true)===0n && av.getBigUint64(8,true)===worker.teb+0x4008n &&
                av.getBigUint64(16,true)===worker.teb+0x4008n && av.getUint32(28,true)===1,'child activation stack has a valid empty frame-list head');
            const parentBookkeeping=word(0x72004018n);m.writeLoader(worker.teb+0x4018n,bytes64(7n));
            check(word(0x72004018n)===parentBookkeeping,'child activation-context bookkeeping cannot change its parent');
            const query=at+0x400n,returned=query+0x80n,
                q=(type,size=48n,out=query,ret=returned,h=handle)=>call('NtQueryInformationThread',[h,BigInt(type),out,size,ret]);
            m.writeLoader(query,Array(128).fill(0xa5));
            check(await q(0)===0n && new DataView(m.read(query,48).buffer).getUint32(0,true)===259 && word(query+8n)===worker.teb &&
                word(query+16n)===p.processId && word(query+24n)===worker.id && word(query+32n)===1n &&
                new DataView(m.read(query+40n,8).buffer).getInt32(0,true)===8 && m.read(returned,4)[0]===48 &&
                m.read(query+48n,80).every(b=>b===0xa5),'live basic query returns STILL_ACTIVE, real identity/TEB, one guest CPU and bounded output');
            check(await q(9,8n)===0n && word(query)===worker.startAddress,'Win32 start-address query returns actual guest entry');
            check(await q(20,4n)===0n && word(query)%0x100000000n===0n,'live IsTerminated query is false');
            s.finishThread(worker,42n);
            check(await q(0)===0n && m.read(query,4)[0]===42 && await q(20,4n)===0n && m.read(query,4)[0]===1,
                'normal thread completion updates both exit status and termination query');
            worker.access=2;
            check(await q(9,8n)===0xc0000022n && await q(0)===0n,'start-address query enforces Wine query access independently of basic info');
            worker.access=0x1fffff;
            m.writeLoader(query,Array(128).fill(0xa5));
            check(await q(0,3n)===0n && m.read(query,3).join(',')==='42,0,0' && m.read(query+3n,125).every(b=>b===0xa5) &&
                m.read(returned,4)[0]===3,'original Wine partial basic query copies only its requested prefix');
            check(await q(0,0n,0n)===0n && m.read(returned,4)[0]===0 && await q(0,48n,0n)===0n && m.read(returned,4)[0]===48,
                'Wine nullable data and zero-length query report their actual copied-prefix length');
            for(const [args,status] of [[[20,3n],W.NT.INFO_LENGTH],[[20,4n,0n],W.NT.ACCESS_VIOLATION],[[3,48n],W.NT.INVALID_INFO_CLASS],
                [[0,48n,0xdead0000n],W.NT.ACCESS_VIOLATION],[[0,48n,query,query+8n],W.NT.INVALID_PARAMETER]]) {
                m.writeLoader(query,Array(128).fill(0xa5));m.writeLoader(returned,bytes64(0xa5a5a5a5a5a5a5a5n));
                check(await q(...args)===BigInt(status) && m.read(query,128).every(b=>b===0xa5) && word(returned)===0xa5a5a5a5a5a5a5a5n,
                    'invalid thread query preserves data and ReturnLength atomically');
            }
            check(await q(0,48n,query,returned,(1n<<64n)-2n)===0n && word(query+24n)===main.id,'current-thread pseudo-handle resolves main identity');
            check(await call('NtClose',[handle])===0n && await q(0)===BigInt(W.NT.INVALID_HANDLE),'thread query rejects closed handles');
            attrs([[0x10003n,3n,cid,length],[0x10004n,1n,teb,length+8n]]);m.writeLoader(cid,Array(80).fill(0xa5));
            check(await create()===0n && word(length)===3n && word(length+8n)===1n && m.read(cid+3n,29).every(b=>b===0xa5) &&
                m.read(teb+1n,31).every(b=>b===0xa5),'partial output attributes match pinned Wine prefix-copy semantics and preserve neighbors');
            attrs([[0x10003n,0n,0n,length]]);
            check(await create()===0n && word(length)===0n,'zero-capacity attribute needs no data pointer');
            attrs([],0x80);check(await call('NtCreateEvent',[at,0x1f0003n,oa,1n,0n])===0n,'anonymous Win32 OBJ_OPENIF event uses no namespace lookup');
            const code=0x6a000000n,program=[0x65,0x48,0x8b,4,0x25,8,0,0,0,0x65,0x48,0x2b,4,0x25,16,0,0,0,0xc3];
            m.map(code,4096,READ|EXEC,program);
            const largeCreate=(commit,reserve,output=at)=>call('NtCreateThreadEx',[output,0x1fffffn,0n,(1n<<64n)-1n,code,0n,1n,0n,commit,reserve,0n]);
            for(const [commit,reserve] of [[0n,0x100000n],[0x10000n,0x10001n]]) {
                check(await largeCreate(commit,reserve)===0n,'Original NtCreateThreadEx accepts a bounded larger stack request');
                const h=word(at),t=s.object(h,'thread'),expected=commit===0n?0x100000:0x11000;
                check(word(t.teb+8n)-word(t.teb+16n)===BigInt(expected) && t.stackBytes===expected &&
                    word(t.teb+0x1478n)===t.stack && word(t.teb+8n)===t.stack+BigInt(expected) &&
                    new DataView(t.context.core.buffer,t.context.core.byteOffset).getBigUint64(32,true)===t.stack+BigInt(expected)-40n,
                    'Thread TEB and allocation bound reflect actual backed stack');
                const parent=m.saveContext();m.restoreContext(t.context);
                const runner=new W.RegionRunner(m,{returnAddress:0x71000ff0n}),result=await runner.run();
                check(result.returned && result.value===BigInt(expected),'Guest worker reads its own actual GS stack bounds');
                m.restoreContext(parent);
                check(await call('NtResumeThread',[h,0n])===0n,'Large stack thread retains suspended/resume behavior');
                s.finishThread(t,result.value);check(await call('NtClose',[h])===0n,'Larger stack thread handle closes normally');
            }
            for(const [commit,reserve] of [[0x100001n,0n],[0n,0x100001n],[1n<<40n,0n]]) {
                const generation=m.generation,count=s.threads.length;m.writeLoader(at,Array(8).fill(0xa5));
                check(await largeCreate(commit,reserve)===BigInt(W.NT.NOT_SUPPORTED) && word(at)===0xa5a5a5a5a5a5a5a5n &&
                    m.generation===generation && s.threads.length===count,'Oversized stack requests fail atomically before allocation');
            }
            const timeout=at+0x700n;m.writeLoader(timeout,bytes64(0n));
            check(await call('NtAlertThreadByThreadId',[main.id])===0n && await call('NtAlertThreadByThreadId',[main.id])===0n,
                'Original NT thread alerts persist and coalesce');
            check(await call('NtWaitForAlertByThreadId',[0xdead0000n,timeout])===0x101n &&
                await call('NtWaitForAlertByThreadId',[0xdead0000n,timeout])===0x102n,
                'One alert consumes exactly once; opaque wait hint is never dereferenced');
            check(await call('NtAlertThreadByThreadId',[0xdeadbeefn])===0xc000000bn && !main.alerted,
                'Unknown thread IDs cannot deliver alerts');
            const tids=timeout+32n,live=s.threads.find(t=>t!==main && t.state!=='exited');
            m.writeLoader(tids,[...bytes64(main.id),...bytes64(live.id)]);
            check(await call('NtAlertMultipleThreadByThreadId',[tids,2n,0n,0n])===0n && main.alerted && live.alerted,
                'Original bulk alert reads full HANDLE-width thread IDs');
            main.alerted=false;live.alerted=false;m.writeLoader(tids+8n,bytes64(live.id|(1n<<40n)));
            check(await call('NtAlertMultipleThreadByThreadId',[tids,2n,0n,0n])===0xc000000bn && !main.alerted && !live.alerted,
                'Invalid final full-width thread ID cannot partially deliver earlier alerts');
            check(await call('NtAlertMultipleThreadByThreadId',[0xdead0000n,0n,0n,0n])===0n &&
                await call('NtAlertMultipleThreadByThreadId',[tids,257n,0n,0n])===BigInt(W.NT.NOT_SUPPORTED) &&
                await call('NtAlertMultipleThreadByThreadId',[tids,1n,1n,0n])===BigInt(W.NT.NOT_SUPPORTED),
                'Bulk alert zero count and bounded reserved arguments are checked');
            check(await call('NtWaitForAlertByThreadId',[0n,0xdead0000n])===BigInt(W.NT.ACCESS_VIOLATION) && !main.wait,
                'Invalid alert timeout fails before parking');
            const parent=m.saveContext(),actor=s.threads.find(t=>t!==main && t.state!=='exited'),
                waitEntry=p.resolve('ntdll.dll','NtWaitForAlertByThreadId'),alertEntry=p.resolve('ntdll.dll','NtAlertThreadByThreadId'),
                runnerOptions={returnAddress:0x71000ff0n,wineGate:0x71000100n,service:g=>p.service(g)};
            check(await call('NtResumeThread',[actor.handle,0n])===0n,'Alert delivery actor resumes normally');
            s.setupCall(main,waitEntry,[0xdead0000n,0n]);s.current=main;
            const waiter=new W.RegionRunner(m,runnerOptions);let stopped=null;
            for(let i=0;i<16;i++){stopped=await waiter.step(64);if(stopped.reason==='blocked')break;}
            check(stopped.reason==='blocked' && main.state==='waiting' && main.wait.alertThread===main,
                'Original indefinite alert wait parks its real CPU context');main.context=m.saveContext();
            s.current=actor;s.setupCall(actor,alertEntry,[main.id]);
            const delivery=await new W.RegionRunner(m,runnerOptions).run();check(delivery.returned && delivery.value===0n,'Other original NT thread actually delivers alert');
            s.current=main;s.completeWaits();m.restoreContext(main.context);
            const resumed=await new W.RegionRunner(m,runnerOptions).run();
            check(resumed.returned && resumed.value===0x101n && main.state==='ready' && !main.wait && !main.alerted,
                'Alert resumes exact original syscall/gate return once without timeout fabrication');m.restoreContext(parent);
            const nameInfo=timeout+128n,nameText=nameInfo+32n,text='DXMT café',units=Array.from({length:text.length},(_,i)=>text.charCodeAt(i)),
                descriptor=(length=units.length*2,maximum=length,address=nameText)=> {
                    const bytes=new Uint8Array(16),v=new DataView(bytes.buffer);v.setUint16(0,length,true);v.setUint16(2,maximum,true);v.setBigUint64(8,address,true);
                    m.writeLoader(nameInfo,bytes);
                },rename=(address=nameInfo,size=16n)=>call('NtSetInformationThread',[(1n<<64n)-2n,38n,address,size]);
            m.writeLoader(nameText,units.flatMap(c=>[c&255,c>>>8]));descriptor();
            check(await rename()===0n && main.name===text,'Original NT thread description copies exact UTF-16 contents');
            m.writeLoader(nameText,Array(units.length*2).fill(0));check(main.name===text,'Thread description owns copied data');
            for(const [length,maximum,address,status] of [[1,2,nameText,W.NT.INVALID_PARAMETER],[4,2,nameText,W.NT.INVALID_PARAMETER],
                [4098,4098,nameText,W.NT.NOT_SUPPORTED],[2,2,0n,W.NT.ACCESS_VIOLATION],[2,2,0xdead0000n,W.NT.ACCESS_VIOLATION]]) {
                descriptor(length,maximum,address);check(await rename()===BigInt(status) && main.name===text,'Invalid descriptions preserve existing thread name');
            }
            descriptor();check(await rename(nameInfo,15n)===BigInt(W.NT.INFO_LENGTH) && await rename(0xdead0000n)===BigInt(W.NT.ACCESS_VIOLATION),
                'Thread description structure size and address are checked');
            const rights=main.access;main.access=0x40;check(await rename()===0xc0000022n && main.name===text,'Thread description requires set-information rights');main.access=rights;
            descriptor(0,0,0n);check(await rename()===0n && main.name==='','Empty thread description permits NULL string storage');
            s.running=false;s.current=null;p.close();check(m.usage().mappedBytes===0 && s.objects.size===0,'attribute/query harness releases all private backing');
        }
        // NOT was first encountered inside Wine CreateEventW. Compare every
        // width against native flags/results, including memory and AH/REX forms.
        for(const t of vectors.loaderCases.filter(t=>t.op==='not')) {
            const code=[...(t.width===16?[0x66]:t.width===64?[0x48]:[]),t.width===8?0xf6:0xf7,0x13,0x0f,5],f=await fixture(code),regs=Array(16).fill(0n);
            regs[3]=DATA;f.memory.map(DATA,16,READ|WRITE,bytes64(hex(t.a)).concat(Array(8).fill(0xa5)));
            const region=await compile(f.memory,BASE,code);f.memory.setState({rip:BASE,registers:regs,flags:t.initialFlags});
            check(region.run(1)===STATUS.BUDGET && new DataView(f.memory.read(DATA,8).buffer).getBigUint64(0,true)===
                ((hex(t.a)&~((1n<<BigInt(t.width))-1n))|(hex(t.value)&((1n<<BigInt(t.width))-1n))) && f.memory.state().flags===t.initialFlags,
                'native NOT memory result and unchanged flags at every width');
            f.memory.protect(DATA,READ);const checked=await compile(f.memory,BASE,code);f.memory.setState({rip:BASE,registers:regs,flags:t.initialFlags});
            const before=f.memory.read(DATA,16);
            check(checked.run(1)===STATUS.MEMORY_FAULT && f.memory.state().retired===0 && f.memory.state().rip===BASE &&
                f.memory.state().flags===t.initialFlags && f.memory.read(DATA,16).every((b,i)=>b===before[i]),'NOT read-modify-write faults before mutation');
            if(t.width===8)for(const [prefix,rm,index,shift] of [[[],4,0,8],[[0x41],1,9,0]]) {
                const g=await fixture([...prefix,0xf6,0xd0+rm,0x0f,5]),r=Array(16).fill(0n),mask=255n<<BigInt(shift);
                r[index]=(0x1122334455667788n&~mask)|((hex(t.a)&255n)<<BigInt(shift));g.memory.setState({rip:BASE,registers:r,flags:t.initialFlags});
                check(g.region.run(1)===STATUS.BUDGET && g.memory.state().registers[index]===((r[index]&~mask)|((hex(t.value)&255n)<<BigInt(shift))) &&
                    g.memory.state().flags===t.initialFlags,'NOT AH and REX byte preserve surrounding register bits and all flags');
            }
        }
        const locked=await fixture([0xf0,0xf7,0x13,0x0f,5]),regs=Array(16).fill(0n);regs[3]=DATA;
        locked.memory.map(DATA,4,READ|WRITE,[0x55,0x55,0x55,0x55]);locked.memory.setState({rip:BASE,registers:regs,flags:0xa93});
        const lr=await compile(locked.memory,BASE,[0xf0,0xf7,0x13,0x0f,5]);
        check(lr.run(1)===STATUS.BUDGET && locked.memory.read(DATA,4).every(b=>b===0xaa) && locked.memory.state().flags===0xa93,
            'LOCK NOT memory has exact single-executor semantics');
        const illegal=await fixture([0xf0,0xf7,0xd0]);check(illegal.region.run(1)===STATUS.UNSUPPORTED && illegal.memory.state().retired===0,
            'LOCK NOT register is rejected before execution');
        report.windowsWin32Threads={passed:true,originalWineCode:true,executions,executionLimits,anonymousObjects:true,clientIdAndTebOutputs:true,
            threadQueries:true,privateEmptyActivationStacks:true,maximumBackedThreadStack:0x100000,
            guardPageStackGrowth:false,addressWaitAlerts:true,threadDescriptions:true,cooperativeOnly:true,fullWineLoader:false,wineUserThreadStart:false,
            nativeParallelism:false,graphicsIntegrated:false,gtaVTested:false};
    });
    await suite('original Wine startup CPU operations against native x64', async () => {
        const cache=new Map();
        check(vectors.atomicPairCaseCount===2048 && vectors.atomicPairCases.length===2048,'complete independent atomic pair reference');
        for(const t of vectors.atomicPairCases)for(const form of ['r9','segmented','rip']) {
            const size=t.width/8,prefix=[...(t.locked?[0xf0]:[]),...(form==='segmented'?[0x65]:[]),...(t.width===128?[form==='rip'?0x48:0x49]:form==='rip'?[]:[0x41])];
            const code=[...prefix,0x0f,0xc7,form==='rip'?0x0d:0x09],address=form==='rip'?BASE+8192n:DATA;
            if(form==='rip')code.push(...Array.from(W.wordBytes(8192n-BigInt(code.length+4))).slice(0,4));
            const key='pair:'+code.join(',');
            if(!cache.has(key)) {
                const memory=new GuestMemory(),program=[...code,0x0f,5];memory.map(BASE,4096,READ|EXEC,program);memory.map(address,16,READ|WRITE);
                cache.set(key,{memory,region:await compile(memory,BASE,program)});
            }
            const f=cache.get(key),r=Array.from({length:16},(_,i)=>0xaabbccdd00000000n+BigInt(i));
            r[0]=hex(t.a);r[2]=hex(t.d);r[3]=hex(t.b);r[1]=hex(t.c);r[9]=form==='segmented'?32n:address;
            const initialLow=t.width===128?hex(t.low):(hex(t.low)&0xffffffffn)|((hex(t.high)&0xffffffffn)<<32n),
                initialHigh=t.width===128?hex(t.high):0x123456789abcdef0n,xmm=Uint8Array.from({length:256},(_,i)=>(i*17+3)&255);
            f.memory.writeLoader(address,[...bytes64(initialLow),...bytes64(initialHigh)]);
            f.memory.setState({rip:BASE,registers:r,flags:t.initialFlags,gsBase:form==='segmented'?address-32n:0n,xmm,mxcsr:0x1fa0});
            check(f.region.run(1)===STATUS.BUDGET,'native atomic pair executes '+t.width+'/'+form);
            const s=f.memory.state(),result=new DataView(f.memory.read(address,16).buffer);
            check(s.registers[0]===hex(t.resultA) && s.registers[2]===hex(t.resultD) &&
                s.registers.every((v,i)=>i===0||i===2||v===r[i]),'native atomic pair full register result');
            check(result.getBigUint64(0,true)===hex(t.memoryLow) && result.getBigUint64(8,true)===hex(t.memoryHigh),'native atomic pair memory result and untouched neighboring qword');
            check(s.flags===t.flags && s.rip===BASE+BigInt(code.length) && s.retired===1 && s.mxcsr===0x1fa0 &&
                s.xmm.every((v,i)=>v===xmm[i]),'atomic pair exact flags, SIMD preservation and retirement');
            check(f.memory.read(address,size).length===size,'atomic pair native width');
        }
        for(const size of [8,16])for(const equal of [false,true])for(const split of [1,4,7]) {
            const code=[0xf0,...(size===16?[0x48]:[]),0x0f,0xc7,0x0e,0x0f,5],memory=new GuestMemory(),r=Array(16).fill(0x1234567800000000n);
            memory.map(BASE,4096,READ|EXEC,code);memory.map(DATA,split,READ|WRITE,Array(split).fill(0));
            memory.map(DATA+BigInt(split),size-split,READ|WRITE,Array(size-split).fill(0));
            r[6]=DATA;r[0]=equal?0n:1n;r[2]=0n;r[3]=0xabcdef0123456789n;r[1]=0x9988776655443322n;
            memory.setState({rip:BASE,registers:r,flags:0xad7});let region=await compile(memory,BASE,code);
            check(region.run(0)===STATUS.BUDGET && memory.state().rip===BASE && memory.read(DATA,size).every(b=>b===0),'zero budget atomic pair is inert');
            check(region.run(1)===STATUS.BUDGET && !!(memory.state().flags&0x40)===equal,'split atomic pair compare result');
            memory.protect(DATA+BigInt(split),READ);memory.writeLoader(DATA,Array(split).fill(0));
            memory.writeLoader(DATA+BigInt(split),Array(size-split).fill(0));memory.setState({rip:BASE,registers:r,flags:0xad7});
            region=await compile(memory,BASE,code);
            check(region.run(1)===STATUS.MEMORY_FAULT && memory.state().faultAddress===DATA+BigInt(split) &&
                memory.state().faultAccess===(READ|WRITE) && memory.state().retired===0 && memory.state().rip===BASE &&
                memory.state().flags===0xad7 && memory.state().registers.every((v,i)=>v===r[i]) && memory.read(DATA,size).every(b=>b===0),
                'atomic pair read-only second mapping faults before any memory/register effects on either comparison outcome');
        }
        for(const size of [8,16])for(const rights of [0,WRITE]) {
            const code=[0xf0,...(size===16?[0x48]:[]),0x0f,0xc7,0x0e],memory=new GuestMemory(),r=Array(16).fill(0n);r[6]=DATA;
            memory.map(BASE,4096,READ|EXEC,code);memory.map(DATA,size,rights);memory.setState({rip:BASE,registers:r,flags:0xad7});
            const region=await compile(memory,BASE,code);check(region.run(1)===STATUS.MEMORY_FAULT && memory.state().retired===0 &&
                memory.state().flags===0xad7 && memory.state().registers.every((v,i)=>v===r[i]),'atomic pair requires both read and write permissions');
        }
        for(let offset=1;offset<16;offset++) {
            const code=[0xf0,0x48,0x0f,0xc7,0x0e],f=await fixture(code),r=Array(16).fill(0n);r[6]=DATA+BigInt(offset);
            f.memory.map(DATA,32,READ|WRITE);f.memory.setState({rip:BASE,registers:r,flags:0xad7});const region=await compile(f.memory,BASE,code);
            check(region.run(1)===STATUS.ALIGNMENT_FAULT && f.memory.state().faultAddress===r[6] && f.memory.state().retired===0 &&
                f.memory.state().flags===0xad7 && f.memory.state().registers.every((v,i)=>v===r[i]) && f.memory.read(DATA,32).every(b=>b===0),
                'unaligned CMPXCHG16B stops before side effects');
        }
        for(const code of [[0xf0,0x48,0x0f,0xc7,0xc9],[0x0f,0xc7,0x01],[0x0f,0xc7,0x11],[0xf3,0x0f,0xc7,0x09]]) {
            const f=await fixture(code);check(f.region.run(1)===STATUS.UNSUPPORTED && f.memory.state().retired===0,'invalid atomic pair forms stop before execution');
        }
        for(const equal of [false,true]) {
            const code=[0xf0,0x48,0x0f,0xc7,0x0e,...Array(27).fill(0x90)],memory=new GuestMemory(),r=Array(16).fill(0n);
            memory.map(BASE,4096,READ|WRITE|EXEC,code);r[6]=BASE+16n;r[0]=equal?0x9090909090909090n:0n;r[2]=0x9090909090909090n;
            r[3]=0xabcdef0123456789n;r[1]=0x123456789abcdef0n;memory.setState({rip:BASE,registers:r,flags:0xad7});
            const region=await compile(memory,BASE,code);check(region.run(1)===STATUS.INVALIDATED && memory.state().retired===1 &&
                memory.state().rip===BASE+5n && !!(memory.state().flags&0x40)===equal,'atomic pair self-modification invalidates after exact retirement');
        }
        for(const t of vectors.startupCases) {
            const key=t.op+t.width,w=t.width,prefix=w===64?[0x48]:w===16?[0x66]:[];let instruction;
            if(t.op==='adc' || t.op==='sbb')instruction=[...prefix,(t.op==='adc'?0x10:0x18)+(w===8?0:1),0xca];
            else if(t.op==='rol' || t.op==='ror')instruction=[...prefix,w===8?0xd2:0xd3,t.op==='rol'?0xc2:0xca];
            else if(t.op==='neg')instruction=[...prefix,w===8?0xf6:0xf7,0xda];
            else if(t.op==='xchg')instruction=[...prefix,w===8?0x86:0x87,0xca];
            else if(t.op==='cmpxchg')instruction=[...prefix,0x0f,w===8?0xb0:0xb1,0xca];
            else if(t.op==='bswap')instruction=[...prefix,0x0f,0xca];
            else if(t.op==='signextend')instruction=[...prefix,0x98];
            else instruction=[0xf3,...prefix,0x0f,t.op==='tzcnt'?0xbc:0xbd,0xd1];
            if(!cache.has(key))cache.set(key,await fixture([...instruction,0x0f,5]));
            const f=cache.get(key),r=Array(16).fill(0x1122334455667788n);
            r[0]=t.op==='signextend'?hex(t.a):hex(t.acc);r[1]=hex(t.b);r[2]=hex(t.a);
            f.memory.setState({rip:BASE,registers:r,flags:t.initialFlags});check(f.region.run(1)===STATUS.BUDGET,'startup instruction executes '+key);
            const s=f.memory.state();
            check(s.registers[2]===hex(t.value) && s.registers[1]===hex(t.other) && s.registers[0]===hex(t.accumulator),'native startup register values '+key);
            check((s.flags&t.flagMask)===(t.flags&t.flagMask),'native startup flags '+key);
            check(s.retired===1 && s.rip===BASE+BigInt(instruction.length) && s.registers.slice(3).every((v,i)=>v===r[i+3]),'exact startup state '+key);
        }
        const vectorBytes=s=>Uint8Array.from(s.match(/../g),v=>parseInt(v,16));
        for(const t of vectors.wideCases) {
            const field=({'mul':4,'imul-wide':5,'div-wide':6,'idiv-wide':7})[t.op],key='wide'+t.op;
            if(!cache.has(key))cache.set(key,await fixture([0x48,0xf7,0xc1+field*8,0x0f,5]));
            const f=cache.get(key),r=Array(16).fill(0x1122334455667788n);r[0]=hex(t.a);r[1]=hex(t.b);r[2]=hex(t.high);
            f.memory.setState({rip:BASE,registers:r,flags:t.initialFlags});check(f.region.run(1)===STATUS.BUDGET,'native 128-bit multiply/divide execution');
            const s=f.memory.state();check(s.registers[0]===hex(t.lowResult) && s.registers[2]===hex(t.highResult) &&
                s.registers[1]===r[1] && s.registers.slice(3).every((v,i)=>v===r[i+3]),'native full-width product/quotient/remainder '+t.op);
            check((s.flags&t.flagMask)===(t.flags&t.flagMask),'native full-width multiply flags');
        }
        for(const [signed,a,b,high] of [[false,1n,0n,0n],[false,1n,3n,3n],[true,1n,0n,0n],
            [true,1n<<63n,(1n<<64n)-1n,(1n<<64n)-1n],[true,0n,1n,1n]]) {
            const f=await fixture([0x48,0xf7,signed?0xf9:0xf1,0x0f,5]),r=Array(16).fill(0n);r[0]=a;r[1]=b;r[2]=high;
            f.memory.setState({rip:BASE,registers:r,flags:0xad7});check(f.region.run(1)===STATUS.DIVIDE_ERROR && f.memory.state().retired===0 &&
                f.memory.state().rip===BASE && f.memory.state().flags===0xad7 && f.memory.state().registers.every((v,i)=>v===r[i]),'full-width divide errors leave exact input state');
        }
        for(const t of vectors.startupSIMDCases) {
            let code;
            if(t.op==='movd-from')code=[0x66,0x0f,0x6e,0xc0];
            else if(t.op==='movq-from')code=[0x66,0x48,0x0f,0x6e,0xc0];
            else if(t.op==='movd-to')code=[0x66,0x0f,0x7e,0xc8];
            else if(t.op==='movq-to')code=[0x66,0x48,0x0f,0x7e,0xc8];
            else if(t.op==='movq-xmm')code=[0xf3,0x0f,0x7e,0xc1];
            else if(t.op==='shufps')code=[0x0f,0xc6,0xc1,t.imm];
            else if(t.op==='shufpd')code=[0x66,0x0f,0xc6,0xc1,t.imm];
            else code=[...(t.op==='movmskpd'?[0x66]:[]),0x0f,0x50,0xc1];
            const key=code.join(',');if(!cache.has(key))cache.set(key,await fixture([...code,0x0f,5]));
            const f=cache.get(key),r=Array(16).fill(0x1122334455667788n),x=new Uint8Array(256).fill(0xa5);r[0]=hex(t.scalar);
            x.set(vectorBytes(t.a));x.set(vectorBytes(t.b),16);f.memory.setState({rip:BASE,registers:r,xmm:x,flags:0xad7});
            check(f.region.run(1)===STATUS.BUDGET,'native scalar/vector instruction executes');const s=f.memory.state();
            check(s.registers[0]===hex(t.result) && s.registers.slice(1).every((v,i)=>v===r[i+1]) && s.flags===0xad7,'native scalar/vector result and preserved flags');
            check(s.xmm.slice(0,16).every((v,i)=>v===vectorBytes(t.value)[i]) && s.xmm.slice(16).every((v,i)=>v===x[i+16]),'native scalar/vector lanes and zeroed upper qword');
            if(t.op==='movq-xmm') {
                const g=await fixture([0x66,0x0f,0xd6,0xc8,0x0f,5]);g.memory.setState({rip:BASE,registers:r,xmm:x,flags:0xad7});
                check(g.region.run(1)===STATUS.BUDGET && g.memory.state().xmm.slice(0,16).every((v,i)=>v===vectorBytes(t.value)[i]),'MOVQ store-register encoding clears high qword');
            }
        }
        for(const width of [8,16,32,64])for(const direction of [0,0x400]) {
            const code=[...(width===64?[0x48]:width===16?[0x66]:[]),width===8?0xa4:0xa5,0x0f,5],f=await fixture(code),r=Array(16).fill(0n);
            f.memory.map(DATA,32,READ|WRITE,Array.from({length:32},(_,i)=>i+1));r[6]=DATA;r[7]=DATA+16n;r[1]=7n;
            const c=await compile(f.memory,BASE,code);f.memory.setState({rip:BASE,registers:r,flags:0x203|direction});
            check(c.run(1)===STATUS.BUDGET && f.memory.read(DATA+16n,width/8).every((v,i)=>v===i+1),'MOVS copies exact element');
            const delta=BigInt(direction?-width/8:width/8),s=f.memory.state();check(s.registers[6]===r[6]+delta && s.registers[7]===r[7]+delta &&
                s.registers[1]===7n && s.flags===(0x203|direction),'MOVS direction and unchanged count/flags');
            f.memory.protect(DATA,READ);const fault=await compile(f.memory,BASE,code);f.memory.setState({rip:BASE,registers:r,flags:0x203|direction});
            check(fault.run(1)===STATUS.MEMORY_FAULT && f.memory.state().retired===0 && f.memory.state().registers.every((v,i)=>v===r[i]),'MOVS write fault preserves pointers');
        }
        for(const width of [8,16,32,64])for(const op of ['adc','sbb','neg','rol','ror','shift','xchg','cmpxchg']) {
            const prefix=width===64?[0x48]:width===16?[0x66]:[],instruction=op==='adc'?[width===8?0x10:0x11,0x0b]:
                op==='sbb'?[width===8?0x18:0x19,0x0b]:op==='neg'?[width===8?0xf6:0xf7,0x1b]:
                op==='xchg'?[width===8?0x86:0x87,0x0b]:op==='cmpxchg'?[0x0f,width===8?0xb0:0xb1,0x0b]:
                [width===8?0xc0:0xc1,op==='rol'?3:op==='ror'?0x0b:0x23,1],
                f=await fixture([...prefix,...instruction,0x0f,5]),r=Array(16).fill(0x1122334455667788n),bytes=bytes64(0xdeadbeefcafebaben);
            f.memory.map(DATA,8,READ,bytes);r[3]=DATA;r[1]=3n;r[0]=0n;
            const region=await compile(f.memory,BASE,[...prefix,...instruction,0x0f,5]);
            f.memory.setState({rip:BASE,registers:r,flags:0xad7});
            check(region.run(1)===STATUS.MEMORY_FAULT && f.memory.state().retired===0 && f.memory.state().rip===BASE &&
                f.memory.state().flags===0xad7 && f.memory.state().registers.every((v,i)=>v===r[i]) &&
                f.memory.read(DATA,8).every((v,i)=>v===bytes[i]),'read-only RMW fault preserves entire state '+op+width);
        }
        check(vectors.highSignCaseCount===384 && vectors.highSignCases.length===384,'All independent native CWD/CDQ/CQO cases are present');
        for(const t of vectors.highSignCases) {
            const key='high-sign'+t.width,instruction=[...(t.width===64?[0x48]:t.width===16?[0x66]:[]),0x99];
            if(!cache.has(key))cache.set(key,await fixture([...instruction,0x0f,5]));
            const f=cache.get(key),r=Array(16).fill(0x1122334455667788n),xmm=Uint8Array.from({length:256},(_,i)=>(i*17+5)&255);
            r[0]=hex(t.a);r[2]=hex(t.high);f.memory.setState({rip:BASE,registers:r,flags:t.initialFlags,mxcsr:0x1fa0,xmm});
            check(f.region.run(0)===STATUS.BUDGET && f.memory.state().registers.every((v,i)=>v===r[i]),'Zero-budget high sign extension is inert');
            check(f.region.run(1)===STATUS.BUDGET,'CWD/CDQ/CQO retires once');const s=f.memory.state();
            check(s.registers[0]===hex(t.lowResult) && s.registers[2]===hex(t.highResult) &&
                s.registers.every((v,i)=>i===0 || i===2 || v===r[i]),'Native implicit register values and partial-register preservation');
            check(s.flags===t.flags && s.mxcsr===0x1fa0 && s.xmm.every((v,i)=>v===xmm[i]) &&
                s.retired===1 && s.rip===BASE+BigInt(instruction.length),'High sign extension preserves flags and SIMD with exact retirement');
        }
        const illegalHighSign=await fixture([0xf0,0x48,0x99]);
        check(illegalHighSign.region.run(1)===STATUS.UNSUPPORTED && illegalHighSign.memory.state().retired===0,'LOCK CQO rejects before execution');
        const scalar=await SFTests.run(processResource);
        check(scalar.passed && scalar.nativeCases===14336 && scalar.nativeWordShuffleCases===512 && scalar.nativeByteMaskCases===1024 &&
            scalar.nativePackedPromotionCases===512 && scalar.packedPromotionExecutions===1536 &&
            scalar.nativePackedViewportCases===1536 && scalar.packedViewportExecuted>0 &&
            scalar.packedViewportExecuted+scalar.packedViewportRejected===1536*3 &&
            scalar.nativePartialMoveCases===640&&scalar.nativePackedUnpackCases===256,
            'Scalar floating-point, word shuffles and byte masks match independent native x64 references');
        report.startupCPU={passed:true,nativeCases:vectors.startupCaseCount,nativeSIMDCases:vectors.startupSIMDCaseCount,
            nativeAtomicPairCases:vectors.atomicPairCaseCount,nativeHighSignCases:vectors.highSignCaseCount,atomicUnsharedSingleExecutor:true,scalar};
    });
    await suite('large sorted mapping table and exact permissions', async () => {
        const f=await fixture([0x48,0x8b,0x13,0x0f,5]),x=new Uint8Array(256).fill(0xa5);f.memory.setState({rip:BASE,xmm:x});
        const ranges=Array.from({length:1535},(_,i)=>({address:DATA+BigInt(i*4096),size:8,permissions:READ|(i%2?WRITE:0),bytes:bytes64(BigInt(i))})).reverse();
        f.memory.mapMany(ranges);check(f.memory.mappings.length===1536 && f.memory.state().xmm.every((b,i)=>b===x[i]),'1536 mappings do not overlap vector state');
        const region=await compile(f.memory,BASE,[0x48,0x8b,0x13,0x0f,5]),r=Array(16).fill(0n);
        for(let i=0;i<1535;i++) {
            r[3]=DATA+BigInt(i*4096);f.memory.setState({rip:BASE,registers:r});check(region.run(1)===STATUS.BUDGET && f.memory.state().registers[2]===BigInt(i),
                'Wasm binary lookup preserves full 64-bit guest address');
            check(f.memory.pointer(r[3],WRITE)>=0 === !!(i%2),'JS binary lookup enforces permissions');
        }
        const before=f.memory.usage(),generation=f.memory.generation;
        let rejected=false;try{f.memory.map(DATA+0x1000000n,8,READ);}catch(_){rejected=true;}
        check(rejected && f.memory.generation===generation && JSON.stringify(before)===JSON.stringify(f.memory.usage()),'mapping cap fails atomically');
        r[3]=DATA+8n;f.memory.setState({rip:BASE,registers:r});check(region.run(1)===STATUS.MEMORY_FAULT && f.memory.state().faultAddress===r[3],'binary lookup rejects gaps');
        report.largeMappings={passed:true,mappingLimit:1536,binaryLookup:true};
    });
    await suite('checked startup identity registry and NLS services', async () => {
        const m=new GuestMemory(),a=DATA;m.map(a,4096,READ|WRITE);const s=new W.NTStartupServices(m),word=p=>new DataView(m.read(p,8).buffer).getBigUint64(0,true);
        check(s.operate(0x36,[1000n,a,256n,a+512n])===0 && m.read(a,s.version.length).every((v,i)=>v===s.version[i]) && word(a+512n)===BigInt(s.version.length),'Wine version reports actual configured backend identity');
        check(s.operate(0x36,[1000n,a,4n,a+512n])===W.NT.INFO_LENGTH && m.read(a,4)[3]===0,'Wine identity short-buffer NUL termination');
        check(s.operate(0x36,[0n,a,64n,a+512n])===0 && new DataView(m.read(a,64).buffer).getUint32(8,true)===4096 && m.read(a+56n,1)[0]===1,'system query describes virtual page size and one executor');
        check(s.operate(0x19,[(1n<<64n)-1n,26n,a,8n,a+512n])===0 && word(a)===0n,'pure x64 process has no WOW64 environment');
        const token=BigInt.asUintN(64,-6n);check(s.operate(0x21,[token,1n,a,32n,a+512n])===0 && word(a)===a+16n && m.read(a+16n,2).join(',')==='1,2','virtual-user token has a genuine guest SID structure');
        const name=(p,text)=>{m.writeLoader(p,[...bytes64(BigInt(text.length*2)).slice(0,2),...bytes64(BigInt(text.length*2)).slice(0,2),0,0,0,0,...bytes64(p+16n)]);
            m.writeLoader(p+16n,Array.from(text,c=>[c.charCodeAt(0)&255,c.charCodeAt(0)>>8]).flat());};
        name(a+1024n,'\\Registry\\User\\S-1-5-21-1001');const oa=a+2048n;
        m.writeLoader(oa,[...bytes64(48n),...bytes64(0n),...bytes64(a+1024n),...bytes64(0x40n),...bytes64(0n),...bytes64(0n)]);
        const create=()=>s.operate(0x1d,[a,0xf003fn,oa,0n,0n,0x7f00000000n,a+512n]);
        check(create()===0 && word(a+512n)===1n,'registry creation truncates ULONG options and publishes new disposition');const handle=word(a);
        check(s.operate(0x12,[a+8n,0xf003fn,oa])===0 && word(a+8n)!==handle,'open returns an independently owned key handle');
        check(create()===0 && word(a+512n)===2n && s.keys.size===4,'reopen preserves one key object');
        check(s.operate(15,[handle])===0 && s.operate(15,[handle])===W.NT.INVALID_HANDLE,'registry handles close exactly once');
        const before=m.read(a,64),count=s.handles.size;check(s.operate(0x1d,[a,0xf003fn,oa,0n,0n,0n,a+4n])===W.NT.INVALID_PARAMETER &&
            count===s.handles.size && m.read(a,64).every((v,i)=>v===before[i]),'overlapping registry outputs fail before any mutation');
        s.nlsSections.push({type:11,id:20127,address:a+3000n,length:32});
        check(s.operate(0x9b,[11n,20127n,0n,a,a+8n])===0 && word(a)===a+3000n && word(a+8n)===32n,'NLS returns registered guest addresses and lengths');
        check(s.operate(0x9b,[11n,999n,0n,a,a+8n])===0xc0000034 && s.operate(0x36,[999n,a,256n,0n])===W.NT.INVALID_INFO_CLASS,'unknown NLS and system classes remain failures');
        report.windowsStartup={passed:true,processLocalRegistry:true,virtualUser:true,nativeHostAccounts:false};
    });
    await suite('original CRT delayed-import metadata remains bounded and unmodified',async()=>{
        const bytes=await processResource('ucrtbase.dll'),image=new W.PortableImage(bytes),d=image.delayImports();
        check(d.length===2 && d.every(r=>r.count>0),'original CRT delayed imports parsed without resolving or rewriting thunks');
        const gdi=new W.PortableImage(await processResource('gdi32.dll'));
        check(gdi.delayImports().some(r=>r.library==='winspool.drv' && r.count>0),
            'original GDI delay import accepts valid winspool.drv without rewriting the thunk');
        for(const name of ['../bad.dll','bad/path.drv','bad\\path.dll','.dll','bad.dll\0']) {
            let rejected=false;try{W.moduleName(name);}catch(_){rejected=true;}check(rejected,'module names remain path-free and bounded');
        }
        const original=bytes.slice(),directory=image.directories[13],at=image.raw(directory.rva,32);
        const zeroSection=image.sections.find(s=>(s.permissions&WRITE)&&s.size-s.rawSize>=8);
        check(!!zeroSection,'Original CRT contains writable zero-initialized virtual data');
        const zeroSlot=zeroSection.rva+zeroSection.rawSize,virtualCopy=bytes.slice();
        new DataView(virtualCopy.buffer).setUint32(at+8,zeroSlot,true);
        const virtualImage=new W.PortableImage(virtualCopy),virtualDelays=virtualImage.delayImports(),virtualMemory=new E.GuestMemory(512);
        virtualImage.map(virtualMemory);
        check(virtualDelays[0].moduleSlot===zeroSlot&&virtualMemory.read(virtualImage.base+BigInt(zeroSlot),8,READ|WRITE).every(x=>x===0),
            'Delayed HMODULE accepts actual writable zero-initialized storage without fabricating file bytes');
        const badVirtual=virtualCopy.slice();new DataView(badVirtual.buffer).setUint32(at+8,zeroSection.rva+zeroSection.size-7,true);
        let badVirtualRejected=false;try{new W.PortableImage(badVirtual).delayImports();}catch(_){badVirtualRejected=true;}
        check(badVirtualRejected,'Delayed HMODULE cannot cross its owned virtual section boundary');
        for(const [offset,value] of [[0,0],[4,0xffffffff],[8,0xffffffff],[12,0xffffffff],[16,0xffffffff],[20,0xffffffff],[24,0xffffffff]]) {
            const copy=bytes.slice();new DataView(copy.buffer).setUint32(at+offset,value,true);let rejected=false;
            try{new W.PortableImage(copy).delayImports();}catch(_){rejected=true;}
            check(rejected,'malformed delay descriptor cannot publish any binding');
        }
        for(const entry of d) {
            const copy=bytes.slice(),v=new DataView(copy.buffer);v.setBigUint64(image.raw(entry.lookup,8),0x8000000100000001n,true);
            let rejected=false;try{new W.PortableImage(copy).delayImports();}catch(_){rejected=true;}
            check(rejected,'delayed ordinal cannot contain reserved high bits');
        }
        check(bytes.every((v,i)=>v===original[i]),'delay inspection preserves original CRT bytes');
        report.delayImportMetadata={passed:true,originalCRT:true,resolved:false};
    });
    await suite('Metal transfer preflight and atomic copied-data replies',async()=>{
        const f=await fixture([0x0f,5]),m=f.memory,r=Array(16).fill(0n);m.map(DATA,4096,READ|WRITE);
        r[0]=0x7fff0010n;r[10]=M.TOKEN;r[2]=4n;r[8]=DATA;
        let calls=0;
        const transport=request=>{
            calls++;check(request.input.length===1 && request.input[0].bytes.length===8 && request.output.length===1 &&
                request.output[0].address===DATA.toString(16).padStart(16,'0') && request.output[0].size===8,'copy-device ABI declares exactly one opaque output');
            return {version:1,id:request.id,handled:true,result:'0000000000000000',output:[{address:request.output[0].address,bytes:bytes64(0x10002n)}]};
        };
        const service=new M.MetalServices(m,transport);m.protect(DATA,READ);
        m.setState({rip:BASE,registers:r});(await compile(m,BASE,[0x0f,5])).run(1);
        let rejected=false;try{await service.call();}catch(_){rejected=true;}
        check(rejected && calls===0 && m.state().rip===BASE && m.state().registers[0]===r[0],'read-only Metal output rejects before provider work');
        m.protect(DATA,READ|WRITE);m.setState({rip:BASE,registers:r});(await compile(m,BASE,[0x0f,5])).run(1);await service.call();
        check(calls===1 && m.state().rip===BASE+2n && new DataView(m.read(DATA,8).buffer).getBigUint64(0,true)===0x10002n,'copied opaque handle and SYSCALL publish together');
        m.writeLoader(DATA,[...bytes64(DATA+128n),...bytes64(32n),...bytes64(0n)]);m.writeLoader(DATA+128n,Array(32).fill(0xa5));
        const shader=service.plan(114,DATA);check(shader.input.length===2 && shader.input[1].size===32 &&
            shader.output[0].address===DATA+16n,'shader bytes are a declared snapshot, not a native address');
        m.writeLoader(DATA+8n,bytes64(65536n));rejected=false;try{service.plan(114,DATA);}catch(_){rejected=true;}
        check(rejected,'shader transfer rejects aggregate budget overflow');
        m.writeLoader(DATA+8n,bytes64(DATA+128n));m.writeLoader(DATA+128n,[105,110,100,101,112,101,110,100,101,110,116,65,100,100,0]);
        check(service.plan(26,DATA).input[1].size===15,'function name snapshot includes exact bounded NUL terminator');
        m.writeLoader(DATA+128n,Array(1024).fill(65));rejected=false;try{service.plan(26,DATA);}catch(_){rejected=true;}
        check(rejected,'unterminated function name rejects before native lookup');
        rejected=false;try{service.plan(999,DATA);}catch(_){rejected=true;}check(rejected,'unsupported graphics operation never returns synthetic success');
        const listenerMemory=new GuestMemory(),point=0x69000000n,thread={state:'ready',wait:null},other={state:'ready',wait:null},
            scheduler={running:true,current:thread},listeners=new M.MetalServices(listenerMemory,()=>{throw Error('Listener lifecycle must not block native transport');},{scheduler:()=>scheduler});
        listenerMemory.map(BASE,4096,READ|EXEC,[0x0f,5,0xc3]);listenerMemory.map(point,4096,READ|WRITE);
        const invoke=async(op,value=0n,address=point)=> {
            listenerMemory.writeLoader(point,bytes64(value));const regs=Array(16).fill(0n);regs[0]=0x7fff0010n;regs[10]=M.TOKEN;regs[2]=BigInt(op);regs[8]=address;
            listenerMemory.setState({rip:BASE,registers:regs,flags:0xad7});const region=await compile(listenerMemory,BASE,[0x0f,5,0xc3]);
            check(region.run(1)===STATUS.HOST_CALL,'Listener service begins at a real unexecuted syscall');return listeners.call();
        },handle=()=>new DataView(listenerMemory.read(point,8).buffer).getBigUint64(0,true);
        check((await invoke(108)).registers[0]===0n && handle()!==0n,'Listener creation returns owned opaque handle');const first=handle();
        const parked=await invoke(109,first);
        check(parked.schedulerAction==='blocked' && thread.state==='waiting' && thread.wait.metalListener===first &&
            listenerMemory.state().rip===BASE+2n && !listenerMemory.hostPending,'Listener parks after its completed Unix call without locking guest memory');
        scheduler.current=other;
        check((await invoke(109,first)).registers[0]===0n && other.state==='ready' && thread.state==='waiting','Repeat listener start follows original one-time ownership');
        check((await invoke(110,first)).registers[0]===0n && thread.state==='ready' && thread.wait===null && !listeners.listeners.size,
            'Listener destruction wakes only its owner and releases lifecycle state');
        check((await invoke(110,first)).registers[0]===BigInt(W.NT.INVALID_HANDLE),'Destroyed listener handles remain invalid');
        for(const op of [109,110])check((await invoke(op)).registers[0]===0n,'Nullable original listener lifecycle call');
        listenerMemory.protect(point,READ);const count=listeners.listeners.size;
        check((await invoke(108,0n)).registers[0]===BigInt(W.NT.ACCESS_VIOLATION) && listeners.listeners.size===count,
            'Read-only listener output fails before publishing a lifecycle object');listenerMemory.protect(point,READ|WRITE);
        for(let i=0;i<16;i++)check((await invoke(108)).registers[0]===0n,'Bounded listener capacity');
        check((await invoke(108)).registers[0]===BigInt(W.NT.NO_MEMORY) && handle()===0n && listeners.listeners.size===16,'Exhausted listeners publish NULL and preserve existing owners');
        listeners.close();check(listeners.closed && !listeners.listeners.size,'Process cleanup releases all listener records');
        const largeMemory=new GuestMemory(),params=0x63000000n,payload=params+4096n,bulkSize=131072;
        largeMemory.map(BASE,4096,READ|EXEC,[0x0f,5]);largeMemory.map(params,4096,READ|WRITE);
        largeMemory.map(payload,bulkSize,READ,Uint8Array.from({length:bulkSize},(_,i)=>(i*29+7)&255));
        largeMemory.writeLoader(params,[...bytes64(payload),...bytes64(BigInt(bulkSize)),...bytes64(0n)]);
        const largeRegisters=Array(16).fill(0n);largeRegisters[0]=0x7fff0010n;largeRegisters[10]=M.TOKEN;largeRegisters[2]=114n;largeRegisters[8]=params;
        const largeRegion=await compile(largeMemory,BASE,[0x0f,5]);let largeCalls=0;
        const largeTransport=request=> {
            largeCalls++;check(request.input.length===2 && request.input[1].bytes.length===bulkSize &&
                request.input[1].bytes.every((v,i)=>v===((i*29+7)&255)),'Large copied-data request preserves every shader byte');
            return {version:1,id:request.id,handled:true,result:'0000000000000000',output:[{address:request.output[0].address,bytes:bytes64(0x10002n)}]};
        };
        largeMemory.setState({rip:BASE,registers:largeRegisters});check(largeRegion.run(1)===STATUS.HOST_CALL,'Large shader input boundary');
        const defaultChannel=new E.HostCallChannel(largeMemory);let defaultRejected=false;
        try{await defaultChannel.invoke(largeTransport,{input:[{address:payload,size:65537}]});}catch(_){defaultRejected=true;}
        check(defaultRejected && largeCalls===0 && !largeMemory.hostPending && largeMemory.state().rip===BASE,
            'Ordinary NT/file channels retain the original 64 KiB limit without entering native work');
        const shaderService=new M.MetalServices(largeMemory,largeTransport);await shaderService.call();
        check(largeCalls===1 && new DataView(largeMemory.read(params+16n,8).buffer).getBigUint64(0,true)===0x10002n,
            'Shader channel alone opts into bounded larger copied transfers');shaderService.close();
        for(const capacity of [0,NaN,Infinity,16*1024*1024+65]) {
            let invalid=false;try{new E.HostCallChannel(largeMemory,{maximumTransferBytes:capacity});}catch(_){invalid=true;}
            check(invalid,'Invalid or unbounded transfer capacity is rejected');
        }
        report.metalTransfers={passed:true,nativeMetalTested:false,copiedData:true,cooperativeListenerLifecycle:true,nativeEventNotifications:false};
    });
    await suite('translated loop: budget slicing and measured throughput', async () => {
        const code = [0x89, 0xf8, 0x89, 0xf1, 0x85, 0xc9, 0x74, 0x0f,
            0x69, 0xc0, 0x0d, 0x66, 0x19, 0, 5, 0x5f, 0xf3, 0x6e, 0x3c, 0xff, 0xc9, 0x75, 0xf1, 0x0f, 5];
        const {memory, region} = await fixture(code), regs = Array(16).fill(0n);
        for (const [seed, count] of [[0, 0], [17, 31], [0xffffffff, 10000]]) {
            let expected = seed >>> 0; for (let i = 0; i < count; ++i) expected = (Math.imul(expected, 1664525) + 1013904223) >>> 0;
            regs[7] = BigInt(seed); regs[6] = BigInt(count); memory.setState({rip: BASE, registers: regs});
            let total = 0, status;
            do { status = region.run(7); total += memory.state().retired;
                check(status === STATUS.BUDGET || status === STATUS.HOST_CALL, 'loop resumable exit');
                if (total > 4 * count + 4) throw Error('Loop did not terminate');
            } while (status !== STATUS.HOST_CALL);
            check(memory.state().registers[0] === BigInt(expected) && total === 4 * count + 4, 'loop sliced result/count');
        }
        const count = 1000000, retired = 4 * count + 4;
        let expected = 17; for (let i = 0; i < count; ++i) expected = (Math.imul(expected, 1664525) + 1013904223) >>> 0;
        const samples = [];
        for (let n = 0; n < 4; ++n) {
            regs[7] = 17n; regs[6] = BigInt(count); memory.setState({rip: BASE, registers: regs});
            const start = performance.now(), status = region.run(retired + 1), elapsed = performance.now() - start;
            check(status === STATUS.HOST_CALL && memory.state().retired === retired && memory.state().registers[0] === BigInt(expected), 'measured loop correctness');
            samples.push(elapsed);
        }
        report.benchmarks.push({workload: 'authored LCG with full arithmetic flags and instruction budgets',
            guestInstructions: retired, samplesMs: samples, compileMs: region.compileMs,
            wasmBytes: region.wasmBytes, entryPoints: region.instructionCount, basicBlocks: region.blockCount,
            note: 'A CPU microbenchmark; no GTA/Windows/graphics performance conclusion.'});
    });
    await suite('deterministic virtual CPUID preserves architectural state',async()=>{
        const m=new E.GuestMemory(),code=[0x0f,0xa2];m.map(0x1000n,4096,READ|EXEC,code);const r=await E.compile(m,0x1000n,code);
        for(const leaf of [0n,1n,7n,13n,0x80000000n,0x80000001n,0x80000008n,0xffffffffn,0x100000000n]) {
            const g=Array.from({length:16},(_,i)=>0xdeadbeef00000000n+BigInt(i));g[0]=leaf;
            const xmm=new Uint8Array(256).fill(0x51);m.setState({rip:0x1000n,registers:g,xmm,flags:0xad7,mxcsr:0x3fa5});
            check(r.run(1)===STATUS.DISPATCH&&m.state().retired===1&&m.state().rip===0x1002n,'CPUID executes one bounded query');
            const s=m.state();check(s.flags===0xad7&&s.mxcsr===0x3fa5&&s.xmm.every((v,i)=>v===xmm[i])&&
                s.registers.every((v,i)=>i<4?v>=0n&&v<=0xffffffffn:v===g[i]),'CPUID zero-extends four outputs and preserves all other state');
            if((leaf&0xffffffffn)===0n) {
                const text=[3,2,1].flatMap(i=>bytes64(s.registers[i]).slice(0,4));
                check(s.registers[0]===1n&&String.fromCharCode(...text)==='PCGamesWasm!','Public virtual identity is separate from host or game account data');
            } else if(leaf===1n)check(s.registers[1]===0n&&s.registers[3]>>16n===1n,'Single executor does not advertise AVX/XSAVE/RDRAND or extra cores');
            else if([7n,13n,0xffffffffn].includes(leaf))check(s.registers.slice(0,4).every(v=>v===0n),'Unsupported feature leaves return no capabilities');
        }
    });
    await suite('disabled MPX short conditional branches preserve native conditions',async()=>{
        for(const t of vectors.cases.slice(0,32))for(let cc=0;cc<16;cc++) {
            const code=[0xf2,0x70+cc,2,0x0f,5,0x0f,5],f=await fixture(code),g=Array(16).fill(0x123456789abcdef0n);
            f.memory.setState({rip:BASE,registers:g,flags:t.initialFlags,mxcsr:0x3fa5});
            check(f.region.run(1)===STATUS.BUDGET&&f.memory.state().rip===BASE+(((t.conditions>>>cc)&1)?5n:3n),
                'BND-disabled branch matches actual Intel condition witness');
            const s=f.memory.state();check(s.retired===1&&s.flags===t.initialFlags&&s.mxcsr===0x3fa5&&s.registers.every((v,i)=>v===g[i]),
                'Ignored MPX branch prefix does not modify architectural state');
        }
    });
    await suite('legacy F3 return retains ordinary stack and fault semantics',async()=>{
        for(const prefix of [0xf2,0xf3]) {
        const m=new E.GuestMemory(),code=[prefix,0xc3];m.map(0x1000n,4096,READ|EXEC,code);m.map(DATA,8,READ|WRITE);
        const registers=Array.from({length:16},(_,i)=>0x1234567890000000n+BigInt(i));registers[4]=DATA;
        const xmm=new Uint8Array(256).fill(0x57);m.writeLoader(DATA,bytes64(0x140000123n));
        const r=await E.compile(m,0x1000n,code);m.setState({rip:0x1000n,registers,xmm,flags:0xad7,mxcsr:0x3fa5});
        check(r.run(1)===STATUS.DISPATCH&&m.state().rip===0x140000123n&&m.state().registers[4]===DATA+8n&&m.state().retired===1,
            'Original compiler F3 RET consumes exactly one return address');
        const s=m.state();check(s.flags===0xad7&&s.mxcsr===0x3fa5&&s.xmm.every((v,i)=>v===xmm[i])&&s.registers.every((v,i)=>i===4||v===registers[i]),
            'Return prefix changes no flags, vector controls or other GPRs');
        registers[4]=DATA+1n;m.setState({rip:0x1000n,registers,xmm,flags:0xad7,mxcsr:0x3fa5});
        check(r.run(1)===STATUS.MEMORY_FAULT&&m.state().retired===0&&m.state().rip===0x1000n&&m.state().registers.every((v,i)=>v===registers[i]),
            'Short prefixed return stack faults before SP or IP publication');
        }
    });
    if(selectedGroup && !report.groups.length)failures.push({group:selectedGroup,error:'Unknown requested component test group'});
    if(selectedGroup)report.selectedGroup=selectedGroup;
    report.checks = checks; report.failures = failures; report.passed = failures.length === 0;
    if (node) { console.log(JSON.stringify(report, null, 2)); if (!report.passed) process.exitCode = 1; }
    else window.webkit.messageHandlers.result.postMessage(JSON.stringify(report));
})().catch(e => {
    const r = {passed: false, error: String(e), stack: e.stack};
    if (typeof process !== 'undefined') { console.error(JSON.stringify(r)); process.exitCode = 1; }
    else window.webkit.messageHandlers.result.postMessage(JSON.stringify(r));
});
