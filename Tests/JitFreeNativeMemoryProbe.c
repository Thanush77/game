// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeNativeMemoryProbe.h"
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <CommonCrypto/CommonDigest.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>

#define ORIGINAL_IMAGE_BYTES 3022848U
#define FUNCTION_BYTES 960U
static const uint8_t original_image_sha256[32]={
    0x6e,0xd5,0x8b,0xf2,0x35,0xfd,0x34,0xfb,0xba,0xf4,0xc5,0xa2,0xd9,0x9d,0xaa,0xdd,
    0x10,0x00,0xc7,0x08,0x41,0x2a,0x5e,0x67,0xda,0xc8,0x2c,0x75,0xa3,0x79,0xbb,0x71
};
static const uint32_t entries[PC_JF_NATIVE_MEMORY_OPERATIONS]={0x590f0,0x59410,0x597d0,0x598f0,0x59920};
// Reviewed contiguous function bodies, ending at the next original entry.
static const uint32_t lengths[PC_JF_NATIVE_MEMORY_OPERATIONS]={0x320,0x3c0,0xe0,0x30,0x30};
struct PCJitFreeNativeMemory {
    uc_engine *engine;
    uint64_t base;
    size_t maximum;
    uint8_t body[PC_JF_NATIVE_MEMORY_OPERATIONS][FUNCTION_BYTES];
    uint8_t *output, *rollback;
    uc_hook hooks[PC_JF_NATIVE_MEMORY_OPERATIONS];
    unsigned installed;
    PCJitFreeNativeMemoryStats stats;
};
static bool overlaps(uint64_t address,uint64_t bytes,uint64_t base,uint64_t length) {
    return bytes && length && address<base+length && base<address+bytes;
}
static bool checked_access(const uc_mem_region *regions,uint32_t count,uint64_t address,
                   uint64_t bytes,uint32_t permissions) {
    if(!bytes)return true;
    if(bytes>UINT64_MAX-address)return false;
    uint64_t limit=address+bytes,at=address;
    // uc_mem_regions need not be sorted and adjacent mappings may differ.
    while(at<limit) {
        uint64_t next=at;
        for(uint32_t i=0;i<count;i++) {
            const uc_mem_region *r=&regions[i];
            if((r->perms&permissions)!=permissions || r->begin>at || r->end<at)continue;
            uint64_t end=r->end==UINT64_MAX ? limit : r->end+1;
            if(end>next)next=end;
        }
        if(next==at)return false;
        at=next<limit?next:limit;
    }
    return true;
}
static int fallback(PCJitFreeNativeMemory *p,uint64_t *counter) {
    p->stats.fallbacks++;if(counter)(*counter)++;return 0;
}
PCJitFreeNativeMemory *pc_jf_native_memory_create(const PCJitFreePEImage *image,size_t maximum) {
    if(!image || !image->bytes || image->metadata.size!=ORIGINAL_IMAGE_BYTES ||
       image->metadata.machine!=0x8664 || image->metadata.preferred_base!=UINT64_C(0x170000000) ||
       !maximum || maximum>PC_JF_NATIVE_MEMORY_MAX_BYTES)return NULL;
    uint8_t hash[32];
    if(!CC_SHA256(image->bytes,ORIGINAL_IMAGE_BYTES,hash) || memcmp(hash,original_image_sha256,32))return NULL;
    PCJitFreeNativeMemory *p=calloc(1,sizeof(*p));if(!p)return NULL;
    p->maximum=maximum;p->output=malloc(maximum);p->rollback=malloc(maximum);
    if(!p->output || !p->rollback) { pc_jf_native_memory_destroy(p);return NULL; }
    for(unsigned i=0;i<PC_JF_NATIVE_MEMORY_OPERATIONS;i++) {
        if(!pc_jf_pe_access(&image->metadata,entries[i],lengths[i],UC_PROT_READ|UC_PROT_EXEC)) {
            pc_jf_native_memory_destroy(p);return NULL;
        }
        memcpy(p->body[i],image->bytes+entries[i],lengths[i]);
    }
    return p;
}
PCJitFreeNativeMemory *pc_jf_native_memory_create_peer(const PCJitFreeNativeMemory *source) {
    if(!source || !source->maximum || source->maximum>PC_JF_NATIVE_MEMORY_MAX_BYTES)return NULL;
    PCJitFreeNativeMemory *peer=calloc(1,sizeof(*peer));if(!peer)return NULL;
    peer->maximum=source->maximum;
    memcpy(peer->body,source->body,sizeof(peer->body));
    peer->output=malloc(peer->maximum);peer->rollback=malloc(peer->maximum);
    if(!peer->output || !peer->rollback) { pc_jf_native_memory_destroy(peer);return NULL; }
    return peer;
}
// Box64-style native library forwarding, with HALLOW's checked guest address
// space. These original Wine exports are leaf functions with no global state.
// Full-range preflight is conservative: a short match followed by an unreadable
// tail falls back, so the original routine retains its precise read/fault path.
static int compare_service(PCJitFreeNativeMemory *p,uc_engine *uc,uint64_t entry,unsigned operation) {
    uint64_t ip=0,sp=0,left=0,right=0,length=0,prior_rax=0,target=0,flags=0;
    if(uc_reg_read(uc,UC_X86_REG_RIP,&ip) || ip!=entry ||
       uc_reg_read(uc,UC_X86_REG_RSP,&sp) || uc_reg_read(uc,UC_X86_REG_RCX,&left) ||
       uc_reg_read(uc,UC_X86_REG_RDX,&right) || uc_reg_read(uc,UC_X86_REG_R8,&length) ||
       uc_reg_read(uc,UC_X86_REG_RAX,&prior_rax) || uc_reg_read(uc,UC_X86_REG_EFLAGS,&flags))return fallback(p,NULL);
    uint32_t pattern=(uint32_t)length;
    // RtlCompareMemory takes SIZE_T, whereas RtlCompareMemoryUlong takes its
    // SIZE_T length in RDX and the ULONG pattern in R8D; ignore trailing bytes.
    uint64_t bytes=operation==3 ? length : right&~UINT64_C(3);
    if(bytes>p->maximum)return fallback(p,&p->stats.size_fallbacks);
    if((sp&15)!=8 || (flags&(0x100U|0x400U)) || sp>UINT64_MAX-8 ||
       bytes>UINT64_MAX-left || (operation==3 && bytes>UINT64_MAX-right))
        return fallback(p,&p->stats.range_fallbacks);
    uint8_t current[FUNCTION_BYTES];
    if(!uc_blink_mapped(uc,sp,8,UC_PROT_READ) ||
       !uc_blink_mapped(uc,entry,lengths[operation],UC_PROT_READ|UC_PROT_EXEC) ||
       !uc_blink_mapped(uc,left,bytes,UC_PROT_READ) ||
       (operation==3 && !uc_blink_mapped(uc,right,bytes,UC_PROT_READ)) ||
       uc_mem_read(uc,sp,&target,8) || !uc_blink_mapped(uc,target,1,UC_PROT_EXEC))
        return fallback(p,&p->stats.range_fallbacks);
    if(uc_mem_read(uc,entry,current,lengths[operation]) ||
       memcmp(current,p->body[operation],lengths[operation]))return fallback(p,&p->stats.identity_fallbacks);
    if(bytes && (uc_mem_read(uc,left,p->output,bytes) ||
       (operation==3 && uc_mem_read(uc,right,p->rollback,bytes))))return fallback(p,&p->stats.range_fallbacks);
    uint64_t result=0;
    if(operation==3) {
        // Skip equal chunks with the platform's native implementation, then
        // find the precise byte prefix. memcmp's sign is NOT this API's result.
        while(bytes-result>=32 && !memcmp(p->output+result,p->rollback+result,32))result+=32;
        while(result<bytes && p->output[result]==p->rollback[result])result++;
    } else {
        while(result<bytes) {
            uint32_t word;memcpy(&word,p->output+result,4);
            if(word!=pattern)break;
            result+=4;
        }
    }
    uint64_t next_sp=sp+8;
    if(uc_reg_write(uc,UC_X86_REG_RAX,&result) || uc_reg_write(uc,UC_X86_REG_RSP,&next_sp) ||
       uc_reg_write(uc,UC_X86_REG_RIP,&target)) {
        // Unexpected backend failure: restore what can be restored and stop;
        // never resume original code over a partially published native return.
        int failed=uc_reg_write(uc,UC_X86_REG_RAX,&prior_rax)!=UC_ERR_OK;
        failed|=uc_reg_write(uc,UC_X86_REG_RSP,&sp)!=UC_ERR_OK;
        failed|=uc_reg_write(uc,UC_X86_REG_RIP,&ip)!=UC_ERR_OK;
        (void)failed;p->stats.failures++;uc_emu_stop(uc);return -1;
    }
    p->stats.calls[operation]++;p->stats.bytes[operation]+=bytes;return 1;
}
int pc_jf_native_memory_try(PCJitFreeNativeMemory *p,uc_engine *uc,uint64_t entry) {
    if(!p || !uc || p->engine!=uc)return 0;
    unsigned operation=PC_JF_NATIVE_MEMORY_OPERATIONS;
    for(unsigned i=0;i<PC_JF_NATIVE_MEMORY_OPERATIONS;i++)if(entry==p->base+entries[i])operation=i;
    if(operation==PC_JF_NATIVE_MEMORY_OPERATIONS)return 0;
    if(operation>=3)return compare_service(p,uc,entry,operation);
    uint64_t ip=0,sp=0,destination=0,source=0,bytes=0,prior_rax=0,target=0,flags=0;
    if(uc_reg_read(uc,UC_X86_REG_RIP,&ip) || ip!=entry ||
       uc_reg_read(uc,UC_X86_REG_RSP,&sp) || uc_reg_read(uc,UC_X86_REG_RCX,&destination) ||
       uc_reg_read(uc,UC_X86_REG_RDX,&source) || uc_reg_read(uc,UC_X86_REG_R8,&bytes) ||
       uc_reg_read(uc,UC_X86_REG_RAX,&prior_rax) || uc_reg_read(uc,UC_X86_REG_EFLAGS,&flags))return fallback(p,NULL);
    if(bytes>p->maximum)return fallback(p,&p->stats.size_fallbacks);
    if((sp&15)!=8 || (flags&(0x100U|0x400U)) || sp<32 || sp>UINT64_MAX-40 ||
       bytes>UINT64_MAX-destination || (operation!=2 && bytes>UINT64_MAX-source))
        return fallback(p,&p->stats.range_fallbacks);
    // memcpy has no overlap contract. Even if this particular original Wine
    // implementation tolerates an overlapping call, leave it to the original
    // interpreter rather than imposing memmove snapshot semantics on it.
    if(operation==0 && overlaps(destination,bytes,source,bytes))
        return fallback(p,&p->stats.range_fallbacks);
    // Per-call page checks: building the full region list here was about 1%
    // of all phone CPU time during GTA's intro.
    bool valid=uc_blink_mapped(uc,sp-32,72,UC_PROT_READ|UC_PROT_WRITE) &&
        uc_blink_mapped(uc,entry,lengths[operation],UC_PROT_READ|UC_PROT_EXEC) &&
        uc_blink_mapped(uc,destination,bytes,UC_PROT_READ|UC_PROT_WRITE) &&
        (operation==2 || uc_blink_mapped(uc,source,bytes,UC_PROT_READ)) &&
        !overlaps(destination,bytes,sp-32,72) &&
        (operation==2 || !overlaps(source,bytes,sp-32,72)) &&
        !overlaps(destination,bytes,p->base,ORIGINAL_IMAGE_BYTES);
    uint8_t current[FUNCTION_BYTES];
    if(valid) {
        if(uc_mem_read(uc,entry,current,lengths[operation]))valid=false;
        else if(memcmp(current,p->body[operation],lengths[operation])) {
            return fallback(p,&p->stats.identity_fallbacks);
        }
    }
    if(valid && !uc_mem_read(uc,sp,&target,8))valid=uc_blink_mapped(uc,target,1,UC_PROT_EXEC);
    else valid=false;
    if(!valid)return fallback(p,&p->stats.range_fallbacks);
    // Snapshot complete output and input before changing even one guest byte.
    // This also resolves all backing pages before the write in the checked
    // Blink adapter. Snapshot semantics preserve original memmove overlap.
    if(bytes && (uc_mem_read(uc,destination,p->rollback,bytes) ||
       (operation!=2 && uc_mem_read(uc,source,p->output,bytes))))return fallback(p,&p->stats.range_fallbacks);
    if(operation==2)memset(p->output,(uint8_t)source,(size_t)bytes);
    uint64_t new_sp=sp+8;
    if((bytes && uc_mem_write(uc,destination,p->output,bytes)) ||
       uc_reg_write(uc,UC_X86_REG_RAX,&destination) || uc_reg_write(uc,UC_X86_REG_RSP,&new_sp) ||
       uc_reg_write(uc,UC_X86_REG_RIP,&target)) {
        // A backend failure after preflight is exceptional. Rollback is
        // checked, and the run is terminal rather than pretending the native
        // operation succeeded or retrying original code over partial state.
        int failed=bytes && uc_mem_write(uc,destination,p->rollback,bytes);
        failed|=uc_reg_write(uc,UC_X86_REG_RAX,&prior_rax)!=UC_ERR_OK;
        failed|=uc_reg_write(uc,UC_X86_REG_RSP,&sp)!=UC_ERR_OK;
        failed|=uc_reg_write(uc,UC_X86_REG_RIP,&ip)!=UC_ERR_OK;
        (void)failed;p->stats.failures++;uc_emu_stop(uc);return -1;
    }
    p->stats.calls[operation]++;p->stats.bytes[operation]+=bytes;return 1;
}
static void native_hook(uc_engine *uc,uint64_t at,uint32_t size,void *opaque) {
    (void)size;(void)pc_jf_native_memory_try(opaque,uc,at);
}
uc_err pc_jf_native_memory_attach(PCJitFreeNativeMemory *p,uc_engine *uc,uint64_t base) {
    if(!p || !uc || p->engine || !base || base>UINT64_MAX-ORIGINAL_IMAGE_BYTES)return UC_ERR_ARG;
    uc_mem_region *regions=NULL;uint32_t count=0;
    uc_err e=uc_mem_regions(uc,&regions,&count);if(e)return e;
    bool valid=true;uint8_t current[FUNCTION_BYTES];
    for(unsigned i=0;i<PC_JF_NATIVE_MEMORY_OPERATIONS && valid;i++)valid=checked_access(regions,count,base+entries[i],lengths[i],UC_PROT_READ|UC_PROT_EXEC) &&
        !uc_mem_read(uc,base+entries[i],current,lengths[i]) && !memcmp(current,p->body[i],lengths[i]);
    uc_free(regions);if(!valid)return UC_ERR_ARG;
    p->engine=uc;p->base=base;
    for(unsigned i=0;i<PC_JF_NATIVE_MEMORY_OPERATIONS;i++) {
        e=uc_hook_add(uc,&p->hooks[i],UC_HOOK_CODE,(void *)native_hook,p,base+entries[i],base+entries[i]);
        if(e) { (void)pc_jf_native_memory_detach(p);return e; }
        p->installed++;
    }
    return UC_ERR_OK;
}
uc_err pc_jf_native_memory_detach(PCJitFreeNativeMemory *p) {
    if(!p)return UC_ERR_ARG;
    uc_err first=UC_ERR_OK;
    for(unsigned i=0;i<PC_JF_NATIVE_MEMORY_OPERATIONS;i++)if(p->hooks[i]) {
        uc_err e=uc_hook_del(p->engine,p->hooks[i]);
        if(e) { if(!first)first=e; }
        else { p->hooks[i]=0;p->installed--; }
    }
    if(!p->installed) { p->engine=NULL;p->base=0; }
    return first;
}
int pc_jf_native_memory_attached_to(const PCJitFreeNativeMemory *p,const uc_engine *uc) {
    return p && uc && p->engine==uc;
}
void pc_jf_native_memory_stats(const PCJitFreeNativeMemory *p,PCJitFreeNativeMemoryStats *stats) {
    if(stats) { if(p)*stats=p->stats;else memset(stats,0,sizeof(*stats)); }
}
void pc_jf_native_memory_destroy(PCJitFreeNativeMemory *p) {
    if(p) {
        if(p->engine && pc_jf_native_memory_detach(p)) { p->stats.failures++;return; }
        free(p->output);free(p->rollback);free(p);
    }
}
