// SPDX-License-Identifier: GPL-2.0-or-later
// Exercise the production NT alert kernel using real CPU contexts and checked
// guest pages. This does not qualify Windows device teardown or gameplay.
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include <stdio.h>

#define ALERT_TEST_BASE UINT64_C(0x64000000)
#define ALERT_LIST (ALERT_TEST_BASE+64)
#define ALERT_SENTINEL UINT64_C(0x123456789abcdef0)
#define ALERT_PRESERVED UINT64_C(0xfedcba9876543210)
#define ALERT_BAD_CID UINT32_C(0xc000000b)

typedef struct {
    uc_engine *uc;
    Process process;
    PCJitFreeResult result;
    PCJitFreeModule module;
    PCJitFreeSection sections[2];
    unsigned char *memory;
} AlertFixture;
static unsigned alert_checks;
static void require(int condition,const char *name) {
    if(!condition) { fprintf(stderr,"FAILED: %s\n",name);exit(1); }
    alert_checks++;
}
static uint64_t context_value(AlertFixture *fixture,unsigned index,int reg) {
    uint64_t value=0;
    require(!uc_context_reg_read(fixture->process.threads[index].context,reg,&value),"read real saved context");
    return value;
}
static void reset_threads(AlertFixture *fixture) {
    Process *p=&fixture->process;
    fixture->result.status=0;fixture->result.engine_error=0;
    p->current_thread=0;p->yield_requested=0;
    for(unsigned i=0;i<p->thread_count;i++) {
        JFThread *t=&p->threads[i];uc_context *context=t->context;
        *t=(JFThread){.context=context,.id=i+2,.state=JF_RUNNABLE};
        uint64_t accumulator=ALERT_SENTINEL+i,preserved=ALERT_PRESERVED+i;
        require(!uc_context_reg_write(context,UC_X86_REG_RAX,&accumulator) &&
                !uc_context_reg_write(context,UC_X86_REG_RBX,&preserved),"seed saved architectural registers");
    }
}
static void initialize(AlertFixture *fixture) {
    memset(fixture,0,sizeof(*fixture));
    fixture->memory=calloc(2,(size_t)PAGE);
    require(fixture->memory!=NULL,"allocate isolated guest backing");
    fixture->sections[0]=(PCJitFreeSection){.offset=0,.size=PAGE,.protection=UC_PROT_READ};
    fixture->sections[1]=(PCJitFreeSection){.offset=PAGE,.size=PAGE,.protection=UC_PROT_WRITE};
    fixture->module=(PCJitFreeModule){.image=fixture->memory,.length=2*PAGE,.base=ALERT_TEST_BASE,
        .sections=fixture->sections,.section_count=2};
    fixture->process=(Process){.modules=&fixture->module,.count=1,.result=&fixture->result,
        .thread_start_thunk=1,.scheduler_active=1,.thread_count=4};
    require(!uc_open(UC_ARCH_X86,UC_MODE_64,&fixture->uc),"open original CPU context API");
    require(!uc_mem_map_ptr(fixture->uc,ALERT_TEST_BASE,2*PAGE,UC_PROT_ALL,fixture->memory),"map independent guest pages");
    for(unsigned i=0;i<fixture->process.thread_count;i++) {
        require(!uc_context_alloc(fixture->uc,&fixture->process.threads[i].context),"allocate distinct worker context");
        require(!uc_context_save(fixture->uc,fixture->process.threads[i].context),"initialize architectural context");
    }
    reset_threads(fixture);
}
static void finish(AlertFixture *fixture) {
    for(unsigned i=0;i<fixture->process.thread_count;i++)uc_context_free(fixture->process.threads[i].context);
    require(!uc_close(fixture->uc),"close CPU and guest mapping before backing release");
    free(fixture->memory);
}
static uint32_t invoke(AlertFixture *fixture,uint32_t code,uint64_t first,uint64_t second,uint64_t third,uint64_t fourth) {
    uint64_t arguments[11]={first,second,third,fourth};uint32_t status=UINT32_MAX;
    require(kernel_nt_call(fixture->uc,&fixture->process,code,arguments,&status),"production NT dispatch handles alert operation");
    require(!fixture->result.status && !fixture->result.engine_error,"alert call leaves CPU engine healthy");
    return status;
}
static void list_at(AlertFixture *fixture,uint64_t address,const uint64_t *ids,size_t count) {
    require(!uc_mem_write(fixture->uc,address,ids,count*sizeof(*ids)),"write caller-owned ID snapshot");
}
static void park_alert(AlertFixture *fixture,unsigned index) {
    JFThread *thread=&fixture->process.threads[index];
    thread->state=JF_WAITING;thread->alert_waiting=1;thread->wait_deadline=UINT64_MAX;
}
static void unchanged_threads(AlertFixture *fixture,const JFThread before[4]) {
    for(unsigned i=0;i<4;i++) {
        require(!memcmp(&fixture->process.threads[i],before+i,sizeof(*before)),"failed bulk call leaves every wait/ownership field unchanged");
        require(context_value(fixture,i,UC_X86_REG_RAX)==ALERT_SENTINEL+i,"failed bulk call leaves accumulator unchanged");
        require(context_value(fixture,i,UC_X86_REG_RBX)==ALERT_PRESERVED+i,"failed bulk call leaves nonvolatile register unchanged");
    }
}
static void test_invalid_lists(AlertFixture *fixture) {
    const uint64_t bad_addresses[]={UINT64_MAX-7,ALERT_TEST_BASE+2*PAGE,ALERT_TEST_BASE+PAGE-8,ALERT_TEST_BASE+PAGE};
    uint64_t ids[2]={3,4};list_at(fixture,ALERT_LIST,ids,2);
    for(unsigned n=0;n<sizeof(bad_addresses)/sizeof(*bad_addresses);n++) {
        reset_threads(fixture);park_alert(fixture,1);park_alert(fixture,2);
        JFThread before[4];memcpy(before,fixture->process.threads,sizeof(before));
        require(invoke(fixture,0x64,bad_addresses[n],2,0,0)==NT_ACCESS_VIOLATION,
            "overflow, unmapped, cross-permission and unreadable ID lists fail before delivery");
        unchanged_threads(fixture,before);
    }
    reset_threads(fixture);park_alert(fixture,1);park_alert(fixture,2);
    JFThread before[4];memcpy(before,fixture->process.threads,sizeof(before));
    require(invoke(fixture,0x64,ALERT_LIST,257,0,0)==NT_NOT_IMPLEMENTED,"larger genuine lists remain explicitly unsupported");
    unchanged_threads(fixture,before);
    require(invoke(fixture,0x64,ALERT_LIST,2,1,0)==NT_NOT_IMPLEMENTED &&
            invoke(fixture,0x64,ALERT_LIST,2,0,1)==NT_NOT_IMPLEMENTED,"reserved arguments cannot trigger partial alerts");
    unchanged_threads(fixture,before);
    require(invoke(fixture,0x64,UINT64_MAX,0,0,0)==0,"empty list does not dereference even an invalid pointer");
    unchanged_threads(fixture,before);
}
static void test_invalid_ids(AlertFixture *fixture) {
    const uint64_t bad_ids[]={0,999,UINT64_C(0x100000004)};
    for(unsigned n=0;n<sizeof(bad_ids)/sizeof(*bad_ids);n++) {
        reset_threads(fixture);park_alert(fixture,1);park_alert(fixture,2);
        uint64_t ids[3]={3,4,bad_ids[n]};list_at(fixture,ALERT_LIST,ids,3);
        JFThread before[4];memcpy(before,fixture->process.threads,sizeof(before));
        require(invoke(fixture,0x64,ALERT_LIST,3,0,0)==ALERT_BAD_CID,
            "invalid final full-width ID cannot wake earlier valid workers");
        unchanged_threads(fixture,before);
    }
    reset_threads(fixture);park_alert(fixture,1);fixture->process.threads[2].state=JF_EXITED;
    uint64_t ids[2]={3,4};list_at(fixture,ALERT_LIST,ids,2);
    JFThread before[4];memcpy(before,fixture->process.threads,sizeof(before));
    require(invoke(fixture,0x64,ALERT_LIST,2,0,0)==ALERT_BAD_CID,"exited workers invalidate the whole batch");
    unchanged_threads(fixture,before);
    reset_threads(fixture);park_alert(fixture,1);
    uint64_t handle=kernel_new_object(&fixture->process,JF_OBJECT_THREAD,2,0);
    require(handle!=0,"create a real independently owned thread handle");
    ids[0]=3;ids[1]=handle;list_at(fixture,ALERT_LIST,ids,2);
    memcpy(before,fixture->process.threads,sizeof(before));
    JFObject objects[JF_OBJECT_LIMIT];memcpy(objects,fixture->process.objects,sizeof(objects));
    require(invoke(fixture,0x64,ALERT_LIST,2,0,0)==ALERT_BAD_CID,"object handles never substitute for client thread IDs");
    unchanged_threads(fixture,before);
    require(!memcmp(objects,fixture->process.objects,sizeof(objects)),"invalid client ID does not consume thread-handle ownership");
}
static void test_real_wake_all(AlertFixture *fixture) {
    reset_threads(fixture);park_alert(fixture,1);park_alert(fixture,2);
    uint64_t ids[2]={3,4};list_at(fixture,ALERT_LIST,ids,2);
    unsigned char memory[2*PAGE];memcpy(memory,fixture->memory,sizeof(memory));
    require(invoke(fixture,0x64,ALERT_LIST,2,0,0)==0,"wake-all delivers both compiler-style parked workers");
    for(unsigned i=1;i<=2;i++) {
        JFThread *thread=&fixture->process.threads[i];
        require(thread->state==JF_RUNNABLE && !thread->alert_waiting && !thread->alert_pending,
            "a parked wait consumes its alert and becomes runnable");
        require(context_value(fixture,i,UC_X86_REG_RAX)==0x101,"both genuine saved contexts receive STATUS_ALERTED");
        require(context_value(fixture,i,UC_X86_REG_RBX)==ALERT_PRESERVED+i,"wake preserves each nonvolatile register");
    }
    require(context_value(fixture,0,UC_X86_REG_RAX)==ALERT_SENTINEL &&
            context_value(fixture,3,UC_X86_REG_RAX)==ALERT_SENTINEL+3,"caller and unlisted worker contexts remain isolated");
    require(!memcmp(memory,fixture->memory,sizeof(memory)),"wake-all never writes the read-only caller list or adjacent guest pages");
    reset_threads(fixture);park_alert(fixture,1);park_alert(fixture,2);
    list_at(fixture,ALERT_LIST+1,ids,2);
    require(invoke(fixture,0x64,ALERT_LIST+1,UINT64_C(0x100000002),0,0)==0,
        "unaligned readable ID snapshot and ULONG count widening preserve the real ABI");
}
static void test_retained_wakes(AlertFixture *fixture) {
    reset_threads(fixture);
    uint64_t ids[3]={3,3,3};list_at(fixture,ALERT_LIST,ids,3);
    require(invoke(fixture,0x64,ALERT_LIST,3,0,0)==0 && fixture->process.threads[1].alert_pending==1,
        "duplicates before parking coalesce into one retained alert");
    fixture->process.current_thread=1;
    require(invoke(fixture,0xff,0,0,0,0)==0x101 && !fixture->process.threads[1].alert_pending &&
            fixture->process.threads[1].state==JF_RUNNABLE,"wake before wait survives and is consumed exactly once");
    require(invoke(fixture,0xff,0,0,0,0)==0 && fixture->process.threads[1].state==JF_WAITING &&
            fixture->process.threads[1].alert_waiting,"a second wait really parks instead of inventing another retained wake");
    fixture->process.current_thread=0;
    require(invoke(fixture,0x64,ALERT_LIST,3,0,0)==0 && fixture->process.threads[1].state==JF_RUNNABLE &&
            fixture->process.threads[1].alert_pending==1,"duplicates after a parked delivery retain at most one subsequent wake");
    fixture->process.current_thread=1;
    require(invoke(fixture,0xff,0,0,0,0)==0x101 && !fixture->process.threads[1].alert_pending,
        "the additional duplicate delivery is consumed through the original wait syscall");
    reset_threads(fixture);park_alert(fixture,1);
    require(invoke(fixture,0x67,3,0,0,0)==0 && context_value(fixture,1,UC_X86_REG_RAX)==0x101,
        "single-alert syscall shares the same saved-context delivery behavior");
    require(invoke(fixture,0x67,999,0,0,0)==ALERT_BAD_CID,"single-alert invalid-ID policy stays consistent");
}
static void test_owned_object_wait(AlertFixture *fixture) {
    reset_threads(fixture);
    uint64_t handle=kernel_new_object(&fixture->process,JF_OBJECT_MANUAL_EVENT,0,1);
    require(handle!=0,"create an unsignaled ordinary kernel event");
    fixture->process.current_thread=1;
    require(kernel_wait(fixture->uc,&fixture->process,&handle,1,0,0,0)==0 &&
            fixture->process.threads[1].state==JF_WAITING,"park on a genuine independently owned event");
    fixture->process.current_thread=0;
    JFThread before=fixture->process.threads[1];JFObject objects[JF_OBJECT_LIMIT];
    memcpy(objects,fixture->process.objects,sizeof(objects));
    uint32_t handles_before=fixture->result.outstanding_kernel_handles;
    uint64_t ids[1]={3};list_at(fixture,ALERT_LIST,ids,1);
    require(invoke(fixture,0x64,ALERT_LIST,1,0,0)==0 && fixture->process.threads[1].alert_pending==1,
        "ordinary event waiter retains an alert independently of its object wait");
    JFThread expected=before;expected.alert_pending=1;
    require(!memcmp(&expected,&fixture->process.threads[1],sizeof(expected)) &&
            context_value(fixture,1,UC_X86_REG_RAX)==ALERT_SENTINEL+1,
        "bulk alert cannot complete a non-alertable event wait or overwrite its return context");
    require(!memcmp(objects,fixture->process.objects,sizeof(objects)) &&
            fixture->result.outstanding_kernel_handles==handles_before,"bulk alert preserves kernel-object ownership and signal state");
    require(invoke(fixture,0x0e,handle,0,0,0)==0 && fixture->process.threads[1].state==JF_RUNNABLE,
        "only genuine event signaling completes the ordinary wait");
    fixture->process.current_thread=1;
    require(invoke(fixture,0xff,0,0,0,0)==0x101,"retained alert still exists after unrelated event completion");
}
static void test_maximum_batch(AlertFixture *fixture) {
    reset_threads(fixture);park_alert(fixture,1);park_alert(fixture,2);
    uint64_t ids[256];for(unsigned i=0;i<256;i++)ids[i]=3+(i&1);
    list_at(fixture,ALERT_LIST,ids,256);
    require(invoke(fixture,0x64,ALERT_LIST,256,0,0)==0 &&
            fixture->process.threads[1].state==JF_RUNNABLE && fixture->process.threads[2].state==JF_RUNNABLE,
        "original Wine's full 256-ID batch completes without truncation");
    reset_threads(fixture);park_alert(fixture,1);park_alert(fixture,2);ids[255]=999;
    list_at(fixture,ALERT_LIST,ids,256);JFThread before[4];memcpy(before,fixture->process.threads,sizeof(before));
    require(invoke(fixture,0x64,ALERT_LIST,256,0,0)==ALERT_BAD_CID,"invalid last ID in a full batch cancels every earlier alert");
    unchanged_threads(fixture,before);
}
int main(void) {
    AlertFixture fixture;initialize(&fixture);
    test_invalid_lists(&fixture);test_invalid_ids(&fixture);test_real_wake_all(&fixture);
    test_retained_wakes(&fixture);test_owned_object_wait(&fixture);test_maximum_batch(&fixture);
    finish(&fixture);
    printf("{\"passed\":true,\"testCases\":%u,\"productionNtAlertMultipleKernel\":true,\"gtaVTested\":false}\n",alert_checks);
    return 0;
}
