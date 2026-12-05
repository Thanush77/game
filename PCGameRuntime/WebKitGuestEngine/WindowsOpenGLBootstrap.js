/* Owned Wine OpenGL process/thread initialization, before any GL context.
 * TEB.glTable is a host-side opaque dispatch-table identity, just as original
 * Wine stores a Unix-side pointer there. No renderer, context, GL capability
 * or rendered frame is supplied by this bounded lifecycle implementation.
 * Every graphics operation stops explicitly until a real provider exists.
 */
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsOpenGLBootstrap=api;
})(globalThis,function(E,W){'use strict';
const TOKEN=0x50434f50474c4cn,GL_TABLE=0x1238n,GL_CONTEXT=0x1240n;
class OpenGLBootstrap {
 constructor(process){if(!(process.memory instanceof E.GuestMemory)||!process.modules.has('opengl32.dll'))throw Error('Original owned OpenGL module required');
    this.process=process;this.memory=process.memory;this.channel=new E.HostCallChannel(this.memory);this.attached=false;this.callback=null;
    this.tables=new Map();this.next=0x6e100000n;this.calls=[];}
 operate(op,param){const m=this.memory;
    if(![0,1,2].includes(op))throw Error('OpenGL graphics operation '+op+' requires an actual graphics provider');
    try{
        if(op===0){
            const callback=new DataView(m.read(param,8).buffer).getBigUint64(0,true),image=this.process.modules.get('opengl32.dll').image;
            if(callback<image.base||callback>=image.base+BigInt(image.mappedSize))return W.NT.INVALID_PARAMETER;
            m.read(callback,1,E.EXEC);if(this.attached)return W.NT.INVALID_PARAMETER;
            this.callback=callback;this.attached=true;return 0;
        }
        if(op===1){
            if(!this.attached)return 0xc0000135;
            if(param!==m.state().gsBase)return W.NT.INVALID_PARAMETER;
            m.read(param+GL_TABLE,8,E.WRITE);
            if(new DataView(m.read(param+GL_CONTEXT,8).buffer).getBigUint64(0,true))return W.NT.NOT_SUPPORTED;
            if(!this.tables.has(param)&&this.tables.size>=8)return W.NT.NO_MEMORY;
            let table=this.tables.get(param);if(!table){table={identity:this.next,kind:'no-current-context',teb:param};this.next+=8n;this.tables.set(param,table);}
            m.writeLoader(param+GL_TABLE,W.wordBytes(table.identity));return 0;
        }
        if(param)return W.NT.INVALID_PARAMETER;
        // No rendering context was created, so this lifecycle owns no GPU
        // resources. Existing thread mappings remain until process teardown.
        this.attached=false;this.callback=null;this.tables.clear();return 0;
    }catch(_){return W.NT.ACCESS_VIOLATION;}
 }
 call(){return this.channel.local(state=>{const op=Number(state.registers[2]&0xffffffffn),status=this.operate(op,state.registers[8]);
    this.calls.push({op,status});return status;});}
 canRetireThread(thread){const table=this.tables.get(thread.teb);return thread.state==='exited'&&(!table||table.kind==='no-current-context');}
 retireThread(thread){if(!this.canRetireThread(thread))throw Error('Live OpenGL thread cannot retire');this.tables.delete(thread.teb);}
 close(){this.attached=false;this.callback=null;this.tables.clear();}
 stats(){return {attached:this.attached,threadDispatchTables:this.tables.size,renderingContexts:0,graphicsProviderAvailable:false};}
}
return {OpenGLBootstrap,TOKEN};});
