'use strict';
const fs=require('fs'),path=require('path'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),
    P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),L=require('../PCGameRuntime/WebKitGuestEngine/WinePreloadedLoader.js'),
    U=require('../PCGameRuntime/WebKitGuestEngine/WindowsCallbacks.js'),Windows=require('../PCGameRuntime/WebKitGuestEngine/WindowsWindows.js'),T=require('../PCGameRuntime/WebKitGuestEngine/WindowsThreads.js'),
    B=require('../PCGameRuntime/WebKitGuestEngine/WindowsBootstrapEvents.js'),spawn=require('child_process').spawn,readline=require('readline');
const hosts=[];
function fileHost(root){const child=spawn(process.argv[4]||'Reports/local/webkit-translator-20261013/gta-startup-v1/native-file-host-v2',[root],{stdio:['pipe','pipe','pipe']}),pending=[];let stderr='';
    child.stderr.on('data',b=>stderr+=b);readline.createInterface({input:child.stdout}).on('line',line=>{const request=pending.shift();if(request)try{request.resolve(JSON.parse(line));}catch(e){request.reject(e);}});
    const exit=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>{pending.splice(0).forEach(p=>p.reject(Error('Real native file host exited')));resolve(code);});});
    const h={closed:false,call:r=>new Promise((resolve,reject)=>{pending.push({resolve,reject});child.stdin.write(JSON.stringify(r)+'\n');}),
        close:async()=>{if(h.closed)return;h.closed=true;child.stdin.end();const code=await exit;return {code,stats:JSON.parse(stderr.trim())};}};hosts.push(h);return h;
}
(async()=>{let checks=0;const check=(b,s)=>{checks++;if(!b)throw Error(s);},input=process.argv[2],fixture=process.argv[3],catalog=new Map(),
    qualified='PCGameRuntime/Fixtures/jit-free-wine-d3d',read=file=>new Uint8Array(fs.readFileSync(file)),
    schema=read(path.join(qualified,'apiset.bin')),api=new W.APISetNamespace(schema),build='ThirdParty/build/wine-interpreter-x64/dlls';
for(const name of fs.readdirSync(build)){const dir=path.join(build,name,'x86_64-windows');if(fs.existsSync(dir))
    for(const dll of fs.readdirSync(dir))if(dll.endsWith('.dll'))catalog.set(dll.toLowerCase(),path.join(dir,dll));}
for(const name of fs.readdirSync(path.join(input,'windows/system32')))if(name.endsWith('.dll'))catalog.set(name,path.join(input,'windows/system32',name));
for(const relative of Object.keys(JSON.parse(fs.readFileSync(path.join(qualified,'expected.json'))).sha256))if(relative.endsWith('.dll'))catalog.set(path.basename(relative),path.join(qualified,relative));
catalog.set('display.exe',path.join(fixture,'display.exe'));
const sources=new Map(),images=new Map(),queue=[{name:'display.exe'},{name:'imm32.dll'}],seen=new Set();
for(let i=0;i<queue.length;i++){
 const item=queue[i],resolved=api.resolve(item.name,item.from||null);if(resolved===null)throw Error('Original GL lifecycle API host missing');
 const name=W.moduleName(resolved===undefined?item.name:resolved);
 if(!sources.has(name)){if(!catalog.has(name))throw Error('Original GL dependency missing: '+name);
    const bytes=read(catalog.get(name)),image=new W.PortableImage(bytes);sources.set(name,bytes);images.set(name,image);
    queue.push(...image.imports().map(binding=>({name:binding.library,symbol:binding.symbol,from:name})));}
 if(item.symbol!==undefined){const key=name+'!'+item.symbol;if(seen.has(key))continue;seen.add(key);const e=images.get(name).exportEntry(item.symbol);
    if(e.forward){const dot=e.forward.lastIndexOf('.'),library=e.forward.slice(0,dot),symbol=e.forward.slice(dot+1);
        queue.push({name:library.endsWith('.dll')?library:library+'.dll',symbol:symbol[0]==='#'?Number(symbol.slice(1)):symbol,from:name});}}
}
const nr='ThirdParty/downloads/madeira/wine/nls/';
for(const wineGate of [false,true]){
 const p=new P.WindowsProcess({modules:[...sources].map(([name,bytes])=>({name,bytes})),main:'display.exe',preload:['imm32.dll'],apiSet:schema,
    maximumModules:128,moduleAdmissionLimit:128,maximumPages:2048,allowImportCycles:true,preserveDelayImports:true,useWineGate:wineGate,
    nls:{ansi:read(nr+'c_1252.nls'),oem:read(nr+'c_437.nls'),case:read(nr+'l_intl.nls')},
    extraNls:[['locale.nls',0,0],['sortdefault.nls',9,0],['normnfc.nls',12,1],['c_20127.nls',11,20127]].map(([name,type,id])=>({type,id,bytes:read(nr+name)})),
    procedureLimits:{budget:1000000,timeoutMs:30000}}).prepare(),m=p.memory,a=0x73008000n,
    scheduler=new T.WindowsScheduler(p,{budget:1000000,timeoutMs:30000});p.scheduler=scheduler;
 const files=fileHost(input);p.files.transport=r=>files.call(r);
 const boot=new B.BootstrapEvents(p,scheduler),original=p.service.bind(p);p.service=gate=>{
    const state=m.state(),n=Number(state.registers[0]&0xffffffffn);
    return boot.supports(n)?boot.call(gate):n===0x49&&!state.registers[10]?p.startup.call(gate):original(gate);
 };
 p.clocks.transport=async r=>{const n=Number(BigInt('0x'+r.state.registers[0])&0xffffffffn);if(![0x31,0x5a].includes(n))throw Error('Unexpected display fixture service');
    const actual=n===0x31?process.hrtime.bigint()/100n:BigInt(Date.now())*10000n+116444736000000000n;
    return {version:1,id:r.id,handled:true,result:'0000000000000000',output:r.output.map((o,i)=>({address:o.address,bytes:Array.from(W.wordBytes(i?10000000n:actual))}))};};
 p.installUnixBridge();p.enableUser();p.enableDisplay();new U.UserCallbacks(p);const windows=new Windows.WindowServices(p);
 const loader=await new L.PreloadedLoader(p).initialize();await loader.attach('gdi32.dll');await loader.attach(p.main);
 const display=p.display,D=require('../PCGameRuntime/WebKitGuestEngine/WindowsDisplay.js'),driver=p.modules.get('win32u.dll').image;
 for(const [name,id] of [['NtGdiOpenDCW',D.IDS.openDC],['NtGdiGetDeviceCaps',D.IDS.getDeviceCaps],['NtGdiDeleteObjectApp',D.IDS.deleteObject],['NtGdiDescribePixelFormat',D.IDS.describePixelFormat],
    ['NtGdiCreateCompatibleDC',D.IDS.compatibleDC],['NtGdiCreateBitmap',D.IDS.createBitmap],['NtGdiCreateCompatibleBitmap',D.IDS.compatibleBitmap],['NtGdiCreateDIBSection',D.IDS.createDIB],
    ['NtGdiCreateDIBitmapInternal',0x10b1],
    ['NtGdiSelectBitmap',D.IDS.selectBitmap],['NtGdiExtGetObjectW',D.IDS.getObject],['NtGdiGetDCObject',D.IDS.getDCObject],['NtGdiGetBitmapBits',D.IDS.getBitmapBits],['NtGdiSetBitmapBits',D.IDS.setBitmapBits],['NtGdiStretchDIBitsInternal',D.IDS.stretchDIBits],
    ['NtUserSetCursorIconData',D.IDS.setIcon],['NtUserDestroyCursor',D.IDS.destroyIcon],['NtUserGetIconSize',D.IDS.iconSize],
    ['NtGdiCreatePatternBrushInternal',D.IDS.createPatternBrush],['NtGdiCreateSolidBrush',D.IDS.createSolidBrush],['NtGdiSelectBrush',D.IDS.selectBrush],
    ['NtUserGetDC',D.IDS.getDC],['NtUserGetDCEx',D.IDS.getDCEx],['NtUserGetWindowDC',D.IDS.getWindowDC],['NtUserReleaseDC',D.IDS.releaseDC]]){
  const address=p.resolve('win32u.dll',name),bytes=m.read(address,8);
  check(bytes[3]===0xb8&&new DataView(bytes.buffer).getUint32(4,true)===id,'Actual original Wine NT service '+name);
 }
 p.state='running';const image=p.modules.get(p.main).image,result=await scheduler.run(image.base+BigInt(image.entry),[]);p.state='exited';
 check(result.value===77n&&new DataView(m.read(p.resolve(p.main,'DisplayStage'),4).buffer).getUint32(0,true)===10,
    'Independent original-wrapper fixture: result='+result.value+', styleChecks='+new DataView(m.read(p.resolve(p.main,'WindowStyleChecks'),4).buffer).getUint32(0,true)+
    ', styleError='+new DataView(m.read(p.resolve(p.main,'WindowStyleError'),4).buffer).getUint32(0,true)+
    ', styleReturn='+new DataView(m.read(p.resolve(p.main,'WindowStyleReturn'),8).buffer).getBigUint64(0,true).toString(16));
 const defaults=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/sysparams.c','utf8').split('static struct sysparam_rgb_entry system_colors[] =')[1].split('#undef RGB_ENTRY')[0],
    colors=[...defaults.matchAll(/RGB_ENTRY\(\s*COLOR_[A-Z0-9_]+,\s*RGB\((\d+),\s*(\d+),\s*(\d+)\)/g)].map(match=>Number(match[1])|(Number(match[2])<<8)|(Number(match[3])<<16));
 check(colors.length===31,'All configured colours are compared to the independent original Wine default table');
 for(const [index,color] of colors.entries())check(await p.procedure(p.resolve('win32u.dll','NtUserCallOneParam'),[BigInt(index),6n])===BigInt(color),'Original Wine colour query matches its actual source default '+index);
 check(await p.procedure(p.resolve('win32u.dll','NtUserCallOneParam'),[0xffffffffn,6n])===0n,'Invalid system colour index returns no colour as in the original provider');
 check(windows.stats().created===3&&windows.stats().destroyed===3&&windows.stats().classes===0&&windows.stats().windows===0,'Original ANSI and style-callback window owners complete original USER32 dispatch, reentrant destruction and class cleanup');
 check(new DataView(m.read(p.resolve(p.main,'WindowStyleChecks'),4).buffer).getUint32(0,true)===47&&
    new DataView(m.read(p.resolve(p.main,'WindowStyleError'),4).buffer).getUint32(0,true)===0,
    'Original Set/GetWindowLongA/W/Ptr preserve style callbacks, 64-bit user data, reentrancy and failure semantics');
 check(display.stats().created>=4&&display.stats().created-display.stats().deleted===1&&display.stats().contexts===1&&[...display.contexts.values()].every(c=>c.kind==='display')&&display.stats().icons===1&&display.stats().sharedIcons===1&&display.stats().bitmapReferences===0,'Original USER32 retains its real cached display DC and shared icon; all temporary memory DCs are deleted');
 const shared=[...display.icons.values()][0];
 check(shared.frame&&p.user.stats().sharedCursorIcons===1&&[shared.frame.color,shared.frame.alpha,shared.frame.mask].filter(Boolean).every(h=>display.bitmaps.get(h)?.iconOwner===shared),'Shared icon inventory reports actual transferred bitmap owners');
 const create=()=>p.procedure(p.resolve('win32u.dll','NtGdiOpenDCW'),[0n,0n,0n,0n,1n,0n,0n,0n]),
    caps=(h,c)=>p.procedure(p.resolve('gdi32.dll','GetDeviceCaps'),[h,BigInt(c)]),destroy=h=>p.procedure(p.resolve('gdi32.dll','DeleteDC'),[h]),
    get64=at=>new DataView(m.read(at,8).buffer).getBigUint64(0,true);
 const h=await create(),table=get64(0x730000f8n),record=display.contexts.get(h),entry=m.read(record.entry,24),ev=new DataView(entry.buffer);
 check(h>0n&&ev.getUint16(12,true)===Number(h>>16n)&&entry[14]===1&&ev.getBigUint64(16,true)===record.attribute,'Original handle type/generation/client pointer match the pinned AMD64 shared table');
 check(m.mappings.find(r=>r.base===table).permissions===E.READ,'Windows instructions cannot edit authoritative GDI handle entries');
 check(await caps(h,8)===1280n&&await caps(h,10)===720n&&await caps(h,88)===96n,'Configured virtual display geometry is visible through original GetDeviceCaps');
 check(await caps(h,38)===0n&&await caps(h,999)===0n&&!display.stats().gdiRasterizer,'No unimplemented graphics capability is advertised');
 // Desktop DC acquisition is a real GDI handle/table/attribute owner. It
 // exposes the configured display, without claiming drawing/presentation.
 const userDC=(name,args)=>p.procedure(p.resolve('user32.dll',name),args),baseContexts=display.contexts.size;
 const desktop=await userDC('GetDC',[0n]),second=await userDC('GetDC',[0n]);
 check(desktop>0n&&second>0n&&desktop!==second&&display.contexts.size===baseContexts+2,
  'Original GetDC(NULL) acquires distinct live desktop DC owners');
 check(await p.procedure(p.resolve('gdi32.dll','GetObjectType'),[desktop])===3n&&await caps(desktop,8)===1280n&&await caps(desktop,10)===720n&&await caps(desktop,12)===32n,
  'Original GDI32 sees an actual screen DC handle and configured display geometry');
 check(await destroy(desktop)===0n&&display.contexts.has(desktop),'DeleteDC cannot consume a USER-acquired common DC');
 const caller=m.state().gsBase,foreignTEB=0x6c600000n,foreignBytes=m.read(caller,4096),fvTEB=new DataView(foreignBytes.buffer);
 check(!display.canRetireThread({teb:caller,state:'exited'}),'A common DC lease pins its ended owner slot against identity reuse');
 fvTEB.setBigUint64(0x30,foreignTEB,true);fvTEB.setBigUint64(0x48,fvTEB.getBigUint64(0x48,true)+1n,true);
 m.map(foreignTEB,4096,E.READ|E.WRITE,foreignBytes,{test:'independent caller TEB'});
 try{m.setState({gsBase:foreignTEB});check(display.operate(D.IDS.releaseDC,[0n,desktop])===0&&display.contexts.has(desktop),
  'A different valid thread identity cannot consume the original caller common DC lease');}
 finally{m.setState({gsBase:caller});m.unmap(foreignTEB);}
 const desktopRecord=display.contexts.get(desktop);
 check(await userDC('ReleaseDC',[0n,desktop])===1n&&display.contexts.size===baseContexts+1&&m.read(desktopRecord.entry,24).every(v=>!v),
  'Original ReleaseDC retires the exact owned handle and shared-table entry');
 check(await userDC('ReleaseDC',[0n,desktop])===0n&&await caps(desktop,8)===0n,'Released common DC remains stale');
 check(await userDC('ReleaseDC',[0n,second])===1n&&display.contexts.size===baseContexts,'Concurrent common DC leases release independently');
 check(display.canRetireThread({teb:caller,state:'exited'})&&!display.canRetireThread({teb:caller,state:'ready'}),
  'Releasing all common DC leases permits only an ended owner slot to retire');
 for(const [name,args]of [['GetWindowDC',[0n]],['GetDCEx',[0n,0n,0n]],['GetDCEx',[0n,0n,3n]],['GetDCEx',[0n,0n,0x7f00000003n]]]) {
  const leased=await userDC(name,args);check(leased>0n&&await caps(leased,88)===96n,'Related original desktop DC route '+name);
  check(await userDC('ReleaseDC',[0n,leased])===1n&&display.contexts.size===baseContexts,'Related desktop DC route has exact release ownership');
 }
 check(await userDC('GetDC',[0xdeadbeefn])===0n&&display.contexts.size===baseContexts,'Unknown HWND never publishes a DC');
 for(const args of [[0n,0xdeadbeefn,3n],[0n,0n,0x80n]])
  check(await userDC('GetDCEx',args)===0n&&display.contexts.size===baseContexts,'Unsupported clip/flag request publishes no substitute DC');
 check(await userDC('ReleaseDC',[0n,h])===0n&&display.contexts.has(h),'ReleaseDC cannot steal a separately created display DC');
 // Byte ownership and failure paths run through both genuine NT gates.
 const scratch=0x6c700000n;m.map(scratch,4096,E.READ|E.WRITE,[],{test:'bitmap buffers'});
 const nt=(name,args)=>p.procedure(p.resolve('win32u.dll',name),args),
    bitmap=(w,height,bpp,bits=0n)=>nt('NtGdiCreateBitmap',[BigInt(w),BigInt(height),1n,BigInt(bpp),bits]),
    object=(b,at=scratch+512n,count=104n)=>nt('NtGdiExtGetObjectW',[b,count,at]),
    remove=b=>nt('NtGdiDeleteObjectApp',[b]),before=display.stats().bitmapBytes;
 const mono=await bitmap(3,2,1),mr=display.bitmaps.get(mono);
 check(mono>0n&&mr.stride===4&&await nt('NtGdiGetBitmapBits',[mono,0n,0n])===4n,'Monochrome storage uses DWORD rows but GetBitmapBits exposes WORD-aligned rows');
 m.writeLoader(scratch,Uint8Array.from([0xa0,0,0x60,0]));
 check(await nt('NtGdiSetBitmapBits',[mono,4n,scratch])===4n&&await nt('NtGdiGetBitmapBits',[mono,4n,scratch+16n])===4n,'Actual monochrome bytes round-trip through original NtGdi bitmap services');
 check(m.read(scratch+16n,4).every((b,i)=>b===[0xa0,0,0x60,0][i])&&m.read(mr.address,8).every((b,i)=>b===[0xa0,0,0,0,0x60,0,0,0][i]),'WORD-to-DWORD row padding preserves each scanline and leaves storage padding zero');
 const mem=await nt('NtGdiCreateCompatibleDC',[h]),stock=await nt('NtGdiGetDCObject',[mem,0x050000n]),memEntry=m.read(display.contexts.get(mem).entry,24);
 check(mem>0n&&memEntry[12]===0x41&&memEntry[14]===1&&await p.procedure(p.resolve('gdi32.dll','GetObjectType'),[mem])===10n,'Memory DC has genuine extended MEMDC type and original GetObjectType returns OBJ_MEMDC');
 check(await nt('NtGdiSelectBitmap',[mem,mono])===stock&&display.bitmaps.get(mono).references===1,'Memory DC selection retains an actual bitmap owner');
 check(await remove(mono)===1n&&display.bitmaps.has(mono)&&await nt('NtGdiSelectBitmap',[mem,stock])===mono&&!display.bitmaps.has(mono),'Selected bitmap deletion is deferred until the last DC releases it');
 check(await remove(mono)===0n&&await object(mono)===0n,'Retired bitmap cannot be queried or deleted through a stale handle');
 const header=new Uint8Array(40),hv=new DataView(header.buffer);
 hv.setUint32(0,40,true);hv.setInt32(4,2,true);hv.setInt32(8,2,true);hv.setUint16(12,1,true);hv.setUint16(14,32,true);
 m.writeLoader(scratch+128n,header);
 // The original public GDI32 wrapper and the original 11-argument NT thunk
 // must both create owned compatible pixels, not a dummy success handle.
 const ddbInput=Uint8Array.from({length:16},(_,i)=>0x40+i),ddbPointer=scratch+1024n;
 m.writeLoader(ddbPointer,ddbInput);
 const createDDB=(dc=h,init=4n,bits=ddbPointer,info=scratch+128n,usage=0n)=>
    p.procedure(p.resolve('gdi32.dll','CreateDIBitmap'),[dc,scratch+128n,init,bits,info,usage]);
 const ddb=await createDDB(),ddbRecord=display.bitmaps.get(ddb);
 check(ddb>0n&&ddbRecord.bpp===32&&!ddbRecord.dib&&ddbRecord.topDown&&ddbRecord.references===0,
    'Original CreateDIBitmap creates a real unselected device-compatible bitmap');
 const topDownPixels=[...ddbInput.subarray(8),...ddbInput.subarray(0,8)];
 check(m.read(ddbRecord.address,16).every((b,i)=>b===topDownPixels[i]),'Bottom-up DIB is converted into actual top-down DDB rows');
 check(await object(ddb)===32n&&get64(scratch+536n)===0n,'DDB GetObject returns BITMAP, without exposing its private storage pointer');
 m.writeLoader(ddbPointer,new Uint8Array(16).fill(0xff));
 check(m.read(ddbRecord.address,16).every((b,i)=>b===topDownPixels[i]),'Created DDB owns a copied source snapshot');
 check(await remove(ddb)===1n&&!display.bitmaps.has(ddb)&&await remove(ddb)===0n,'DDB delete retires exact backing and rejects stale handles');
 const ddbCount=display.bitmaps.size,ddbBytes=display.bitmapBytes,ntDDB=[h,2n,2n,4n,ddbPointer,scratch+128n,0n,0n,0n,0n,0n];
 const badDDBs=[
    [0,0xdeadbeefn],[1,-1n],[2,-2147483648n],[3,8n],[4,scratch+4092n],[5,scratch+4092n],
    [6,1n],[7,40n],[8,16n],[9,1n],[10,0x1234n]
 ];
 for(const [index,value]of badDDBs){const args=ntDDB.slice();args[index]=value;
    check(await nt('NtGdiCreateDIBitmapInternal',args)===0n&&display.bitmaps.size===ddbCount&&display.bitmapBytes===ddbBytes,
        'DDB invalid/unsupported argument '+index+' publishes no owner or pixel allocation');}
 const uninitialized=await createDDB(h,0n,0xdeadbeefn,0xdeadbeefn),uninitializedRecord=display.bitmaps.get(uninitialized);
 check(uninitialized>0n&&m.read(uninitializedRecord.address,16).every(b=>!b),'Without CBM_INIT, ignored DIB pointers are never dereferenced');
 check(await remove(uninitialized)===1n,'Uninitialized compatible bitmap cleans up normally');
 hv.setInt32(8,-2,true);m.writeLoader(scratch+128n,header);m.writeLoader(ddbPointer,ddbInput);
 const topDownDDB=await createDDB();
 check(m.read(display.bitmaps.get(topDownDDB).address,16).every((b,i)=>b===ddbInput[i]),'Negative DIB height preserves top-down source rows');
 check(await remove(topDownDDB)===1n,'Top-down DDB backing is released');
 hv.setInt32(8,2,true);hv.setUint16(14,24,true);m.writeLoader(scratch+128n,header);
 const input24=Uint8Array.from([1,2,3,4,5,6,0xee,0xee,7,8,9,10,11,12,0xff,0xff]);m.writeLoader(ddbPointer,input24);
 const color24=await createDDB();
 check(m.read(display.bitmaps.get(color24).address,16).every((b,i)=>b===[7,8,9,0,10,11,12,0,1,2,3,0,4,5,6,0][i]),
    '24-bit DIB conversion discards scanline padding and expands actual BGR pixels to compatible BGRA');
 check(await remove(color24)===1n,'Converted 24-bit DDB retires its allocation');
 hv.setUint16(14,1,true);m.writeLoader(scratch+128n,header);m.writeLoader(scratch+168n,Uint8Array.from([0,0,0,0,255,255,255,0]));
 m.writeLoader(ddbPointer,Uint8Array.from([0x80,0,0,0,0x40,0,0,0]));
 const monoDDB=await createDDB(0n),monoDDBRecord=display.bitmaps.get(monoDDB);
 check(monoDDBRecord.bpp===1&&m.read(monoDDBRecord.address,8).every((b,i)=>b===[0x40,0,0,0,0x80,0,0,0][i]),
    'NULL reference DC creates actual monochrome pixels with source orientation');
 check(await remove(monoDDB)===1n,'Monochrome DDB is deleted normally');
 const paletteDDB=await createDDB();
 check(m.read(display.bitmaps.get(paletteDDB).address,16).every((b,i)=>b===[0,0,0,0,255,255,255,0,255,255,255,0,0,0,0,0][i]),
    'Indexed DIB source expands its actual RGB palette into compatible pixels');
 check(await remove(paletteDDB)===1n,'Indexed DDB releases its owner');
 hv.setUint32(32,1,true);m.writeLoader(scratch+128n,header);
 check(await createDDB()===0n&&display.bitmaps.size===ddbCount&&display.bitmapBytes===ddbBytes,
    'Palette index outside declared table fails before any handle or destination is published');
 hv.setUint32(32,0,true);hv.setUint16(14,8,true);m.writeLoader(scratch+128n,header);
 const colors8=Uint8Array.from({length:1024},(_,i)=>i%4===3?0xee:(i*7+13)&255);
 m.writeLoader(scratch+168n,colors8);m.writeLoader(scratch+1536n,Uint8Array.from([3,7,0xaa,0xaa,1,2,0xbb,0xbb]));
 const indexed8=await createDDB(h,4n,scratch+1536n),indexedExpected=[1,2,3,7].flatMap(index=>[...colors8.subarray(index*4,index*4+3),0]);
 check(m.read(display.bitmaps.get(indexed8).address,16).every((b,i)=>b===indexedExpected[i]),
    'Full 8-bit RGB palette uses actual entries and discards reserved palette bytes and row padding');
 check(await remove(indexed8)===1n,'Full-palette DDB retires exact pixel storage');
 hv.setUint32(32,0,true);hv.setUint16(14,32,true);m.writeLoader(scratch+128n,header);m.writeLoader(ddbPointer,ddbInput);
 const padded=ntDDB.map((n,i)=>[1,2,3,6,7,8,9].includes(i)?n|0x7f00000000n:n),paddedDDB=await nt('NtGdiCreateDIBitmapInternal',padded);
 check(paddedDDB>0n&&m.read(display.bitmaps.get(paddedDDB).address,16).every((b,i)=>b===topDownPixels[i]),
    'Original 11-argument thunk truncates only typed 32-bit scalars and preserves full pointers');
 check(await remove(paddedDDB)===1n&&display.bitmaps.size===ddbCount&&display.bitmapBytes===ddbBytes,'Padded-scalar DDB cleans up with no retained allocation');
 const dibArgs=[mem,0n,0n,scratch+128n,0n,0n,0n,0n,scratch+256n],dib=await nt('NtGdiCreateDIBSection',dibArgs),dr=display.bitmaps.get(dib);
 check(dib>0n&&get64(scratch+256n)===dr.address&&dr.size===16,'DIB returned pointer is its checked guest-owned allocation');
 check(await nt('NtGdiSelectBitmap',[mem,dib])===stock,'Compatible-DIB creation fixture selects its existing DIB owner');
 const selectedDDB=await createDDB(mem),selectedRecord=display.bitmaps.get(selectedDDB);
 check(selectedRecord.dib&&selectedRecord.bpp===32&&!selectedRecord.topDown&&
    m.read(selectedRecord.address,16).every((b,i)=>b===ddbInput[i])&&await object(selectedDDB)===104n,
    'Original compatible-bitmap semantics retain a selected DIB format and actual bottom-up pixels');
 check(await remove(selectedDDB)===1n&&await nt('NtGdiSelectBitmap',[mem,stock])===dib,'Compatible DIB owner releases independently from the source selection');
 m.writeLoader(dr.address,Uint8Array.from({length:16},(_,i)=>i+1));
 check(await nt('NtGdiGetBitmapBits',[dib,16n,scratch+300n])===16n&&m.read(scratch+300n,16).every((b,i)=>b===(i<8?i+9:i-7)),'Bottom-up DIB storage converts to top-down GetBitmapBits rows');
 check(await object(dib)===104n&&get64(scratch+512n+24n)===dr.address&&await object(dib,scratch+600n,32n)===32n,'Original GetObject supports real BITMAP and DIBSECTION layouts without exposing DDB storage pointers');
 m.writeLoader(scratch+700n,new Uint8Array(16).fill(0x5a));
 const owners=display.stats().bitmaps;
 check(await nt('NtGdiCreateDIBSection',[...dibArgs.slice(0,8),scratch+4092n])===0n&&display.stats().bitmaps===owners,'Truncated DIB output pointer publishes no handle or allocation');
 check(await object(dib,scratch+4092n)===0n&&m.read(scratch+4092n,4).every(v=>!v),'Truncated GetObject output produces no partial writes');
 check(await nt('NtGdiGetBitmapBits',[dib,16n,scratch+4092n])===0n&&m.read(scratch+4092n,4).every(v=>!v),'Truncated pixel read output preserves all accessible bytes');
 const snapshot=m.read(dr.address,16);
 check(await nt('NtGdiSetBitmapBits',[dib,16n,scratch+4092n])===0n&&m.read(dr.address,16).every((b,i)=>b===snapshot[i]),'Truncated pixel upload is rejected before any bitmap mutation');
 check(await bitmap(0x7fffffff,2,32)===0n&&await bitmap(8192,8192,32)===0n&&display.stats().bitmaps===owners,'Overflow and explicit memory-budget failures preserve all existing bitmap owners');
 check(await nt('NtGdiCreateDIBSection',[mem,0x1234n,...dibArgs.slice(2)])===0n&&display.stats().bitmaps===owners,'Unimplemented shared-section DIB creates no private replacement allocation');
 check(get64(scratch+256n)===0n,'Valid DIB output pointer is cleared on failure as in the original Wine implementation');
 check(await nt('NtGdiSelectBitmap',[mem,dib])===stock,'Copy fixture selects the real DIB destination');
 const copyArgs=[mem,0n,0n,2n,2n,0n,0n,2n,2n,scratch+700n,scratch+128n,0n,0x00cc0020n,0n,0n,0n],
    copy=(args=copyArgs)=>nt('NtGdiStretchDIBitsInternal',args),pixels=Uint8Array.from({length:16},(_,i)=>0x20+i);
 m.writeLoader(scratch+700n,pixels);
 check(await copy()===2n&&m.read(dr.address,16).every((b,i)=>b===pixels[i]),'SRCCOPY transfers actual bottom-up BGRA bytes through the original 16-argument NT service');
 const copied=m.read(dr.address,16),badROP=copyArgs.slice();badROP[12]=0x00660046n;
 check(await copy(badROP)===0n&&m.read(dr.address,16).every((b,i)=>b===copied[i]),'Unimplemented ROP performs no destination mutation');
 const invalidSource=copyArgs.slice();invalidSource[9]=scratch+4092n;
 check(await copy(invalidSource)===0n&&m.read(dr.address,16).every((b,i)=>b===copied[i]),'Truncated DIB source is rejected before any pixel is written');
 const invalidRect=copyArgs.slice();invalidRect[5]=1n;
 check(await copy(invalidRect)===0n&&m.read(dr.address,16).every((b,i)=>b===copied[i]),'Out-of-bounds source coordinates preserve the selected bitmap');
 const paletteHeader=new Uint8Array(48),pv=new DataView(paletteHeader.buffer);paletteHeader.set(header);pv.setUint16(14,1,true);paletteHeader.set([255,255,255,0],44);
 m.writeLoader(scratch+800n,paletteHeader);m.writeLoader(scratch+900n,Uint8Array.from([0x80,0,0,0,0x40,0,0,0]));
 const palArgs=copyArgs.slice();palArgs[9]=scratch+900n;palArgs[10]=scratch+800n;
 check(await copy(palArgs)===2n&&m.read(dr.address,16).every((b,i)=>b===[255,255,255,0,0,0,0,0,0,0,0,0,255,255,255,0][i]),'Packed 1-bit DIB palette converts each color into actual BGRA destination pixels');
 check(await nt('NtGdiSelectBitmap',[mem,stock])===dib,'Copy fixture releases its DIB selection');
 const savedPEB=get64(0x730000f8n);m.writeLoader(0x730000f8n,W.wordBytes(scratch));
 check(await remove(dib)===0n&&display.bitmaps.has(dib),'Foreign GDI table identity cannot retire bitmap storage');m.writeLoader(0x730000f8n,W.wordBytes(savedPEB));
 const foreign={test:'foreign bitmap owner'},mapping=m.mappings.find(r=>r.base===dr.address);mapping.owner=foreign;
 check(await nt('NtGdiGetBitmapBits',[dib,16n,scratch])===0n&&await remove(dib)===0n,'Foreign backing owner cannot be read or unmapped');mapping.owner=dr;
 check(await remove(dib)===1n&&await destroy(mem)===1n&&display.stats().bitmapBytes===before,'Normal memory DC and bitmap cleanup retires exactly their owned backing');
 const brushBitmap=await bitmap(3,2,1),bb=display.bitmaps.get(brushBitmap);m.writeLoader(bb.address,Uint8Array.from([0xa0,0,0,0,0x60,0,0,0]));
 const pattern=await nt('NtGdiCreatePatternBrushInternal',[brushBitmap,0n,0n]),patternRecord=display.brushes.get(pattern),brushBytes=display.stats().patternBytes;
 check(pattern>0n&&patternRecord.pattern.bytes.every((b,i)=>b===[0xa0,0,0,0,0x60,0,0,0][i]),'Pattern brush owns an actual snapshot of each bitmap row');
 m.writeLoader(bb.address,new Uint8Array(8).fill(0xff));
 check(await remove(brushBitmap)===1n&&patternRecord.pattern.bytes[0]===0xa0&&await object(pattern,scratch+400n,16n)===16n,'Pattern data survives source mutation and deletion without retaining the source bitmap');
 check(await nt('NtGdiCreatePatternBrushInternal',[brushBitmap,0n,0n])===0n&&display.stats().patternBytes===brushBytes,'Stale source bitmap creates no brush or copied bytes');
 const brushContext=await nt('NtGdiCreateCompatibleDC',[0n]),white=await nt('NtGdiGetDCObject',[brushContext,0x100000n]),
    solid=await nt('NtGdiCreateSolidBrush',[0x00332211n,0n]);
 check(await nt('NtGdiSelectBrush',[brushContext,pattern])===white&&await remove(pattern)===1n&&display.brushes.has(pattern),'Selected pattern brush defers deletion while a real context retains it');
 check(await nt('NtGdiSelectBrush',[brushContext,solid])===pattern&&!display.brushes.has(pattern)&&display.stats().patternBytes===0,'Replacing a selected brush retires its pending copied pattern bytes');
 check(await remove(solid)===1n&&await destroy(brushContext)===1n&&!display.brushes.has(solid),'DC destruction releases its final selected logical brush');
 // Static icon initialization transfers actual bitmap owners. Failure may
 // not consume a source bitmap or publish a partial icon/cache entry.
 const createIcon=()=>nt('NtUserCallOneParam',[1n,0n]),ownedIcon=await createIcon(),maskBitmap=await bitmap(2,2,1),colorBitmap=await bitmap(2,2,32),
    descriptorAddress=scratch+1000n,frameAddress=scratch+1100n,desc=new Uint8Array(48),dv=new DataView(desc.buffer),frame=new Uint8Array(40),fv=new DataView(frame.buffer);
 dv.setBigUint64(16,frameAddress,true);fv.setUint32(0,2,true);fv.setUint32(4,2,true);fv.setBigUint64(8,colorBitmap,true);fv.setBigUint64(24,maskBitmap,true);
 m.writeLoader(descriptorAddress,desc);m.writeLoader(frameAddress,frame);
 check(ownedIcon>0n&&await nt('NtUserSetCursorIconData',[ownedIcon,0n,0n,0xdead0000n])===0n&&display.icons.get(ownedIcon).frame===null,'Invalid icon descriptor preserves both the empty icon and bitmap owners');
 check(await nt('NtUserSetCursorIconData',[ownedIcon,0n,0n,descriptorAddress])===1n&&display.bitmaps.get(colorBitmap).iconOwner===display.icons.get(ownedIcon),'Static icon initializes by transferring real owned color/mask bitmaps');
 check(await nt('NtUserSetCursorIconData',[ownedIcon,0n,0n,descriptorAddress])===0n,'Already initialized icons cannot replace their bitmap owners');
 check(await nt('NtUserGetIconSize',[ownedIcon,0n,scratch+1200n,scratch+1204n])===1n&&new DataView(m.read(scratch+1200n,8).buffer).getInt32(4,true)===4,'Original icon-size service returns stored frame dimensions and double-height mask geometry');
 check(await nt('NtUserGetIconSize',[ownedIcon,0n,scratch+1200n,scratch+4094n])===0n&&new DataView(m.read(scratch+1200n,4).buffer).getInt32(0,true)===2,'Faulting icon output pointers preserve prior width without partial writes');
 const iconDC=await nt('NtGdiCreateCompatibleDC',[h]);
 check(await nt('NtGdiSelectBitmap',[iconDC,colorBitmap])===stock&&await remove(colorBitmap)===1n&&await nt('NtGdiSelectBitmap',[iconDC,stock])===colorBitmap&&display.bitmaps.has(colorBitmap),'Deselecting a delete-pending icon bitmap preserves its transferred icon owner');
 check(await nt('NtUserDestroyCursor',[ownedIcon,0n])===1n&&!display.icons.has(ownedIcon)&&!display.bitmaps.has(colorBitmap)&&!display.bitmaps.has(maskBitmap)&&await destroy(iconDC)===1n,'Destroying an unshared icon releases each transferred bitmap exactly once');
 check(await nt('NtUserDestroyCursor',[ownedIcon,0n])===0n,'Stale or foreign icon handles cannot destroy a replacement icon');
 // ThreadZeroTlsCell must work before the scheduler starts, as well as in
 // gameplay. Clearing one index updates every owned thread atomically.
 const parentExpansion=scratch+1800n;m.writeLoader(0x72001780n,W.wordBytes(parentExpansion));
 const worker=scheduler.create(p.resolve('gdi32.dll','GetBkMode'),0n,{suspended:true}),slotIndex=7,mainSlot=0x72001480n+BigInt(slotIndex)*8n,workerSlot=worker.teb+0x1480n+BigInt(slotIndex)*8n;
 check(get64(worker.teb+0x1780n)===0n&&get64(0x72001780n)===parentExpansion,'New workers do not inherit the parent dynamic TLS expansion array');m.writeLoader(0x72001780n,W.wordBytes(0n));
 m.writeLoader(scratch+1500n,W.wordBytes(BigInt(slotIndex)).slice(0,4));m.writeLoader(mainSlot,W.wordBytes(0x1111n));m.writeLoader(workerSlot,W.wordBytes(0x2222n));
 const zero=(handle=(1n<<64n)-2n,indexPointer=scratch+1500n,length=4n)=>p.procedure(p.resolve('ntdll.dll','NtSetInformationThread'),[handle,10n,indexPointer,length]);
 check(await zero()===0n&&get64(mainSlot)===0n&&get64(workerSlot)===0n,'Original NtSetInformationThread clears the same dynamic TLS slot in parent and worker during bootstrap');
 m.writeLoader(mainSlot,W.wordBytes(0x1111n));m.writeLoader(workerSlot,W.wordBytes(0x2222n));
 check(await zero((1n<<64n)-2n,scratch+1500n,3n)===BigInt(W.NT.INVALID_PARAMETER)&&await zero((1n<<64n)-2n,scratch+4094n)===BigInt(W.NT.ACCESS_VIOLATION)&&get64(mainSlot)===0x1111n&&get64(workerSlot)===0x2222n,'Malformed TLS index inputs preserve all threads');
 m.writeLoader(scratch+1500n,W.wordBytes(1088n).slice(0,4));
 check(await zero()===BigInt(W.NT.INVALID_PARAMETER)&&get64(mainSlot)===0x1111n&&get64(workerSlot)===0x2222n,'Out-of-range dynamic TLS indices clear no thread');
 m.writeLoader(scratch+1500n,W.wordBytes(BigInt(slotIndex)).slice(0,4));const workerPID=get64(worker.teb+0x40n);m.writeLoader(worker.teb+0x40n,W.wordBytes(0xdeadn));
 check(await zero()===BigInt(W.NT.INVALID_PARAMETER)&&get64(mainSlot)===0x1111n,'Foreign thread identity is rejected before the first TLS slot write');m.writeLoader(worker.teb+0x40n,W.wordBytes(workerPID));
 const expansion=scratch+2048n;m.writeLoader(0x72001780n,W.wordBytes(expansion));m.writeLoader(expansion+8n,W.wordBytes(0x3333n));m.writeLoader(scratch+1500n,W.wordBytes(65n).slice(0,4));
 check(await zero()===0n&&get64(expansion+8n)===0n,'Expansion TLS storage is cleared; absent expansion arrays in other threads are left absent');
 m.writeLoader(worker.teb+0x1780n,W.wordBytes(0xdead0000n));m.writeLoader(expansion+8n,W.wordBytes(0x3333n));
 check(await zero()===BigInt(W.NT.ACCESS_VIOLATION)&&get64(expansion+8n)===0x3333n,'Invalid expansion storage in one thread prevents partial writes to all others');
 m.writeLoader(worker.teb+0x1780n,W.wordBytes(0n));m.writeLoader(0x72001780n,W.wordBytes(0n));
 // Leave a selected, delete-pending bitmap alive to exercise forced teardown.
 const leakedDC=await nt('NtGdiCreateCompatibleDC',[h]),leakedBitmap=await bitmap(8,8,32);
 check(await nt('NtGdiSelectBitmap',[leakedDC,leakedBitmap])===stock&&await remove(leakedBitmap)===1n,'Forced-close fixture owns a genuinely selected deferred-delete bitmap');
 check(await destroy(leakedDC)===1n&&!display.bitmaps.has(leakedBitmap),'Deleting a DC releases a selected deferred-delete bitmap');
 const invalid=await p.procedure(p.resolve('win32u.dll','NtGdiOpenDCW'),[0xdeadbeefn,0n,0n,0n,1n,0n,0n,0n]);
 check(invalid===0n&&display.contexts.size===2&&get64(0x730000f8n)===table,'Invalid Unicode descriptor returns failure and preserves existing owners');
 check(await p.procedure(p.resolve('win32u.dll','NtGdiOpenDCW'),[0n,0n,0n,0n,0n,0n,0n,0n])===0n&&display.contexts.size===2,'Unsupported printer creates no context');
 const oldPointer=get64(0x730000f8n);m.writeLoader(0x730000f8n,W.wordBytes(a));
 check(await p.procedure(p.resolve('win32u.dll','NtGdiDeleteObjectApp'),[h])===0n&&display.contexts.size===2,'Foreign client table pointer cannot release an owned DC');m.writeLoader(0x730000f8n,W.wordBytes(oldPointer));
 check(await destroy(h)===1n&&display.contexts.size===1&&m.read(record.entry,24).every(v=>!v),'Deletion clears stale client handles before attribute storage reuse');
 const replacement=await create();check(replacement!==h&&await caps(h,8)===0n&&await destroy(h)===0n&&display.contexts.size===2,'Reused attribute slot never aliases a stale or foreign handle');
 const handles=[...display.contexts.keys()];while(handles.length<64)handles.push(await create());
 check(handles.every(x=>x>0n)&&new Set(handles.map(String)).size===64,'All bounded context slots receive distinct handles');
 check(await create()===0n&&display.contexts.size===64,'Capacity failure preserves all prior contexts');
 for(const handle of handles)check(await destroy(handle)===1n,'Each bounded owned context is deleted by genuine GDI32');
 check(display.contexts.size===0&&await create()>0n,'Free slots can be allocated after the capacity limit');
 const forcedDC=await nt('NtGdiCreateCompatibleDC',[0n]),forcedBitmap=await bitmap(8,8,32);
 check(await nt('NtGdiSelectBitmap',[forcedDC,forcedBitmap])>0n&&await remove(forcedBitmap)===1n,'Selected bitmap remains owned until process teardown');
 check(await userDC('GetDC',[0n])>0n,'Forced teardown also owns an unreleased common display DC');
 windows.close();p.close();check(m.usage().mappedBytes===0&&display.stats().contexts===0&&display.stats().icons===0&&display.stats().bitmaps===0&&display.stats().bitmapBytes===0&&display.stats().sharedTableBytes===0,'Forced process teardown retires icons, selected bitmaps, leaked DCs and all shared mappings');
 const final=await files.close();check(final.code===0&&final.stats.liveHandlesBeforeCleanup===0,'Original guest file calls retire their real native descriptor owners');
}
console.log(JSON.stringify({passed:true,checks,originalGDI32:true,originalNTServiceRoutes:true,virtualDisplayContexts:true,graphicsRendererQualified:false,gtaVTested:false}));
})().catch(async e=>{console.error(e.stack);await Promise.all(hosts.map(h=>h.close()));process.exitCode=1;});
