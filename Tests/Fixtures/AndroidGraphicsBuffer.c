// Authored real Linux DRM/VirGL buffer allocation + host transfer fixture.
// ABI: Linux v5.15 include/uapi/drm/virtgpu_drm.h (GETPARAM, RESOURCE_CREATE,
// MAP, TRANSFER_TO_HOST, TRANSFER_FROM_HOST, WAIT), no success substitutes.
typedef unsigned long U;
static long call(U n,U a,U b,U c,U d,U e,U f) {
    register U x0 __asm__("x0")=a,x1 __asm__("x1")=b,x2 __asm__("x2")=c;
    register U x3 __asm__("x3")=d,x4 __asm__("x4")=e,x5 __asm__("x5")=f;
    register U x8 __asm__("x8")=n;
    __asm__ volatile("svc #0":"+r"(x0):"r"(x1),"r"(x2),"r"(x3),"r"(x4),"r"(x5),"r"(x8):"memory","cc");return (long)x0;
}
void *memset(void *p,int v,U n){for(U i=0;i<n;i++)((char*)p)[i]=(char)v;return p;}
void *memcpy(void *p,const void *s,U n){for(U i=0;i<n;i++)((char*)p)[i]=((const char*)s)[i];return p;}
static void text(const char *s){U n=0;while(s[n])n++;call(64,1,(U)s,n,0,0,0);}
static void number(U n){char s[24];U i=sizeof(s);do{s[--i]=(char)('0'+n%10);n/=10;}while(n);call(64,1,(U)&s[i],sizeof(s)-i,0,0,0);}
__attribute__((noreturn)) static void poweroff(void){call(142,0xfee1dead,0x28121969,0x4321fedc,0,0,0);for(;;){}}
static void fail(const char *operation,long error){text("HALLOW_GUEST_GPU_FAIL ");text(operation);text(" error=");if(error<0)text("-");number((U)(error<0?-error:error));text("\n");poweroff();}
static long ioctl(long fd,unsigned nr,void *argument,U size){return call(29,(U)fd,(3UL<<30)|(size<<16)|('d'<<8)|nr,(U)argument,0,0,0);}
__attribute__((noreturn)) void graphics_main(void){
    text("HALLOW_GUEST_GPU_BEGIN\n");
    long fd=call(56,(U)-100,(U)"/dev/dri/renderD128",2,0,0,0);
    if(fd<0)fail("open-render-node",fd);
    U feature=0;struct{U param,value;}param={1,(U)&feature};
    long result=ioctl(fd,0x43,&param,sizeof(param));
    if(result || feature!=1)fail("virgl-3d-feature",result?result:(long)feature);
    text("HALLOW_GUEST_GPU_3D_FEATURES_PASS\n");
    struct{unsigned target,format,bind,width,height,depth,array_size,last_level,nr_samples,flags,bo_handle,res_handle,size,stride;}
      resource={2,1,2,8,8,1,1,0,0,0,0,0,4096,32};
    result=ioctl(fd,0x44,&resource,sizeof(resource));
    if(result || !resource.bo_handle || !resource.res_handle)fail("resource-create",result);
    text("HALLOW_GUEST_GPU_ALLOCATION_PASS\n");
    struct{U offset;unsigned handle,pad;}map={0,resource.bo_handle,0};
    result=ioctl(fd,0x41,&map,sizeof(map));if(result)fail("map-offset",result);
    long address=call(222,0,4096,3,1,(U)fd,map.offset);
    if(address<0)fail("resource-mmap",address);
    volatile unsigned char *pixels=(volatile unsigned char*)(U)address;
    for(unsigned i=0;i<256;i++)pixels[i]=(unsigned char)(i*37+11);
    // Linux5.15 rejects explicit strides for non-blob resources. They are
    // derived from the resource's format/dimensions; only blob transfers may
    // supply them (virtio_gpu_transfer_to_host_ioctl, -EINVAL otherwise).
    struct{unsigned handle,x,y,z,w,h,d,level,offset,stride,layer_stride;}transfer={resource.bo_handle,0,0,0,8,8,1,0,0,0,0};
    struct{unsigned handle,flags;}wait={resource.bo_handle,0};
    result=ioctl(fd,0x47,&transfer,sizeof(transfer));if(result)fail("transfer-to-host",result);
    result=ioctl(fd,0x48,&wait,sizeof(wait));if(result)fail("upload-fence",result);
    for(unsigned i=0;i<256;i++)pixels[i]=0;
    result=ioctl(fd,0x46,&transfer,sizeof(transfer));if(result)fail("transfer-from-host",result);
    result=ioctl(fd,0x48,&wait,sizeof(wait));if(result)fail("download-fence",result);
    for(unsigned i=0;i<256;i++)if(pixels[i]!=(unsigned char)(i*37+11))fail("pixel-readback",i);
    call(215,(U)address,4096,0,0,0,0);call(57,(U)fd,0,0,0,0,0);
    text("HALLOW_GUEST_GPU_BUFFER_PASS bytes=256\n");poweroff();
}
__asm__(".global _start\n_start:\nmov x29,xzr\nmov x30,xzr\nbl graphics_main\nb .\n");
