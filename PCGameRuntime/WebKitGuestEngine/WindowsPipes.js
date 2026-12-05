/* Bounded in-session named pipes. Only real endpoint writes enter queues.
 * Message boundaries, partial reads, disconnects and handle ownership are
 * explicit. No protocol reply, launcher identity or authentication is invented.
 * Synchronous nonblocking pipe mode only; APC/overlapped/blocking I/O fails.
 */
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsPipes=api;
})(globalThis,function(E,W){'use strict';
const FIRST=0x5a100000n,LAST=FIRST+0x100000n,COUNTS=new Map([[0x7f,14],[0x33,6],[0x55,11],[6,9],[8,9],[0x39,10],[0x11,5],[0x27,5],[15,1]]),
    PIPE_EMPTY=0xc00000d9,PIPE_DISCONNECTED=0xc00000b0,PIPE_CONNECTED=0xc00000b2,PIPE_LISTENING=0xc00000b3,PIPE_CLOSING=0xc00000b1;
class Failure extends Error{constructor(status){super('Pipe NTSTATUS '+status.toString(16));this.status=status;}}
const fail=s=>{throw new Failure(s);},view=b=>new DataView(b.buffer,b.byteOffset,b.byteLength),word=W.wordBytes;
class Pipes {
    constructor(){this.bindings=new Map();this.named=new Map();this.instances=new Set();this.calls=[];this.closed=false;this.bytes=0;}
    bind(p){if(this.closed||this.bindings.has(p)||p.state!=='prepared'||p.busy)throw Error('Idle unique pipe address space required');
        this.bindings.set(p,{p,m:p.memory,channel:new E.HostCallChannel(p.memory),handles:new Map(),next:FIRST});}
    cell(b,a,n,permission=E.READ){try{if(!a)fail(W.NT.ACCESS_VIOLATION);return b.m.read(a,n,permission);}catch(e){if(e instanceof Failure)throw e;fail(W.NT.ACCESS_VIOLATION);}}
    distinct(b,outputs,inputs=[]){for(let i=0;i<outputs.length;i++){const a=outputs[i];if(!a.size)continue;this.cell(b,a.address,a.size,E.WRITE);
        for(const other of [...outputs.slice(0,i),...inputs])if(a.address<other.address+BigInt(other.size)&&other.address<a.address+BigInt(a.size))fail(W.NT.INVALID_PARAMETER);}}
    name(b,address){const d=view(this.cell(b,address,48));if(d.getUint32(0,true)!==48)fail(W.NT.INVALID_PARAMETER);
        if(d.getBigUint64(8,true)||d.getBigUint64(32,true)||d.getBigUint64(40,true)||(d.getUint32(24,true)&~0x40))fail(W.NT.NOT_SUPPORTED);
        const desc=d.getBigUint64(16,true),u=view(this.cell(b,desc,16)),length=u.getUint16(0,true),ptr=u.getBigUint64(8,true);
        if(!length||length>2048||length%2||length>u.getUint16(2,true))fail(W.NT.INVALID_PARAMETER);
        const value=new TextDecoder('utf-16le').decode(this.cell(b,ptr,length));
        if(!/^\\\?\?\\pipe\\[^\\/\0:]+$/i.test(value))fail(W.NT.NOT_SUPPORTED);
        return {value,key:value.toLowerCase(),inputs:[{address,size:48},{address:desc,size:16},{address:ptr,size:length}]};}
    supports(p,n,gate){const b=this.bindings.get(p);if(!b)return false;const h=b.m.state().registers[10];
        if(n===0x7f)return true;if(this.owns(h)&&COUNTS.has(n))return true;
        if(n===0x33||n===0x55)try{const a=W.ntArguments(b.m,COUNTS.get(n),gate).args;this.name(b,a[2]);return true;}catch(_){}
        return false;}
    owns(h){return h>=FIRST&&h<LAST;}
    iosb(b,address,status,information=0){b.m.writeLoader(address,Uint8Array.from([...word(BigInt(status)),...word(BigInt(information))]));}
    publish(b,endpoint){if(b.handles.size>=32||b.next>=LAST)fail(W.NT.NO_MEMORY);const h=b.next;b.next+=8n;b.handles.set(h,endpoint);endpoint.binding=b;endpoint.handle=h;return h;}
    endpoint(b,h){const e=b.handles.get(h);if(!e)fail(W.NT.INVALID_HANDLE);return e;}
    discard(e){if(e.closed)return;e.closed=true;this.bytes-=e.queue.reduce((n,x)=>n+x.length,0);e.queue=[];const instance=e.instance;
        if(e.server)instance.server=null;else instance.client=null;
        if(!instance.server&&!instance.client){this.instances.delete(instance);const list=this.named.get(instance.key);
            if(list){const remaining=list.filter(i=>i!==instance);if(remaining.length)this.named.set(instance.key,remaining);else this.named.delete(instance.key);}}}
    operate(b,n,a){
        if(n===15){const e=this.endpoint(b,a[0]);b.handles.delete(a[0]);this.discard(e);return 0;}
        if(n===0x7f||n===0x33||n===0x55){const name=this.name(b,a[2]),outputs=[{address:a[0],size:8},{address:a[3],size:16}];this.distinct(b,outputs,name.inputs);
            const access=Number(a[1]&0xffffffffn),share=Number(a[n===0x7f?4:n===0x33?4:6]&0xffffffffn),
                disposition=n===0x33?1:Number(a[n===0x7f?5:7]&0xffffffffn),options=Number(a[n===0x7f?6:n===0x33?5:8]&0xffffffffn);
            if(BigInt(access)&~0xc012019fn||(share&~3)||![0x20,0x60].includes(options))return W.NT.NOT_SUPPORTED;
            let instance,endpoint;
            if(n===0x7f){const type=Number(a[7]&0xffffffffn),readMode=Number(a[8]&0xffffffffn),completion=Number(a[9]&0xffffffffn),
                    maximum=Number(a[10]&0xffffffffn),input=Number(a[11]&0xffffffffn),output=Number(a[12]&0xffffffffn);
                if(disposition!==3||type>1||readMode>1||readMode&&!type||completion!==1||!maximum||!input||!output||input>65536||output>65536)return W.NT.NOT_SUPPORTED;
                if(a[13])this.cell(b,a[13],8);
                const list=this.named.get(name.key)||[];
                if(list.length>=maximum)return 0xc00000ae;if(this.instances.size>=8)return W.NT.NO_MEMORY;
                instance={key:name.key,type,maximum,input,output,server:null,client:null,state:2};
                endpoint={instance,server:true,access,readMode,completion,queue:[],closed:false};instance.server=endpoint;
                const h=this.publish(b,endpoint);list.push(instance);this.named.set(name.key,list);this.instances.add(instance);
                b.m.writeLoader(a[0],word(h));this.iosb(b,a[3],0,2);return 0;
            }
            if(disposition!==1||n===0x55&&(a[4]||a[9]||(a[10]&0xffffffffn)))return W.NT.NOT_SUPPORTED;
            const list=this.named.get(name.key);if(!list)return 0xc0000034;
            instance=list.find(i=>i.server&&!i.client&&i.state===2);if(!instance)return 0xc00000ae;
            const canRead=!!(access&0x80000001),canWrite=!!(access&0x40000002),s=instance.server;
            if(canRead&&!(s.access&0x40000002)||canWrite&&!(s.access&0x80000001))return 0xc0000022;
            endpoint={instance,server:false,access,readMode:0,completion:1,queue:[],closed:false};const h=this.publish(b,endpoint);
            instance.client=endpoint;instance.state=3;b.m.writeLoader(a[0],word(h));this.iosb(b,a[3],0,1);return 0;
        }
        const e=this.endpoint(b,a[0]),instance=e.instance,peer=()=>e.server?instance.client:instance.server;
        if(n===6||n===8){const length=Number(a[6]&0xffffffffn),inputs=[],outputs=[{address:a[4],size:16}];
            if(length>65536)return W.NT.NOT_SUPPORTED;if(n===6)outputs.push({address:a[5],size:length});else if(length){this.cell(b,a[5],length);inputs.push({address:a[5],size:length});}
            this.distinct(b,outputs,inputs);const done=(status,count=0)=>{this.iosb(b,a[4],status,count);return status;};
            if(a[1]||a[2]||a[3]||a[7]||a[8])return done(W.NT.NOT_SUPPORTED);
            if(n===6&&!(e.access&0x80000001)||n===8&&!(e.access&0x40000002))return done(0xc0000022);
            if(!length)return done(0);
            if(instance.state!==3)return done(instance.state===2?PIPE_LISTENING:PIPE_DISCONNECTED);
            if(n===8){const p=peer();if(!p)return done(PIPE_CLOSING);const quota=e.server?instance.output:instance.input,
                    used=p.queue.reduce((n,x)=>n+x.length,0);if(length>quota-used||this.bytes+length>262144)return done(W.NT.NOT_SUPPORTED);
                p.queue.push(Uint8Array.from(b.m.read(a[5],length)));this.bytes+=length;return done(0,length);}
            if(!e.queue.length)return done(peer()?PIPE_EMPTY:PIPE_CLOSING);
            const available=e.queue.reduce((n,x)=>n+x.length,0),truncated=!!e.readMode&&length<e.queue[0].length,
                count=Math.min(length,e.readMode?e.queue[0].length:available),data=new Uint8Array(count);let at=0;
            while(at<count){const front=e.queue[0],take=Math.min(front.length,count-at);data.set(front.slice(0,take),at);at+=take;
                if(take===front.length)e.queue.shift();else e.queue[0]=front.slice(take);}
            this.bytes-=count;b.m.writeLoader(a[5],data);return done(truncated?0x80000005:0,count);
        }
        if(n===0x39){this.distinct(b,[{address:a[4],size:16},{address:a[8],size:Number(a[9]&0xffffffffn)}]);
            const op=Number(a[5]&0xffffffffn),done=status=>{this.iosb(b,a[4],status);return status;};
            if(a[1]||a[2]||a[3]||a[6]||(a[7]&0xffffffffn)||a[8]||(a[9]&0xffffffffn))return done(W.NT.NOT_SUPPORTED);
            if(!e.server)return done(W.NT.INVALID_PARAMETER);
            if(op===0x110008)return done(instance.state===3?PIPE_CONNECTED:instance.state===2?PIPE_LISTENING:PIPE_DISCONNECTED);
            if(op===0x110004){if(instance.state!==3)return done(PIPE_DISCONNECTED);instance.state=1;
                for(const endpoint of [instance.server,instance.client])if(endpoint){this.bytes-=endpoint.queue.reduce((n,x)=>n+x.length,0);endpoint.queue=[];}return done(0);}
            return done(W.NT.NOT_SUPPORTED);
        }
        if(n===0x11||n===0x27){const type=Number(a[4]&0xffffffffn),size=type===23?8:type===24?40:0,length=Number(a[3]&0xffffffffn);
            if(!size||n===0x27&&type!==23)return W.NT.NOT_SUPPORTED;
            if(length<size)return W.NT.INFO_LENGTH;this.distinct(b,[{address:a[1],size:16},...(n===0x11?[{address:a[2],size}]:[])],n===0x27?[{address:a[2],size}]:[]);
            if(n===0x27){const v=view(this.cell(b,a[2],8)),mode=v.getUint32(0,true),completion=v.getUint32(4,true);
                if(mode>1||mode&&!instance.type||completion!==1)return W.NT.NOT_SUPPORTED;e.readMode=mode;e.completion=completion;}
            else {const bytes=new Uint8Array(size),v=view(bytes);if(type===23){v.setUint32(0,e.readMode,true);v.setUint32(4,e.completion,true);}
                else {const values=[instance.type,2,instance.maximum,(this.named.get(instance.key)||[]).length,instance.input,
                    e.queue.reduce((n,x)=>n+x.length,0),instance.output,instance.output-(peer()?.queue.reduce((n,x)=>n+x.length,0)||0),instance.state,e.server?1:0];
                    values.forEach((n,i)=>v.setUint32(i*4,n,true));}b.m.writeLoader(a[2],bytes);}
            this.iosb(b,a[1],0,size);return 0;}
        return W.NT.NOT_SUPPORTED;
    }
    call(p,gate){const b=this.bindings.get(p);if(!b||this.closed)throw Error('Owned pipe binding required');
        return b.channel.local(()=>{const n=Number(b.m.state().registers[0]&0xffffffffn),a=W.ntArguments(b.m,COUNTS.get(n),gate).args;let status;
            try{status=this.operate(b,n,a);}catch(e){if(!(e instanceof Failure))throw e;status=e.status;}
            this.calls.push({processId:String(p.processId),number:n,status});return status;},{wineGate:gate});}
    stats(){return {instances:this.instances.size,names:this.named.size,handles:[...this.bindings.values()].reduce((n,b)=>n+b.handles.size,0),queuedBytes:this.bytes};}
    close(){for(const b of this.bindings.values())for(const e of b.handles.values())this.discard(e);
        this.bindings.clear();this.named.clear();this.instances.clear();this.bytes=0;this.closed=true;}
}
return {Pipes};});
