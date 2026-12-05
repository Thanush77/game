/* Real recorder slots, not a manually advanced count. No guest executes. */
#include "PreparedStartupObserverExpanded.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define OLD_LIMIT 32768U
#define QUERY UINT64_C(0x7fff00000001)
#define MODULE UINT64_C(0x7fff00000002)
#define SYMBOL UINT64_C(0x7fff00000003)
_Static_assert(JN_STARTUP_API_LIMIT==OLD_LIMIT || JN_STARTUP_API_LIMIT==40960U,"qualified capacities");
const uint64_t jn_prepared_base=UINT64_C(0x140000000);
const size_t jn_prepared_image_size=4096;
const JNPreparedImport jn_prepared_imports[]={
    {0,1,"test\\library","VirtualQuery"},
    {8,2,"kernel32.dll","GetModuleHandleW"},
    {16,3,"kernel32.dll","GetProcAddress"}
};
const size_t jn_prepared_import_count=3;
static uint8_t stack[4096],thread[4096],image[4096];
static unsigned dispatched,barrier_stops,budget_forwards,reads,forwards,seed,reject_backend;
typedef struct { uint64_t before[4];JNStartupObserver observer;uint64_t after[4]; } Guarded;
static Guarded *storage;

static int contains(uint64_t at,size_t count,uint64_t base,size_t bytes) {
    return (!count || at<=UINT64_MAX-(count-1)) && at>=base && at-base<=bytes && count<=bytes-(size_t)(at-base);
}
int jn_prepared_budget(JNPreparedCPU *cpu,unsigned count) { (void)cpu;assert(count==1);budget_forwards++;return 1; }
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;assert(status==JN_PREPARED_UNSUPPORTED && target==MODULE);barrier_stops++;return 0;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t at,size_t count,int write) {
    (void)cpu;assert(!write);reads++;
    if(contains(at,count,JN_PREPARED_STACK_BASE,sizeof(stack)))return stack+(size_t)(at-JN_PREPARED_STACK_BASE);
    if(contains(at,count,JN_PREPARED_THREAD_BASE,sizeof(thread)))return thread+(size_t)(at-JN_PREPARED_THREAD_BASE);
    if(contains(at,count,jn_prepared_base,sizeof(image)))return image+(size_t)(at-jn_prepared_base);
    return NULL;
}
static uint8_t *forward_memory(void *context,uint64_t at,size_t count,int write) {
    assert(context==image && at==9 && count==7 && (write==0 || write==1));forwards++;return thread;
}
static int accepts(void *context,uint64_t target) { assert(context==image);return target>=QUERY && target<=SYMBOL; }
static int invoke(void *context,JNPreparedCPU *cpu,uint64_t target) {
    assert(context==image && accepts(context,target));dispatched++;
    if(reject_backend)return 0;
    cpu->reg[0]=seed+48U;cpu->reg[10]^=UINT64_C(0x55);
    uint32_t error=seed+99U;memcpy(thread+0x68,&error,4);
    if(target==QUERY) {
        assert(cpu->reg[2]==JN_PREPARED_STACK_BASE+128);
        memset(stack+128,(uint8_t)(0xa5U^(seed&255U)),48);
    }
    return 1;
}
static void canaries(void) {
    for(unsigned i=0;i<4;i++)assert(storage->before[i]==UINT64_C(0x1122334455667700)+i &&
                                   storage->after[i]==UINT64_C(0xfedcba9876543200)+i);
}
static JNPreparedCPU input(unsigned value) {
    seed=value;reject_backend=0;
    JNPreparedCPU cpu={0};
    for(unsigned i=0;i<16;i++) {
        cpu.reg[i]=UINT64_C(0x1234000000000000)+(uint64_t)value*256+i;
        for(unsigned j=0;j<16;j++)cpu.xmm[i][j]=(uint8_t)(i+j+value);
    }
    cpu.ip=jn_prepared_base+100+4*(value%1000);cpu.flags=0x202;cpu.mxcsr=0x1f80;cpu.x87_control=0x37f;
    cpu.gs_base=JN_PREPARED_THREAD_BASE;cpu.reg[1]=0x100000U+value;
    cpu.reg[2]=JN_PREPARED_STACK_BASE+128;cpu.reg[4]=JN_PREPARED_STACK_BASE+512;cpu.reg[8]=48;cpu.reg[9]=value;
    uint64_t slots[2]={UINT64_C(0xfeed000000000000)+value,UINT64_C(0xbeef000000000000)+value};
    memcpy(stack+512+40,slots,sizeof(slots));
    memset(stack+128,(uint8_t)(0x11U^(value&255U)),48);
    uint32_t error=value+17U;memcpy(thread+0x68,&error,4);
    return cpu;
}
static void cpu_result(const JNPreparedCPU *before,const JNPreparedCPU *after,int handled) {
    JNPreparedCPU expected=*before;
    if(handled) { expected.reg[0]=seed+48U;expected.reg[10]^=UINT64_C(0x55); }
    assert(!memcmp(&expected,after,sizeof(expected)));
}
static void common_record(const JNStartupAPICall *call,const JNPreparedCPU *before,const JNPreparedCPU *after,int handled) {
    assert(call->ip==before->ip && call->target>=QUERY && call->target<=SYMBOL && call->stack_pointer==before->reg[4]);
    assert(call->rax_before==before->reg[0] && call->rax_after==after->reg[0] && call->handled==handled);
    const unsigned registers[]={1,2,8,9};
    for(unsigned i=0;i<4;i++)assert(call->arguments[i]==before->reg[registers[i]]);
    cpu_result(before,after,handled);canaries();
}
static void query_record(const JNStartupAPICall *call,const JNPreparedCPU *before,const JNPreparedCPU *after) {
    common_record(call,before,after,1);
    assert(call->entry==jn_prepared_imports && !call->invocation_withheld);
    assert(call->error_before_readable && call->error_after_readable && call->error_before==seed+17U && call->error_after==seed+99U);
    assert(call->before.readable && call->after.readable && call->before.bytes==48 && call->after.bytes==48);
    assert(call->before.address==before->reg[2] && call->after.address==before->reg[2]);
    for(unsigned i=0;i<48;i++)assert(call->before.data[i]==(uint8_t)(0x11U^(seed&255U)) &&
                                    call->after.data[i]==(uint8_t)(0xa5U^(seed&255U)));
    for(unsigned i=0;i<2;i++)assert(call->stack_slots[i].readable && !call->stack_slots[i].overflow &&
        call->stack_slots[i].value==(i ? UINT64_C(0xbeef000000000000):UINT64_C(0xfeed000000000000))+seed);
}
int main(void) {
    storage=calloc(1,sizeof(*storage));assert(storage);
    for(unsigned i=0;i<4;i++) { storage->before[i]=UINT64_C(0x1122334455667700)+i;storage->after[i]=UINT64_C(0xfedcba9876543200)+i; }
    JNStartupObserver *observer=&storage->observer;
    JNPreparedBackend backend=jn_startup_observer_backend(observer,(JNPreparedBackend){image,forward_memory,accepts,invoke});
    assert(backend.accepts(backend.context,QUERY) && !backend.accepts(backend.context,0));
    assert(backend.memory(backend.context,9,7,0)==thread && backend.memory(backend.context,9,7,1)==thread && forwards==2);
    unsigned newly_recorded=0;
    for(unsigned i=0;i<JN_STARTUP_API_LIMIT-12;i++) {
        JNPreparedCPU cpu=input(i),before=cpu;
        assert(backend.invoke(backend.context,&cpu,QUERY));
        assert(observer->count==i+1 && !observer->truncated);
        query_record(observer->calls+i,&before,&cpu);
        if(i>=OLD_LIMIT)newly_recorded++;
    }
    const uint8_t wide[]={0x4b,0,0xe9,0,0x2e,0,0x64,0,0x6c,0,0x6c,0,0,0};
    const char ascii[]="Quoted\"\\Name";
    memcpy(image+100,wide,sizeof(wide));memcpy(image+200,ascii,sizeof(ascii));
    memset(image+400,'A',256);image[4094]='X';image[4095]='Y';
    for(unsigned mode=0;mode<12;mode++) {
        unsigned index=observer->count;JNPreparedCPU cpu=input(0x10000U+mode);
        uint64_t target=QUERY;observer->stop_before_named_module=0;
        if(mode==0 || mode==5 || mode==10) { target=MODULE;cpu.reg[1]=mode==5 ? UINT64_MAX:jn_prepared_base+100; }
        if(mode>=1 && mode<=4) { target=SYMBOL;cpu.reg[2]=mode==1 ? jn_prepared_base+200:mode==2 ? 123:mode==3 ? jn_prepared_base+400:jn_prepared_base+4094; }
        if(mode==6)cpu.reg[4]=UINT64_MAX-20;
        if(mode==7) { cpu.reg[4]=JN_PREPARED_STACK_BASE+sizeof(stack)-48;uint64_t slot=0x12345678;memcpy(stack+sizeof(stack)-8,&slot,8); }
        if(mode==8)cpu.gs_base=0;
        if(mode==9) { cpu.reg[2]=UINT64_MAX;reject_backend=1; }
        if(mode==10)observer->stop_before_named_module=1;
        JNPreparedCPU before=cpu;unsigned calls_before=dispatched;
        int handled=mode!=9 && mode!=10;
        assert(backend.invoke(backend.context,&cpu,target)==handled);
        assert(observer->count==index+1 && !observer->truncated);
        JNStartupAPICall *call=observer->calls+index;
        common_record(call,&before,&cpu,handled);
        assert(dispatched==calls_before+(mode!=10));
        if(mode==0)assert(call->input_string.terminated && call->input_string.unit_bytes==2 && call->input_string.bytes==sizeof(wide) && !memcmp(call->input_string.data,wide,sizeof(wide)));
        if(mode==1)assert(call->input_string.terminated && call->input_string.unit_bytes==1 && call->input_string.bytes==sizeof(ascii) && !memcmp(call->input_string.data,ascii,sizeof(ascii)));
        if(mode==2)assert(call->input_string.is_ordinal && !call->input_string.bytes);
        if(mode==3)assert(call->input_string.truncated && !call->input_string.terminated && call->input_string.bytes==256);
        if(mode==4)assert(call->input_string.inaccessible && call->input_string.bytes==2 && call->input_string.data[1]=='Y');
        if(mode==5)assert(call->input_string.inaccessible && !call->input_string.bytes);
        if(mode==6)assert(call->stack_slots[0].overflow && call->stack_slots[1].overflow && !call->stack_slots[0].readable && !call->stack_slots[1].readable);
        if(mode==7)assert(call->stack_slots[0].readable && call->stack_slots[0].value==0x12345678 && !call->stack_slots[1].readable && !call->stack_slots[1].overflow);
        if(mode==8)assert(!call->error_before_readable && !call->error_after_readable);
        if(mode==9)assert(!call->handled && !call->before.readable && !call->after.readable);
        if(mode==10)assert(call->invocation_withheld && !call->handled);
        if(mode==11)query_record(call,&before,&cpu);
        if(index>=OLD_LIMIT)newly_recorded++;
    }
    assert(observer->count==JN_STARTUP_API_LIMIT && newly_recorded==JN_STARTUP_API_LIMIT-OLD_LIMIT);
    assert(observer->calls[OLD_LIMIT-1].target && observer->calls[JN_STARTUP_API_LIMIT-1].target==QUERY);
    JNStartupAPICall last=observer->calls[JN_STARTUP_API_LIMIT-1];
    JNPreparedCPU cpu=input(90000),before=cpu;unsigned count=dispatched;
    assert(backend.invoke(backend.context,&cpu,QUERY) && observer->truncated && dispatched==count+1);
    cpu_result(&before,&cpu,1);
    cpu=input(90001);before=cpu;reject_backend=1;count=dispatched;
    assert(!backend.invoke(backend.context,&cpu,QUERY) && dispatched==count+1);cpu_result(&before,&cpu,0);
    observer->stop_before_named_module=1;cpu=input(90002);cpu.reg[1]=jn_prepared_base+100;before=cpu;
    count=dispatched;unsigned reads_before=reads;
    assert(!backend.invoke(backend.context,&cpu,MODULE) && dispatched==count && reads==reads_before && barrier_stops==2);
    cpu_result(&before,&cpu,0);
    assert(observer->count==JN_STARTUP_API_LIMIT && !memcmp(&last,observer->calls+JN_STARTUP_API_LIMIT-1,sizeof(last)));canaries();
    jn_startup_observer_stop_at(0);assert(jn_startup_observed_budget(&cpu,1) && budget_forwards==1);
    printf("{\"capacity\":%u,\"recorded\":%u,\"newlyAvailableSlotsRecorded\":%u,\"tailCases\":12,\"observerBytes\":%zu,\"heapBytes\":%zu,\"callBytes\":%zu,\"oldBoundaryLastChecked\":true,\"newBoundaryFirstChecked\":%s,\"realExhaustionDispatchAndRejection\":true,\"barrierAfterRealExhaustion\":true,\"canariesPreserved\":true,\"guestExecuted\":false}\n",
        JN_STARTUP_API_LIMIT,observer->count,newly_recorded,sizeof(*observer),sizeof(*storage),sizeof(JNStartupAPICall),JN_STARTUP_API_LIMIT>OLD_LIMIT ? "true":"false");
    printf("{\"observer\":true");jn_startup_observer_print_calls(observer);printf("}\n");
    free(storage);return 0;
}
