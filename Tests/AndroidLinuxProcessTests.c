// Authored Linux ABI boundary and signal-context checks. No game input.
#include "../RuntimeDeviceProbe/AndroidLinuxProcess.c"

static unsigned checks;
#define CHECK(value) do { checks++; if(!(value)) { \
    fprintf(stderr,"check %u failed at line %d: %s\n",checks,__LINE__,#value);exit(1); \
} } while(0)

int main(int argc,char **argv) {
    CHECK(argc==2);
    process *p=calloc(1,sizeof(*p));CHECK(p!=NULL);
    CHECK(realpath(argv[1],p->root)!=NULL);
    CHECK(uc_open(UC_ARCH_ARM64,UC_MODE_ARM,&p->cpu)==UC_ERR_OK);
    CHECK(uc_mem_map(p->cpu,0x100000,0x10000,UC_PROT_READ|UC_PROT_WRITE)==UC_ERR_OK);
    CHECK(uc_mem_map(p->cpu,0x200000,PAGE,UC_PROT_READ|UC_PROT_EXEC)==UC_ERR_OK);
    CHECK(uc_mem_map(p->cpu,SIGNAL_TRAMPOLINE,PAGE,UC_PROT_READ|UC_PROT_EXEC)==UC_ERR_OK);
    char host[PATH_MAX];CHECK(resolve(p,"/usr/local/bin/box64",host)==0);
    CHECK(resolve(p,"/usr/local/bin/../bin/box64",host)==0);
    CHECK(resolve(p,"/../etc/passwd",host)==13);
    CHECK(resolve(p,"/usr/local/share/escape",host)==13);
    CHECK(!read_mem(p,0,host,1));CHECK(!write_mem(p,0x200000,host,1));
    CHECK(!accessible(p,UINT64_MAX-3,8,0));
    uint64_t args[6]={0};CHECK(dispatch(p,98765,args)==-38);
    args[0]=0x100001;args[1]=4096;CHECK(dispatch(p,226,args)==-22);
    args[0]=0x200000;args[1]=PAGE;args[2]=2;
    CHECK(dispatch(p,226,args)==0);CHECK(!accessible(p,0x200000,1,UC_PROT_EXEC));
    args[2]=5;CHECK(dispatch(p,226,args)==0);
    args[0]=0;args[1]=PAGE;args[2]=3;args[3]=0x11;
    CHECK(dispatch(p,222,args)==-22); // Shared mapping is unsupported.
    args[0]=9;args[1]=0;args[2]=0;args[3]=8;CHECK(dispatch(p,134,args)==-22);
    args[0]=2;args[1]=0x100000;args[2]=0;args[3]=8;
    uint64_t mask=UINT64_MAX;CHECK(write_mem(p,0x100000,&mask,8));CHECK(dispatch(p,135,args)==0);
    CHECK(!(p->signal_mask&((1ULL<<8)|(1ULL<<18))));p->signal_mask=0;
    uint64_t sp=0x10fff0,pc=0x200004,state=0xa0000000;
    uc_reg_write(p->cpu,UC_ARM64_REG_SP,&sp);uc_reg_write(p->cpu,UC_ARM64_REG_PC,&pc);
    uc_reg_write(p->cpu,UC_ARM64_REG_PSTATE,&state);
    for(unsigned i=0;i<31;i++){uint64_t v=0x12340000+i;uc_reg_write(p->cpu,xreg(i),&v);}
    for(unsigned i=0;i<32;i++){uint64_t v[2]={0x11110000+i,0x22220000+i};uc_reg_write(p->cpu,UC_ARM64_REG_Q0+(int)i,v);}
    uint32_t fpcr=0x00400000,fpsr=0x08000011;
    uc_reg_write(p->cpu,UC_ARM64_REG_FPCR,&fpcr);uc_reg_write(p->cpu,UC_ARM64_REG_FPSR,&fpsr);
    p->fault_pc=pc;p->fault_address=0x300000;p->fault_type=UC_MEM_WRITE_PROT;
    CHECK(!deliver_memory_signal(p)); // A default fault must not be ignored.
    put64(p->signal_actions[11],0x200000);put64(p->signal_actions[11]+8,4);
    CHECK(deliver_memory_signal(p));CHECK(p->signals_delivered==1);CHECK(p->signal_depth==1);
    uint64_t frame=reg(p,UC_ARM64_REG_SP);CHECK(!(frame&15));CHECK(reg(p,UC_ARM64_REG_X0)==11);
    uint8_t bytes[SIGNAL_FRAME_SIZE];CHECK(read_mem(p,frame,bytes,sizeof(bytes)));
    CHECK(get32(bytes)==11&&get32(bytes+8)==2&&get64(bytes+16)==0x300000);
    CHECK(get64(bytes+304+8+29*8)==0x1234001d);
    CHECK(get64(bytes+304+8+30*8)==0x1234001e);
    CHECK(get64(bytes+304+256)==sp&&get64(bytes+304+264)==pc);
    CHECK(get64(bytes+304+272)==state);
    CHECK(get32(bytes+592)==0x46508001&&get32(bytes+596)==528);
    CHECK(get32(bytes+600)==fpsr&&get32(bytes+604)==fpcr);
    CHECK(get32(bytes+1120)==0x45535201&&get32(bytes+1124)==16);
    CHECK((get64(bytes+1128)&64)!=0);
    put64(bytes+312,0x456789); // A handler may change the saved return register.
    CHECK(write_mem(p,frame,bytes,sizeof(bytes)));
    CHECK(restore_signal(p)==0x456789);CHECK(p->signal_returns==1&&p->signal_depth==0);
    CHECK(reg(p,UC_ARM64_REG_X0)==0x456789);
    for(unsigned i=1;i<31;i++)CHECK(reg(p,xreg(i))==0x12340000+i);
    CHECK(reg(p,UC_ARM64_REG_SP)==sp&&reg(p,UC_ARM64_REG_PC)==pc);
    CHECK(reg(p,UC_ARM64_REG_PSTATE)==state);
    for(unsigned i=0;i<32;i++){
        uint64_t v[2]={0};uc_reg_read(p->cpu,UC_ARM64_REG_Q0+(int)i,v);
        CHECK(v[0]==0x11110000+i&&v[1]==0x22220000+i);
    }
    uint32_t restored=0;uc_reg_read(p->cpu,UC_ARM64_REG_FPCR,&restored);CHECK(restored==fpcr);
    uc_reg_read(p->cpu,UC_ARM64_REG_FPSR,&restored);CHECK(restored==fpsr);
    CHECK(restore_signal(p)==-14);CHECK(strstr(p->error,"Invalid guest Linux signal-return")!=NULL);
    uc_close(p->cpu);free(p);printf("{\"passed\":true,\"checks\":%u}\n",checks);return 0;
}
