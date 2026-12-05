// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeProcessEnvironment.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(condition) do { if (!(condition)) { fprintf(stderr,"failed line %d\n",__LINE__);exit(1); } } while(0)
#define TEB 0x72000000ULL
#define PEB 0x73000000ULL
#define SCHEMA 0x77e00000ULL
static const uint16_t path[]={'C',':','\\','a','.','e','x','e'};
static const uint16_t command[]={'a','.','e','x','e'};
static const uint16_t directory[]={'C',':','\\'};
static const uint16_t empty[]={0,0};
static const char *names[]={"ntdll.dll","a.exe"};
static PCJitFreeModule modules[]={{.base=0x170000000,.length=4096,.entry_rva=0x100,.is_dll=1},
                                {.base=0x140000000,.length=4096,.entry_rva=0x100}};
static uint32_t read32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static void put32(uint8_t *p,uint32_t v) { memcpy(p,&v,4); }
static PCJitFreeProcessConfig config(const uint8_t *schema,size_t bytes) {
    return (PCJitFreeProcessConfig){.image_path=path,.image_path_chars=8,.command_line=command,.command_line_chars=5,
        .current_directory=directory,.current_directory_chars=3,.environment=empty,.environment_chars=2,
        .module_names=names,.module_name_count=2,.locale_id=0x409,.api_set_schema=schema,.api_set_schema_bytes=bytes};
}
static uc_engine *engine(void) {
    uc_engine *uc=NULL;CHECK(uc_open(UC_ARCH_X86,UC_MODE_64,&uc)==UC_ERR_OK);
    CHECK(uc_mem_map(uc,TEB,0x4000,UC_PROT_READ|UC_PROT_WRITE)==UC_ERR_OK);return uc;
}
static uint32_t append(uint8_t *schema,uint32_t *offset,const char *text) {
    uint32_t begin=*offset;
    for (;*text;text++) { schema[(*offset)++]=(uint8_t)*text;schema[(*offset)++]=0; }
    return begin;
}
// Two independent contracts, a default target plus a host-specific target,
// and an intentionally absent target as emitted by original winebuild.
static size_t make_schema(uint8_t schema[512]) {
    memset(schema,0,512);uint32_t offset=152;
    const char *contracts[]={"api-ms-test-a-l1-1-0","api-ms-test-b-l1-1-0"};
    put32(schema,6);put32(schema+12,2);put32(schema+16,28);put32(schema+20,76);put32(schema+24,31);
    uint32_t hashes[2];
    for (unsigned i=0;i<2;i++) {
        uint8_t *entry=schema+28+i*24;uint32_t chars=(uint32_t)strlen(contracts[i]);
        uint32_t name=append(schema,&offset,contracts[i]);
        put32(entry+4,name);put32(entry+8,chars*2);put32(entry+12,(chars-2)*2);
        put32(entry+16,i ? 132 : 92);put32(entry+20,i ? 1 : 2);
        uint32_t hash=0;
        for (uint32_t j=0;j<chars-2;j++) hash=hash*31+(uint8_t)contracts[i][j];
        hashes[i]=hash;
    }
    uint32_t target=append(schema,&offset,"kernel32.dll");
    put32(schema+92+12,target);put32(schema+92+16,24);
    uint32_t alias=append(schema,&offset,"host.exe");
    put32(schema+112+4,alias);put32(schema+112+8,16);
    target=append(schema,&offset,"kernelbase.dll");
    put32(schema+112+12,target);put32(schema+112+16,28);
    for (unsigned i=0;i<2;i++) {
        unsigned index=hashes[0]<hashes[1] ? i : 1-i;
        put32(schema+76+i*8,hashes[index]);put32(schema+80+i*8,index);
    }
    put32(schema+4,offset);return offset;
}
static void accepted(const uint8_t *schema,size_t bytes,int enabled) {
    uc_engine *uc=engine();PCJitFreeProcessEnvironment *env=NULL;PCJitFreeProcessConfig c=config(schema,bytes);
    CHECK(pc_jf_environment_create(uc,&c,modules,2,1,TEB,&env)==UC_ERR_OK);
    uint64_t map=0;CHECK(uc_mem_read(uc,PEB+0x68,&map,8)==UC_ERR_OK);
    CHECK(map==(enabled ? SCHEMA : 0));
    if (enabled) {
        uint32_t size=read32(schema+4);uint8_t *copy=malloc(size);CHECK(copy);
        CHECK(uc_mem_read(uc,map,copy,size)==UC_ERR_OK && !memcmp(copy,schema,size));free(copy);
        CHECK(pc_jf_environment_access(env,map,size,UC_PROT_READ));
        CHECK(!pc_jf_environment_access(env,map,1,UC_PROT_WRITE));
        CHECK(!pc_jf_environment_access(env,map,1,UC_PROT_EXEC));
        CHECK(!pc_jf_environment_access(env,map+((size+4095)&~4095U),1,UC_PROT_READ));
        uc_mem_region *regions=NULL;uint32_t count=0;int found=0;
        CHECK(uc_mem_regions(uc,&regions,&count)==UC_ERR_OK);
        for (uint32_t i=0;i<count;i++) if (regions[i].begin==map) {
            CHECK(regions[i].perms==UC_PROT_READ);found=1;
        }
        CHECK(found);uc_free(regions);
    }
    pc_jf_environment_destroy(env);CHECK(uc_close(uc)==UC_ERR_OK);
}
static void rejected(const uint8_t *schema,size_t bytes) {
    uc_engine *uc=engine();PCJitFreeProcessEnvironment *env=NULL;PCJitFreeProcessConfig c=config(schema,bytes);
    CHECK(pc_jf_environment_create(uc,&c,modules,2,1,TEB,&env)==UC_ERR_ARG && !env);
    CHECK(uc_close(uc)==UC_ERR_OK);
}
int main(int argc,char **argv) {
    unsigned cases=0;uint8_t valid[512],bad[512];size_t bytes=make_schema(valid);
    accepted(NULL,0,0);cases++;
    accepted(valid,bytes,1);cases++;
    accepted(valid,sizeof(valid),1);cases++; // Original section padding is permitted.
    rejected(NULL,bytes);cases++;rejected(valid,0);cases++;
    rejected(valid,27);cases++;rejected(valid,bytes-1);cases++;
    rejected(valid,1024*1024+1);cases++;
    const struct { unsigned offset;uint32_t value; } mutations[]={
        {0,5},{4,27},{4,513},{12,0},{12,UINT32_MAX},{16,UINT32_MAX},{16,29},
        {20,UINT32_MAX},{20,77},{24,0},{28+4,UINT32_MAX},{28+4,153},{28+8,1},
        {28+8,65536},{28+12,1},{28+12,2},{28+12,65534},{28+16,UINT32_MAX},
        {28+20,UINT32_MAX},{92+4,UINT32_MAX},{92+8,1},{92+12,UINT32_MAX},
        {92+16,1},{112+4,1},{112+8,65536},{112+12,0},{132+12,UINT32_MAX},
        {80,2}
    };
    for (size_t i=0;i<sizeof(mutations)/sizeof(mutations[0]);i++) {
        memcpy(bad,valid,sizeof(bad));put32(bad+mutations[i].offset,mutations[i].value);
        rejected(bad,bytes);cases++;
    }
    memcpy(bad,valid,sizeof(bad));put32(bad+88,read32(bad+80));rejected(bad,bytes);cases++;
    memcpy(bad,valid,sizeof(bad));put32(bad+76,read32(bad+76)^1U);rejected(bad,bytes);cases++;
    memcpy(bad,valid,sizeof(bad));uint8_t row[8];memcpy(row,bad+76,8);
    memcpy(bad+76,bad+84,8);memcpy(bad+84,row,8);rejected(bad,bytes);cases++;
    memcpy(bad,valid,sizeof(bad));uint32_t string=read32(bad+28+4);
    bad[string]=0;bad[string+1]=0;rejected(bad,bytes);cases++;
    memcpy(bad,valid,sizeof(bad));bad[string]=0;bad[string+1]=0xd8;rejected(bad,bytes);cases++;
    memcpy(bad,valid,sizeof(bad));string=read32(bad+112+4);
    bad[string]=0;bad[string+1]=0xdc;rejected(bad,bytes);cases++;
    // Empty default alias and missing target are valid; a supplementary-plane
    // host alias is also well-formed UTF-16 and must remain accepted.
    memcpy(bad,valid,sizeof(bad));bad[string]=0;bad[string+1]=0xd8;
    bad[string+2]=0;bad[string+3]=0xdc;accepted(bad,bytes,1);cases++;
    if (argc==2) {
        FILE *file=fopen(argv[1],"rb");CHECK(file && !fseek(file,0,SEEK_END));long length=ftell(file);
        CHECK(length>0 && length<=1024*1024 && !fseek(file,0,SEEK_SET));
        uint8_t *original=malloc((size_t)length);CHECK(original);
        CHECK(fread(original,1,(size_t)length,file)==(size_t)length && !fclose(file));
        accepted(original,(size_t)length,1);free(original);cases++;
    } else CHECK(argc==1);
    printf("{\"passed\":true,\"apiSetCases\":%u,\"originalSchemaChecked\":%s}\n",cases,argc==2 ? "true" : "false");
    return 0;
}
