#include "PreparedStartupObserver.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

/* An independently controlled backend, not a Windows service implementation.
 * Compare direct/wrapped dispatch and raw memory, including rejection paths. */
const uint64_t jn_prepared_base=UINT64_C(0x140000000);
const size_t jn_prepared_image_size=4096;
const JNPreparedImport jn_prepared_imports[]={{0,10,"kernel32.dll","GetProcAddress"}};
const size_t jn_prepared_import_count=1;
#define IMPORT UINT64_C(0x7fff0000000a)
#define NATIVE UINT64_C(0x76001000)
#define OTHER UINT64_C(0x76001010)
static uint8_t image[4096],stack[JN_PREPARED_STACK_BYTES],thread[JN_PREPARED_THREAD_BYTES];
static uint64_t deny=UINT64_MAX,result=48;
static int handled=1;
static unsigned dispatched,stopped;
static JNStartupObserver observer,saved_observer;
int jn_prepared_budget(JNPreparedCPU *cpu,unsigned count) { (void)cpu;(void)count;return 1; }
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;assert(status==JN_PREPARED_UNSUPPORTED && target==OTHER);stopped++;return 0;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t address,size_t bytes,int write) {
    (void)cpu;assert(!write);
    if(address==deny)return NULL;
    if(address>=JN_PREPARED_STACK_BASE && bytes<=sizeof(stack) && address-JN_PREPARED_STACK_BASE<=sizeof(stack)-bytes)
        return stack+(address-JN_PREPARED_STACK_BASE);
    if(address>=JN_PREPARED_THREAD_BASE && bytes<=sizeof(thread) && address-JN_PREPARED_THREAD_BASE<=sizeof(thread)-bytes)
        return thread+(address-JN_PREPARED_THREAD_BASE);
    if(address>=jn_prepared_base && bytes<=sizeof(image) && address-jn_prepared_base<=sizeof(image)-bytes)
        return image+(address-jn_prepared_base);
    return NULL;
}
static int accepts(void *context,uint64_t target) {
    assert(context==image);return target==IMPORT || target==NATIVE || target==OTHER;
}
static int invoke(void *context,JNPreparedCPU *cpu,uint64_t target) {
    assert(context==image && accepts(context,target));dispatched++;
    if(!handled)return 0;
    cpu->reg[0]=result;
    if(target==NATIVE)memset(stack+200,0xa5,8);
    return 1;
}
static JNPreparedBackend reset(void) {
    handled=1;result=48;deny=UINT64_MAX;
    return jn_startup_observer_backend(&observer,(JNPreparedBackend){image,NULL,accepts,invoke});
}
static void lookup(JNPreparedBackend backend,JNPreparedCPU *cpu,const char *name,uint64_t address) {
    memcpy(image+32,name,strlen(name)+1);
    cpu->reg[1]=0x76000000;cpu->reg[2]=jn_prepared_base+32;result=address;
    assert(backend.invoke(backend.context,cpu,IMPORT)==handled);
}
int main(void) {
    JNPreparedBackend backend=reset();JNPreparedCPU cpu={0};cpu.gs_base=JN_PREPARED_THREAD_BASE;
    cpu.ip=jn_prepared_base+100;cpu.reg[4]=JN_PREPARED_STACK_BASE+512;cpu.flags=0x202;
    const uint64_t slots[2]={UINT64_C(0xfedcba9876543210),UINT64_C(0x123456789abcdef0)};
    memcpy(stack+512+40,slots,sizeof(slots));
    lookup(backend,&cpu,"QueryPerformanceCounter",NATIVE);
    cpu.reg[1]=JN_PREPARED_STACK_BASE+200;result=123;
    memset(stack+200,0x11,8);JNPreparedCPU before=cpu;
    uint8_t before_stack[sizeof(stack)],before_thread[sizeof(thread)],before_image[sizeof(image)];
    memcpy(before_stack,stack,sizeof(stack));memcpy(before_thread,thread,sizeof(thread));memcpy(before_image,image,sizeof(image));
    unsigned dispatch_before=dispatched;assert(backend.invoke(backend.context,&cpu,NATIVE));
    assert(dispatched==dispatch_before+1);JNPreparedCPU wrapped=cpu;
    uint8_t wrapped_stack[sizeof(stack)];memcpy(wrapped_stack,stack,sizeof(stack));
    const JNStartupAPICall *call=observer.calls+1;
    assert(!call->entry && !strcmp(call->resolved_name,"QueryPerformanceCounter") && call->resolved_lookup_call==1);
    assert(call->target==NATIVE && call->resolved_module==0x76000000 && !call->resolved_ambiguous);
    assert(call->before.readable && call->after.readable && call->before.bytes==8);
    assert(call->before.data[0]==0x11 && call->after.data[0]==0xa5);
    for(unsigned i=0;i<2;i++)assert(call->stack_slots[i].readable && call->stack_slots[i].value==slots[i]);
    assert(!memcmp(thread,before_thread,sizeof(thread)) && !memcmp(image,before_image,sizeof(image)));
    cpu=before;memcpy(stack,before_stack,sizeof(stack));assert(invoke(image,&cpu,NATIVE));
    assert(!memcmp(&cpu,&wrapped,sizeof(cpu)) && !memcmp(stack,wrapped_stack,sizeof(stack)));
    saved_observer=observer;
    /* Same address/name/module is unambiguous; aliases or different module
     * handles explicitly lose the name instead of choosing a convenient one. */
    lookup(backend,&cpu,"QueryPerformanceCounter",NATIVE);assert(backend.invoke(backend.context,&cpu,NATIVE));
    assert(observer.calls[3].resolved_lookup_call==1);
    lookup(backend,&cpu,"DifferentName",NATIVE);assert(backend.invoke(backend.context,&cpu,NATIVE));
    assert(observer.calls[5].resolved_ambiguous && !observer.calls[5].resolved_name[0]);
    backend=reset();lookup(backend,&cpu,"QueryPerformanceCounter",NATIVE);
    cpu.reg[1]=0x76002000;result=NATIVE;assert(backend.invoke(backend.context,&cpu,IMPORT));
    assert(backend.invoke(backend.context,&cpu,NATIVE));assert(observer.calls[2].resolved_ambiguous);
    /* Failure, ordinal, truncated, inaccessible, NULL and non-ASCII names
     * cannot invent a callable name. Dispatch and its rejection still occur. */
    for(unsigned test=0;test<6;test++) {
        backend=reset();cpu.reg[1]=0x76000000;cpu.reg[2]=jn_prepared_base+32;result=OTHER;
        memcpy(image+32,"SomeFunction",13);
        if(test==0)handled=0;
        if(test==1)cpu.reg[2]=15;
        if(test==2)memset(image+32,'X',256);
        if(test==3)cpu.reg[2]=jn_prepared_base+4095;
        if(test==4)cpu.reg[2]=0;
        if(test==5)image[32]=0xff;
        image[4095]='X';assert(backend.invoke(backend.context,&cpu,IMPORT)==handled);
        handled=0;before=cpu;dispatch_before=dispatched;
        assert(!backend.invoke(backend.context,&cpu,OTHER));
        assert(dispatched==dispatch_before+1 && !memcmp(&before,&cpu,sizeof(cpu)));
        assert(!observer.calls[1].resolved_lookup_call && !observer.calls[1].resolved_name[0]);
    }
    /* Each stack slot obeys its own access check. NULL JSON is required for
     * missing bytes, not a fabricated zero argument. Overflow never wraps. */
    backend=reset();cpu.reg[4]=JN_PREPARED_STACK_BASE+sizeof(stack)-48;
    assert(backend.invoke(backend.context,&cpu,OTHER));call=observer.calls;
    assert(call->stack_slots[0].readable && !call->stack_slots[1].readable);
    cpu.reg[4]=JN_PREPARED_STACK_BASE+512;deny=cpu.reg[4]+40;
    assert(backend.invoke(backend.context,&cpu,OTHER));call=observer.calls+1;
    assert(!call->stack_slots[0].readable && call->stack_slots[1].readable);
    deny=UINT64_MAX;cpu.reg[4]=UINT64_MAX-20;
    assert(backend.invoke(backend.context,&cpu,OTHER));call=observer.calls+2;
    assert(call->stack_slots[0].overflow && call->stack_slots[1].overflow);
    assert(!call->stack_slots[0].readable && !call->stack_slots[1].readable);
    /* Resolving GetModuleHandleW dynamically must not bypass the chosen
     * admission barrier, including after trace exhaustion. */
    backend=reset();lookup(backend,&cpu,"GetModuleHandleW",OTHER);observer.stop_before_named_module=1;
    cpu.reg[1]=jn_prepared_base+32;before=cpu;dispatch_before=dispatched;
    assert(!backend.invoke(backend.context,&cpu,OTHER));
    assert(stopped==1 && dispatched==dispatch_before && !memcmp(&before,&cpu,sizeof(cpu)));
    assert(observer.calls[1].invocation_withheld && observer.calls[1].resolved_lookup_call==1);
    observer.count=JN_STARTUP_API_LIMIT;before=cpu;
    assert(!backend.invoke(backend.context,&cpu,OTHER));
    assert(stopped==2 && observer.truncated && dispatched==dispatch_before && !memcmp(&before,&cpu,sizeof(cpu)));
    printf("{\"nativeLookupCorrelation\":true,\"aliasesRemainAmbiguous\":true,\"invalidNamesNotGuessed\":true,\"directWrappedCPUAndMemoryMatch\":true,\"independentStackSlots\":true,\"unreadableAndOverflowSlots\":true,\"nativeAdmissionBarrierAtTraceLimit\":true,\"guestCodeExecuted\":false}\n");
    printf("{\"observer\":true");jn_startup_observer_print_calls(&saved_observer);printf("}\n");
    return 0;
}
