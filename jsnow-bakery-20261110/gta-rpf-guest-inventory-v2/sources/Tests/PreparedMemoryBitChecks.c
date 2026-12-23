// Exercise emitted bodies through the actual checked PreparedPE address space.
#include "PreparedPE.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
const uint8_t jn_prepared_original[1]={0},jn_prepared_image[8192]={2};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
const uint64_t jn_prepared_base=0x140000000,jn_prepared_entry=0x140000000;
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[1]={{0,8192,1}}; // Read-only image.
const size_t jn_prepared_section_count=1;
const JNPreparedImport jn_prepared_imports[1]={{0}};
const size_t jn_prepared_import_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const char jn_prepared_input_sha256[]="owned-memory-bit-fixture";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static uint64_t prepared_read(const uint8_t *p,unsigned bytes){uint64_t value=0;memcpy(&value,p,bytes);return value;}
#include "MemoryBitForms.inc"
static unsigned checked,rejected,readonly_checked;
int jn_prepared_execute(JNPreparedCPU *cpu) {
    uint8_t *memory=jn_prepared_memory(cpu,JN_PREPARED_STACK_BASE,128,1);assert(memory);
    for(unsigned test=0;test<sizeof(vectors)/sizeof(vectors[0]);test++) {
        const Vector *v=&vectors[test];
        for(unsigned mode=0;mode<3;mode++) {
            memset(memory,0xa5,128);memcpy(memory+33,&v->value,8);
            uint8_t before_memory[128];memcpy(before_memory,memory,128);
            for(unsigned n=0;n<16;n++)cpu->reg[n]=UINT64_C(0xface000000000000)+n;
            cpu->reg[1]=JN_PREPARED_STACK_BASE+33+(mode==2 ? 8:0);
            cpu->reg[10]=JN_PREPARED_STACK_BASE+19;cpu->reg[2]=3;
            cpu->flags=test&1 ? 0x8d5:0x402;cpu->ip=UINT64_C(0x140001000);
            JNPreparedCPU before=*cpu;
            assert(forms[v->form*4+mode](cpu));
            assert(cpu->flags==((before.flags&~1U)|v->carry));
            before.flags=cpu->flags;assert(!memcmp(cpu,&before,sizeof(before)));
            assert(!memcmp(memory,before_memory,128));checked++;
        }
        // The same instruction on a read-only image must not ask to write.
        cpu->flags=0x8d5;JNPreparedCPU before=*cpu;
        assert(forms[v->form*4+3](cpu));
        unsigned bit=v->immediate&(v->width-1);unsigned carry=bit==1;
        assert(cpu->flags==((before.flags&~1U)|carry));
        before.flags=cpu->flags;assert(!memcmp(cpu,&before,sizeof(before)));readonly_checked++;
    }
    // Rejected reads validate the whole operand, even when the selected bit is low.
    const uint64_t invalid[]={0,UINT64_MAX,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-3,
        JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES,UINT64_C(0x55550000)};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
        cpu->reg[1]=invalid[i];cpu->flags=0x8d5;uint64_t registers[16];memcpy(registers,cpu->reg,sizeof(registers));
        uint8_t before_memory[128];memcpy(before_memory,memory,128);
        assert(!form_invalid_read(cpu));assert(cpu->flags==0x8d5 && !memcmp(registers,cpu->reg,sizeof(registers)));
        assert(!memcmp(memory,before_memory,128));rejected++;
    }
    jn_prepared_exit(cpu,0);return 1;
}
int main(void) {
    int status=-1;JNPreparedResult result={0};
    JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,1,NULL,&status);assert(session && !status);
    (void)jn_prepared_session_step(session,1000,&result);
    fprintf(stderr,"memory-bit status=%u exited=%u code=%u cases=%u readonly=%u rejects=%u\n",
        result.status,result.exited,result.exit_code,checked,readonly_checked,rejected);
    // This test catches the expected body-level read rejections itself, then
    // exits normally. Separate PE cases check ACCESS at the dispatch boundary.
    assert(result.status==JN_PREPARED_OK && result.exited && !result.exit_code);
    jn_prepared_session_destroy(session);
    printf("{\"hardwareMatchedAddressCases\":%u,\"readOnlyCases\":%u,\"rejectedReads\":%u,\"unchangedCpuAndMemory\":true}\n",checked,readonly_checked,rejected);
}
