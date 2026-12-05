// SPDX-License-Identifier: GPL-2.0-or-later
// Reuse only the independent native ownership ledger, not bridge internals.
#define main surface_boundary_main
#include "JitFreeMetalSurfaceTests.c"
#undef main
typedef struct {
    Fixture f;
    unsigned acquired,presented,commits,signals,nil_next,fail_next,fail_present,fail_release,recycle_base,command_base;
    uint64_t last_drawable,last_texture,fail_release_native;
} PresentFixture;
static int32_t provider(void *ctx,uint32_t code,void *arguments,size_t bytes) {
    PresentFixture *f=ctx;uint64_t *a=arguments;
    if(code==1 && f->fail_release && a[0]==f->fail_release_native) { f->fail_release--;return (int32_t)0xc0000001U; }
    if(code==9 || code==11) {
        check(bytes==(code==9 ? 24U : 16U),"queue/command original ABI");
        check(f->f.refs[index_of(a[0])]>0,"live native queue factory parent");
        unsigned i;
        if(code==11 && f->command_base) {
            // Native command buffers are reissued only after every lease ends.
            for(i=f->command_base;i<f->command_base+4 && f->f.refs[i];i++) {}
            check(i<f->command_base+4,"native command buffer leases end with their frame");
        } else { i=f->f.next++;check(i<64,"native capacity"); }
        f->f.refs[i]++;a[code==9 ? 2 : 1]=native(i);return 0;
    }
    if(code==12) { check(bytes==8 && f->f.refs[index_of(a[0])],"real command commit target");f->commits++;return 0; }
    if(code==15) {
        check(bytes==16 && f->f.refs[index_of(a[0])]>0,"event factory device live");
        unsigned i=f->f.next++;check(i<64,"event native capacity");f->f.refs[i]++;a[1]=native(i);return 0;
    }
    if(code==17) {
        check(bytes==24 && f->f.refs[index_of(a[0])] && f->f.refs[index_of(a[1])],"signal encodes live command and event");
        f->signals++;return 0;
    }
    return native_call(&f->f,code,arguments,bytes);
}
static int32_t next(void *ctx,uint64_t layer,uint64_t *d,uint64_t *t,PCJitFreeMetalTextureInfo *info) {
    PresentFixture *f=ctx;check(f->f.refs[index_of(layer)]>0,"drawable layer retained");f->acquired++;
    *d=*t=0;if(f->fail_next)return (int32_t)0xc0000001U;if(f->nil_next)return 0;
    unsigned i;
    if(f->recycle_base) {
        i=f->recycle_base+((f->acquired-1)%3)*2;
        check(!f->f.refs[i] && !f->f.refs[i+1],"recycled drawable is free before native reissue");
    } else { i=f->f.next;f->f.next+=2;check(f->f.next<=64,"drawable native capacity"); }
    f->f.refs[i]++;f->f.refs[i+1]++;*d=native(i);*t=native(i+1);
    f->last_drawable=*d;f->last_texture=*t;
    *info=(PCJitFreeMetalTextureInfo){.pixel_format=80,.width=1280,.height=720,.depth=1,
        .array_length=1,.layout=0x05010102,.options=0x20};return 0;
}
static int32_t present(void *ctx,uint64_t c,uint64_t d,double duration) {
    PresentFixture *f=ctx;check(f->f.refs[index_of(c)] && f->f.refs[index_of(d)],"native present owns both arguments");
    check(isfinite(duration) && duration>=0 && duration<=1,"duration checked before provider");
    if(f->fail_present)return (int32_t)0xc0000001U;
    f->presented++;return 0;
}
static void start(PresentFixture *f,int events) {
    memset(f,0,sizeof(*f));f->f.next=2;
    PCJitFreeMetalProvider p={f,provider,NULL};Fixture *base=&f->f;
    base->guest=(PCJitFreeMetalGuestMemory){base,access_memory,read_memory,write_memory};
    base->bridge=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,64);check(base->bridge!=NULL,"presentation bridge");
    if(events)check(pc_jf_metal_enable_shared_events(base->bridge),"enable shared events");
    PCJitFreeMetalSurfaceProvider s={base,create,detach,properties};
    PCJitFreeMetalPresentationProvider v={f,next,present};
    check(pc_jf_metal_enable_window_surfaces(base->bridge,&s),"enable surface");
    check(pc_jf_metal_enable_command_submission(base->bridge),"enable commands");
    check(pc_jf_metal_enable_dxmt_queues(base->bridge),"enable long-lived native queues");
    check(pc_jf_metal_enable_presentation(base->bridge,&v),"enable real presentation provider");
    check(!pc_jf_metal_enable_presentation(base->bridge,&v),"presentation only once");
    pc_jf_metal_bind_windows(base->bridge,base,query);pc_jf_metal_set_thread(base->bridge,101);
    uint64_t out[2];check(!call(base,4,0,0,out),"devices");base->array=out[0];
    check(!call(base,2,base->array,0,out),"device");base->device=out[0];
}
static uint64_t pool(Fixture *f) {
    check(!call(f,10,0,0,NULL),"guest pool create");uint64_t value;memcpy(&value,f->memory+(ARG-BASE),8);return value;
}
static uint32_t timed(Fixture *f,uint64_t c,uint64_t d,double seconds) {
    uint64_t a[3]={c,d,0};memcpy(&a[2],&seconds,8);memcpy(f->memory+(ARG-BASE),a,24);uint32_t status;
    check(!pc_jf_metal_call(f->bridge,PC_JF_METAL_MODULE_TOKEN,48,ARG,24,&f->guest,&status),"timed present transport");return status;
}
static uint32_t signal_event(Fixture *f,uint64_t c,uint64_t e,uint64_t value) {
    uint64_t a[3]={c,e,value};memcpy(f->memory+(ARG-BASE),a,24);uint32_t status;
    check(!pc_jf_metal_call(f->bridge,PC_JF_METAL_MODULE_TOKEN,17,ARG,24,&f->guest,&status),"signal transport");return status;
}
static void present_finish(PresentFixture *f,unsigned scenario) {
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(f->f.bridge,&stats);
    if(stats.native_references || stats.live_handles || stats.cleanup_failures!=(scenario==13 ? 1U : 0U))
        fprintf(stderr,"scenario=%u native=%llu live=%u cleanupFailures=%u\n",scenario,
            (unsigned long long)stats.native_references,stats.live_handles,stats.cleanup_failures);
    check(!stats.native_references && !stats.live_handles && stats.cleanup_failures==(scenario==13 ? 1U : 0U),
        "terminal cleanup balances every native lease and preserves reported provider error");
    for(unsigned i=0;i<64;i++)check(!f->f.refs[i],"independent presentation ledger empty");
}
int main(void) {
    for(unsigned test=0;test<16;test++) {
        PresentFixture f;start(&f,0);Fixture *b=&f.f;uint64_t out[2];
        check(!call(b,72,HWND,b->device,out),"surface create");uint64_t view=out[0],layer=out[1];
        if(test==0) {
            check(call(b,67,layer,0,out)==0xc000000dU && !f.acquired,"no pool cannot acquire/leak drawable");
            pc_jf_metal_set_thread(b->bridge,0);check(call(b,10,0,0,NULL)==0xc000000dU,"no guest thread rejects pool");
            present_finish(&f,test);continue;
        }
        uint64_t p=pool(b),outer=0;
        if(test==1) { outer=p;p=pool(b);check(call(b,1,outer,0,NULL)==0xc0000008U,"nested pool drain order"); }
        if(test==2) {
            pc_jf_metal_set_thread(b->bridge,202);
            check(call(b,1,p,0,NULL)==0xc0000008U,"foreign guest thread cannot drain pool");
            check(call(b,67,layer,0,out)==0xc000000dU,"thread cannot borrow another pool");
            pc_jf_metal_set_thread(b->bridge,101);
        }
        if(test==3)f.nil_next=1;if(test==4)f.fail_next=1;if(test==5)b->fail_write=ARG+8;
        if(test==6)b->deny=ARG+15;
        uint32_t s=call(b,67,layer,0,out);
        if(test>=3 && test<=6) {
            check(s==(test==3 ? 0 : test==4 ? 0xc0000001U : test==5 ? COPY_ERROR : 0xc0000005U),"next errors propagate");
            if(test==3)check(!out[0],"native nil is nil");
            b->deny=0;check(!call(b,1,p,0,NULL),"failed acquisition leaves drainable pool");present_finish(&f,test);continue;
        }
        check(!s && out[0]!=f.last_drawable,"opaque borrowed drawable");uint64_t d=out[0];
        check(!call(b,66,d,0,out),"borrow drawable texture");uint64_t t=out[0];
        check(!call(b,66,d,0,out) && out[0]==t,"texture getter idempotent");
        check(!call(b,40,t,0,out) && out[0]==1280,"pool-borrowed drawable reports actual width");
        check(!call(b,41,t,0,out) && out[0]==720,"pool-borrowed drawable reports actual height");
        check(call(b,40,d,0,NULL)==0xc0000008U,"drawable is not a texture query target");
        check(call(b,1,d,0,NULL)==0xc0000008U && call(b,1,t,0,NULL)==0xc0000008U,"borrowed objects cannot release unowned refs");
        if(test==7)check(!call(b,0,t,0,NULL),"explicit texture retention independent of pool");
        if(test==8) {
            check(!call(b,73,view,0,NULL),"detach view while drawable alive");
            check(call(b,67,layer,0,out)==0xc0000008U,"no acquisition on detached layer");
        }
        if(test>=9) {
            check(!call(b,9,b->device,2,out),"queue create");uint64_t q=out[0];
            check(!call(b,11,q,0,out),"command create");uint64_t c=out[0];
            if(test==9) {
                check(!call(b,12,c,0,NULL),"commit command");
                check(call(b,47,c,d,NULL)==0xc000000dU && !f.presented,"present after commit rejected");
            } else if(test==10) {
                f.fail_present=1;check(call(b,47,c,d,NULL)==0xc0000001U,"provider presentation error visible");
                f.fail_present=0;check(!call(b,47,c,d,NULL),"retry only failed encoding");
            } else {
                check(timed(b,c,d,NAN)==0xc000000dU && timed(b,c,d,-1)==0xc000000dU,"invalid delay rejected");
                check(!timed(b,c,d,0.016),"minimum duration forwarded");
                check(call(b,47,c,d,NULL)==0xc000000dU,"drawable cannot present twice");
                check(!call(b,12,c,0,NULL),"commit scheduled presentation");
            }
        }
        if(test==13) { f.fail_release_native=f.last_texture;f.fail_release=1;
            check(call(b,1,p,0,NULL)==0xc0000001U,"failed native release reported"); }
        if(test==14)check(!pc_jf_metal_drain_thread(b->bridge,101),"guest thread exit drains pools");
        else if(test!=15)check(!call(b,1,p,0,NULL),"pool releases both native borrowed leases");
        if(test!=15) {
            check(call(b,1,p,0,NULL)==0xc0000008U,"stale pool cannot drain again");
            if(test==7) { check(!call(b,66,d,0,out) && out[0]==t,"retained texture keeps drawable dependency");check(!call(b,1,t,0,NULL),"last explicit texture ref"); }
            check(call(b,66,d,0,out)==0xc0000008U,"drained drawable is stale");
        }
        if(outer)check(!call(b,1,outer,0,NULL),"outer pool remains after inner drain");
        present_finish(&f,test); // Also drains unclosed pools on process teardown.
    }
    {
        PresentFixture f;start(&f,0);Fixture *b=&f.f;uint64_t out[2],previous[3]={0};
        check(!call(b,72,HWND,b->device,out),"recycled surface");uint64_t layer=out[1];
        check(!call(b,9,b->device,2,out),"recycled queue");uint64_t queue=out[0];
        f.recycle_base=f.f.next;f.f.next+=6;
        for(unsigned frame=0;frame<9;frame++) {
            uint64_t p=pool(b);
            check(!call(b,67,layer,0,out),"recycled drawable acquire");uint64_t drawable=out[0];
            if(previous[frame%3]) {
                check(drawable!=previous[frame%3],"same native drawable gets fresh capability");
                check(call(b,66,previous[frame%3],0,NULL)==0xc0000008U,"old frame cannot address recycled native identity");
            }
            check(!call(b,66,drawable,0,out),"recycled texture acquire");
            check(!call(b,11,queue,0,out),"recycled command");uint64_t command=out[0];
            // DXMT keeps the +0 command buffer in a retained chunk reference.
            check(!call(b,0,command,0,NULL),"chunk retains its command buffer");
            check(!call(b,47,command,drawable,NULL),"recycled present");
            check(!call(b,12,command,0,NULL),"recycled commit");
            check(!call(b,1,p,0,NULL),"recycled pool drain");
            check(!call(b,1,command,0,NULL),"recycled command release");previous[frame%3]=drawable;
        }
        check(f.presented==9 && f.commits==9 && f.acquired==9,"all recycled frames submitted");
        present_finish(&f,16);
    }
    {
        // Command buffers are +0 autoreleased results: the guest cannot release
        // one it never retained, and the pool drain ends it.
        PresentFixture f;start(&f,0);Fixture *b=&f.f;uint64_t out[2];
        check(!call(b,9,b->device,2,out),"over-release queue");uint64_t queue=out[0];
        uint64_t p=pool(b);
        check(!call(b,11,queue,0,out),"over-release command");uint64_t command=out[0];
        check(call(b,1,command,0,NULL)==0xc0000008U,"unretained command buffer cannot be released");
        check(!call(b,12,command,0,NULL),"pool-owned command buffer still commits");
        check(!call(b,1,p,0,NULL),"pool drain ends the command buffer");
        check(call(b,12,command,0,NULL)==0xc0000008U,"drained command buffer is stale");
        present_finish(&f,17);
    }
    {
        // Hundreds of frames, each with a pool, drawable, texture and command
        // buffer, must not exhaust the 64-slot handle table or native ledger,
        // nor the minimal diagnostic's lifetime call budget (9 calls a frame).
        PresentFixture f;start(&f,0);Fixture *b=&f.f;uint64_t out[2];
        check(!call(b,72,HWND,b->device,out),"long-run surface");uint64_t layer=out[1];
        check(!call(b,9,b->device,2,out),"long-run queue");uint64_t queue=out[0];
        f.recycle_base=f.f.next;f.f.next+=6;f.command_base=f.f.next;f.f.next+=4;
        for(unsigned frame=0;frame<600;frame++) {
            uint64_t p=pool(b);
            check(!call(b,67,layer,0,out),"long-run drawable");uint64_t drawable=out[0];
            check(!call(b,66,drawable,0,out),"long-run texture");
            check(!call(b,11,queue,0,out),"long-run command");uint64_t command=out[0];
            check(!call(b,0,command,0,NULL),"long-run chunk retain");
            check(!call(b,47,command,drawable,NULL),"long-run present");
            check(!call(b,12,command,0,NULL),"long-run commit");
            check(!call(b,1,p,0,NULL),"long-run pool drain");
            check(!call(b,1,command,0,NULL),"long-run chunk release");
        }
        check(600*9>PC_JF_METAL_MAX_GUEST_CALLS,"long run outlasts the diagnostic call budget");
        check(f.presented==600 && f.commits==600 && f.acquired==600,"every long-run frame submitted");
        present_finish(&f,18);
    }
    {
        // DXMT's resource initializer encodes a signal into a +0 upload command
        // buffer it never retains, then commits it before its pool drains.
        PresentFixture f;start(&f,1);Fixture *b=&f.f;uint64_t out[2];
        check(!call(b,9,b->device,2,out),"upload queue");uint64_t queue=out[0];
        check(!call(b,15,b->device,0,out) && out[0],"upload event");uint64_t event=out[0];
        uint64_t p=pool(b);
        check(!call(b,11,queue,0,out),"upload command");uint64_t command=out[0];
        check(!signal_event(b,command,event,1),"pool-owned command buffer encodes its signal");
        check(!call(b,12,command,0,NULL),"upload commit");
        check(!call(b,1,p,0,NULL),"upload pool drain");
        check(signal_event(b,command,event,2)==0xc0000008U,"drained command buffer cannot encode");
        check(f.signals==1 && f.commits==1,"one upload signal submitted");
        present_finish(&f,19);
    }
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Independent drawable/pool/thread ownership and presentation ABI; not native GPU or GTA evidence\"}\n",checks);
}
