#include "PreparedStartupObserver.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

/* Independent bounded memory/backend fixture: the observer may record reads,
 * but must preserve the backend's exact result, CPU changes and dispatch count. */
const uint64_t jn_prepared_base=UINT64_C(0x140000000);
const size_t jn_prepared_image_size=4096;
const JNPreparedImport jn_prepared_imports[]={
    {0,1,"test\\library","VirtualQuery"},
    {8,2,"kernel32.dll","GetSystemTimeAsFileTime"},
    {16,3,"kernel32.dll","QueryPerformanceCounter"},
    {24,4,"kernel32.dll","QueryPerformanceFrequency"},
    {32,5,"kernel32.dll","GetModuleHandleW"},
    {40,6,"kernel32.dll","GetProcAddress"}
};
const size_t jn_prepared_import_count=6;
static uint8_t stack[JN_PREPARED_STACK_BYTES],thread[JN_PREPARED_THREAD_BYTES];
static uint8_t image[4096];
static unsigned diagnostic_reads,dispatches,forwarded_reads,forwarded_writes;
static int answer=1;
static unsigned budget_forwards,diagnostic_stops;
static unsigned module_stops;
int jn_prepared_budget(JNPreparedCPU *cpu,unsigned count) { (void)cpu;assert(count==1);budget_forwards++;return 1; }
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;
    if(status==JN_PREPARED_UNSUPPORTED) { assert(target==UINT64_C(0x7fff00000005));module_stops++;return 0; }
    assert(!target && status==JN_PREPARED_BUDGET);diagnostic_stops++;return 0;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t address,size_t bytes,int write) {
    (void)cpu;assert(!write);diagnostic_reads++;
    if(bytes<=sizeof(stack) && address>=JN_PREPARED_STACK_BASE &&
       address-JN_PREPARED_STACK_BASE<=sizeof(stack)-bytes)return stack+(address-JN_PREPARED_STACK_BASE);
    if(bytes<=sizeof(thread) && address>=JN_PREPARED_THREAD_BASE &&
       address-JN_PREPARED_THREAD_BASE<=sizeof(thread)-bytes)return thread+(address-JN_PREPARED_THREAD_BASE);
    if(bytes<=sizeof(image) && address>=jn_prepared_base &&
       address-jn_prepared_base<=sizeof(image)-bytes)return image+(address-jn_prepared_base);
    return NULL;
}
static uint8_t *forward_memory(void *context,uint64_t address,size_t bytes,int write) {
    assert(context==stack && address==9 && bytes==7);
    if(write)forwarded_writes++;else forwarded_reads++;return thread;
}
static int accept(void *context,uint64_t target) {
    assert(context==stack);return target>=UINT64_C(0x7fff00000001) && target<=UINT64_C(0x7fff00000006);
}
static int invoke(void *context,JNPreparedCPU *cpu,uint64_t target) {
    assert(context==stack && target>=UINT64_C(0x7fff00000001) && target<=UINT64_C(0x7fff00000006));dispatches++;
    cpu->reg[0]=answer ? 48:0;
    if(answer)memset(stack+(target==UINT64_C(0x7fff00000001) ? 128:200),0xa5,target==UINT64_C(0x7fff00000001) ? 48:8);
    return answer;
}
int main(void) {
    JNStartupObserver observer;
    JNPreparedBackend backend=jn_startup_observer_backend(&observer,(JNPreparedBackend){stack,forward_memory,accept,invoke});
    assert(backend.accepts(backend.context,UINT64_C(0x7fff00000001))==1);
    assert(backend.accepts(backend.context,0)==0);
    assert(backend.memory(backend.context,9,7,0)==thread && backend.memory(backend.context,9,7,1)==thread);
    assert(forwarded_reads==1 && forwarded_writes==1);
    JNPreparedCPU cpu={0};cpu.gs_base=JN_PREPARED_THREAD_BASE;
    cpu.ip=UINT64_C(0x140001234);cpu.reg[0]=77;cpu.reg[1]=0x1234;
    cpu.reg[2]=JN_PREPARED_STACK_BASE+128;cpu.reg[8]=48;cpu.reg[9]=99;
    assert(backend.invoke(backend.context,&cpu,UINT64_C(0x7fff00000001))==1);
    assert(dispatches==1 && cpu.reg[0]==48 && observer.count==1);
    const JNStartupAPICall *call=observer.calls;
    assert(call->entry==jn_prepared_imports && call->ip==cpu.ip && call->arguments[0]==0x1234);
    assert(call->arguments[1]==JN_PREPARED_STACK_BASE+128 && call->arguments[2]==48 && call->arguments[3]==99);
    assert(call->rax_before==77 && call->rax_after==48 && call->before.readable && call->after.readable);
    for(unsigned n=0;n<48;n++)assert(call->before.data[n]==0 && call->after.data[n]==0xa5);
    /* Unreadable outputs/errors stay unavailable, never fabricated as readable. */
    answer=0;cpu.reg[2]=UINT64_MAX;cpu.gs_base=0;
    assert(backend.invoke(backend.context,&cpu,UINT64_C(0x7fff00000001))==0);
    assert(dispatches==2 && cpu.reg[0]==0 && !observer.calls[1].handled);
    assert(!observer.calls[1].before.readable && !observer.calls[1].after.readable);
    assert(!observer.calls[1].error_before_readable && !observer.calls[1].error_after_readable);
    for(unsigned n=2;n<JN_STARTUP_API_LIMIT+3;n++)
        assert(backend.invoke(backend.context,&cpu,UINT64_C(0x7fff00000001))==0);
    assert(observer.count==JN_STARTUP_API_LIMIT && observer.truncated && dispatches==JN_STARTUP_API_LIMIT+3);
    JNPreparedGuestSnapshot guest={0};guest.flags=0x202;guest.reg[5]=JN_PREPARED_STACK_BASE+sizeof(stack)-8;
    JNStartupMemory snapshot;
    JNPreparedCPU before=cpu;uint8_t saved[sizeof(stack)];memcpy(saved,stack,sizeof(stack));
    jn_startup_observer_memory(&observer,&guest,&snapshot);
    assert(snapshot.stack.readable && snapshot.stack.bytes==72 && snapshot.flags==0x202);
    assert(!memcmp(saved,stack,sizeof(stack)) && !memcmp(&before,&cpu,sizeof(cpu)));
    image[7]=0x5a;observer.watch_address=jn_prepared_base+7;
    jn_startup_observer_memory(&observer,&guest,&snapshot);
    assert(snapshot.probes[7].readable && snapshot.probes[7].address==jn_prepared_base+7 && snapshot.probes[7].data[0]==0x5a);
    assert(!memcmp(&before,&cpu,sizeof(cpu)) && image[7]==0x5a);
    observer.watch_address=UINT64_MAX;jn_startup_observer_memory(&observer,&guest,&snapshot);
    assert(!snapshot.probes[7].readable && !snapshot.probes[7].address);
    /* Before an import there is no retained CPU; snapshots must say unavailable. */
    jn_startup_observer_backend(&observer,(JNPreparedBackend){stack,forward_memory,accept,invoke});
    jn_startup_observer_memory(&observer,&guest,&snapshot);assert(!snapshot.stack.readable);
    assert(diagnostic_reads>0);
    jn_startup_observer_stop_at(0);assert(jn_startup_observed_budget(&cpu,1) && budget_forwards==1);
    jn_startup_observer_stop_at(cpu.ip+1);assert(jn_startup_observed_budget(&cpu,1) && budget_forwards==2);
    jn_startup_observer_stop_at(cpu.ip);assert(!jn_startup_observed_budget(&cpu,1) && diagnostic_stops==1 && budget_forwards==2);
    assert(jn_startup_observer_target_reached());jn_startup_observer_stop_at(0);assert(!jn_startup_observer_target_reached());
    jn_startup_observer_backend(&observer,(JNPreparedBackend){stack,forward_memory,accept,invoke});
    cpu.gs_base=JN_PREPARED_THREAD_BASE;cpu.reg[1]=JN_PREPARED_STACK_BASE+200;answer=1;
    for(unsigned index=0;index<3;index++) {
        memset(stack+200,0x11,8);cpu.reg[0]=77;
        assert(backend.invoke(backend.context,&cpu,UINT64_C(0x7fff00000002)+index)==1);
        const JNStartupAPICall *clock=observer.calls+index;
        assert(clock->before.readable && clock->after.readable && clock->before.bytes==8 && clock->after.bytes==8);
        assert(clock->before.address==cpu.reg[1] && clock->after.address==cpu.reg[1] && clock->rax_before==77 && clock->rax_after==48);
        for(unsigned n=0;n<8;n++)assert(clock->before.data[n]==0x11 && clock->after.data[n]==0xa5);
    }
    answer=0;cpu.reg[1]=UINT64_MAX;
    assert(!backend.invoke(backend.context,&cpu,UINT64_C(0x7fff00000003)));
    assert(!observer.calls[3].before.readable && !observer.calls[3].after.readable && !observer.calls[3].handled);
    jn_startup_observer_backend(&observer,(JNPreparedBackend){stack,forward_memory,accept,invoke});
    const uint64_t module=UINT64_C(0x7fff00000005),symbol=module+1;
    const uint8_t wide[]={0x4b,0,0xe9,0,0x2e,0,0x64,0,0x6c,0,0x6c,0,0,0};
    memcpy(image+100,wide,sizeof(wide));cpu.reg[1]=jn_prepared_base+100;answer=1;
    uint8_t original_image[sizeof(image)];memcpy(original_image,image,sizeof(image));
    unsigned prior_dispatches=dispatches;
    assert(backend.invoke(backend.context,&cpu,module));
    JNStartupString *input=&observer.calls[0].input_string;
    assert(input->unit_bytes==2 && input->bytes==sizeof(wide) && input->terminated && !input->inaccessible && !input->truncated);
    assert(!memcmp(input->data,wide,sizeof(wide)) && !memcmp(original_image,image,sizeof(image)));
    assert(dispatches==prior_dispatches+1 && observer.calls[0].rax_after==48 && !observer.calls[0].invocation_withheld);
    /* ASCII, null module, ordinal, partial unreadable, bounded unterminated,
     * UTF-16 tail and overflow reads all retain exact raw bytes and outcomes. */
    memcpy(image+200,"Quoted\"\\Name",13);cpu.reg[2]=jn_prepared_base+200;
    assert(backend.invoke(backend.context,&cpu,symbol));input=&observer.calls[1].input_string;
    assert(input->unit_bytes==1 && input->terminated && input->bytes==13 && !memcmp(input->data,image+200,13));
    unsigned reads=diagnostic_reads;cpu.reg[1]=0;assert(backend.invoke(backend.context,&cpu,module));
    input=&observer.calls[2].input_string;assert(input->is_null && !input->bytes && diagnostic_reads==reads+4);
    cpu.reg[2]=123;assert(backend.invoke(backend.context,&cpu,symbol));input=&observer.calls[3].input_string;
    assert(input->is_ordinal && !input->bytes && !input->is_null);
    memset(image+400,'A',JN_STARTUP_STRING_BYTES);cpu.reg[2]=jn_prepared_base+400;
    assert(backend.invoke(backend.context,&cpu,symbol));input=&observer.calls[4].input_string;
    assert(input->truncated && !input->terminated && !input->inaccessible && input->bytes==JN_STARTUP_STRING_BYTES);
    image[4094]='X';image[4095]='Y';cpu.reg[2]=jn_prepared_base+4094;
    assert(backend.invoke(backend.context,&cpu,symbol));input=&observer.calls[5].input_string;
    assert(input->inaccessible && !input->terminated && !input->truncated && input->bytes==2 && input->data[1]=='Y');
    cpu.reg[1]=jn_prepared_base+4095;assert(backend.invoke(backend.context,&cpu,module));
    input=&observer.calls[6].input_string;assert(input->inaccessible && !input->bytes);
    cpu.reg[1]=UINT64_MAX;assert(backend.invoke(backend.context,&cpu,module));
    input=&observer.calls[7].input_string;assert(input->inaccessible && !input->bytes);
    cpu.reg[1]=jn_prepared_base+100;observer.stop_before_named_module=1;
    before=cpu;prior_dispatches=dispatches;memcpy(saved,stack,sizeof(stack));memcpy(original_image,image,sizeof(image));
    assert(!backend.invoke(backend.context,&cpu,module));
    assert(observer.calls[8].invocation_withheld && !observer.calls[8].handled && module_stops==1 && dispatches==prior_dispatches);
    assert(!memcmp(&before,&cpu,sizeof(cpu)) && !memcmp(saved,stack,sizeof(stack)) && !memcmp(original_image,image,sizeof(image)));
    cpu.reg[1]=0;assert(backend.invoke(backend.context,&cpu,module));assert(!observer.calls[9].invocation_withheld);
    printf("{\"forwardingPreserved\":true,\"rejectedResultsPreserved\":true,\"unreadableReported\":true,\"truncationStillDispatches\":true,\"snapshotsReadOnly\":true,\"explicitWatchReadOnly\":true,\"invalidWatchIgnored\":true,\"boundedInputStrings\":true,\"moduleAdmissionBarrier\":true}\n");
    /* Parse the actual serializer too; raw Unicode/quotes never become JSON syntax. */
    putchar('{');printf("\"observer\":true");jn_startup_observer_print_calls(&observer);printf("}\n");
    while(observer.count<JN_STARTUP_API_LIMIT) {
        cpu.reg[2]=0;assert(backend.invoke(backend.context,&cpu,UINT64_C(0x7fff00000001)));
    }
    prior_dispatches=dispatches;cpu.reg[1]=jn_prepared_base+100;before=cpu;
    assert(!backend.invoke(backend.context,&cpu,module));
    assert(module_stops==2 && observer.truncated && dispatches==prior_dispatches && !memcmp(&before,&cpu,sizeof(cpu)));
    return 0;
}
