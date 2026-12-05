/* Independent x86 CPU check, not an independent Windows loader/API oracle.
 * Original instructions run only in Unicorn's guest address space. Recorded
 * API outcomes are replayed strictly; no network, host game or unknown API. */
#include <unicorn/unicorn.h>
#include <unicorn/x86.h>
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { uint64_t address;unsigned bytes,readable;uint8_t data[384]; } Window;
typedef struct {
    uint64_t instructions,api_calls,ip,registers[16];uint32_t flags;Window stack,probes[8];
} Sample;
typedef struct {
    uint64_t target,ip,arguments[4],rax_before,rax_after;
    uint32_t error_before,error_after;unsigned protect;Window before,after;
} Call;
typedef struct { uint32_t rva,function; } Import;
typedef struct { uint32_t rva,bytes,permissions; } Section;
#include "reference-config.h"

static const int regs[16]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
    UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,UC_X86_REG_R9,
    UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15};
static uc_engine *engine;
static uint8_t *original,*dirty;
static uint64_t instructions,previous_pc,history[64];
static unsigned call_index,sample_index,flag_differences,checked_windows;
static uint64_t parser_entries,word_requests;
static uint64_t actual,expected,where;
static const char *failure="";
static int finished,negative;
static void checked(uc_err error) { if(error) { fprintf(stderr,"Unicorn: %s\n",uc_strerror(error));exit(3); } }
static uint64_t reg(int name) { uint64_t value=0;checked(uc_reg_read(engine,name,&value));return value; }
static void fail(const char *reason,uint64_t address,uint64_t want,uint64_t got) {
    if(!*failure) { failure=reason;where=address;expected=want;actual=got; }
    checked(uc_emu_stop(engine));
}
static int equal_window(const Window *window) {
    if(!window->readable)return 1; /* Unavailable baseline windows are not invented. */
    uint8_t bytes[384];assert(window->bytes<=sizeof(bytes));
    uc_err error=uc_mem_read(engine,window->address,bytes,window->bytes);
    if(error) { fail("recorded-memory-unreadable",window->address,0,error);return 0; }
    for(unsigned index=0;index<window->bytes;index++)if(bytes[index]!=window->data[index]) {
        fail("memory-difference",window->address+index,window->data[index],bytes[index]);return 0;
    }
    checked_windows++;return 1;
}
static int sample(uint64_t address) {
    if(sample_index>=SAMPLE_COUNT || instructions!=samples[sample_index].instructions)return 1;
    const Sample *item=samples+sample_index;
    if(address!=item->ip) { fail("instruction-address-difference",address,item->ip,address);return 0; }
    if(call_index!=item->api_calls) { fail("api-count-difference",address,item->api_calls,call_index);return 0; }
    for(unsigned index=0;index<16;index++) {
        uint64_t value=reg(regs[index]);
        uint64_t want=item->registers[index]^((negative && !sample_index && !index) ? 1:0);
        if(value!=want) { fail("register-difference",index,want,value);return 0; }
    }
    /* Undefined arithmetic flags can legally differ; report without masking a
     * branch/register/memory difference. This alone is not a semantic bug. */
    if((uint32_t)reg(UC_X86_REG_EFLAGS)!=item->flags)flag_differences++;
    if(!equal_window(&item->stack))return 0;
    for(unsigned index=0;index<8;index++)if(!equal_window(item->probes+index))return 0;
    sample_index++;return 1;
}
static void code(uc_engine *cpu,uint64_t address,uint32_t size,void *context) {
    (void)cpu;(void)context;
    if(address>=UINT64_C(0x7fff00000000) && address<UINT64_C(0x7fff00020000)) {
        if(call_index>=CALL_COUNT) { fail("unrecorded-api",address,0,address);return; }
        const Call *call=calls+call_index;
        if(address!=call->target || previous_pc!=call->ip) { fail("api-target-or-callsite-difference",address,call->target,address);return; }
        const int arg_regs[4]={UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9};
        for(unsigned index=0;index<4;index++)if(reg(arg_regs[index])!=call->arguments[index]) {
            fail("api-argument-difference",index,call->arguments[index],reg(arg_regs[index]));return;
        }
        if(reg(UC_X86_REG_RAX)!=call->rax_before) { fail("api-rax-before-difference",address,call->rax_before,reg(UC_X86_REG_RAX));return; }
        uint32_t error=0;checked(uc_mem_read(engine,UINT64_C(0x71000068),&error,4));
        if(error!=call->error_before) { fail("api-last-error-before-difference",address,call->error_before,error);return; }
        if(!equal_window(&call->before))return;
        if(call->after.readable)checked(uc_mem_write(engine,call->after.address,call->after.data,call->after.bytes));
        checked(uc_mem_write(engine,UINT64_C(0x71000068),&call->error_after,4));
        if(call->protect) {
            uint64_t first=call->arguments[0]&~UINT64_C(4095),end=(call->arguments[0]+call->arguments[1]+4095)&~UINT64_C(4095);
            if(call->arguments[2]!=0x40 || first<IMAGE_BASE || end>IMAGE_BASE+MAPPED_BYTES || first>=end) {
                fail("unsupported-recorded-protection",address,0x40,call->arguments[2]);return;
            }
            checked(uc_mem_protect(engine,first,(size_t)(end-first),UC_PROT_ALL));
        }
        checked(uc_reg_write(engine,UC_X86_REG_RAX,&call->rax_after));
        uint64_t rsp=reg(UC_X86_REG_RSP),target=0;checked(uc_mem_read(engine,rsp,&target,8));rsp+=8;
        checked(uc_reg_write(engine,UC_X86_REG_RSP,&rsp));checked(uc_reg_write(engine,UC_X86_REG_RIP,&target));call_index++;
        return;
    }
    if(!sample(address))return;
    if(instructions==INSTRUCTION_CEILING) { finished=1;checked(uc_emu_stop(engine));return; }
    if(address==UINT64_C(0x143333967))parser_entries++;
    if(address==UINT64_C(0x143880020))word_requests++;
    if(address<IMAGE_BASE || address-IMAGE_BASE>=IMAGE_BYTES || !size || size>15 || size>IMAGE_BYTES-(address-IMAGE_BASE)) {
        fail("outside-original-image",address,IMAGE_BASE,address);return;
    }
    size_t offset=(size_t)(address-IMAGE_BASE),first=offset/4096,last=(offset+size-1)/4096;
    if(dirty[first] || dirty[last]) {
        uint8_t bytes[15];checked(uc_mem_read(engine,address,bytes,size));
        if(memcmp(bytes,original+offset,size)) { fail("changed-instruction",address,0,0);return; }
    }
    history[instructions%64]=address;previous_pc=address;instructions++;
}
static void written(uc_engine *cpu,uc_mem_type type,uint64_t address,int bytes,int64_t value,void *context) {
    (void)cpu;(void)type;(void)value;(void)context;
    if(address>=IMAGE_BASE && address-IMAGE_BASE<MAPPED_BYTES && bytes>0) {
        size_t first=(size_t)(address-IMAGE_BASE)/4096,last=(size_t)(address-IMAGE_BASE+(unsigned)bytes-1)/4096;
        for(size_t page=first;page<=last && page<MAPPED_BYTES/4096;page++)dirty[page]=1;
    }
}
static void put64(uint64_t address,uint64_t value) { checked(uc_mem_write(engine,address,&value,8)); }
int main(int argc,char **argv) {
    if(argc!=2 && argc!=3)return 2;
    if(argc==3) { if(strcmp(argv[2],"negative-sample"))return 2;negative=1; }
    FILE *file=fopen(argv[1],"rb");if(!file)return 2;
    original=calloc(1,MAPPED_BYTES);dirty=calloc(MAPPED_BYTES/4096,1);if(!original || !dirty)return 2;
    if(fread(original,1,IMAGE_BYTES,file)!=IMAGE_BYTES || fgetc(file)!=EOF)return 2;fclose(file);
    checked(uc_open(UC_ARCH_X86,UC_MODE_64,&engine));
    checked(uc_mem_map(engine,IMAGE_BASE,MAPPED_BYTES,UC_PROT_ALL));checked(uc_mem_write(engine,IMAGE_BASE,original,IMAGE_BYTES));
    checked(uc_mem_map(engine,UINT64_C(0x70000000),65536,UC_PROT_READ|UC_PROT_WRITE));
    checked(uc_mem_map(engine,UINT64_C(0x71000000),73728,UC_PROT_READ|UC_PROT_WRITE));
    checked(uc_mem_map(engine,UINT64_C(0x7fff00000000),131072,UC_PROT_READ|UC_PROT_EXEC));
    for(unsigned index=0;index<IMPORT_COUNT;index++) {
        uint64_t address=IMAGE_BASE+imports[index].rva;put64(address,UINT64_C(0x7fff00000000)+imports[index].function);
        dirty[imports[index].rva/4096]=1;dirty[(imports[index].rva+7)/4096]=1;
    }
    uint8_t *permissions=calloc(MAPPED_BYTES/4096,1);if(!permissions)return 2;
    for(unsigned index=0;index<SECTION_COUNT;index++) {
        const Section *section=sections+index;if(!section->bytes)continue;
        for(size_t page=section->rva/4096;page<=((size_t)section->rva+section->bytes-1)/4096;page++)permissions[page]|=section->permissions;
    }
    for(size_t page=0;page<MAPPED_BYTES/4096;) {
        size_t end=page+1;while(end<MAPPED_BYTES/4096 && permissions[end]==permissions[page])end++;
        checked(uc_mem_protect(engine,IMAGE_BASE+page*4096,(end-page)*4096,permissions[page]));page=end;
    }
    free(permissions);
    /* Win64 entry caller reserves four eight-byte home slots above return. */
    put64(UINT64_C(0x7000ffd8),UINT64_C(0x7ffd00000008));
    put64(UINT64_C(0x71000008),UINT64_C(0x70010000));put64(UINT64_C(0x71000010),UINT64_C(0x70000000));
    put64(UINT64_C(0x71000030),UINT64_C(0x71000000));put64(UINT64_C(0x71000058),UINT64_C(0x71001000));put64(UINT64_C(0x71001000),UINT64_C(0x71002000));
    put64(UINT64_C(0x71000040),1);put64(UINT64_C(0x71000048),2);
    if(TLS_INDEX) {
        uint32_t zero=0;checked(uc_mem_write(engine,IMAGE_BASE+TLS_INDEX,&zero,4));dirty[TLS_INDEX/4096]=1;dirty[(TLS_INDEX+3)/4096]=1;
        checked(uc_mem_write(engine,UINT64_C(0x71002000),original+TLS_TEMPLATE,TLS_BYTES));
    }
    uint64_t rsp=UINT64_C(0x7000ffd8),gs=UINT64_C(0x71000000),flags=0x202,mxcsr=0x1f80,control=0x37f;
    checked(uc_reg_write(engine,UC_X86_REG_RSP,&rsp));checked(uc_reg_write(engine,UC_X86_REG_GS_BASE,&gs));
    checked(uc_reg_write(engine,UC_X86_REG_EFLAGS,&flags));checked(uc_reg_write(engine,UC_X86_REG_MXCSR,&mxcsr));checked(uc_reg_write(engine,UC_X86_REG_FPCW,&control));
    uc_hook h1,h2;checked(uc_hook_add(engine,&h1,UC_HOOK_CODE,code,NULL,1,0));
    checked(uc_hook_add(engine,&h2,UC_HOOK_MEM_WRITE,written,NULL,1,0));
    uc_err error=uc_emu_start(engine,ENTRY_ADDRESS,0,40000000,0);
    uint64_t ip=reg(UC_X86_REG_RIP);
    printf("{\"instructions\":%llu,\"apiRepliesReplayed\":%u,\"matchedSnapshots\":%u,\"checkedWindows\":%u,\"flagDifferenceSnapshots\":%u,\"finished\":%s,\"emulatorError\":%u,\"failure\":\"%s\",\"where\":\"0x%llx\",\"expected\":\"0x%llx\",\"actual\":\"0x%llx\",\"ip\":\"0x%llx\",\"recentInstructions\":[",
        (unsigned long long)instructions,call_index,sample_index,checked_windows,flag_differences,finished ? "true":"false",error,failure,
        (unsigned long long)where,(unsigned long long)expected,(unsigned long long)actual,(unsigned long long)ip);
    uint64_t begin=instructions>64 ? instructions-64:0;
    for(uint64_t index=begin;index<instructions;index++)printf("%s\"0x%llx\"",index>begin ? ",":"",(unsigned long long)history[index%64]);
    uint32_t accumulator=0,descriptor[2]={0},consumed=0,word=0;uint64_t descriptor_cursor=0;
    checked(uc_mem_read(engine,UINT64_C(0x143bc39b2),&accumulator,4));
    checked(uc_mem_read(engine,UINT64_C(0x7000fdec),descriptor,8));
    checked(uc_mem_read(engine,UINT64_C(0x7000fe04),&consumed,4));
    checked(uc_mem_read(engine,UINT64_C(0x7000fe08),&word,4));
    checked(uc_mem_read(engine,UINT64_C(0x7000fe10),&descriptor_cursor,8));
    printf("],\"loopObservation\":{\"accumulator\":%u,\"descriptorOffset\":%u,\"descriptorBytes\":%u,\"segmentConsumed\":%u,\"lastWord\":%u,\"descriptorCursor\":\"0x%llx\",\"parserEntries\":%llu,\"wordRequests\":%llu}}\n",
        accumulator,descriptor[0],descriptor[1],consumed,word,(unsigned long long)descriptor_cursor,(unsigned long long)parser_entries,(unsigned long long)word_requests);
    checked(uc_close(engine));free(original);free(dirty);return 0;
}
