// SPDX-License-Identifier: GPL-2.0-or-later
// Actual scheduler/Metal capability code, with an independent native sink.
// The controllable sink is NOT evidence of GPU completion on an iPhone.
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include <stdio.h>
static unsigned checks;
static void demand(int ok,const char *why) {
    checks++;if(!ok) { fprintf(stderr,"listener test failed: %s\n",why);exit(1); }
}
typedef struct { unsigned refs[3],fail_read,fail_release,reads;uint64_t value; } Sink;
static int32_t listener_sink(void *context,uint32_t code,void *arguments,size_t bytes) {
    Sink *s=context;uint64_t *a=arguments;
    if(code==4) { demand(bytes==8,"array native ABI");s->refs[0]++;a[0]=0x100;return 0; }
    if(code==3) { demand(bytes==16 && a[0]==0x100,"native array count");a[1]=1;return 0; }
    if(code==2) { demand(bytes==24 && a[0]==0x100 && !a[1],"device belongs to array");a[2]=0x200;return 0; }
    if(code==15) { demand(bytes==16 && a[0]==0x200,"event belongs to device");s->refs[2]++;a[1]=0x300;return 0; }
    if(code==16) {
        demand(bytes==16 && a[0]==0x300 && s->refs[2],"read retained native event");s->reads++;
        if(s->fail_read)return (int32_t)0xc0000001U;
        a[1]=s->value;return 0;
    }
    demand(code<=1 && bytes==8 && a[0]>=0x100 && a[0]<=0x300 && !(a[0]&255),"only actual owned native references");
    unsigned index=(unsigned)(a[0]/256)-1;
    if(!code)s->refs[index]++;
    else {
        if(index==2 && s->fail_release) { s->fail_release--;return (int32_t)0xc0000001U; }
        demand(s->refs[index]>0,"no native release underflow");s->refs[index]--;
    }
    return 0;
}
typedef struct { Process *p;uc_engine *uc;PCJitFreeResult result;Sink sink; } Case;
static void begin(Case *c) {
    memset(c,0,sizeof(*c));c->p=calloc(1,sizeof(Process));
    demand(c->p && !uc_open(UC_ARCH_X86,UC_MODE_64,&c->uc),"create actual CPU");
    demand(!uc_mem_map(c->uc,STACK,STACK_BYTES,UC_PROT_ALL),"caller memory");
    *c->p=(Process){.result=&c->result,.scheduler_active=1,.thread_start_thunk=1,.thread_count=3};
    for(unsigned i=0;i<3;i++) {
        JFThread *t=&c->p->threads[i];t->id=i+2;t->state=JF_RUNNABLE;t->stack=STACK;t->stack_bytes=STACK_BYTES;
        demand(!uc_context_alloc(c->uc,&t->context) && !uc_context_save(c->uc,t->context),"independent thread context");
    }
    PCJitFreeMetalProvider provider={&c->sink,listener_sink,NULL};
    c->p->metal=pc_jf_metal_create(&provider,PC_JF_METAL_MODULE_TOKEN,16);
    demand(c->p->metal && pc_jf_metal_enable_shared_events(c->p->metal),"event support opt-in");
}
static uint32_t invoke(Case *c,uint32_t code,uint64_t a,uint64_t b,uint64_t d,uint64_t e) {
    // Call-site convenience uses GPU/listener/Windows event; the independent
    // pinned ABI packs GPU, Windows event, listener, value.
    uint64_t args[4]={a,code==104 ? d : b,code==104 ? b : d,e};
    demand(!uc_mem_write(c->uc,STACK,args,sizeof(args)),"stage packed call");
    return metal_listener_call(c->uc,c->p,code,STACK);
}
static uint64_t create_listener(Case *c) {
    demand(!invoke(c,108,0,0,0,0),"create listener");uint64_t h=0;
    demand(!uc_mem_read(c->uc,STACK,&h,8) && h,"publish opaque handle");return h;
}
static uint64_t metal(Case *c,unsigned code,uint64_t a,uint64_t b) {
    uint64_t args[3]={a,b,0};demand(!uc_mem_write(c->uc,STACK,args,sizeof(args)),"stage Metal arguments");
    MetalMemory context={c->uc,c->p};PCJitFreeMetalGuestMemory memory={&context,metal_access,metal_read,metal_write};
    uint32_t status=99;
    demand(!pc_jf_metal_call(c->p->metal,PC_JF_METAL_MODULE_TOKEN,code,STACK,pc_jf_metal_argument_bytes(code),&memory,&status) && !status,"real bridge Metal call");
    demand(!uc_mem_read(c->uc,STACK,args,sizeof(args)),"read opaque result");return args[code==4 ? 0 : code==15 ? 1 : 2];
}
static uint64_t gpu_event(Case *c) { uint64_t a=metal(c,4,0,0),d=metal(c,2,a,0);return metal(c,15,d,0); }
static void poll(Case *c,uint64_t now) { uint64_t wake=UINT64_MAX;demand(!metal_notifications_poll(c->uc,c->p,now,&wake),"poll actual bridge value"); }
static void finish(Case *c) {
    demand(!metal_notifications_cleanup(c->p) && !c->p->metal_notification_count,"cancel all process listeners and watches");
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(c->p->metal,&stats);
    demand(!stats.native_references && !stats.live_handles,"all native bridge references cleaned");
    demand(!c->sink.refs[0] && !c->sink.refs[1] && !c->sink.refs[2],"independent reference ledger empty");
    for(unsigned i=0;i<3;i++)uc_context_free(c->p->threads[i].context);
    uc_close(c->uc);free(c->p);
}
int main(void) {
    Case c;begin(&c);uint64_t listener=create_listener(&c),gpu=gpu_event(&c);
    uint64_t event=kernel_new_object(c.p,JF_OBJECT_MANUAL_EVENT,0,0),wake=UINT64_MAX;
    demand(!invoke(&c,104,gpu,listener,event,7),"notification may precede listener start");
    c.sink.value=7;poll(&c,1000);
    demand(!kernel_object(c.p,event)->value && !c.sink.reads,"no dispatch before service thread exists");
    c.p->current_thread=1;demand(!invoke(&c,109,listener,0,0,0),"start listener");
    demand(c.p->threads[1].state==JF_WAITING && c.p->threads[1].metal_listener==listener && c.p->yield_requested,
        "service thread parked without blocking host");
    c.p->current_thread=0;poll(&c,2000);
    demand(kernel_object(c.p,event)->value==1 && !c.p->metal_notification_count && c.sink.refs[2]==1,
        "actual threshold signals and releases notification ownership");
    demand(!invoke(&c,109,listener,0,0,0) && c.p->threads[0].state==JF_RUNNABLE,"duplicate start does not steal thread");
    demand(!invoke(&c,110,listener,0,0,0) && c.p->threads[1].state==JF_RUNNABLE && !c.p->threads[1].metal_listener,
        "destroy wakes original thread at its saved return address");
    demand(invoke(&c,109,listener,0,0,0)==NT_INVALID_HANDLE,"destroyed listener rejects stale use");
    demand(!invoke(&c,109,0,0,0,0) && !invoke(&c,110,0,0,0,0),"upstream null lifecycle calls are harmless");
    finish(&c);

    // A completion must not be invented, and suspended listener threads cannot dispatch.
    begin(&c);listener=create_listener(&c);gpu=gpu_event(&c);event=kernel_new_object(c.p,JF_OBJECT_AUTO_EVENT,0,0);
    c.p->current_thread=1;demand(!invoke(&c,109,listener,0,0,0),"park worker");c.p->current_thread=0;
    demand(!kernel_wait(c.uc,c.p,&event,1,0,0,0),"actual Windows waiter parks");
    demand(!invoke(&c,104,gpu,listener,event,9),"register threshold");c.sink.value=8;
    demand(!metal_notifications_poll(c.uc,c.p,10000,&wake) && wake==11000 && c.p->threads[0].state==JF_WAITING,
        "below threshold preserves waiter and schedules bounded polling");
    unsigned reads=c.sink.reads;poll(&c,10001);demand(reads==c.sink.reads,"poll rate bounded to one per millisecond");
    c.p->threads[1].suspended=1;c.sink.value=9;poll(&c,12000);
    demand(c.p->threads[0].state==JF_WAITING,"suspended listener cannot deliver completion");
    c.p->threads[1].suspended=0;poll(&c,14000);
    demand(c.p->threads[0].state==JF_RUNNABLE && !kernel_object(c.p,event)->value,"auto-reset wakes once and consumes signal");
    finish(&c);

    // Close both public handles while callback/wait references remain live.
    begin(&c);listener=create_listener(&c);gpu=gpu_event(&c);event=kernel_new_object(c.p,JF_OBJECT_AUTO_EVENT,0,0);
    JFObject *o=kernel_object(c.p,event);c.p->current_thread=1;demand(!invoke(&c,109,listener,0,0,0),"park listener");c.p->current_thread=0;
    demand(!kernel_wait(c.uc,c.p,&event,1,0,0,0) && !invoke(&c,104,gpu,listener,event,5),"wait and watch retain objects");
    uint64_t close[11]={event};uint32_t status;
    demand(kernel_nt_call(c.uc,c.p,0x0f,close,&status) && !status && o->async_references==1,"close retains notification target");
    metal(&c,1,gpu,0);demand(c.sink.refs[2]==1,"native GPU event survives guest release");
    uint64_t replacement=kernel_new_object(c.p,JF_OBJECT_AUTO_EVENT,0,0);
    demand(kernel_object(c.p,replacement)!=o,"closed object cannot be reused before notification");
    c.sink.value=5;poll(&c,1000);
    demand(c.p->threads[0].state==JF_RUNNABLE && !c.sink.refs[2] && !o->async_references,
        "closed capabilities still deliver to existing waiter and finally release");
    demand(pc_jf_metal_shared_event_value(c.p->metal,gpu,&wake)==NT_INVALID_HANDLE,"retired native event cannot resurrect");finish(&c);

    begin(&c);listener=create_listener(&c);gpu=gpu_event(&c);event=kernel_new_object(c.p,JF_OBJECT_MANUAL_EVENT,0,0);
    demand(metal_listener_call(c.uc,c.p,108,UINT64_MAX)==NT_ACCESS_VIOLATION,"invalid create output rejected");
    demand(metal_listener_call(c.uc,c.p,104,UINT64_MAX-7)==NT_ACCESS_VIOLATION,"overflow input rejected");
    demand(invoke(&c,104,gpu,listener,0,1)==NT_INVALID_HANDLE,"unknown Windows event rejects");
    uint64_t mutex=kernel_new_object(c.p,JF_OBJECT_MUTANT,1,0);
    demand(invoke(&c,104,gpu,listener,mutex,1)==0xc0000024U,"non-event target rejects");
    Case foreign;begin(&foreign);uint64_t other=create_listener(&foreign);
    demand(invoke(&c,109,other,0,0,0)==NT_INVALID_HANDLE,"foreign process listener rejected");finish(&foreign);
    demand(invoke(&c,104,UINT64_MAX,listener,event,1)==NT_INVALID_HANDLE,"forged Metal event rejected");
    c.p->callback_depth=1;demand(invoke(&c,109,listener,0,0,0)==NT_NOT_IMPLEMENTED,"nested callback cannot park a scheduler");c.p->callback_depth=0;
    demand(!invoke(&c,104,gpu,listener,event,1),"register pending cancellation");
    c.sink.fail_release=1;demand(invoke(&c,110,listener,0,0,0)==0xc0000001U && c.p->metal_notification_count==1 &&
        kernel_object(c.p,event)->async_references==1,"failed release retains retryable ownership");
    demand(!invoke(&c,110,listener,0,0,0) && !kernel_object(c.p,event)->value,"destroy before start cancels without false signal");finish(&c);

    // Native cleanup failure must not deadlock DXMT's void destroy + join.
    begin(&c);listener=create_listener(&c);gpu=gpu_event(&c);event=kernel_new_object(c.p,JF_OBJECT_MANUAL_EVENT,0,0);
    c.p->current_thread=1;demand(!invoke(&c,109,listener,0,0,0),"start cleanup failure worker");c.p->current_thread=0;
    demand(!invoke(&c,104,gpu,listener,event,1),"watch before cancellation failure");c.sink.fail_release=1;
    demand(invoke(&c,110,listener,0,0,0)==0xc0000001U && c.p->threads[1].state==JF_RUNNABLE &&
        !c.p->threads[1].metal_listener && c.p->metal_notification_count==1,"failed release resumes worker but preserves cleanup record");
    unsigned before_reads=c.sink.reads;c.sink.value=10;wake=UINT64_MAX;
    demand(!metal_notifications_poll(c.uc,c.p,2000,&wake) && wake==UINT64_MAX && !kernel_object(c.p,event)->value &&
        before_reads==c.sink.reads,"cancelled notification never polls, signals or requests a busy wake");
    demand(invoke(&c,109,listener,0,0,0)==NT_INVALID_HANDLE && invoke(&c,104,gpu,listener,event,1)==NT_INVALID_HANDLE,
        "cancelled listener cannot restart or accept new registrations");finish(&c);

    begin(&c);listener=create_listener(&c);gpu=gpu_event(&c);event=kernel_new_object(c.p,JF_OBJECT_MANUAL_EVENT,0,0);
    c.p->current_thread=1;demand(!invoke(&c,109,listener,0,0,0),"start read-failure case");c.p->current_thread=0;
    demand(!invoke(&c,104,gpu,listener,event,1),"register read-failure case");c.sink.fail_read=1;
    demand(metal_notifications_poll(c.uc,c.p,1000,&wake)==0xc0000001U && !kernel_object(c.p,event)->value,
        "provider error is reported instead of fabricating completion");c.sink.fail_read=0;finish(&c);

    // Out-of-order registrations, two auto-reset completions and two waiting
    // Windows threads must not collapse into a single signal.
    begin(&c);listener=create_listener(&c);gpu=gpu_event(&c);event=kernel_new_object(c.p,JF_OBJECT_AUTO_EVENT,0,0);
    c.p->current_thread=2;demand(!invoke(&c,109,listener,0,0,0),"park notification service");
    c.p->current_thread=0;demand(!kernel_wait(c.uc,c.p,&event,1,0,0,0),"park first auto-reset waiter");
    c.p->current_thread=1;demand(!kernel_wait(c.uc,c.p,&event,1,0,0,0),"park second auto-reset waiter");
    demand(!invoke(&c,104,gpu,listener,event,99) && !invoke(&c,104,gpu,listener,event,1) &&
        !invoke(&c,104,gpu,listener,event,1),"register unsorted thresholds and duplicate completions");
    c.sink.value=1;poll(&c,1000);
    demand(c.p->threads[0].state==JF_RUNNABLE && c.p->threads[1].state==JF_RUNNABLE &&
        c.p->metal_notification_count==1 && !kernel_object(c.p,event)->value,
        "later eligible notifications wake both waiters without early high-value notification");finish(&c);

    // Exercise the real UNIX gate: a parked call's ABI return must be saved
    // before yielding, so destruction resumes after the call, not inside it.
    begin(&c);listener=create_listener(&c);
    PCJitFreeSection text_section={0,4096,UC_PROT_EXEC|UC_PROT_READ};
    PCJitFreeModule text_module={.base=0x140000000,.length=4096,.sections=&text_section,.section_count=1};
    c.p->modules=&text_module;c.p->count=1;
    uint64_t sp=STACK+1024+8,target=text_module.base,token=PC_JF_METAL_MODULE_TOKEN,op=109,arg=STACK;
    demand(!uc_mem_write(c.uc,sp,&target,8) && !uc_mem_write(c.uc,STACK,&listener,8),"pack real guest call frame");
    demand(!uc_reg_write(c.uc,UC_X86_REG_RSP,&sp) && !uc_reg_write(c.uc,UC_X86_REG_RCX,&token) &&
        !uc_reg_write(c.uc,UC_X86_REG_RDX,&op) && !uc_reg_write(c.uc,UC_X86_REG_R8,&arg),"pack original Win64 UNIX arguments");
    gate(c.uc,UNIX_GATE,1,c.p);
    uint64_t saved_pc=0,saved_sp=0,saved_ax=99;
    demand(!uc_reg_read(c.uc,UC_X86_REG_RIP,&saved_pc) && !uc_reg_read(c.uc,UC_X86_REG_RSP,&saved_sp) &&
        !uc_reg_read(c.uc,UC_X86_REG_RAX,&saved_ax) && saved_pc==target && saved_sp==sp+8 && !saved_ax &&
        c.p->threads[0].state==JF_WAITING && !c.result.status,"actual gate saves successful return PC/SP before park");
    c.p->current_thread=1;demand(!invoke(&c,110,listener,0,0,0) && c.p->threads[0].state==JF_RUNNABLE,
        "other guest thread destroys listener and allows caller return");finish(&c);

    begin(&c);uint64_t first=create_listener(&c);
    for(unsigned i=1;i<JF_METAL_LISTENER_LIMIT;i++)create_listener(&c);
    demand(invoke(&c,108,0,0,0,0)==NT_NO_MEMORY,"listener count bounded");
    demand(!invoke(&c,110,first,0,0,0) && create_listener(&c)!=first,"reuse never revives old listener capability");finish(&c);
    printf("{\"passed\":true,\"checks\":%u,\"physicalIPhoneTested\":false,\"scope\":\"Owned cooperative listeners and real bridge event-value boundary; controllable native sink, not GPU evidence\"}\n",checks);
    return 0;
}
