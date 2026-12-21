// SPDX-License-Identifier: GPL-3.0-or-later
#include "PreparedPE.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
const uint8_t jn_prepared_original[1]={0},jn_prepared_image[8192]={2};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
const uint64_t jn_prepared_base=0x140000000,jn_prepared_entry=0x140001000;
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[2]={{0,4096,1},{4096,4096,3}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[1]={{0}};const size_t jn_prepared_import_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};const size_t jn_prepared_resource_count=0;
const char jn_prepared_input_sha256[]="owned-locked-xadd-fixture";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
#include "LockedXaddForms.inc"
static unsigned checked,rejected;
int jn_prepared_execute(JNPreparedCPU *cpu) {
    const uint64_t targets[]={JN_PREPARED_STACK_BASE+32,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-4,jn_prepared_base+4100};
    for(unsigned test=0;test<sizeof(vectors)/sizeof(vectors[0]);test++) {
        const Vector *v=vectors+test;
        for(unsigned mode=0;mode<3;mode++) {
            // The stack-tail target has a valid operand but no following bytes.
            size_t length=mode==1?8:12;
            uint8_t *memory=jn_prepared_memory(cpu,targets[mode]-4,length,1);
            assert(memory);memset(memory,0xa5,length);memcpy(memory+4,&v->memory,4);
            uint8_t expected_memory[12];memcpy(expected_memory,memory,length);memcpy(expected_memory+4,&v->after_memory,4);
            for(unsigned r=0;r<16;r++)cpu->reg[r]=UINT64_C(0xface123400000000)+r;
            cpu->reg[0]=UINT64_C(0xfedcba9800000000)|v->source;cpu->reg[2]=targets[mode];
            cpu->flags=v->before_flags;cpu->ip=UINT64_C(0x140001000);
            JNPreparedCPU expected=*cpu;expected.reg[0]=v->after_rax;expected.flags=v->after_flags;
            assert(form(cpu)&&!memcmp(cpu,&expected,sizeof(expected)));
            assert(!memcmp(memory,expected_memory,length));checked++;
        }
    }
    uint8_t *witness=jn_prepared_memory(cpu,JN_PREPARED_STACK_BASE,128,1);assert(witness);
    const uint64_t invalid[]={0,UINT64_MAX,JN_PREPARED_STACK_BASE+33,
        JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-2,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES,
        jn_prepared_base,jn_prepared_base+jn_prepared_image_size,JN_PREPARED_GRAPHICS_MAP_BASE,
        JN_PREPARED_HEAP_BASE+JN_PREPARED_HEAP_BYTES-4,UINT64_C(0x55550000)};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
        memset(witness,0xa5,128);uint8_t saved[128];memcpy(saved,witness,128);
        cpu->reg[0]=UINT64_MAX;cpu->reg[2]=invalid[i];cpu->flags=0x8d5;
        JNPreparedCPU before=*cpu;
        assert(!form(cpu)&&!memcmp(&before,cpu,sizeof(before))&&!memcmp(witness,saved,128));rejected++;
        // Body-level rejected cases are caught by this fixture. Reset only its
        // diagnostic result so the next independent case can run normally.
        (void)jn_prepared_stop(cpu,JN_PREPARED_OK,0);
    }
    jn_prepared_exit(cpu,0);return 1;
}
int main(void) {
    int status;JNPreparedResult result={0};
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,1,NULL,&status);assert(s&&!status);
    (void)jn_prepared_session_step(s,1000,&result);
    assert(result.status==JN_PREPARED_OK&&result.exited&&!result.exit_code);jn_prepared_session_destroy(s);
    printf("{\"hardwareMatchedCpuAndMemoryCases\":%u,\"rejectedAddressCases\":%u,\"exactOnlyEncoding\":true,\"nativeAtomicSeqCst\":true}\n",checked,rejected);
}
