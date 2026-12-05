/* Differential check of generated scalar-state transactions only. Actual
 * PreparedPE memory/guard/original-function checks remain separate gates. */
#include "PreparedPE.h"
#include "CompactCases.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

typedef struct { uint64_t address;size_t bytes;int write; } Access;
typedef struct {
    unsigned allow,writable,count;
    uint8_t data[8192];
    Access accesses[8];
} Memory;

uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t address,size_t bytes,int write) {
    Memory *memory=(Memory *)cpu->context;
    assert(memory && memory->count<8);
    Access *access=memory->accesses+memory->count++;
    access->address=address;access->bytes=bytes;access->write=write;
    if(!memory->allow || (write && !memory->writable) || !bytes || bytes>8)return NULL;
    /* A deterministic isolated backend; arbitrary address aliases are deliberate.
     * It consumes only the context field, as does the real core memory entry.
     * The same backend state/permissions are used by both candidate functions. */
    return memory->data+(address&4095);
}

static uint64_t random_word(uint64_t *state) {
    uint64_t value=*state;value^=value<<13;value^=value>>7;value^=value<<17;
    *state=value;return value;
}

int main(void) {
    uint64_t cases=0,loads_or_stores=0,rejected_accesses=0;
    static uint8_t rejected_view[8];
    for(unsigned group=0;group<compact_group_count;group++) {
        const CompactGroup *pair=compact_groups+group;
        for(size_t index=0;index<pair->count;index++) {
            const CompactCase *old=pair->before+index,*candidate=pair->after+index;
            assert(old->address==candidate->address);
            for(unsigned variant=0;variant<64;variant++) {
                uint64_t seed=old->address^((uint64_t)(variant+1)*UINT64_C(0x9e3779b97f4a7c15));
                JNPreparedCPU left,right;uint8_t *raw=(uint8_t *)&left;
                for(size_t byte=0;byte<sizeof(left);byte++)raw[byte]=(uint8_t)random_word(&seed);
                for(unsigned reg=0;reg<16;reg++) {
                    uint64_t word=random_word(&seed);
                    left.reg[reg]=variant%3 ? UINT64_C(0x50000000)+(word&4095):word;
                }
                left.ip=old->address;left.data_bytes=left.aux_bytes=0;left.data=left.aux=NULL;
                /* Cover every early view rejection without dereferencing an
                 * invalid host pointer; these fields must not be "optimized" out. */
                switch(variant) {
                case 0:left.data_bytes=4097;break;
                case 1:left.aux_bytes=4097;break;
                case 2:left.data_bytes=4;break;
                case 3:left.aux_bytes=4;break;
                case 4:left.data_bytes=4;left.data=rejected_view;break;
                case 5:left.aux_bytes=4;left.aux=rejected_view;break;
                default:break;
                }
                Memory first={0},second={0};first.allow=variant%4!=0;first.writable=variant%5!=0;
                for(size_t byte=0;byte<sizeof(first.data);byte++)first.data[byte]=(uint8_t)random_word(&seed);
                memcpy(&second,&first,sizeof(first));memcpy(&right,&left,sizeof(left));
                left.context=(JNPreparedContext *)&first;right.context=(JNPreparedContext *)&second;
                int accepted=old->function(&left),received=candidate->function(&right);
                assert(accepted==received);
                assert(left.context==(JNPreparedContext *)&first && right.context==(JNPreparedContext *)&second);
                right.context=left.context;
                assert(!memcmp(&left,&right,sizeof(left)));
                assert(!memcmp(&first,&second,sizeof(first)));
                assert(old->function(NULL)==candidate->function(NULL));
                loads_or_stores+=first.count;
                if(first.count && !accepted)rejected_accesses++;
                cases++;
            }
        }
    }
    assert(cases && loads_or_stores && rejected_accesses);
    printf("{\"cases\":%llu,\"memoryCalls\":%llu,\"rejectedAccessCases\":%llu,"
           "\"allCpuBytesAndMemoryEffectsMatch\":true,\"actualGameRun\":false}\n",
           (unsigned long long)cases,(unsigned long long)loads_or_stores,(unsigned long long)rejected_accesses);
    return 0;
}
