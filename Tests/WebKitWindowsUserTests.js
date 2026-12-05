/* Focused virtual USER tests through the original pinned win32u exports.
 * Node execution is component evidence, not iPhone/GTA/rendering evidence. */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'):root.PCX64Wasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'):root.PCWindowsWasm,
        node?require('../PCGameRuntime/WebKitGuestEngine/WindowsUser.js'):root.PCWindowsUser);
    if(node) {
        module.exports=api;
        if(require.main===module)api.run().then(report=>console.log(JSON.stringify(report))).catch(error=>{
            console.error(error.stack);process.exitCode=1;
        });
    } else root.PCWindowsUserTests=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(E,W,U) {
    'use strict';
    const USER32=0x50000000n,CODE=0x70000000n,STACK=0x72000000n,TEB=0x73000000n,
        PEB=0x73002000n,PARAMS=0x73003000n,TABLES=0x74000000n,SHARED=0x7ffe0000n,
        GATE=CODE+0x100n,END=CODE+0xff0n,CURRENT=(1n<<64n)-1n;
    const names=new Map([[U.IDS.initializeClientPfnArrays,'NtUserInitializeClientPfnArrays'],
        [U.IDS.getSystemDpiForProcess,'NtUserGetSystemDpiForProcess'],
        [U.IDS.getProcessDpiAwarenessContext,'NtUserGetProcessDpiAwarenessContext'],
        [U.IDS.setProcessDpiAwarenessContext,'NtUserSetProcessDpiAwarenessContext'],
        [U.IDS.callOneParam,'NtUserCallOneParam'],[U.IDS.callNoParam,'NtUserCallNoParam'],[U.IDS.findCursorIcon,'NtUserFindExistingCursorIcon']]);
    const hex=value=>value.toString(16).padStart(16,'0'),word=W.wordBytes;
    async function run(resource) {
        const started=performance.now();let checks=0,originalCalls=0;
        const check=(ok,message)=>{checks++;if(!ok)throw Error(message);};
        const rejects=(fn,message)=>{let rejected=false;try{fn();}catch(_){rejected=true;}check(rejected,message);};
        const rejectsAsync=async(fn,message)=>{let rejected=false;try{await fn();}catch(_){rejected=true;}check(rejected,message);};
        const input=resource?await resource('win32u.dll'):new Uint8Array(require('fs').readFileSync(
            require('path').join(__dirname,'../ThirdParty/build/wine-interpreter-x64/dlls/win32u/x86_64-windows/win32u.dll')));
        const image=new W.PortableImage(input),exports=new Map();
        for(const [id,name] of names) {
            const address=image.export(name);exports.set(id,address);
            const raw=image.raw(Number(address-image.base),8);
            check(input[raw]===0x4c && input[raw+1]===0x8b && input[raw+2]===0xd1 && input[raw+3]===0xb8 &&
                new DataView(input.buffer,input.byteOffset+raw+4,4).getUint32(0,true)===id,'Pinned original Win32u syscall '+name);
        }
        function environment(wineGate,config={}) {
            const memory=new E.GuestMemory(256);image.map(memory);
            memory.map(USER32,4096,E.READ,[0x4d,0x5a]);
            const code=new Uint8Array(4096);code.fill(0xc3);code.set([0x0f,0x05,0xc3],0x40);
            memory.map(CODE,4096,E.READ|E.EXEC,code);
            memory.map(STACK,65536,E.READ|E.WRITE);
            memory.map(TEB,8192,E.READ|E.WRITE);memory.map(PEB,4096,E.READ|E.WRITE);
            memory.map(PARAMS,4096,E.READ|E.WRITE);memory.map(TABLES,4096,E.READ|E.WRITE);
            const shared=new Uint8Array(8192);shared[0x308]=wineGate?1:0;shared.set(word(GATE),0x1000);
            memory.map(SHARED,8192,E.READ,shared);
            const put32=(address,value)=>{const b=new Uint8Array(4);new DataView(b.buffer).setUint32(0,value,true);memory.writeLoader(address,b);};
            const get32=address=>new DataView(memory.read(address,4).buffer).getUint32(0,true);
            memory.writeLoader(TEB+0x40n,[...word(1234n),...word(5678n)]);
            memory.writeLoader(TEB+0x60n,word(PEB));memory.writeLoader(PEB+0x20n,word(PARAMS));
            put32(PARAMS+0xa4n,0x12345678);put32(PARAMS+0xa8n,3);put32(TEB+0x68n,0x1234);
            const fill=(address,count,value)=>memory.writeLoader(address,Array.from({length:count},()=>Array.from(word(value))).flat());
            fill(TABLES,17,CODE+0x200n);fill(TABLES+0x100n,17,CODE+0x300n);fill(TABLES+0x200n,11,0n);
            const service=new U.UserServices(memory,{user32Base:USER32,...config}),runner=new W.RegionRunner(memory,
                {returnAddress:END,wineGate:wineGate?GATE:null,service:gate=>service.call(gate),budget:1000,timeoutMs:5000});
            let teb=TEB;
            const invoke=async(number,args=[])=> {
                const registers=Array(16).fill(0n),rsp=STACK+65536n-40n;registers[4]=rsp;
                for(const [i,r] of [1,2,8,9].entries())registers[r]=args[i]||0n;
                registers[0]=BigInt(number);registers[10]=args[0]||0n;
                memory.writeLoader(rsp,word(END));memory.setState({rip:exports.get(number)||CODE+0x40n,registers,gsBase:teb});
                const result=await runner.run();
                check(result.returned && result.hostCalls===1,'Original wrapper returns through declared boundary');
                if(exports.has(number))originalCalls++;
                return Number(result.value);
            };
            return {memory,service,invoke,put32,get32,fill,setTeb:value=>{teb=value;},
                initialize:(args=[TABLES,TABLES+0x100n,TABLES+0x200n,USER32])=>invoke(U.IDS.initializeClientPfnArrays,args)};
        }
        const configMemory=new E.GuestMemory();
        for(const config of [{},{user32Base:0n},{user32Base:USER32,width:0},{user32Base:USER32,height:16385},
            {user32Base:USER32,dpi:0},{user32Base:USER32,dpi:512},{user32Base:USER32,width:1.5}])
            rejects(()=>new U.UserServices(configMemory,config),'Invalid virtual display/module configuration');
        check(U.supports(U.IDS.initializeClientPfnArrays) && U.UserServices.supports(U.IDS.getSystemDpiForProcess) &&
            !U.supports(0xffff) && !U.supports('5242'),'Only declared syscall IDs are supported');
        const routes=[];
        for(const wineGate of [false,true]) {
            const e=environment(wineGate,{width:1920,height:1080,dpi:144}),{memory,service,invoke,initialize,put32,get32}=e;
            const query=handle=>invoke(U.IDS.getSystemDpiForProcess,[handle]),
                getContext=handle=>invoke(U.IDS.getProcessDpiAwarenessContext,[handle]),
                setContext=context=>invoke(U.IDS.setProcessDpiAwarenessContext,[context,0xdeadbeefn]);
            check(await query(0n)===144 && await query(CURRENT)===144 && await query(123n)===0,'Configured display DPI and supported process handles');
            check(await getContext(0n)===0x6010 && get32(TEB+0x68n)===0x1234,'Unset process context and query LastError preservation');
            const initial=service.stats();
            check(initial.session===null && initial.callbacks===null && initial.initializations===0,'No premature session/client registration');
            check(await initialize()===0,'Client registration succeeds');
            const first=service.stats();
            check(first.initializations===1 && first.registrations===1 && first.callbacks.ansi.length===17 &&
                first.callbacks.unicode.length===17 && first.callbacks.workers.length===11,'Exact callback-table lengths and once-only session initialization');
            check(first.session.startup.processId===hex(1234n) && first.session.startup.threadId===hex(5678n) &&
                first.session.startup.flags===0x12345678 && first.session.startup.showWindow===3,'Startup comes from real current TEB/PEB/process parameters');
            check(first.session.windowStation.name==='WinSta0' && first.session.windowStation.desktop.name==='Default' &&
                first.display.width===1920 && first.display.height===1080 && first.display.dpi===144 && first.display.workArea.right===1920,
                'Owned virtual session and configured desktop dimensions');
            check(first.session.classes.length===2 && first.session.classes[0].name==='#32769' &&
                first.session.classes[0].style===8 && first.session.classes[0].procedureIndex===3 &&
                first.session.classes[0].backgroundBrush===2 && first.session.classes[1].name==='Message' &&
                first.session.classes[1].procedureIndex===1,'Pinned builtin desktop/message class descriptions');
            memory.writeLoader(TABLES,word(CODE+0x400n));
            check(service.stats().callbacks.ansi[0]===hex(CODE+0x200n),'Guest table changes do not mutate provider-owned copies');
            rejects(()=>{first.callbacks.ansi[0]='bad';},'Snapshot callback arrays are immutable');
            rejects(()=>{first.session.windowStation.desktop.display.workArea.right=0;},'Snapshot display ownership is immutable');
            check(await setContext(0x9011n)===1 && get32(TEB+0x68n)===0x1234 && await getContext(CURRENT)===0x9011,
                'First valid configured-DPI context is stored; successful calls preserve LastError');
            const registrationBefore=service.stats().registrations;
            const badTableCases=[
                [0n,TABLES+0x100n,TABLES+0x200n,USER32],
                [0x79000000n,TABLES+0x100n,TABLES+0x200n,USER32],
                [TABLES+4096n-128n,TABLES+0x100n,TABLES+0x200n,USER32],
                [TABLES,0n,TABLES+0x200n,USER32],
                [TABLES,TABLES+0x100n,0n,USER32],
                [(1n<<64n)-64n,TABLES+0x100n,TABLES+0x200n,USER32]
            ];
            for(const args of badTableCases)check(await initialize(args)===W.NT.ACCESS_VIOLATION,'Malformed client table is rejected');
            check(await initialize([TABLES,TABLES+0x100n,TABLES+0x200n,USER32+4096n])===W.NT.INVALID_PARAMETER,
                'Only exact registered USER32 module base is accepted');
            for(const callback of [TABLES,0x79000000n,(1n<<64n)-1n]) {
                memory.writeLoader(TABLES,word(callback));check(await initialize()===W.NT.ACCESS_VIOLATION,'Non-executable/unmapped callback rejected');
            }
            memory.map(0x78000000n,4096,E.READ|E.EXEC,[0xc3]);memory.writeLoader(TABLES,word(0x78000000n));
            memory.unmap(0x78000000n);check(await initialize()===W.NT.ACCESS_VIOLATION,'Freed callback mapping rejected');
            memory.writeLoader(TABLES,word(CODE+0x200n));memory.writeLoader(TABLES+0x200n,word(TABLES));
            check(await initialize()===W.NT.ACCESS_VIOLATION,'Invalid worker callback preflights before publishing A/W');
            memory.writeLoader(TABLES+0x200n,word(0n));
            const afterFailures=service.stats();
            check(afterFailures.registrations===registrationBefore && afterFailures.initializations===1 &&
                afterFailures.callbacks.ansi[0]===first.callbacks.ansi[0] && afterFailures.dpiContext===0x9011 &&
                JSON.stringify(afterFailures.session)===JSON.stringify(first.session),'All rejected registrations leave prior owned state intact');
            check(await setContext(0n)===0 && get32(TEB+0x68n)===87,'Invalid context sets INVALID_PARAMETER even after a successful set');
            check(await setContext(0x22n)===0 && get32(TEB+0x68n)===5,'Second valid context sets ACCESS_DENIED');
            put32(TEB+0x68n,44);check(await getContext(123n)===0x6010 && get32(TEB+0x68n)===44,'Unsupported remote context query preserves LastError');
            // Native tables can alias. An overlapping range is valid input,
            // unlike descriptors whose outputs would alias transfer buffers.
            e.fill(TABLES,17,0n);memory.writeLoader(TABLES+8n,word(CODE+0x500n));
            e.setTeb(0n);check(await initialize([TABLES,TABLES,TABLES,USER32])===0,
                'Repeat registration accepts overlapping tables and does not rerun startup');e.setTeb(TEB);
            const repeated=service.stats();
            check(repeated.initializations===1 && repeated.registrations===registrationBefore+1 &&
                repeated.callbacks.ansi[1]===hex(CODE+0x500n) && repeated.callbacks.unicode[1]===hex(CODE+0x500n) &&
                repeated.callbacks.workers[1]===hex(CODE+0x500n) && repeated.callbacks.ansi[0]===hex(0n) && repeated.dpiContext===0x9011,
                'Repeat registration replaces copied tables, permits null slots, and preserves DPI/session');
            const beforeUnknown=service.stats();await rejectsAsync(()=>invoke(0xffff),'Unknown USER call stops explicitly');
            check(service.stats().calls===beforeUnknown.calls && memory.state().rip===CODE+0x40n,
                'Unknown call has no provider effect and leaves its instruction unexecuted');
            service.close();service.close();const closed=service.stats();
            check(closed.closed && closed.session===null && closed.callbacks===null && !service.supports(U.IDS.getSystemDpiForProcess),
                'Idempotent close drops all owned session/callback state');
            await rejectsAsync(()=>invoke(U.IDS.getSystemDpiForProcess,[0n]),'Closed provider rejects new calls');
            routes.push(wineGate?'original Win32u shared-user-data dispatcher':'original Win32u SYSCALL');
        }
        // Initial startup failure is atomic even after valid callback inputs.
        for(const defect of ['teb-null','teb-unmapped','peb-null','peb-unmapped','params-null','params-unmapped','params-truncated','module-unmapped']) {
            const e=environment(false);
            if(defect==='teb-null')e.setTeb(0n);
            if(defect==='teb-unmapped')e.setTeb(0x79000000n);
            if(defect==='peb-null')e.memory.writeLoader(TEB+0x60n,word(0n));
            if(defect==='peb-unmapped')e.memory.writeLoader(TEB+0x60n,word(0x79000000n));
            if(defect==='params-null')e.memory.writeLoader(PEB+0x20n,word(0n));
            if(defect==='params-unmapped')e.memory.writeLoader(PEB+0x20n,word(0x79000000n));
            if(defect==='params-truncated')e.memory.writeLoader(PEB+0x20n,word(PARAMS+4096n-0xa8n));
            if(defect==='module-unmapped')e.memory.unmap(USER32);
            check(await e.initialize()===W.NT.ACCESS_VIOLATION,'Invalid initial startup dependency '+defect);
            const s=e.service.stats();check(!s.session && !s.callbacks && !s.initializations && !s.registrations && !s.dpiContext,
                'Initial failure publishes no session or client tables');
            e.service.close();
        }
        // Compare explicit packed-context cases with the pinned Wine rules.
        const valid=[0x6010,0x6011,0x12,0x22,0x40006010,0x80006010,0x80006011,0x80000012,0x80000022,0xc0006010];
        for(const context of valid) {
            const e=environment(false);
            check(await e.invoke(U.IDS.setProcessDpiAwarenessContext,[BigInt(context)|(1n<<40n),0xffffffffffffffffn])===1,
                'Valid packed DPI context '+context.toString(16));
            check(await e.invoke(U.IDS.getProcessDpiAwarenessContext,[0n])===context && e.get32(TEB+0x68n)===0x1234,
                'DWORD truncation, ignored unknown argument, and success LastError preservation');e.service.close();
        }
        const invalid=[0,0x6000,0x6020,0x6110,0x9011,0x31,0x32,0x6012,0x40006011,0x40000012,0x40000022,
            0x20006010,0x20000012,0x2006010,0x6013,0xffffffff];
        for(const context of invalid) {
            const e=environment(false);
            check(await e.invoke(U.IDS.setProcessDpiAwarenessContext,[BigInt(context),0n])===0 && e.get32(TEB+0x68n)===87 &&
                e.service.stats().dpiContext===0,'Invalid packed DPI context is atomic '+context.toString(16));e.service.close();
        }
        for(const fault of ['null','unmapped','readonly']) {
            const e=environment(false);if(fault==='null')e.setTeb(0n);if(fault==='unmapped')e.setTeb(0x79000000n);
            if(fault==='readonly')e.memory.protect(TEB,E.READ);
            await rejectsAsync(()=>e.invoke(U.IDS.setProcessDpiAwarenessContext,[0n,0n]),'Invalid LastError destination is an explicit fault '+fault);
            check(!e.service.stats().calls && !e.service.stats().dpiContext,'LastError preflight failure does not publish provider state');e.service.close();
        }
        for(const wineGate of [false,true])for(const dpi of [96,120,144,192]){
            const e=environment(wineGate,{width:1920,height:1080,dpi}),metric=index=>e.invoke(U.IDS.callOneParam,[BigInt(index)|(1n<<40n),9n]),
                icon=Math.round(32*dpi/96),cursor=icon>=64?64:icon>=48?48:32;
            check(await metric(11)===32&&await metric(0)===Math.round(1920*96/dpi),'Unaware caller receives 96-DPI icons and scaled screen geometry');
            check(await e.invoke(U.IDS.setProcessDpiAwarenessContext,[BigInt((dpi<<8)|0x11),0n])===1,'System-aware process context is configured for the display');
            check(await metric(11)===icon&&await metric(12)===icon,'Original Wine icon-size metric with DWORD parameter truncation');
            check(await metric(13)===cursor&&await metric(14)===cursor,'Original Wine cursor-size buckets');
            check(await metric(0)===1920&&await metric(1)===1080&&await metric(80)===1,'Configured virtual desktop and single owned monitor');
            const prior=await e.invoke(U.IDS.callOneParam,[0x6010n,12n]);
            check(prior===(((dpi<<8)|0x11|0x80000000)>>>0)&&e.get32(TEB+0x830n)===0x6010&&await metric(11)===32,'Original per-thread DPI context overrides the process with 96-DPI metrics');
            check(await e.invoke(U.IDS.callOneParam,[0n,12n])===0&&e.get32(TEB+0x68n)===87&&e.get32(TEB+0x830n)===0x6010,'Invalid thread context preserves the existing DPI state');
            check(await e.invoke(U.IDS.callOneParam,[BigInt(prior),12n])===0x6010&&e.get32(TEB+0x830n)===0&&await metric(11)===icon,'Process-flag restore retires the thread override');
            e.fill(TABLES,2,0xffffffffffffffffn);
            check(await e.invoke(U.IDS.callOneParam,[TABLES,5n])===1&&e.get32(TABLES)===0&&e.get32(TABLES+4n)===0&&
                e.get32(TABLES+8n)===1920&&e.get32(TABLES+12n)===1080,'Original primary-monitor query publishes the configured complete rectangle');
            const unchanged=Array.from(e.memory.read(TABLES+4096n-8n,8));
            check(await e.invoke(U.IDS.callOneParam,[TABLES+4096n-8n,5n])===0&&e.get32(TEB+0x68n)===998&&
                e.memory.read(TABLES+4096n-8n,8).every((v,i)=>v===unchanged[i]),'Short rectangle output reports BOOL failure with no partial write');
            await rejectsAsync(()=>metric(999),'Unimplemented system metrics remain an explicit missing service');
            await rejectsAsync(()=>e.invoke(U.IDS.callOneParam,[1n,0n]),'No cursor/icon object is fabricated by a size query');e.service.close();
        }
        for(const wineGate of [false,true]){
            const e=environment(wineGate),before=Array.from(e.memory.read(TABLES,32));
            check(await e.invoke(U.IDS.findCursorIcon,[TABLES,TABLES+16n,CODE+32n])===0,'Empty original cursor/icon inventory returns a real cache miss');
            check(await e.invoke(U.IDS.findCursorIcon,[0xdeadbeefn,0n,0n])===0,'Pinned empty-cache loop does not read unmatched descriptors');
            check(e.service.stats().sharedCursorIcons===0&&e.get32(TEB+0x68n)===0x1234&&e.memory.read(TABLES,32).every((v,i)=>v===before[i]),
                'Cache miss creates no icon, changes no descriptor, and preserves LastError');e.service.close();
        }
        for(const wineGate of [false,true])for(const dpi of [96,120,144]){
            const e=environment(wineGate,{dpi});
            check(await e.invoke(U.IDS.callNoParam,[1n|(1n<<40n)])===0 && e.get32(TEB+0x68n)===0x1234 &&
                !e.service.stats().dialogBaseUnits.fontAvailable,'Original dialog-unit query preserves Wine zero result when no text extent is available');
            e.service.close();
            const font={alphabetWidth:416,height:16},f=environment(wineGate,{dpi,dialogFont:font});font.alphabetWidth=52;
            const x=dpi===96?8:dpi===120?10:12,y=dpi===96?16:dpi===120?20:24;
            check(await f.invoke(U.IDS.callNoParam,[1n])===(x|(y<<16)) && f.get32(TEB+0x68n)===0x1234,
                'Owned measured dialog alphabet uses original integer formula, DPI rounding, DWORD argument and LastError behavior');
            const stats=f.service.stats();check(stats.dialogBaseUnits.queries===1&&stats.dialogBaseUnits.measurement.alphabetWidth===416,
                'Configured font measurement is copied and query inventory is exact');f.service.close();
        }
        for(const dialogFont of [false,{}, {alphabetWidth:0,height:16},{alphabetWidth:52,height:0},
            {alphabetWidth:52.5,height:16},{alphabetWidth:1048577,height:16},{alphabetWidth:52,height:16385},
            {alphabetWidth:52,height:16,extra:1}])
            rejects(()=>new U.UserServices(configMemory,{user32Base:USER32,dialogFont}),'Invalid font measurement cannot become dialog geometry');
        const boundary=environment(false),before=boundary.service.stats();
        boundary.memory.setState({rip:CODE+0x200n});rejects(()=>boundary.service.call(),'Non-syscall boundary rejected');
        check(boundary.service.stats().calls===before.calls,'Boundary rejection has no side effects');boundary.service.close();
        return {passed:true,scope:'bounded virtual USER original Win32u component',checks,originalCalls,routes,
            elapsedMs:performance.now()-started,nativeUnixInitialization:false,windowRendering:false,gtaVTested:false};
    }
    return {run};
});
