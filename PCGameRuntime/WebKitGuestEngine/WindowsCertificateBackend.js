/* Original Wine crypt32 Unix fallback contract when no PFX provider or
 * host root-certificate source is configured. Windows crypt32 guest code
 * still implements memory stores, parsing and verification. This service
 * installs no trust anchors and never supplies successful verification.
 * Matches Wine dlls/crypt32/unixlib.c's !SONAME_LIBGNUTLS fallback.
 */
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsCertificateBackend=api;
})(globalThis,function(E,W){'use strict';
const TOKEN=0x504343455254n;
class CertificateBackend {
 constructor(memory){if(!(memory instanceof E.GuestMemory))throw Error('Owned certificate address space required');
    this.memory=memory;this.channel=new E.HostCallChannel(memory);this.attached=false;this.calls=[];}
 operate(op,param){
    if(!Number.isInteger(op)||op<0||op>6)throw Error('Unknown crypt32 Unix operation');
    if(op===0||op===1){if(param)return W.NT.INVALID_PARAMETER;this.attached=op===0;return 0;}
    if(!this.attached)return 0xc0000135;
    if(op>=2&&op<=5)return 0xc0000135; // No PFX provider is installed.
    try{this.memory.read(param,24);}catch(_){return W.NT.ACCESS_VIOLATION;}
    // Actual configured host root list is empty. Original Wine publishes
    // neither Needed nor Buffer when it returns NO_MORE_ENTRIES.
    return 0x8000001a;
 }
 call(){return this.channel.local(state=>{const op=Number(state.registers[2]&0xffffffffn),status=this.operate(op,state.registers[8]);
    this.calls.push({op,status});return status;});}
 close(){this.attached=false;}
}
return {CertificateBackend,TOKEN};});
