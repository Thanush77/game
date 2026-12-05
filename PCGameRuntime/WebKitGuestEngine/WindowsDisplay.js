/* Owned display/memory DCs and bitmap storage for the pinned Wine GDI ABI.
 * The configured virtual display supplies geometry/DPI and 32-bit pixel
 * storage and logical font descriptors. There is no GDI font rasterizer,
 * printer or OpenGL pixel-format
 * provider. Unsupported drawing never manufactures GPU capabilities.
 */
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsDisplay=api;
})(globalThis,function(E,W){'use strict';
const IDS=Object.freeze({openDC:0x1246,getDeviceCaps:0x11f4,deleteObject:0x118f,describePixelFormat:0x1190,
    compatibleDC:0x10ae,createBitmap:0x10a7,compatibleBitmap:0x10ad,createDIB:0x10b0,createDDB:0x10b1,
    selectBitmap:0x126b,getObject:0x11c7,getDCObject:0x11f0,getBitmapBits:0x11dd,setBitmapBits:0x1271,stretchDIBits:0x1290,
    userOneParam:0x133d,findIcon:0x13c5,setIcon:0x1548,destroyIcon:0x137f,iconSize:0x1404,
    createPatternBrush:0x10b9,createSolidBrush:0x10bf,selectBrush:0x126c,
    createFont:0x1233,selectFont:0x126e,textMetrics:0x1229,textExtent:0x1227,
    getDC:0x13eb,getDCEx:0x13ec,getWindowDC:0x145e,releaseDC:0x1509}),
    COUNTS=new Map([[IDS.openDC,8],[IDS.getDeviceCaps,2],[IDS.deleteObject,1],[IDS.describePixelFormat,4],
        [IDS.compatibleDC,1],[IDS.createBitmap,5],[IDS.compatibleBitmap,3],[IDS.createDIB,9],[IDS.createDDB,11],
        [IDS.selectBitmap,2],[IDS.getObject,3],[IDS.getDCObject,2],[IDS.getBitmapBits,3],[IDS.setBitmapBits,3],[IDS.stretchDIBits,16],
        [IDS.userOneParam,2],[IDS.findIcon,3],[IDS.setIcon,4],[IDS.destroyIcon,2],[IDS.iconSize,4],
        [IDS.createPatternBrush,3],[IDS.createSolidBrush,2],[IDS.selectBrush,2],
        [IDS.createFont,5],[IDS.selectFont,2],[IDS.textMetrics,3],[IDS.textExtent,8],
        [IDS.getDC,1],[IDS.getDCEx,3],[IDS.getWindowDC,1],[IDS.releaseDC,2]]),
    BASE=0x6c800000n,TABLE_BYTES=24*65536,ATTR_BASE=BASE+BigInt(TABLE_BYTES),ATTR_BYTES=16384,
    BITMAP_BASE=0x6d000000n,BITMAP_END=0x71000000n,STOCK_BITMAP=0x01890034n,MAX_BITMAP_BYTES=32*1024*1024;
// Wine's stock objects occupy predictable indices 32..55. Ordinary handles
// never reuse an index, including after the storage slot has been recycled.
let nextIndex=64,nextIcon=0x65000080;
const view=b=>new DataView(b.buffer,b.byteOffset,b.byteLength),u32=n=>Number(n&0xffffffffn),i32=n=>Number(BigInt.asIntN(32,n));
class DisplayFailure extends Error{constructor(code){super('Display DC error '+code);this.code=code;}}
const fail=code=>{throw new DisplayFailure(code);};
function cell(m,a,n,permission=E.READ){try{if(!a||a<0n||a+BigInt(n)>(1n<<64n))fail(998);return m.read(a,n,permission);}
    catch(e){if(e instanceof DisplayFailure)throw e;fail(998);}}
function name(m,a){if(!a)return null;const d=view(cell(m,a,16)),length=d.getUint16(0,true),maximum=d.getUint16(2,true),buffer=d.getBigUint64(8,true);
    if(length%2||length>510||maximum<length||length&&!buffer)fail(87);
    return new TextDecoder('utf-16le').decode(length?cell(m,buffer,length):new Uint8Array()).toLowerCase();}
function resourceName(m,a){if(!a)return null;const d=view(cell(m,a,16)),length=d.getUint16(0,true),maximum=d.getUint16(2,true),buffer=d.getBigUint64(8,true);
    if(length%2||length>32766||maximum<length||length&&!buffer)fail(87);
    if(!length)return {key:'',atom:Number(buffer&0xffffn)};const bytes=cell(m,buffer,length),v=view(bytes);let key='';
    for(let i=0;i<length;i+=2)key+=String.fromCharCode(v.getUint16(i,true));return {key,atom:0};}
class DisplayServices {
 constructor(process){if(!process?.user||process.busy||process.state!=='prepared'||process.display)throw Error('Idle owned Wine USER process required for display DCs');
    this.process=process;this.memory=process.memory;this.channel=new E.HostCallChannel(this.memory);
    this.contexts=new Map();this.bitmaps=new Map();this.bitmapBytes=0;this.bitmapsCreated=0;this.bitmapsDeleted=0;this.bitmapCopies=0;
    this.icons=new Map();this.iconsCreated=0;this.iconsDeleted=0;
    this.brushes=new Map();this.patternBytes=0;this.brushesCreated=0;this.brushesDeleted=0;
    this.fonts=new Map();this.fontsCreated=0;this.fontsDeleted=0;this.fontSelections=0;this.textMetricFailures=0;
    this.freeSlots=Array.from({length:64},(_,i)=>63-i);this.peb=null;this.closed=false;this.calls=[];this.created=0;this.deleted=0;this.disposed=0;
    const original=process.service.bind(process);this.wrapper=gate=>this.supports(Number(this.memory.state().registers[0]&0xffffffffn))?this.call(gate):original(gate);
    process.user.bindCursorInventory(this);process.service=this.wrapper;process.display=this;
 }
 supports(number){return !this.closed&&COUNTS.has(number)&&(number!==IDS.userOneParam||u32(this.memory.state().registers[2])===0);}
 sharedIconCount(){return [...this.icons.values()].filter(i=>i.shared).length;}
 canRetireThread(thread){return !this.closed&&thread.state==='exited'&&![...this.contexts.values()].some(dc=>dc.leaseTEB===thread.teb);}
 identity(){const m=this.memory,teb=m.state().gsBase;if(!teb)fail(6);
    if(view(cell(m,teb+0x30n,8)).getBigUint64(0,true)!==teb||view(cell(m,teb+0x40n,8)).getBigUint64(0,true)!==this.process.processId)fail(6);
    const peb=view(cell(m,teb+0x60n,8)).getBigUint64(0,true);if(!peb||this.peb&&peb!==this.peb)fail(6);
    const pointer=view(cell(m,peb+0xf8n,8)).getBigUint64(0,true);
    if(pointer!==(this.peb?BASE:0n))fail(6);cell(m,peb+0xf8n,8,E.WRITE);return peb;
 }
 initialize(){if(this.peb)return;const peb=this.identity();
    // Preflight both mappings before publishing the pointer. Shared handle
    // entries are read-only to Windows code; DC_ATTR stays client writable.
    this.memory.mapMany([{address:BASE,size:TABLE_BYTES,permissions:E.READ,owner:this},
        {address:ATTR_BASE,size:ATTR_BYTES,permissions:E.READ|E.WRITE,owner:this}]);
    this.memory.writeLoader(peb+0xf8n,W.wordBytes(BASE));this.peb=peb;
 }
 context(handle){this.identity();const dc=this.contexts.get(handle);if(!dc)fail(6);return dc;}
 bitmap(handle){this.identity();const bitmap=this.bitmaps.get(handle);if(!bitmap)fail(6);
    const mapping=this.memory.mappings.find(r=>r.base===bitmap.address);
    if(mapping?.owner!==bitmap||mapping.size!==bitmap.allocated||mapping.permissions!==(E.READ|E.WRITE))fail(6);
    return bitmap;
 }
 entry(handle,type,attribute=0n,stock=false){const bytes=new Uint8Array(24),v=view(bytes);
    v.setUint16(8,stock?0:Number(this.process.processId&0xffffn),true);v.setUint16(12,Number(handle>>16n),true);
    v.setUint8(14,type&31);v.setBigUint64(16,attribute,true);
    this.memory.writeLoader(BASE+(handle&0xffffn)*24n,bytes);
 }
 createDC(kind){const m=this.memory;this.identity();if(!this.freeSlots.length||nextIndex>65535)fail(8);this.initialize();
        const bitmap=kind==='memory'?this.defaultBitmap():null,brush=this.defaultBrush(),font=this.defaultFont(),
            slot=this.freeSlots[this.freeSlots.length-1],index=nextIndex,handle=(kind==='memory'?0x01410000:0x01010000)+index,
            attribute=ATTR_BASE+BigInt(slot*256),entry=BASE+BigInt(index*24),attr=new Uint8Array(192),v=view(attr),table=new Uint8Array(24),t=view(table),display=this.process.user.stats().display;
        // Layout/defaults come from pinned include/ntgdi.h and win32u/dc.c.
        v.setUint32(0,handle,true);v.setUint32(12,0xffffff,true);v.setUint32(16,0xffffff,true);
        for(const at of [36,40,60,108,112,124,128])v.setInt32(at,1,true);
        for(const [at,value] of [[50,2],[52,1],[54,13],[56,1],[58,1]])v.setUint16(at,value,true);
        v.setInt32(80,kind==='memory'?1:display.width,true);v.setInt32(84,kind==='memory'?1:display.height,true);v.setFloat32(88,10,true);
        t.setUint16(8,Number(this.process.processId&0xffffn),true);t.setUint16(12,kind==='memory'?0x0141:0x0101,true);t.setUint8(14,1);t.setBigUint64(16,attribute,true);
        m.read(entry,24,E.READ);m.read(attribute,192,E.WRITE);
        m.writeLoader(attribute,attr);m.writeLoader(entry,table);this.freeSlots.pop();nextIndex++;
        this.contexts.set(BigInt(handle),{attribute,entry,slot,kind,bitmap:bitmap?.handle??0n,brush:brush.handle,font:font.handle});if(bitmap)bitmap.references++;brush.references++;font.references++;
        this.created++;return handle;
 }
 deleteDC(handle,dc){const m=this.memory;
    m.read(dc.entry,24,E.READ);m.read(dc.attribute,192,E.WRITE);
    m.writeLoader(dc.entry,new Uint8Array(24));m.writeLoader(dc.attribute,new Uint8Array(192));
    this.contexts.delete(handle);this.freeSlots.push(dc.slot);this.deselect(dc.bitmap);this.deselectBrush(dc.brush);this.deselectFont(dc.font);this.deleted++;return 1;
 }
 defaultBitmap(){return this.bitmaps.get(STOCK_BITMAP)||this.allocateBitmap({width:1,height:1,bpp:1,stride:4,topDown:true,dib:false,stock:true});}
 defaultBrush(){if(!this.brushes.has(0x01900020n)){
    for(const [index,color] of [0xffffff,0xc0c0c0,0x808080,0x404040,0,0].entries()){
        const handle=0x01900020n+BigInt(index);this.entry(handle,16,0n,true);
        this.brushes.set(handle,{handle,style:index===5?1:0,color,hatch:0n,stock:true,references:0,deletePending:false,pattern:null});
    }}return this.brushes.get(0x01900020n);
 }
 brush(handle){this.identity();const brush=this.brushes.get(handle);if(!brush)fail(6);return brush;}
 createBrush(color,source=null){this.identity();if(this.brushes.size>=256||nextIndex>65535)fail(8);
    const bitmap=source?this.bitmap(source):null,pattern=bitmap?{width:bitmap.width,height:bitmap.height,bpp:bitmap.bpp,stride:bitmap.stride,topDown:bitmap.topDown,
        colors:bitmap.colors?.slice()||new Uint8Array(),bytes:cell(this.memory,bitmap.address,bitmap.size)}:null;
    if(pattern&&this.patternBytes+pattern.bytes.length>64*1024*1024)fail(8);this.initialize();const handle=BigInt(0x01100000+nextIndex);
    const brush={handle,style:pattern?3:0,color:pattern?0:color&0xffffff,hatch:source||0n,stock:false,references:0,deletePending:false,pattern};
    this.entry(handle,16);nextIndex++;this.brushes.set(handle,brush);this.patternBytes+=pattern?.bytes.length||0;this.brushesCreated++;return Number(handle);
 }
 releaseBrush(brush){if(brush.stock)return;this.brush(brush.handle);
    this.memory.writeLoader(BASE+(brush.handle&0xffffn)*24n,new Uint8Array(24));this.brushes.delete(brush.handle);
    this.patternBytes-=brush.pattern?.bytes.length||0;this.brushesDeleted++;
 }
 deselectBrush(handle){const brush=this.brush(handle);if(!brush.references)throw Error('Brush selection reference underflow');
    brush.references--;if(!brush.references&&brush.deletePending)this.releaseBrush(brush);
 }
 defaultFont(){const handle=0x018a002dn; // SYSTEM_FONT, stock index13 + FIRST_GDI_HANDLE32.
    if(!this.fonts.has(handle)){
        const bytes=new Uint8Array(92),v=view(bytes);v.setInt32(0,16,true);v.setInt32(4,7,true);v.setInt32(16,700,true);bytes[27]=0x22;
        for(const [i,c]of [...'System'].entries())v.setUint16(28+i*2,c.charCodeAt(0),true);
        this.entry(handle,10,0n,true);this.fonts.set(handle,{handle,bytes,stock:true,references:0,deletePending:false});
    }return this.fonts.get(handle);
 }
 font(handle){this.identity();const font=this.fonts.get(handle);if(!font)fail(6);return font;}
 createFont(a){
    // Pinned font.c owns a LOGFONTW, not a rasterized typeface. The extended
    // name/style/script and design vector are intentionally ignored upstream.
    // Private type/flags/data parameters are likewise unused by this Wine ABI.
    if(!a[0])return 0;const size=u32(a[1]);if(![92,348,420].includes(size))fail(87);
    const bytes=cell(this.memory,a[0],92);this.identity();
    if(this.fonts.size>=256||nextIndex>65535)fail(8);this.initialize();
    const handle=BigInt(0x010a0000+nextIndex);this.entry(handle,10);nextIndex++;
    this.fonts.set(handle,{handle,bytes,stock:false,references:0,deletePending:false});this.fontsCreated++;return Number(handle);
 }
 releaseFont(font){if(font.stock)return;this.font(font.handle);
    this.memory.writeLoader(BASE+(font.handle&0xffffn)*24n,new Uint8Array(24));
    this.fonts.delete(font.handle);this.fontsDeleted++;
 }
 deselectFont(handle){const font=this.font(handle);if(!font.references)throw Error('Font selection reference underflow');
    font.references--;if(!font.references&&font.deletePending)this.releaseFont(font);
 }
 allocateBitmap(spec,initial){this.identity();if(this.bitmaps.size>=256||!spec.stock&&nextIndex>65535)fail(8);
    const size=spec.stride*spec.height,allocated=Math.ceil(size/4096)*4096;
    if(!Number.isSafeInteger(size)||size<=0||size>MAX_BITMAP_BYTES||this.bitmapBytes+allocated>Number(BITMAP_END-BITMAP_BASE))fail(8);
    const occupied=[...this.memory.mappings.map(r=>({base:r.base,end:r.base+BigInt(r.size)})),...this.memory.virtualReservations],
        sorted=occupied.filter(r=>r.end>BITMAP_BASE&&r.base<BITMAP_END).sort((a,b)=>a.base<b.base?-1:1);
    let address=BITMAP_BASE;for(const r of sorted){if(address+BigInt(allocated)<=r.base)break;
        if(address<r.end)address=(r.end+4095n)&~4095n;}
    if(address+BigInt(allocated)>BITMAP_END)fail(8);
    this.initialize();const handle=spec.stock?STOCK_BITMAP:BigInt(0x01090000+nextIndex),
        bitmap={...spec,handle,address,size,allocated,references:0,deletePending:false};
    try{this.memory.map(address,allocated,E.READ|E.WRITE,initial||[],bitmap);}catch(e){fail(8);}
    this.entry(handle,9,0n,!!spec.stock);if(!spec.stock)nextIndex++;
    this.bitmaps.set(handle,bitmap);this.bitmapBytes+=allocated;this.bitmapsCreated++;return bitmap;
 }
 makeBitmap(width,height,planes,bpp,bits){if(planes!==1||!width||!height||Math.abs(width)>0x7ffffff||Math.abs(height)>0x7ffffff||bpp>32)fail(87);
    width=Math.abs(width);height=Math.abs(height);bpp=bpp===1?1:[4,8,16,24,32].find(n=>n>=bpp);
    const sourceStride=Math.ceil(width*bpp/16)*2,stride=Math.ceil(width*bpp/32)*4,size=stride*height;
    if(!Number.isSafeInteger(size)||size>MAX_BITMAP_BYTES)fail(8);
    const initial=bits?cell(this.memory,bits,sourceStride*height):null,storage=initial?new Uint8Array(size):null;
    if(initial)for(let y=0;y<height;y++)storage.set(initial.subarray(y*sourceStride,(y+1)*sourceStride),y*stride);
    return Number(this.allocateBitmap({width,height,bpp,stride,topDown:true,dib:false},storage).handle);
 }
 dibSpec(bmi,usage){if(usage!==0)fail(120);const size=view(cell(this.memory,bmi,4)).getUint32(0,true);
    if(![40,108,124].includes(size))fail(120);const raw=cell(this.memory,bmi,size),v=view(raw),width=v.getInt32(4,true),signedHeight=v.getInt32(8,true),bpp=v.getUint16(14,true),compression=v.getUint32(16,true);
    if(width<=0||!signedHeight||signedHeight===-2147483648||v.getUint16(12,true)!==1||![1,4,8,16,24,32].includes(bpp)||![0,3].includes(compression)||compression===3&&![16,32].includes(bpp))fail(87);
    const height=Math.abs(signedHeight),stride=Math.ceil(width*bpp/32)*4;if(stride*height>MAX_BITMAP_BYTES)fail(8);
    let masks=new Uint32Array(3);if(compression===3){const fields=size===40?cell(this.memory,bmi+40n,12):raw.subarray(40,52),d=view(fields);
        masks=Uint32Array.from([0,4,8].map(at=>d.getUint32(at,true)));
        const permitted=bpp===32?0xffffffff:0xffff;if(masks.some(n=>!n||(n&~permitted)!==0)||((masks[0]&masks[1])|(masks[0]&masks[2])|(masks[1]&masks[2])))fail(87);
    }else if(bpp===16)masks=Uint32Array.from([0x7c00,0x3e0,0x1f]);
    let colors=new Uint8Array();if(bpp<=8){const maximum=1<<bpp,count=v.getUint32(32,true)||maximum;if(count>maximum)fail(87);colors=cell(this.memory,bmi+BigInt(size),count*4);}
    const header=raw.slice(0,40),hv=view(header);hv.setUint32(0,40,true);hv.setUint32(20,stride*height,true);hv.setUint32(32,colors.length/4,true);
    if(bpp===16&&compression===0)hv.setUint32(16,3,true);
    return {width,height,bpp,stride,topDown:signedHeight<0,dib:true,header,masks,colors};
 }
 releaseBitmap(bitmap){if(bitmap.stock)return;this.bitmap(bitmap.handle);
    this.memory.writeLoader(BASE+(bitmap.handle&0xffffn)*24n,new Uint8Array(24));this.memory.unmap(bitmap.address);
    this.bitmaps.delete(bitmap.handle);this.bitmapBytes-=bitmap.allocated;this.bitmapsDeleted++;
 }
 createDDB(a){
    // Pinned win32u/dib.c: CreateDIBitmap creates a compatible bitmap, then
    // initializes it from the DIB when CBM_INIT is set. Preserve that format
    // and ownership; a DDB never exposes a guest pixel pointer via GetObject.
    // https://learn.microsoft.com/windows/win32/api/wingdi/nf-wingdi-createdibitmap
    const dc=a[0]?this.context(a[0]):null,width=i32(a[1]),signedHeight=i32(a[2]),init=u32(a[3]),usage=u32(a[6]);
    if(width<=0||!signedHeight||signedHeight===-2147483648||usage>2)fail(87);
    if((init&~4)||u32(a[9])||a[10])fail(120);
    const height=Math.abs(signedHeight),selected=dc?.kind==='memory'?this.bitmap(dc.bitmap):null,
        bpp=dc?(selected?.bpp||32):1,stride=Math.ceil(width*bpp/32)*4,size=stride*height;
    if(!Number.isSafeInteger(size)||size>MAX_BITMAP_BYTES)fail(8);
    let spec={width,height,bpp,stride,topDown:true,dib:false},storage;
    if(selected?.dib){const header=selected.header.slice(),v=view(header);
        v.setInt32(4,width,true);v.setInt32(8,height,true);v.setUint32(20,size,true);
        spec={...spec,topDown:false,dib:true,header,masks:selected.masks.slice(),colors:selected.colors.slice()};
    }
    if(init&4){
        // max_info/max_bits are unused by the pinned Wine wrapper (zero).
        // Nonzero limits need an independently specified ABI; do not silently
        // read beyond a caller-supplied bound.
        if(u32(a[7])||u32(a[8]))fail(120);
        const source=this.dibSpec(a[5],usage),sourceBytes=source.stride*source.height;
        if(source.width!==width||source.height!==height)fail(120);
        if(![1,4,8,24,32].includes(source.bpp)||view(source.header).getUint32(16,true)!==0||
            ![1,32].includes(bpp)||spec.dib&&view(spec.header).getUint32(16,true)!==0)fail(120);
        if(bpp===1&&(source.bpp!==1||source.colors.length!==8||
            [0,4].some(at=>![0,0xffffff].includes(source.colors[at]|source.colors[at+1]<<8|source.colors[at+2]<<16))))fail(120);
        const input=cell(this.memory,a[4],sourceBytes);storage=new Uint8Array(size);
        // Validate every palette lookup and build the complete destination
        // before allocating or publishing a handle. Input and output cannot
        // alias even when a source points into a previously owned bitmap.
        for(let y=0;y<height;y++)for(let x=0;x<width;x++){
            const sourceRow=(source.topDown?y:height-1-y)*source.stride;
            let blue,green,red,alpha=0;
            if(source.bpp<=8){const at=sourceRow+Math.floor(x*source.bpp/8),shift=8-source.bpp-x*source.bpp%8,
                index=(input[at]>>>shift)&((1<<source.bpp)-1),color=index*4;
                if(color+3>=source.colors.length)fail(87);
                [blue,green,red]=source.colors.subarray(color,color+3);
            }else{const at=sourceRow+x*(source.bpp/8);blue=input[at];green=input[at+1];red=input[at+2];if(source.bpp===32)alpha=input[at+3];}
            const row=(spec.topDown?y:height-1-y)*stride;
            if(bpp===32)storage.set([blue,green,red,alpha],row+x*4);
            else if(red===255&&green===255&&blue===255)storage[row+(x>>>3)]|=0x80>>>(x&7);
        }
    }
    return Number(this.allocateBitmap(spec,storage).handle);
 }
 icon(handle){this.identity();const icon=this.icons.get(handle);if(!icon)fail(1402);return icon;}
 setIcon(a){const icon=this.icon(a[0]);if(icon.frame)fail(1402);
    const descriptor=view(cell(this.memory,a[3],48));if(descriptor.getUint32(4,true))fail(120);
    const frame=view(cell(this.memory,descriptor.getBigUint64(16,true),40)),width=frame.getUint32(0,true),height=frame.getUint32(4,true),
        color=frame.getBigUint64(8,true),alpha=frame.getBigUint64(16,true),mask=frame.getBigUint64(24,true),handles=[color,alpha,mask].filter(Boolean),
        module=resourceName(this.memory,a[1]),resource=resourceName(this.memory,a[2]);
    if(!width||!height||width>8192||height>8192||!mask||new Set(handles.map(String)).size!==handles.length)fail(87);
    const bitmaps=handles.map(h=>this.bitmap(h));if(bitmaps.some(b=>b.stock||b.iconOwner||b.references||b.deletePending))fail(5);
    for(const b of bitmaps)if(b.width!==width||b.height!==(b.handle===mask&&!color?height*2:height)||b.bpp!==(b.handle===mask?1:32))fail(87);
    const owned={width,height,color,alpha,mask,hotspot:{x:frame.getInt32(32,true),y:frame.getInt32(36,true)}};
    // Publish only after all descriptors, dimensions and bitmap owners pass.
    icon.frame=owned;icon.module=module;icon.resource=resource;icon.rsrc=descriptor.getBigUint64(40,true);
    icon.shared=!!(descriptor.getUint32(0,true)&0x8000);for(const bitmap of bitmaps)bitmap.iconOwner=icon;return 1;
 }
 destroyIcon(handle){const icon=this.icon(handle);if(icon.shared)return 1;
    const handles=icon.frame?[icon.frame.color,icon.frame.alpha,icon.frame.mask].filter(Boolean):[],bitmaps=handles.map(h=>this.bitmap(h));
    if(bitmaps.some(b=>b.iconOwner!==icon))fail(5);
    this.icons.delete(handle);this.iconsDeleted++;for(const bitmap of bitmaps){bitmap.iconOwner=null;if(bitmap.references)bitmap.deletePending=true;else this.releaseBitmap(bitmap);}return 1;
 }
 deselect(handle){const bitmap=this.bitmaps.get(handle);if(!bitmap)return;if(!bitmap.references)throw Error('Bitmap selection reference underflow');
    bitmap.references--;if(!bitmap.references&&bitmap.deletePending&&!bitmap.iconOwner)this.releaseBitmap(bitmap);
 }
 stretchDIBits(a){const m=this.memory,dc=this.context(a[0]);
    if(dc.kind!=='memory'||u32(a[12])!==0x00cc0020||a[13]||a[14]||a[15])fail(120);
    const attr=view(cell(m,dc.attribute,192)),mode=attr.getUint16(58,true);
    if(attr.getInt32(60,true)!==1||attr.getUint32(44,true)||[100,104,116,120].some(at=>attr.getInt32(at,true))||
        [108,112,124,128].some(at=>attr.getInt32(at,true)!==1))fail(120);
    const [dx,dy,dw,dh,sx,sy,sw,sh]=a.slice(1,9).map(i32);
    if(!dw||!dh||!sw||!sh)return 0;if(dw<0||dh<0||sw<0||sh<0)fail(120);
    const spec=this.dibSpec(a[10],u32(a[11])),bitmap=this.bitmap(dc.bitmap);
    if(![1,4,8,24,32].includes(spec.bpp)||view(spec.header).getUint32(16,true)!==0||![1,32].includes(bitmap.bpp)||bitmap.dib&&view(bitmap.header).getUint32(16,true)!==0)fail(120);
    // Until BLACKONWHITE/WHITEONBLACK downsampling and HALFTONE exist,
    // scaling has the explicitly requested COLORONCOLOR semantics only.
    if((dw!==sw||dh!==sh)&&mode!==3)fail(120);
    if(sx<0||sy<0||sx+sw>spec.width||sy+sh>spec.height)fail(87);
    const left=Math.max(0,dx),top=Math.max(0,dy),right=Math.min(bitmap.width,dx+dw),bottom=Math.min(bitmap.height,dy+dh);
    if(right<=left||bottom<=top)return 0;if((right-left)*(bottom-top)>1024*1024)fail(8);
    // Snapshot the complete source and destination before any mutation.
    // Overlapping guest pointers cannot change a later source scanline.
    const input=cell(m,a[9],spec.stride*spec.height),output=cell(m,bitmap.address,bitmap.size,E.READ|E.WRITE);
    for(let y=top;y<bottom;y++)for(let x=left;x<right;x++){
        const sourceX=sx+Math.floor((x-dx)*sw/dw),sourceY=sy+Math.floor((y-dy)*sh/dh),
            sourceRow=(spec.topDown?sourceY:spec.height-1-sourceY)*spec.stride;
        let b,g,r,alpha=0;
        if(spec.bpp<=8){const at=sourceRow+Math.floor(sourceX*spec.bpp/8),shift=8-spec.bpp-sourceX*spec.bpp%8,index=(input[at]>>>shift)&((1<<spec.bpp)-1);
            if(index*4+3>=spec.colors.length)fail(87);b=spec.colors[index*4];g=spec.colors[index*4+1];r=spec.colors[index*4+2];
        }else{const at=sourceRow+sourceX*(spec.bpp/8);b=input[at];g=input[at+1];r=input[at+2];if(spec.bpp===32)alpha=input[at+3];}
        const row=(bitmap.topDown?y:bitmap.height-1-y)*bitmap.stride;
        if(bitmap.bpp===32){const at=row+x*4;output[at]=b;output[at+1]=g;output[at+2]=r;output[at+3]=alpha;}
        else{const at=row+(x>>>3),mask=0x80>>>(x&7),white=b===255&&g===255&&r===255;output[at]=white?output[at]|mask:output[at]&~mask;}
    }
    m.writeLoader(bitmap.address,output);this.bitmapCopies++;return spec.height;
 }
 operate(number,a){const m=this.memory;
    if(number===IDS.textExtent){
        // font.c get_char_positions[_indices] clears SIZE before consulting
        // a physical font driver. Wine's null driver returns FALSE for
        // nonempty text. Empty text succeeds without reading a string or dxs.
        // Never publish a measured width/height without a rasterizer.
        const count=i32(a[2]);if(count<0)return 0;this.context(a[0]);
        cell(m,a[6],8,E.WRITE);if(!count&&a[4])cell(m,a[4],4,E.WRITE);
        m.writeLoader(a[6],new Uint8Array(8));if(!count&&a[4])m.writeLoader(a[4],new Uint8Array(4));
        this.textMetricFailures+=count?1:0;return count?0:1;
    }
    if(number===IDS.createFont)return this.createFont(a);
    if(number===IDS.getObject&&this.fonts.has(a[0])){const font=this.font(a[0]);
        if(!a[2])return 92;const count=i32(a[1]);if(count<0)fail(87);const length=Math.min(count,92);
        if(length){cell(m,a[2],length,E.WRITE);m.writeLoader(a[2],font.bytes.subarray(0,length));}return length;}
    if(number===IDS.deleteObject&&this.fonts.has(a[0])){const font=this.font(a[0]);if(font.stock)return 1;
        if(font.references)font.deletePending=true;else this.releaseFont(font);return 1;}
    if(number===IDS.createPatternBrush)return this.createBrush(0,a[0]);
    if(number===IDS.createSolidBrush)return this.createBrush(u32(a[0]));
    if(number===IDS.getObject&&this.brushes.has(a[0])){const brush=this.brush(a[0]),length=Math.min(i32(a[1]),16);
        if(!a[2])return 16;if(length<0)fail(87);if(!length)return 0;const bytes=new Uint8Array(16),v=view(bytes);
        v.setUint32(0,brush.style,true);v.setUint32(4,brush.color,true);v.setBigUint64(8,brush.hatch,true);
        cell(m,a[2],length,E.WRITE);m.writeLoader(a[2],bytes.subarray(0,length));return length;
    }
    if(number===IDS.deleteObject&&this.brushes.has(a[0])){const brush=this.brush(a[0]);if(brush.stock)return 1;
        if(brush.references)brush.deletePending=true;else this.releaseBrush(brush);return 1;}
    if(number===IDS.userOneParam){this.identity();if(this.icons.size>=256||nextIcon>0x65fffffc)fail(8);
        const handle=BigInt(nextIcon);nextIcon+=4;this.icons.set(handle,{handle,isIcon:!!u32(a[0]),frame:null,shared:false});this.iconsCreated++;return Number(handle);}
    if(number===IDS.setIcon)return this.setIcon(a);
    if(number===IDS.destroyIcon)return this.destroyIcon(a[0]);
    if(number===IDS.findIcon){this.identity();const inventory=[...this.icons.values()].filter(i=>i.shared&&i.module?.key);
        if(!inventory.length)return 0;const module=resourceName(m,a[0]);
        const found=inventory.reverse().find(i=>i.module.key===module?.key&&i.rsrc===a[2]);return found?Number(found.handle):0;}
    if(number===IDS.iconSize){const icon=this.icon(a[0]);if(u32(a[1])||!icon.frame)fail(1402);
        cell(m,a[2],4,E.WRITE);cell(m,a[3],4,E.WRITE);const width=new Uint8Array(4),height=new Uint8Array(4);
        view(width).setInt32(0,icon.frame.width,true);view(height).setInt32(0,icon.frame.height*2,true);
        m.writeLoader(a[2],width);m.writeLoader(a[3],height);return 1;}
    if([IDS.getDC,IDS.getDCEx,IDS.getWindowDC].includes(number)){
        // Only desktop/common acquisition is bound here. A live window's
        // origin and clipping need their own implementation, not a screen
        // DC substituted for the client area.
        if(a[0]){try{if(!this.process.windows)fail(1400);this.process.windows.window(a[0]);}
            catch(_){fail(1400);}fail(120);}
        if(number===IDS.getDCEx&&(a[1]||(u32(a[2])&~0x10003)))fail(120);
        const handle=BigInt(this.createDC('display'));
        this.contexts.get(handle).leaseTEB=m.state().gsBase;return Number(handle);
    }
    if(number===IDS.releaseDC){this.identity();const dc=this.contexts.get(a[1]);
        // Microsoft ReleaseDC: common/window leases only, on the same thread.
        // Separately created DCs retain their DeleteDC ownership.
        // https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-releasedc
        if(!dc?.leaseTEB||dc.leaseTEB!==m.state().gsBase)return 0;
        return this.deleteDC(a[1],dc);
    }
    if(number===IDS.openDC){const device=name(m,a[0]);if(!u32(a[4])||a[1]||a[2]||a[5]||a[6]||a[7])fail(120);
        if(device&&device!=='display'&&device!=='\\\\.\\display1')fail(1200);return this.createDC('display');
    }
    if(number===IDS.compatibleDC){if(a[0])this.context(a[0]);return this.createDC('memory');}
    if(number===IDS.createBitmap)return this.makeBitmap(i32(a[0]),i32(a[1]),u32(a[2]),u32(a[3]),a[4]);
    if(number===IDS.createDDB)return this.createDDB(a);
    if(number===IDS.createDIB){if(a[8]){cell(m,a[8],8,E.WRITE);m.writeLoader(a[8],W.wordBytes(0n));}if(a[0])this.context(a[0]);
        if(a[1]||a[2]||a[5]||a[6]||a[7])fail(120);
        const spec=this.dibSpec(a[3],u32(a[4])),bitmap=this.allocateBitmap(spec);
        if(a[8])m.writeLoader(a[8],W.wordBytes(bitmap.address));return Number(bitmap.handle);
    }
    if(number===IDS.compatibleBitmap){const dc=this.context(a[0]),width=i32(a[1]),height=i32(a[2]);
        const selected=dc.kind==='memory'?this.bitmap(dc.bitmap):null;
        if(selected?.dib){if(width<=0||height<=0)fail(87);const stride=Math.ceil(width*selected.bpp/32)*4,header=selected.header.slice(),v=view(header);
            v.setInt32(4,width,true);v.setInt32(8,height,true);if(stride*height>MAX_BITMAP_BYTES)fail(8);v.setUint32(20,stride*height,true);
            return Number(this.allocateBitmap({width,height,bpp:selected.bpp,stride,topDown:false,dib:true,header,masks:selected.masks.slice(),colors:selected.colors.slice()}).handle);}
        return this.makeBitmap(width,height,1,selected?.bpp||32,0n);
    }
    if(number===IDS.getObject){const bitmap=this.bitmap(a[0]),count=i32(a[1]);if(!a[2])return 32;
        if(count<32)return 0;const length=bitmap.dib&&count>=104?104:32,bytes=new Uint8Array(length),v=view(bytes);
        v.setInt32(4,bitmap.width,true);v.setInt32(8,bitmap.height,true);v.setInt32(12,bitmap.dib?bitmap.stride:Math.ceil(bitmap.width*bitmap.bpp/16)*2,true);
        v.setUint16(16,1,true);v.setUint16(18,bitmap.bpp,true);v.setBigUint64(24,bitmap.dib?bitmap.address:0n,true);
        if(length===104){bytes.set(bitmap.header,32);v.setInt32(40,bitmap.height,true);bitmap.masks.forEach((n,i)=>v.setUint32(72+i*4,n,true));}
        cell(m,a[2],length,E.WRITE);m.writeLoader(a[2],bytes);return length;
    }
    if(number===IDS.getBitmapBits||number===IDS.setBitmapBits){const bitmap=this.bitmap(a[0]),stride=Math.ceil(bitmap.width*bitmap.bpp/16)*2,maximum=stride*bitmap.height;
        if(!a[2])return number===IDS.getBitmapBits?maximum:0;
        const requested=i32(a[1]),count=Math.min(number===IDS.getBitmapBits?(requested<0?maximum:requested):Math.abs(requested),maximum);
        if(!count)return 0;const set=number===IDS.setBitmapBits,bytes=cell(m,a[2],count,set?E.READ:E.WRITE),output=set?null:new Uint8Array(count);
        for(let offset=0;offset<count;){const y=Math.floor(offset/stride),n=Math.min(stride,count-offset),row=bitmap.topDown?y:bitmap.height-1-y,
            address=bitmap.address+BigInt(row*bitmap.stride);if(set)m.writeLoader(address,bytes.subarray(offset,offset+n));else output.set(cell(m,address,n),offset);offset+=n;}
        if(!set)m.writeLoader(a[2],output);return count;
    }
    if(number===IDS.deleteObject&&this.bitmaps.has(a[0])){const bitmap=this.bitmap(a[0]);if(bitmap.stock)return 1;
        if(bitmap.references||bitmap.iconOwner)bitmap.deletePending=true;else this.releaseBitmap(bitmap);return 1;}
    if(number===IDS.stretchDIBits)return this.stretchDIBits(a);
    const dc=this.context(a[0]);
    if(number===IDS.deleteObject)return dc.leaseTEB?0:this.deleteDC(a[0],dc);
    if(number===IDS.getDCObject){if(u32(a[1])===0x0a0000)return Number(dc.font);if(u32(a[1])===0x100000)return Number(dc.brush);
        if(u32(a[1])!==0x050000)fail(120);if(dc.kind!=='memory')fail(120);return Number(dc.bitmap);}
    if(number===IDS.selectBrush){const brush=this.brush(a[1]),old=dc.brush;if(old===brush.handle)return Number(old);
        brush.references++;dc.brush=brush.handle;this.deselectBrush(old);return Number(old);}
    if(number===IDS.selectFont){const font=this.font(a[1]),old=dc.font;if(old===font.handle)return Number(old);
        // Match Wine's null driver's logical selection and reference ownership.
        // It accepts HFONTs but its GetTextMetrics returns FALSE: no invented
        // glyph measurements or native rendering are published here.
        font.references++;dc.font=font.handle;this.deselectFont(old);this.fontSelections++;return Number(old);}
    if(number===IDS.textMetrics){this.textMetricFailures++;return 0;}
    if(number===IDS.selectBitmap){if(dc.kind!=='memory')return 0;const bitmap=this.bitmap(a[1]),old=dc.bitmap;
        if(old===bitmap.handle)return Number(old);if(!bitmap.stock&&bitmap.references)return 0;
        if(!bitmap.dib&&![1,32].includes(bitmap.bpp))return 0;
        cell(m,dc.attribute+72n,16,E.WRITE);const rect=new Uint8Array(16),v=view(rect);v.setInt32(8,bitmap.width,true);v.setInt32(12,bitmap.height,true);
        m.writeLoader(dc.attribute+72n,rect);bitmap.references++;dc.bitmap=bitmap.handle;this.deselect(old);return Number(old);
    }
    if(number===IDS.describePixelFormat)return 0; // No GL formats registered.
    const {width,height,dpi}=this.process.user.stats().display,cap=u32(a[1]),values=new Map([
        [0,0x300],[2,1],[4,Math.round(width*25.4/dpi)],[6,Math.round(height*25.4/dpi)],
        [8,width],[10,height],[12,32],[14,1],[24,0xffffffff],[88,dpi],[90,dpi],[116,0],[117,height],[118,width]]);
    // Unimplemented acceleration/raster/font/palette capabilities stay zero.
    return values.get(cap)??0;
 }
 call(gate){return this.channel.local(state=>{const number=u32(state.registers[0]),{args}=W.ntArguments(this.memory,COUNTS.get(number),gate);let result,error=0;
    try{result=this.operate(number,args);}catch(e){if(!(e instanceof DisplayFailure))throw e;error=e.code;result=0;
        const out=state.gsBase+0x68n;cell(this.memory,out,4,E.WRITE);const bytes=new Uint8Array(4);view(bytes).setUint32(0,error,true);this.memory.writeLoader(out,bytes);}
    this.calls.push({number,result,error,kind:gate===null?'syscall':'wine-nt'});return result;
 },{wineGate:gate});}
 close(){this.memory.assertMutable();if(this.closed)return;this.closed=true;this.disposed+=this.contexts.size;this.contexts.clear();this.icons.clear();this.brushes.clear();this.fonts.clear();this.patternBytes=0;
    for(const bitmap of this.bitmaps.values()){const mapping=this.memory.mappings.find(r=>r.base===bitmap.address);if(mapping?.owner===bitmap)this.memory.unmap(bitmap.address);}
    this.bitmaps.clear();this.bitmapBytes=0;
    if(this.peb){const p=this.memory.mappings.find(r=>this.peb+0xf8n>=r.base&&this.peb+0x100n<=r.base+BigInt(r.size));
        if(p&&view(this.memory.read(this.peb+0xf8n,8)).getBigUint64(0,true)===BASE)this.memory.writeLoader(this.peb+0xf8n,W.wordBytes(0n));
        for(const address of [BASE,ATTR_BASE]){const mapping=this.memory.mappings.find(r=>r.base===address);if(mapping?.owner===this)this.memory.unmap(address);}
    }this.peb=null;this.freeSlots=[];
 }
 stats(){return {contexts:this.contexts.size,created:this.created,deleted:this.deleted,disposed:this.disposed,
    bitmaps:this.bitmaps.size,bitmapBytes:this.bitmapBytes,bitmapReferences:[...this.bitmaps.values()].reduce((n,b)=>n+b.references,0),
    bitmapsCreated:this.bitmapsCreated,bitmapsDeleted:this.bitmapsDeleted,bitmapCopies:this.bitmapCopies,bitmapSRCCOPY:true,
    icons:this.icons.size,sharedIcons:this.sharedIconCount(),iconsCreated:this.iconsCreated,iconsDeleted:this.iconsDeleted,
    brushes:this.brushes.size,patternBytes:this.patternBytes,brushesCreated:this.brushesCreated,brushesDeleted:this.brushesDeleted,
    fonts:this.fonts.size,fontsCreated:this.fontsCreated,fontsDeleted:this.fontsDeleted,fontSelections:this.fontSelections,
    fontReferences:[...this.fonts.values()].reduce((n,f)=>n+f.references,0),fontRasterization:false,textMetricFailures:this.textMetricFailures,
    sharedTableBytes:this.peb?TABLE_BYTES:0,attributeBytes:this.peb?ATTR_BYTES:0,gdiRasterizer:false,openGLPixelFormats:0,nativePresentation:false,closed:this.closed};}
}
return {DisplayServices,IDS};});
