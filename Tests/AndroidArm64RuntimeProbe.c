// An isolated Linux-process experiment over the existing no-JIT TCI core.
// This is not Android, ART, Binder, Winlator, a GPU bridge or a game runtime.
#include <unicorn/unicorn.h>
#include <unicorn/arm64.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "android-guests.h"
#ifdef __APPLE__
#include <sys/sysctl.h>
#include <unistd.h>
#endif

typedef struct {
    uc_engine *cpu;
    bool exited;
    int exit_code, unsupported_calls;
    unsigned calls, maps, protects;
    uint64_t allocation;
    char output[256];
    size_t output_length;
    uc_err callback_error;
} guest;
static uint16_t u16(const uint8_t *p) { uint16_t v; memcpy(&v,p,2); return v; }
static uint32_t u32(const uint8_t *p) { uint32_t v; memcpy(&v,p,4); return v; }
static uint64_t u64(const uint8_t *p) { uint64_t v; memcpy(&v,p,8); return v; }
static double now_seconds(void) {
    struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t);
    return (double)t.tv_sec+(double)t.tv_nsec/1e9;
}
static uint64_t reg(uc_engine *cpu, int id) {
    uint64_t value=0; uc_reg_read(cpu,id,&value); return value;
}
static void syscall_hook(uc_engine *cpu,uint32_t interrupt,void *opaque) {
    guest *g=opaque; uint64_t n=reg(cpu,UC_ARM64_REG_X8),
        a=reg(cpu,UC_ARM64_REG_X0),b=reg(cpu,UC_ARM64_REG_X1),c=reg(cpu,UC_ARM64_REG_X2);
    int64_t result=-38; g->calls++;
    if(interrupt!=2) { g->callback_error=UC_ERR_EXCEPTION; uc_emu_stop(cpu); return; }
    if(n==64) {
        if(a!=1&&a!=2)result=-9;
        else if(b>UINT64_MAX-c||c>sizeof(g->output)-g->output_length)result=-22;
        else if(uc_mem_read(cpu,b,g->output+g->output_length,(size_t)c)!=UC_ERR_OK)result=-14;
        else {g->output_length+=(size_t)c;result=(int64_t)c;}
    } else if(n==93||n==94) {
        g->exit_code=(int)(a&255);g->exited=true;result=0;uc_emu_stop(cpu);
    } else if(n==222) {
        // This experiment only needs one anonymous private page. Unsupported
        // mappings fail explicitly; it does not pretend to implement Linux VM.
        if(a||b!=4096||c!=3||reg(cpu,UC_ARM64_REG_X3)!=0x22||
           reg(cpu,UC_ARM64_REG_X4)!=UINT64_MAX||reg(cpu,UC_ARM64_REG_X5)||g->allocation)result=-22;
        else {
            uint64_t at=0x100000000ULL;uc_err e=uc_mem_map(cpu,at,4096,UC_PROT_READ|UC_PROT_WRITE);
            if(e==UC_ERR_OK){g->allocation=at;g->maps++;result=(int64_t)at;}else result=-12;
        }
    } else if(n==226) {
        if(a!=g->allocation||!a||b!=4096||(c!=3&&c!=5))result=-22;
        else {
            uc_err e=uc_mem_protect(cpu,a,4096,(uint32_t)c);
            if(e==UC_ERR_OK)e=uc_ctl_remove_cache(cpu,a,a+4096);
            if(e==UC_ERR_OK){g->protects++;result=0;}else result=-12;
        }
    } else g->unsupported_calls++;
    uint64_t value=(uint64_t)result;g->callback_error=uc_reg_write(cpu,UC_ARM64_REG_X0,&value);
    if(g->callback_error!=UC_ERR_OK)uc_emu_stop(cpu);
}
static uc_err load_elf(guest *g,const uint8_t *elf,size_t size,uint64_t *entry) {
    if(size<64||memcmp(elf,"\177ELF\2\1\1",7)||u16(elf+16)!=2||u16(elf+18)!=183||
       u16(elf+54)!=56)return UC_ERR_ARG;
    uint64_t off=u64(elf+32);uint16_t count=u16(elf+56);
    if(!count||count>8||off>size||(uint64_t)count*56>size-off)return UC_ERR_ARG;
    for(unsigned i=0;i<count;i++) {
        const uint8_t *p=elf+off+i*56;uint32_t kind=u32(p),flags=u32(p+4);
        if(kind==3)return UC_ERR_ARG; // Dynamic Android/Linux loader is absent.
        if(kind!=1)continue;
        uint64_t file_off=u64(p+8),address=u64(p+16),file_size=u64(p+32),memory_size=u64(p+40);
        if(address!=0x400000||file_off>size||file_size>size-file_off||!memory_size||
           memory_size>16*1024*1024||file_size>memory_size||flags!=5)return UC_ERR_ARG;
        uc_err e=uc_mem_map(g->cpu,address,(size_t)((memory_size+4095)&~4095ULL),UC_PROT_READ|UC_PROT_EXEC);
        if(e!=UC_ERR_OK)return e;
        e=uc_mem_write(g->cpu,address,elf+file_off,(size_t)file_size);if(e!=UC_ERR_OK)return e;
    }
    *entry=u64(elf+24);if(*entry<0x400000||*entry>=0x401000)return UC_ERR_ARG;
    return UC_ERR_OK;
}
int pc_android_arm64_probe(FILE *out) {
    unsigned failures=0;double loop_ms=0;
    fputs("{\"scope\":\"Authored ARM64 Linux-process prototype over no-JIT TCI\",\"cases\":[",out);
    for(unsigned i=0;i<4;i++) {
        guest g={0};uint64_t entry=0;uc_hook hook=0;double elapsed=0;
        uc_err e=uc_open(UC_ARCH_ARM64,UC_MODE_ARM,&g.cpu);
        if(e==UC_ERR_OK)e=load_elf(&g,android_guests[i],android_guest_sizes[i],&entry);
        if(e==UC_ERR_OK)e=uc_mem_map(g.cpu,0x70000000,65536,UC_PROT_READ|UC_PROT_WRITE);
        uint64_t stack=0x7000fff0,cpacr=3ULL<<20;
        if(e==UC_ERR_OK)e=uc_reg_write(g.cpu,UC_ARM64_REG_SP,&stack);
        if(e==UC_ERR_OK)e=uc_reg_write(g.cpu,UC_ARM64_REG_CPACR_EL1,&cpacr);
        if(e==UC_ERR_OK)e=uc_hook_add(g.cpu,&hook,UC_HOOK_INTR,(void*)syscall_hook,&g,1,0);
        if(e==UC_ERR_OK) {double begin=now_seconds();e=uc_emu_start(g.cpu,entry,0,10000000,0);elapsed=(now_seconds()-begin)*1000;}
        uint64_t x19=g.cpu?reg(g.cpu,UC_ARM64_REG_X19):0,x20=g.cpu?reg(g.cpu,UC_ARM64_REG_X20):0,
            x21=g.cpu?reg(g.cpu,UC_ARM64_REG_X21):0;
        bool ok=e==UC_ERR_OK&&g.callback_error==UC_ERR_OK&&g.exited&&!g.exit_code&&!g.unsupported_calls;
        if(i==0) {
            const char expected[]="HALLOW ARM64 Linux guest\n";
            ok=ok&&g.output_length==sizeof(expected)-1&&!memcmp(g.output,expected,sizeof(expected)-1);
        }
        if(i==1)ok=ok&&x20==42&&x21==43&&g.maps==1&&g.protects==3;
        if(i==2)ok=ok&&x20==13;
        if(i==3){ok=ok&&x19==1000000;loop_ms=elapsed;}
        if(!ok)failures++;
        fprintf(out,"%s{\"id\":%u,\"passed\":%s,\"elapsedMs\":%.3f,\"cpuError\":%d,\"callbackError\":%d,\"exited\":%s,\"exitCode\":%d,\"syscalls\":%u,\"unsupportedCalls\":%d,\"x19\":%llu,\"x20\":%llu,\"x21\":%llu}",
            i?",":"",i+1,ok?"true":"false",elapsed,e,g.callback_error,g.exited?"true":"false",g.exit_code,g.calls,
            g.unsupported_calls,(unsigned long long)x19,(unsigned long long)x20,(unsigned long long)x21);
        if(g.cpu)uc_close(g.cpu);
    }
    fprintf(out,"],\"passed\":%s,\"loopGuestInstructions\":3000000,\"loopMs\":%.3f,\"loopMIPS\":%.3f,\"androidBooted\":false,\"winlatorExecuted\":false,\"guestGPUAccelerationTested\":false,\"gameplayQualified\":false,\"fpsQualified\":false}\n",
        failures?"false":"true",loop_ms,loop_ms>0?3000.0/loop_ms:0);
    return failures?1:0;
}
int pc_android_arm64_probe_path(const char *path) {
    FILE *out=fopen(path,"w");if(!out)return 2;
    int result=pc_android_arm64_probe(out);if(fclose(out))return 3;return result;
}
int pc_android_arm64_debugger_state(void) {
#ifdef __APPLE__
    int mib[]={CTL_KERN,KERN_PROC,KERN_PROC_PID,getpid()};
    struct kinfo_proc info;memset(&info,0,sizeof(info));size_t size=sizeof(info);
    if(sysctl(mib,4,&info,&size,NULL,0)||size!=sizeof(info))return -1;
    return (info.kp_proc.p_flag&P_TRACED)?1:0;
#else
    return -1;
#endif
}
#ifndef PC_ANDROID_ARM64_EMBEDDED
int main(void) {return pc_android_arm64_probe(stdout);}
#endif
