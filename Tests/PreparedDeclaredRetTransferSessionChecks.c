/* Actual frozen PreparedPE core and normally generated owned code. The only
 * generated-code difference is the versioned source-local RET fragment. */
#include "../jsnow/Windows/PreparedPE.c"
#include "DeclaredRetAddresses.inc"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#ifndef DECLARED_EXPECT_EXTENSION
#error "Select ordinary or declared-edge generated output explicitly"
#endif

typedef struct { uint64_t old_top,flags,rsp_before,landing,rbp_after,rsp_after,slot_after,flags_after; } Intel;
#if defined(__x86_64__)
void jn_declared_ret_intel(Intel *);
#endif
static unsigned cases,intel_cases;
static unsigned backend_reads;
static uint64_t backend_return;
static uint8_t *backend_memory(void *owner,uint64_t address,size_t bytes,int write) {
    assert(owner==&backend_reads && address==UINT64_C(0x660000000000) && bytes==8 && !write);
    backend_reads++;return (uint8_t *)&backend_return;
}
#if defined(__x86_64__)
static uint64_t next_word(uint64_t *seed) { *seed^=*seed<<13;*seed^=*seed>>7;*seed^=*seed<<17;return *seed; }
#endif
static JNPreparedSession *setup(uint64_t top,uint64_t destination) {
    int status=0;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(s && !status);
    for(unsigned r=0;r<16;r++) { s->cpu.reg[r]=UINT64_C(0x112233440000)+r;memset(s->cpu.xmm[r],(int)(r+0x21),16); }
    s->cpu.ip=DECLARED_STUB;s->cpu.reg[4]=STACK_BASE+0xff60;s->cpu.reg[5]=destination;
    s->cpu.mxcsr=0xffe1;s->cpu.x87_control=0x37f;s->cpu.flags=0xad7;s->cpu.completed=0x91;
    memcpy(s->context.stack+0xff60,&top,8);return s;
}
static void same_stack(const JNPreparedSession *s,const uint8_t before[STACK_SIZE],uint64_t rsp,uint64_t value,int exchanged) {
    uint8_t expected[STACK_SIZE];memcpy(expected,before,sizeof(expected));
    if(exchanged)memcpy(expected+(size_t)(rsp-STACK_BASE),&value,8);
    assert(!memcmp(s->context.stack,expected,sizeof(expected)));
}
static void step_case(JNPreparedSession *s,unsigned quota,unsigned status,unsigned units,
                      int exchanged,int popped,uint64_t ip) {
    JNPreparedCPU expected=s->cpu;uint64_t rsp=expected.reg[4],target=expected.reg[5],top=0;
    uint8_t before[STACK_SIZE];memcpy(before,s->context.stack,sizeof(before));
    if(exchanged) { memcpy(&top,before+(size_t)(rsp-STACK_BASE),8);expected.reg[5]=top; }
    if(popped)expected.reg[4]+=8;
    expected.ip=ip;JNPreparedResult result={0};
    assert(jn_prepared_session_step(s,quota,&result)==(int)status);
    assert(result.status==status && result.native_instructions==units && !result.api_calls && !result.interpreter_instructions);
    assert(s->context.remaining==quota-units && !result.exited && !result.worker_returned && !result.callback_returned);
    if(status==JN_PREPARED_ABI) {
        uint64_t expected_target=target;
        if(!exchanged)memcpy(&expected_target,before+(size_t)(rsp-STACK_BASE),8);
        assert(result.stop_target==expected_target);
    }
    if(status==JN_PREPARED_CODE_CHANGED || (status==JN_PREPARED_ACCESS && (ip==DECLARED_TARGET || ip==DECLARED_STUB))) {
        /* Source NX and target guard failures carry the checked code address.
         * Operand ACCESS failures preserve the core's zero/default stop_target. */
        if(result.stop_target)assert(result.stop_target==ip);
    }
    assert(!memcmp(&s->cpu,&expected,sizeof(expected)));
    same_stack(s,before,rsp,target,exchanged);
    if(status!=JN_PREPARED_BUDGET) {
        JNPreparedResult terminal=result;JNPreparedCPU terminal_cpu=s->cpu;
        assert(jn_prepared_session_step(s,quota,&result)==(int)status);
        assert(!memcmp(&result,&terminal,sizeof(result)) && !memcmp(&s->cpu,&terminal_cpu,sizeof(terminal_cpu)));
        same_stack(s,before,rsp,target,exchanged);
    }
    cases++;jn_prepared_session_destroy(s);
}
static void intel_oracle(void) {
#if defined(__x86_64__)
    uint64_t seed=UINT64_C(0x12d5a37bd01c981f);
    for(unsigned n=0;n<4096;n++) {
        Intel x={0};x.old_top=n==0 ? 0:n==1 ? UINT64_MAX:next_word(&seed);x.flags=next_word(&seed)&0x8d5;
        jn_declared_ret_intel(&x);
        assert(x.rbp_after==x.old_top && x.rsp_after==x.rsp_before+8 && x.slot_after==x.landing);
        assert((x.flags_after&0x8d5)==x.flags);intel_cases++;
    }
#endif
}
static void gates(void) {
    uint8_t gate_stack[STACK_SIZE];
    /* Ordinary CALL continuation, even at the extended source. */
    JNPreparedSession *s=setup(DECLARED_ORDINARY_RETURN,0);s->cpu.ip=DECLARED_RET;
    step_case(s,1,JN_PREPARED_BUDGET,1,0,1,DECLARED_ORDINARY_RETURN);
    /* Outside-primary-stack ordinary returns must cause ONE backend read,
     * exactly like the original helper, not a speculative extra read. */
    s=setup(0,0);s->cpu.ip=DECLARED_RET;s->cpu.reg[4]=UINT64_C(0x660000000000);
    s->backend=(JNPreparedBackend){&backend_reads,backend_memory,NULL,NULL};s->context.backend=&s->backend;
    backend_return=DECLARED_ORDINARY_RETURN;backend_reads=0;JNPreparedCPU external=s->cpu;
    external.reg[4]+=8;external.ip=DECLARED_ORDINARY_RETURN;JNPreparedResult external_result={0};
    memcpy(gate_stack,s->context.stack,sizeof(gate_stack));
    assert(jn_prepared_session_step(s,1,&external_result)==JN_PREPARED_BUDGET);
    assert(backend_reads==1 && external_result.native_instructions==1 && !memcmp(&s->cpu,&external,sizeof(external)));
    assert(!memcmp(gate_stack,s->context.stack,sizeof(gate_stack)));
    cases++;jn_prepared_session_destroy(s);
    /* Primary entry/process gate: exactly the existing stack/helper contract. */
    s=setup(0,0);s->cpu.ip=DECLARED_RET;s->cpu.reg[4]=STACK_BASE+STACK_SIZE-ENTRY_HOME_BYTES-8;
    uint64_t process_gate=PROCESS_GATE;memcpy(s->context.stack+STACK_SIZE-ENTRY_HOME_BYTES-8,&process_gate,8);
    JNPreparedCPU expected=s->cpu;expected.reg[4]+=8;expected.ip=PROCESS_GATE;JNPreparedResult result={0};
    memcpy(gate_stack,s->context.stack,sizeof(gate_stack));
    assert(jn_prepared_session_step(s,1,&result)==JN_PREPARED_OK && result.exited && result.native_instructions==1);
    assert(!memcmp(&s->cpu,&expected,sizeof(expected)) && !memcmp(gate_stack,s->context.stack,sizeof(gate_stack)));
    cases++;jn_prepared_session_destroy(s);
    /* Real queued callback gate restores its saved guest state. */
    s=setup(0,0);s->cpu.ip=DECLARED_TARGET;s->cpu.reg[4]=STACK_BASE+0xff60;expected=s->cpu;
    JNPreparedCallback callback={DECLARED_RET,{1,2,3,4}};
    assert(jn_prepared_queue_callbacks(&s->cpu,&callback,1,0) && start_queued_callbacks(&s->cpu));
    memcpy(gate_stack,s->context.stack,sizeof(gate_stack));
    assert(jn_prepared_session_step(s,1,&result)==JN_PREPARED_BUDGET && result.native_instructions==1);
    assert(!s->context.callback_depth && !memcmp(&s->cpu,&expected,sizeof(expected)));
    assert(!memcmp(gate_stack,s->context.stack,sizeof(gate_stack)));
    cases++;jn_prepared_session_destroy(s);
    /* Direct generated execution isolates the core loader-return gate without
     * inventing a loader program, event queue or DLL initialization result. */
    s=setup(LOADER_GATE,0);s->cpu.ip=DECLARED_RET;expected=s->cpu;
    expected.ip=DECLARED_TARGET;expected.reg[0]=0x123456;
    s->context.loader.saved=expected;s->context.loader.active=1;s->context.loader.stack=s->cpu.reg[4];
    s->cpu.reg[0]=0x987654;s->context.remaining=1;
    memcpy(gate_stack,s->context.stack,sizeof(gate_stack));
    assert(jn_prepared_execute(&s->cpu)==1 && s->context.loader.returned && !s->context.loader.active);
    assert(s->context.loader.value==0x987654 && !s->result.status && s->result.native_instructions==1);
    assert(!memcmp(&s->cpu,&expected,sizeof(expected)) && !memcmp(gate_stack,s->context.stack,sizeof(gate_stack)));
    s->context.loader.returned=0;cases++;jn_prepared_session_destroy(s);
    /* Existing worker callback and worker-entry gates are checked directly in
     * owned core state; they are not worker scheduling/lifecycle qualification. */
    for(unsigned which=0;which<2;which++) {
        s=setup(0,0);s->cpu.ip=DECLARED_RET;s->context.worker=1;
        s->cpu.reg[4]=STACK_BASE+STACK_SIZE-ENTRY_HOME_BYTES-8;
        uint64_t gate=which ? PROCESS_GATE:SIMPLE_GATE;
        memcpy(s->context.stack+STACK_SIZE-ENTRY_HOME_BYTES-8,&gate,8);
        if(!which) { s->context.simple_instance=1;s->context.simple_entered=1; }
        expected=s->cpu;expected.reg[4]+=8;expected.ip=gate;s->context.remaining=1;
        memcpy(gate_stack,s->context.stack,sizeof(gate_stack));
        assert(jn_prepared_execute(&s->cpu)==1 && s->result.native_instructions==1 && !s->result.status);
        assert(which ? s->result.worker_returned:s->result.callback_returned);
        assert(!memcmp(&s->cpu,&expected,sizeof(expected)) && !memcmp(gate_stack,s->context.stack,sizeof(gate_stack)));
        s->context.worker=0;s->context.simple_instance=0;cases++;jn_prepared_session_destroy(s);
    }
}
int main(void) {
    intel_oracle();uint32_t old=0;
    for(unsigned n=0;n<32;n++) {
        uint64_t value=n ? UINT64_C(0x893a55cc00000000)+n:0;
        JNPreparedSession *s=setup(value,DECLARED_TARGET);
#if DECLARED_EXPECT_EXTENSION
        step_case(s,2,JN_PREPARED_BUDGET,2,1,1,DECLARED_TARGET);
#else
        step_case(s,2,JN_PREPARED_ABI,1,1,0,DECLARED_RET);
#endif
    }
    /* Wrong destination retains XCHG effects on the later RET rejection. */
    step_case(setup(0,DECLARED_TARGET+1),2,JN_PREPARED_ABI,1,1,0,DECLARED_RET);
    /* The same destination at another RET receives no extra permission. */
    JNPreparedSession *s=setup(DECLARED_TARGET,0);s->cpu.ip=DECLARED_OTHER;
    step_case(s,1,JN_PREPARED_ABI,0,0,0,DECLARED_OTHER);
    /* Source NX/stale, including a RET changed only after successful XCHG. */
    s=setup(0,DECLARED_TARGET);assert(!jn_prepared_protect_memory(&s->cpu,DECLARED_STUB,5,2,&old));
    step_case(s,2,JN_PREPARED_ACCESS,0,0,0,DECLARED_STUB);
    s=setup(0,DECLARED_TARGET);assert(!jn_prepared_protect_memory(&s->cpu,DECLARED_STUB,5,0x40,&old));
    uint8_t *code=jn_prepared_memory(&s->cpu,DECLARED_STUB,1,1);assert(code);*code^=1;
    step_case(s,2,JN_PREPARED_CODE_CHANGED,0,0,0,DECLARED_STUB);
    s=setup(0,DECLARED_TARGET);assert(!jn_prepared_protect_memory(&s->cpu,DECLARED_STUB,5,0x40,&old));
    code=jn_prepared_memory(&s->cpu,DECLARED_RET,1,1);assert(code);*code^=1;
    step_case(s,2,JN_PREPARED_CODE_CHANGED,1,1,0,DECLARED_RET);
    for(unsigned which=0;which<2;which++) {
        s=setup(0,DECLARED_TARGET);
        assert(!jn_prepared_protect_memory(&s->cpu,DECLARED_TARGET,1,which ? 0x40:2,&old));
        if(which) { code=jn_prepared_memory(&s->cpu,DECLARED_TARGET,1,1);assert(code);*code^=1; }
#if DECLARED_EXPECT_EXTENSION
        step_case(s,3,which ? JN_PREPARED_CODE_CHANGED:JN_PREPARED_ACCESS,2,1,1,DECLARED_TARGET);
#else
        step_case(s,3,JN_PREPARED_ABI,1,1,0,DECLARED_RET);
#endif
    }
    for(unsigned protection=1;protection<=2;protection++) {
        s=setup(0,DECLARED_TARGET);assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.reg[4],8,protection,&old));
        step_case(s,2,JN_PREPARED_ACCESS,0,0,0,DECLARED_STUB);
    }
    s=setup(0,DECLARED_TARGET);s->cpu.reg[4]=STACK_BASE+STACK_SIZE-4;
    step_case(s,2,JN_PREPARED_ACCESS,0,0,0,DECLARED_STUB);
    s=setup(0,DECLARED_TARGET);s->cpu.reg[4]=UINT64_MAX-3;
    step_case(s,2,JN_PREPARED_ACCESS,0,0,0,DECLARED_STUB);
    /* RET-only unreadable stack delegates to the ordinary ACCESS policy. */
    s=setup(DECLARED_TARGET,0);s->cpu.ip=DECLARED_RET;
    assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.reg[4],8,1,&old));
    step_case(s,1,JN_PREPARED_ACCESS,0,0,0,DECLARED_RET);
    s=setup(0,DECLARED_TARGET);jn_prepared_session_cancel(s);
    step_case(s,2,JN_PREPARED_CANCELLED,0,0,0,DECLARED_STUB);
    s=setup(0,DECLARED_TARGET);JNPreparedCPU before=s->cpu;s->context.remaining=0;
    assert(!jn_prepared_execute(&s->cpu) && s->result.status==JN_PREPARED_BUDGET && !s->result.native_instructions);
    assert(!memcmp(&s->cpu,&before,sizeof(before)));cases++;jn_prepared_session_destroy(s);
    /* One-instruction slice is a real pause AFTER XCHG, before RET. */
    s=setup(0,DECLARED_TARGET);step_case(s,1,JN_PREPARED_BUDGET,1,1,0,DECLARED_RET);
    gates();
    printf("{\"coreCases\":%u,\"intelCases\":%u,\"declaredExtension\":%s,\"fullCPUAndStackCompared\":true,"
           "\"oldABIRejectionAfterXchgQualified\":%s,\"targetGuardAfterRetCommit\":true,"
           "\"ordinaryReturnsAndCoreGateDelegation\":true,\"gameplay\":false}\n",cases,intel_cases,
           DECLARED_EXPECT_EXTENSION ? "true":"false",DECLARED_EXPECT_EXTENSION ? "false":"true");
}
