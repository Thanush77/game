#include "PreparedStartupStages.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static JNPreparedCPU *active;
static int gated;
int jn_staged_fixture_budget(JNPreparedCPU *cpu,unsigned count) {
    active=cpu;return gated ? jn_startup_observed_budget(cpu,count):jn_prepared_budget(cpu,count);
}
typedef struct { JNPreparedResult result;JNPreparedGuestSnapshot guest;uint64_t digest; } State;
static uint64_t memory_digest(void) {
    uint64_t h=UINT64_C(1469598103934665603);
    const uint64_t addresses[]={JN_PREPARED_STACK_BASE,JN_PREPARED_THREAD_BASE};
    const size_t sizes[]={JN_PREPARED_STACK_BYTES,JN_PREPARED_THREAD_BYTES};
    for(unsigned i=0;i<2;i++) {
        const uint8_t *p=jn_prepared_memory(active,addresses[i],sizes[i],0);assert(p);
        if(i==1) {
            uint64_t pid=0,tid=0;memcpy(&pid,p+0x40,8);memcpy(&tid,p+0x48,8);
            assert(pid==jn_prepared_process_id(active) && tid==jn_prepared_thread_id(active));
        }
        /* Distinct sessions own distinct identities. Check both cells against
         * core identity queries, then canonicalize ONLY those sixteen bytes. */
        for(size_t n=0;n<sizes[i];n++)h=(h^((i==1 && n>=0x40 && n<0x50) ? 0:p[n]))*UINT64_C(1099511628211);
    }
    return h;
}
static State capture(JNPreparedSession *session,const JNPreparedResult *result) {
    State state={0};state.result=*result;assert(jn_prepared_session_inspect(session,&state.guest));
    JNPreparedCPU cpu=*active;state.digest=memory_digest();assert(!memcmp(&cpu,active,sizeof(cpu)));return state;
}
static void same(const State *a,const State *b) {
    assert(!memcmp(&a->result,&b->result,sizeof(a->result)));
    assert(!memcmp(&a->guest,&b->guest,sizeof(a->guest)));assert(a->digest==b->digest);
}
int main(void) {
    State reference[256];unsigned count=0;int status=0;
    JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);assert(session);
    gated=0;JNPreparedResult result={0};
    do {
        status=jn_prepared_session_step(session,1,&result);assert(count<256);
        reference[count++]=capture(session,&result);
    }while(status==JN_PREPARED_BUDGET);
    assert(status==0 && result.exited && result.exit_code==0 && count>12);
    uint64_t prefix=reference[1].guest.ip,anchor=reference[7].guest.ip;
    assert(prefix!=anchor && prefix && anchor);jn_prepared_session_destroy(session);
    unsigned checks=0;
    for(unsigned quota=1;quota<=7;quota+=6)for(unsigned mode=0;mode<4;mode++) {
        JNStartupStages stages={0};gated=1;
        uint64_t target=mode==2 ? UINT64_C(0x14000dead):anchor;
        unsigned followup=mode==1 ? 5:100;
        uint64_t ceiling=mode==3 ? 6:100;
        assert(jn_startup_stages_begin(&stages,prefix,target,ceiling,followup));
        session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);assert(session);
        uint64_t units=0;unsigned steps=0,trap_count=0;
        for(;;) {
            unsigned q=jn_startup_stages_quota(&stages,units,quota);if(!q)break;
            status=jn_prepared_session_step(session,q,&result);units=result.native_instructions;
            State observed=capture(session,&result);assert(++steps<512);
            if(jn_startup_observer_target_reached()) {
                assert(status==JN_PREPARED_BUDGET && units>0);State expected=reference[units-1];
                /* The trap is a host slice boundary, not an executed instruction. */
                same(&observed,&expected);assert(jn_startup_stages_trap(&stages,units,observed.guest.ip,status));
                State after=capture(session,&result);same(&observed,&after);trap_count++;
            } else {
                assert(units>0 && units<=count);same(&observed,&reference[units-1]);
            }
            if(status!=JN_PREPARED_BUDGET)break;
        }
        assert(stages.prefix_hit && stages.prefix_units==2);
        if(mode==2 || mode==3)assert(!stages.anchor_hit && trap_count==1);
        else assert(stages.anchor_hit && stages.anchor_units==8 && trap_count==2);
        if(mode==1)assert(result.native_instructions==13 && status==JN_PREPARED_BUDGET);
        else if(mode==3)assert(result.native_instructions==6 && status==JN_PREPARED_BUDGET);
        else {State terminal=capture(session,&result);same(&terminal,&reference[count-1]);}
        jn_prepared_session_destroy(session);checks++;
    }
    JNStartupStages s={0};jn_startup_observer_stop_at(0);
    assert(!jn_startup_stages_begin(NULL,prefix,anchor,100,1));
    assert(!jn_startup_stages_begin(&s,0,anchor,100,1));
    assert(!jn_startup_stages_begin(&s,prefix,prefix,100,1));
    assert(!jn_startup_stages_begin(&s,prefix,anchor,UINT64_MAX,1));
    assert(!jn_startup_stages_begin(&s,prefix,anchor,100,0));
    assert(!jn_startup_stages_begin(&s,prefix,anchor,100,1000001));
    assert(jn_startup_stages_begin(&s,prefix,anchor,100,1));
    assert(!jn_startup_stages_trap(&s,2,prefix,JN_PREPARED_BUDGET));
    assert(!jn_startup_stages_quota(&s,100,1) && !jn_startup_stages_quota(&s,0,0));
    printf("{\"ownedPreparedPECases\":%u,\"finalResultsAndGuestMemoryMatchWithVerifiedIdentityCellsConditioned\":true,\"allObservedSliceStatesMatch\":true,\"prefixAndAnchorStopsBeforeExecution\":true,\"exactFollowupAndGlobalBounds\":true,\"unreachedAnchorCannotClaimReached\":true,\"invalidPoliciesRejected\":true,\"gameExecuted\":false}\n",checks);
    return 0;
}
