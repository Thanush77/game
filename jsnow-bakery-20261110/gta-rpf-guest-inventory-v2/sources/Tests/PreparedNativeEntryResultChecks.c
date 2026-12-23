/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "PreparedPE.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

/* Source-built core observations, not a Windows implementation/oracle or game.
 * Link this SAME fixture to a sealed old PreparedPE.o and a corrected object;
 * compare the JSON. Assertions check fixture setup only. No legacy result is
 * asserted to be correct, and a changed classification cannot be hidden by a
 * fixture expectation update. No downloaded/native guest code is executed. */
const uint8_t jn_prepared_original[1]={42};
const uint8_t jn_prepared_image[12288]={[4096]=0x90,[4112]=0x90,[4128]=0xc3};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=12288;
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,3},{4096,4096,5},{8192,4096,3}};
const size_t jn_prepared_section_count=3;
const JNPreparedImport jn_prepared_imports[]={{64,1000,"owned-fixture.dll","ObservedService"}};
const size_t jn_prepared_import_count=1;
const char jn_prepared_input_sha256[]="owned-native-entry-result-fixture";
const uint64_t jn_prepared_return_sites[]={UINT64_C(0x140001010)};
const size_t jn_prepared_return_site_count=1;
const uint64_t jn_prepared_code_targets[]={UINT64_C(0x140001000),UINT64_C(0x140001010),UINT64_C(0x140001020)};
const size_t jn_prepared_code_target_count=3;
const uint64_t jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_tls_callback_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;

#define NATIVE UINT64_C(0x76001000)
#define IMPORT_TOKEN (UINT64_C(0x7fff00000000)+1000)
#define NEXT UINT64_C(0x140001010)
#define CALLBACK UINT64_C(0x140001020)
#define IAT UINT64_C(0x140000040)
#define ACCESS_TARGET UINT64_C(0x123400000123)
#define OUTPUT UINT64_C(0x140002000)
#define INITIAL_ERROR UINT32_C(0x12345678)

enum Mode {
    SUCCESS, ACCESS_REASON, UNSUPPORTED_REASON, ACCESS_ZERO_TARGET,
    UNSUPPORTED_ZERO_TARGET, REASONLESS_FALSE, BUDGET_FALSE,
    CORRUPT_RETURN_SUCCESS, CORRUPT_RETURN_REJECT,
    COPIED_RETURN_CHANGED_RSP_SUCCESS, COPIED_RETURN_CHANGED_RSP_REJECT,
    UNREADABLE_RETURN_REJECT, UNKNOWN_TARGET, INTERIOR_TARGET,
    MODIFIED_IAT, MISALIGNED_CALLER, HANDLED_WITH_ERROR,
    BOOL_FALSE_HANDLED, QUEUED_SUCCESS, QUEUED_REJECT_ACCESS,
    QUEUED_HANDLED_WITH_ERROR, EXIT_ACTUAL, EXIT_ACTUAL_QUEUED,
    EXIT_DEFERRED, EXIT_DEFERRED_QUEUED, EXIT_CORRUPT_RETURN,
    MODE_COUNT
};
static const char *const mode_names[MODE_COUNT]={
    "success", "access-reason", "unsupported-reason", "access-zero-target",
    "unsupported-zero-target", "reasonless-false", "budget-false",
    "corrupt-return-success", "corrupt-return-reject",
    "copied-return-changed-rsp-success", "copied-return-changed-rsp-reject",
    "unreadable-return-reject", "unknown-target", "interior-target",
    "modified-iat", "misaligned-caller", "handled-with-error",
    "bool-false-handled", "queued-success", "queued-reject-access",
    "queued-handled-with-error", "exit-actual", "exit-actual-queued",
    "exit-deferred", "exit-deferred-queued", "exit-corrupt-return"
};
typedef struct {
    enum Mode mode;
    unsigned native_route,entered,dispatch_attempts,invocations,continuations;
    unsigned callbacks_queued,callback_activations,callback_bodies,exit_requested,exit_signal;
    int dispatch_result,handler_return;
    unsigned handler_stop_status;
    uint64_t handler_stop_target,initial_rsp,caller_rsp,entry_rsp,post_handler_rsp;
    uint64_t supplied_target,handler_return_token,teb_error_address;
    uint32_t flags_before,flags_after_handler;
    JNPreparedCPU *cpu;
} Fixture;
static Fixture *active;

static uint8_t *memory(JNPreparedCPU *cpu,uint64_t address,size_t bytes,int write) {
    uint8_t *value=jn_prepared_memory(cpu,address,bytes,write);
    assert(value);return value;
}
static uint64_t read64(JNPreparedCPU *cpu,uint64_t address) {
    uint64_t value=0;memcpy(&value,memory(cpu,address,8,0),8);return value;
}
static void write64(JNPreparedCPU *cpu,uint64_t address,uint64_t value) {
    memcpy(memory(cpu,address,8,1),&value,8);
}
static uint32_t last_error(const Fixture *fixture) {
    uint32_t value=0;memcpy(&value,memory(fixture->cpu,fixture->teb_error_address,4,0),4);return value;
}
static int accepts(void *opaque,uint64_t target) {
    assert(opaque==active);return target==NATIVE || target==IMPORT_TOKEN;
}
static int stop_handler(Fixture *fixture,JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    fixture->handler_stop_status=status;fixture->handler_stop_target=target;
    return jn_prepared_stop(cpu,status,target);
}
static void queue_callback(Fixture *fixture,JNPreparedCPU *cpu) {
    JNPreparedCallback call={CALLBACK,{0x11,0x22,0x33,0x44}};
    assert(jn_prepared_queue_callbacks(cpu,&call,1,0));fixture->callbacks_queued++;
}
static void request_exit(Fixture *fixture,JNPreparedCPU *cpu) {
    fixture->exit_requested++;jn_prepared_exit(cpu,77);
    fixture->exit_signal=(unsigned)!!jn_prepared_has_exited(cpu);
}
static int invoke(void *opaque,JNPreparedCPU *cpu,uint64_t target) {
    Fixture *fixture=opaque;assert(fixture==active && accepts(opaque,target));
    fixture->invocations++;fixture->entry_rsp=cpu->reg[4];
    fixture->handler_return_token=read64(cpu,cpu->reg[4]);
    assert(fixture->handler_return_token==NEXT);
    int handled=1;
    switch(fixture->mode) {
    case SUCCESS:
        cpu->reg[0]=UINT64_C(0x99887766);break;
    case BOOL_FALSE_HANDLED:
        /* An ordinary guest API BOOL FALSE remains a HANDLED call. It is not
         * the backend's false/unimplemented result. LastError is left intact. */
        cpu->reg[0]=0;handled=1;break;
    case ACCESS_REASON:
        handled=stop_handler(fixture,cpu,JN_PREPARED_ACCESS,ACCESS_TARGET);break;
    case UNSUPPORTED_REASON:
        handled=stop_handler(fixture,cpu,JN_PREPARED_UNSUPPORTED,target);break;
    case ACCESS_ZERO_TARGET:
        handled=stop_handler(fixture,cpu,JN_PREPARED_ACCESS,0);break;
    case UNSUPPORTED_ZERO_TARGET:
        handled=stop_handler(fixture,cpu,JN_PREPARED_UNSUPPORTED,0);break;
    case REASONLESS_FALSE:
        handled=0;break;
    case BUDGET_FALSE:
        handled=stop_handler(fixture,cpu,JN_PREPARED_BUDGET,ACCESS_TARGET);break;
    case CORRUPT_RETURN_SUCCESS:
    case CORRUPT_RETURN_REJECT:
        write64(cpu,cpu->reg[4],NEXT+8);
        if(fixture->mode==CORRUPT_RETURN_REJECT)
            handled=stop_handler(fixture,cpu,JN_PREPARED_ACCESS,ACCESS_TARGET);
        break;
    case COPIED_RETURN_CHANGED_RSP_SUCCESS:
    case COPIED_RETURN_CHANGED_RSP_REJECT:
        /* Keep a readable, equal return token at a different address. Equality
         * of token values alone must not silently validate a changed stack. */
        write64(cpu,cpu->reg[4]+16,NEXT);cpu->reg[4]+=16;
        if(fixture->mode==COPIED_RETURN_CHANGED_RSP_REJECT)
            handled=stop_handler(fixture,cpu,JN_PREPARED_ACCESS,ACCESS_TARGET);
        break;
    case UNREADABLE_RETURN_REJECT: {
        uint32_t old=0;assert(!jn_prepared_protect_memory(cpu,cpu->reg[4],8,1,&old));
        assert(old==4);
        handled=stop_handler(fixture,cpu,JN_PREPARED_UNSUPPORTED,ACCESS_TARGET);break;
    }
    case HANDLED_WITH_ERROR:
        (void)stop_handler(fixture,cpu,JN_PREPARED_ACCESS,ACCESS_TARGET);handled=1;break;
    case QUEUED_SUCCESS:
        queue_callback(fixture,cpu);cpu->reg[0]=UINT64_C(0x99887766);break;
    case QUEUED_REJECT_ACCESS:
        queue_callback(fixture,cpu);
        handled=stop_handler(fixture,cpu,JN_PREPARED_ACCESS,ACCESS_TARGET);break;
    case QUEUED_HANDLED_WITH_ERROR:
        queue_callback(fixture,cpu);
        (void)stop_handler(fixture,cpu,JN_PREPARED_ACCESS,ACCESS_TARGET);handled=1;break;
    case EXIT_ACTUAL:
    case EXIT_DEFERRED:
        request_exit(fixture,cpu);break;
    case EXIT_ACTUAL_QUEUED:
    case EXIT_DEFERRED_QUEUED:
        queue_callback(fixture,cpu);request_exit(fixture,cpu);break;
    case EXIT_CORRUPT_RETURN:
        request_exit(fixture,cpu);write64(cpu,cpu->reg[4],NEXT+8);break;
    case UNKNOWN_TARGET:
    case INTERIOR_TARGET:
    case MODIFIED_IAT:
    case MISALIGNED_CALLER:
    case MODE_COUNT:
        /* Target acceptance/ABI validation must stop before this backend. */
        assert(0);break;
    }
    fixture->handler_return=handled;fixture->post_handler_rsp=cpu->reg[4];
    fixture->flags_after_handler=cpu->flags;return handled;
}

int jn_prepared_execute(JNPreparedCPU *cpu) {
    Fixture *fixture=active;assert(fixture);fixture->cpu=cpu;
dispatch_again:
    /* Match the generated dispatch gate: real/deferred exit is checked before
     * entering a queued body or the caller's continuation. This does not hide
     * whether the core selected/pushed that callback before returning to us. */
    if(jn_prepared_has_exited(cpu))return 1;
    if(cpu->ip==CALLBACK) {
        assert(jn_prepared_budget(cpu,1));
        assert(jn_prepared_instruction_guard(cpu,CALLBACK,1));
        assert(cpu->reg[1]==0x11 && cpu->reg[2]==0x22 && cpu->reg[8]==0x33 && cpu->reg[9]==0x44);
        fixture->callback_bodies++;
        write64(cpu,OUTPUT+8,read64(cpu,OUTPUT+8)+1);
        cpu->reg[0]=42;
        if(!jn_prepared_stack_return(cpu) || !jn_prepared_account(cpu,1))return 0;
        goto dispatch_again;
    }
    if(cpu->ip==NEXT) {
        /* Preserve generated-caller behavior rather than repairing an error
         * status here: if dispatch wrongly says success, reveal continuation. */
        fixture->continuations++;write64(cpu,OUTPUT,UINT64_C(0xdeadbeefdeadbeef));
        jn_prepared_exit(cpu,0);return 1;
    }
    assert(cpu->ip==jn_prepared_entry);
    if(!fixture->entered) {
        assert(jn_prepared_instruction_guard(cpu,jn_prepared_entry,1));
        fixture->initial_rsp=cpu->reg[4];fixture->flags_before=cpu->flags;
        /* Model a Win64 caller's normal stack allocation before CALL. Do this
         * only once: a resumed callback-created BUDGET must expose its real
         * retained RSP rather than being repaired by this source fixture. */
        assert((cpu->reg[4]&15)==8);cpu->reg[4]-=40;
        fixture->caller_rsp=cpu->reg[4];assert(!(fixture->caller_rsp&15));
        fixture->teb_error_address=cpu->gs_base+0x68;
        uint32_t error=INITIAL_ERROR;memcpy(memory(cpu,fixture->teb_error_address,4,1),&error,4);
        write64(cpu,OUTPUT,UINT64_C(0xaabbccdd11223344));
        write64(cpu,OUTPUT+8,0);
        if(fixture->mode==MODIFIED_IAT)write64(cpu,IAT,IMPORT_TOKEN+1);
        if(fixture->mode==MISALIGNED_CALLER)cpu->reg[4]+=8;
        fixture->entered=1;
    }
    fixture->dispatch_attempts++;
    fixture->supplied_target=fixture->native_route ? NATIVE:IMPORT_TOKEN;
    if(fixture->mode==UNKNOWN_TARGET)fixture->supplied_target=NATIVE+0x1000;
    if(fixture->mode==INTERIOR_TARGET)fixture->supplied_target=NATIVE+1;
    /* Unknown/interior targets use indirect dispatch in both labeled routes;
     * there is no legitimate matching import cell for those forged pointers. */
    if(fixture->native_route || fixture->mode==UNKNOWN_TARGET || fixture->mode==INTERIOR_TARGET)
        fixture->dispatch_result=jn_prepared_indirect_call(cpu,fixture->supplied_target,NEXT);
    else fixture->dispatch_result=jn_prepared_import_call(cpu,IAT,NEXT);
    if(!fixture->dispatch_result)return 0;
    if(!jn_prepared_account(cpu,1))return 0;
    if(cpu->ip==CALLBACK)fixture->callback_activations++;
    goto dispatch_again;
}

static int resolve(void *opaque,const char *library,const char *name,uint64_t *target) {
    assert(opaque==active && !strcmp(library,"owned-fixture.dll") && !strcmp(name,"ObservedService"));
    *target=IMPORT_TOKEN;return JN_PREPARED_OK;
}

static void print_result(const JNPreparedResult *result,int status) {
    printf("{\"status\":%d,\"stopAddress\":\"0x%llx\",\"stopTarget\":\"0x%llx\","
        "\"apiCalls\":%llu,\"nativeInstructions\":%llu,\"interpretedInstructions\":%llu,"
        "\"exited\":%u,\"exitCode\":%u,\"resultLastError\":%u}",
        status,(unsigned long long)result->stop_address,(unsigned long long)result->stop_target,
        (unsigned long long)result->api_calls,(unsigned long long)result->native_instructions,
        (unsigned long long)result->interpreter_instructions,result->exited,result->exit_code,result->last_error);
}
int main(void) {
    unsigned records=0;
    printf("{\"scope\":\"Owned native/import dispatch observations; not a Windows oracle or game\",\"cases\":[");
    for(unsigned route=0;route<2;route++)for(unsigned mode=0;mode<MODE_COUNT;mode++) {
        /* MODIFIED_IAT is meaningful only through the import. Do not pretend
         * that a legal independently resolved export depends on that cell. */
        if(route && mode==MODIFIED_IAT)continue;
        Fixture fixture={0};fixture.mode=(enum Mode)mode;fixture.native_route=route;active=&fixture;
        JNPreparedBackend backend={&fixture,NULL,accepts,invoke};int created=-1;
        unsigned deferred=mode==EXIT_DEFERRED || mode==EXIT_DEFERRED_QUEUED;
        JNPreparedSession *session=deferred ?
            jn_prepared_session_create_for_images(jn_prepared_original,1,&backend,&created):
            jn_prepared_session_create(jn_prepared_original,1,&backend,&created);
        assert(session && created==JN_PREPARED_OK);
        /* Genuine opt-in loader lifecycle, with NO mapped DLLs or TLS callbacks.
         * Empty attach/detach phases are performed by the unmodified core. This
         * does not establish notification ordering for real auxiliary DLLs. */
        if(deferred) {
            assert(jn_prepared_images_link(session,resolve,&fixture)==JN_PREPARED_OK);
            assert(jn_prepared_images_initialize(session)==JN_PREPARED_OK);
        }
        JNPreparedResult first={0},second={0};JNPreparedGuestSnapshot first_snapshot={0},second_snapshot={0};
        int first_status=jn_prepared_session_step(session,64,&first);
        assert(jn_prepared_session_inspect(session,&first_snapshot));
        uint32_t first_error=last_error(&fixture);
        uint64_t first_output=read64(fixture.cpu,OUTPUT);
        unsigned first_calls=fixture.invocations,first_attempts=fixture.dispatch_attempts;
        unsigned first_continuations=fixture.continuations;
        unsigned first_callback_activations=fixture.callback_activations,first_callback_bodies=fixture.callback_bodies;
        /* A single bounded repeat observes terminal idempotence OR the unsafe
         * resumable status. Never loop a backend-created BUDGET until success. */
        int second_status=jn_prepared_session_step(session,64,&second);
        assert(jn_prepared_session_inspect(session,&second_snapshot));
        uint32_t second_error=last_error(&fixture);
        JNPreparedLoaderState loader={0};assert(jn_prepared_images_loader_state(session,&loader)==JN_PREPARED_OK);
        printf("%s{\"name\":\"%s\",\"route\":\"%s\",\"requestedTarget\":\"0x%llx\","
            "\"handlerInvocationsAtFirstStop\":%u,\"handlerInvocationsAfterRepeat\":%u,"
            "\"dispatchAttemptsAtFirstStop\":%u,\"dispatchAttemptsAfterRepeat\":%u,"
            "\"continuationsAtFirstStop\":%u,\"continuationsAfterRepeat\":%u,"
            "\"callbacksQueued\":%u,\"callbackActivationsAtFirstStop\":%u,\"callbackActivationsAfterRepeat\":%u,"
            "\"callbackBodiesAtFirstStop\":%u,\"callbackBodiesAfterRepeat\":%u,"
            "\"exitRequested\":%u,\"exitSignalObservedByHandler\":%u,"
            "\"emptyLinkedLoader\":%s,\"loaderEnabled\":%u,\"loaderInitialized\":%u,\"loaderFailed\":%u,"
            "\"handlerReturned\":%d,\"handlerStopStatus\":%u,\"handlerStopTarget\":\"0x%llx\","
            "\"expectedReturnToken\":\"0x%llx\",\"handlerObservedReturnToken\":\"0x%llx\","
            "\"initialRSP\":\"0x%llx\",\"callerRSP\":\"0x%llx\",\"handlerEntryRSP\":\"0x%llx\","
            "\"postHandlerRSP\":\"0x%llx\",\"firstRSP\":\"0x%llx\",\"repeatRSP\":\"0x%llx\","
            "\"firstIP\":\"0x%llx\",\"repeatIP\":\"0x%llx\","
            "\"firstRAX\":\"0x%llx\",\"repeatRAX\":\"0x%llx\","
            "\"flagsBefore\":%u,\"flagsAfterHandler\":%u,\"flagsAtFirstStop\":%u,"
            "\"lastErrorAtFirstStop\":%u,\"lastErrorAfterRepeat\":%u,\"lastErrorUnchanged\":%s,"
            "\"outputAtFirstStop\":\"0x%llx\",\"outputAfterRepeat\":\"0x%llx\",\"first\":",
            records ? ",":"",mode_names[mode],route ? "native-entry":"imported",
            (unsigned long long)fixture.supplied_target,first_calls,fixture.invocations,
            first_attempts,fixture.dispatch_attempts,first_continuations,fixture.continuations,
            fixture.callbacks_queued,first_callback_activations,fixture.callback_activations,
            first_callback_bodies,fixture.callback_bodies,fixture.exit_requested,fixture.exit_signal,
            deferred ? "true":"false",loader.enabled,loader.initialized,loader.failed,
            fixture.handler_return,fixture.handler_stop_status,(unsigned long long)fixture.handler_stop_target,
            (unsigned long long)NEXT,(unsigned long long)fixture.handler_return_token,
            (unsigned long long)fixture.initial_rsp,(unsigned long long)fixture.caller_rsp,
            (unsigned long long)fixture.entry_rsp,(unsigned long long)fixture.post_handler_rsp,
            (unsigned long long)first_snapshot.reg[4],(unsigned long long)second_snapshot.reg[4],
            (unsigned long long)first_snapshot.ip,(unsigned long long)second_snapshot.ip,
            (unsigned long long)first_snapshot.reg[0],(unsigned long long)second_snapshot.reg[0],
            fixture.flags_before,fixture.flags_after_handler,first_snapshot.flags,
            first_error,second_error,(first_error==INITIAL_ERROR && second_error==INITIAL_ERROR) ? "true":"false",
            (unsigned long long)first_output,(unsigned long long)read64(fixture.cpu,OUTPUT));
        print_result(&first,first_status);printf(",\"repeat\":");print_result(&second,second_status);
        printf(",\"repeatResultIdentical\":%s,\"budgetWasResumable\":%s}",
            !memcmp(&first,&second,sizeof(first)) ? "true":"false",
            first_status==JN_PREPARED_BUDGET ? "true":"false");
        jn_prepared_session_cancel(session);jn_prepared_session_destroy(session);active=NULL;records++;
    }
    printf("],\"count\":%u,\"legacyBehaviorAssertedCorrect\":false,"
        "\"nativeEntryUsesControlledToken\":true,\"actualGetProcAddressExecuted\":false,"
        "\"gameExecuted\":false,\"phoneUsed\":false}\n",records);
    return 0;
}
