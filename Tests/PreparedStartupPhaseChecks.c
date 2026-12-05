/* Isolated, owned-input fixtures only. No original startup checkpoint or result
 * is restored. Private session access stays in this test translation unit. */
#include "PreparedPE.c"
#include <assert.h>
#include <stdio.h>

enum { AREAS=3, AREA_BYTES=4096 };
static const uint64_t addresses[AREAS]={UINT64_C(0x50000000),UINT64_C(0x60000000),UINT64_C(0x62000000)};
typedef struct { uint8_t pages[AREAS][AREA_BYTES];uint32_t modes[AREAS]; } Fixture;
static uint8_t *fixture_memory(void *context,uint64_t address,size_t bytes,int write) {
    Fixture *fixture=context;
    for(unsigned i=0;i<AREAS;i++)
        if(region(address,bytes,addresses[i],AREA_BYTES))
            return fixture->modes[i]==1 || (write && fixture->modes[i]!=4) ? NULL:fixture->pages[i]+(address-addresses[i]);
    return NULL;
}
/* Cached generated units call this diagnostic forwarding symbol. There is no
 * observation target or arithmetic replacement; the actual budget is retained. */
int jn_startup_observed_budget(JNPreparedCPU *cpu,unsigned count) { return jn_prepared_budget(cpu,count); }
static void take(FILE *file,void *data,size_t bytes) { assert(fread(data,1,bytes,file)==bytes); }
static uint32_t u32(FILE *file) { uint32_t value;take(file,&value,4);return value; }
static uint64_t u64(FILE *file) { uint64_t value;take(file,&value,8);return value; }
static void protect(JNPreparedCPU *cpu,uint64_t address,uint32_t mode) {
    uint32_t old;assert(!jn_prepared_protect_memory(cpu,address,1,mode,&old));
}
int main(int argc,char **argv) {
    assert(argc==2);FILE *file=fopen(argv[1],"rb");assert(file);
    char magic[8];take(file,magic,8);assert(!memcmp(magic,"JNPHASE1",8));
    unsigned count=u32(file),rejected=0,calls=0;
    assert(count && count<100);
    for(unsigned test=0;test<count;test++) {
        unsigned kind=u32(file),repetitions=u32(file);
        uint32_t key_mode=u32(file),state_mode=u32(file),stack_mode=u32(file);
        Fixture fixture={0};take(file,fixture.modes,sizeof(fixture.modes));
        uint8_t key[16],seed[8];take(file,key,16);take(file,seed,8);
        uint64_t entry=u64(file),return_site=u64(file),registers[16],arguments[7];
        take(file,registers,sizeof(registers));take(file,arguments,sizeof(arguments));
        take(file,fixture.pages,sizeof(fixture.pages));
        unsigned wanted=u32(file);uint64_t wanted_ip=u64(file),instructions=u64(file),expected_regs[16];
        take(file,expected_regs,sizeof(expected_regs));uint32_t flags=u32(file);
        uint8_t expected_seed[8],expected_pages[AREAS][AREA_BYTES];
        take(file,expected_seed,8);take(file,expected_pages,sizeof(expected_pages));
        int status=0;JNPreparedBackend backend={&fixture,fixture_memory,NULL,NULL};
        JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
        assert(session && !status && repetitions && repetitions<=355);
        JNPreparedCPU *cpu=&session->cpu;
        if(kind==0) {
            const uint64_t key_address=UINT64_C(0x14369d801),state_address=UINT64_C(0x143bd5830);
            protect(cpu,key_address,4);protect(cpu,state_address,4);
            uint8_t *p=jn_prepared_memory(cpu,key_address,16,1);assert(p);memcpy(p,key,16);
            p=jn_prepared_memory(cpu,state_address,8,1);assert(p);memcpy(p,seed,8);
            protect(cpu,key_address,key_mode);protect(cpu,state_address,state_mode);
        }
        protect(cpu,registers[4],stack_mode);
        /* PUSH uses the preceding page only when starting exactly at a page
         * boundary; this fixture's stack is well inside its final page. */
        JNPreparedResult result={0};
        for(unsigned call=0;call<repetitions;call++) {
            cpu->ip=entry;memcpy(cpu->reg,registers,sizeof(registers));cpu->flags=0x202;
            memcpy(session->context.stack+(registers[4]-STACK_BASE),arguments,sizeof(arguments));
            unsigned steps=0;
            do {
                status=jn_prepared_session_step(session,1,&result);
                assert(!result.api_calls && !result.interpreter_instructions && !result.exited);
                assert(++steps<=20000);
            } while(status==JN_PREPARED_BUDGET && cpu->ip!=return_site);
            calls++;
            if(status!=JN_PREPARED_BUDGET)break;
        }
        fprintf(stderr,"case %u: status %d, ip 0x%llx, instructions %llu\n",test,status,
            (unsigned long long)cpu->ip,(unsigned long long)result.native_instructions);
        assert(status==(wanted ? JN_PREPARED_ACCESS:JN_PREPARED_BUDGET));
        assert(cpu->ip==wanted_ip && result.native_instructions==instructions);
        assert(!memcmp(cpu->reg,expected_regs,sizeof(expected_regs)));
        /* All arithmetic flags at these final CMP/SUB/ADD boundaries are
         * defined. Reserved EFLAGS bits are outside this comparison. */
        assert((cpu->flags&0x8d5)==(flags&0x8d5));
        assert(!memcmp(fixture.pages,expected_pages,sizeof(expected_pages)));
        if(kind==0)assert(!memcmp(session->context.image+0x3bd5830,expected_seed,8));
        if(wanted)rejected++;
        jn_prepared_session_destroy(session);
    }
    assert(fgetc(file)==EOF);fclose(file);
    printf("{\"cases\":%u,\"originalFunctionCalls\":%u,\"expectedAccessRejections\":%u,\"nativeStateAndCountsMatchIndependentCPU\":true,\"originalStartupRun\":false}\n",count,calls,rejected);
    return 0;
}
