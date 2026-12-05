// SPDX-License-Identifier: GPL-2.0-or-later
// Keep the reference independent: it runs the exact x64 bytes, without block
// dispatch. This extends the changed copy contract, not a general test sweep.
#define main retained_copy_contract
#include "BlinkFrameCopyTests.c"
#undef main
typedef struct { Result cpu;uint8_t code[4096],frame[4096]; } AliasResult;
static void alias_run(int fast,unsigned mode,size_t budget,AliasResult *out) {
    memset(out,0,sizeof(*out));uc_engine *uc=NULL;
    good(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    good(uc_blink_require_api_backing_updates(uc));good(uc_blink_enable_direct_backing(uc));
    if(fast) { good(uc_blink_enable_block_dispatch(uc));good(uc_blink_enable_frame_copy(uc)); }
    uint8_t *pages[4];
    for(unsigned i=0;i<4;i++) {
        check(!posix_memalign((void **)&pages[i],4096,4096),"aligned alias page");memset(pages[i],0,4096);
    }
    memcpy(pages[0]+256,code,sizeof(code));pages[2][17]=0x49;
    const uint64_t address[]={CODE,FRAME,DATA,TARGET};
    for(unsigned i=0;i<4;i++) {
        if(i==3)check(uc_mem_map_ptr(uc,address[i],4096,3,pages[0])==UC_ERR_ARG,"overlapping caller views remain explicitly unsupported");
        good(uc_mem_map_ptr(uc,address[i],4096,i==0 || (mode==0 && i==3) ? 7 : 3,pages[i]));
    }
    uint64_t bp=mode==2 ? CODE+240 : FRAME+128,src=DATA+17,dst=mode==1 ? CODE+256 : TARGET+31;
    uint32_t count=mode==2 ? 0x00458b48U : 0,limit=count+2;
    good(uc_mem_write(uc,bp,&src,8));good(uc_mem_write(uc,bp+8,&dst,8));
    if(mode!=2)good(uc_mem_write(uc,bp+16,&count,4));
    good(uc_mem_write(uc,bp+64,&limit,4));
    for(unsigned i=0;i<16;i++) {
        uint64_t value=0x5a00+i;if(i==5)value=bp;
        good(uc_reg_write(uc,registers[i],&value));
    }
    uint64_t flags=0x202;good(uc_reg_write(uc,UC_X86_REG_EFLAGS,&flags));
    out->cpu.error=uc_emu_start(uc,CODE+256,0,100000,budget);
    for(unsigned i=0;i<18;i++)good(uc_reg_read(uc,registers[i],&out->cpu.reg[i]));
    good(uc_blink_execution_stats(uc,&out->cpu.stats));
    good(uc_mem_read(uc,CODE,out->code,4096));good(uc_mem_read(uc,FRAME,out->frame,4096));
    good(uc_mem_read(uc,DATA,out->cpu.memory[1],4096));good(uc_mem_read(uc,TARGET,out->cpu.memory[2],4096));
    good(uc_close(uc));for(unsigned i=0;i<4;i++)free(pages[i]);
}
int main(void) {
    retained_copy_contract();
    for(unsigned mode=0;mode<3;mode++)for(size_t budget=1;budget<=34;budget++) {
        AliasResult original,candidate;alias_run(0,mode,budget,&original);alias_run(1,mode,budget,&candidate);
        check(original.cpu.error==candidate.cpu.error,"code-alias original fault result");
        check(!memcmp(original.cpu.reg,candidate.cpu.reg,sizeof(original.cpu.reg)),"code-alias architectural prefix");
        check(!memcmp(original.code,candidate.code,4096),"actual code bytes match reference");
        check(!memcmp(original.frame,candidate.frame,4096),"aliased control cells match reference");
        check(!memcmp(original.cpu.memory,candidate.cpu.memory,sizeof(original.cpu.memory)),"code-alias copy data matches reference");
        check(original.cpu.stats.retired_instructions==candidate.cpu.stats.retired_instructions,"code-alias exact retirement");
        if(mode==0 && budget>=11)check(candidate.cpu.stats.frame_copy_instructions>0,"other writable code page may be copied");
        if(mode>0)check(!candidate.cpu.stats.frame_copy_instructions,"active code/metadata alias defers before native effects");
    }
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Changed ordered control-copy contract and live-code alias guards only\",\"gameExecuted\":false,\"phoneUsed\":false}\n",checks);
    return 0;
}
