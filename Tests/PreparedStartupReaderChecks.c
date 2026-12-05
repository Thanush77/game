/* Test-only access to session state permits isolated original-function fixtures.
 * This is not a runtime setter/API, original-file change or gameplay shortcut. */
#include "PreparedPE.c"
#include <assert.h>
#include <stdio.h>
#include "reader-cases.h"
typedef struct { uint8_t data[4096],state[4096],readonly[4096]; } Fixture;
static uint8_t *fixture_memory(void *context,uint64_t address,size_t bytes,int write) {
    Fixture *fixture=context;
    const uint64_t starts[]={UINT64_C(0x50000000),UINT64_C(0x60000000),UINT64_C(0x61000000)};
    uint8_t *areas[]={fixture->data,fixture->state,fixture->readonly};
    for(unsigned index=0;index<3;index++)
        if(region(address,bytes,starts[index],4096))return write && index==2 ? NULL:areas[index]+(address-starts[index]);
    return NULL;
}
static void put64(uint8_t *p,uint64_t value) { memcpy(p,&value,8); }
int main(void) {
    unsigned requests=0,rejections=0;
    for(unsigned index=0;index<CASE_COUNT;index++) {
        const ReaderCase *test=cases+index;Fixture fixture={0};
        memcpy(fixture.data,test->data,4096);memcpy(fixture.state+256,test->table,test->table_bytes);
        put64(fixture.state+8,UINT64_C(0x60000100)+test->first_header);
        uint32_t pair[2]={32,test->first_length};memcpy(fixture.state+16,pair,8);
        JNPreparedBackend backend={&fixture,fixture_memory,NULL,NULL};int status=0;
        JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
        assert(session && !status);
        for(unsigned request=0;request<test->requests;request++) {
            const Expected *expected=test->expected+request;JNPreparedCPU *cpu=&session->cpu;
            uint64_t rsp=STACK_BASE+0xff08,output=test->readonly_output ? UINT64_C(0x61000000):UINT64_C(0x60000040);
            memset(test->readonly_output ? fixture.readonly:fixture.state+64,0xa5,4);
            cpu->ip=UINT64_C(0x143a8cc9b);cpu->reg[4]=rsp;cpu->reg[5]=0;
            cpu->reg[1]=test->bad_source ? UINT64_C(0x51000000):UINT64_C(0x50000000);
            cpu->reg[2]=UINT64_C(0x60000008);cpu->reg[8]=UINT64_C(0x60000010);cpu->reg[9]=output;cpu->flags=0x202;
            /* A real prepared return site is accepted by the unchanged runtime.
             * Stop at that boundary, before executing the original caller. */
            put64(session->context.stack+(rsp-STACK_BASE),UINT64_C(0x14388005f));
            put64(session->context.stack+(rsp-STACK_BASE)+40,test->request_bytes);
            put64(session->context.stack+(rsp-STACK_BASE)+48,UINT64_C(0x60000020));
            put64(session->context.stack+(rsp-STACK_BASE)+56,test->seventh_argument);
            unsigned count=0;JNPreparedResult result={0};
            do {
                status=jn_prepared_session_step(session,1,&result);count++;
                assert(!result.api_calls && !result.interpreter_instructions && !result.exited);
                if(status!=JN_PREPARED_BUDGET)break;
                assert(count<20000);
            } while(cpu->ip!=UINT64_C(0x14388005f));
            if(expected->returned)assert(status==JN_PREPARED_BUDGET && cpu->ip==UINT64_C(0x14388005f));
            else { assert(status==JN_PREPARED_ACCESS);rejections++; }
            const uint8_t *value=test->readonly_output ? fixture.readonly:fixture.state+64;
            assert(!memcmp(value,expected->output,4));
            assert(!memcmp(fixture.state+16,expected->pair,8));
            assert(!memcmp(fixture.state+32,&expected->consumed,4));
            assert(!memcmp(fixture.state+8,&expected->cursor,8));
            requests++;
        }
        jn_prepared_session_destroy(session);
    }
    printf("{\"cases\":%u,\"requests\":%u,\"accessFailuresPreserved\":%u,\"originalNativeReaderMatchesReference\":true,\"tailZeroFill\":true,\"sentinelAndCrossing\":true,\"oneInstructionResumption\":true}\n",CASE_COUNT,requests,rejections);
    return 0;
}
