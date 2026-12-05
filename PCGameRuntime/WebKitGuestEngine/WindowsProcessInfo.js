// Enumerates the actual owned guest process and its actual Windows threads.
// Host processes and invented launcher/service identities are never reported.
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsProcessInfo=api;
})(globalThis,function(E,W){'use strict';
const FIRST=0x5c100000n,LAST=FIRST+0x100000n,CURRENT=(1n<<64n)-1n,
    COUNTS=new Map([[0x36,4],[0x26,4],[0x19,5],[0x3f,5],[15,1]]);
class ProcessInfo {
    constructor(p,{processes=null}={}){if(p.state!=='prepared'||p.busy||processes!==null&&typeof processes!=='function')throw Error('Idle owned process information required');this.p=p;this.m=p.memory;
        this.channel=new E.HostCallChannel(this.m);this.created=BigInt(Date.now())*10000n+116444736000000000n;this.calls=[];this.handles=new Map();this.targets=new Map();this.next=FIRST;
        this.processes=processes||(()=>[{process:p,parentId:0n,created:this.created,exitCode:null}]);}
    owns(h){return h>=FIRST&&h<LAST;}
    supports(n){const s=this.m.state();return n===0x36&&Number(s.registers[10]&0xffffffffn)===5||n===0x26||n===0x3f||
        n===15&&this.owns(s.registers[10])||n===0x19&&(this.owns(s.registers[10])||s.registers[10]===CURRENT&&[0,21,26,27,43].includes(Number(s.registers[2]&0xffffffffn)));}
    access(h,right){if(h===CURRENT)return true;const access=this.handles.get(h);return access!==undefined&&(access&right)===right;}
    snapshot(a){const m=this.m,records=this.processes().filter(r=>!['closed','exited','failed'].includes(r.process.state)&&!['exited','failed'].includes(r.state)),rows=[];
        if(records.length>4)return W.NT.NOT_SUPPORTED;
        for(const record of records){const p=record.process,threads=p.scheduler?.threads.filter(t=>t.state!=='exited')||[],
            list=p.scheduler?.threads.length?threads:[{id:p.threadId,state:record.state||'ready',startAddress:p.modules.get(p.main).image.base+BigInt(p.modules.get(p.main).image.entry)}];
            if(list.length>8)return W.NT.NOT_SUPPORTED;
            const text=p.imagePath.split('\\').at(-1);
            rows.push({record,p,list,text,size:Math.ceil((256+list.length*80+(text.length+1)*2)/8)*8});}
        const size=rows.reduce((n,r)=>n+r.size,0),capacity=Number(a[2]&0xffffffffn),length=a[3];
        try{
            if(length){if(length%4n)return 0x80000002;m.read(length,4,E.WRITE);}
            if(capacity>=size){if(!a[1])return W.NT.ACCESS_VIOLATION;if(a[1]%8n)return 0x80000002;m.read(a[1],size,E.WRITE);
                if(length&&length<a[1]+BigInt(size)&&a[1]<length+4n)return W.NT.INVALID_PARAMETER;}
        }catch(_){return W.NT.ACCESS_VIOLATION;}
        if(capacity<size){if(length)m.writeLoader(length,W.wordBytes(BigInt(size)).slice(0,4));return W.NT.INFO_LENGTH;}
        const b=new Uint8Array(size),v=new DataView(b.buffer);let offset=0;
        for(const [index,{record,p,list,text,size:extent}] of rows.entries()){
            const u=p.memory.usage(),name=offset+256+list.length*80,created=record.created||this.created;
            v.setUint32(offset,index<rows.length-1?extent:0,true);v.setUint32(offset+4,list.length,true);v.setBigUint64(offset+8,BigInt(u.mappedBytes),true);v.setUint32(offset+20,list.length,true);
            v.setBigUint64(offset+32,created,true);v.setUint16(offset+56,text.length*2,true);v.setUint16(offset+58,(text.length+1)*2,true);
            v.setBigUint64(offset+64,a[1]+BigInt(name),true);v.setInt32(offset+72,8,true);v.setBigUint64(offset+80,p.processId,true);v.setBigUint64(offset+88,record.parentId||0n,true);
            v.setUint32(offset+96,(p.scheduler?.objects.size||0)+(p.startup?.handles.size||0)+(p.sections?.handles.size||0)+(p.processInfo?.handles.size||0),true);
            for(const at of [112,120,136,144,184,192,200])v.setBigUint64(offset+at,BigInt(u.mappedBytes),true);
            for(const [i,t] of list.entries()){const at=offset+256+i*80;v.setBigUint64(at+16,created,true);v.setBigUint64(at+32,t.startAddress||0n,true);
                v.setBigUint64(at+40,p.processId,true);v.setBigUint64(at+48,t.id,true);v.setInt32(at+56,8,true);v.setInt32(at+60,8,true);
                v.setUint32(at+68,t===p.scheduler?.current?2:t.state==='waiting'||t.state==='suspended'?5:1,true);}
            for(let i=0;i<text.length;i++)v.setUint16(name+i*2,text.charCodeAt(i),true);offset+=extent;
        }
        m.writeLoader(a[1],b);if(length)m.writeLoader(length,W.wordBytes(BigInt(size)).slice(0,4));return 0;
    }
    operate(n,a){const m=this.m,p=this.p,v=b=>new DataView(b.buffer,b.byteOffset,b.byteLength);
        if(n===0x36)return this.snapshot(a);
        if(n===15){if(!this.handles.delete(a[0]))return W.NT.INVALID_HANDLE;this.targets.delete(a[0]);return 0;}
        if(n===0x26){try{
            if(!a[0]||a[0]%8n)return W.NT.ACCESS_VIOLATION;m.read(a[0],8,E.WRITE);
            const id=v(m.read(a[3],16)),attributes=v(m.read(a[2],48));
            if(a[0]<a[3]+16n&&a[3]<a[0]+8n||a[0]<a[2]+48n&&a[2]<a[0]+8n)return W.NT.INVALID_PARAMETER;
            m.writeLoader(a[0],W.wordBytes(0n));
            if(attributes.getUint32(0,true)!==48)return W.NT.INVALID_PARAMETER;
            if(attributes.getBigUint64(8,true)||attributes.getBigUint64(16,true)||attributes.getBigUint64(32,true)||attributes.getBigUint64(40,true)||
                (attributes.getUint32(24,true)&~0x42))return W.NT.NOT_SUPPORTED;
            const target=this.processes().find(r=>r.process.processId===id.getBigUint64(0,true)&&r.process.state!=='closed');
            if(!target||id.getBigUint64(8,true))return 0xc000000b;
            const access=Number(a[1]&0xffffffffn);if(access&~0x1f1410)return 0xc0000022;
            if(this.handles.size>=16||this.next>=LAST)return W.NT.NO_MEMORY;
            const h=this.next;this.next+=8n;this.handles.set(h,access);this.targets.set(h,target);m.writeLoader(a[0],W.wordBytes(h));return 0;
        }catch(_){return W.NT.ACCESS_VIOLATION;}}
        if(n===0x19){
            if(a[0]!==CURRENT&&!this.handles.has(a[0]))return W.NT.INVALID_HANDLE;
            if(a[0]!==CURRENT&&!this.access(a[0],0x400)&&!this.access(a[0],0x1000))return 0xc0000022;
            const target=a[0]===CURRENT?this.processes().find(r=>r.process===p):this.targets.get(a[0]),owner=target?.process||p;
            const type=Number(a[1]&0xffffffffn),text=type===27?'\\??\\'+owner.imagePath:owner.imagePath,
                size=type===0?48:[21,26].includes(type)?8:[27,43].includes(type)?16+(text.length+1)*2:0,capacity=Number(a[3]&0xffffffffn);
            if(!size)return W.NT.INVALID_INFO_CLASS;
            try{if(a[4])m.read(a[4],4,E.WRITE);if(capacity>=size){m.read(a[2],size,E.WRITE);
                if(a[4]&&a[4]<a[2]+BigInt(size)&&a[2]<a[4]+4n)return W.NT.INVALID_PARAMETER;}}
            catch(_){return W.NT.ACCESS_VIOLATION;}
            if(capacity<size){if(a[4])m.writeLoader(a[4],W.wordBytes(BigInt(size)).slice(0,4));return W.NT.INFO_LENGTH;}
            const b=new Uint8Array(size),d=v(b);
            if(type===0){d.setUint32(0,owner.state==='exited'?Number(target?.exitCode||0n):0x103,true);d.setBigUint64(8,0x73000000n,true);d.setBigUint64(16,owner.memory.cpuModel.affinityMask,true);
                d.setInt32(24,8,true);d.setBigUint64(32,owner.processId,true);d.setBigUint64(40,target?.parentId||0n,true);}
            else if(type===21)d.setBigUint64(0,owner.memory.cpuModel.affinityMask,true);
            else if(type!==26){d.setUint16(0,text.length*2,true);d.setUint16(2,(text.length+1)*2,true);d.setBigUint64(8,a[2]+16n,true);
                for(let i=0;i<text.length;i++)d.setUint16(16+i*2,text.charCodeAt(i),true);}
            m.writeLoader(a[2],b);if(a[4])m.writeLoader(a[4],W.wordBytes(BigInt(size)).slice(0,4));return 0;
        }
        if(a[0]!==CURRENT&&!this.handles.has(a[0]))return W.NT.INVALID_HANDLE;
        if(!this.access(a[0],0x10))return 0xc0000022;
        if(a[3]>1048576n||a[1]+a[3]>1n<<64n)return W.NT.NOT_SUPPORTED;
        const size=Number(a[3]);try{if(size)m.read(a[2],size,E.WRITE);if(a[4]){m.read(a[4],8,E.WRITE);
            if(a[4]<a[2]+a[3]&&a[2]<a[4]+8n)return W.NT.INVALID_PARAMETER;}}
        catch(_){return W.NT.ACCESS_VIOLATION;}
        const source=a[0]===CURRENT?m:this.targets.get(a[0]).process.memory;
        let end=a[1];for(const r of source.mappings.slice().sort((a,b)=>a.base<b.base?-1:1)){
            const last=r.base+BigInt(r.size);if(end>=last)continue;if(end<r.base||!(r.permissions&E.READ))break;
            end=last<a[1]+a[3]?last:a[1]+a[3];if(end===a[1]+a[3])break;}
        const count=Number(end-a[1]);if(count)m.writeLoader(a[2],source.read(a[1],count));
        if(a[4])m.writeLoader(a[4],W.wordBytes(BigInt(count)));return count===size?0:0x8000000d;
    }
    call(gate){return this.channel.local(()=>{const n=Number(this.m.state().registers[0]&0xffffffffn),a=W.ntArguments(this.m,COUNTS.get(n),gate).args,
        status=this.operate(n,a);this.calls.push({number:n,class:n===0x36?5:null,status});return status;},{wineGate:gate});}
    close(){this.handles.clear();this.targets.clear();}
}
return {ProcessInfo};});
