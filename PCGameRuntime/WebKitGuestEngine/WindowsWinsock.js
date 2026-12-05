/* Partial, owned Winsock resolver Unix-call table for original Wine.
 * The name belongs to this configured guest computer. Numeric IPv4 name
 * formatting is local; DNS, sockets and unsupported resolver calls never
 * report a successful connection or invent remote data.
 */
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsWinsock=api;
})(globalThis,function(E,W){'use strict';
const TOKEN=0x504357534f434bn,FAULT=10014,UNSUPPORTED=10045,INVALID=10022,FAMILY=10047;
class Resolver {
 constructor(memory,{computerName='PCGames'}={}){
    if(!(memory instanceof E.GuestMemory)||typeof computerName!=='string'||!/^[A-Za-z0-9][A-Za-z0-9-]{0,62}$/.test(computerName))
        throw Error('Bounded owned virtual computer name required');
    this.memory=memory;this.computerName=computerName;this.channel=new E.HostCallChannel(memory);this.calls=[];
 }
 operate(op,param){const m=this.memory;if(!Number.isInteger(op)||op<0||op>4)throw Error('Unregistered Winsock Unix operation');
    if(![3,4].includes(op))return UNSUPPORTED;
    try{
        const raw=m.read(param,op===3?16:48),d=new DataView(raw.buffer),inputs=[{base:param,size:raw.length}],outputs=[],
            output=(base,capacity,text)=>{const bytes=Uint8Array.from([...text].map(c=>c.charCodeAt(0)).concat(0));
                if(!base||capacity<bytes.length||capacity>65536)throw Error('Invalid resolver output');
                m.read(base,bytes.length,E.WRITE);outputs.push({base,size:bytes.length,bytes});};
        if(op===3)output(d.getBigUint64(0,true),d.getUint32(8,true),this.computerName);
        else {
            const address=d.getBigUint64(0,true),length=d.getInt32(8,true),host=d.getBigUint64(16,true),hostBytes=d.getUint32(24,true),
                service=d.getBigUint64(32,true),serviceBytes=d.getUint32(40,true),flags=d.getUint32(44,true);
            if(length<2||length>128)return INVALID;
            const addr=m.read(address,length),a=new DataView(addr.buffer);inputs.push({base:address,size:length});
            if(a.getUint16(0,true)!==2)return FAMILY;if(length<16)return FAULT;
            if(flags&~31)return INVALID;if(flags&4||!host&&!service)return UNSUPPORTED;
            if(host&&!(flags&2)||service&&!(flags&8))return UNSUPPORTED;
            if(host)output(host,hostBytes,Array.from(addr.slice(4,8)).join('.'));
            if(service)output(service,serviceBytes,String(a.getUint16(2,false)));
        }
        for(let i=0;i<outputs.length;i++)for(const other of [...inputs,...outputs.slice(0,i)]){
            const a=outputs[i];if(a.base<other.base+BigInt(other.size)&&other.base<a.base+BigInt(a.size))return INVALID;
        }
        for(const o of outputs)m.writeLoader(o.base,o.bytes);return 0;
    }catch(_){return FAULT;}
 }
 call(){return this.channel.local(state=>{const op=Number(state.registers[2]&0xffffffffn),status=this.operate(op,state.registers[8]);
    this.calls.push({op,status});return status;});}
}
return {Resolver,TOKEN};});
