// SPDX-License-Identifier: GPL-2.0-or-later
// Authored stack/integer loop verifies profile counts, representative input and
// untouched guest execution. The Python runner independently checks the JSON.
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
static void ok(uc_err e) { if(e) { fprintf(stderr,"profile error %s\n",uc_strerror(e));exit(1); } }
int main(int argc,char **argv) {
    if(argc!=2)return 2;
    const uint64_t code_address=0x140000000,stack=0x70000000;
    const uint8_t code[]={0x8b,0x44,0x24,0x20,0x83,0x44,0x24,0x20,1,0x31,0xd0,0xeb,0xf3};
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));ok(uc_blink_enable_block_dispatch(uc));
    ok(uc_blink_require_api_backing_updates(uc));
    ok(uc_mem_map(uc,code_address,4096,UC_PROT_READ|UC_PROT_EXEC));
    ok(uc_mem_map(uc,stack,4096,UC_PROT_READ|UC_PROT_WRITE));ok(uc_mem_write(uc,code_address,code,sizeof(code)));
    uint64_t sp=stack+32,dx=0x98123746;uint32_t initial=0x12345678,actual=0;
    ok(uc_reg_write(uc,UC_X86_REG_RSP,&sp));ok(uc_reg_write(uc,UC_X86_REG_RDX,&dx));
    ok(uc_mem_write(uc,sp+32,&initial,4));
    ok(uc_emu_start(uc,code_address,0,10000000,400000));
    ok(uc_mem_read(uc,sp+32,&actual,4));if(actual!=initial+100000)return 1;
    PCBlinkExecutionStats stats;ok(uc_blink_execution_stats(uc,&stats));if(stats.retired_instructions!=400000)return 1;
    FILE *out=fopen(argv[1],"wx");if(!out)return 2;
    ok(uc_blink_write_block_profile(uc,out));if(fclose(out))return 2;
    ok(uc_close(uc));puts("sampled profile preserves authored loop result and exact retirement");return 0;
}
