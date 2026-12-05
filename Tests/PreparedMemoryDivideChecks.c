/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "PreparedPE.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
/* Owned image: one executable page and two adjacent writable data pages. */
const uint8_t jn_prepared_original[1]={42};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=20480;
const uint8_t jn_prepared_image[20480]={[4096]=0x90};
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,1},{4096,4096,5},{12288,8192,3}};
const size_t jn_prepared_section_count=3;
const JNPreparedImport jn_prepared_imports[1]={{0}};
const size_t jn_prepared_import_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const char jn_prepared_input_sha256[]="owned-memory-divide-fixture";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static uint64_t prepared_read(const uint8_t *p,unsigned bytes) {
    uint64_t result=0;memcpy(&result,p,bytes);return result;
}
#include "memory-divide-forms.h"
static unsigned scenario;
static const unsigned expected[]={0,0,0,3,3,3,3,3,9,9,0,0};
int jn_prepared_execute(JNPreparedCPU *cpu) {
    uint64_t at=jn_prepared_base+12288+488,divisor=8192;
    if(scenario==2)at++; /* Intel permits ordinary unaligned data reads. */
    if(scenario==4 || scenario==10)at=jn_prepared_base+16384-4;
    if(scenario==8)divisor=0;
    uint8_t *slot=jn_prepared_memory(cpu,at,8,1);assert(slot);memcpy(slot,&divisor,8);
    uint32_t old=0;
    if(scenario==1)assert(!jn_prepared_protect_memory(cpu,at,8,2,&old));
    if(scenario==3 || scenario==4)assert(!jn_prepared_protect_memory(cpu,jn_prepared_base+(scenario==4 ? 16384:12288),4096,1,&old));
    if(scenario==5)at=jn_prepared_base+8192; /* Reserved image gap. */
    if(scenario==6)at=jn_prepared_base+20480-4; /* Eight bytes cross exact end. */
    if(scenario==7)at=UINT64_MAX-3; /* No wraparound borrowed view. */
    cpu->reg[0]=268435456;cpu->reg[2]=scenario==9 ? 8192:0;
    cpu->reg[3]=scenario==11 ? at+8:at-488;cpu->flags=0xad7;
    JNPreparedCPU before=*cpu,wanted=before;
    int result=memory_divide_forms[scenario==11 ? 2:0](cpu);
    if(!expected[scenario]) { assert(result);wanted.reg[0]=32768;wanted.reg[2]=0; }
    else assert(!result);
    assert(!memcmp(cpu,&wanted,sizeof(wanted)));
    assert(!memcmp(slot,&divisor,8)); /* Even rejected reads do not change storage. */
    if(result)jn_prepared_exit(cpu,0);
    return result;
}
int main(void) {
    for(scenario=0;scenario<sizeof(expected)/sizeof(expected[0]);scenario++) {
        int status=-1;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,1,NULL,&status);
        assert(s && !status);JNPreparedResult r={0};
        assert(jn_prepared_session_step(s,1000,&r)==(int)expected[scenario]);
        assert(!r.interpreter_instructions && r.exited==!expected[scenario]);
        if(expected[scenario]==9)assert(r.stop_target==jn_prepared_entry);
        jn_prepared_session_destroy(s);
    }
    puts("{\"coreMemoryCases\":12,\"readOnlyAndUnaligned\":true,\"guardCrossingRejected\":true,\"reservedAndOutsideRejected\":true,\"faultStatePreserved\":true}");
}
