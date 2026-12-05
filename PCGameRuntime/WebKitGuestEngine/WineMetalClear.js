/* Real offscreen clear through original winemetal exports. This verifies GPU
 * pixels; it is not a Direct3D renderer, presented frame, or game workload. */
(function(root,factory) {
    const api=factory();if(typeof module==='object' && module.exports)module.exports=api;
    else root.PCWineMetalClear=api;
})(globalThis,function() {
    'use strict';
    async function run(process) {
        const p=process,metal=p.modules.get('winemetal.dll');
        if(!metal || !p.metal || p.busy)throw Error('Idle original Wine Metal process required');
        const call=(name,args=[])=>p.procedure(metal.image.export(name),args),owned=[];
        const own=value=>{if(!value)throw Error('Original Metal factory returned no object');owned.push(value);return value;};
        const descriptor=0x7300b000n,pass=descriptor+0x100n;
        let command,texture,status;
        try {
            const array=own(await call('WMTCopyAllDevices'));
            if(!await call('NSArray_count',[array]))throw Error('No real GPU device');
            const device=await call('NSArray_object',[array,0n]);
            const queue=own(await call('MTLDevice_newCommandQueue',[device,2n]));
            command=own(await call('MTLCommandQueue_commandBuffer',[queue]));
            const t=new Uint8Array(48),tv=new DataView(t.buffer);
            for(const [offset,value] of [[0,70],[4,16],[8,16],[12,1],[16,1],[20,0x04010102]])tv.setUint32(offset,value,true);
            p.memory.read(descriptor,t.length,3);p.memory.writeLoader(descriptor,t);
            texture=own(await call('MTLDevice_newTexture',[device,descriptor]));
            const r=new Uint8Array(664),rv=new DataView(r.buffer);
            rv.setBigUint64(0,texture,true);rv.setUint32(8,2,true);rv.setUint32(12,1,true);
            rv.setFloat64(24,1,true);rv.setFloat64(48,1,true);
            rv.setUint8(640,1);rv.setUint16(642,1,true);rv.setUint32(644,16,true);rv.setUint32(648,16,true);
            p.memory.read(pass,r.length,3);p.memory.writeLoader(pass,r);
            const encoder=own(await call('MTLCommandBuffer_renderCommandEncoder',[command,pass]));
            await call('MTLCommandEncoder_endEncoding',[encoder]);await call('MTLCommandBuffer_commit',[command]);
            for(let poll=0;poll<64;poll++) {
                status=await call('MTLCommandBuffer_status',[command]);if(status===4n || status===5n)break;
                await new Promise(resolve=>setTimeout(resolve,10));
            }
            if(status!==4n)throw Error('Real render command did not complete');
            return {gpuCommandStatus:Number(status),textureHandle:String(texture),width:16,height:16,
                expectedRGBA:[255,0,0,255],presentedFrame:false,direct3D:false,gtaVTested:false};
        } finally {
            const errors=[];
            for(const object of owned.reverse())try{await call('NSObject_release',[object]);}catch(e){errors.push(String(e));}
            if(errors.length)throw Error('Original Metal render cleanup failed: '+errors.join('; '));
        }
    }
    return {run};
});
