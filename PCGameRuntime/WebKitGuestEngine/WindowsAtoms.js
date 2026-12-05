/* Session-owned NT global atoms, with the pinned Wine NLS case table.
 * Atom identities refer only to copied names and reference counts; they do
 * not stand in for windows, device objects, game licenses or host accounts.
 */
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsAtoms=api;
})(globalThis,function(E,W){'use strict';
const IDS=Object.freeze({add:0x47,find:0x14,remove:0x8c,query:0xbf}),
    COUNTS=new Map([[IDS.add,3],[IDS.find,3],[IDS.remove,1],[IDS.query,5]]),view=b=>new DataView(b.buffer,b.byteOffset,b.byteLength),u32=n=>Number(n&0xffffffffn);
class AtomFailure extends Error{constructor(status){super('NT atom status '+status.toString(16));this.status=status;}}
const fail=status=>{throw new AtomFailure(status);};
function cell(m,a,n,p=E.READ){try{if(!a||a<0n||!Number.isSafeInteger(n)||n<1||a+BigInt(n)>(1n<<64n))fail(W.NT.ACCESS_VIOLATION);return m.read(a,n,p);}
    catch(e){if(e instanceof AtomFailure)throw e;fail(W.NT.ACCESS_VIOLATION);}}
class AtomNamespace {
 constructor(caseTable){if(!(caseTable instanceof Uint8Array)||caseTable.length<1024||caseTable.length%2)throw Error('Original Wine NLS case table required');
    this.caseTable=caseTable.slice();this.records=new Map();this.keys=new Map();this.next=0xc000;this.closed=false;}
 upper(unit){const v=view(this.caseTable),get=i=>{if(i<0||2*i+2>this.caseTable.length)fail(W.NT.NOT_SUPPORTED);return v.getUint16(2*i,true);},base=2;
    return (unit+get(base+get(base+get(base+(unit>>>8))+((unit>>>4)&15))+(unit&15)))&0xffff;}
 key(units){return units.map(c=>String.fromCharCode(this.upper(c))).join('');}
 stats(){return {atoms:this.records.size,references:[...this.records.values()].reduce((n,r)=>n+r.references,0),closed:this.closed};}
 close(){this.records.clear();this.keys.clear();this.closed=true;}
}
class AtomServices {
 constructor(process,namespace){if(process.busy||process.state!=='prepared'||process.atoms||!(namespace instanceof AtomNamespace)||namespace.closed)
        throw Error('Idle process and owned atom namespace required');
    if(!process.nls?.case||process.nls.case.length!==namespace.caseTable.length||!process.nls.case.every((v,i)=>v===namespace.caseTable[i]))
        throw Error('Shared atoms must use the same original NLS case mapping');
    this.process=process;this.memory=process.memory;this.namespace=namespace;this.channel=new E.HostCallChannel(this.memory);this.calls=[];this.closed=false;
    const original=process.service.bind(process);process.service=gate=>this.supports(u32(this.memory.state().registers[0]))?this.call(gate):original(gate);process.atoms=this;
 }
 supports(number){return !this.closed&&!this.namespace.closed&&COUNTS.has(number);}
 identity(){const m=this.memory,teb=m.state().gsBase;if(!teb)fail(W.NT.INVALID_HANDLE);
    const v=view(cell(m,teb,0x68));if(v.getBigUint64(0x30,true)!==teb||v.getBigUint64(0x40,true)!==this.process.processId||v.getBigUint64(0x60,true)!==0x73000000n)fail(W.NT.INVALID_HANDLE);}
 name(address,length){if(address<=0xffffn){const atom=Number(address);if(atom<1||atom>=0xc000)fail(W.NT.INVALID_PARAMETER);return {integer:atom};}
    if(!length)fail(0xc0000033);if(length%2||length>510)fail(W.NT.INVALID_PARAMETER);
    const v=view(cell(this.memory,address,length)),units=Array.from({length:length/2},(_,i)=>v.getUint16(2*i,true));
    if(units[0]===35&&units.length>1&&units.slice(1).every(c=>c>=48&&c<=57)){
        let atom=0;for(const unit of units.slice(1))atom=(atom*10+unit-48)&0xffff;
        if(!atom||atom>=0xc000)fail(W.NT.INVALID_PARAMETER);return {integer:atom};}
    if(units.some(c=>c===0))fail(W.NT.INVALID_PARAMETER);return {units,key:this.namespace.key(units)};
 }
 operate(number,a){this.identity();const m=this.memory,ns=this.namespace;
    if(number===IDS.add||number===IDS.find){cell(m,a[2],2,E.WRITE);const name=this.name(a[0],u32(a[1]));let atom=name.integer;
        if(!atom){const prior=ns.keys.get(name.key);if(number===IDS.find){if(!prior)fail(0xc0000034);atom=prior.atom;}
            else if(prior){if(prior.references===65535)fail(W.NT.NO_MEMORY);prior.references++;atom=prior.atom;}
            else{if(ns.records.size>=512||ns.next>0xffff)fail(W.NT.NO_MEMORY);atom=ns.next++;
                const record={atom,key:name.key,units:name.units.slice(),references:1};ns.records.set(atom,record);ns.keys.set(record.key,record);}}
        const bytes=new Uint8Array(2);view(bytes).setUint16(0,atom,true);m.writeLoader(a[2],bytes);return 0;
    }
    const atom=u32(a[0])&0xffff,record=ns.records.get(atom);
    if(number===IDS.remove){if(!atom||atom>=0xc000&&!record)fail(W.NT.INVALID_HANDLE);
        if(record&&!--record.references){ns.records.delete(atom);ns.keys.delete(record.key);}return 0;}
    if(u32(a[1])!==0)return W.NT.INVALID_INFO_CLASS;const capacity=u32(a[3]);if(capacity<8)return W.NT.INVALID_PARAMETER;
    if(!atom||atom>=0xc000&&!record)return W.NT.INVALID_PARAMETER;
    const units=record?record.units:Array.from('#'+atom,c=>c.charCodeAt(0)),required=8+units.length*2,
        available=capacity>=required,bytes=new Uint8Array(available?required:8),v=view(bytes);
    v.setUint16(0,record?.references||1,true);v.setUint16(2,record?0:1,true);v.setUint16(4,units.length*2,true);
    if(available)units.forEach((unit,i)=>v.setUint16(6+i*2,unit,true));cell(m,a[2],bytes.length,E.WRITE);
    if(a[4]){cell(m,a[4],4,E.WRITE);if(a[4]<a[2]+BigInt(bytes.length)&&a[2]<a[4]+4n)return W.NT.INVALID_PARAMETER;}
    m.writeLoader(a[2],bytes);if(a[4])m.writeLoader(a[4],W.wordBytes(BigInt(required)).slice(0,4));return available?0:0xc0000023;
 }
 call(gate){return this.channel.local(state=>{const number=u32(state.registers[0]),{args}=W.ntArguments(this.memory,COUNTS.get(number),gate);let status;
    try{status=this.operate(number,args);}catch(e){if(!(e instanceof AtomFailure))throw e;status=e.status;}
    this.calls.push({number,status,kind:gate===null?'syscall':'wine-nt'});return status;
 },{wineGate:gate});}
 close(){this.closed=true;}
}
return {AtomNamespace,AtomServices,IDS};});
