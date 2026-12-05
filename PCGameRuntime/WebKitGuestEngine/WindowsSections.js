// Bounded anonymous, page-file-backed sections. One live view per section;
// unsupported shared simultaneous views, named/file/image sections fail.
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsSections=api;
})(globalThis,function(E,W){'use strict';
const IDS={create:0x4a,map:0x28,unmap:0x2a,query:0x51,close:15},counts=new Map([[0x4a,7],[0x28,10],[0x2a,2],[0x51,5],[15,1]]),
    FIRST=0x5d100000n,LAST=FIRST+0x100000n,CURRENT=(1n<<64n)-1n;
class Failure extends Error{constructor(status){super('Section NTSTATUS '+status.toString(16));this.status=status;}}
const fail=s=>{throw new Failure(s);},v=b=>new DataView(b.buffer,b.byteOffset,b.byteLength);
class Sections {
    constructor(p){if(p.busy||p.state!=='prepared'||p.sections)throw Error('One idle owned section provider required');
        this.p=p;this.m=p.memory;this.channel=new E.HostCallChannel(this.m);this.handles=new Map();this.objects=new Set();this.views=new Map();
        this.next=FIRST;this.bytes=0;this.calls=[];this.created=0;this.mapped=0;this.unmapped=0;this.closed=false;p.sections=this;}
    owns(h){return h>=FIRST&&h<LAST;}
    supports(n){return !this.closed&&counts.has(n)&&(n!==IDS.close||this.owns(this.m.state().registers[10]));}
    cell(a,n,permission=E.READ){try{if(!a)fail(W.NT.ACCESS_VIOLATION);return this.m.read(a,n,permission);}catch(e){if(e instanceof Failure)throw e;fail(W.NT.ACCESS_VIOLATION);}}
    outputs(ranges,inputs=[]){for(let i=0;i<ranges.length;i++){
        const a=ranges[i];this.cell(a.address,a.size,E.WRITE);
        if(a.address%BigInt(a.size===4?4:8))fail(0x80000002);
        for(const b of [...ranges.slice(0,i),...inputs])if(a.address<b.address+BigInt(b.size)&&b.address<a.address+BigInt(a.size))fail(W.NT.INVALID_PARAMETER);
    }}
    object(h,right=0){const o=this.handles.get(h);if(!o)fail(W.NT.INVALID_HANDLE);if((o.access&right)!==right)fail(0xc0000022);return o;}
    retire(o){if(!o.open&&!o.view){this.objects.delete(o);this.bytes-=o.size;o.data=null;}}
    unmap(view){const o=view.object,snapshot=this.m.read(view.base,view.size,0);
        if(this.m.mappings.some(r=>r.base<view.base+BigInt(view.size)&&view.base<r.base+BigInt(r.size)&&r.owner!==view))fail(W.NT.NOT_SUPPORTED);
        this.m.unmapRange(view.base,view.size);o.data.set(snapshot);o.view=null;this.views.delete(view.base);this.unmapped++;this.retire(o);}
    operate(n,a){
        if(n===IDS.create){
            const access=a[1]&0xffffffffn,protection=a[4]&0xffffffffn,attributes=a[5]&0xffffffffn;
            const inputs=[];if(a[2]){const d=v(this.cell(a[2],48));inputs.push({address:a[2],size:48});
                if(d.getUint32(0,true)!==48)fail(W.NT.INVALID_PARAMETER);
                if(d.getBigUint64(8,true)||d.getBigUint64(16,true)||(d.getUint32(24,true)&~0x82)||d.getBigUint64(32,true)||d.getBigUint64(40,true))fail(W.NT.NOT_SUPPORTED);}
            const raw=v(this.cell(a[3],8)).getBigInt64(0,true);inputs.push({address:a[3],size:8});
            this.outputs([{address:a[0],size:8}],inputs);
            this.m.writeLoader(a[0],W.wordBytes(0n));
            if(a[6]||attributes!==0x8000000n||![2n,4n].includes(protection)||(access&~0xf001fn))fail(W.NT.NOT_SUPPORTED);
            if(raw<=0n)fail(W.NT.INVALID_PARAMETER);if(raw>16n*1024n*1024n)fail(W.NT.NO_MEMORY);
            const size=Math.ceil(Number(raw)/4096)*4096;
            if(this.objects.size>=16||size>64*1024*1024-this.bytes||this.next>=LAST)fail(W.NT.NO_MEMORY);
            let data;try{data=new Uint8Array(size);}catch(_){fail(W.NT.NO_MEMORY);}
            const handle=this.next,o={handle,access:Number(access),protection:Number(protection),size,data,open:true,view:null};
            this.m.writeLoader(a[0],W.wordBytes(handle));this.next+=8n;this.handles.set(handle,o);this.objects.add(o);this.bytes+=size;this.created++;return 0;
        }
        if(n===IDS.close){const o=this.object(a[0]);this.handles.delete(a[0]);o.open=false;this.retire(o);return 0;}
        if(n===IDS.unmap){if(a[0]!==CURRENT)fail(W.NT.INVALID_HANDLE);
            const view=[...this.views.values()].find(r=>a[1]>=r.base&&a[1]<r.base+BigInt(r.size));if(!view)fail(0xc0000019);
            this.unmap(view);return 0;}
        const protection=n===IDS.map?a[9]&0xffffffffn:0n,o=this.object(a[0],n===IDS.query?1:protection===4n?2:4);
        if(n===IDS.query){if((a[1]&0xffffffffn)!==0n)fail(W.NT.INVALID_INFO_CLASS);
            const outs=[];if(a[4])outs.push({address:a[4],size:8});if(a[3]>=24n)outs.push({address:a[2],size:24});
            this.outputs(outs);if(a[3]<24n){if(a[4])this.m.writeLoader(a[4],W.wordBytes(24n));return W.NT.INFO_LENGTH;}
            const data=new Uint8Array(24),d=v(data);d.setUint32(8,0x8000000,true);d.setBigUint64(16,BigInt(o.size),true);
            this.m.writeLoader(a[2],data);if(a[4])this.m.writeLoader(a[4],W.wordBytes(24n));return 0;}
        if(a[1]!==CURRENT)fail(W.NT.INVALID_HANDLE);
        const base=v(this.cell(a[2],8)).getBigUint64(0,true),wanted=v(this.cell(a[6],8)).getBigUint64(0,true),inputs=[];
        let offset=0n;if(a[5]){offset=v(this.cell(a[5],8)).getBigUint64(0,true);inputs.push({address:a[5],size:8});}
        this.outputs([{address:a[2],size:8},{address:a[6],size:8}],inputs);
        if(o.view||a[3]||offset||a[4]>BigInt(o.size)||![1n,2n].includes(a[7]&0xffffffffn)||(a[8]&0xffffffffn)||![2n,4n].includes(protection)||protection===4n&&o.protection!==4)
            fail(W.NT.NOT_SUPPORTED);
        if(base%65536n)fail(0xc0000220);if(wanted>BigInt(o.size))fail(W.NT.INVALID_PARAMETER);
        const size=wanted?Math.ceil(Number(wanted)/4096)*4096:o.size;let chosen;
        try{chosen=this.p.vm.choose(base,BigInt(size));}catch(e){if(Number.isInteger(e.status))fail(e.status);throw e;}
        const view={base:chosen,size,object:o};
        try{this.m.map(chosen,size,protection===4n?E.READ|E.WRITE:E.READ,o.data.slice(0,size),view);}catch(_){fail(W.NT.NO_MEMORY);}
        this.m.writeLoader(a[2],W.wordBytes(chosen));this.m.writeLoader(a[6],W.wordBytes(BigInt(size)));
        o.view=view;this.views.set(chosen,view);this.mapped++;return 0;
    }
    call(gate){return this.channel.local(()=>{const n=Number(this.m.state().registers[0]&0xffffffffn),a=W.ntArguments(this.m,counts.get(n),gate).args;let status;
        try{status=this.operate(n,a);}catch(e){if(!(e instanceof Failure))throw e;status=e.status;}
        this.calls.push({number:n,status,args:a.map(x=>x.toString(16)),kind:gate===null?'syscall':'wine-nt'});return status;},{wineGate:gate});}
    stats(){return {created:this.created,mapped:this.mapped,unmapped:this.unmapped,liveHandles:this.handles.size,liveSections:this.objects.size,
        liveViews:this.views.size,bytes:this.bytes,singleConcurrentView:true,nativeExecutableAllocation:false};}
    close(){if(this.closed)return;for(const view of [...this.views.values()])this.unmap(view);
        this.handles.clear();this.objects.clear();this.bytes=0;this.closed=true;}
}
return {Sections,IDS};});
