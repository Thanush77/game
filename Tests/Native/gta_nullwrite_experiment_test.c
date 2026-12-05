#include "GTANullWriteExperiment.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    PCGTANullWriteObservation good = {
        .enabled=true, .target_process=true, .write_fault=true,
        .image_base=0x13b890000, .guest_pc=0x13cb73ef8,
        .native_pc=0x1663e2e8c, .pool_base=0x148000000, .pool_size=512ull<<20,
        .native_instruction=0x889ffcdf,
        .guest_instruction={0xc7,0x04,0x25,0,0,0,0,0,0,0,0}
    };
    unsigned checks=0;
#define CHECK(value) do { assert(value); ++checks; } while(0)
#define REJECT(field,value) do { PCGTANullWriteObservation o=good; o.field=value; CHECK(!pc_gta_null_write_matches(&o)); } while(0)
    CHECK(pc_gta_null_write_matches(&good));
    CHECK(!pc_gta_null_write_matches(NULL));
    REJECT(enabled,false); REJECT(target_process,false); REJECT(already_used,true);
    REJECT(write_fault,false); REJECT(fault_address,4); REJECT(x6,4);
    REJECT(image_base,0); REJECT(guest_pc,good.guest_pc+1);
    REJECT(guest_pc,good.image_base-1); REJECT(native_instruction,0x889ffcde);
    REJECT(pool_base,0); REJECT(pool_size,4); REJECT(pool_size,UINT64_MAX);
    REJECT(native_pc,good.native_pc+1); REJECT(native_pc,good.pool_base-4);
    REJECT(native_pc,good.pool_base+good.pool_size-4);
    for (unsigned i=0; i<sizeof(good.guest_instruction); ++i) {
        PCGTANullWriteObservation o=good; o.guest_instruction[i]^=1;
        CHECK(!pc_gta_null_write_matches(&o));
    }
    // Image relocation is supported without broadening the permitted RVA.
    good.image_base+=0x200000; good.guest_pc+=0x200000;
    CHECK(pc_gta_null_write_matches(&good));
    printf("PASS: %u exact null-write guard checks\n",checks);
    return 0;
}
