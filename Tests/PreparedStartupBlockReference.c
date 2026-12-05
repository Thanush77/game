/* Original x86 diagnostic only. No product interpreter, checkpoint restore,
 * arithmetic shortcut, unknown API success, or changed-code execution. */
#include <unicorn/unicorn.h>
#include <unicorn/x86.h>
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { uint64_t address;unsigned bytes,readable;uint8_t data[384]; } Window;
typedef struct { uint64_t instructions,api_calls,ip,registers[16];uint32_t flags;Window stack,probes[8]; } Sample;
typedef struct {
    uint64_t target,ip,arguments[4],rax_before,rax_after;
    uint32_t error_before,error_after;unsigned protect;Window before,after;
} Call;
typedef struct { uint32_t rva,function; } Import;
typedef struct { uint32_t rva,bytes,permissions; } Section;
typedef struct { uint32_t rva;uint8_t bytes,supported; } Operation;
#include "block-reference-config.h"

static const int regs[16]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
    UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,
    UC_X86_REG_R8,UC_X86_REG_R9,UC_X86_REG_R10,UC_X86_REG_R11,
    UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15};
static uc_engine *engine;
static uint8_t *original,*dirty;
static uint64_t instructions,blocks,previous_pc,pending_address,pending_count,pending_last;
static uint64_t instruction_limit=UINT64_C(1600000000),next_progress=UINT64_C(250000000);
static unsigned call_index,event_index,checked_windows,negative;
static const char *failure="";
static uint64_t where,wanted,actual;
static int prefix_reached,changed_reached,fixture_mode;
static int api_stage_ready,scan_stage_ready;
static double scan_time,phase_seconds;
static uint8_t changed_bytes[64],old_bytes[64];
static unsigned captured_bytes;
static uc_hook compare_hook;
typedef struct { uint64_t address,last;uint32_t bytes,count; } CachedBlock;
static CachedBlock cache[4096];
static void checked(uc_err error) {
    if(error) { fprintf(stderr,"Unicorn: %s\n",uc_strerror(error));exit(3); }
}
static uint64_t reg(int name) { uint64_t value=0;checked(uc_reg_read(engine,name,&value));return value; }
static double seconds(void) { struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec/1e9; }
static void fail(const char *reason,uint64_t address,uint64_t expected,uint64_t got) {
    if(!*failure) { failure=reason;where=address;wanted=expected;actual=got; }
    checked(uc_emu_stop(engine));
}
static const Operation *operation(uint64_t address) {
    if(address<IMAGE_BASE || address-IMAGE_BASE>UINT32_MAX)return NULL;
    uint32_t rva=(uint32_t)(address-IMAGE_BASE);unsigned lo=0,hi=OPERATION_COUNT;
    while(lo<hi) { unsigned mid=lo+(hi-lo)/2;if(operations[mid].rva<rva)lo=mid+1;else hi=mid; }
    return lo<OPERATION_COUNT && operations[lo].rva==rva ? operations+lo:NULL;
}
static int window(const Window *w) {
    if(!w->readable)return 1;
    uint8_t data[384];assert(w->bytes<=sizeof(data));
    uc_err error=uc_mem_read(engine,w->address,data,w->bytes);
    if(error) { fail("expected-memory-unreadable",w->address,0,error);return 0; }
    for(unsigned i=0;i<w->bytes;i++)if(data[i]!=w->data[i]) {
        fail("expected-memory-difference",w->address+i,w->data[i],data[i]);return 0;
    }
    checked_windows++;return 1;
}
static int event(uint64_t address,uint64_t count) {
    if(event_index>=EVENT_COUNT)return 1;
    const Sample *s=events+event_index;
    if(count!=s->instructions || address!=s->ip) { fail("event-count-or-ip-difference",address,s->instructions,count);return 0; }
    if(call_index!=s->api_calls) { fail("event-api-count-difference",address,s->api_calls,call_index);return 0; }
    for(unsigned i=0;i<16;i++)if(reg(regs[i])!=s->registers[i]) {
        fail("event-register-difference",i,s->registers[i],reg(regs[i]));return 0;
    }
    if(reg(UC_X86_REG_EFLAGS)!=s->flags) { fail("event-flags-difference",address,s->flags,reg(UC_X86_REG_EFLAGS));return 0; }
    if(!window(&s->stack))return 0;
    for(unsigned i=0;i<8;i++)if(!window(s->probes+i))return 0;
    fprintf(stderr,"BLOCK_REFERENCE_EVENT index=%u instructions=%llu ip=0x%llx\n",event_index,
        (unsigned long long)count,(unsigned long long)address);fflush(stderr);
    if(event_index==0)scan_time=seconds();
    if(event_index==2)phase_seconds=seconds()-scan_time;
    event_index++;return 1;
}
static int unchanged(uint64_t address,uint32_t size) {
    if(address<IMAGE_BASE || !size || size>4096 || address-IMAGE_BASE>IMAGE_BYTES || size>IMAGE_BYTES-(address-IMAGE_BASE)) {
        fail("outside-original-block-profile",address,IMAGE_BASE,address);return 0;
    }
    size_t offset=(size_t)(address-IMAGE_BASE),first=offset/4096,last=(offset+size-1)/4096;
    if(dirty[first] || dirty[last]) {
        uint8_t bytes[4096];checked(uc_mem_read(engine,address,bytes,size));
        if(memcmp(bytes,original+offset,size)) {
            captured_bytes=(unsigned)(IMAGE_BYTES-offset<64 ? IMAGE_BYTES-offset:64);
            checked(uc_mem_read(engine,address,changed_bytes,captured_bytes));
            memcpy(old_bytes,original+offset,captured_bytes);
            changed_reached=1;where=address;checked(uc_emu_stop(engine));return 0;
        }
    }
    return 1;
}
static void block(uc_engine *cpu,uint64_t address,uint32_t bytes,void *user) {
    (void)cpu;(void)user;
    instructions+=pending_count;previous_pc=pending_last;
    pending_count=0;pending_address=address;blocks++;
    if(address>=UINT64_C(0x7fff00000000) && address<UINT64_C(0x7fff00020000)) {
        if(call_index>=CALL_COUNT)fail("unrecorded-api",address,0,address);
        return;
    }
    if(fixture_mode) { unchanged(address,bytes);return; }
    if(event_index<2 && address==events[event_index].ip) {
        unsigned index=event_index;
        if(!event(address,instructions))return;
        if(index==0) { scan_stage_ready=1;checked(uc_emu_stop(engine));return; }
    }
    if(!unchanged(address,bytes))return;
    unsigned slot=(unsigned)((address^(address>>12)^bytes)&4095);
    CachedBlock *saved=NULL;
    for(unsigned n=0;n<4096;n++) {
        CachedBlock *candidate=cache+((slot+n)&4095);
        if(!candidate->address || (candidate->address==address && candidate->bytes==bytes)) { saved=candidate;break; }
    }
    if(!saved) { fail("block-cache-capacity",address,4096,4096);return; }
    if(!saved->address) {
        uint64_t cursor=address,last=address;unsigned count=0;
        while(cursor<address+bytes) {
            const Operation *op=operation(cursor);
            if(!op || !op->supported || !op->bytes || op->bytes>address+bytes-cursor) {
                fail("unprepared-original-instruction",cursor,0,0);return;
            }
            last=cursor;cursor+=op->bytes;count++;
        }
        *saved=(CachedBlock){address,last,bytes,count};
    }
    if(instructions>instruction_limit || saved->count>instruction_limit-instructions) {
        fail("diagnostic-instruction-limit",address,instruction_limit,instructions);return;
    }
    pending_count=saved->count;pending_last=saved->last;
    if(instructions>=next_progress) {
        fprintf(stderr,"BLOCK_REFERENCE_PROGRESS instructions=%llu ip=0x%llx events=%u\n",
            (unsigned long long)instructions,(unsigned long long)address,event_index);fflush(stderr);
        next_progress=instructions+UINT64_C(250000000);
    }
}
static void comparison(uc_engine *cpu,uint64_t address,uint32_t size,void *user) {
    (void)cpu;(void)size;(void)user;
    if(event_index!=2)return;
    uint64_t cursor=pending_address,count=instructions;
    while(cursor<address) {
        const Operation *op=operation(cursor);
        if(!op || !op->bytes) { fail("checkpoint-not-in-block",address,0,cursor);return; }
        cursor+=op->bytes;count++;
    }
    if(count<events[2].instructions)return;
    if(!event(address,count))return;
    /* Retain the live machine at the exact matched instruction. Resume this
     * same context only after removing this narrow checkpoint hook. */
    instructions=count;pending_count=0;prefix_reached=1;checked(uc_emu_stop(engine));
}
static void api(uc_engine *cpu,uint64_t address,uint32_t size,void *user) {
    (void)cpu;(void)size;(void)user;
    if(call_index>=CALL_COUNT) { fail("unrecorded-api",address,0,address);return; }
    const Call *c=calls+call_index;
    if(address!=c->target || previous_pc!=c->ip) { fail("api-callsite-difference",address,c->ip,previous_pc);return; }
    const int args[4]={UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9};
    for(unsigned i=0;i<4;i++) {
        uint64_t want=c->arguments[i]^((negative && !call_index && !i) ? 1:0);
        if(reg(args[i])!=want) { fail("api-argument-difference",i,want,reg(args[i]));return; }
    }
    if(reg(UC_X86_REG_RAX)!=c->rax_before) { fail("api-rax-before-difference",address,c->rax_before,reg(UC_X86_REG_RAX));return; }
    uint32_t last_error=0;checked(uc_mem_read(engine,UINT64_C(0x71000068),&last_error,4));
    if(last_error!=c->error_before) { fail("api-error-before-difference",address,c->error_before,last_error);return; }
    if(!window(&c->before))return;
    if(c->after.readable)checked(uc_mem_write(engine,c->after.address,c->after.data,c->after.bytes));
    checked(uc_mem_write(engine,UINT64_C(0x71000068),&c->error_after,4));
    if(c->protect) {
        uint64_t first=c->arguments[0]&~UINT64_C(4095),end=(c->arguments[0]+c->arguments[1]+4095)&~UINT64_C(4095);
        if(c->arguments[2]!=0x40 || first<IMAGE_BASE || end>IMAGE_BASE+MAPPED_BYTES || first>=end) {
            fail("unsupported-recorded-protection",address,0x40,c->arguments[2]);return;
        }
        checked(uc_mem_protect(engine,first,(size_t)(end-first),UC_PROT_ALL));
    }
    checked(uc_reg_write(engine,UC_X86_REG_RAX,&c->rax_after));
    uint64_t rsp=reg(UC_X86_REG_RSP),target=0;checked(uc_mem_read(engine,rsp,&target,8));rsp+=8;
    checked(uc_reg_write(engine,UC_X86_REG_RSP,&rsp));checked(uc_reg_write(engine,UC_X86_REG_RIP,&target));call_index++;
    if(call_index==CALL_COUNT) { api_stage_ready=1;checked(uc_emu_stop(engine)); }
}
static void written(uc_engine *cpu,uc_mem_type type,uint64_t address,int bytes,int64_t value,void *user) {
    (void)cpu;(void)type;(void)value;(void)user;
    if(address>=IMAGE_BASE && address-IMAGE_BASE<MAPPED_BYTES && bytes>0) {
        size_t first=(size_t)(address-IMAGE_BASE)/4096,last=(size_t)(address-IMAGE_BASE+(unsigned)bytes-1)/4096;
        for(size_t page=first;page<=last && page<MAPPED_BYTES/4096;page++)dirty[page]=1;
    }
}
static void put64(uint64_t address,uint64_t value) { checked(uc_mem_write(engine,address,&value,8)); }
static void hex(const uint8_t *data,unsigned bytes) { for(unsigned i=0;i<bytes;i++)printf("%02x",data[i]); }
int main(int argc,char **argv) {
    if(argc!=3)return 2;
    int long_run=!strcmp(argv[2],"reentry");negative=!strcmp(argv[2],"negative-api");
    fixture_mode=!strcmp(argv[2],"guard-fixture") ? 1:!strcmp(argv[2],"unknown-api-fixture") ? 2:0;
    if(!long_run && !negative && !fixture_mode && strcmp(argv[2],"prefix"))return 2;
    if(long_run)instruction_limit=UINT64_C(18000000000);
    original=calloc(1,MAPPED_BYTES);dirty=calloc(MAPPED_BYTES/4096,1);assert(original && dirty);
    checked(uc_open(UC_ARCH_X86,UC_MODE_64,&engine));
    if(fixture_mode) {
        /* Owned six-byte MOV/INT3 fixture, unrelated to the game's bytes. A
         * changed immediate must stop at the block boundary before MOV runs. */
        const uint8_t expected[]={0xb8,42,0,0,0,0xcc},changed[]={0xb8,43,0,0,0,0xcc};
        uint64_t entry=IMAGE_BASE+4096;
        if(fixture_mode==1) {
            memcpy(original+4096,expected,sizeof(expected));dirty[1]=1;
            checked(uc_mem_map(engine,IMAGE_BASE,8192,UC_PROT_ALL));checked(uc_mem_write(engine,entry,changed,sizeof(changed)));
        } else {
            entry=UINT64_C(0x7fff00000000);call_index=CALL_COUNT;
            checked(uc_mem_map(engine,entry,4096,UC_PROT_READ|UC_PROT_EXEC));
            uint8_t ret=0xc3;checked(uc_mem_write(engine,entry,&ret,1));
        }
        uint64_t sentinel=0x12345678;checked(uc_reg_write(engine,UC_X86_REG_RAX,&sentinel));
        uc_hook hook;checked(uc_hook_add(engine,&hook,UC_HOOK_BLOCK,block,NULL,1,0));
        uc_err error=uc_emu_start(engine,entry,0,1000000,0);
        int passed=!error && reg(UC_X86_REG_RAX)==sentinel && !instructions &&
            (fixture_mode==1 ? changed_reached:!strcmp(failure,"unrecorded-api"));
        printf("{\"guardStoppedBeforeExecution\":%s,\"changedBlockStoppedBeforeExecution\":%s,\"unknownAPIStoppedBeforeExecution\":%s,\"emulatorError\":%u}\n",
            passed ? "true":"false",passed && fixture_mode==1 ? "true":"false",passed && fixture_mode==2 ? "true":"false",error);
        checked(uc_close(engine));free(original);free(dirty);return passed ? 0:4;
    }
    FILE *file=fopen(argv[1],"rb");if(!file)return 2;
    if(fread(original,1,IMAGE_BYTES,file)!=IMAGE_BYTES || fgetc(file)!=EOF)return 2;fclose(file);
    checked(uc_mem_map(engine,IMAGE_BASE,MAPPED_BYTES,UC_PROT_ALL));checked(uc_mem_write(engine,IMAGE_BASE,original,IMAGE_BYTES));
    checked(uc_mem_map(engine,UINT64_C(0x70000000),65536,UC_PROT_READ|UC_PROT_WRITE));
    checked(uc_mem_map(engine,UINT64_C(0x71000000),73728,UC_PROT_READ|UC_PROT_WRITE));
    checked(uc_mem_map(engine,UINT64_C(0x7fff00000000),131072,UC_PROT_READ|UC_PROT_EXEC));
    for(unsigned i=0;i<IMPORT_COUNT;i++) {
        put64(IMAGE_BASE+imports[i].rva,UINT64_C(0x7fff00000000)+imports[i].function);
        dirty[imports[i].rva/4096]=1;dirty[(imports[i].rva+7)/4096]=1;
    }
    uint8_t *permissions=calloc(MAPPED_BYTES/4096,1);assert(permissions);
    for(unsigned i=0;i<SECTION_COUNT;i++)if(sections[i].bytes)
        for(size_t p=sections[i].rva/4096;p<=((size_t)sections[i].rva+sections[i].bytes-1)/4096;p++)permissions[p]|=sections[i].permissions;
    for(size_t page=0;page<MAPPED_BYTES/4096;) {
        size_t end=page+1;while(end<MAPPED_BYTES/4096 && permissions[end]==permissions[page])end++;
        checked(uc_mem_protect(engine,IMAGE_BASE+page*4096,(end-page)*4096,permissions[page]));page=end;
    }
    free(permissions);
    put64(UINT64_C(0x7000fff8),UINT64_C(0x7ffd00000008));
    put64(UINT64_C(0x71000008),UINT64_C(0x70010000));put64(UINT64_C(0x71000010),UINT64_C(0x70000000));
    put64(UINT64_C(0x71000030),UINT64_C(0x71000000));put64(UINT64_C(0x71000058),UINT64_C(0x71001000));put64(UINT64_C(0x71001000),UINT64_C(0x71002000));
    if(TLS_INDEX) {
        uint32_t zero=0;checked(uc_mem_write(engine,IMAGE_BASE+TLS_INDEX,&zero,4));dirty[TLS_INDEX/4096]=1;dirty[(TLS_INDEX+3)/4096]=1;
        checked(uc_mem_write(engine,UINT64_C(0x71002000),original+TLS_TEMPLATE,TLS_BYTES));
    }
    uint64_t rsp=UINT64_C(0x7000fff8),gs=UINT64_C(0x71000000),flags=0x202,mxcsr=0x1f80,control=0x37f;
    checked(uc_reg_write(engine,UC_X86_REG_RSP,&rsp));checked(uc_reg_write(engine,UC_X86_REG_GS_BASE,&gs));
    checked(uc_reg_write(engine,UC_X86_REG_EFLAGS,&flags));checked(uc_reg_write(engine,UC_X86_REG_MXCSR,&mxcsr));checked(uc_reg_write(engine,UC_X86_REG_FPCW,&control));
    uc_hook blocks_hook,writes_hook,api_hook;
    checked(uc_hook_add(engine,&blocks_hook,UC_HOOK_BLOCK,block,NULL,1,0));
    checked(uc_hook_add(engine,&writes_hook,UC_HOOK_MEM_WRITE,written,NULL,IMAGE_BASE,IMAGE_BASE+MAPPED_BYTES-1));
    checked(uc_hook_add(engine,&api_hook,UC_HOOK_CODE,api,NULL,UINT64_C(0x7fff00000000),UINT64_C(0x7fff0001ffff)));
    uc_err error=uc_emu_start(engine,ENTRY_ADDRESS,0,180000000,0);
    if(api_stage_ready && !*failure && !error) {
        checked(uc_hook_del(engine,api_hook));
        error=uc_emu_start(engine,reg(UC_X86_REG_RIP),0,180000000,0);
    }
    if(scan_stage_ready && !*failure && !error) {
        checked(uc_hook_add(engine,&compare_hook,UC_HOOK_CODE,comparison,NULL,events[2].ip,events[2].ip));
        error=uc_emu_start(engine,events[0].ip,0,10000000,0);
    }
    if(long_run && prefix_reached && !*failure && !error) {
        checked(uc_hook_del(engine,compare_hook));prefix_reached=0;
        error=uc_emu_start(engine,events[2].ip,0,1800000000,0);
    }
    size_t timed_out=0;checked(uc_query(engine,UC_QUERY_TIMEOUT,&timed_out));
    printf("{\"completedOriginalInstructionsAtLastBoundary\":%llu,\"blockCount\":%llu,\"matchedEvents\":%u,\"checkedWindows\":%u,\"apiRepliesReplayed\":%u,\"prefixMatched\":%s,\"changedBlockReached\":%s,\"failure\":\"%s\",\"where\":\"0x%llx\",\"expected\":\"0x%llx\",\"actual\":\"0x%llx\",\"ip\":\"0x%llx\",\"emulatorError\":%u,\"engineTimeLimitReached\":%s,\"measuredPostScanMillionInstructionsSeconds\":%.9f,\"capturedOriginal\":\"",
        (unsigned long long)instructions,(unsigned long long)blocks,event_index,checked_windows,call_index,event_index==EVENT_COUNT ? "true":"false",
        changed_reached ? "true":"false",failure,(unsigned long long)where,(unsigned long long)wanted,(unsigned long long)actual,
        (unsigned long long)reg(UC_X86_REG_RIP),error,timed_out ? "true":"false",phase_seconds);
    hex(old_bytes,captured_bytes);printf("\",\"capturedCurrent\":\"");hex(changed_bytes,captured_bytes);printf("\"}\n");
    checked(uc_close(engine));free(original);free(dirty);return 0;
}
