// SPDX-License-Identifier: GPL-2.0-or-later
// Differential/isolated timing harness for observed build-time-compiled blocks.
// Repeats the same block; does NOT follow the original program's control flow.
// Interpreter timings include its public run boundaries. They do not predict
// integrated speed, frame rate, or GTA's loading-screen time.
#include "AotBlockReplay.h"
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <inttypes.h>
static const int registers[16]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
    UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,UC_X86_REG_R9,
    UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15};
static unsigned checks;
static void ok(uc_err error) { if(error) { fprintf(stderr,"CPU replay error: %s\n",uc_strerror(error));exit(2); } }
static void check(int value,const char *message) { checks++;if(!value) { fprintf(stderr,"CPU replay check failed: %s\n",message);exit(1); } }
static uint32_t random32(uint32_t *state) { uint32_t x=*state;x^=x<<13;x^=x>>17;x^=x<<5;return *state=x; }
static double now_ms(void) { struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))exit(2);return t.tv_sec*1000.0+t.tv_nsec/1e6; }
static void initial(const PCAotReplayBlock *b,PCAotReplayState *s,uint8_t *data,uint8_t *aux) {
    *s=(PCAotReplayState){.ip=b->address,.data_address=b->data_address,.data_bytes=b->data_bytes,
        .aux_address=b->aux_address,.aux_bytes=b->aux_bytes,.aux=aux,
        .flags=0x202|(b->flags&0x8d5),.data=data};
    memcpy(s->reg,b->registers,sizeof(s->reg));memcpy(data,b->data,b->data_bytes);
    memcpy(aux,b->aux,b->aux_bytes);
}
static void restore(uc_engine *uc,const PCAotReplayState *s) {
    for(unsigned j=0;j<16;j++)ok(uc_reg_write(uc,registers[j],&s->reg[j]));
    ok(uc_reg_write(uc,UC_X86_REG_EFLAGS,&s->flags));
    if(s->data_bytes)ok(uc_mem_write(uc,s->data_address,s->data,s->data_bytes));
    if(s->aux_bytes)ok(uc_mem_write(uc,s->aux_address,s->aux,s->aux_bytes));
}
static void read_state(uc_engine *uc,PCAotReplayState *s) {
    for(unsigned j=0;j<16;j++)ok(uc_reg_read(uc,registers[j],&s->reg[j]));
    ok(uc_reg_read(uc,UC_X86_REG_RIP,&s->ip));ok(uc_reg_read(uc,UC_X86_REG_EFLAGS,&s->flags));
    if(s->data_bytes)ok(uc_mem_read(uc,s->data_address,s->data,s->data_bytes));
    if(s->aux_bytes)ok(uc_mem_read(uc,s->aux_address,s->aux,s->aux_bytes));
}
static void equal(const PCAotReplayState *native,const PCAotReplayState *guest,size_t index,unsigned trial) {
    if(memcmp(native->reg,guest->reg,sizeof(native->reg)) || native->ip!=guest->ip || native->flags!=guest->flags ||
       memcmp(native->data,guest->data,native->data_bytes) || memcmp(native->aux,guest->aux,native->aux_bytes)) {
        fprintf(stderr,"block=%zu trial=%u nativePC=%" PRIx64 " interpreterPC=%" PRIx64 " nativeFlags=%x interpreterFlags=%x\n",
            index,trial,native->ip,guest->ip,native->flags,guest->flags);
        for(unsigned j=0;j<16;j++)if(native->reg[j]!=guest->reg[j])fprintf(stderr,"reg%u native=%" PRIx64 " interpreter=%" PRIx64 "\n",j,native->reg[j],guest->reg[j]);
        check(0,"registers/flags/memory/control-flow equivalence");
    }
    checks+=20;
}
int pc_aot_block_replay_main(int argc,char **argv) {
    if(argc!=2)return 2;
    FILE *output=fopen(argv[1],"wx");if(!output)return 2;
    fprintf(output,"{\"scope\":\"Isolated replay of observed original CPU blocks; not live game integration\",\"runtimeCodeGeneration\":false,\"gtaLoadingScreenTested\":false,\"standaloneGta60SecondsQualified\":false,\"blocks\":[");
    uint32_t seed=0x15ac3489;
    for(size_t i=0;i<pc_aot_replay_count;i++) {
        const PCAotReplayBlock *block=&pc_aot_replay_blocks[i];uc_engine *uc=NULL;
        ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));ok(uc_blink_enable_block_dispatch(uc));ok(uc_blink_require_api_backing_updates(uc));
        ok(uc_mem_map(uc,block->address&~UINT64_C(4095),4096,UC_PROT_READ|UC_PROT_EXEC));
        ok(uc_mem_write(uc,block->address,block->code,block->code_bytes));
        if(block->data_bytes) {
            uint64_t begin=block->data_address&~UINT64_C(4095),end=(block->data_address+block->data_bytes+4095)&~UINT64_C(4095);
            ok(uc_mem_map(uc,begin,(size_t)(end-begin),UC_PROT_READ|UC_PROT_WRITE));
        }
        if(block->aux_bytes) {
            uint64_t begin=block->aux_address&~UINT64_C(4095),end=(block->aux_address+block->aux_bytes+4095)&~UINT64_C(4095);
            ok(uc_mem_map(uc,begin,(size_t)(end-begin),UC_PROT_READ));
        }
        uint8_t native_data[4096],guest_data[4096],native_aux[4096],guest_aux[4096];PCAotReplayState native,guest;
        for(unsigned trial=0;trial<257;trial++) {
            initial(block,&native,native_data,native_aux);
            if(trial) {
                for(unsigned j=0;j<16;j++)if(j!=4 && j!=5)native.reg[j]=((uint64_t)random32(&seed)<<32)|random32(&seed);
                for(unsigned j=0;j<native.data_bytes;j++)native.data[j]=(uint8_t)random32(&seed);
                for(unsigned j=0;j<native.aux_bytes;j++)native.aux[j]=(uint8_t)random32(&seed);
                for(unsigned j=0;j<block->pointer_slot_count;j++) {
                    unsigned slot=block->pointer_slots[j];check(slot+8<=native.data_bytes,"bounded pointer slot");
                    memcpy(native.data+slot,block->data+slot,8);
                }
                native.flags=0x602|(random32(&seed)&0x8d5);
            }
            guest=native;guest.data=guest_data;guest.aux=guest_aux;
            memcpy(guest_data,native_data,native.data_bytes);memcpy(guest_aux,native_aux,native.aux_bytes);restore(uc,&guest);
            for(unsigned step=0;step<3;step++) {
                native.ip=block->address;check(block->execute(&native),"compiled block accepts valid captured addressing");
                check(native.completed==block->instructions,"compiled block retires every original instruction");
                ok(uc_emu_start(uc,block->address,0,1000000,block->instructions));read_state(uc,&guest);equal(&native,&guest,i,trial);
            }
            // The batched implementation follows only original back-branches,
            // unlike the forced isolated replays above. Compare real CPU flow.
            native.ip=guest.ip=block->address;restore(uc,&guest);
            unsigned full=0,total=block->execute_batch(&native,block->instructions*3+trial%block->instructions,&full);
            unsigned original_full=0;
            do {
                ok(uc_emu_start(uc,guest.ip,0,1000000,block->instructions));read_state(uc,&guest);original_full++;
                if(guest.ip!=block->address)break;
            } while(original_full<3);
            equal(&native,&guest,i,trial);
            check(total==original_full*block->instructions && full==original_full && native.completed==total,"batch preserves real branches and exact retirement");
        }
        // All preconditions are checked before any register or memory change.
        if(block->data_bytes) {
            initial(block,&native,native_data,native_aux);native.data_bytes=0;PCAotReplayState saved=native;
            check(!block->execute(&native),"invalid native data bounds rejected");
            check(!memcmp(&native,&saved,sizeof(native)),"rejected block leaves state unchanged");
            native.completed=block->instructions;saved=native;saved.completed=0;
            check(!block->execute(&native),"invalid view rejects a repeated block");
            check(!memcmp(&native,&saved,sizeof(native)),"rejected repetition retires no stale instructions");
            initial(block,&native,native_data,native_aux);native.data=(uint8_t *)&native;native.data_bytes=sizeof(native);saved=native;
            check(!block->execute(&native),"CPU metadata cannot alias guest writable data");
            check(!memcmp(&native,&saved,sizeof(native)),"data alias rejection preserves CPU metadata");
        }
        if(block->aux_bytes) {
            initial(block,&native,native_data,native_aux);native.aux=(uint8_t *)&native;native.aux_bytes=sizeof(native);PCAotReplayState saved=native;
            check(!block->execute(&native),"CPU metadata cannot alias a guest read view");
            check(!memcmp(&native,&saved,sizeof(native)),"read-view alias rejection preserves CPU metadata");
        }
        // Missing indexed-read data must preserve every preceding operation,
        // and stop at exactly the original faulting instruction.
        if(block->aux_bytes) {
            initial(block,&native,native_data,native_aux);guest=native;guest.data=guest_data;guest.aux=guest_aux;
            memcpy(guest_data,native_data,native.data_bytes);memcpy(guest_aux,native_aux,native.aux_bytes);restore(uc,&guest);
            uint64_t begin=block->aux_address&~UINT64_C(4095),end=(block->aux_address+block->aux_bytes+4095)&~UINT64_C(4095);
            ok(uc_mem_unmap(uc,begin,(size_t)(end-begin)));native.aux_bytes=guest.aux_bytes=0;
            PCAotReplayState saved=native;
            PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(uc,&before));
            check(!block->execute(&native),"missing dynamic data rejected");
            check(uc_emu_start(uc,block->address,0,1000000,block->instructions)==UC_ERR_READ_UNMAPPED,"original instruction faults on missing indexed data");
            ok(uc_blink_execution_stats(uc,&after));read_state(uc,&guest);
            if(native.completed) {
                equal(&native,&guest,i,998);
                check(native.completed==after.retired_instructions-before.retired_instructions,"fault retains exact completed prefix");
            } else {
                check(!memcmp(&native,&saved,sizeof(native)),"whole-view guard rejects before any CPU effect");
                check(after.retired_instructions>before.retired_instructions,"original path supplies the precise fault prefix");
            }
            ok(uc_mem_map(uc,begin,(size_t)(end-begin),UC_PROT_READ));
        }
        const unsigned repeats=20000;
        if(i)fputc(',',output);
        fprintf(output,"{\"address\":%" PRIu64 ",\"instructionsPerBlock\":%u,\"samplesLowerBound\":%" PRIu64 ",\"differentialTrials\":257,\"measurements\":[",
            block->address,block->instructions,block->sample_lower_bound);
        for(unsigned sample=0;sample<3;sample++) {
            initial(block,&native,native_data,native_aux);guest=native;guest.data=guest_data;guest.aux=guest_aux;
            memcpy(guest_data,native_data,native.data_bytes);memcpy(guest_aux,native_aux,native.aux_bytes);restore(uc,&guest);
            double start=now_ms();
            for(unsigned n=0;n<repeats;n++) { native.ip=block->address;if(!block->execute(&native))exit(1); }
            double native_ms=now_ms()-start;start=now_ms();
            PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(uc,&before));
            for(unsigned n=0;n<repeats;n++)ok(uc_emu_start(uc,block->address,0,1000000,block->instructions));
            double interpreter_ms=now_ms()-start;ok(uc_blink_execution_stats(uc,&after));read_state(uc,&guest);equal(&native,&guest,i,999);
            check(after.retired_instructions-before.retired_instructions==(uint64_t)repeats*block->instructions,"exact interpreter retirement");
            fprintf(output,"%s{\"replays\":%u,\"nativeMilliseconds\":%.6f,\"interpreterMilliseconds\":%.6f}",sample ? "," : "",repeats,native_ms,interpreter_ms);
        }
        fputs("]}",output);ok(uc_close(uc));
    }
    fprintf(output,"],\"passed\":true,\"checks\":%u}\n",checks);
    if(fclose(output))return 2;printf("%u differential replay checks passed across %zu observed blocks\n",checks,pc_aot_replay_count);return 0;
}
#ifndef PC_AOT_REPLAY_NO_MAIN
int main(int argc,char **argv) { return pc_aot_block_replay_main(argc,argv); }
#endif
