// SPDX-License-Identifier: GPL-2.0-or-later
// Actual original Wine NTDLL differential tests through the selected UC API
// backend. No hand-written substitute is used as the CPU oracle.
#include "JitFreeNativeMemoryProbe.h"
#include <unicorn/x86.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <stdbool.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#define STACK UINT64_C(0x70000000)
#define STACK_BYTES 65536U
#define GATE UINT64_C(0x71000000)
#define DATA UINT64_C(0x72000000)
#define DATA_BYTES (2U*PC_JF_NATIVE_MEMORY_MAX_BYTES+16384U)
#define SP (STACK+STACK_BYTES-40)
static unsigned checks,differentials,fallbacks;
static const uint32_t entries[3]={0x590f0,0x59410,0x597d0};
static const int gprs[]={UC_X86_REG_RAX,UC_X86_REG_RBX,UC_X86_REG_RCX,UC_X86_REG_RDX,
    UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_RBP,UC_X86_REG_RSP,UC_X86_REG_R8,UC_X86_REG_R9,
    UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15,
    UC_X86_REG_RIP,UC_X86_REG_EFLAGS};
static const int nonvolatiles[]={UC_X86_REG_RBX,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,
    UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15};
static void check(int yes,const char *name) {
    if(!yes) { fprintf(stderr,"FAILED: %s\n",name);exit(1); }checks++;
}
static void ok(uc_err e,const char *name) { check(e==UC_ERR_OK,name); }
static void put(uc_engine *uc,int r,uint64_t value) { ok(uc_reg_write(uc,r,&value),"write GPR"); }
static uint64_t get(uc_engine *uc,int r) { uint64_t value=0;ok(uc_reg_read(uc,r,&value),"read GPR");return value; }
static uc_engine *engine(const PCJitFreePEImage *image) {
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc),"create genuine interpreter");
    ok(uc_mem_map(uc,image->metadata.preferred_base,image->metadata.size,UC_PROT_READ|UC_PROT_EXEC),"map original NTDLL as guest data");
    ok(uc_mem_write(uc,image->metadata.preferred_base,image->bytes,image->metadata.size),"original mapped bytes");
    ok(uc_mem_map(uc,STACK,STACK_BYTES,UC_PROT_READ|UC_PROT_WRITE),"map stack");
    ok(uc_mem_map(uc,GATE,4096,UC_PROT_READ|UC_PROT_EXEC),"map return sentinel");
    ok(uc_mem_map(uc,DATA,DATA_BYTES,UC_PROT_READ|UC_PROT_WRITE),"map data");return uc;
}
static void state(uc_engine *uc,uint64_t entry,uint64_t destination,uint64_t source,uint64_t bytes,
                  const uint8_t *data) {
    ok(uc_mem_protect(uc,DATA,DATA_BYTES,UC_PROT_READ|UC_PROT_WRITE),"restore data permission");
    ok(uc_mem_write(uc,DATA,data,DATA_BYTES),"initialize full input and canaries");
    uint8_t stack[STACK_BYTES];memset(stack,0x6d,sizeof(stack));
    ok(uc_mem_write(uc,STACK,stack,sizeof(stack)),"initialize stack canaries");
    for(unsigned i=0;i<sizeof(gprs)/sizeof(gprs[0]);i++)put(uc,gprs[i],UINT64_C(0xa5b6000012340000)+i);
    for(unsigned i=0;i<16;i++) {
        uint8_t xmm[16];for(unsigned k=0;k<16;k++)xmm[k]=(uint8_t)(i*17+k);
        ok(uc_reg_write(uc,UC_X86_REG_XMM0+i,xmm),"initialize full XMM state");
    }
    uint32_t mxcsr=0x1f80;uint16_t cw=0x37f;
    ok(uc_reg_write(uc,UC_X86_REG_MXCSR,&mxcsr),"initialize MXCSR");
    ok(uc_reg_write(uc,UC_X86_REG_FPCW,&cw),"initialize x87 control");
    put(uc,UC_X86_REG_EFLAGS,0x2d7);put(uc,UC_X86_REG_RSP,SP);put(uc,UC_X86_REG_RIP,entry);
    put(uc,UC_X86_REG_RCX,destination);put(uc,UC_X86_REG_RDX,source);put(uc,UC_X86_REG_R8,bytes);
    ok(uc_mem_write(uc,SP,&(uint64_t){GATE},8),"Win64 return address");
}
static void differential(uc_engine *original,uc_engine *hybrid,PCJitFreeNativeMemory *native,
                         uint64_t base,unsigned operation,uint64_t destination,uint64_t source,
                         size_t bytes,const uint8_t *data,bool read_only_source) {
    uint64_t entry=base+entries[operation];
    state(original,entry,destination,source,bytes,data);state(hybrid,entry,destination,source,bytes,data);
    if(read_only_source) {
        ok(uc_mem_protect(original,DATA+4096,4096,UC_PROT_READ),"original read-only source");
        ok(uc_mem_protect(hybrid,DATA+4096,4096,UC_PROT_READ),"native read-only source");
    }
    uint64_t saved[8];for(unsigned i=0;i<8;i++)saved[i]=get(original,nonvolatiles[i]);
    PCJitFreeNativeMemoryStats before,after;pc_jf_native_memory_stats(native,&before);
    ok(uc_emu_start(original,entry,GATE,5000000,5000000),"execute unchanged original NTDLL");
    ok(uc_emu_start(hybrid,entry,GATE,5000000,5000000),"execute native specialization hook");
    pc_jf_native_memory_stats(native,&after);
    check(after.calls[operation]==before.calls[operation]+1,"one exact-export native call");
    check(after.bytes[operation]==before.bytes[operation]+bytes,"native byte accounting");
    check(after.failures==0,"no native backend failure");
    check(get(original,UC_X86_REG_RAX)==destination && get(hybrid,UC_X86_REG_RAX)==destination,"original and native return destination");
    check(get(original,UC_X86_REG_RSP)==SP+8 && get(hybrid,UC_X86_REG_RSP)==SP+8,"exact one-address Win64 stack pop");
    check(get(original,UC_X86_REG_RIP)==GATE && get(hybrid,UC_X86_REG_RIP)==GATE,"exact return target");
    for(unsigned i=0;i<8;i++)check(get(original,nonvolatiles[i])==saved[i] && get(hybrid,nonvolatiles[i])==saved[i],"all nonvolatile GPRs preserved");
    for(unsigned i=6;i<16;i++) {
        uint8_t a[16],b[16],expected[16];for(unsigned k=0;k<16;k++)expected[k]=(uint8_t)(i*17+k);
        ok(uc_reg_read(original,UC_X86_REG_XMM0+i,a),"original nonvolatile XMM");
        ok(uc_reg_read(hybrid,UC_X86_REG_XMM0+i,b),"native nonvolatile XMM");
        check(!memcmp(a,b,16)&&!memcmp(a,expected,16),"nonvolatile XMM matches original");
    }
    uint32_t a_mx=0,b_mx=0;uint16_t a_cw=0,b_cw=0;
    ok(uc_reg_read(original,UC_X86_REG_MXCSR,&a_mx),"original MXCSR");ok(uc_reg_read(hybrid,UC_X86_REG_MXCSR,&b_mx),"native MXCSR");
    ok(uc_reg_read(original,UC_X86_REG_FPCW,&a_cw),"original FPCW");ok(uc_reg_read(hybrid,UC_X86_REG_FPCW,&b_cw),"native FPCW");
    check((a_mx&0xffc0U)==(b_mx&0xffc0U) && a_cw==b_cw,"nonvolatile floating-point control state");
    uint8_t *a=malloc(DATA_BYTES),*b=malloc(DATA_BYTES);check(a&&b,"comparison snapshots");
    ok(uc_mem_read(original,DATA,a,DATA_BYTES),"full original output");ok(uc_mem_read(hybrid,DATA,b,DATA_BYTES),"full native output");
    check(!memcmp(a,b,DATA_BYTES),"every byte and surrounding canary matches original");free(a);free(b);
    // Stack slots used by the original implementation are caller-clobberable;
    // compare the return slot/home area and canaries outside the callee frame.
    uint8_t a_stack[STACK_BYTES],b_stack[STACK_BYTES];
    ok(uc_mem_read(original,STACK,a_stack,sizeof(a_stack)),"original stack snapshot");
    ok(uc_mem_read(hybrid,STACK,b_stack,sizeof(b_stack)),"native stack snapshot");
    check(!memcmp(a_stack,b_stack,(size_t)(SP-32-STACK)),"stack below conservative callee frame untouched");
    check(!memcmp(a_stack+(SP-STACK),b_stack+(SP-STACK),40),"return slot and caller home area identical");
    differentials++;
}
static void unchanged_fallback(uc_engine *uc,PCJitFreeNativeMemory *native,uint64_t entry) {
    uint64_t saved[sizeof(gprs)/sizeof(gprs[0])];
    uint8_t xmm[16][16],after_xmm[16];
    for(unsigned i=0;i<sizeof(gprs)/sizeof(gprs[0]);i++)saved[i]=get(uc,gprs[i]);
    for(unsigned i=0;i<16;i++)ok(uc_reg_read(uc,UC_X86_REG_XMM0+i,xmm[i]),"fallback XMM snapshot");
    uint8_t *before=malloc(DATA_BYTES),*after=malloc(DATA_BYTES);check(before&&after,"fallback snapshots");
    uint8_t stack_before[STACK_BYTES],stack_after[STACK_BYTES];
    ok(uc_mem_read(uc,DATA,before,DATA_BYTES),"fallback full memory snapshot");
    ok(uc_mem_read(uc,STACK,stack_before,STACK_BYTES),"fallback full stack snapshot");
    check(pc_jf_native_memory_try(native,uc,entry)==0,"checked fallback selected");
    for(unsigned i=0;i<sizeof(gprs)/sizeof(gprs[0]);i++)check(get(uc,gprs[i])==saved[i],"fallback all GPRs flags and IP untouched");
    for(unsigned i=0;i<16;i++) {
        ok(uc_reg_read(uc,UC_X86_REG_XMM0+i,after_xmm),"fallback XMM unchanged read");
        check(!memcmp(xmm[i],after_xmm,16),"fallback every XMM unchanged");
    }
    ok(uc_mem_read(uc,DATA,after,DATA_BYTES),"fallback output snapshot");
    ok(uc_mem_read(uc,STACK,stack_after,STACK_BYTES),"fallback stack after");
    check(!memcmp(before,after,DATA_BYTES)&&!memcmp(stack_before,stack_after,STACK_BYTES),"fallback memory and stack entirely unchanged");
    free(before);free(after);fallbacks++;
}
static void compare_differential(uc_engine *original,uc_engine *hybrid,PCJitFreeNativeMemory *native,
        uint64_t base,unsigned operation,uint64_t left,uint64_t second,uint64_t third,
        uint64_t expected,uint64_t bytes,const uint8_t *data,bool read_only) {
    uint64_t entry=base+(operation==3 ? 0x598f0U : 0x59920U);
    state(original,entry,left,second,third,data);state(hybrid,entry,left,second,third,data);
    if(read_only) {
        ok(uc_mem_protect(original,DATA,DATA_BYTES,UC_PROT_READ),"original compare read-only input");
        ok(uc_mem_protect(hybrid,DATA,DATA_BYTES,UC_PROT_READ),"native compare read-only input");
    }
    uint64_t saved[8];for(unsigned i=0;i<8;i++)saved[i]=get(original,nonvolatiles[i]);
    PCJitFreeNativeMemoryStats before,after;pc_jf_native_memory_stats(native,&before);
    ok(uc_emu_start(original,entry,GATE,5000000,5000000),"unchanged Wine comparison executes");
    ok(uc_emu_start(hybrid,entry,GATE,5000000,5000000),"native Wine comparison executes");
    pc_jf_native_memory_stats(native,&after);
    check(get(original,UC_X86_REG_RAX)==expected && get(hybrid,UC_X86_REG_RAX)==expected,"exact equal-prefix length, not memcmp sign");
    check(after.calls[operation]==before.calls[operation]+1 && after.bytes[operation]==before.bytes[operation]+bytes,"native comparison really dispatched");
    check(get(hybrid,UC_X86_REG_RSP)==SP+8 && get(hybrid,UC_X86_REG_RIP)==GATE,"native comparison Win64 return");
    for(unsigned i=0;i<8;i++)check(get(hybrid,nonvolatiles[i])==saved[i] && get(original,nonvolatiles[i])==saved[i],"comparison preserves nonvolatile register");
    for(unsigned i=6;i<16;i++) {
        uint8_t a[16],b[16];ok(uc_reg_read(original,UC_X86_REG_XMM0+i,a),"original comparison nonvolatile XMM");
        ok(uc_reg_read(hybrid,UC_X86_REG_XMM0+i,b),"native comparison nonvolatile XMM");
        check(!memcmp(a,b,16),"comparison preserves nonvolatile XMM");
    }
    uint8_t *after_data=malloc(DATA_BYTES);check(after_data!=NULL,"comparison canary snapshot");
    ok(uc_mem_read(hybrid,DATA,after_data,DATA_BYTES),"native comparison full data snapshot");
    check(!memcmp(data,after_data,DATA_BYTES),"comparison never changes source bytes or canaries");free(after_data);
    differentials++;
}
static void compare_suite(uc_engine *original,uc_engine *hybrid,PCJitFreeNativeMemory *native,uint64_t base,const uint8_t *data) {
    uint8_t *input=malloc(DATA_BYTES);check(input!=NULL,"comparison fixture allocation");
    const unsigned sizes[]={0,1,3,4,7,31,32,33,63,64,4095,4096,4097,65536,PC_JF_NATIVE_MEMORY_MAX_BYTES};
    uint64_t left=DATA+4090,right=DATA+PC_JF_NATIVE_MEMORY_MAX_BYTES+4093;
    for(unsigned i=0;i<sizeof(sizes)/sizeof(sizes[0]);i++) {
        unsigned n=sizes[i];
        for(unsigned variant=0;variant<(n ? 4U : 1U);variant++) {
            memcpy(input,data,DATA_BYTES);memmove(input+(right-DATA),input+(left-DATA),n);
            unsigned expected=n;
            if(variant) { expected=variant==1 ? 0 : variant==2 ? n/2 : n-1;input[right-DATA+expected]^=0x80; }
            compare_differential(original,hybrid,native,base,3,left,right,n,expected,n,input,i%2==0);
        }
        // Same buffer and partially overlapping sources have no write alias.
        compare_differential(original,hybrid,native,base,3,left,left,n,n,n,data,true);
        unsigned full=n&~3U;uint32_t pattern=UINT32_C(0x91a7b3d5);
        for(unsigned variant=0;variant<(full ? 4U : 1U);variant++) {
            memcpy(input,data,DATA_BYTES);
            for(unsigned j=0;j<full;j+=4)memcpy(input+(left-DATA)+j,&pattern,4);
            unsigned expected=full;
            if(variant) { expected=variant==1 ? 0 : variant==2 ? (full/8)*4 : full-4;input[left-DATA+expected+3]^=1; }
            // Garbage in R8's high half must not extend an ULONG pattern.
            compare_differential(original,hybrid,native,base,4,left,n,UINT64_C(0xabcdef1200000000)|pattern,
                expected,full,input,i%2!=0);
        }
    }
    memset(input,0x42,DATA_BYTES);
    compare_differential(original,hybrid,native,base,3,left,left+1,4097,4097,4097,input,true);
    // Zero reads accept invalid data addresses; ignored Ulong tail never reads.
    compare_differential(original,hybrid,native,base,3,UINT64_MAX,UINT64_MAX,0,0,0,data,false);
    compare_differential(original,hybrid,native,base,4,UINT64_MAX,3,UINT64_MAX,0,0,data,false);
    for(unsigned operation=3;operation<5;operation++) {
        uint64_t entry=base+(operation==3 ? 0x598f0U : 0x59920U);
        for(unsigned test=0;test<9;test++) {
            state(hybrid,entry,left,operation==3 ? right : 64,operation==3 ? 64 : 0x42,data);
            if(test==0)put(hybrid,operation==3 ? UC_X86_REG_R8 : UC_X86_REG_RDX,PC_JF_NATIVE_MEMORY_MAX_BYTES+4);
            if(test==1)put(hybrid,UC_X86_REG_RCX,UINT64_MAX-7);
            if(test==2)ok(uc_mem_protect(hybrid,DATA+4096,4096,UC_PROT_NONE),"comparison denied tail preflight");
            if(test==3)put(hybrid,UC_X86_REG_RSP,SP-1);
            if(test==4)put(hybrid,UC_X86_REG_EFLAGS,0x302);
            if(test==5)ok(uc_mem_write(hybrid,SP,&(uint64_t){DATA},8),"comparison non-executable return");
            if(test==6)put(hybrid,UC_X86_REG_RCX,DATA+DATA_BYTES-8);
            if(test==7)put(hybrid,operation==3 ? UC_X86_REG_RDX : UC_X86_REG_RCX,UINT64_MAX-7);
            uint8_t changed=0;
            if(test==8) {
                ok(uc_mem_read(hybrid,entry,&changed,1),"comparison original byte");uint8_t modified=changed^1;
                ok(uc_mem_write(hybrid,entry,&modified,1),"comparison code mutation");
            }
            unchanged_fallback(hybrid,native,entry);
            if(test==8)ok(uc_mem_write(hybrid,entry,&changed,1),"comparison code restored");
        }
    }
    free(input);
}
int main(int argc,char **argv) {
    if(argc!=2) { fprintf(stderr,"usage: native-memory-tests original-amd64-ntdll.dll\n");return 2; }
    int fd=open(argv[1],O_RDONLY|O_NOFOLLOW|O_CLOEXEC);struct stat st;PCJitFreePEImage *image=NULL;
    check(fd>=0&&!fstat(fd,&st),"open original fixture read-only");
    check(pc_jf_pe_read(fd,(uint64_t)st.st_size,&image)==0,"strict real AMD64 PE reader");close(fd);
    PCJitFreeNativeMemory *native=pc_jf_native_memory_create(image,PC_JF_NATIVE_MEMORY_MAX_BYTES);check(native!=NULL,"complete original NTDLL identity pin");
    image->bytes[0x590f0]^=1;check(pc_jf_native_memory_create(image,4096)==NULL,"modified original input rejected");image->bytes[0x590f0]^=1;
    check(pc_jf_native_memory_create(image,PC_JF_NATIVE_MEMORY_MAX_BYTES+1)==NULL,"oversize native scratch policy rejected");
    uc_engine *original=engine(image),*hybrid=engine(image);uint64_t base=image->metadata.preferred_base;
    ok(pc_jf_native_memory_attach(native,hybrid,base),"exact pinned-export hooks attach");
    check(pc_jf_native_memory_attach(native,hybrid,base)==UC_ERR_ARG,"duplicate attachment rejected");
    check(pc_jf_native_memory_attached_to(native,hybrid),"helper owns only original attached engine A");
    check(!pc_jf_native_memory_attached_to(native,original),"helper does not own another engine B");
    check(pc_jf_native_memory_attach(native,original,base)==UC_ERR_ARG,"cross-engine attachment rejected");
    check(!pc_jf_native_memory_attached_to(native,original)&&pc_jf_native_memory_attached_to(native,hybrid),
          "rejected engine B cannot take engine A hook ownership");
    check(!pc_jf_native_memory_attached_to(native,NULL)&&!pc_jf_native_memory_attached_to(NULL,hybrid),
          "null identity queries reject");
    uint8_t *data=malloc(DATA_BYTES);check(data!=NULL,"deterministic fixture data");
    uint32_t random=0x94c3b213U;
    for(size_t i=0;i<DATA_BYTES;i++) { random^=random<<13;random^=random>>17;random^=random<<5;data[i]=(uint8_t)random; }
    check(!pc_jf_native_memory_create_peer(NULL),"missing native helper peer source rejects");
    PCJitFreeNativeMemoryStats source_before,source_after,peer_stats;
    pc_jf_native_memory_stats(native,&source_before);
    PCJitFreeNativeMemory *peer=pc_jf_native_memory_create_peer(native);check(peer!=NULL,"attached source creates an independent native helper");
    uc_engine *child=engine(image);
    pc_jf_native_memory_stats(peer,&peer_stats);
    check(!peer_stats.calls[0] && !peer_stats.calls[1] && !peer_stats.calls[2] && !peer_stats.fallbacks,"peer counters begin empty");
    ok(pc_jf_native_memory_attach(peer,child,base),"peer attaches independently while parent remains attached");
    differential(original,child,peer,base,0,DATA+PC_JF_NATIVE_MEMORY_MAX_BYTES+4093,DATA+4090,4096,data,false);
    compare_differential(original,child,peer,base,3,DATA+4090,DATA+4090,4097,4097,4097,data,true);
    compare_differential(original,child,peer,base,4,UINT64_MAX,3,UINT64_MAX,0,0,data,false);
    pc_jf_native_memory_stats(native,&source_after);
    check(!memcmp(&source_before,&source_after,sizeof(source_before)),"child native calls do not change parent counters");
    check(pc_jf_native_memory_attached_to(native,hybrid) && pc_jf_native_memory_attached_to(peer,child) &&
        !pc_jf_native_memory_attached_to(peer,hybrid),"each helper retains one distinct engine identity");
    ok(pc_jf_native_memory_detach(peer),"detach child hooks independently");pc_jf_native_memory_destroy(peer);
    ok(uc_close(child),"close child engine after owned helper cleanup");
    check(pc_jf_native_memory_attached_to(native,hybrid),"child cleanup leaves parent hooks attached");
    const size_t sizes[]={0,1,7,8,15,16,31,32,63,64,127,128,255,4095,4096,4097,65536,131072,PC_JF_NATIVE_MEMORY_MAX_BYTES};
    for(unsigned operation=0;operation<3;operation++)for(unsigned i=0;i<sizeof(sizes)/sizeof(sizes[0]);i++) {
        uint64_t source=operation==2 ? UINT64_C(0xa123456789abcd34) : DATA+4090;
        differential(original,hybrid,native,base,operation,DATA+PC_JF_NATIVE_MEMORY_MAX_BYTES+4093,source,sizes[i],data,false);
    }
    const int offsets[]={-4090,-15,-1,0,1,15,4090};
    for(unsigned i=0;i<sizeof(offsets)/sizeof(offsets[0]);i++)
        differential(original,hybrid,native,base,1,DATA+16384+offsets[i],DATA+16384,8193,data,false);
    // Adjacent ranges are supported memcpy cases; overlapping ranges below
    // must preserve state and return to the interpreter unchanged.
    differential(original,hybrid,native,base,0,DATA+16384-8193,DATA+16384,8193,data,false);
    differential(original,hybrid,native,base,0,DATA+16384+8193,DATA+16384,8193,data,false);
    for(unsigned operation=0;operation<2;operation++)
        differential(original,hybrid,native,base,operation,DATA+16384,DATA+4096,4096,data,true);
    for(unsigned operation=0;operation<3;operation++)
        differential(original,hybrid,native,base,operation,UINT64_C(0x1234567812345678),UINT64_MAX,0,data,false);
    for(unsigned i=0;i<sizeof(offsets)/sizeof(offsets[0]);i++) {
        uint64_t memcpy_entry=base+entries[0];
        state(hybrid,memcpy_entry,DATA+16384+offsets[i],DATA+16384,8193,data);
        unchanged_fallback(hybrid,native,memcpy_entry);
    }
    uint64_t entry=base+entries[1];
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);put(hybrid,UC_X86_REG_R8,PC_JF_NATIVE_MEMORY_MAX_BYTES+1);unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);put(hybrid,UC_X86_REG_RDX,UINT64_MAX-8);unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);put(hybrid,UC_X86_REG_RCX,UINT64_MAX-8);unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);put(hybrid,UC_X86_REG_RSP,SP-1);unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);put(hybrid,UC_X86_REG_EFLAGS,0x602);unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);put(hybrid,UC_X86_REG_EFLAGS,0x302);unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);put(hybrid,UC_X86_REG_RCX,SP);unchanged_fallback(hybrid,native,entry);
    state(hybrid,base+entries[0],SP-32,DATA+4090,32,data);unchanged_fallback(hybrid,native,base+entries[0]);
    state(hybrid,base+entries[0],DATA+8192,SP-32,32,data);unchanged_fallback(hybrid,native,base+entries[0]);
    state(hybrid,entry,DATA+8192,SP+8,32,data);unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);ok(uc_mem_write(hybrid,SP,&(uint64_t){DATA},8),"non-executable return");unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);ok(uc_mem_protect(hybrid,DATA+4096,4096,UC_PROT_NONE),"deny source tail");unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);ok(uc_mem_protect(hybrid,DATA+8192,4096,UC_PROT_READ),"read-only destination");unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+DATA_BYTES-8,32,data);unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+DATA_BYTES-8,DATA+4090,32,data);unchanged_fallback(hybrid,native,entry);
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);
    uint8_t changed=image->bytes[entries[1]+900]^1;ok(uc_mem_write(hybrid,entry+900,&changed,1),"modify later function body");unchanged_fallback(hybrid,native,entry);
    ok(uc_mem_write(hybrid,entry+900,image->bytes+entries[1]+900,1),"restore original body");
    state(hybrid,entry,DATA+8192,DATA+4090,32,data);
    ok(pc_jf_native_memory_detach(native),"remove all hooks");
    check(!pc_jf_native_memory_attached_to(native,hybrid),"successful detach clears engine ownership");
    PCJitFreeNativeMemoryStats before,after;pc_jf_native_memory_stats(native,&before);
    ok(uc_emu_start(hybrid,entry,GATE,5000000,5000000),"detached path really interprets original routine");
    pc_jf_native_memory_stats(native,&after);check(after.calls[1]==before.calls[1],"detach leaves no native dispatch");
    ok(pc_jf_native_memory_attach(native,hybrid,base),"reattach after original fallback execution");
    compare_suite(original,hybrid,native,base,data);
    pc_jf_native_memory_stats(native,&after);
    check(after.failures==0 && after.fallbacks==fallbacks,"all rejected cases fell back without terminal failure");
    ok(pc_jf_native_memory_detach(native),"final detach before engine close");
    pc_jf_native_memory_destroy(native);ok(uc_close(original),"close original interpreter");ok(uc_close(hybrid),"close hybrid interpreter");
    pc_jf_pe_destroy(image);free(data);
    printf("{\"passed\":true,\"checks\":%u,\"originalNtdllDifferentialCases\":%u,\"unchangedFallbackCases\":%u,"
        "\"crossEngineAttachmentRejected\":true,"
        "\"gtaVTested\":false,\"standaloneGta60SecondsQualified\":false,\"scope\":\"Exact original NTDLL native-memory ABI candidate only\"}\n",checks,differentials,fallbacks);
    return 0;
}
