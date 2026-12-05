// SPDX-License-Identifier: GPL-2.0-or-later
// Bounded top-level Unicode windows for the pinned Wine Win32u ABI.
// Original USER32 owns WNDPROC calls/marshalling via KernelCallbackTable[4].
// This is window state and same-thread messaging, not native presentation.
(function(root,factory) {
    const node=typeof module==='object'&&module.exports;
    const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,
        node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsWindows=api;
})(globalThis,function(E,W) {
    'use strict';
    const IDS=Object.freeze({registerClass:0x14eb,classInfo:0x13d8,unregisterClass:0x15df,atomName:0x13d1,
        createWindow:0x136b,destroyWindow:0x1384,messageCall:0x14b5,callHwnd:0x1332,
        callHwndParam:0x1336,setWindowLong:0x15a3,setWindowLongPtr:0x15a4,
        getLayered:0x1416,setLayered:0x1566,setFocus:0x1557,
        getForeground:0x13fa,guiThread:0x13fb,getThreadState:0x144e,
        registerRawInput:0x14fa,registeredRawInput:0x1442,rawInputDeviceList:0x1440,
        rawInputDeviceInfo:0x143f,rawInputData:0x143e,rawInputBuffer:0x143d,
        keyboardLayout:0x1411,keyboardLayoutList:0x1412,keyboardLayoutName:0x1413,
        keyboardState:0x1414,keyState:0x1410,asyncKeyState:0x13d0,keyNameText:0x140f,
        showWindow:0x15bd,redrawWindow:0x14e9,postMessage:0x14d0,peekMessage:0x14ca}),
        COUNTS=new Map([[IDS.registerClass,7],[IDS.classInfo,5],[IDS.unregisterClass,3],[IDS.atomName,2],
            [IDS.createWindow,17],[IDS.destroyWindow,1],[IDS.messageCall,7],[IDS.callHwnd,2],
            [IDS.callHwndParam,3],[IDS.setWindowLong,4],[IDS.setWindowLongPtr,4],
            [IDS.getLayered,4],[IDS.setLayered,4],[IDS.setFocus,1],
            [IDS.getForeground,0],[IDS.guiThread,2],[IDS.getThreadState,1],
            [IDS.registerRawInput,3],[IDS.registeredRawInput,3],[IDS.rawInputDeviceList,3],
            [IDS.rawInputDeviceInfo,4],[IDS.rawInputData,5],[IDS.rawInputBuffer,3],
            [IDS.keyboardLayout,1],[IDS.keyboardLayoutList,2],[IDS.keyboardLayoutName,1],
            [IDS.keyboardState,1],[IDS.keyState,1],[IDS.asyncKeyState,1],[IDS.keyNameText,3],
            [IDS.showWindow,2],[IDS.redrawWindow,4],[IDS.postMessage,4],[IDS.peekMessage,5]]),
        privateState=new WeakMap();let nextWindow=0x55400080;
    // Wine win32u/input.c's kbdus_tables fallback when no keyboard layout
    // driver is installed. These describe key names, not input events.
    const keyNames=Object.freeze({
        0x01:'Esc',0x0e:'Backspace',0x0f:'Tab',0x1c:'Enter',0x1d:'Ctrl',
        0x2a:'Shift',0x36:'Right Shift',0x37:'Num *',0x38:'Alt',0x39:'Space',0x3a:'Caps Lock',
        0x3b:'F1',0x3c:'F2',0x3d:'F3',0x3e:'F4',0x3f:'F5',0x40:'F6',0x41:'F7',0x42:'F8',0x43:'F9',0x44:'F10',
        0x45:'Pause',0x46:'Scroll Lock',0x47:'Num 7',0x48:'Num 8',0x49:'Num 9',0x4a:'Num -',
        0x4b:'Num 4',0x4c:'Num 5',0x4d:'Num 6',0x4e:'Num +',0x4f:'Num 1',0x50:'Num 2',
        0x51:'Num 3',0x52:'Num 0',0x53:'Num Del',0x54:'Sys Req',0x57:'F11',0x58:'F12',
        0x7c:'F13',0x7d:'F14',0x7e:'F15',0x7f:'F16',0x80:'F17',0x81:'F18',0x82:'F19',
        0x83:'F20',0x84:'F21',0x85:'F22',0x86:'F23',0x87:'F24',
        0x11c:'Num Enter',0x11d:'Right Ctrl',0x135:'Num /',0x137:'Prnt Scrn',0x138:'Right Alt',
        0x145:'Num Lock',0x146:'Break',0x147:'Home',0x148:'Up',0x149:'Page Up',0x14b:'Left',
        0x14d:'Right',0x14f:'End',0x150:'Down',0x151:'Page Down',0x152:'Insert',0x153:'Delete',
        0x154:'<00>',0x156:'Help',0x15b:'Left Windows',0x15c:'Right Windows',0x15d:'Application'
    });
    const keyCharacters=(()=>{
        const result={0x01:'\u001b',0x0e:'\b',0x0f:'\t',0x1c:'\r',0x37:'*',0x39:' ',0x4a:'-',0x4e:'+',0x56:'\\',0x7c:'\t'};
        for(const [start,row] of [[0x02,'1234567890-='],[0x10,'QWERTYUIOP[]'],[0x1e,"ASDFGHJKL;'`"],[0x2b,'\\ZXCVBNM,./']])
            for(let i=0;i<row.length;i++)result[start+i]=row[i];
        return Object.freeze(result);
    })();
    class UserFailure extends Error {constructor(error){super('USER window error '+error);this.error=error;}}
    const fail=error=>{throw new UserFailure(error);},u32=n=>Number(n&0xffffffffn),i32=n=>Number(BigInt.asIntN(32,n)),
        view=b=>new DataView(b.buffer,b.byteOffset,b.byteLength),word=(b,offset=0)=>view(b).getBigUint64(offset,true);
    function cell(m,a,n,permission=E.READ) {
        try {if(!a||a<0n||a+BigInt(n)>1n<<64n)fail(998);return m.read(a,n,permission);}
        catch(e){if(e instanceof UserFailure)throw e;fail(998);}
    }
    function name(m,a) {
        const d=view(cell(m,a,16)),length=d.getUint16(0,true),maximum=d.getUint16(2,true),buffer=d.getBigUint64(8,true);
        if(buffer&&buffer<=0xffffn&&!length)return {atom:Number(buffer),text:[],key:null};
        if(length%2||maximum<length||length>510||(!buffer&&length))fail(87);
        const bytes=length?cell(m,buffer,length):new Uint8Array(),v=view(bytes),text=[];
        for(let i=0;i<length;i+=2)text.push(v.getUint16(i,true));
        return {atom:0,text,key:String.fromCharCode(...text).toLowerCase()};
    }
    class WindowServices {
        constructor(process) {
            if(!process?.user||!process.userCallbacks||process.windows||process.busy||process.state!=='prepared')
                throw Error('Idle Wine USER process with callbacks required for windows');
            const rawOriginal=process.service,original=rawOriginal.bind(process),own={p:process,classes:new Map(),windows:new Map(),messages:[],
                atom:0xc000,atomNameQueries:0,focusRejections:0,inputQueries:0,rawInput:new Map(),rawInputCalls:0,
                keyboardLayoutQueries:0,emptyKeyStateQueries:0,keyNameQueries:0,
                calls:0,created:0,destroyed:0,callbacks:0,disposals:0,closed:false,original};
            own.rawOriginal=rawOriginal;
            this.memory=process.memory;this.channel=new E.HostCallChannel(this.memory);privateState.set(this,own);
            own.wrapper=gate=>this.supports(Number(this.memory.state().registers[0]&0xffffffffn))?this.call(gate):original(gate);
            process.service=own.wrapper;process.windows=this;
        }
        supports(number){return !privateState.get(this).closed&&COUNTS.has(number);}
        canRetireThread(thread) {
            const own=privateState.get(this);
            return !own.closed&&thread.state==='exited'&&![...own.windows.values()].some(w=>w.teb===thread.teb);
        }
        classRecord(a,instance) {
            const own=privateState.get(this),n=name(this.memory,a);
            for(const c of own.classes.values())if((n.atom?c.atom===n.atom:c.key===n.key)&&(!instance||c.instance===instance))return c;
            fail(1411);
        }
        window(handle) {const w=privateState.get(this).windows.get(handle);if(!w)fail(1400);return w;}
        current(w) {
            const own=privateState.get(this),t=own.p.scheduler?.current;
            if(!t||this.memory.state().gsBase!==t.teb||w&&w.teb!==t.teb)fail(5);return t;
        }
        write(a,bytes) {cell(this.memory,a,bytes.length,E.WRITE);this.memory.writeLoader(a,bytes);}
        keyName(a) {
            const own=privateState.get(this),lparam=u32(a[0]),size=i32(a[2]);own.keyNameQueries++;
            if(!a[1]||!size)return 0n;
            // Bound invalid sizes and the unknown-key size-one case rather
            // than reproducing the C fallback's negative/uninitialized length.
            if(size<0)fail(87);
            let code=(lparam>>>16)&0x1ff;
            if(lparam&0x2000000) {
                if(code===0x36)code=0x2a;
                else if(code===0x11d)code=0x1d;
                else if(code===0x138)code=0x38;
            }
            // Wine's unnamed-key path maps the low eight scan-code bits even
            // when the extended bit is set, then returns an uppercase letter
            // or unshifted US character. No alternate layout driver is bound.
            const text=(keyNames[code]??keyCharacters[code&0xff]??'').slice(0,size-1),
                bytes=new Uint8Array((text.length+1)*2),v=view(bytes);
            for(let i=0;i<text.length;i++)v.setUint16(i*2,text.charCodeAt(i),true);
            this.write(a[1],bytes);return BigInt(text.length);
        }
        keyboardQuery(number,a) {
            const own=privateState.get(this);
            if(number===IDS.keyState||number===IDS.asyncKeyState) {
                own.emptyKeyStateQueries++;return 0n;
            }
            if(number===IDS.keyboardState) {
                // No input queue or desktop keyboard state provider is bound.
                // Wine's failed shared-input lookup yields an all-up snapshot.
                this.write(a[0],new Uint8Array(256));own.emptyKeyStateQueries++;return 1n;
            }
            const locale=own.p.startup?.locale??0x409;
            if(!Number.isInteger(locale)||locale<0||locale>0xffffffff)throw Error('Invalid configured USER locale');
            const language=locale&0xffff,layout=BigInt(language)*0x10001n;
            // Pinned Wine's unmodified fallback derives the current layout
            // from NtQueryDefaultLocale and ignores foreign thread IDs. This
            // is language metadata, not a keyboard translation/delivery engine.
            if(number===IDS.keyboardLayout){own.keyboardLayoutQueries++;return layout;}
            if(number===IDS.keyboardLayoutList) {
                // With no installed alternative layouts, the locale fallback
                // contributes exactly one HKL, including Wine's negative-size
                // fallback behavior. Zero size or NULL asks only for its count.
                if(i32(a[0])&&a[1])this.write(a[1],W.wordBytes(layout));
                own.keyboardLayoutQueries++;return 1n;
            }
            const text=language.toString(16).toUpperCase().padStart(8,'0'),bytes=new Uint8Array(18),v=view(bytes);
            for(let i=0;i<text.length;i++)v.setUint16(i*2,text.charCodeAt(i),true);
            this.write(a[0],bytes);own.keyboardLayoutQueries++;return 1n;
        }
        rawInput(number,a) {
            const own=privateState.get(this),m=this.memory,putCount=(address,count)=>{
                const b=new Uint8Array(4);view(b).setUint32(0,count,true);this.write(address,b);
            };
            own.rawInputCalls++;
            if(number===IDS.registerRawInput) {
                if(u32(a[2])!==16)fail(87);
                const count=u32(a[1]);if(count>256)fail(8);
                const bytes=count?cell(m,a[0],count*16):new Uint8Array(),v=view(bytes),records=[];
                for(let i=0;i<count;i++) {
                    const at=i*16,page=v.getUint16(at,true),usage=v.getUint16(at+2,true),
                        flags=v.getUint32(at+4,true),target=v.getBigUint64(at+8,true);
                    if((flags&0x100)&&!target || (flags&1)&&target)fail(87);
                    records.push({page,usage,flags,target});
                }
                // Registration is process-owned policy, not device discovery
                // or event delivery. Wine stores unvalidated HWNDs and flag
                // bits, keyed by usage page/usage; an absent remove is valid.
                // Validate the entire input before publishing any replacement.
                const next=new Map(own.rawInput);
                for(const record of records) {
                    const key=record.page*65536+record.usage;
                    if(record.flags&1)next.delete(key);else next.set(key,record);
                }
                if(next.size>256)fail(8);
                own.rawInput=next;return 1n;
            }
            if(number===IDS.registeredRawInput) {
                if(u32(a[2])!==16||!a[1])fail(87);
                const capacity=view(cell(m,a[1],4)).getUint32(0,true),count=own.rawInput.size;
                if(a[0]&&!capacity)fail(87);
                cell(m,a[1],4,E.WRITE);
                if(!a[0]){putCount(a[1],count);return 0n;}
                if(capacity<count){putCount(a[1],count);fail(122);}
                const bytes=new Uint8Array(count*16),v=view(bytes);
                if(count) {
                    cell(m,a[0],bytes.length,E.WRITE);
                    if(a[0]<a[1]+4n&&a[1]<a[0]+BigInt(bytes.length))fail(87);
                    [...own.rawInput.entries()].sort((x,y)=>x[0]-y[0]).forEach(([,r],i)=>{
                        const at=i*16;v.setUint16(at,r.page,true);v.setUint16(at+2,r.usage,true);
                        v.setUint32(at+4,r.flags,true);v.setBigUint64(at+8,r.target,true);
                    });
                }
                putCount(a[1],count);if(count)this.write(a[0],bytes);return BigInt(count);
            }
            // No physical raw-input inventory or WM_INPUT provider is bound.
            // Report its actual empty/invalid-handle state; never manufacture
            // a device, event, foreground owner or successful data read.
            if(number===IDS.rawInputBuffer) {
                if(u32(a[2])!==24||!a[1])fail(87);
                if(a[0])cell(m,a[1],4); // Input capacity is read only with data.
                putCount(a[1],0);return 0n;
            }
            if(number===IDS.rawInputDeviceList) {
                if(u32(a[2])!==16)fail(87);if(!a[1])fail(998);
                if(!a[0])putCount(a[1],0);return 0n;
            }
            if(number===IDS.rawInputDeviceInfo) {
                if(!a[3])fail(998);
                if(![0x20000005,0x20000007,0x2000000b].includes(u32(a[1])))fail(87);
                fail(6);
            }
            fail(6); // GetRawInputData: no thread-owned raw-input event handle.
        }
        async callback(w,msg,wp=0n,lp=0n,packed=null,gate,ansi=false,copyBack=true) {
            this.current(w);const own=privateState.get(this),data=new Uint8Array(packed?80+packed.length:72),v=view(data);
            v.setBigUint64(0,w.class.proc,true);v.setBigUint64(8,w.handle,true);v.setUint32(16,msg,true);
            v.setBigUint64(24,BigInt.asUintN(64,wp),true);v.setBigUint64(32,BigInt.asUintN(64,lp),true);
            // Packed strings are Unicode. Original USER32 performs W->A
            // conversion when the registered destination procedure is ANSI.
            v.setUint32(40,ansi?1:0,true);v.setUint32(44,w.class.ansi?1:0,true);v.setUint32(48,1,true);v.setUint32(52,0x6010,true);
            v.setBigUint64(w.class.ansi?56:64,w.class.proc,true);
            if(packed)data.set(packed,80);
            // Original User32CallWinProc returns its whole packed buffer for
            // every message. Read-only notifications still need that capacity;
            // discard their returned payload instead of applying it to state.
            const expected=packed?8+packed.length:8,
                result=await own.p.userCallbacks.invoke(4,data,expected,{wineGate:gate});
            if(result.status||result.bytes.length!==expected)fail(120);
            own.callbacks++;return {value:word(result.bytes),packed:packed&&copyBack?result.bytes.slice(8):null};
        }
        async setWindowLong(w,a,wide,gate) {
            this.current(w);const own=privateState.get(this),index=i32(a[1]),
                value=wide?a[2]:BigInt.asUintN(64,BigInt.asIntN(32,a[2])),
                result=v=>wide?v:v&0xffffffffn;
            if(index===-21){const old=w.userData;w.userData=value;return result(old);}
            if(index!==-16&&index!==-20){if([-4,-6,-8,-12].includes(index))fail(120);fail(1413);}
            const field=index===-16?'style':'exStyle',payload=new Uint8Array(8),v=view(payload);
            v.setUint32(0,w[field],true);v.setUint32(4,u32(value),true);
            // Real STYLESTRUCT goes through original USER32. Only the
            // WM_STYLECHANGING reply may modify the proposed style; changed
            // notifications carry a read-only snapshot (no copy-back).
            const changing=await this.callback(w,0x7c,BigInt(index),0n,payload,gate);
            if(own.windows.get(w.handle)!==w)return 0n;
            const old=w[field];let next=view(changing.packed).getUint32(4,true);
            const fix=(style,ex)=>((ex&1)||(!(ex&0x20000)&&(style&0x440000))?ex|0x100:ex&~0x100)>>>0;
            if(index===-16){
                if(next&0x40000000)fail(120); // Child/parent transitions unavailable.
                next=(next|0x04000000|(w.style&0x20000000))>>>0;
                w.style=next;w.exStyle=fix(next,w.exStyle);w.visible=!!(next&0x10000000);
            }else{next=fix(w.style,((next&~8)|(w.exStyle&8))>>>0);w.exStyle=next;}
            if(!(w.exStyle&0x80000))w.layered=null;
            v.setUint32(0,old,true);v.setUint32(4,next,true);
            await this.callback(w,0x7d,BigInt(index),0n,payload,gate,false,false);
            return result(BigInt(old));
        }
        createPayload(w) {
            const title=[...w.title,0],className=[...w.class.text,0],b=new Uint8Array(80+2*(title.length+className.length)),v=view(b);
            v.setBigUint64(0,w.cookie,true);v.setBigUint64(8,w.instance,true);
            for(const [at,value] of [[32,w.height],[36,w.width],[40,w.y],[44,w.x],[48,w.style],[72,w.exStyle]])v.setUint32(at,value>>>0,true);
            // Original USER32 unpacks these markers into the inline strings.
            v.setBigUint64(56,1n<<32n,true);v.setBigUint64(64,1n<<32n,true);
            [...title,...className].forEach((c,i)=>v.setUint16(80+i*2,c,true));return b;
        }
        async destroy(w,fully,gate) {
            this.current(w);if(w.destroying)fail(5);w.destroying=true;
            try {if(fully)await this.callback(w,2,0n,0n,null,gate);await this.callback(w,0x82,0n,0n,null,gate);return 1n;}
            finally {const own=privateState.get(this);own.windows.delete(w.handle);own.messages=own.messages.filter(m=>m.window!==w);own.destroyed++;}
        }
        async operate(number,a,gate) {
            const own=privateState.get(this),m=this.memory;
            if(number===IDS.keyNameText)return this.keyName(a);
            if([IDS.keyboardLayout,IDS.keyboardLayoutList,IDS.keyboardLayoutName,IDS.keyboardState,IDS.keyState,IDS.asyncKeyState].includes(number))
                return this.keyboardQuery(number,a);
            if([IDS.registerRawInput,IDS.registeredRawInput,IDS.rawInputDeviceList,IDS.rawInputDeviceInfo,IDS.rawInputData,IDS.rawInputBuffer].includes(number))
                return this.rawInput(number,a);
            if(number===IDS.getForeground){own.inputQueries++;return 0n;}
            if(number===IDS.guiThread){
                // Pinned Wine returns a valid empty GUITHREADINFO when no
                // input queue exists, even for an unknown thread ID. It does
                // not invent an active/focused HWND or change LastError.
                if(view(cell(m,a[1],4)).getUint32(0,true)!==72)fail(87);
                const bytes=new Uint8Array(72);view(bytes).setUint32(0,72,true);
                this.write(a[1],bytes);own.inputQueries++;return 1n;
            }
            if(number===IDS.getThreadState){
                const code=u32(a[0]);if(code>5)throw Error('Unsupported owned input thread-state class '+code);
                own.inputQueries++;return 0n;
            }
            if(number===IDS.setFocus) {
                // These windows have no owned input queue/focus provider.
                // Preserve Wine's early NULL, invalid-window and disabled/
                // minimized outcomes, then report unavailable focus normally.
                // Never fabricate focus state or WM_SETFOCUS/activation events.
                if(!a[0])return 0n;
                const w=this.window(a[0]);this.current(w);
                if(w.style&0x28000000)return 0n;
                own.focusRejections++;fail(120);
            }
            if(number===IDS.atomName) {
                // Pinned win32u/class.c: integral atoms format as #<decimal>;
                // string atoms use the USER class namespace, never NT globals.
                const atom=Number(a[0]&0xffffn);let units;
                if(atom<0xc000){if(!atom)fail(87);units=Array.from('#'+atom,c=>c.charCodeAt(0));}
                else {const c=own.classes.get(atom);if(!c)fail(6);units=c.text;}
                const descriptor=view(cell(m,a[1],16)),maximum=descriptor.getUint16(2,true),buffer=descriptor.getBigUint64(8,true);
                if(maximum<2)fail(122);
                // Length is input-irrelevant and remains unchanged. Odd byte
                // capacities still reserve a whole WCHAR for termination.
                const count=Math.min(units.length,Math.floor((maximum-2)/2)),bytes=new Uint8Array((count+1)*2),v=view(bytes);
                for(let i=0;i<count;i++)v.setUint16(i*2,units[i],true);
                // Preserve this bounded provider's preflight rule: invalid
                // output cannot publish a partial name. Descriptor aliases
                // are outside its contract and cannot corrupt the input.
                cell(m,buffer,bytes.length,E.WRITE);
                if(buffer<a[1]+16n&&a[1]<buffer+BigInt(bytes.length))fail(87);
                this.write(buffer,bytes);own.atomNameQueries++;return BigInt(count);
            }
            if(number===IDS.registerClass) {
                const definition=cell(m,a[0],80),v=view(definition),n=name(m,a[1]);
                if(v.getUint32(0,true)!==80||n.atom||!n.text.length||v.getUint32(16,true)||v.getUint32(20,true)||
                    v.getBigUint64(56,true)||u32(a[4])||u32(a[5])>1||a[6])fail(120);
                const proc=v.getBigUint64(8,true),instance=v.getBigUint64(24,true);cell(m,proc,1,E.EXEC);
                for(const c of own.classes.values())if(c.key===n.key&&c.instance===instance)fail(1410);
                if(own.classes.size>=32||own.atom===0xffff)fail(8);
                const atom=++own.atom;own.classes.set(atom,{atom,definition,proc,instance,ansi:!!u32(a[5]),...n,atom});return BigInt(atom);
            }
            if(number===IDS.classInfo) {
                const c=this.classRecord(a[1],a[0]);if(u32(a[4]))fail(120);
                cell(m,a[2],80,E.WRITE);if(a[3]){cell(m,a[3],24,E.WRITE);if(a[2]<a[3]+24n&&a[3]<a[2]+80n)fail(87);}
                this.write(a[2],c.definition);if(a[3])this.write(a[3],new Uint8Array(24));return BigInt(c.atom);
            }
            if(number===IDS.unregisterClass) {
                const c=this.classRecord(a[0],a[1]);if([...own.windows.values()].some(w=>w.class===c))fail(1412);
                this.write(a[2],new Uint8Array(24));own.classes.delete(c.atom);return 1n;
            }
            if(number===IDS.createWindow) {
                const c=this.classRecord(a[1],a[11]),title=a[3]?name(m,a[3]):{atom:0,text:[]};
                if(title.atom||a[9]||a[10]||u32(a[13])||u32(a[16])>1||(a[4]&0x40000000n))fail(120);
                const [x,y,width,height]=a.slice(5,9).map(i32),style=u32(a[4]);
                // Default coordinates, child windows and custom decorations
                // require their own semantics; never guess their dimensions.
                if(width<1||height<1||width>16384||height>16384||Math.abs(x)>16384||Math.abs(y)>16384)fail(120);
                if(own.windows.size>=32||nextWindow>0x5ffffffc)fail(8);
                const t=this.current(),w={handle:BigInt(nextWindow),class:c,title:title.text,teb:t.teb,
                    instance:a[14]||a[11],cookie:a[12],style,exStyle:u32(a[0]),userData:0n,layered:null,inputContext:0n,x,y,width,height,visible:false,destroying:false};
                nextWindow+=4;own.windows.set(w.handle,w);let complete=false;
                try {
                    if(!(await this.callback(w,0x81,0n,0n,this.createPayload(w),gate)).value){if(own.windows.has(w.handle))await this.destroy(w,false,gate);return 0n;}
                    if(!own.windows.has(w.handle))return 0n;
                    const rect=new Uint8Array(16),rv=view(rect);[x,y,x+width,y+height].forEach((v,i)=>rv.setInt32(i*4,v,true));
                    const calculated=await this.callback(w,0x83,0n,0n,rect,gate);if(!own.windows.has(w.handle))return 0n;
                    if(!calculated.packed.every((v,i)=>v===rect[i])){await this.destroy(w,false,gate);fail(120);}
                    if(BigInt.asIntN(64,(await this.callback(w,1,0n,0n,this.createPayload(w),gate)).value)===-1n){if(own.windows.has(w.handle))await this.destroy(w,false,gate);return 0n;}
                    if(!own.windows.has(w.handle))return 0n;complete=true;
                    for(const [msg,lp] of [[5,BigInt(width|(height<<16))],[3,BigInt((x&65535)|((y&65535)<<16))]]) {
                        await this.callback(w,msg,0n,lp,null,gate);if(!own.windows.has(w.handle))return 0n;
                    }
                    if(style&0x10000000){await this.callback(w,24,1n,0n,null,gate);if(!own.windows.has(w.handle))return 0n;w.visible=true;}
                    own.created++;return w.handle;
                }catch(error) {
                    // A fatal execution fault cannot run further callbacks.
                    // Retire only this owned headless record and preserve fault.
                    if(own.windows.delete(w.handle)){own.disposals++;own.messages=own.messages.filter(q=>q.window!==w);}
                    error.windowCreateCompleted=complete;throw error;
                }
            }
            if(number===IDS.messageCall) {
                const type=u32(a[5]);if(type===0x303||type===0x304)return 0n;
                if(type===0x3002) {
                    const count=u32(a[2]);if(count>1024)fail(87);if(!count)return 0n;
                    const names=new Map([[0,'WM_NULL'],[1,'WM_CREATE'],[2,'WM_DESTROY'],[3,'WM_MOVE'],[5,'WM_SIZE'],
                        [7,'WM_SETFOCUS'],[8,'WM_KILLFOCUS'],[24,'WM_SHOWWINDOW'],[0x81,'WM_NCCREATE'],[0x82,'WM_NCDESTROY'],[0x83,'WM_NCCALCSIZE']]);
                    const text=names.get(u32(a[1]))||u32(a[1]).toString(16).padStart(4,'0'),n=Math.min(count-1,text.length),b=new Uint8Array(n+1);
                    for(let i=0;i<n;i++)b[i]=text.charCodeAt(i);this.write(a[4],b);return 0n;
                }
            }
            const w=this.window(a[0]);
            if(number===IDS.setLayered){
                // Same authoritative attribute state as the pinned Wine
                // server. This headless window service has no compositor.
                this.current();if(!(w.exStyle&0x80000))fail(1400);
                const flags=u32(a[3]);if(flags&~3)fail(120);
                w.layered={colorKey:u32(a[1]),alpha:flags&2?Number(a[2]&255n):w.layered?.alpha??0,flags};return 1n;
            }
            if(number===IDS.getLayered){
                if(!(w.exStyle&0x80000)||!w.layered)fail(1400);
                const values=[W.wordBytes(BigInt(w.layered.colorKey)).slice(0,4),Uint8Array.of(w.layered.alpha),
                    W.wordBytes(BigInt(w.layered.flags)).slice(0,4)];
                // Snapshot and preflight all optional outputs before writes.
                // Aliasing outputs retain the original key/alpha/flags order.
                a.slice(1).forEach((at,i)=>{if(at)cell(m,at,values[i].length,E.WRITE);});
                a.slice(1).forEach((at,i)=>{if(at)m.writeLoader(at,values[i]);});return 1n;
            }
            if(number===IDS.setWindowLong||number===IDS.setWindowLongPtr)
                return this.setWindowLong(w,a,number===IDS.setWindowLongPtr,gate);
            if(number===IDS.destroyWindow)return this.destroy(w,true,gate);
            if(number===IDS.callHwnd) {
                // No IME context provider is installed. Query the window's
                // actual association (NULL), rather than inventing a HIMC.
                const code=u32(a[1]);if(code===7)return w.inputContext;
                const values=new Map([[2,BigInt(own.p.user.stats().display.dpi)],[5,0n],[6,0x6010n],
                    [9,BigInt(w.title.length)],[10,1n],[11,w.style&0x08000000?0n:1n],[12,1n],
                    [13,w.visible?1n:0n],[15,w.handle],[16,w.handle],[17,w.teb===m.state().gsBase?w.handle:0n]]);
                if(!values.has(code))throw Error('Unsupported NtUserCallHwnd '+code);return values.get(code);
            }
            if(number===IDS.callHwndParam) {
                const code=u32(a[2]);
                if(code>=13&&code<=15) {
                    const params=cell(m,a[1],16),rect=new Uint8Array(16),v=view(rect),left=code===13?w.x:0,top=code===13?w.y:0;
                    [left,top,left+w.width,top+w.height].forEach((x,i)=>v.setInt32(i*4,x,true));this.write(word(params),rect);return 1n;
                }
                if(code>=9&&code<=12) {
                    // Scalar state is encoding-independent. ANSI WNDPROC
                    // conversion still requires a full procedure registry.
                    const index=i32(a[1]);if((code===9||code===11)&&index===-4)fail(120);
                    const values=new Map([[-20,BigInt(w.exStyle)],[-16,BigInt(w.style)],[-21,w.userData],[-6,w.instance],[-8,0n],[-12,0n],[-4,w.class.proc]]);
                    if(!values.has(index))fail(1413);const value=values.get(index);return code<=10?value&0xffffffffn:value;
                }
                if(code===0||code===23){const point=cell(m,a[1],8),v=view(point),sign=code===0?1:-1;
                    const x=v.getInt32(0,true)+sign*w.x,y=v.getInt32(4,true)+sign*w.y;
                    if(x< -2147483648||x>2147483647||y< -2147483648||y>2147483647)fail(87);
                    v.setInt32(0,x,true);v.setInt32(4,y,true);this.write(a[1],point);return 1n;}
                throw Error('Unsupported NtUserCallHwndParam '+code);
            }
            if(number===IDS.messageCall) {
                const msg=u32(a[1]),type=u32(a[5]);
                if(type===0x29e&&msg===0x7c)return 0n;
                if(type===0x29e&&msg===0x7d){
                    if(i32(a[2])===-16&&(w.exStyle&0x80000)){
                        const styles=view(cell(m,a[3],8));
                        if((styles.getUint32(0,true)^styles.getUint32(4,true))&0xf40000)fail(120);
                    }return 0n;
                }
                if(type===0x29e){if(msg===0x81)return 1n;if([0x82,1,2,3,5,7,8,24,0x83].includes(msg)||msg>=0x400)return 0n;throw Error('Unsupported DefWindowProc message '+msg);}
                if(type===0x303||type===0x304)return 0n;
                if((type!==0x2b1&&type!==0x3001)||u32(a[6])>1)throw Error('Unsupported original USER message dispatch '+type);
                this.current(w);
                if(!a[4]){if(type===0x3001)fail(998);return (await this.callback(w,msg,a[2],a[3],null,gate,!!u32(a[6]))).value;}
                const params=new Uint8Array(72),v=view(params);v.setBigUint64(0,w.class.proc,true);v.setBigUint64(8,w.handle,true);
                v.setUint32(16,msg,true);v.setBigUint64(24,a[2],true);v.setBigUint64(32,a[3],true);v.setUint32(40,u32(a[6]),true);v.setUint32(44,w.class.ansi?1:0,true);
                v.setUint32(48,type===0x3001?4:1,true);v.setUint32(52,0x6010,true);v.setBigUint64(w.class.ansi?56:64,w.class.proc,true);
                this.write(a[4],params);return type===0x3001?1n:0n;
            }
            if(number===IDS.showWindow) {
                this.current(w);if(![0,1,5].includes(u32(a[1])))fail(120);const old=w.visible,next=u32(a[1])!==0;
                    if(old!==next){await this.callback(w,24,next?1n:0n,0n,null,gate);if(!own.windows.has(w.handle))return 0n;
                        w.visible=next;w.style=next?(w.style|0x10000000)>>>0:(w.style&~0x10000000)>>>0;}return old?1n:0n;
            }
            if(number===IDS.redrawWindow){this.current(w);if(a[1]||a[2]||(u32(a[3])&~0x180))fail(120);return 1n;}
            if(number===IDS.postMessage) {
                const msg=u32(a[1]);if(msg<0x400||msg>0xffff)fail(120);if(own.messages.length===64)fail(1816);
                own.messages.push({window:w,message:msg,wp:a[2],lp:a[3],time:Math.floor(performance.now())>>>0});return 1n;
            }
            throw Error('Unimplemented window operation '+number.toString(16));
        }
        async call(gate) {
            const own=privateState.get(this),boundary=this.channel.begin(gate),number=u32(boundary.state.registers[0]),
                {args}=W.ntArguments(this.memory,COUNTS.get(number),gate);let value;
            try {
                if(number===IDS.peekMessage) {
                    if(args[1])this.window(args[1]);const remove=u32(args[4]),low=u32(args[2]),high=u32(args[3]);
                    if(remove>1||low>0xffff||high>0xffff||(high&&high<low))fail(87);
                    const at=own.messages.findIndex(q=>q.window.teb===boundary.state.gsBase&&(!args[1]||q.window.handle===args[1])&&
                        (!(low||high)||(q.message>=low&&q.message<=high)));
                    value=0n;if(at>=0){const q=own.messages[at],b=new Uint8Array(48),v=view(b);
                        v.setBigUint64(0,q.window.handle,true);v.setUint32(8,q.message,true);v.setBigUint64(16,q.wp,true);v.setBigUint64(24,q.lp,true);v.setUint32(32,q.time,true);
                        this.write(args[0],b);if(remove)own.messages.splice(at,1);value=1n;}
                } else value=await this.operate(number,args,gate);
            }catch(error){if(!(error instanceof UserFailure))throw error;
                const b=new Uint8Array(4);view(b).setUint32(0,error.error,true);this.write(boundary.state.gsBase+0x68n,b);
                value=[IDS.registeredRawInput,IDS.rawInputDeviceList,IDS.rawInputDeviceInfo,IDS.rawInputData,IDS.rawInputBuffer].includes(number)?0xffffffffn:0n;}
            own.calls++;return this.channel.finish(boundary,BigInt.asUintN(64,value));
        }
        query(handle) {
            const own=privateState.get(this),w=own.windows.get(handle);if(own.closed||!w)return null;
            return Object.freeze({handle:w.handle,width:w.width,height:w.height,teb:w.teb,visible:w.visible,
                style:w.style,exStyle:w.exStyle,layeredAttributes:w.layered?Object.freeze({...w.layered}):null});
        }
        stats() {
            const own=privateState.get(this);return Object.freeze({calls:own.calls,created:own.created,destroyed:own.destroyed,
                callbacks:own.callbacks,disposals:own.disposals,classes:own.classes.size,windows:own.windows.size,atomNameQueries:own.atomNameQueries,
                queuedMessages:own.messages.length,closed:own.closed,nativePresentation:false,
                inputFocusAvailable:false,inputQueries:own.inputQueries,focusRejections:own.focusRejections,
                rawInput:Object.freeze({calls:own.rawInputCalls,maximumRegistrations:256,registered:own.rawInput.size,
                    physicalDevices:0,eventDeliveryAvailable:false}),
                keyboard:Object.freeze({layoutQueries:own.keyboardLayoutQueries,emptyStateQueries:own.emptyKeyStateQueries,
                    keyNameQueries:own.keyNameQueries,inputAvailable:false})});
        }
        close() {
            const own=privateState.get(this);this.memory.assertMutable();if(own.p.userCallbacks.stats().activeDepth)throw Error('Active window callback cannot close');
            if(own.closed)return;if(own.p.service!==own.wrapper)throw Error('Window service ownership changed');
            own.disposals+=own.windows.size;own.windows.clear();own.classes.clear();own.messages=[];own.rawInput.clear();
            own.p.service=own.rawOriginal;own.p.windows=null;own.closed=true;
        }
    }
    return Object.freeze({WindowServices,IDS});
});
