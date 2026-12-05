/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Owned, not yet executed qualification harness for unlocked memory BTR imm8.
 * The original 0x1417f8778 candidate is STATIC, not an observed requirement.
 * Root must generate MemoryBitResetForms.inc only after actual confirmation.
 * This file does not supply or enable an emitter.
 *
 * Required include contract (instruction semantics only; no IP/accounting):
 *   #define MEMORY_BIT_RESET_FORMS_VERSION 1
 *   typedef int (*Form)(JNPreparedCPU *);
 *   static const Form forms[120];
 *   typedef struct { uint64_t value,after;
 *                    unsigned form,carry,width,immediate; } Vector;
 *   static const Vector vectors[240];
 *   static int form_invalid_write(JNPreparedCPU *); // BTR dword [RCX],15
 *   static int form_original_btr(JNPreparedCPU *);  // 0fba71180f [RCX+24],15
 *   static int form_rip_write(JNPreparedCPU *); // BTR dword RIP->base+8256,15
 *
 * Filter the existing Intel mutation oracle strictly to operation=="btr".
 * Vector form=(width index)*10+(immediate index), in width order 16,32,64 and
 * immediate order 0,1,2,15,16,31,32,63,127,255. Each forms[form*4+mode] is:
 *   0 [RCX], 1 [R10+RDX*2+8], 2 [RCX-8], 3 RIP-relative image address base+64.
 * Mode 3 uses nominal instruction IP 0x140001000; the image is read-only.
 * Oracle value/after are the full 64-bit enclosing word, including preserved
 * high bytes for 16/32-bit operations. No modeled value replaces that oracle.
 */
#include "PreparedPE.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

const uint8_t jn_prepared_original[1]={42};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=12288;
const uint8_t jn_prepared_image[12288]={[64]=2};
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,8192,1},{8192,4096,3}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[1]={{0}};
const size_t jn_prepared_import_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const char jn_prepared_input_sha256[]="owned-unlocked-memory-btr-immediate-fixture";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;

static uint64_t prepared_read(const uint8_t *pointer,unsigned bytes) {
    uint64_t value=0;memcpy(&value,pointer,bytes);return value;
}
static void prepared_write(uint8_t *pointer,uint64_t value,unsigned bytes) {
    memcpy(pointer,&value,bytes);
}
#include "MemoryBitResetForms.inc"
#if !defined(MEMORY_BIT_RESET_FORMS_VERSION) || MEMORY_BIT_RESET_FORMS_VERSION != 1
#error "Root must generate the version1 BTR-only emitted forms and Intel vectors"
#endif

static unsigned hardware_cases,readonly_rejections,address_rejections,protected_rejections,original_cases,rip_cases;
static const uint32_t flag_seeds[]={0x402U,0x8d7U};

static void seed_cpu(JNPreparedCPU *cpu,unsigned seed) {
    for(unsigned index=0;index<16;index++)cpu->reg[index]=UINT64_C(0xface000000000000)+index;
    for(unsigned reg=0;reg<16;reg++)for(unsigned byte=0;byte<16;byte++)cpu->xmm[reg][byte]=(uint8_t)(reg*17+byte);
    cpu->mxcsr=0x1f80;cpu->x87_control=0x37f;
    cpu->flags=flag_seeds[seed];cpu->ip=UINT64_C(0x140001000);
}

static void unchanged_after_rejection(JNPreparedCPU *cpu,Form form,uint8_t *memory) {
    JNPreparedCPU before=*cpu;
    uint8_t expected[128];memcpy(expected,memory,sizeof(expected));
    assert(!form(cpu));
    assert(!memcmp(cpu,&before,sizeof(before)));
    assert(!memcmp(memory,expected,sizeof(expected)));
}

int jn_prepared_execute(JNPreparedCPU *cpu) {
    assert(sizeof(vectors)/sizeof(vectors[0])==240);
    assert(sizeof(forms)/sizeof(forms[0])==120);
    uint8_t *memory=jn_prepared_memory(cpu,JN_PREPARED_STACK_BASE,128,1);
    uint8_t *readonly=jn_prepared_memory(cpu,jn_prepared_base,128,0);
    assert(memory && readonly && !jn_prepared_memory(cpu,jn_prepared_base+64,4,1));
    for(unsigned test=0;test<sizeof(vectors)/sizeof(vectors[0]);test++) {
        const Vector *vector=&vectors[test];
        const unsigned widths[]={16,32,64},immediates[]={0,1,2,15,16,31,32,63,127,255};
        assert(vector->form<30 && vector->width==widths[vector->form/10]);
        assert(vector->immediate==immediates[vector->form%10] && vector->carry<=1);
        const unsigned bit=vector->immediate&(vector->width-1);
        const uint64_t mask=UINT64_C(1)<<bit;
        assert(vector->carry==(unsigned)((vector->value>>bit)&1U));
        assert(vector->after==(vector->value&~mask));
        for(unsigned seed=0;seed<2;seed++) {
            for(unsigned mode=0;mode<3;mode++) {
                memset(memory,0xa5,128);memcpy(memory+33,&vector->value,8);
                uint8_t expected[128];memcpy(expected,memory,128);
                memcpy(expected+33,&vector->after,8);
                seed_cpu(cpu,seed);
                cpu->reg[1]=JN_PREPARED_STACK_BASE+33+(mode==2 ? 8:0);
                cpu->reg[10]=JN_PREPARED_STACK_BASE+19;cpu->reg[2]=3;
                JNPreparedCPU before=*cpu,wanted=before;
                assert(forms[vector->form*4+mode](cpu));
                /* CF receives the old bit; ZF is unchanged. OF/SF/AF/PF are
                 * architecturally undefined. Preserving their incoming bits
                 * is this engine's explicit policy, not an Intel value claim.
                 * The exact Intel oracle after-word must show a cleared bit,
                 * with every other operand/neighbor byte preserved. */
                wanted.flags=(before.flags&~1U)|vector->carry;
                assert(!memcmp(cpu,&wanted,sizeof(wanted)));
                assert((cpu->flags&0x40U)==(before.flags&0x40U));
                assert(!memcmp(memory,expected,sizeof(expected)));
                hardware_cases++;
            }
            seed_cpu(cpu,seed);
            /* Even an already-clear bit requires write permission for BTR. */
            unchanged_after_rejection(cpu,forms[vector->form*4+3],readonly);
            readonly_rejections++;
        }
    }
    /* Exact STATIC candidate encoding, still an owned case. RCX is the base
     * register in 0fba71180f; this does not establish original GTA execution.
     * Nonselected bits remain populated to reject a whole-word zeroing bug. */
    for(unsigned already_set=0;already_set<2;already_set++)for(unsigned seed=0;seed<2;seed++) {
        uint32_t value=UINT32_C(0x5a3402c7)|(already_set ? UINT32_C(0x8000):0);
        memset(memory,0x5a,128);memcpy(memory+33,&value,4);
        uint8_t expected[128];memcpy(expected,memory,128);
        value&=~UINT32_C(0x8000);memcpy(expected+33,&value,4);
        seed_cpu(cpu,seed);cpu->reg[1]=JN_PREPARED_STACK_BASE+33-24;
        JNPreparedCPU wanted=*cpu;wanted.flags=(wanted.flags&~1U)|already_set;
        assert(form_original_btr(cpu));
        assert(!memcmp(cpu,&wanted,sizeof(wanted)) && !memcmp(memory,expected,128));
        original_cases++;
    }
    uint8_t *image_guard=jn_prepared_memory(cpu,jn_prepared_base+8192,128,1);assert(image_guard);
    for(unsigned already_set=0;already_set<2;already_set++)for(unsigned seed=0;seed<2;seed++) {
        uint32_t value=UINT32_C(0x5a3402c7)|(already_set ? UINT32_C(0x8000):0);
        memset(image_guard,0xc3,128);memcpy(image_guard+64,&value,4);
        uint8_t expected[128];memcpy(expected,image_guard,128);
        value&=~UINT32_C(0x8000);memcpy(expected+64,&value,4);
        seed_cpu(cpu,seed);JNPreparedCPU wanted=*cpu;
        wanted.flags=(wanted.flags&~1U)|already_set;
        assert(form_rip_write(cpu));
        assert(!memcmp(cpu,&wanted,sizeof(wanted)) && !memcmp(image_guard,expected,128));
        rip_cases++;
    }
    uint8_t *tail=jn_prepared_memory(cpu,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-128,128,1);
    assert(tail);memset(tail,0x96,128);
    const uint64_t invalid[]={0,UINT64_MAX,UINT64_MAX-1,
        JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-3,
        JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-1,
        JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES,UINT64_C(0x55550000)};
    for(unsigned index=0;index<sizeof(invalid)/sizeof(invalid[0]);index++)for(unsigned seed=0;seed<2;seed++) {
        uint8_t expected_front[128];memcpy(expected_front,memory,128);
        seed_cpu(cpu,seed);cpu->reg[1]=invalid[index];
        unchanged_after_rejection(cpu,form_invalid_write,tail);
        assert(!memcmp(memory,expected_front,128));address_rejections++;
    }
    /* Inspect 128 core-owned host bytes around a guest page boundary after
     * rejection. Every emitted access still requires PreparedPE whole-operand
     * permission checks; there is no host mprotect or backend fallback. */
    uint64_t allocation=0;
    assert(!jn_prepared_allocate_memory(cpu,0,8192,0x3000,4,&allocation));
    uint8_t *guard=jn_prepared_memory(cpu,allocation+4096-64,128,1);assert(guard);
    for(unsigned mode=0;mode<2;mode++) {
        uint32_t protection=mode ? 2U:1U,old=0;
        assert(!jn_prepared_protect_memory(cpu,allocation+4096,4096,4,&old));
        /* Bit 15 is set even in the writable half of a crossing operand, so
         * a partial clear before rejecting its protected half is observable. */
        memset(guard,0xb5,128);
        assert(!jn_prepared_protect_memory(cpu,allocation+4096,4096,protection,&old) && old==4);
        assert(!jn_prepared_memory(cpu,allocation+4096-2,4,1));
        if(mode)assert(jn_prepared_memory(cpu,allocation+4096-2,4,0));
        else assert(!jn_prepared_memory(cpu,allocation+4096-2,4,0));
        const uint64_t targets[]={allocation+4096-2,allocation+4096+33};
        for(unsigned target=0;target<2;target++)for(unsigned seed=0;seed<2;seed++) {
            seed_cpu(cpu,seed);cpu->reg[1]=targets[target];
            unchanged_after_rejection(cpu,form_invalid_write,guard);protected_rejections++;
        }
    }
    assert(!jn_prepared_free_memory(cpu,allocation,0,0x8000));
    jn_prepared_exit(cpu,0);return 1;
}

int main(void) {
    int status=-1;JNPreparedResult result={0};
    JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,1,NULL,&status);
    assert(session && !status);
    (void)jn_prepared_session_step(session,1000,&result);
    assert(result.status==JN_PREPARED_OK && result.exited && !result.exit_code);
    assert(!result.interpreter_instructions);
    assert(hardware_cases==1440 && readonly_rejections==480 && original_cases==4 && rip_cases==4);
    assert(address_rejections==14 && protected_rejections==8);
    jn_prepared_session_destroy(session);
    printf("{\"intelBTRVectors\":240,\"hardwareMatchedAddressFlagCases\":%u,"
           "\"readOnlyRejections\":%u,\"originalEncodingOwnedCases\":%u,\"writableImageRIPCases\":%u,"
           "\"invalidAddressRejections\":%u,\"protectedAndCrossPageRejections\":%u,"
           "\"unchangedRegistersAndZF\":true,\"undefinedFlagsPreservedByPolicy\":true,"
           "\"full128ByteGuardsChecked\":true,\"rejectedWritesAtomic\":true,\"gameExecuted\":false}\n",
           hardware_cases,readonly_rejections,original_cases,rip_cases,address_rejections,protected_rejections);
}
