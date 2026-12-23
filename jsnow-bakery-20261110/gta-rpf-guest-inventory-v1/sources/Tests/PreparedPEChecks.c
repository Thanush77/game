#include "PreparedPE.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    JNPreparedSession *session;
    unsigned calls;
    int valid,cancel_in_call;
} BackendCheck;

static int accepts(void *context,uint64_t target) {
    (void)context;return target==UINT64_C(0x7fff00000004);
}
static int invoke(void *context,JNPreparedCPU *cpu,uint64_t target) {
    BackendCheck *check=context;
    check->valid &= accepts(context,target) && check->calls<2 &&
        (uint32_t)cpu->reg[1]==(check->calls ? 33U : 22U);
    check->calls++;
    if(check->session) {
        JNPreparedResult nested;
        check->valid &= jn_prepared_session_step(check->session,1,&nested)==JN_PREPARED_BUSY &&
            nested.status==JN_PREPARED_BUSY && !nested.native_instructions && !nested.api_calls;
        if(check->cancel_in_call)jn_prepared_session_cancel(check->session);
    }
    cpu->reg[0]=0;return check->valid;
}
static JNPreparedSession *create(const uint8_t *original,size_t bytes,BackendCheck *check) {
    JNPreparedBackend backend={check,NULL,accepts,invoke};
    int status=-1;
    JNPreparedSession *session=jn_prepared_session_create(original,bytes,&backend,&status);
    memset(&backend,0,sizeof(backend));
    check->valid &= session && status==JN_PREPARED_OK;
    check->session=session;return session;
}
static int matches(const JNPreparedResult *result,unsigned status,uint32_t exit_code,const char *output) {
    return result->status==status && result->exited==!status && result->exit_code==exit_code &&
        result->output_bytes==strlen(output) && !memcmp(result->output,output,result->output_bytes) &&
        result->native_instructions>0 && !result->interpreter_instructions;
}
static int sliced(const uint8_t *original,size_t bytes,unsigned quota,JNPreparedResult *result,uint64_t *slices) {
    BackendCheck check={NULL,0,1,0};
    JNPreparedSession *session=create(original,bytes,&check);
    if(!session)return 0;
    uint64_t previous=0;int status;
    do {
        status=jn_prepared_session_step(session,quota,result);(*slices)++;
        check.valid &= result->native_instructions>=previous &&
            result->native_instructions-previous<=quota && !result->interpreter_instructions;
        if(status==JN_PREPARED_BUDGET)check.valid &= result->native_instructions-previous==quota;
        previous=result->native_instructions;
    } while(status==JN_PREPARED_BUDGET && *slices<2000000);
    JNPreparedResult repeated;
    int repeat_status=jn_prepared_session_step(session,quota,&repeated);
    check.valid &= repeat_status==status && !memcmp(&repeated,result,sizeof(repeated));
    jn_prepared_session_destroy(session);return check.valid && status!=JN_PREPARED_BUDGET;
}
int main(int argc,char **argv) {
    if(argc!=4 && argc!=5 && argc!=6)return 2;
    FILE *input=fopen(argv[1],"rb");if(!input)return 3;
    uint8_t *original=malloc(jn_prepared_original_size);
    if(!original) { fclose(input);return 4; }
    size_t bytes=fread(original,1,jn_prepared_original_size,input);
    int extra=fgetc(input);fclose(input);
    if(bytes!=jn_prepared_original_size || extra!=EOF) { free(original);return 5; }
    uint32_t expected_exit=(uint32_t)strtoul(argv[2],NULL,10);
    unsigned expected_status=argc>=5 ? (unsigned)strtoul(argv[4],NULL,10) : 0;
    int long_session=argc==6 && !strcmp(argv[5],"long");
    const char *expected=argv[3];unsigned checks=0;int passed=1;
    JNPreparedResult reference={0};uint64_t total_slices=0;
    for(unsigned iteration=0;iteration<(long_session ? 1U : 8U);iteration++) {
        BackendCheck backend_check={NULL,0,1,0};
        JNPreparedBackend backend={&backend_check,NULL,accepts,invoke};
        JNPreparedResult result;
        int status=jn_prepared_run_with_backend(original,bytes,&result,&backend);
        if(long_session) {
            passed &= status==JN_PREPARED_BUDGET && result.status==JN_PREPARED_BUDGET &&
                !result.exited && result.native_instructions==100000 && !result.api_calls && !result.output_bytes;
        } else {
            passed &= status==(int)expected_status && matches(&result,expected_status,expected_exit,expected) && backend_check.valid;
            if(!iteration)reference=result;
            else passed &= !memcmp(&result,&reference,sizeof(result));
        }
        checks++;
    }
    const unsigned quotas[]={1,7,23,257,8192};
    for(unsigned index=long_session ? 3U : 0U;index<sizeof(quotas)/sizeof(quotas[0]);index++) {
        JNPreparedResult result;uint64_t slices=0;
        passed &= sliced(original,bytes,quotas[index],&result,&slices) &&
            matches(&result,expected_status,expected_exit,expected);
        if(long_session && index==3)reference=result;
        passed &= !memcmp(&result,&reference,sizeof(result));
        if(long_session)passed &= result.native_instructions>800000;
        total_slices+=slices;checks++;
    }
    BackendCheck first_check={NULL,0,1,0},second_check={NULL,0,1,0};
    JNPreparedSession *first=create(original,bytes,&first_check),*second=create(original,bytes,&second_check);
    JNPreparedResult first_result={0},second_result={0};int first_status=JN_PREPARED_BUDGET,second_status=JN_PREPARED_BUDGET;
    unsigned iterations=0;
    while(first && second && (first_status==JN_PREPARED_BUDGET || second_status==JN_PREPARED_BUDGET) && iterations++<500000) {
        if(first_status==JN_PREPARED_BUDGET)first_status=jn_prepared_session_step(first,long_session ? 257 : 2,&first_result);
        if(second_status==JN_PREPARED_BUDGET)second_status=jn_prepared_session_step(second,long_session ? 263 : 11,&second_result);
    }
    passed &= first_check.valid && second_check.valid && !memcmp(&first_result,&reference,sizeof(reference)) &&
        !memcmp(&second_result,&reference,sizeof(reference));checks++;
    jn_prepared_session_destroy(first);jn_prepared_session_destroy(second);

    BackendCheck cancelled_check={NULL,0,1,0};JNPreparedSession *cancelled=create(original,bytes,&cancelled_check);
    JNPreparedResult stopped={0},repeated={0},invalid={0};
    passed &= cancelled && jn_prepared_session_step(cancelled,0,&invalid)==JN_PREPARED_INPUT &&
        !invalid.native_instructions && jn_prepared_session_step(cancelled,JN_PREPARED_MAX_SLICE+1,&invalid)==JN_PREPARED_INPUT &&
        jn_prepared_session_step(cancelled,1,NULL)==JN_PREPARED_INPUT &&
        jn_prepared_session_step(cancelled,1,&stopped)==JN_PREPARED_BUDGET && stopped.native_instructions==1;checks++;
    jn_prepared_session_cancel(cancelled);
    passed &= jn_prepared_session_step(cancelled,100,&stopped)==JN_PREPARED_CANCELLED &&
        stopped.native_instructions==1 && !stopped.api_calls && !stopped.exited;checks++;
    passed &= jn_prepared_session_step(cancelled,100,&repeated)==JN_PREPARED_CANCELLED &&
        !memcmp(&repeated,&stopped,sizeof(stopped));checks++;
    jn_prepared_session_destroy(cancelled);
    cancelled=create(original,bytes,&cancelled_check);jn_prepared_session_cancel(cancelled);
    passed &= jn_prepared_session_step(cancelled,100,&stopped)==JN_PREPARED_CANCELLED &&
        !stopped.native_instructions && !stopped.api_calls;checks++;
    jn_prepared_session_destroy(cancelled);
    if(reference.api_calls==5) {
        BackendCheck in_call={NULL,0,1,1};cancelled=create(original,bytes,&in_call);
        passed &= jn_prepared_session_step(cancelled,100,&stopped)==JN_PREPARED_CANCELLED &&
            in_call.valid && in_call.calls==1 && stopped.api_calls==1 && stopped.native_instructions==3 && !stopped.exited;checks++;
        jn_prepared_session_destroy(cancelled);
    }
    original[bytes-1]^=1;
    JNPreparedResult changed;
    passed &= jn_prepared_run(original,bytes,&changed)==JN_PREPARED_INPUT &&
        !changed.native_instructions && !changed.api_calls && !changed.output_bytes;checks++;
    int creation_status=-1;
    passed &= !jn_prepared_session_create(original,bytes,NULL,&creation_status) && creation_status==JN_PREPARED_INPUT;checks++;
    original[bytes-1]^=1;
    passed &= jn_prepared_run(original,bytes-1,&changed)==JN_PREPARED_INPUT && !changed.native_instructions;checks++;
    passed &= jn_prepared_run(NULL,bytes,&changed)==JN_PREPARED_INPUT && !changed.native_instructions;checks++;
    passed &= jn_prepared_run(original,bytes,NULL)==JN_PREPARED_INPUT;checks++;
    passed &= jn_prepared_session_step(NULL,100,&changed)==JN_PREPARED_INPUT;checks++;
    jn_prepared_session_cancel(NULL);jn_prepared_session_destroy(NULL);free(original);
    printf("{\"passed\":%s,\"checks\":%u,\"nativeInstructions\":%llu,\"interpreterInstructions\":0,\"apiCalls\":%llu,\"expectedExit\":%u,\"expectedStatus\":%u,\"executionSlices\":%llu,\"resumptionChecked\":true,\"longSession\":%s}\n",
        passed?"true":"false",checks,(unsigned long long)reference.native_instructions,(unsigned long long)reference.api_calls,
        expected_exit,expected_status,(unsigned long long)total_slices,long_session?"true":"false");
    return passed?0:1;
}
