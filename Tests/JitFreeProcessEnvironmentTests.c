// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeProcessEnvironment.h"
#include "JitFreeCpuTopology.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(condition) do { if (!(condition)) { fprintf(stderr,"failed line %d\n",__LINE__); exit(1); } } while(0)
#define STACK 0x70000000ULL
#define TEB 0x72000000ULL
static const uint16_t path[]={'C',':','\\','a','.','e','x','e'};
static const uint16_t command[]={'a','.','e','x','e'};
static const uint16_t directory[]={'C',':','\\'};
static const uint16_t empty[]={0,0};
static const char *names[]={"ntdll.dll","a.exe"};
static const unsigned char bytes[]={1,2,3,4};
static PCJitFreeNlsData nls[]={{0,0,bytes,sizeof(bytes)},{9,0,bytes,sizeof(bytes)}};
static PCJitFreeModule modules[]={{.base=0x170000000,.length=4096,.entry_rva=0x100,.is_dll=1},
                                {.base=0x140000000,.length=4096,.entry_rva=0x100}};
int32_t NtQueryPerformanceCounter(int64_t *v,int64_t *f) { *v=12345; if (f) *f=10000000; return 0; }
int32_t NtQuerySystemTime(int64_t *v) { *v=134039664000000000LL; return 0; }
static PCJitFreeProcessConfig config(void) {
    return (PCJitFreeProcessConfig){.image_path=path,.image_path_chars=8,
        .command_line=command,.command_line_chars=5,.current_directory=directory,.current_directory_chars=3,
        .environment=empty,.environment_chars=2,.module_names=names,.module_name_count=2,
        .nls=nls,.nls_count=2,.locale_id=0x409};
}
static uc_engine *engine(void) {
    uc_engine *uc=NULL; CHECK(uc_open(UC_ARCH_X86,UC_MODE_64,&uc)==UC_ERR_OK);
    CHECK(uc_mem_map(uc,TEB,0x4000,UC_PROT_READ|UC_PROT_WRITE)==UC_ERR_OK);
    CHECK(uc_mem_map(uc,STACK,4096,UC_PROT_READ|UC_PROT_WRITE)==UC_ERR_OK);
    return uc;
}
static uint64_t word(uc_engine *uc,uint64_t address,size_t size) {
    uint64_t value=0; CHECK(uc_mem_read(uc,address,&value,size)==UC_ERR_OK); return value;
}
static unsigned gdi_table_ownership(void) {
    uc_engine *uc=engine(),*other=engine();
    PCJitFreeProcessEnvironment *env=NULL,*env2=NULL;PCJitFreeProcessConfig c=config();
    CHECK(!pc_jf_environment_create(uc,&c,modules,2,1,TEB,&env));
    CHECK(!pc_jf_environment_create(other,&c,modules,2,1,TEB,&env2));
    CHECK(!word(uc,0x730000f8,8)); // console/default environment stays unchanged
    uint64_t base=99,second=99;
    CHECK(pc_jf_environment_create_gdi_table(NULL,&base)==UC_ERR_ARG);
    CHECK(pc_jf_environment_create_gdi_table(env,NULL)==UC_ERR_ARG);
    // An existing mapping is never overwritten or adopted on collision.
    CHECK(!uc_mem_map(uc,0x7b000000,4096,3));uint64_t marker=0x12345678;
    CHECK(!uc_mem_write(uc,0x7b000000,&marker,8));
    CHECK(pc_jf_environment_create_gdi_table(env,&base)!=UC_ERR_OK && !base);
    CHECK(word(uc,0x7b000000,8)==marker && !word(uc,0x730000f8,8));
    CHECK(!pc_jf_environment_access(env,0x7b000000,1,UC_PROT_READ));
    CHECK(!uc_mem_unmap(uc,0x7b000000,4096));
    CHECK(!pc_jf_environment_create_gdi_table(env,&base));
    CHECK(!pc_jf_environment_create_gdi_table(env2,&second) && second==base);
    CHECK(word(uc,0x730000f8,8)==base && word(other,0x730000f8,8)==base);
    CHECK(!uc_mem_write(uc,base,&marker,8));
    CHECK(word(other,base,8)==0); // same guest address, independently owned data
    CHECK(!pc_jf_environment_create_gdi_table(env,&second) && base==second && word(uc,base,8)==marker);
    CHECK(pc_jf_environment_access(env,base,PC_JF_GDI_TABLE_BYTES,UC_PROT_READ));
    CHECK(pc_jf_environment_access(env,base,PC_JF_GDI_TABLE_BYTES,UC_PROT_WRITE));
    CHECK(!pc_jf_environment_access(env,base,1,UC_PROT_EXEC));
    CHECK(!pc_jf_environment_access(env,base,1,8));
    CHECK(!pc_jf_environment_access(env,base,1,0));
    CHECK(!pc_jf_environment_access(env,UINT64_MAX-1,16,UC_PROT_READ));
    uint64_t allocation=0,bytes=0,next=0;uint32_t protection=0;
    CHECK(pc_jf_environment_query_region(env,base,&allocation,&bytes,&protection,&next)==1 &&
        allocation==base && bytes>PC_JF_GDI_TABLE_BYTES && protection==4);
    CHECK(!pc_jf_environment_access(env,base+bytes,1,UC_PROT_READ));
    CHECK(pc_jf_environment_query_region(env,base-4096,&allocation,&bytes,&protection,&next)==0 && next==base);
    pc_jf_environment_destroy(env);pc_jf_environment_destroy(env2);
    CHECK(!uc_close(uc) && !uc_close(other));return 24;
}
static int writable(void *context,uint64_t address,size_t size,uint32_t permission) {
    (void)context;
    return permission==UC_PROT_WRITE && address>=STACK && size<=4096 && address-STACK<=4096-size;
}
static uint32_t run_nt_case(PCJitFreeProcessEnvironment *env,uint32_t id,const uint64_t args[6]) {
    uint32_t status=0;uc_err error=UC_ERR_OK;
    CHECK(pc_jf_environment_nt_call(env,id,args,writable,NULL,&status,&error)==1);
    CHECK(error==UC_ERR_OK);return status;
}
static void reject(PCJitFreeProcessConfig c) {
    uc_engine *uc=engine(); PCJitFreeProcessEnvironment *env=NULL;
    CHECK(pc_jf_environment_create(uc,&c,modules,2,1,TEB,&env)==UC_ERR_ARG);
    CHECK(env==NULL); CHECK(uc_close(uc)==UC_ERR_OK);
}
// The topology this build describes, derived independently of the handlers.
static PCJitFreeCpuTopology expected_cpu(void) {
    PCJitFreeCpuTopology t;
#ifdef PC_JF_CPU_TOPOLOGY_HOST
    if(!pc_jf_cpu_topology_host(&t))return t;
#endif
    CHECK(!pc_jf_cpu_topology_single(&t));return t;
}
static int readable_writable(void *context,uint64_t address,size_t size,uint32_t permission) {
    (void)context;
    return (permission==UC_PROT_WRITE || permission==UC_PROT_READ) && address>=STACK && size<=4096 && address-STACK<=4096-size;
}
static uint32_t run_cpu_case(PCJitFreeProcessEnvironment *env,uint32_t id,const uint64_t args[6]) {
    uint32_t status=0;uc_err error=UC_ERR_OK;
    CHECK(pc_jf_environment_nt_call(env,id,args,readable_writable,NULL,&status,&error)==1);
    CHECK(error==UC_ERR_OK);return status;
}
static unsigned interrupt_random_service(void) {
    uc_engine *uc=engine();PCJitFreeProcessEnvironment *env=NULL;PCJitFreeProcessConfig c=config();
    CHECK(!pc_jf_environment_create(uc,&c,modules,2,1,TEB,&env));
    unsigned cases=0;uint32_t bytes=24*expected_cpu().processors;
    uint8_t before[4096],first[1536],second[1536];memset(before,0xa5,sizeof(before));
    CHECK(!uc_mem_write(uc,STACK,before,sizeof(before)));
    uint64_t a[6]={23,STACK,bytes-1,STACK+2048};
    CHECK(run_cpu_case(env,0x36,a)==0xc0000004U && word(uc,STACK+2048,4)==bytes && word(uc,STACK,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));cases++;
    uint32_t last=777;CHECK(!uc_mem_write(uc,TEB+0x68,&last,4));a[2]=bytes;
    CHECK(!run_cpu_case(env,0x36,a) && word(uc,STACK+2048,4)==bytes && word(uc,STACK+bytes,1)==0xa5 && word(uc,TEB+0x68,4)==777);cases++;
    CHECK(!uc_mem_read(uc,STACK,first,bytes));
    CHECK(!run_cpu_case(env,0x36,a) && !uc_mem_read(uc,STACK,second,bytes) && memcmp(first,second,bytes));cases++;
    a[3]=0;CHECK(!run_cpu_case(env,0x36,a));cases++;
    a[1]=0;CHECK(run_cpu_case(env,0x36,a)==0xc0000005U);cases++;
    a[1]=STACK;a[3]=STACK+4094;CHECK(run_cpu_case(env,0x36,a)==0xc0000005U);cases++;
    a[3]=STACK+4;CHECK(run_cpu_case(env,0x36,a)==0xc000000dU);cases++;
    a[1]=STACK+4096-8;a[3]=0;CHECK(run_cpu_case(env,0x36,a)==0xc0000005U);cases++;
    CHECK(!uc_mem_write(uc,STACK,before,sizeof(before)));a[1]=STACK+1;a[2]=bytes+16;
    CHECK(!run_cpu_case(env,0x36,a) && word(uc,STACK,1)==0xa5 && word(uc,STACK+1+bytes,1)==0xa5);cases++;
    pc_jf_environment_destroy(env);CHECK(!uc_close(uc));return cases;
}
static unsigned processor_topology(void) {
    uc_engine *uc=engine();PCJitFreeProcessEnvironment *env=NULL;PCJitFreeProcessConfig c=config();
    CHECK(!pc_jf_environment_create(uc,&c,modules,2,1,TEB,&env));
    PCJitFreeCpuTopology t=expected_cpu();uint64_t mask=pc_jf_cpu_all_mask(t.processors);unsigned cases=0;
    uint64_t peb=word(uc,TEB+0x60,8);
    CHECK(word(uc,peb+0xb8,4)==t.processors && word(uc,peb+0x138,8)==mask);cases++;
    uint64_t sbi[6]={0,STACK,64,STACK+80};
    CHECK(run_nt_case(env,0x36,sbi)==0 && word(uc,STACK+48,8)==mask && word(uc,STACK+56,1)==t.processors);cases++;
    uint64_t cpu[6]={1,STACK,12,STACK+80};
    CHECK(run_nt_case(env,0x36,cpu)==0 && word(uc,STACK+6,2)==t.processors);cases++;
    // ProcessAffinityMask: exactly one ULONG_PTR, the full processor mask.
    uint64_t affinity[6]={UINT64_MAX,21,STACK,8,STACK+80};
    CHECK(run_nt_case(env,0x19,affinity)==0 && word(uc,STACK,8)==mask && word(uc,STACK+80,4)==8);cases++;
    affinity[3]=16;CHECK(run_nt_case(env,0x19,affinity)==0xc0000004U && word(uc,STACK+80,4)==8);cases++;
    // SystemLogicalProcessorInformation (73): length probe, then the same bytes the API returns.
    uint8_t expected[4096];uint32_t required=0;
    CHECK(!pc_jf_cpu_logical_information(&t,expected,sizeof(expected),&required) && required && required<=1024);
    uint8_t canary[4096];memset(canary,0xa5,sizeof(canary));CHECK(!uc_mem_write(uc,STACK,canary,sizeof(canary)));
    uint64_t slpi[6]={73,0,0,STACK+2048};
    CHECK(run_nt_case(env,0x36,slpi)==0xc0000004U && word(uc,STACK+2048,4)==required);cases++;
    slpi[1]=STACK;slpi[2]=required-1;
    CHECK(run_nt_case(env,0x36,slpi)==0xc0000004U && word(uc,STACK,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));cases++;
    slpi[2]=required+64;uint8_t actual[4096];
    CHECK(run_nt_case(env,0x36,slpi)==0 && word(uc,STACK+2048,4)==required);
    CHECK(!uc_mem_read(uc,STACK,actual,required+8) && !memcmp(actual,expected,required) && actual[required]==0xa5);cases++;
    slpi[1]=STACK+4096-required+1;CHECK(run_nt_case(env,0x36,slpi)==0xc0000005U);cases++;
    slpi[1]=STACK+2040;CHECK(run_nt_case(env,0x36,slpi)==0xc000000dU);cases++;
    // NtQuerySystemInformationEx(107): the relationship comes from a readable DWORD.
    uint32_t all=PC_JF_CPU_RELATION_ALL;CHECK(!uc_mem_write(uc,STACK+3000,&all,4));
    CHECK(pc_jf_cpu_logical_information_ex(&t,all,expected,sizeof(expected),&required)==0 && required<=2048);
    uint64_t ex[6]={107,STACK+3000,4,0,0,STACK+3004};
    CHECK(run_cpu_case(env,0xcb,ex)==0xc0000004U && word(uc,STACK+3004,4)==required);cases++;
    ex[3]=STACK;ex[4]=required;CHECK(!uc_mem_write(uc,STACK,canary,2048));
    CHECK(run_cpu_case(env,0xcb,ex)==0 && word(uc,STACK+3004,4)==required);
    CHECK(!uc_mem_read(uc,STACK,actual,required) && !memcmp(actual,expected,required));cases++;
    // The final Group record is 80 bytes: a buffer short by one copies every other entry.
    CHECK(!uc_mem_write(uc,STACK,canary,2048));ex[4]=required-1;
    CHECK(run_cpu_case(env,0xcb,ex)==0xc0000004U && word(uc,STACK+3004,4)==required);
    CHECK(!uc_mem_read(uc,STACK,actual,required) && !memcmp(actual,expected,required-80) && actual[required-80]==0xa5);cases++;
    uint32_t group=PC_JF_CPU_RELATION_GROUP;CHECK(!uc_mem_write(uc,STACK+3000,&group,4));ex[4]=80;
    CHECK(run_cpu_case(env,0xcb,ex)==0 && word(uc,STACK+3004,4)==80 && word(uc,STACK,4)==4 && word(uc,STACK+4,4)==80);cases++;
    ex[2]=3;CHECK(run_cpu_case(env,0xcb,ex)==0xc000000dU && word(uc,STACK+3004,4)==0);cases++;
    ex[2]=4;ex[1]=0;CHECK(run_cpu_case(env,0xcb,ex)==0xc000000dU);cases++;
    ex[1]=STACK+3000;ex[5]=STACK+4094;CHECK(run_cpu_case(env,0xcb,ex)==0xc0000005U);cases++;
    ex[5]=STACK+3004;ex[3]=STACK+4090;CHECK(run_cpu_case(env,0xcb,ex)==0xc0000005U);cases++;
    ex[3]=STACK+3000;CHECK(run_cpu_case(env,0xcb,ex)==0xc000000dU);cases++;
    // Other Ex classes stay unhandled, exactly as before.
    ex[0]=108;uint32_t status=0;uc_err error=UC_ERR_OK;
    CHECK(!pc_jf_environment_nt_call(env,0xcb,ex,readable_writable,NULL,&status,&error) && status==0xc0000002U);cases++;
    pc_jf_environment_destroy(env);CHECK(!uc_close(uc));return cases;
}
static void put16(uint8_t *p,uint16_t v) { memcpy(p,&v,2); }
static void put32(uint8_t *p,uint32_t v) { memcpy(p,&v,4); }
static void put64(uint8_t *p,uint64_t v) { memcpy(p,&v,8); }
static unsigned rounded_image_information(void) {
    uint8_t image[0x2000]={0};image[0]='M';image[1]='Z';put32(image+0x3c,0x80);
    uint8_t *nt=image+0x80;memcpy(nt,"PE\0\0",4);put16(nt+4,0x8664);
    put16(nt+6,1);put16(nt+20,240);put16(nt+22,0x22);
    uint8_t *optional=nt+24;put16(optional,0x20b);put32(optional+16,0x1000);
    put64(optional+24,modules[1].base);put32(optional+32,4096);
    put32(optional+56,0x1800);put32(optional+60,0x200);put16(optional+68,3);
    put64(optional+72,0x100000);put64(optional+80,0x1000);put32(optional+108,16);
    PCJitFreeModule genuine[2]={modules[0],modules[1]};
    genuine[1].image=image;genuine[1].length=sizeof(image);genuine[1].entry_rva=0x1000;
    PCJitFreeProcessConfig c=config();c.wine_loader_entry=modules[0].base+0x100;
    c.wine_main_file_size=0xa00;
    for(unsigned trial=0;trial<5;trial++) {
        uc_engine *uc=engine();PCJitFreeProcessEnvironment *env=NULL;
        if(trial==1)put32(optional+56,0x2001); // Needs another page.
        if(trial==2)put32(optional+56,0x1000); // Entry lies beyond declaration.
        if(trial==3)put32(optional+56,0);      // No declared image.
        if(trial==4)put32(optional+56,0x10000001); // Exceeds bounded mapping.
        uc_err e=pc_jf_environment_create(uc,&c,genuine,2,1,TEB,&env);
        if(!trial) {
            CHECK(e==UC_ERR_OK && env);
            const uint64_t query[6]={UINT64_MAX,37,STACK,64,STACK+80};
            CHECK(run_nt_case(env,0x19,query)==0);
            CHECK(word(uc,STACK,8)==genuine[1].base+0x1000);
            CHECK(word(uc,STACK+16,8)==0x100000 && word(uc,STACK+24,8)==0x1000);
            CHECK(word(uc,STACK+56,4)==0xa00);
            CHECK(word(uc,STACK+80,4)==64);
            CHECK(word(uc,word(uc,TEB+0x60,8)+0x10,8)==genuine[1].base);
            uint64_t params=word(uc,word(uc,TEB+0x60,8)+0x20,8);
            uint64_t dll_path=word(uc,params+0x58,8);
            CHECK(word(uc,dll_path,2)=='C' && word(uc,dll_path+2,2)==':' &&
                  word(uc,dll_path+4,2)=='\\' && word(uc,dll_path+6,2)==';');
            CHECK(optional[56]==0 && optional[57]==0x18); // Header unchanged.
            pc_jf_environment_destroy(env);
        } else CHECK(e==UC_ERR_ARG && !env);
        CHECK(uc_close(uc)==UC_ERR_OK);
    }
    return 5;
}
static unsigned system_information(void) {
    uc_engine *uc=engine();PCJitFreeProcessEnvironment *env=NULL;PCJitFreeProcessConfig c=config();
    CHECK(pc_jf_environment_create(uc,&c,modules,2,1,TEB,&env)==UC_ERR_OK);
    uint64_t args[6]={0,STACK,64,STACK+80};
    CHECK(run_nt_case(env,0x36,args)==0);
    CHECK(word(uc,STACK+8,4)==4096 && word(uc,STACK+24,8)==65536);
    CHECK(word(uc,STACK+32,8)==65536 && word(uc,STACK+40,8)==0x00007fffffff0000ULL-1);
    CHECK(word(uc,STACK+16,4)==1 && word(uc,STACK+20,4)>1);
    CHECK(word(uc,STACK+12,4)+1==word(uc,STACK+20,4));
    PCJitFreeCpuTopology t=expected_cpu();
    CHECK(word(uc,STACK+48,8)==pc_jf_cpu_all_mask(t.processors) && word(uc,STACK+56,1)==t.processors && word(uc,STACK+80,4)==64);
    CHECK(word(uc,STACK,8)==0 && word(uc,STACK+57,7)==0);
    args[0]=114;CHECK(run_nt_case(env,0x36,args)==0 && word(uc,STACK+8,4)==4096);
    uint8_t canary[96];memset(canary,0xa5,sizeof(canary));
    CHECK(uc_mem_write(uc,STACK,canary,sizeof(canary))==UC_ERR_OK);
    args[2]=63;CHECK(run_nt_case(env,0x36,args)==0xc0000004U);
    CHECK(word(uc,STACK,8)==UINT64_C(0xa5a5a5a5a5a5a5a5) && word(uc,STACK+80,4)==64);
    args[2]=65;CHECK(run_nt_case(env,0x36,args)==0xc0000004U);
    args[2]=64;args[3]=0;CHECK(run_nt_case(env,0x36,args)==0);
    CHECK(uc_mem_write(uc,STACK,canary,sizeof(canary))==UC_ERR_OK);
    args[3]=STACK+4094;CHECK(run_nt_case(env,0x36,args)==0xc0000005U);
    CHECK(word(uc,STACK+8,4)==0xa5a5a5a5U);
    args[3]=STACK+80;args[1]=STACK+4064;CHECK(run_nt_case(env,0x36,args)==0xc0000005U);
    CHECK(word(uc,STACK+80,4)==0xa5a5a5a5U);
    args[0]=1;args[1]=STACK;args[2]=12;args[3]=STACK+80;
    CHECK(run_nt_case(env,0x36,args)==0 && word(uc,STACK,2)==9 && word(uc,STACK+6,2)==t.processors);
    CHECK(word(uc,STACK+2,4)==0 && word(uc,STACK+8,4)==0x2011288a && word(uc,STACK+80,4)==12);
    CHECK(word(uc,STACK+12,4)==0xa5a5a5a5U);
    args[2]=64;CHECK(run_nt_case(env,0x36,args)==0 && word(uc,STACK+12,4)==0xa5a5a5a5U);
    CHECK(uc_mem_write(uc,STACK,canary,sizeof(canary))==UC_ERR_OK);
    args[2]=11;CHECK(run_nt_case(env,0x36,args)==0xc0000004U && word(uc,STACK+80,4)==12);
    CHECK(word(uc,STACK,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));
    args[2]=12;args[1]=STACK+4090;CHECK(run_nt_case(env,0x36,args)==0xc0000005U);
    CHECK(word(uc,STACK+80,4)==12 && word(uc,STACK+4090,6)==0);
    args[1]=STACK;args[3]=STACK+8;CHECK(run_nt_case(env,0x36,args)==0xc000000dU);
    CHECK(word(uc,STACK,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));
    args[3]=0;CHECK(run_nt_case(env,0x36,args)==0);
    CHECK(uc_mem_write(uc,STACK,canary,sizeof(canary))==UC_ERR_OK);args[3]=STACK+80;
    args[1]=STACK;args[0]=99;uint32_t status=0;uc_err error=UC_ERR_OK;
    CHECK(!pc_jf_environment_nt_call(env,0x36,args,writable,NULL,&status,&error));
    CHECK(error==UC_ERR_OK && status==0xc0000002U && word(uc,STACK+8,4)==0xa5a5a5a5U);
    pc_jf_environment_destroy(env);CHECK(uc_close(uc)==UC_ERR_OK);return 19;
}
static unsigned system_performance(void) {
    uc_engine *uc=engine();PCJitFreeProcessEnvironment *env=NULL;PCJitFreeProcessConfig c=config();
    CHECK(!pc_jf_environment_create(uc,&c,modules,2,1,TEB,&env));
    uint8_t canary[336];memset(canary,0xa5,sizeof(canary));CHECK(!uc_mem_write(uc,STACK,canary,sizeof(canary)));
    uint64_t a[6]={2,STACK,311,STACK+320};
    CHECK(run_nt_case(env,0x36,a)==0xc0000004U && word(uc,STACK+320,4)==312);
    CHECK(word(uc,STACK,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));
    a[2]=312;CHECK(run_nt_case(env,0x36,a)==0);
    CHECK(word(uc,STACK+52,4)>0 && word(uc,STACK+44,4)<=word(uc,STACK+52,4));
    CHECK(word(uc,STACK+48,4)<=word(uc,STACK+52,4));
    CHECK(word(uc,STACK+8,8)==0 && word(uc,STACK+24,8)==0 && word(uc,STACK+308,4)==0);
    CHECK(word(uc,STACK+312,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));
    a[2]=328;CHECK(run_nt_case(env,0x36,a)==0 && word(uc,STACK+312,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));
    a[3]=STACK+300;CHECK(run_nt_case(env,0x36,a)==0xc000000dU);
    a[3]=STACK+4094;CHECK(run_nt_case(env,0x36,a)==0xc0000005U);
    a[3]=STACK+320;a[1]=STACK+4090;CHECK(run_nt_case(env,0x36,a)==0xc0000005U);
    a[1]=STACK;a[3]=0;CHECK(run_nt_case(env,0x36,a)==0);
    pc_jf_environment_destroy(env);CHECK(!uc_close(uc));return 13;
}
static unsigned foreign_caller_metadata(void) {
    uc_engine *target=engine(),*caller=engine();PCJitFreeProcessEnvironment *env=NULL;
    PCJitFreeProcessConfig c=config();unsigned cases=0;
    CHECK(pc_jf_environment_create(target,&c,modules,2,1,TEB,&env)==UC_ERR_OK);
    uint8_t before[4096],after[4096];memset(before,0xa7,sizeof(before));
    CHECK(uc_mem_write(target,STACK,before,sizeof(before))==UC_ERR_OK);
    for(unsigned kind=26;kind<=43;kind++) {
        if(kind!=26 && kind!=27 && kind!=43)continue;
        uint64_t a[6]={UINT64_MAX,kind,STACK+64,kind==26 ? 8 : 128,STACK+256,0};
        uint32_t status=0;uc_err error=UC_ERR_OK;
        CHECK(pc_jf_environment_query_process(env,caller,a,writable,NULL,&status,&error) && !status && !error);
        CHECK(uc_mem_read(target,STACK,after,sizeof(after))==UC_ERR_OK && !memcmp(before,after,sizeof(before)));
        if(kind==26)CHECK(word(caller,STACK+64,8)==0 && word(caller,STACK+256,4)==8);
        else CHECK(word(caller,STACK+72,8)==STACK+80 && word(caller,STACK+256,4)==(kind==27 ? 42 : 34));
        cases++;
        a[3]=1;
        CHECK(pc_jf_environment_query_process(env,caller,a,writable,NULL,&status,&error) && status==0xc0000004U && !error);cases++;
        a[3]=kind==26 ? 8 : 128;a[2]=STACK+4090;
        CHECK(pc_jf_environment_query_process(env,caller,a,writable,NULL,&status,&error) && status==0xc0000005U && !error);cases++;
        CHECK(uc_mem_read(target,STACK,after,sizeof(after))==UC_ERR_OK && !memcmp(before,after,sizeof(before)));cases++;
    }
    pc_jf_environment_destroy(env);CHECK(uc_close(target)==UC_ERR_OK && uc_close(caller)==UC_ERR_OK);return cases;
}
int main(void) {
    unsigned cases=rounded_image_information()+system_information()+system_performance(); PCJitFreeProcessConfig c=config();
    uc_engine *uc=engine(); PCJitFreeProcessEnvironment *env=NULL;
    CHECK(pc_jf_environment_create(uc,&c,modules,2,1,TEB,&env)==UC_ERR_OK);cases++;
    CHECK(word(uc,TEB+0x1258,2)==0 && word(uc,TEB+0x125a,2)==522);
    CHECK(word(uc,TEB+0x1260,8)==TEB+0x1268 && word(uc,TEB+0x1268,2)==0);cases++;
    const uint64_t other_teb=TEB+0x2000;
    CHECK(pc_jf_environment_initialize_thread(env,other_teb)==UC_ERR_OK);
    CHECK(word(uc,other_teb+0x1260,8)==other_teb+0x1268 && word(uc,other_teb+0x125a,2)==522);
    uint16_t letter='x';CHECK(uc_mem_write(uc,TEB+0x1268,&letter,2)==UC_ERR_OK);
    CHECK(word(uc,other_teb+0x1268,2)==0);cases++;
    uint64_t activation=word(uc,TEB+0x2c8,8);
    CHECK(activation==TEB+0x290 && word(uc,activation,8)==0);
    CHECK(word(uc,activation+8,8)==activation+8 && word(uc,activation+16,8)==activation+8);
    CHECK(word(uc,activation+24,4)==0 && word(uc,activation+28,4)==1);cases++;
    uint64_t peb=word(uc,TEB+0x60,8), params=word(uc,peb+0x20,8), ldr=word(uc,peb+0x18,8);
    CHECK(word(uc,peb+0x10,8)==modules[1].base);
    CHECK(word(uc,params+0x70,2)==10 && word(uc,params+0x72,2)==12);
    CHECK(word(uc,word(uc,params+0x78,8),2)=='a');
    CHECK(word(uc,word(uc,params+0x80,8),4)==0);
    uint64_t first=word(uc,ldr+0x10,8), second=word(uc,first,8);
    CHECK(word(uc,first+0x30,8)==modules[1].base && word(uc,second+0x30,8)==modules[0].base);
    CHECK(word(uc,second,8)==ldr+0x10 && word(uc,ldr+0x18,8)==second);cases++;
    uint64_t a[6]={STACK,STACK+16,STACK+24};
    CHECK(run_nt_case(env,0x9e,a)==0 && word(uc,STACK+16,4)==0x409 && word(uc,STACK+24,8)==4);
    uint64_t locale=word(uc,STACK,8);
    CHECK(word(uc,locale,4)==0x04030201);
    CHECK(pc_jf_environment_access(env,locale,4,UC_PROT_READ));
    CHECK(!pc_jf_environment_access(env,locale,4,UC_PROT_WRITE));
    CHECK(!pc_jf_environment_access(env,peb,4,UC_PROT_EXEC));cases++;
    uint64_t sort[6]={9,0,0,STACK+32,STACK+40};
    CHECK(run_nt_case(env,0x9b,sort)==0 && word(uc,STACK+40,8)==4);
    uint64_t sortptr=word(uc,STACK+32,8); CHECK(sortptr!=locale);
    CHECK(run_nt_case(env,0x9b,sort)==0 && word(uc,STACK+32,8)==sortptr);cases++;
    sort[0]=99; CHECK(run_nt_case(env,0x9b,sort)==0xc0000034U);
    CHECK(word(uc,STACK+32,8)==sortptr);cases++;
    sort[0]=9;sort[2]=1;CHECK(run_nt_case(env,0x9b,sort)==0xc000000dU);cases++;
    sort[2]=0;sort[3]=STACK+4092; CHECK(run_nt_case(env,0x9b,sort)==0xc0000005U);cases++;
    uint64_t query[6]={UINT64_MAX,0,STACK+64,48,STACK+112};
    CHECK(run_nt_case(env,0x19,query)==0 && word(uc,STACK+72,8)==peb);
    CHECK(word(uc,STACK+96,8)==1 && word(uc,STACK+112,4)==48);cases++;
    query[1]=26;query[3]=8;CHECK(run_nt_case(env,0x19,query)==0 && word(uc,STACK+64,8)==0);cases++;
    query[3]=7;CHECK(run_nt_case(env,0x19,query)==0xc0000004U && word(uc,STACK+112,4)==8);cases++;
    query[0]=10;CHECK(run_nt_case(env,0x19,query)==0xc0000008U);cases++;
    query[0]=UINT64_MAX;
    for(unsigned kind=27;kind<=43;kind+=16) {
        query[1]=kind;query[2]=STACK+64;query[3]=0;query[4]=STACK+200;
        size_t required=kind==27 ? 42 : 34;
        CHECK(run_nt_case(env,0x19,query)==0xc0000004U && word(uc,STACK+200,4)==required);cases++;
        query[3]=required;
        CHECK(run_nt_case(env,0x19,query)==0 && word(uc,STACK+64,2)==required-18 &&
              word(uc,STACK+66,2)==required-16 && word(uc,STACK+72,8)==STACK+80);cases++;
        uint16_t text[12]={0};CHECK(uc_mem_read(uc,STACK+80,text,required-18)==UC_ERR_OK);
        CHECK(!memcmp(text+(kind==27 ? 4 : 0),path,sizeof(path)) && word(uc,STACK+64+required-2,2)==0);cases++;
        if(kind==27)CHECK(text[0]=='\\' && text[1]=='?' && text[2]=='?' && text[3]=='\\');
        query[3]=required-1;CHECK(run_nt_case(env,0x19,query)==0xc0000004U);cases++;
        query[3]=required;query[2]=STACK+4080;CHECK(run_nt_case(env,0x19,query)==0xc0000005U);cases++;
        query[2]=STACK+64;query[4]=STACK+65;CHECK(run_nt_case(env,0x19,query)==0xc000000dU);cases++;
        query[4]=STACK+4094;CHECK(run_nt_case(env,0x19,query)==0xc0000005U);cases++;
        query[4]=0;CHECK(run_nt_case(env,0x19,query)==0);cases++;
    }
    uint64_t language[6]={1,STACK+120};CHECK(run_nt_case(env,0x15,language)==0 && word(uc,STACK+120,4)==0x409);cases++;
    uint32_t status=0;uc_err error=UC_ERR_OK;
    CHECK(!pc_jf_environment_nt_call(env,0xffff,a,writable,NULL,&status,&error));cases++;
    pc_jf_environment_destroy(env);CHECK(uc_close(uc)==UC_ERR_OK);
    c=config();c.image_path_chars=1024;reject(c);cases++;
    c=config();c.command_line=NULL;reject(c);cases++;
    c=config();c.environment_chars=1;reject(c);cases++;
    c=config();c.environment=command;c.environment_chars=5;reject(c);cases++;
    c=config();c.module_name_count=1;reject(c);cases++;
    const char *badnames[]={"../ntdll.dll","a.exe"};c=config();c.module_names=badnames;reject(c);cases++;
    PCJitFreeNlsData duplicate[]={nls[0],nls[0]};c=config();c.nls=duplicate;reject(c);cases++;
    PCJitFreeNlsData large={0,0,bytes,16*1024*1024+1};c=config();c.nls=&large;c.nls_count=1;reject(c);cases++;
    c=config();c.locale_id=0;reject(c);cases++;
    for (unsigned i=0;i<25;i++) {
        c=config();uc=engine();env=NULL;
        CHECK(pc_jf_environment_create(uc,&c,modules,2,1,TEB,&env)==UC_ERR_OK);
        pc_jf_environment_destroy(env);CHECK(uc_close(uc)==UC_ERR_OK);
    }
    cases+=foreign_caller_metadata();
    cases+=gdi_table_ownership();
    cases+=processor_topology();
    cases+=interrupt_random_service();
    printf("{\"passed\":true,\"testCases\":%u,\"repeatedRuns\":25,\"hostExecutableAllocationRequested\":false,\"physicalIPhoneTested\":false,\"gtaVTested\":false}\n",cases);
    return 0;
}
