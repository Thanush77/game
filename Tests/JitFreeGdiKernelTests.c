// SPDX-License-Identifier: GPL-2.0-or-later
// Executes unchanged Wine GDI exports; only their imported API addresses are
// bound to the production logical-object provider, as in the Windows loader.
// Wine's pinned diagnostic channel DATA is configured quiet for isolation;
// full DLL/debug initialization is covered separately, not by this component.
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include <stdio.h>
static unsigned tests;
#define REQUIRE(c) do { if(!(c)) { fprintf(stderr,"GDI check failed line %d\n",__LINE__);exit(1); }tests++; } while(0)
static uint32_t export_rva(PCJitFreePEImage *image,const char *name) {
    uint8_t *b=image->bytes;uint32_t pe=loader_u32(b+60),rva=loader_u32(b+pe+24+112);
    uint8_t *e=b+rva;
    for(uint32_t i=0;i<loader_u32(e+24);i++) {
        if(!strcmp((char *)b+loader_u32(b+loader_u32(e+32)+4*i),name))
            return loader_u32(b+loader_u32(e+28)+4*loader_u16(b+loader_u32(e+36)+2*i));
    }
    REQUIRE(0);return 0;
}
static void bind_import(uc_engine *uc,PCJitFreePEImage *image,const char *name,uint64_t gate) {
    uint8_t *b=image->bytes;uint32_t pe=loader_u32(b+60),rva=loader_u32(b+pe+24+120);
    unsigned matches=0;
    for(uint8_t *d=b+rva;loader_u32(d+12);d+=20) {
        uint32_t lookup=loader_u32(d),iat=loader_u32(d+16);
        for(unsigned i=0;loader_u64(b+lookup+8*i);i++) {
            uint64_t hint=loader_u64(b+lookup+8*i);
            if(!(hint>>63) && !strcmp((char *)b+hint+2,name)) {
                REQUIRE(!uc_mem_write(uc,image->metadata.preferred_base+iat+8*i,&gate,8));matches++;
            }
        }
    }
    REQUIRE(matches==1);
}
static void api_gate(uc_engine *uc,uint64_t pc,uint32_t bytes,void *context) {
    (void)bytes;Process *p=context;uint64_t a[5]={0},value=0,sp=0,target=0;
    read_reg(uc,p,UC_X86_REG_RSP,&sp);REQUIRE(!uc_mem_read(uc,sp,&target,8));
    read_reg(uc,p,UC_X86_REG_RCX,&a[0]);read_reg(uc,p,UC_X86_REG_RDX,&a[1]);
    read_reg(uc,p,UC_X86_REG_R8,&a[2]);read_reg(uc,p,UC_X86_REG_R9,&a[3]);
    if(pc==GATES+0x100)value=p->user.dpi;
    else {
        uint32_t number=pc==GATES+0x110 ? 0x11c7 : 0x10bf;
        REQUIRE(gdi_nt_call(uc,p,number,a,&value));
    }
    write_reg(uc,p,UC_X86_REG_RAX,value);write_reg(uc,p,UC_X86_REG_RSP,sp+8);write_reg(uc,p,UC_X86_REG_RIP,target);
}
static uint64_t invoke(uc_engine *uc,Process *p,PCJitFreePEImage *image,const char *name,uint64_t a,uint64_t b,uint64_t c) {
    uint64_t sp=STACK+STACK_BYTES-256+8,end=RETURN_GATE,value=0;
    REQUIRE(!uc_mem_write(uc,sp,&end,8));
    write_reg(uc,p,UC_X86_REG_RCX,a);write_reg(uc,p,UC_X86_REG_RDX,b);write_reg(uc,p,UC_X86_REG_R8,c);
    write_reg(uc,p,UC_X86_REG_RSP,sp);
    uc_err error=uc_emu_start(uc,image->metadata.preferred_base+export_rva(image,name),end,1000000,10000);
    if(error) {
        uint64_t failed=0;uc_reg_read(uc,UC_X86_REG_RIP,&failed);
        fprintf(stderr,"Original %s(%llx,%llx,%llx) failed pc=%llx: %s\n",name,
            (unsigned long long)a,(unsigned long long)b,(unsigned long long)c,
            (unsigned long long)failed,uc_strerror(error));
    }
    REQUIRE(!error);
    uint64_t ip=0;read_reg(uc,p,UC_X86_REG_RIP,&ip);REQUIRE(ip==end && !p->result->status);
    read_reg(uc,p,UC_X86_REG_RAX,&value);return value;
}
static uint64_t gdi_test_call(uc_engine *uc,Process *p,uint32_t id,uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    uint64_t args[5]={a,b,c,d,0},value=0;REQUIRE(gdi_nt_call(uc,p,id,args,&value));return value;
}
static uint64_t read_word(uc_engine *uc,uint64_t address,size_t bytes) {
    uint64_t value=0;REQUIRE(!uc_mem_read(uc,address,&value,bytes));return value;
}
static void stock_tests(uc_engine *uc,Process *p,PCJitFreePEImage *image) {
    for(unsigned i=0;i<=20;i++) {
        uint64_t h=invoke(uc,p,image,"GetStockObject",i,0,0);
        if(i==9) { REQUIRE(!h);continue; }
        REQUIRE(h==gdi_handle(i,&p->gdi.objects[i]));
        unsigned type=(i<6 || i==18) ? 2 : (i<9 || i==19) ? 1 : i==15 ? 5 : i==20 ? 7 : 6;
        REQUIRE(invoke(uc,p,image,"GetObjectType",h,0,0)==type);
        uint64_t bytes=invoke(uc,p,image,"GetObjectW",h,0,0),out=STACK+4096;
        REQUIRE(bytes==p->gdi.objects[i].bytes && bytes);
        uint8_t poisoned[128];memset(poisoned,0xa5,sizeof(poisoned));REQUIRE(!uc_mem_write(uc,out,poisoned,sizeof(poisoned)));
        REQUIRE(invoke(uc,p,image,"GetObjectW",h,bytes,out)==bytes);
        uint8_t data[128];REQUIRE(!uc_mem_read(uc,out,data,sizeof(data)));
        REQUIRE(!memcmp(data,p->gdi.objects[i].data,bytes) && data[bytes]==0xa5);
        REQUIRE(gdi_test_call(uc,p,0x118f,h,0,0,0)==1 && gdi_object(p,h,NULL));
    }
    REQUIRE(!invoke(uc,p,image,"GetStockObject",9,0,0) && !invoke(uc,p,image,"GetStockObject",21,0,0) &&
        !invoke(uc,p,image,"GetStockObject",UINT32_MAX,0,0));
    // Original code selects DPI-specific stock slots, not a bypassed export.
    p->user.dpi=144;
    const unsigned requested[]={10,13,16,17},slots[]={9,21,22,23};
    for(unsigned i=0;i<4;i++)REQUIRE(invoke(uc,p,image,"GetStockObject",requested[i],0,0)==gdi_handle(slots[i],&p->gdi.objects[slots[i]]));
    p->user.dpi=96;
}
static void lifetime_tests(uc_engine *uc,Process *p,PCJitFreePEImage *image) {
    uint64_t out=STACK+4096,h=invoke(uc,p,image,"CreateSolidBrush",0x123456,0,0);
    REQUIRE(h && invoke(uc,p,image,"GetObjectType",h,0,0)==2);
    REQUIRE(invoke(uc,p,image,"GetObjectW",h,16,out)==16 && read_word(uc,out+4,4)==0x123456);
    // Wine permits low-word object aliases, while a stale full handle fails.
    REQUIRE(gdi_test_call(uc,p,0x11c7,h&0xffff,0,0,0)==16);
    REQUIRE(!gdi_test_call(uc,p,0x11c7,h^0x10000,16,out,0) && !gdi_test_call(uc,p,0x118f,h^0x10000,0,0,0));
    REQUIRE(gdi_test_call(uc,p,0x118f,h,0,0,0)==1 && !gdi_test_call(uc,p,0x118f,h,0,0,0));
    uint64_t again=gdi_test_call(uc,p,0x10bf,0xaabbcc,0,0,0);REQUIRE(again!=h && (again&0xffff)==(h&0xffff));
    REQUIRE(!gdi_test_call(uc,p,0x11c7,h,0,0,0) && gdi_test_call(uc,p,0x11c7,again,0,0,0)==16);
    REQUIRE(!gdi_test_call(uc,p,0x11c7,again,16,0x123000,0) && !p->result->status);
    uint8_t poison[32];memset(poison,0xcc,sizeof(poison));REQUIRE(!uc_mem_write(uc,out,poison,sizeof(poison)));
    REQUIRE(!gdi_test_call(uc,p,0x11c7,again,UINT32_MAX,out,0) && read_word(uc,out,8)==UINT64_C(0xcccccccccccccccc));
    for(unsigned bytes=0;bytes<20;bytes++) {
        REQUIRE(!uc_mem_write(uc,out,poison,sizeof(poison)));
        REQUIRE(gdi_test_call(uc,p,0x11c7,again,bytes,out,0)==(bytes>16 ? 16 : bytes));
        REQUIRE(read_word(uc,out+(bytes>16 ? 16 : bytes),1)==0xcc);
    }
    uint64_t pen=gdi_test_call(uc,p,0x10ba,1,(uint32_t)-3,0xabcdef,0);
    REQUIRE(pen && gdi_test_call(uc,p,0x11c7,pen,16,out,0)==16 && read_word(uc,out+4,4)==3 && read_word(uc,out+12,4)==0xabcdef);
    REQUIRE(!gdi_test_call(uc,p,0x11c7,pen,15,out,0) && !gdi_test_call(uc,p,0x10ba,7,1,0,0) && !gdi_test_call(uc,p,0x10ba,0,0x80000000,0,0));
    uint64_t nullpen=gdi_test_call(uc,p,0x10ba,5,99,0xffffff,0);
    REQUIRE(nullpen==gdi_handle(8,&p->gdi.objects[8]) && gdi_test_call(uc,p,0x11c7,nullpen,32,out,0)==32 &&
        read_word(uc,out,4)==5 && read_word(uc,out+4,4)==0);
    REQUIRE(!gdi_test_call(uc,p,0x10ba,0,1,0,again));
    uint8_t font[92]={0};loader_store(font,20,4);loader_store(font+16,500,4);
    loader_store(font+28,'A',2);REQUIRE(!uc_mem_write(uc,out,font,sizeof(font)));
    uint64_t hf=gdi_test_call(uc,p,0x1233,out,92,0,0);REQUIRE(hf && gdi_test_call(uc,p,0x11c7,hf,0,0,0)==92);
    REQUIRE(gdi_test_call(uc,p,0x11c7,hf,92,out+128,0)==92);
    uint8_t result[92];REQUIRE(!uc_mem_read(uc,out+128,result,sizeof(result)) && !memcmp(result,font,sizeof(font)));
    REQUIRE(!gdi_test_call(uc,p,0x1233,out,91,0,0) && !gdi_test_call(uc,p,0x1233,0x123000,92,0,0));
    REQUIRE(gdi_test_call(uc,p,0x118f,again,0,0,0) && gdi_test_call(uc,p,0x118f,pen,0,0,0) && gdi_test_call(uc,p,0x118f,hf,0,0,0));
    // Exhaustion and generation retirement are bounded without reviving stale IDs.
    for(unsigned i=0;i<PC_JF_GDI_OBJECT_LIMIT-PC_JF_GDI_STOCK_COUNT;i++)REQUIRE(gdi_test_call(uc,p,0x10bf,i,0,0,0));
    REQUIRE(!gdi_test_call(uc,p,0x10bf,0,0,0,0));
    for(unsigned i=PC_JF_GDI_STOCK_COUNT;i<PC_JF_GDI_OBJECT_LIMIT;i++)REQUIRE(gdi_test_call(uc,p,0x118f,gdi_handle(i,&p->gdi.objects[i]),0,0,0));
    unsigned slot=PC_JF_GDI_STOCK_COUNT;p->gdi.objects[slot].generation=254;
    uint64_t last=gdi_test_call(uc,p,0x10bf,1,0,0,0);REQUIRE((last&0xffff)==slot+32);
    REQUIRE(gdi_test_call(uc,p,0x118f,last,0,0,0));
    uint64_t next=gdi_test_call(uc,p,0x10bf,1,0,0,0);REQUIRE((next&0xffff)!=slot+32 && !gdi_test_call(uc,p,0x11c7,last,0,0,0));
    uint64_t args[8]={0},value=99;REQUIRE(!gdi_nt_call(uc,p,0x10ae,args,&value)); // no invented device context
}
int main(int argc,char **argv) {
    REQUIRE(argc==2);int fd=open(argv[1],O_RDONLY);struct stat st;PCJitFreePEImage *image=NULL;
    REQUIRE(fd>=0 && !fstat(fd,&st));REQUIRE(!pc_jf_pe_read(fd,(uint64_t)st.st_size,&image));close(fd);
    uc_engine *uc=NULL;REQUIRE(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    PCJitFreeModule module={.image=image->bytes,.base=image->metadata.preferred_base,.length=image->metadata.size,
        .sections=image->metadata.sections,.section_count=image->metadata.section_count};
    PCJitFreeResult result={0};Process p={.modules=&module,.count=1,.result=&result,.thread_count=1,.process_id=42};
    p.threads[0]=(JFThread){.stack=STACK,.stack_bytes=STACK_BYTES,.teb=TEB,.state=JF_RUNNABLE};
    p.user.width=1280;p.user.height=720;p.user.dpi=96;
    REQUIRE(!uc_mem_map_ptr(uc,module.base,module.length,7,module.image));
    REQUIRE(!uc_mem_map(uc,STACK,STACK_BYTES,3) && !uc_mem_map(uc,TEB,TEB_BYTES,3) && !uc_mem_map(uc,GATES,PAGE,5));
    const uint16_t path[]={'C',':','\\','g','.','e','x','e'},directory[]={'C',':','\\'},empty[]={0,0};
    const char *names[]={"gdi32.dll"};
    PCJitFreeProcessConfig config={.image_path=path,.image_path_chars=8,.command_line=path,.command_line_chars=8,
        .current_directory=directory,.current_directory_chars=3,.environment=empty,.environment_chars=2,
        .module_names=names,.module_name_count=1,.locale_id=0x409};
    REQUIRE(!pc_jf_environment_create(uc,&config,&module,1,0,TEB,&p.environment));
    uint64_t before=read_word(uc,0x730000f8,8);REQUIRE(!before && gdi_initialize(uc,&p));
    REQUIRE(read_word(uc,0x730000f8,8)==p.gdi.table && gdi_initialize(uc,&p));
    uint64_t self=TEB;REQUIRE(!uc_mem_write(uc,TEB+0x30,&self,8));write_reg(uc,&p,UC_X86_REG_GS_BASE,TEB);
    REQUIRE(pc_jf_environment_access(p.environment,p.gdi.table,PC_JF_GDI_TABLE_BYTES,UC_PROT_READ));
    REQUIRE(!pc_jf_environment_access(p.environment,p.gdi.table,1,UC_PROT_EXEC));
    uint64_t base=0,length=0,next=0;uint32_t protection=0;
    REQUIRE(pc_jf_environment_query_region(p.environment,p.gdi.table,&base,&length,&protection,&next)==1 &&
        base==p.gdi.table && length>PC_JF_GDI_TABLE_BYTES && protection==4);
    REQUIRE(!pc_jf_environment_access(p.environment,base+length,1,UC_PROT_READ));
    REQUIRE(read_word(uc,p.gdi.table+33*24+14,1)==16 && read_word(uc,p.gdi.table+33*24+16,8)==0);
    REQUIRE(read_word(uc,p.gdi.table+65535*24,8)==0); // full ABI extent, unused entries zero
    bind_import(uc,image,"GetDpiForSystem",GATES+0x100);
    bind_import(uc,image,"NtGdiExtGetObjectW",GATES+0x110);
    bind_import(uc,image,"NtGdiCreateSolidBrush",GATES+0x120);
    // The reviewed __wine_dbch_gdi byte is mutable per-process debug state,
    // not code. Leave all GDI instructions and the original disk file intact.
    uint8_t quiet=0;REQUIRE(!uc_mem_write(uc,module.base+0x731b8,&quiet,1));
    uc_hook hook;REQUIRE(!uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)api_gate,&p,GATES+0x100,GATES+0x120));
    stock_tests(uc,&p,image);lifetime_tests(uc,&p,image);
    // Guest-shared fields cannot manufacture a provider capability.
    uint8_t forged[24]={0};forged[14]=16;loader_store(forged+12,0x110,2);
    REQUIRE(!uc_mem_write(uc,p.gdi.table+3000*24,forged,sizeof(forged)));
    REQUIRE(!gdi_test_call(uc,&p,0x11c7,0x01100bb8,0,0,0));
    pc_jf_environment_destroy(p.environment);REQUIRE(!uc_close(uc));pc_jf_pe_destroy(image);
    printf("{\"passed\":true,\"testCases\":%u,\"originalWineGdiExports\":true,\"renderedFrame\":false,\"gtaVTested\":false}\n",tests);
    return 0;
}
