#include "PreparedPE.h"
#include "PreparedTargetMembership.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

/* Owned fixture metadata. The unsorted variant must remain supported. */
#define BASE UINT64_C(0x140000000)
const uint8_t jn_prepared_original[]={42};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
const uint8_t jn_prepared_image[8192]={[4096]=0x90};
const uint64_t jn_prepared_base=BASE,jn_prepared_entry=BASE+4096;
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,3},{4096,4096,5}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[1]={{0}};
const size_t jn_prepared_import_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const char jn_prepared_input_sha256[]="owned-target-membership";
#ifdef JN_UNSORTED_TARGETS
const uint64_t jn_prepared_return_sites[]={BASE+4128,BASE+4104,BASE+4112,BASE+4104};
const uint64_t jn_prepared_code_targets[]={BASE+4128,BASE+4096,BASE+4112,BASE+4104};
#else
const uint64_t jn_prepared_return_sites[]={BASE+4104,BASE+4104,BASE+4112,BASE+4128};
const uint64_t jn_prepared_code_targets[]={BASE+4096,BASE+4104,BASE+4112,BASE+4128};
#endif
const uint64_t jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=4,jn_prepared_code_target_count=4,jn_prepared_tls_callback_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;

/* Include the actual core, so tests exercise admission flags and the real
 * stack/indirect-control checks; no substitute production helper is linked. */
#include "PreparedPE.c"

static unsigned scenario;
static unsigned control_cases;
int jn_prepared_execute(JNPreparedCPU *cpu) {
    uint64_t start=cpu->reg[4],ip=cpu->ip;
    if(scenario<4) {
        uint64_t target=jn_prepared_return_sites[scenario];
        assert(jn_prepared_stack_push(cpu,target));
        assert(jn_prepared_stack_return(cpu));
        assert(cpu->ip==target && cpu->reg[4]==start);
    } else if(scenario==4) {
        assert(jn_prepared_stack_push(cpu,BASE+4105));
        assert(!jn_prepared_stack_return(cpu));
        assert(cpu->reg[4]==start-8 && cpu->ip==ip);return 0;
    } else if(scenario<9) {
        uint64_t target=jn_prepared_code_targets[scenario-5];
        assert(jn_prepared_indirect_jump(cpu,target) && cpu->ip==target);
    } else if(scenario==9) {
        assert(!jn_prepared_indirect_jump(cpu,BASE+4105));
        assert(cpu->reg[4]==start && cpu->ip==ip);return 0;
    } else if(scenario==10) {
        uint32_t old=0;assert(!jn_prepared_protect_memory(cpu,BASE+4096,1,2,&old));
        assert(jn_prepared_indirect_jump(cpu,BASE+4096));
        assert(!jn_prepared_instruction_guard(cpu,cpu->ip,1));return 0;
    } else {
        assert(scenario==11);uint32_t old=0;
        assert(!jn_prepared_protect_memory(cpu,BASE+4096,1,0x40,&old));
        uint8_t *p=jn_prepared_memory(cpu,BASE+4096,1,1);assert(p);*p=0xcc;
        assert(jn_prepared_indirect_jump(cpu,BASE+4096));
        assert(!jn_prepared_instruction_guard(cpu,cpu->ip,1));return 0;
    }
    control_cases++;jn_prepared_exit(cpu,0);return 1;
}

static int linear(const uint64_t *values,size_t count,uint64_t target) {
    for(size_t i=0;i<count;i++)if(values[i]==target)return 1;
    return 0;
}
static unsigned long oracle_cases;
static void compare(const uint64_t *values,size_t count,uint64_t target) {
    int sorted=jn_prepared_targets_sorted(values,count);
    assert(jn_prepared_targets_contain(values,count,target,sorted)==linear(values,count,target));
    oracle_cases++;
}
static void table_cases(void) {
    compare(NULL,0,0);compare(NULL,0,UINT64_MAX);
    uint64_t edge[]={0,0,1,UINT64_MAX-1,UINT64_MAX};
    for(size_t n=0;n<=5;n++)for(uint64_t i=0;i<12;i++) {
        compare(edge,n,i);compare(edge,n,UINT64_MAX-i);
    }
    uint64_t values[257];uint64_t state=UINT64_C(0x91f0caba34992317);
    for(size_t count=1;count<=257;count++) {
        for(size_t i=0;i<count;i++)values[i]=(uint64_t)i*11+3;
        for(size_t i=0;i<count;i++) {
            /* Once-sorted membership with duplicate and edge candidates. */
            assert(jn_prepared_targets_contain(values,count,values[i],1));
            assert(!jn_prepared_targets_contain(values,count,values[i]+1,1));
            oracle_cases+=2;
        }
        for(unsigned k=0;k<12;k++) {
            state^=state<<13;state^=state>>7;state^=state<<17;
            size_t a=(size_t)(state%count),b=(a+count/2)%count;
            uint64_t v=values[a];values[a]=values[b];values[b]=v;
            compare(values,count,state);compare(values,count,values[a]);
        }
    }
}

int main(void) {
    table_cases();
    for(scenario=0;scenario<12;scenario++) {
        int status=-1;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,1,NULL,&status);
        assert(s && status==0);
#ifdef JN_UNSORTED_TARGETS
        assert(!s->context.process->root_code_sorted && !s->context.process->root_returns_sorted);
#else
        assert(s->context.process->root_code_sorted && s->context.process->root_returns_sorted);
#endif
        JNPreparedResult result={0};status=jn_prepared_session_step(s,100,&result);
        if(scenario==4)assert(status==JN_PREPARED_ABI && result.stop_target==BASE+4105);
        else if(scenario==9)assert(status==JN_PREPARED_CONTROL && result.stop_target==BASE+4105);
        else if(scenario==10)assert(status==JN_PREPARED_ACCESS);
        else if(scenario==11)assert(status==JN_PREPARED_CODE_CHANGED);
        else assert(status==0 && result.exited && !result.exit_code);
        jn_prepared_session_destroy(s);
    }
    assert(control_cases==8);
    printf("{\"membershipOracleCases\":%lu,\"actualCoreCases\":12,\"invalidOrChangedTargetsRejected\":4,\"phoneUsed\":false}\n",oracle_cases);
    return 0;
}
