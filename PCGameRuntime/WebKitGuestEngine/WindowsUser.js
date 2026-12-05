/* Bounded virtual USER provider for the pinned Wine win32u syscall ABI.
 * Owns a virtual display/session and copied client callback registration. It
 * does not execute Wine's Unix initialization or implement window rendering,
 * GDI, fonts, input, server handles, or unlisted USER services.
 */
(function(root,factory) {
    const node=typeof module==='object' && module.exports;
    const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,
        node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsUser=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(E,W) {
    'use strict';
    const TOKEN=0x5043573332555352n,MAX_U64=1n<<64n,CURRENT_PROCESS=MAX_U64-1n,
        UNAWARE=0x6010,PROCS=17,WORKERS=11,privateState=new WeakMap();
    // Configured virtual desktop theme: pinned Wine's unmodified RGB defaults.
    // This is colour metadata, not a rasterizer or native GPU capability.
    const SYSTEM_COLORS=Object.freeze([
        [212,208,200],[58,110,165],[10,36,106],[128,128,128],[212,208,200],[255,255,255],
        [0,0,0],[0,0,0],[0,0,0],[255,255,255],[212,208,200],[212,208,200],[128,128,128],
        [10,36,106],[255,255,255],[212,208,200],[128,128,128],[128,128,128],[0,0,0],
        [212,208,200],[255,255,255],[64,64,64],[212,208,200],[0,0,0],[255,255,225],
        [181,181,181],[0,0,200],[166,202,240],[192,192,192],[10,36,106],[212,208,200]
    ].map(([r,g,b])=>r|(g<<8)|(b<<16)));
    let nextAdapter=1,nextDevice=1,nextMonitor=1;
    const IDS=Object.freeze({initializeClientPfnArrays:0x147a,getSystemDpiForProcess:0x144b,
        getProcessDpiAwarenessContext:0x1435,setProcessDpiAwarenessContext:0x1577,
        openAdapterFromLuid:0x112d,closeAdapter:0x10d7,
        createDevice:0x10df,destroyDevice:0x10f0,callNoParam:0x133c,callOneParam:0x133d,callTwoParam:0x133e,findCursorIcon:0x13c5,modifyStartupFlags:0x14b8,
        setWindowsHook:0x15af,unhookWindowsHook:0x15db,unhookWindowsHookEx:0x15dc,getCursorInfo:0x13e9,getCursorPos:0x13ea,
        displayConfigSizes:0x13f4,getDoubleClickTime:0x13f5,queryDisplayConfig:0x14db,displayConfigDeviceInfo:0x138c,enumDisplaySettings:0x13c1,
        systemParameters:0x15cb,systemParametersForDpi:0x15cc});
    const counts=new Map([[IDS.initializeClientPfnArrays,4],[IDS.getSystemDpiForProcess,1],
        [IDS.getProcessDpiAwarenessContext,1],[IDS.setProcessDpiAwarenessContext,2],
        [IDS.openAdapterFromLuid,1],[IDS.closeAdapter,1],[IDS.createDevice,1],[IDS.destroyDevice,1],[IDS.callNoParam,1],
        [IDS.modifyStartupFlags,2],[IDS.callOneParam,2],[IDS.callTwoParam,3],[IDS.findCursorIcon,3],
        [IDS.setWindowsHook,6],[IDS.unhookWindowsHook,2],[IDS.unhookWindowsHookEx,1],[IDS.getCursorInfo,1],[IDS.getCursorPos,1],
        [IDS.displayConfigSizes,3],[IDS.getDoubleClickTime,0],[IDS.queryDisplayConfig,6],[IDS.displayConfigDeviceInfo,1],[IDS.enumDisplaySettings,4],
        [IDS.systemParameters,4],[IDS.systemParametersForDpi,5]]);
    const supports=number=>Number.isInteger(number) && counts.has(number);
    const hex=value=>value.toString(16).padStart(16,'0');
    function freeze(value) {
        if(value && typeof value==='object') {for(const child of Object.values(value))freeze(child);Object.freeze(value);}
        return value;
    }
    class AccessViolation extends Error {constructor(){super('Virtual USER guest access violation');}}
    function cell(memory,address,size,permission=E.READ) {
        try {
            if(typeof address!=='bigint' || address<=0n || address+BigInt(size)>MAX_U64)throw Error('Invalid pointer');
            return memory.read(address,size,permission);
        } catch(_) {throw new AccessViolation();}
    }
    const u64=bytes=>new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength).getBigUint64(0,true);
    function callbacks(memory,address,count) {
        const bytes=cell(memory,address,count*8),v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),result=[];
        for(let i=0;i<count;i++) {
            const callback=v.getBigUint64(i*8,true);
            // RtlRetrieveNtUserPfn supplies executable NTDLL trampolines, not
            // necessarily USER32 code. Reserved/null slots are legitimate.
            if(callback)cell(memory,callback,1,E.EXEC);
            result.push(callback);
        }
        return Object.freeze(result);
    }
    function startup(memory,state) {
        const teb=state.gsBase,ids=cell(memory,teb+0x40n,16),v=new DataView(ids.buffer),
            peb=u64(cell(memory,teb+0x60n,8)),parameters=u64(cell(memory,peb+0x20n,8)),
            data=cell(memory,parameters+0xa4n,8),p=new DataView(data.buffer);
        // Reject NULL structure bases before adding offsets, even when low
        // address mappings exist. No guest structures are modified here.
        if(!teb || !peb || !parameters)throw new AccessViolation();
        return freeze({processId:hex(v.getBigUint64(0,true)),threadId:hex(v.getBigUint64(8,true)),
            flags:p.getUint32(0,true),showWindow:p.getUint32(4,true)});
    }
    function validContext(context,dpi) {
        const awareness=context&15,version=(context>>>4)&15,encodedDpi=(context>>>8)&0x1ff,
            invalidFlags=(context&0x3ffe0000)!==0,gdiScaled=(context&0x40000000)!==0;
        if(invalidFlags)return false;
        if(awareness===0)return version===1 && encodedDpi===96;
        if(awareness===1)return !gdiScaled && version===1 && (!dpi || encodedDpi===dpi);
        if(awareness===2)return !gdiScaled && (version===1 || version===2) && !encodedDpi;
        return false;
    }
    function threadIdentity(memory,state,own,detach) {
        const teb=state.gsBase;
        if(typeof teb!=='bigint' || !teb || (teb&7n) || u64(cell(memory,teb+0x30n,8))!==teb)
            throw Error('Invalid owned USER thread TEB');
        const bytes=cell(memory,teb+0x40n,16),v=new DataView(bytes.buffer),
            processId=v.getBigUint64(0,true),threadId=v.getBigUint64(8,true),peb=u64(cell(memory,teb+0x60n,8));
        if(!processId || processId>0xffffffffn || !threadId || threadId>0xffffffffn || !peb || (peb&7n))
            throw Error('Invalid owned USER thread identity');
        cell(memory,peb,8);
        if((own.session && hex(processId)!==own.session.startup.processId) ||
            (own.threadProcess && (own.threadProcess.processId!==processId || own.threadProcess.peb!==peb)))
            throw Error('Foreign USER thread process');
        const prior=own.threads.get(teb);
        if(prior && (prior.processId!==processId || prior.threadId!==threadId || prior.peb!==peb))
            throw Error('Changed owned USER thread identity');
        for(const thread of own.threads.values())if(thread.threadId===threadId && thread.teb!==teb)
            throw Error('Aliased owned USER thread identity');
        if(!prior && own.threads.size>=64)throw Error('Bounded USER thread lifecycle capacity exceeded');
        if(detach) {
            // No window, queue, driver or input service can allocate these
            // resources in this bounded provider. Never claim to free foreign
            // pointers. USER32 owns wmchar_data and frees it AFTER this call;
            // IMM32 handles client_imm through its original thread notification.
            const data=cell(memory,teb+0x800n,184),info=new DataView(data.buffer);
            for(const offset of [0,72,80,104,112,120,144,168,176])if(info.getBigUint64(offset,true))
                throw Error('Unsupported owned USER thread resource at '+offset);
            for(const offset of [40,44,52])if(info.getUint32(offset,true))
                throw Error('Unsupported owned USER thread window/input at '+offset);
        }
        return prior || {teb,processId,threadId,peb,exitMarked:false,exiting:false,detached:false};
    }
    class UserServices {
        constructor(memory,{user32Base,width=1280,height=720,dpi=96,dialogFont=null}={}) {
            if(!(memory instanceof E.GuestMemory) || typeof user32Base!=='bigint' || user32Base<=0n || user32Base>=MAX_U64 ||
                !Number.isInteger(width) || width<1 || width>16384 || !Number.isInteger(height) || height<1 || height>16384 ||
                !Number.isInteger(dpi) || dpi<1 || dpi>511 ||
                (dialogFont!==null && (!dialogFont || Object.keys(dialogFont).sort().join(',')!=='alphabetWidth,height' ||
                    !Number.isInteger(dialogFont.alphabetWidth)||dialogFont.alphabetWidth<1||dialogFont.alphabetWidth>1048576 ||
                    !Number.isInteger(dialogFont.height)||dialogFont.height<1||dialogFont.height>16384)))
                throw Error('Invalid bounded virtual USER configuration');
            if(nextMonitor>0xffff)throw Error('Virtual monitor handle capacity exceeded');
            this.memory=memory;this.channel=new E.HostCallChannel(memory);
            privateState.set(this,{user32Base,display:freeze({width,height,dpi,workArea:{left:0,top:0,right:width,bottom:height}}),
                dialogFont:dialogFont?freeze({...dialogFont}):null,dialogUnitQueries:0,hookRejections:0,cursorInfoFallbacks:0,
                session:null,registration:null,dpiContext:0,startupFlags:0,initializations:0,registrations:0,calls:0,closed:false,lastCall:null,
                adapters:new Map(),adapterAllocations:0,adapterCloses:0,topologyLuid:null,topologyQueries:0,topologyNameQueries:0,modeQueries:0,
                monitorHandle:0x5d4d0000+nextMonitor++,monitorQueries:0,monitorInfoQueries:0,nonClientMetricQueries:0,rectAdjustments:0,
                devices:new Map(),deviceAllocations:0,deviceDestroys:0,deviceDisposals:0,
                threads:new Map(),threadProcess:null,threadExitCalls:0,threadDetachCalls:0,
                threadExitMarks:0,threadDetaches:0,threadDisposals:0});
        }
        static supports(number){return supports(number);}
        bindCursorInventory(provider) {
            const own=privateState.get(this);
            if(own.closed||own.cursorInventory||provider?.memory!==this.memory||typeof provider.sharedIconCount!=='function')
                throw Error('Single owned cursor inventory required');
            own.cursorInventory=provider;
        }
        supports(number){return !privateState.get(this).closed && supports(number);}
        canRetireThread(thread) {
            const own=privateState.get(this),prior=own.threads.get(thread.teb);
            return !own.closed && thread.state==='exited' && (!prior || prior.threadId===thread.id&&prior.detached);
        }
        retireThread(thread) {
            this.memory.assertMutable();if(!this.canRetireThread(thread))throw Error('Live USER thread lifecycle cannot retire');
            const own=privateState.get(this);if(own.threads.delete(thread.teb))own.threadDisposals++;
        }
        systemParameters(number,args,state,own) {
            // The configured virtual desktop uses Wine's default non-client
            // geometry and DEFAULT_GUI_FONT descriptor. These are settings,
            // not a claim that a GDI font renderer or native decorations exist.
            // Registry mutation/broadcasts and other SPI actions are separate
            // capabilities; do not silently turn them into successful no-ops.
            const action=Number(args[0]&0xffffffffn),m=this.memory,
                setError=error=>{if(!state.gsBase)throw new AccessViolation();const at=state.gsBase+0x68n;
                    cell(m,at,4,E.WRITE);m.writeLoader(at,W.wordBytes(BigInt(error)).slice(0,4));return 0;};
            if(action!==41)throw Error('Unsupported virtual USER system parameter '+action);
            if(args[3]&0xffffffffn)return setError(120);
            const dpi=number===IDS.systemParametersForDpi?Number(args[4]&0xffffffffn):own.display.dpi;
            if(dpi<1||dpi>511)return setError(87);
            if(!args[2])return 0;
            try {
                const at=args[2],size=new DataView(cell(m,at,4).buffer).getUint32(0,true);
                // Both documented NONCLIENTMETRICSW layouts are supported.
                // cbSize, the pre-Vista tail, and bytes past the caller's
                // selected structure are never overwritten.
                if(size!==500&&size!==504)return setError(87);
                const bytes=new Uint8Array(size-4),v=new DataView(bytes.buffer),
                    scaled=n=>Math.floor((n*dpi+48)/96),put=(offset,value)=>v.setInt32(offset-4,value,true);
                for(const [offset,value]of [[4,Math.max(1,scaled(1))],[8,Math.max(8,scaled(16))],
                    [12,Math.max(8,scaled(16))],[16,Math.max(8,scaled(18))],[20,Math.max(1,scaled(18))],
                    [116,scaled(15)],[120,Math.max(1,scaled(15))],[216,scaled(18)],[220,Math.max(1,scaled(18))]])put(offset,value);
                for(const offset of [24,124,224,316,408]){
                    // Wine's ANSI DEFAULT_GUI_FONT, with DEFAULT_CHARSET and
                    // the weight of the corresponding sysparam FONT_ENTRY.
                    put(offset,-scaled(11));put(offset+16,offset===24?700:400);
                    bytes[offset+23-4]=1;bytes[offset+27-4]=0x22;
                    const face='MS Shell Dlg';for(let i=0;i<face.length;i++)v.setUint16(offset+28-4+i*2,face.charCodeAt(i),true);
                }
                // The padded-border setting is zero in this virtual theme.
                // No rasterizer is available to enlarge heights using glyphs;
                // Wine's font-unavailable normalization leaves these defaults.
                cell(m,at+4n,bytes.length,E.WRITE);m.writeLoader(at+4n,bytes);
                own.nonClientMetricQueries++;return 1;
            }catch(error){if(!(error instanceof AccessViolation))throw error;return setError(998);}
        }
        monitorCall(args,state,own) {
            const selector=Number(args[2]&0xffffffffn),m=this.memory;
            if(selector===7){
                // Pinned defwnd.c adjust_window_rect, using this provider's
                // configured Wine-default non-client theme. This publishes
                // outer-window geometry, never a native surface or a frame.
                const setError=error=>{if(!state.gsBase)throw new AccessViolation();const at=state.gsBase+0x68n;
                    cell(m,at,4,E.WRITE);m.writeLoader(at,W.wordBytes(BigInt(error)).slice(0,4));return 0;};
                try{
                    const p=new DataView(cell(m,args[1],16).buffer),style=p.getUint32(0,true),ex=p.getUint32(4,true),
                        menu=p.getInt32(8,true),dpi=p.getUint32(12,true),rect=cell(m,args[0],16),v=new DataView(rect.buffer);
                    if(dpi<1||dpi>511)return setError(87);
                    const scale=n=>Math.floor((n*dpi+48)/96);let adjust=0;
                    if((ex&0x20001)===0x20000)adjust=1;
                    else if((ex&1)||(style&0x440000))adjust=2;
                    if(style&0x40000)adjust+=Math.max(1,scale(1));
                    if((style&0xc00000)||(ex&1))adjust++;
                    let top=adjust;
                    if((style&0xc00000)===0xc00000)top+=Math.max(1,scale(ex&0x80?15:18))+1;
                    if(menu)top+=Math.max(1,scale(18))+1;
                    if(ex&0x200){adjust+=2;top+=2;}
                    v.setInt32(0,v.getInt32(0,true)-adjust,true);v.setInt32(4,v.getInt32(4,true)-top,true);
                    v.setInt32(8,v.getInt32(8,true)+adjust,true);v.setInt32(12,v.getInt32(12,true)+adjust,true);
                    cell(m,args[0],16,E.WRITE);m.writeLoader(args[0],rect);own.rectAdjustments++;return 1;
                }catch(error){if(!(error instanceof AccessViolation))throw error;return setError(998);}
            }
            if(selector===4) {
                // Original Wine MonitorFromRect treats empty rectangles as
                // points; unknown flag bits do not enable a fallback monitor.
                // This is the existing configured virtual desktop, not a
                // fabricated native display or successful presentation.
                const v=new DataView(cell(m,args[0],16).buffer),left=v.getInt32(0,true),top=v.getInt32(4,true);
                let right=v.getInt32(8,true),bottom=v.getInt32(12,true);
                if(left>=right||top>=bottom){right=(left+1)|0;bottom=(top+1)|0;}
                const intersects=Math.max(0,left)<Math.min(own.display.width,right)&&Math.max(0,top)<Math.min(own.display.height,bottom),
                    flags=Number(args[1]&0xffffffffn);
                own.monitorQueries++;return intersects||(flags&3)?own.monitorHandle:0;
            }
            if(selector===2) {
                const at=args[1],size=new DataView(cell(m,at,4).buffer).getUint32(0,true);
                if(size!==40&&size!==104)return 0;
                if(Number(args[0]&0xffffffffn)!==own.monitorHandle) {
                    if(!state.gsBase)throw new AccessViolation();const destination=state.gsBase+0x68n;
                    cell(m,destination,4,E.WRITE);m.writeLoader(destination,W.wordBytes(1461n).slice(0,4));return 0;
                }
                const info=new Uint8Array(36),v=new DataView(info.buffer);
                for(const offset of [8,24]){v.setInt32(offset,own.display.width,true);v.setInt32(offset+4,own.display.height,true);}
                v.setUint32(32,1,true);const writes=[{address:at+4n,bytes:info}];
                if(size===104){const name='\\\\.\\DISPLAY1\0',bytes=new Uint8Array(name.length*2),view=new DataView(bytes.buffer);
                    for(let i=0;i<name.length;i++)view.setUint16(i*2,name.charCodeAt(i),true);
                    writes.push({address:at+40n,bytes});}
                // Header and unused UTF16 tail remain untouched. Preflight
                // all written ranges before publishing any monitor fields.
                for(const w of writes)cell(m,w.address,w.bytes.length,E.WRITE);
                for(const w of writes)m.writeLoader(w.address,w.bytes);
                own.monitorInfoQueries++;return 1;
            }
            throw Error('Unsupported virtual USER two-parameter operation '+selector);
        }
        enumDisplaySettings(args,state,own) {
            const m=this.memory,input=[],index=Number(args[1]&0xffffffffn),output=args[2],
                setError=error=>{if(!state.gsBase)throw new AccessViolation();const at=state.gsBase+0x68n;
                    cell(m,at,4,E.WRITE);m.writeLoader(at,W.wordBytes(BigInt(error)).slice(0,4));return 0;};
            try {
                if(args[0]) {
                    const descriptor=new DataView(cell(m,args[0],16).buffer),length=descriptor.getUint16(0,true),maximum=descriptor.getUint16(2,true),address=descriptor.getBigUint64(8,true);
                    input.push({address:args[0],size:16});
                    if(length%2||length>126||maximum<length)return setError(87);
                    if(length){const bytes=cell(m,address,length),v=new DataView(bytes.buffer);let name='';
                        input.push({address,size:length});for(let i=0;i<length;i+=2)name+=String.fromCharCode(v.getUint16(i,true));
                        const prefix='\\\\.\\display';
                        if(!name.toLowerCase().startsWith(prefix)||!/^0*1$/.test(name.slice(prefix.length)))return 0;
                    }
                }
                // One actual configured virtual mode. Registry/physical modes
                // have no provider here; their failure never invents a mode.
                const success=index===0||index===0xffffffff,noMore=index!==0xfffffffe&&index!==0xfffffffd&&!success,
                    driver='Wine Display Driver\0',name=new Uint8Array(driver.length*2),nv=new DataView(name.buffer),
                    values=new Uint8Array(success?124:8),v=new DataView(values.buffer);
                for(let i=0;i<driver.length;i++)nv.setUint16(i*2,driver.charCodeAt(i),true);
                v.setUint16(0,0x401,true);v.setUint16(2,0x401,true);v.setUint16(4,188,true);
                if(success){v.setUint32(8,0x7c00a0,true);v.setUint32(104,32,true);
                    v.setUint32(108,own.display.width,true);v.setUint32(112,own.display.height,true);v.setUint32(120,60,true);}
                const segments=[{address:output,bytes:name},{address:output+64n,bytes:values}];
                for(const segment of segments){cell(m,segment.address,segment.bytes.length,E.WRITE);
                    if(input.some(r=>segment.address<r.address+BigInt(r.size)&&r.address<segment.address+BigInt(segment.bytes.length)))return setError(87);}
                // A BOOL failure must never return a positive NTSTATUS. Probe
                // LastError before any output when enumeration is exhausted.
                if(noMore){if(!state.gsBase)throw new AccessViolation();cell(m,state.gsBase+0x68n,4,E.WRITE);}
                for(const segment of segments)m.writeLoader(segment.address,segment.bytes);
                if(noMore)return setError(18);
                if(success)own.modeQueries++;
                return success?1:0;
            }catch(error){if(!(error instanceof AccessViolation))throw error;return setError(998);}
        }
        displaySourceName(packet,own) {
            // Pinned NtUserDisplayConfigGetDeviceInfo returns NTSTATUS; the
            // original USER32 wrapper converts it to a Win32 error itself.
            // This name describes our configured virtual source, not a host
            // hardware connector, EDID, monitor path or invented native device.
            const unsuccessful=0xc0000001,m=this.memory;
            if(!packet)return unsuccessful;
            try {
                const prefix=new DataView(cell(m,packet,8).buffer),type=prefix.getUint32(0,true),size=prefix.getUint32(4,true);
                if(size<20)return unsuccessful;
                if(type!==1||size<84)return W.NT.INVALID_PARAMETER;
                const header=new DataView(cell(m,packet,20).buffer);
                if(own.topologyLuid===null||header.getBigUint64(8,true)!==own.topologyLuid||header.getUint32(16,true)!==0)
                    return unsuccessful;
                const name='\\\\.\\DISPLAY1\0',bytes=new Uint8Array(name.length*2),v=new DataView(bytes.buffer);
                for(let i=0;i<name.length;i++)v.setUint16(i*2,name.charCodeAt(i),true);
                cell(m,packet+20n,bytes.length,E.WRITE);
                // As in Wine's asciiz_to_unicode, only the string through its
                // NUL is published. Header, padding and unused name tail stay.
                m.writeLoader(packet+20n,bytes);own.topologyNameQueries++;return W.NT.SUCCESS;
            }catch(error){if(!(error instanceof AccessViolation))throw error;return W.NT.ACCESS_VIOLATION;}
        }
        displayConfiguration(number,args,own) {
            // This is the existing virtual desktop's one source/target, bound
            // to the LUID actually opened by DXGI. Its nominal 60 Hz mode is
            // configuration metadata, never a measured GPU rate or game FPS.
            const flags=Number(args[0]&0xffffffffn),retrieve=flags&7,virtual=!!(flags&16),modeCount=virtual?3:2,
                outputs=[],m=this.memory;
            if(![1,2,4].includes(retrieve)||(flags&~0x17))return 87;
            if(retrieve===4)return 50; // No persistent CCD database in this mode.
            if(!args[1]||!args[number===IDS.displayConfigSizes?2:3])return 87;
            const add=(address,size)=>{
                cell(m,address,size,E.WRITE);
                if(outputs.some(r=>address<r.address+BigInt(r.size)&&r.address<address+BigInt(size)))return false;
                outputs.push({address,size});return true;
            },put32=(address,value)=>{const bytes=new Uint8Array(4);new DataView(bytes.buffer).setUint32(0,value,true);m.writeLoader(address,bytes);};
            try {
                if(number===IDS.displayConfigSizes) {
                    if(!add(args[1],4)||!add(args[2],4))return 87;
                    put32(args[1],1);put32(args[2],modeCount);return 0;
                }
                if(!args[2]||!args[4]||args[5])return 87;
                const paths=new DataView(cell(m,args[1],4).buffer).getUint32(0,true),
                    modes=new DataView(cell(m,args[3],4).buffer).getUint32(0,true);
                if(!paths||!modes)return 87;
                if(paths<1||modes<modeCount)return 122;
                if(own.topologyLuid===null)return 31; // No identified adapter yet.
                if(!add(args[1],4)||!add(args[3],4)||!add(args[2],72)||!add(args[4],modeCount*64))return 87;
                const path=new Uint8Array(72),pv=new DataView(path.buffer),mode=new Uint8Array(modeCount*64),mv=new DataView(mode.buffer),
                    {width,height}=own.display,luid=own.topologyLuid;
                pv.setBigUint64(0,luid,true);pv.setUint32(12,virtual?0xffff:0,true);pv.setUint32(16,1,true);
                pv.setBigUint64(20,luid,true);pv.setUint32(32,virtual?0x10002:1,true);
                pv.setInt32(36,-1,true);pv.setUint32(40,1,true);pv.setUint32(44,1,true);
                pv.setUint32(48,60,true);pv.setUint32(52,1,true);pv.setUint32(56,1,true);
                pv.setUint32(60,1,true);pv.setUint32(64,1,true);pv.setUint32(68,virtual?9:1,true);
                for(let i=0;i<modeCount;i++){mv.setUint32(i*64,i+1,true);mv.setBigUint64(i*64+8,luid,true);}
                mv.setUint32(16,width,true);mv.setUint32(20,height,true);mv.setUint32(24,4,true);
                mv.setBigUint64(80,BigInt(width)*BigInt(height)*60n,true);
                mv.setUint32(88,width*60,true);mv.setUint32(92,1,true);mv.setUint32(96,60,true);mv.setUint32(100,1,true);
                for(const offset of [104,112]){mv.setUint32(offset,width,true);mv.setUint32(offset+4,height,true);}
                mv.setUint32(120,255,true);mv.setUint32(124,1,true);
                if(virtual){mv.setInt32(144,width,true);mv.setInt32(148,height,true);
                    for(const offset of [152,168]){mv.setInt32(offset+8,width,true);mv.setInt32(offset+12,height,true);}}
                m.writeLoader(args[2],path);m.writeLoader(args[4],mode);put32(args[1],1);put32(args[3],modeCount);
                own.topologyQueries++;return 0;
            }catch(error){if(!(error instanceof AccessViolation))throw error;return 998;}
        }
        call(wineGate=null) {
            const own=privateState.get(this);if(own.closed)throw Error('Virtual USER provider is closed');
            return this.channel.local(state=> {
                const number=Number(state.registers[0]&0xffffffffn),count=counts.get(number);
                if(count===undefined)throw Error('Unsupported virtual USER syscall '+number.toString(16));
                const {args}=W.ntArguments(this.memory,count,wineGate);let result;
                if(number===IDS.getDoubleClickTime) {
                    // Pinned Wine's unmodified DoubleClickSpeed default. This
                    // zero-argument settings query neither reads input state
                    // nor changes LastError; mutable registry settings are a
                    // separate capability.
                    result=500;
                } else if(number===IDS.systemParameters||number===IDS.systemParametersForDpi) {
                    result=this.systemParameters(number,args,state,own);
                } else if(number===IDS.callTwoParam) {
                    result=this.monitorCall(args,state,own);
                } else if(number===IDS.enumDisplaySettings) {
                    result=this.enumDisplaySettings(args,state,own);
                } else if(number===IDS.displayConfigDeviceInfo) {
                    result=this.displaySourceName(args[0],own);
                } else if(number===IDS.displayConfigSizes||number===IDS.queryDisplayConfig) {
                    result=this.displayConfiguration(number,args,own);
                } else if(number===IDS.getCursorInfo) {
                    // Exact pinned input.c fallback when get_shared_input
                    // fails and no desktop cursor-position provider exists:
                    // NULL cursor, CURSOR_SHOWING, position left untouched.
                    // Wine ignores cbSize and still returns TRUE; this is not
                    // an available input/cursor-position provider.
                    result=0;
                    if(args[0]) {
                        try {
                            cell(this.memory,args[0]+4n,12,E.WRITE);
                            const bytes=new Uint8Array(12);new DataView(bytes.buffer).setUint32(0,1,true);
                            this.memory.writeLoader(args[0]+4n,bytes);own.cursorInfoFallbacks++;result=1;
                        } catch(error) {
                            if(!(error instanceof AccessViolation))throw error;
                            if(!state.gsBase)throw new AccessViolation();
                            const destination=state.gsBase+0x68n;cell(this.memory,destination,4,E.WRITE);
                            const bytes=new Uint8Array(4);new DataView(bytes.buffer).setUint32(0,998,true);
                            this.memory.writeLoader(destination,bytes);
                        }
                    }
                } else if(number===IDS.getCursorPos) {
                    // Pinned Wine returns FALSE when no shared desktop cursor
                    // position is available, without writing the POINT.
                    result=0;
                } else if(number===IDS.setWindowsHook || number===IDS.unhookWindowsHook || number===IDS.unhookWindowsHookEx) {
                    // There is no native-input/hook-dispatch provider in this
                    // virtual desktop. Report a real Win32 failure, never a
                    // dummy HHOOK, successful registration or swallowed fatal
                    // guest exception. Original USER32 decides its fallback.
                    let error=1404; // ERROR_INVALID_HOOK_HANDLE: no owned hooks.
                    if(number===IDS.setWindowsHook) {
                        const id=Number(BigInt.asIntN(32,args[3])),tid=Number(args[2]&0xffffffffn);
                        error=!args[4]?1427:tid&&[0,1,7,13,14].includes(id)?1429:
                            !tid&&[0,1].includes(id)?5:
                            !tid&&id!==13&&id!==14&&!args[0]?1428:
                            id< -1||id>14?1426:120;
                    }
                    // Preflight the actual per-thread LastError destination
                    // before publishing either diagnostics or the BOOL result.
                    if(!state.gsBase)throw new AccessViolation();
                    const destination=state.gsBase+0x68n;cell(this.memory,destination,4,E.WRITE);
                    const bytes=new Uint8Array(4);new DataView(bytes.buffer).setUint32(0,error,true);
                    this.memory.writeLoader(destination,bytes);own.hookRejections++;result=0;
                } else if(number===IDS.modifyStartupFlags) {
                    // Pinned Wine owns a process-local cached DWORD, separate
                    // from PEB ProcessParameters. Flags outside the mask are
                    // still ORed in by set_startup_info_flags(). This local
                    // service runs without a yield, preserving its atomicity.
                    own.startupFlags=((own.startupFlags&~Number(args[0]&0xffffffffn))|Number(args[1]&0xffffffffn))>>>0;
                    result=1;
                } else if(number===IDS.findCursorIcon) {
                    // Pinned Wine enumerates icon_cache and reads the module
                    // descriptor only when an entry exists. This provider has
                    // no cursor/icon allocation path, so its real inventory is
                    // empty: an ordinary cache miss, not a created icon. The
                    // original loader must still create any required bitmap.
                    result=0;
                } else if(number===IDS.callOneParam) {
                    const code=Number(args[1]&0xffffffffn);
                    if(code===6){const index=Number(args[0]&0xffffffffn);result=SYSTEM_COLORS[index]??0;
                    }else if(code===9){
                        // Pinned Wine's icon size is MulDiv(32,systemDpi,96).
                        // Cursor sizes select its actual 32/48/64 buckets;
                        // these metrics do not claim cursor/icon rendering.
                        if(!state.gsBase)throw new AccessViolation();
                        const threadContext=new DataView(cell(this.memory,state.gsBase+0x830n,4).buffer).getUint32(0,true),
                            context=threadContext||own.dpiContext||UNAWARE;
                        if(!validContext(context,own.display.dpi))throw Error('Invalid saved USER thread DPI context');
                        const awareness=context&15,systemDpi=awareness===0?96:own.display.dpi,threadDpi=awareness===2?0:systemDpi,
                            width=threadDpi?Math.round(own.display.width*threadDpi/own.display.dpi):own.display.width,
                            height=threadDpi?Math.round(own.display.height*threadDpi/own.display.dpi):own.display.height,
                            icon=Math.round(32*systemDpi/96),cursor=icon>=64?64:icon>=48?48:32,
                            index=Number(args[0]&0xffffffffn),metrics=new Map([[0,width],[1,height],
                                [5,1],[6,1],[7,3],[8,3],[11,icon],[12,icon],[13,cursor],[14,cursor],
                                [76,0],[77,0],[78,width],[79,height],[80,1],[81,1]]);
                        if(!metrics.has(index))throw Error('Unsupported configured USER system metric '+index);
                        result=metrics.get(index);
                    }else if(code===5){
                        try{
                            cell(this.memory,args[0],16,E.WRITE);const bytes=new Uint8Array(16),v=new DataView(bytes.buffer);
                            v.setInt32(8,own.display.width,true);v.setInt32(12,own.display.height,true);
                            this.memory.writeLoader(args[0],bytes);result=1;
                        }catch(error){if(!(error instanceof AccessViolation))throw error;
                            const destination=state.gsBase+0x68n;if(!state.gsBase)throw new AccessViolation();cell(this.memory,destination,4,E.WRITE);
                            const bytes=new Uint8Array(4);new DataView(bytes.buffer).setUint32(0,998,true);this.memory.writeLoader(destination,bytes);result=0;
                        }
                    }else if(code===12){
                        if(!state.gsBase)throw new AccessViolation();
                        const context=Number(args[0]&0xffffffffn),at=state.gsBase+0x830n;
                        if(!validContext(context,own.display.dpi)){
                            const destination=state.gsBase+0x68n;cell(this.memory,destination,4,E.WRITE);
                            const bytes=new Uint8Array(4);new DataView(bytes.buffer).setUint32(0,87,true);this.memory.writeLoader(destination,bytes);result=0;
                        }else{
                            const old=new DataView(cell(this.memory,at,4).buffer).getUint32(0,true);cell(this.memory,at,4,E.WRITE);
                            const bytes=new Uint8Array(4);new DataView(bytes.buffer).setUint32(0,(context&0x80000000)?0:context,true);
                            this.memory.writeLoader(at,bytes);result=old||((own.dpiContext||UNAWARE)|0x80000000)>>>0;
                        }
                    }else throw Error('Unsupported Wine NtUserCallOneParam code '+code);
                } else if(number===IDS.callNoParam) {
                    // Wine-private NtUserExitingThread=7 / NtUserThreadDetach=8
                    // return ULONG_PTR zero. Fail unsupported/faulting inputs
                    // explicitly, never expose a positive NTSTATUS as success.
                    const code=Number(args[0]&0xffffffffn);
                    if(code===1){
                        // Pinned Wine measures the 52-character lower/upper
                        // alphabet with its default desktop font, computes
                        // (extent.cx / 26 + 1) / 2 using integer arithmetic,
                        // then scales both dimensions from 96 DPI. If no
                        // font/extent provider exists, its cx/cy remain zero.
                        // Never invent positive metrics for an absent font.
                        const font=own.dialogFont,scale=n=>Math.floor((n*own.display.dpi+48)/96)&0xffff;
                        const x=font?Math.floor((Math.floor(font.alphabetWidth/26)+1)/2):0,
                            y=font?font.height:0;
                        own.dialogUnitQueries++;result=(scale(x)|(scale(y)<<16))>>>0;
                    }else{
                    if(code!==7 && code!==8)throw Error('Unsupported Wine NtUserCallNoParam code '+code);
                    const thread=threadIdentity(this.memory,state,own,code===8);
                    if(!own.threadProcess)own.threadProcess={processId:thread.processId,peb:thread.peb};
                    if(!own.threads.has(thread.teb))own.threads.set(thread.teb,thread);
                    if(code===7) {
                        own.threadExitCalls++;thread.exiting=true;
                        if(!thread.exitMarked){thread.exitMarked=true;own.threadExitMarks++;}
                    } else {
                        own.threadDetachCalls++;thread.exiting=false;
                        if(!thread.detached){thread.detached=true;own.threadDetaches++;}
                    }
                    result=0;
                    }
                } else if(number===IDS.initializeClientPfnArrays) {
                    if(args[3]!==own.user32Base)result=W.NT.INVALID_PARAMETER;
                    else try {
                        // Snapshot every input and validate all callbacks
                        // before publishing any of the provider-owned state.
                        cell(this.memory,own.user32Base,1);
                        const registration=Object.freeze({ansi:callbacks(this.memory,args[0],PROCS),
                            unicode:callbacks(this.memory,args[1],PROCS),workers:callbacks(this.memory,args[2],WORKERS)});
                        let session=own.session;
                        if(!session) {
                            const initial=startup(this.memory,state);
                            session=freeze({kind:'virtual-user-session',startup:initial,
                                windowStation:{name:'WinSta0',visible:true,desktop:{name:'Default',display:own.display}},
                                classes:[{name:'#32769',style:8,procedureIndex:3,backgroundBrush:2},
                                    {name:'Message',style:0,procedureIndex:1,backgroundBrush:0}]});
                        }
                        own.registration=registration;own.registrations++;
                        if(!own.session){own.session=session;own.startupFlags=session.startup.flags;own.initializations++;}
                        result=W.NT.SUCCESS;
                    } catch(error) {if(!(error instanceof AccessViolation))throw error;result=W.NT.ACCESS_VIOLATION;}
                } else if(number===IDS.openAdapterFromLuid || number===IDS.closeAdapter) {
                    if(!args[0])result=W.NT.INVALID_PARAMETER;
                    else try {
                        if(number===IDS.openAdapterFromLuid) {
                            const luid=u64(cell(this.memory,args[0],8));cell(this.memory,args[0]+8n,4,E.WRITE);
                            // Pinned Wine owns an adapter object even when no
                            // Vulkan device is present. This is its bounded
                            // handle lifecycle, not a claimed GPU resource.
                            if(own.adapters.size>=16 || nextAdapter>0xffff)result=0xc000009a;
                            else {
                                const handle=0x50440000+nextAdapter,bytes=new Uint8Array(4);
                                new DataView(bytes.buffer).setUint32(0,handle,true);this.memory.writeLoader(args[0]+8n,bytes);
                                nextAdapter++;own.adapters.set(handle,luid);own.adapterAllocations++;
                                if(own.topologyLuid===null)own.topologyLuid=luid;result=W.NT.SUCCESS;
                            }
                        } else {
                            const handle=new DataView(cell(this.memory,args[0],4).buffer).getUint32(0,true);
                            if(!own.adapters.has(handle))result=W.NT.INVALID_PARAMETER;
                            else {own.adapters.delete(handle);own.adapterCloses++;result=W.NT.SUCCESS;}
                        }
                    } catch(error){if(!(error instanceof AccessViolation))throw error;result=W.NT.ACCESS_VIOLATION;}
                } else if(number===IDS.createDevice || number===IDS.destroyDevice) {
                    if(!args[0])result=W.NT.INVALID_PARAMETER;
                    else try {
                        if(number===IDS.createDevice) {
                            // Pinned AMD64 D3DKMT_CREATEDEVICE has size 64, but
                            // Wine reads only hAdapter@0 and Flags@8 and writes
                            // the DWORD hDevice@12. Unused pointers and output
                            // bytes do not acquire an artificial READ contract.
                            const adapter=new DataView(cell(this.memory,args[0],4).buffer).getUint32(0,true),
                                flags=new DataView(cell(this.memory,args[0]+8n,4).buffer).getUint32(0,true);
                            cell(this.memory,args[0]+12n,4,E.WRITE);
                            if(!own.adapters.has(adapter))result=W.NT.INVALID_PARAMETER;
                            else if(own.devices.size>=16 || nextDevice>0xffff)result=0xc000009a;
                            else {
                                // Device objects are independent Wine handle
                                // records. Closing the adapter does not destroy
                                // them; no native GPU resource is fabricated.
                                const handle=0xd3d00000+nextDevice,bytes=new Uint8Array(4);
                                new DataView(bytes.buffer).setUint32(0,handle,true);
                                this.memory.writeLoader(args[0]+12n,bytes);
                                nextDevice++;own.devices.set(handle,{adapter,flags});own.deviceAllocations++;
                                // Wine logs unsupported flag bits 0..2 and
                                // otherwise ignores all flags. Record this
                                // faithfully without claiming VSync, legacy
                                // command buffers or GPU timeout configuration.
                                result=W.NT.SUCCESS;
                            }
                        } else {
                            const handle=new DataView(cell(this.memory,args[0],4).buffer).getUint32(0,true);
                            if(!own.devices.has(handle))result=W.NT.INVALID_PARAMETER;
                            else {own.devices.delete(handle);own.deviceDestroys++;result=W.NT.SUCCESS;}
                        }
                    } catch(error){if(!(error instanceof AccessViolation))throw error;result=W.NT.ACCESS_VIOLATION;}
                } else if(number===IDS.getSystemDpiForProcess) {
                    result=!args[0] || args[0]===CURRENT_PROCESS?own.display.dpi:0;
                } else if(number===IDS.getProcessDpiAwarenessContext) {
                    result=!args[0] || args[0]===CURRENT_PROCESS?(own.dpiContext||UNAWARE):UNAWARE;
                } else {
                    const context=Number(args[0]&0xffffffffn),error=!validContext(context,own.display.dpi)?87:own.dpiContext?5:0;
                    if(error) {
                        // BOOL failures must remain zero. An inaccessible TEB
                        // is an explicit host fault, never a positive NTSTATUS
                        // accidentally interpreted by USER32 as TRUE.
                        if(!state.gsBase)throw new AccessViolation();
                        const destination=state.gsBase+0x68n;cell(this.memory,destination,4,E.WRITE);
                        const bytes=new Uint8Array(4);new DataView(bytes.buffer).setUint32(0,error,true);
                        this.memory.writeLoader(destination,bytes);result=0;
                    } else {own.dpiContext=context;result=1;}
                }
                own.calls++;own.lastCall=freeze({number,result,kind:wineGate===null?'syscall':'wine-nt'});
                return result;
            },{wineGate});
        }
        stats() {
            const own=privateState.get(this),r=own.registration;
            // Detached immutable snapshots: callers cannot mutate callback
            // ownership, the configured desktop, or later registrations.
            return freeze({token:hex(TOKEN),user32Base:hex(own.user32Base),closed:own.closed,
                initializations:own.initializations,registrations:own.registrations,calls:own.calls,
                dpiContext:own.dpiContext,startupFlags:own.startupFlags,display:{...own.display,workArea:{...own.display.workArea}},
                dialogBaseUnits:{queries:own.dialogUnitQueries,fontAvailable:!!own.dialogFont,
                    measurement:own.dialogFont?{...own.dialogFont}:null},
                nonClientMetrics:{queries:own.nonClientMetricQueries,virtualTheme:true,fontRasterization:false,mutable:false},
                adjustedWindowRects:own.rectAdjustments,
                session:own.session?{...own.session,startup:{...own.session.startup},
                    windowStation:{...own.session.windowStation,desktop:{name:'Default',display:{...own.display,workArea:{...own.display.workArea}}}},
                    classes:own.session.classes.map(c=>({...c}))}:null,
                callbacks:r?{ansi:r.ansi.map(hex),unicode:r.unicode.map(hex),workers:r.workers.map(hex)}:null,
                lastCall:own.lastCall?{...own.lastCall}:null,
                adapters:[...own.adapters].map(([handle,luid])=>({handle,luid:hex(luid)})),
                adapterAllocations:own.adapterAllocations,adapterCloses:own.adapterCloses,
                displayTopology:{adapterLuid:own.topologyLuid===null?null:hex(own.topologyLuid),queries:own.topologyQueries,sourceNameQueries:own.topologyNameQueries,modeQueries:own.modeQueries,
                    monitorHandle:own.monitorHandle,monitorQueries:own.monitorQueries,monitorInfoQueries:own.monitorInfoQueries,
                    sourceId:0,targetId:0,nominalRefreshHz:60,virtual:true,measuredFrameRate:false},
                devices:[...own.devices].map(([handle,device])=>({handle,adapter:device.adapter,
                    flags:device.flags,ignoredFlags:device.flags,nativeGPUResource:false})),
                deviceAllocations:own.deviceAllocations,deviceDestroys:own.deviceDestroys,deviceDisposals:own.deviceDisposals,
                threads:[...own.threads.values()].map(t=>({teb:hex(t.teb),processId:hex(t.processId),threadId:hex(t.threadId),
                    exitMarked:t.exitMarked,exiting:t.exiting,detached:t.detached})),
                threadExitCalls:own.threadExitCalls,threadDetachCalls:own.threadDetachCalls,
                threadExitMarks:own.threadExitMarks,threadDetaches:own.threadDetaches,threadDisposals:own.threadDisposals,
                threadLifecycleOnly:true,threadWindowsOrQueues:false,
                deviceFlagsIgnored:true,nativeDeviceResources:false,sharedCursorIcons:own.cursorInventory?.sharedIconCount()||0,
                nativeUnixInitialization:false,windowRendering:false,
                cursor:{inputAvailable:false,positionAvailable:false,infoFallbacks:own.cursorInfoFallbacks},
                hooks:{available:false,owned:0,rejectedCalls:own.hookRejections,registrationError:120}});
        }
        close() {
            this.memory.assertMutable();const own=privateState.get(this);
            own.closed=true;own.registration=null;own.session=null;own.dpiContext=0;own.startupFlags=0;own.adapters.clear();own.topologyLuid=null;
            own.deviceDisposals+=own.devices.size;own.devices.clear();
            own.threadDisposals+=own.threads.size;own.threads.clear();own.threadProcess=null;
            own.cursorInventory=null;own.monitorHandle=0;
        }
    }
    return Object.freeze({UserServices,TOKEN,IDS,supports});
});
