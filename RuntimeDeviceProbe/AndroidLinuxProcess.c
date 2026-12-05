#include "AndroidLinuxProcess.h"
#include <unicorn/unicorn.h>
#include <unicorn/arm64.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#ifdef __APPLE__
#include <sys/sysctl.h>
#endif

#define PAGE 4096ULL
#define MAX_IMAGE (128ULL<<20)
#define MAX_MAP (256ULL<<20)
#define MAX_MEMORY (512ULL<<20)
#define FD_COUNT 64
#define CALL_RECORD_COUNT 512
#define THREAD_COUNT 16
#define MASK (PAGE-1)
#define SIGNAL_TRAMPOLINE 0x7fff20000000ULL
#define SIGNAL_FRAME_SIZE 4688
#define SIGNAL_CONTEXT 304
#define SIGNAL_FP_CONTEXT (SIGNAL_CONTEXT+288)
typedef struct { int host; bool used,pipe,nonblocking; char *data; size_t size, offset; } descriptor;
typedef struct {uint64_t number,a[6],result,pc;uint32_t tid;} call_record;
typedef struct {
    uc_context *context;bool used,exited,waiting;
    uint32_t tid,wait_mask;uint64_t clear_tid,wait_address,robust_list,signal_mask;
    double wait_deadline;bool realtime;int64_t timeout_result;
    uint8_t alternate_stack[24];unsigned signal_depth;char name[16];
} guest_thread;
typedef struct {
    uc_engine *cpu;
    char root[PATH_MAX],program[512],output[16384],error[160],thread_name[16];
    size_t output_size;
    descriptor fds[FD_COUNT];
    uint64_t next_map,brk_start,brk_value,brk_mapped,robust_list,signal_mask;
    uint8_t signal_actions[65][32],alternate_stack[24];
    call_record calls[CALL_RECORD_COUNT];unsigned call_count,unsupported,fd_peak,fd_live;
    bool exited;int exit_code;uc_err cpu_error;
    uint64_t fault_address,fault_pc;int fault_type;
    unsigned signal_depth,signals_delivered,signal_returns;
    bool resume_requested;
    guest_thread threads[THREAD_COUNT];unsigned current_thread,threads_created,thread_peak,thread_switches;
    uint32_t next_tid;
} process;
typedef struct {uint64_t entry,phdr,phnum,brk;char interpreter[512];} image;
static uint16_t get16(const uint8_t *p){uint16_t v;memcpy(&v,p,2);return v;}
static uint32_t get32(const uint8_t *p){uint32_t v;memcpy(&v,p,4);return v;}
static uint64_t get64(const uint8_t *p){uint64_t v;memcpy(&v,p,8);return v;}
static void put32(uint8_t *p,uint32_t v){memcpy(p,&v,4);}
static void put64(uint8_t *p,uint64_t v){memcpy(p,&v,8);}
static uint64_t align_up(uint64_t n){return (n+MASK)&~MASK;}
static uint64_t reg(process *p,int n){uint64_t v=0;uc_reg_read(p->cpu,n,&v);return v;}
static int xreg(unsigned n){return n==29?UC_ARM64_REG_X29:n==30?UC_ARM64_REG_X30:UC_ARM64_REG_X0+(int)n;}
static void error(process *p,const char *text){snprintf(p->error,sizeof(p->error),"%s",text);}
static int linux_errno(int n) {
    switch(n) {
        case EPERM:return 1;case ENOENT:return 2;case EINTR:return 4;case EIO:return 5;
        case EBADF:return 9;case EAGAIN:return 11;case ENOMEM:return 12;case EACCES:return 13;
        case EFAULT:return 14;case EBUSY:return 16;case EEXIST:return 17;case ENOTDIR:return 20;
        case EISDIR:return 21;case EINVAL:return 22;case EMFILE:return 24;case ENOTTY:return 25;
        case EFBIG:return 27;case ENOSPC:return 28;case ESPIPE:return 29;case EROFS:return 30;
        case ENAMETOOLONG:return 36;case ENOSYS:return 38;case ELOOP:return 40;default:return 5;
    }
}
static bool accessible(process *p,uint64_t address,uint64_t size,uint32_t permissions) {
    if(address>UINT64_MAX-size)return false;
    if(!size)return true;
    uc_mem_region *regions=NULL;uint32_t count=0;
    if(uc_mem_regions(p->cpu,&regions,&count)!=UC_ERR_OK)return false;
    uint64_t cursor=address,end=address+size;
    while(cursor<end) {
        uint64_t next=cursor;
        for(uint32_t i=0;i<count;i++)if(regions[i].begin<=cursor&&regions[i].end>=cursor&&
            (regions[i].perms&permissions)==permissions) {next=regions[i].end+1;break;}
        if(next==cursor)break;
        cursor=next<end?next:end;
    }
    uc_free(regions);return cursor==end;
}
static bool read_mem(process *p,uint64_t a,void *buffer,size_t n) {
    return accessible(p,a,n,UC_PROT_READ)&&uc_mem_read(p->cpu,a,buffer,n)==UC_ERR_OK;
}
static bool write_mem(process *p,uint64_t a,const void *buffer,size_t n) {
    return accessible(p,a,n,UC_PROT_WRITE)&&uc_mem_write(p->cpu,a,buffer,n)==UC_ERR_OK;
}
static double clock_ms(bool realtime) {
    struct timespec now;clock_gettime(realtime?CLOCK_REALTIME:CLOCK_MONOTONIC,&now);
    return (double)now.tv_sec*1000+(double)now.tv_nsec/1e6;
}
static unsigned wake_futex(process *p,uint64_t address,uint32_t mask,unsigned count) {
    unsigned woken=0;
    for(unsigned i=0;i<THREAD_COUNT&&woken<count;i++) {
        guest_thread *t=p->threads+i;
        if(t->used&&!t->exited&&t->waiting&&t->wait_address==address&&(t->wait_mask&mask)) {
            uint64_t zero=0;t->waiting=false;uc_context_reg_write(t->context,UC_ARM64_REG_X0,&zero);woken++;
        }
    }
    return woken;
}
static int64_t clone_thread(process *p,const uint64_t *a) {
    const uint64_t required=0x10f00,allowed=0x13d0f00; // Shared VM/FS/files/signals and thread group.
    uint64_t flags=a[0];if((flags&required)!=required)return -22;
    if(flags&~allowed)return -38;
    if(!a[1]||(a[1]&15))return -22;
    if(!accessible(p,a[1]-16,16,UC_PROT_WRITE))return -14;
    if((flags&0x100000)&&!accessible(p,a[2],4,UC_PROT_WRITE))return -14;
    if((flags&0x1000000)&&!accessible(p,a[4],4,UC_PROT_WRITE))return -14;
    unsigned slot=THREAD_COUNT;
    for(unsigned i=0;i<THREAD_COUNT;i++)if(!p->threads[i].used||p->threads[i].exited){slot=i;break;}
    if(slot==THREAD_COUNT)return -11;
    uc_context *context=NULL;if(uc_context_alloc(p->cpu,&context)!=UC_ERR_OK)return -12;
    if(uc_context_save(p->cpu,context)!=UC_ERR_OK){uc_context_free(context);return -12;}
    uint64_t zero=0,sp=a[1],tls=a[3];
    if(uc_context_reg_write(context,UC_ARM64_REG_X0,&zero)!=UC_ERR_OK||
        uc_context_reg_write(context,UC_ARM64_REG_SP,&sp)!=UC_ERR_OK||
        ((flags&0x80000)&&uc_context_reg_write(context,UC_ARM64_REG_TPIDR_EL0,&tls)!=UC_ERR_OK)){
        uc_context_free(context);return -12;}
    uint32_t tid=++p->next_tid;
    if((flags&0x100000)&&!write_mem(p,a[2],&tid,4)){uc_context_free(context);return -14;}
    if((flags&0x1000000)&&!write_mem(p,a[4],&tid,4)){uc_context_free(context);return -14;}
    guest_thread *t=p->threads+slot;if(t->context)uc_context_free(t->context);
    memset(t,0,sizeof(*t));t->context=context;t->used=true;t->tid=tid;
    t->clear_tid=flags&0x200000?a[4]:0;t->signal_mask=p->signal_mask;
    put32(t->alternate_stack+8,2);memcpy(t->name,p->thread_name,16);
    p->threads_created++;unsigned live=0;
    for(unsigned i=0;i<THREAD_COUNT;i++)if(p->threads[i].used&&!p->threads[i].exited)live++;
    if(live>p->thread_peak)p->thread_peak=live;
    return tid;
}
static void exit_thread(process *p,int code) {
    guest_thread *t=p->threads+p->current_thread;t->exited=true;
    if(t->clear_tid){uint32_t zero=0;if(write_mem(p,t->clear_tid,&zero,4))wake_futex(p,t->clear_tid,UINT32_MAX,1);}
    if(t->tid==1000)p->exit_code=code;
    bool live=false;for(unsigned i=0;i<THREAD_COUNT;i++)if(p->threads[i].used&&!p->threads[i].exited)live=true;
    if(!live)p->exited=true;uc_emu_stop(p->cpu);
}
static void save_thread_fields(process *p) {
    guest_thread *t=p->threads+p->current_thread;
    t->signal_mask=p->signal_mask;t->signal_depth=p->signal_depth;t->robust_list=p->robust_list;
    memcpy(t->alternate_stack,p->alternate_stack,24);memcpy(t->name,p->thread_name,16);
}
static void load_thread_fields(process *p,unsigned index) {
    guest_thread *t=p->threads+index;p->current_thread=index;
    p->signal_mask=t->signal_mask;p->signal_depth=t->signal_depth;p->robust_list=t->robust_list;
    memcpy(p->alternate_stack,t->alternate_stack,24);memcpy(p->thread_name,t->name,16);
}
// Linux AArch64 UAPI layout: rt_sigframe contains siginfo (128) then
// ucontext; mcontext begins at ucontext+176, with a 16-aligned FPSIMD area.
// Sources: linux v6.1 arch/arm64/include/uapi/asm/{sigcontext,ucontext}.h
// and arch/arm64/kernel/signal.c. Only synchronous memory signals are
// implemented here. No native iOS signal, permission, or handler is changed.
static bool deliver_memory_signal(process *p) {
    const unsigned signal=11;const uint8_t *action=p->signal_actions[signal];
    uint64_t handler=get64(action),flags=get64(action+8),sp=reg(p,UC_ARM64_REG_SP);
    if(handler<=1||(p->signal_mask&(1ULL<<(signal-1)))||p->signal_depth>=8||p->signals_delivered>=128||
        !accessible(p,handler,4,UC_PROT_EXEC))return false;
    uint64_t top=sp;
    if((flags&0x08000000)&&!(get32(p->alternate_stack+8)&2)) {
        uint64_t base=get64(p->alternate_stack),size=get64(p->alternate_stack+16);
        if(base>UINT64_MAX-size)return false;
        if(sp<base||sp>=base+size)top=base+size;
    }
    if(top<SIGNAL_FRAME_SIZE+16)return false;
    uint64_t frame=(top-SIGNAL_FRAME_SIZE-16)&~15ULL;
    uint8_t bytes[SIGNAL_FRAME_SIZE+16]={0};
    put32(bytes,signal);
    bool permission=p->fault_type==UC_MEM_READ_PROT||p->fault_type==UC_MEM_WRITE_PROT||p->fault_type==UC_MEM_FETCH_PROT;
    put32(bytes+8,permission?2:1);put64(bytes+16,p->fault_address);
    memcpy(bytes+128+16,p->alternate_stack,24);
    put64(bytes+128+40,p->signal_mask);
    uint8_t *context=bytes+SIGNAL_CONTEXT;put64(context,p->fault_address);
    for(unsigned i=0;i<31;i++)put64(context+8+i*8,reg(p,xreg(i)));
    put64(context+256,sp);put64(context+264,p->fault_pc);put64(context+272,reg(p,UC_ARM64_REG_PSTATE));
    uint8_t *fp=bytes+SIGNAL_FP_CONTEXT;put32(fp,0x46508001);put32(fp+4,528);
    uint32_t fpsr=0,fpcr=0;uc_reg_read(p->cpu,UC_ARM64_REG_FPSR,&fpsr);uc_reg_read(p->cpu,UC_ARM64_REG_FPCR,&fpcr);
    put32(fp+8,fpsr);put32(fp+12,fpcr);
    for(unsigned i=0;i<32;i++)if(uc_reg_read(p->cpu,UC_ARM64_REG_Q0+(int)i,fp+16+i*16)!=UC_ERR_OK)return false;
    uint8_t *esr=fp+528;put32(esr,0x45535201);put32(esr+4,16);
    bool fetch=p->fault_type==UC_MEM_FETCH_UNMAPPED||p->fault_type==UC_MEM_FETCH_PROT;
    bool write=p->fault_type==UC_MEM_WRITE_UNMAPPED||p->fault_type==UC_MEM_WRITE_PROT;
    put64(esr+8,((uint64_t)(fetch?0x20:0x24)<<26)|(1ULL<<25)|(write?64:0)|(permission?15:7));
    put64(bytes+SIGNAL_FRAME_SIZE,reg(p,UC_ARM64_REG_X29));
    put64(bytes+SIGNAL_FRAME_SIZE+8,reg(p,UC_ARM64_REG_X30));
    if(!write_mem(p,frame,bytes,sizeof(bytes)))return false;
    uint64_t values[]={signal,frame,frame+128};
    for(int i=0;i<3;i++)uc_reg_write(p->cpu,UC_ARM64_REG_X0+i,&values[i]);
    uint64_t fp_address=frame+SIGNAL_FRAME_SIZE;
    uint64_t restorer=flags&0x04000000?get64(action+16):SIGNAL_TRAMPOLINE;
    if(!accessible(p,restorer,4,UC_PROT_EXEC))return false;
    uc_reg_write(p->cpu,UC_ARM64_REG_X29,&fp_address);uc_reg_write(p->cpu,UC_ARM64_REG_X30,&restorer);
    uc_reg_write(p->cpu,UC_ARM64_REG_SP,&frame);uc_reg_write(p->cpu,UC_ARM64_REG_PC,&handler);
    p->signal_mask|=get64(action+24);
    if(!(flags&0x40000000))p->signal_mask|=1ULL<<(signal-1);
    p->signal_mask&=~((1ULL<<8)|(1ULL<<18));
    if(flags&0x80000000)memset(p->signal_actions[signal],0,32);
    p->signal_depth++;p->signals_delivered++;return true;
}
static int64_t restore_signal(process *p) {
    uint64_t frame=reg(p,UC_ARM64_REG_SP);uint8_t bytes[SIGNAL_FRAME_SIZE];
    if((frame&15)||!p->signal_depth||!read_mem(p,frame,bytes,sizeof(bytes)))goto invalid;
    const uint8_t *context=bytes+SIGNAL_CONTEXT,*fp=bytes+SIGNAL_FP_CONTEXT;
    uint64_t sp=get64(context+256),pc=get64(context+264),state=get64(context+272);
    if((sp&15)||(pc&3)||(state&0x1f)||get32(fp)!=0x46508001||get32(fp+4)!=528)goto invalid;
    const uint8_t *end=fp+528;
    if(get32(end)==0x45535201&&get32(end+4)==16)end+=16;
    if(get32(end)||get32(end+4))goto invalid;
    for(unsigned i=0;i<31;i++){uint64_t v=get64(context+8+i*8);uc_reg_write(p->cpu,xreg(i),&v);}
    uc_reg_write(p->cpu,UC_ARM64_REG_SP,&sp);uc_reg_write(p->cpu,UC_ARM64_REG_PC,&pc);
    uc_reg_write(p->cpu,UC_ARM64_REG_PSTATE,&state);
    uint32_t fpsr=get32(fp+8),fpcr=get32(fp+12);
    uc_reg_write(p->cpu,UC_ARM64_REG_FPSR,&fpsr);uc_reg_write(p->cpu,UC_ARM64_REG_FPCR,&fpcr);
    for(unsigned i=0;i<32;i++)uc_reg_write(p->cpu,UC_ARM64_REG_Q0+(int)i,fp+16+i*16);
    p->signal_mask=get64(bytes+168)&~((1ULL<<8)|(1ULL<<18));
    memcpy(p->alternate_stack,bytes+144,24);
    p->signal_depth--;p->signal_returns++;p->resume_requested=true;uc_emu_stop(p->cpu);
    return (int64_t)get64(context+8);
invalid:
    error(p,"Invalid guest Linux signal-return frame");uc_emu_stop(p->cpu);return -14;
}
static bool read_string(process *p,uint64_t a,char *text,size_t capacity) {
    for(size_t i=0;i<capacity;i++) {
        if(a>UINT64_MAX-i||!read_mem(p,a+i,text+i,1))return false;
        if(!text[i])return true;
    }
    return false;
}
static uint64_t memory_bytes(process *p) {
    uc_mem_region *r=NULL;uint32_t count=0;uint64_t total=0;
    if(uc_mem_regions(p->cpu,&r,&count)!=UC_ERR_OK)return UINT64_MAX;
    for(uint32_t i=0;i<count;i++)total+=r[i].end-r[i].begin+1;
    uc_free(r);return total;
}
static bool overlaps(process *p,uint64_t address,uint64_t size) {
    uc_mem_region *r=NULL;uint32_t count=0;bool result=false;
    if(uc_mem_regions(p->cpu,&r,&count)!=UC_ERR_OK)return true;
    for(uint32_t i=0;i<count;i++)if(address<=r[i].end&&address+size>r[i].begin)result=true;
    uc_free(r);return result;
}
static bool unmap_range(process *p,uint64_t address,uint64_t size) {
    uc_mem_region *r=NULL;uint32_t count=0;
    if(uc_mem_regions(p->cpu,&r,&count)!=UC_ERR_OK)return false;
    bool ok=true;
    for(uint32_t i=0;i<count;i++) {
        uint64_t begin=address>r[i].begin?address:r[i].begin,end=address+size<r[i].end+1?address+size:r[i].end+1;
        if(begin<end&&uc_mem_unmap(p->cpu,begin,(size_t)(end-begin))!=UC_ERR_OK)ok=false;
    }
    uc_free(r);return ok;
}
static int resolve(process *p,const char *guest,char *host) {
    const char prefix[]="/data/data/com.winlator/files/rootfs";
    if(!strncmp(guest,prefix,sizeof(prefix)-1)&&(guest[sizeof(prefix)-1]=='/'||!guest[sizeof(prefix)-1]))guest+=sizeof(prefix)-1;
    char relative[PATH_MAX]={0};size_t length=0;unsigned depth=0;
    while(*guest) {
        while(*guest=='/')guest++;
        const char *end=guest;while(*end&&*end!='/')end++;
        size_t n=(size_t)(end-guest);
        if(n==1&&guest[0]=='.') {guest=end;continue;}
        // Retain internal '..' for realpath to resolve after any symlinks.
        // Reject lexical escapes as well as the canonical containment check.
        if(n==2&&guest[0]=='.'&&guest[1]=='.'){if(!depth)return 13;depth--;}
        else if(n)depth++;
        if(length+n+2>=sizeof(relative))return 36;
        if(n){relative[length++]='/';memcpy(relative+length,guest,n);length+=n;}
        guest=end;
    }
    char candidate[PATH_MAX];if(snprintf(candidate,sizeof(candidate),"%s%s",p->root,relative)>=(int)sizeof(candidate))return 36;
    if(!realpath(candidate,host))return linux_errno(errno);
    size_t root_length=strlen(p->root);
    if(strncmp(host,p->root,root_length)||(host[root_length]&&host[root_length]!='/'))return 13;
    return 0;
}
static int open_guest(process *p,const char *name) {
    char host[PATH_MAX];int e=resolve(p,name,host);if(e)return -e;
    int fd=open(host,O_RDONLY);return fd<0?-linux_errno(errno):fd;
}
static bool load_image(process *p,const char *name,uint64_t bias,image *result) {
    int fd=open_guest(p,name);if(fd<0){error(p,"Guest executable or interpreter not found");return false;}
    struct stat st;if(fstat(fd,&st)||st.st_size<64||st.st_size>(int64_t)MAX_IMAGE){close(fd);error(p,"Invalid ELF image size");return false;}
    size_t size=(size_t)st.st_size;uint8_t *bytes=malloc(size);
    if(!bytes){close(fd);error(p,"Host image allocation failed");return false;}
    size_t done=0;while(done<size){ssize_t n=pread(fd,bytes+done,size-done,(off_t)done);if(n<=0)break;done+=(size_t)n;}close(fd);
    bool ok=done==size&&!memcmp(bytes,"\177ELF\2\1\1",7)&&get16(bytes+18)==183&&get16(bytes+54)==56;
    uint16_t type=get16(bytes+16),count=get16(bytes+56);uint64_t phoff=get64(bytes+32);
    ok=ok&&(type==2||type==3)&&count&&count<=128&&phoff<=size&&(uint64_t)count*56<=size-phoff;
    if(type==2)bias=0;
    uint64_t low=UINT64_MAX,high=0;
    if(ok)for(unsigned i=0;i<count;i++) {
        const uint8_t *h=bytes+phoff+i*56;uint32_t kind=get32(h),flags=get32(h+4);
        uint64_t offset=get64(h+8),vaddr=get64(h+16),files=get64(h+32),memory=get64(h+40);
        if(kind==3) {
            if(!files||files>sizeof(result->interpreter)||offset>size||files>size-offset||bytes[offset+files-1]){ok=false;break;}
            memcpy(result->interpreter,bytes+offset,(size_t)files);
        }
        if(kind!=1)continue;
        if(offset>size||files>size-offset||files>memory||memory>MAX_IMAGE||vaddr>UINT64_MAX-bias-memory-MASK||
            (offset&MASK)!=(vaddr&MASK)||(flags&~7)){ok=false;break;}
        uint64_t start=(bias+vaddr)&~MASK,end=align_up(bias+vaddr+memory);
        if(start<65536||end<=start){ok=false;break;}
        if(start<low)low=start;if(end>high)high=end;
    }
    if(ok)ok=high>low&&high-low<=MAX_IMAGE&&!overlaps(p,low,high-low)&&memory_bytes(p)+high-low<=MAX_MEMORY;
    if(ok)ok=uc_mem_map(p->cpu,low,(size_t)(high-low),UC_PROT_ALL)==UC_ERR_OK;
    if(ok) {
        for(unsigned i=0;i<count;i++) {
            const uint8_t *h=bytes+phoff+i*56;if(get32(h)!=1)continue;
            uint64_t offset=get64(h+8),address=bias+get64(h+16),files=get64(h+32);
            if(files&&uc_mem_write(p->cpu,address,bytes+offset,(size_t)files)!=UC_ERR_OK){ok=false;break;}
            if(phoff>=offset&&phoff-offset+(uint64_t)count*56<=files)result->phdr=address+phoff-offset;
        }
        // Publish each ELF page's union of PT_LOAD permissions, including
        // inaccessible holes. Loading itself never executes guest bytes.
        uint64_t run_begin=low;uint32_t run_permissions=UINT32_MAX;
        for(uint64_t at=low;ok&&at<=high;at+=PAGE) {
            uint32_t permissions=0;
            for(unsigned i=0;at<high&&i<count;i++) {
                const uint8_t *h=bytes+phoff+i*56;if(get32(h)!=1)continue;
                uint64_t begin=(bias+get64(h+16))&~MASK,end=align_up(bias+get64(h+16)+get64(h+40));
                if(at>=begin&&at<end){uint32_t f=get32(h+4);permissions|=((f&4)?UC_PROT_READ:0)|((f&2)?UC_PROT_WRITE:0)|((f&1)?UC_PROT_EXEC:0);}
            }
            if(at==high||permissions!=run_permissions) {
                if(at>run_begin&&uc_mem_protect(p->cpu,run_begin,(size_t)(at-run_begin),run_permissions)!=UC_ERR_OK)ok=false;
                run_begin=at;run_permissions=permissions;
            }
        }
    }
    result->entry=bias+get64(bytes+24);result->phnum=count;result->brk=high;
    if(ok)ok=accessible(p,result->entry,4,UC_PROT_EXEC)&&result->phdr;
    free(bytes);if(!ok)error(p,"Invalid or unsupported ELF mapping");return ok;
}
static uint64_t push_bytes(process *p,uint64_t *sp,const void *bytes,size_t size) {
    *sp-=size;if(!write_mem(p,*sp,bytes,size))return 0;return *sp;
}
static bool initial_stack(process *p,const image *main_image,uint64_t interpreter_base,
                          unsigned argument_count,const char *const *arguments) {
    const uint64_t bottom=0x7fff10000000ULL;const size_t size=2*1024*1024;
    if(uc_mem_map(p->cpu,bottom,size,UC_PROT_READ|UC_PROT_WRITE)!=UC_ERR_OK)return false;
    uint64_t sp=bottom+size-16;uint64_t args[17]={0},envs[8]={0};
    uint64_t execfn=push_bytes(p,&sp,p->program,strlen(p->program)+1);
    const char *environment[]={"PATH=/usr/local/bin:/usr/bin:/bin","HOME=/home/xuser","LD_LIBRARY_PATH=/usr/lib","BOX64_LOG=1",
        "BOX64_LD_LIBRARY_PATH=/usr/lib/x86_64-linux-gnu"};
    const unsigned environment_count=sizeof(environment)/sizeof(*environment);
    // Linux places argument strings in increasing argv order followed by
    // environment strings. Box64's process-title update depends on this real
    // kernel layout, in addition to the ELF pointer/auxv calling convention.
    for(unsigned i=environment_count;i>0;i--)envs[i-1]=push_bytes(p,&sp,environment[i-1],strlen(environment[i-1])+1);
    unsigned argc=1+argument_count;
    for(unsigned i=argument_count;i>0;i--)args[i]=push_bytes(p,&sp,arguments[i-1],strlen(arguments[i-1])+1);
    args[0]=push_bytes(p,&sp,p->program,strlen(p->program)+1);
    uint8_t random[16];arc4random_buf(random,sizeof(random));uint64_t random_at=push_bytes(p,&sp,random,sizeof(random));
    const char platform[]="aarch64";uint64_t platform_at=push_bytes(p,&sp,platform,sizeof(platform));
    uint64_t aux[]={3,main_image->phdr,4,56,5,main_image->phnum,6,PAGE,7,interpreter_base,8,0,9,main_image->entry,
        11,1000,12,1000,13,1000,14,1000,15,platform_at,16,3,17,100,23,0,25,random_at,26,0,31,execfn,0,0};
    uint64_t words[80];size_t count=0;words[count++]=argc;
    for(unsigned i=0;i<argc;i++)words[count++]=args[i];words[count++]=0;
    for(unsigned i=0;i<environment_count;i++)words[count++]=envs[i];words[count++]=0;
    memcpy(words+count,aux,sizeof(aux));count+=sizeof(aux)/sizeof(*aux);
    sp=(sp-count*8)&~15ULL;
    return write_mem(p,sp,words,count*8)&&uc_reg_write(p->cpu,UC_ARM64_REG_SP,&sp)==UC_ERR_OK;
}
static void linux_stat(const struct stat *st,uint8_t *out) {
    memset(out,0,128);put64(out,(uint64_t)st->st_dev);put64(out+8,(uint64_t)st->st_ino);
    put32(out+16,(uint32_t)st->st_mode);put32(out+20,(uint32_t)st->st_nlink);put32(out+24,1000);put32(out+28,1000);
    put64(out+32,(uint64_t)st->st_rdev);put64(out+48,(uint64_t)st->st_size);put32(out+56,(uint32_t)st->st_blksize);put64(out+64,(uint64_t)st->st_blocks);
#ifdef __APPLE__
    put64(out+72,(uint64_t)st->st_atimespec.tv_sec);put64(out+80,(uint64_t)st->st_atimespec.tv_nsec);
    put64(out+88,(uint64_t)st->st_mtimespec.tv_sec);put64(out+96,(uint64_t)st->st_mtimespec.tv_nsec);
    put64(out+104,(uint64_t)st->st_ctimespec.tv_sec);put64(out+112,(uint64_t)st->st_ctimespec.tv_nsec);
#endif
}
static int publish_fd(process *p,int host,char *data,size_t size) {
    for(int i=3;i<FD_COUNT;i++)if(!p->fds[i].used){p->fds[i]=(descriptor){.host=host,.used=true,.data=data,.size=size};
        if(++p->fd_live>p->fd_peak)p->fd_peak=p->fd_live;return i;}
    if(host>=0)close(host);free(data);return -24;
}
static int open_virtual(process *p,const char *path) {
    if(!strcmp(path,"/proc/self/maps")) {
        uc_mem_region *regions=NULL;uint32_t count=0;if(uc_mem_regions(p->cpu,&regions,&count)!=UC_ERR_OK)return -12;
        size_t capacity=(size_t)count*96+1;char *data=calloc(1,capacity);size_t length=0;
        if(!data){uc_free(regions);return -12;}
        for(uint32_t i=0;i<count;i++)length+=(size_t)snprintf(data+length,capacity-length,"%llx-%llx %c%c%cp 00000000 00:00 0%s\n",
            (unsigned long long)regions[i].begin,(unsigned long long)(regions[i].end+1),regions[i].perms&1?'r':'-',regions[i].perms&2?'w':'-',regions[i].perms&4?'x':'-',
            regions[i].begin>=p->brk_start&&regions[i].end<p->brk_mapped?" [heap]":"");
        uc_free(regions);return publish_fd(p,-1,data,length);
    }
    if(!strcmp(path,"/proc/cpuinfo")) {
        const char text[]="processor\t: 0\nFeatures\t: fp asimd\nCPU architecture: 8\nHardware\t: HALLOW emulated ARM64\n";
        return publish_fd(p,-1,strdup(text),sizeof(text)-1);
    }
    int host=open_guest(p,path);return host<0?host:publish_fd(p,host,NULL,0);
}
static int64_t do_mmap(process *p,const uint64_t *a) {
    uint64_t address=a[0],size=a[1],prot=a[2],flags=a[3],offset=a[5];int fd=(int)a[4];
    if(!size||size>MAX_MAP||prot&~7ULL||offset&MASK||!(flags&2)||flags&1)return -22;
    size=align_up(size);if(memory_bytes(p)+size>MAX_MEMORY)return -12;
    if(!(flags&0x20)&&(fd<3||fd>=FD_COUNT||!p->fds[fd].used||p->fds[fd].host<0))return -9;
    if(flags&0x10) {
        if(address<65536||(address&MASK)||address>UINT64_MAX-size)return -22;
        if(!unmap_range(p,address,size))return -12;
    } else {
        address&=~MASK;
        bool automatic=!address||address<65536||address>UINT64_MAX-size||overlaps(p,address,size);
        if(automatic) {
            address=p->next_map;
            while(overlaps(p,address,size))address+=align_up(size)+PAGE;
            p->next_map=address+size+PAGE;
        }
        // An honored address hint must not relocate the default allocation
        // arena. Box64 probes very high addresses; later native dlopen maps
        // must not be interleaved into those probed x86/bridge regions.
    }
    if(uc_mem_map(p->cpu,address,(size_t)size,(uint32_t)prot)!=UC_ERR_OK)return -12;
    if(!(flags&0x20)) {
        uint8_t buffer[65536];uint64_t done=0;
        while(done<size) {
            size_t want=(size_t)(size-done);if(want>sizeof(buffer))want=sizeof(buffer);
            ssize_t got=pread(p->fds[fd].host,buffer,want,(off_t)(offset+done));
            if(got<0){int e=linux_errno(errno);unmap_range(p,address,size);return -e;}
            if(!got)break;
            if(uc_mem_write(p->cpu,address+done,buffer,(size_t)got)!=UC_ERR_OK){unmap_range(p,address,size);return -14;}
            done+=(uint64_t)got;
        }
    }
    return (int64_t)address;
}
static int64_t dispatch(process *p,uint64_t n,const uint64_t *a) {
    if(n==139)return restore_signal(p);
    if(n==94){p->exited=true;p->exit_code=(int)(a[0]&255);uc_emu_stop(p->cpu);return 0;}
    if(n==93){exit_thread(p,(int)(a[0]&255));return 0;}
    if(n==172)return 1000;
    if(n==178)return p->threads[p->current_thread].tid;
    if(n==96){p->threads[p->current_thread].clear_tid=a[0];return p->threads[p->current_thread].tid;}
    if(n==173)return 1;
    if(n>=174&&n<=177)return 1000;
    if(n==222)return do_mmap(p,a);
    if(n==220)return clone_thread(p,a);
    if(n==101||n==115) {
        bool realtime=n==115&&a[0]==0;bool absolute=n==115&&(a[1]&1);
        if(n==115&&(a[0]>1||(a[1]&~1ULL)))return -22;
        uint64_t at=n==101?a[0]:a[2],timeout[2];if(!read_mem(p,at,timeout,16))return -14;
        if((int64_t)timeout[0]<0||timeout[1]>=1000000000)return -22;
        double until=(double)timeout[0]*1000+(double)timeout[1]/1e6;
        if(!absolute)until+=clock_ms(realtime);if(until<=clock_ms(realtime))return 0;
        guest_thread *t=p->threads+p->current_thread;t->waiting=true;t->wait_address=0;t->wait_mask=0;
        t->wait_deadline=until;t->realtime=realtime;t->timeout_result=0;uc_emu_stop(p->cpu);return 0;
    }
    if(n==98) {
        if(a[0]&3)return -22;uint32_t value;if(!read_mem(p,a[0],&value,4))return -14;
        unsigned operation=(unsigned)(a[1]&127);
        if(operation==1||operation==10){
            if((int32_t)a[2]<0||(operation==10&&!a[5]))return -22;
            return wake_futex(p,a[0],operation==10?(uint32_t)a[5]:UINT32_MAX,(unsigned)a[2]);}
        if(operation==0||operation==9) {
            if(operation==9&&!a[5])return -22;
            if(value!=(uint32_t)a[2])return -11;
            guest_thread *t=p->threads+p->current_thread;
            double deadline=0;bool realtime=(a[1]&256)!=0;
            if(realtime&&operation==0)return -38;
            if(a[3]){uint64_t timeout[2];if(!read_mem(p,a[3],timeout,16))return -14;
                if((int64_t)timeout[0]<0||timeout[1]>=1000000000)return -22;
                deadline=(double)timeout[0]*1000+(double)timeout[1]/1e6;
                if(operation==0)deadline+=clock_ms(false);
                if(deadline<=clock_ms(realtime))return -110;}
            t->waiting=true;t->wait_address=a[0];t->wait_mask=operation==9?(uint32_t)a[5]:UINT32_MAX;
            t->wait_deadline=deadline;t->realtime=realtime;t->timeout_result=-110;uc_emu_stop(p->cpu);return 0;
        }
        p->unsupported++;return -38;
    }
    if(n==59) {
        if(a[1]&~0x80800ULL)return -22;if(!accessible(p,a[0],8,UC_PROT_WRITE))return -14;
        int native[2];if(pipe(native))return -linux_errno(errno);
        if(a[1]&0x800)for(int i=0;i<2;i++)fcntl(native[i],F_SETFL,O_NONBLOCK);
        if(a[1]&0x80000)for(int i=0;i<2;i++)fcntl(native[i],F_SETFD,FD_CLOEXEC);
        int first=publish_fd(p,native[0],NULL,0);if(first<0){close(native[1]);return first;}
        int second=publish_fd(p,native[1],NULL,0);
        if(second<0){close(p->fds[first].host);p->fds[first].used=false;p->fd_live--;return second;}
        p->fds[first].pipe=p->fds[second].pipe=true;p->fds[first].nonblocking=p->fds[second].nonblocking=(a[1]&0x800)!=0;
        uint8_t bytes[8];put32(bytes,(uint32_t)first);put32(bytes+4,(uint32_t)second);return write_mem(p,a[0],bytes,8)?0:-14;
    }
    if(n==215){if((a[0]&MASK)||!a[1]||a[1]>MAX_MAP)return -22;return unmap_range(p,a[0],align_up(a[1]))?0:-12;}
    if(n==226){uint64_t size=align_up(a[1]);if((a[0]&MASK)||a[2]&~7ULL||a[1]>MAX_MAP)return -22;
        if(!a[1])return 0;if(!accessible(p,a[0],size,0))return -12;
        return uc_mem_protect(p->cpu,a[0],(size_t)size,(uint32_t)a[2])==UC_ERR_OK?0:-12;}
    if(n==214){if(!a[0])return (int64_t)p->brk_value;
        if(a[0]<p->brk_start||a[0]-p->brk_start>MAX_MAP)return (int64_t)p->brk_value;
        uint64_t end=align_up(a[0]);if(end>p->brk_mapped){uint64_t size=end-p->brk_mapped;
            if(memory_bytes(p)+size>MAX_MEMORY||overlaps(p,p->brk_mapped,size)||uc_mem_map(p->cpu,p->brk_mapped,(size_t)size,3)!=UC_ERR_OK)return (int64_t)p->brk_value;p->brk_mapped=end;}
        p->brk_value=a[0];return (int64_t)p->brk_value;}
    if(n==56){char path[4096];if(!read_string(p,a[1],path,sizeof(path)))return -14;
        if((int32_t)a[0]!=-100)return -9;
        if(a[2]&3||a[2]&(64|512|1024))return -30;return open_virtual(p,path);}
    if(n==57){int fd=(int)a[0];if(fd<3||fd>=FD_COUNT||!p->fds[fd].used)return -9;
        if(p->fds[fd].host>=0)close(p->fds[fd].host);free(p->fds[fd].data);memset(&p->fds[fd],0,sizeof(descriptor));p->fd_live--;return 0;}
    if(n==63){int fd=(int)a[0];if(fd<3||fd>=FD_COUNT||!p->fds[fd].used)return -9;
        if(a[2]>MAX_IMAGE||!accessible(p,a[1],a[2],UC_PROT_WRITE))return -14;
        descriptor *d=p->fds+fd;size_t size=(size_t)a[2];uint8_t *buffer=malloc(size?size:1);if(!buffer)return -12;ssize_t got;
        if(d->data){if(size>d->size-d->offset)size=d->size-d->offset;memcpy(buffer,d->data+d->offset,size);d->offset+=size;got=(ssize_t)size;}
        else {
            if(d->pipe&&size){struct pollfd pollfd={.fd=d->host,.events=POLLIN};
                if(poll(&pollfd,1,0)==0){free(buffer);if(d->nonblocking)return -11;error(p,"Blocking pipe read requires guest thread scheduling");uc_emu_stop(p->cpu);return -38;}}
            got=read(d->host,buffer,size);
        }
        int64_t result=got<0?-linux_errno(errno):got;
        if(got>0&&!write_mem(p,a[1],buffer,(size_t)got))result=-14;free(buffer);return result;}
    if(n==64){if(a[0]!=1&&a[0]!=2)return -9;if(a[2]>MAX_IMAGE)return -22;
        uint8_t buffer[4096];uint64_t done=0;while(done<a[2]){size_t size=(size_t)(a[2]-done);if(size>sizeof(buffer))size=sizeof(buffer);
            if(!read_mem(p,a[1]+done,buffer,size))return done?(int64_t)done:-14;
            size_t retained=size;if(retained>sizeof(p->output)-p->output_size-1)retained=sizeof(p->output)-p->output_size-1;
            memcpy(p->output+p->output_size,buffer,retained);p->output_size+=retained;done+=size;}return (int64_t)done;}
    if(n==66){if(a[2]>1024)return -22;int64_t total=0;for(uint64_t i=0;i<a[2];i++){
        uint8_t pair[16];if(!read_mem(p,a[1]+i*16,pair,16))return total?total:-14;
        uint64_t args[]={a[0],get64(pair),get64(pair+8),0,0,0};int64_t v=dispatch(p,64,args);if(v<0)return total?total:v;total+=v;}return total;}
    if(n==62){int fd=(int)a[0];if(fd<3||fd>=FD_COUNT||!p->fds[fd].used)return -9;
        if(p->fds[fd].data)return -29;off_t v=lseek(p->fds[fd].host,(off_t)a[1],(int)a[2]);return v<0?-linux_errno(errno):v;}
    if(n==80||n==79){struct stat st;uint64_t destination=n==80?a[1]:a[2];
        if(!accessible(p,destination,128,UC_PROT_WRITE))return -14;
        if(n==80&&a[0]<3){uint8_t bytes[128]={0};put64(bytes+8,10+a[0]);put32(bytes+16,0010600);
            put32(bytes+20,1);put32(bytes+24,1000);put32(bytes+28,1000);put32(bytes+56,4096);
            return write_mem(p,destination,bytes,sizeof(bytes))?0:-14;}
        if(n==80){int fd=(int)a[0];if(fd<3||fd>=FD_COUNT||!p->fds[fd].used)return -9;
            if(p->fds[fd].data){uint8_t bytes[128]={0};put64(bytes+8,(uint64_t)(100+fd));put32(bytes+16,0100444);put32(bytes+20,1);put32(bytes+24,1000);put32(bytes+28,1000);put32(bytes+56,4096);return write_mem(p,destination,bytes,128)?0:-14;}
            if(fstat(p->fds[fd].host,&st))return -linux_errno(errno);}
        else {if((int32_t)a[0]!=-100)return -9;char path[4096],host[PATH_MAX];if(!read_string(p,a[1],path,sizeof(path)))return -14;
            int e=resolve(p,path,host);if(e)return -e;if(stat(host,&st))return -linux_errno(errno);}
        uint8_t bytes[128];linux_stat(&st,bytes);return write_mem(p,destination,bytes,sizeof(bytes))?0:-14;}
    if(n==78){if((int32_t)a[0]!=-100)return -9;char path[4096];if(!read_string(p,a[1],path,sizeof(path)))return -14;
        if(strcmp(path,"/proc/self/exe"))return -22;size_t size=strlen(p->program);if(a[3]<size)size=(size_t)a[3];return write_mem(p,a[2],p->program,size)?(int64_t)size:-14;}
    if(n==48){char path[4096],host[PATH_MAX];if((int32_t)a[0]!=-100)return -9;if(!read_string(p,a[1],path,sizeof(path)))return -14;
        if(a[2]&2)return -30;int e=resolve(p,path,host);return e?-e:0;}
    if(n==17){const char cwd[]="/";if(a[1]<sizeof(cwd))return -34;return write_mem(p,a[0],cwd,sizeof(cwd))?sizeof(cwd):-14;}
    if(n==160){uint8_t data[390]={0};const char *fields[]={"Linux","hallow","6.1.0","HALLOW user-mode compatibility","aarch64","local"};
        for(unsigned i=0;i<6;i++)snprintf((char*)data+i*65,65,"%s",fields[i]);return write_mem(p,a[0],data,sizeof(data))?0:-14;}
    if(n==113){clockid_t id;if(a[0]==0||a[0]==5)id=CLOCK_REALTIME;else if(a[0]==1||a[0]==4||a[0]==6)id=CLOCK_MONOTONIC;else return -22;
        struct timespec t;if(clock_gettime(id,&t))return -linux_errno(errno);uint8_t bytes[16];put64(bytes,(uint64_t)t.tv_sec);put64(bytes+8,(uint64_t)t.tv_nsec);return write_mem(p,a[1],bytes,16)?0:-14;}
    if(n==278){if(a[1]>65536||a[2]&~3ULL)return -22;if(!accessible(p,a[0],a[1],UC_PROT_WRITE))return -14;
        uint8_t *bytes=malloc(a[1]?a[1]:1);if(!bytes)return -12;arc4random_buf(bytes,(size_t)a[1]);bool ok=write_mem(p,a[0],bytes,(size_t)a[1]);free(bytes);return ok?(int64_t)a[1]:-14;}
    if(n==99){if(a[1]!=24)return -22;p->robust_list=a[0];return 0;}
    if(n==134){if(!a[0]||a[0]>64||a[0]==9||a[0]==19||a[3]!=8)return -22;uint8_t action[32];
        if(a[1]&&!read_mem(p,a[1],action,sizeof(action)))return -14;
        if(a[2]&&!write_mem(p,a[2],p->signal_actions[a[0]],32))return -14;
        if(a[1])memcpy(p->signal_actions[a[0]],action,32);return 0;}
    if(n==135){if(a[3]!=8||a[0]>2)return -22;uint64_t mask=0;if(a[1]&&!read_mem(p,a[1],&mask,8))return -14;
        if(a[2]&&!write_mem(p,a[2],&p->signal_mask,8))return -14;
        if(a[1])p->signal_mask=a[0]==0?p->signal_mask|mask:a[0]==1?p->signal_mask&~mask:mask;
        p->signal_mask&=~((1ULL<<8)|(1ULL<<18));return 0;}
    if(n==132){uint8_t stack[24];if(a[0]&&!read_mem(p,a[0],stack,24))return -14;
        if(a[1]&&!write_mem(p,a[1],p->alternate_stack,24))return -14;if(a[0])memcpy(p->alternate_stack,stack,24);return 0;}
    if(n==261){if(a[0]&&a[0]!=1000)return -3;if(a[1]>15)return -22;if(a[2])return -1;
        uint64_t limits[2]={UINT64_MAX,UINT64_MAX};if(a[1]==7)limits[0]=limits[1]=FD_COUNT;
        if(a[1]==3)limits[0]=limits[1]=2*1024*1024;if(a[1]==9)limits[0]=limits[1]=MAX_MEMORY;
        return !a[3]||write_mem(p,a[3],limits,sizeof(limits))?0:-14;}
    if(n==167){if(a[0]==15){return read_mem(p,a[1],p->thread_name,16)?0:-14;}if(a[0]==16)return write_mem(p,a[1],p->thread_name,16)?0:-14;return -22;}
    if(n==29)return -25;
    if(n==124){uc_emu_stop(p->cpu);return 0;}
    if(n==283&&a[0]==0)return 0; // No optional membarrier operations supported.
    p->unsupported++;return -38;
}
static void syscall_hook(uc_engine *cpu,uint32_t interrupt,void *opaque) {
    process *p=opaque;if(interrupt!=2){uint64_t at=reg(p,UC_ARM64_REG_PC);uint32_t instruction=0;uc_mem_read(cpu,at,&instruction,4);
        snprintf(p->error,sizeof(p->error),"Unhandled ARM64 exception %u at %llx, instruction %08x",interrupt,(unsigned long long)at,instruction);
        uc_emu_stop(cpu);return;}
    uint64_t n=reg(p,UC_ARM64_REG_X8),args[6];for(int i=0;i<6;i++)args[i]=reg(p,UC_ARM64_REG_X0+i);
    int64_t value=dispatch(p,n,args);call_record *record=p->calls+(p->call_count++%CALL_RECORD_COUNT);
    record->number=n;memcpy(record->a,args,sizeof(args));record->result=(uint64_t)value;record->pc=reg(p,UC_ARM64_REG_PC);
    record->tid=p->threads[p->current_thread].tid;
    uint64_t result=(uint64_t)value;uc_reg_write(cpu,UC_ARM64_REG_X0,&result);
}
static bool fault_hook(uc_engine *cpu,uc_mem_type type,uint64_t address,int size,int64_t value,void *opaque) {
    (void)cpu;(void)size;(void)value;process *p=opaque;p->fault_type=type;p->fault_address=address;p->fault_pc=reg(p,UC_ARM64_REG_PC);return false;
}
static void json_string(FILE *out,const char *text) {
    fputc('"',out);for(const unsigned char *p=(const unsigned char*)text;*p;p++){
        if(*p=='"'||*p=='\\')fprintf(out,"\\%c",*p);else if(*p<32)fprintf(out,"\\u%04x",*p);else fputc(*p,out);
    }fputc('"',out);
}
int pc_android_linux_process_argv(const char *root,const char *program,unsigned argument_count,
                                 const char *const *arguments,const char *report_path) {
    if(!root||!program||!report_path||argument_count>16||(argument_count&&!arguments))return 2;
    for(unsigned i=0;i<argument_count;i++)if(!arguments[i]||strlen(arguments[i])>4096)return 2;
    process *p=calloc(1,sizeof(*p));if(!p)return 2;double elapsed=0;image main_image={0},interpreter={0};uc_hook hook=0,fault=0;
    bool ok=realpath(root,p->root)&&strlen(program)<sizeof(p->program);if(ok)snprintf(p->program,sizeof(p->program),"%s",program);
    if(!ok)error(p,"Invalid owned root/program");p->next_map=0x5000000000ULL;put32(p->alternate_stack+8,2);
    if(ok){p->cpu_error=uc_open(UC_ARCH_ARM64,UC_MODE_ARM,&p->cpu);ok=p->cpu_error==UC_ERR_OK;}
    if(ok)ok=load_image(p,program,0x40000000,&main_image);
    uint64_t entry=main_image.entry,interpreter_base=0x7000000000ULL;
    if(ok&&main_image.interpreter[0]){ok=load_image(p,main_image.interpreter,interpreter_base,&interpreter);entry=interpreter.entry;}
    else interpreter_base=0;
    p->brk_start=p->brk_value=p->brk_mapped=main_image.brk;
    if(ok)ok=initial_stack(p,&main_image,interpreter_base,argument_count,arguments);
    if(ok){const uint32_t trampoline[]={0xd2801168,0xd4000001};
        ok=uc_mem_map(p->cpu,SIGNAL_TRAMPOLINE,PAGE,UC_PROT_READ|UC_PROT_EXEC)==UC_ERR_OK&&
            uc_mem_write(p->cpu,SIGNAL_TRAMPOLINE,trampoline,sizeof(trampoline))==UC_ERR_OK;}
    uint64_t cpacr=3ULL<<20,initial_pstate=0;
    if(ok)ok=uc_reg_write(p->cpu,UC_ARM64_REG_CPACR_EL1,&cpacr)==UC_ERR_OK&&
        uc_reg_write(p->cpu,UC_ARM64_REG_PSTATE,&initial_pstate)==UC_ERR_OK;
    // Supply the virtual kernel configuration required for ordinary EL0
    // timer reads and userspace cache maintenance; these are guest registers.
    uc_arm64_cp_reg timer={.crn=14,.crm=1,.op0=3,.op1=0,.op2=0,.val=3};
    uc_arm64_cp_reg control={.crn=1,.crm=0,.op0=3,.op1=0,.op2=0};
    if(ok)ok=uc_reg_write(p->cpu,UC_ARM64_REG_CP_REG,&timer)==UC_ERR_OK&&
        uc_reg_read(p->cpu,UC_ARM64_REG_CP_REG,&control)==UC_ERR_OK;
    control.val|=(1ULL<<15)|(1ULL<<26)|(1ULL<<14);
    if(ok)ok=uc_reg_write(p->cpu,UC_ARM64_REG_CP_REG,&control)==UC_ERR_OK;
    if(ok)ok=uc_hook_add(p->cpu,&hook,UC_HOOK_INTR,(void*)syscall_hook,p,1,0)==UC_ERR_OK&&
        uc_hook_add(p->cpu,&fault,UC_HOOK_MEM_INVALID,(void*)fault_hook,p,1,0)==UC_ERR_OK;
    if(ok){guest_thread *main=p->threads;main->used=true;main->tid=1000;p->next_tid=1000;
        p->threads_created=p->thread_peak=1;save_thread_fields(p);
        uc_reg_write(p->cpu,UC_ARM64_REG_PC,&entry);
        ok=uc_context_alloc(p->cpu,&main->context)==UC_ERR_OK&&uc_context_save(p->cpu,main->context)==UC_ERR_OK;}
    if(ok){struct timespec start,end;clock_gettime(CLOCK_MONOTONIC,&start);
        unsigned next=0;
        while(elapsed<15000&&!p->exited&&!p->error[0]) {
            unsigned chosen=THREAD_COUNT;bool timed_waiter=false;
            for(unsigned i=0;i<THREAD_COUNT;i++) {
                guest_thread *t=p->threads+i;
                if(t->used&&!t->exited&&t->waiting&&t->wait_deadline) {
                    if(clock_ms(t->realtime)>=t->wait_deadline){uint64_t value=(uint64_t)t->timeout_result;
                        t->waiting=false;uc_context_reg_write(t->context,UC_ARM64_REG_X0,&value);}
                    else timed_waiter=true;
                }
            }
            for(unsigned i=0;i<THREAD_COUNT;i++){unsigned index=(next+i)%THREAD_COUNT;guest_thread *t=p->threads+index;
                if(t->used&&!t->exited&&!t->waiting){chosen=index;break;}}
            if(chosen==THREAD_COUNT) {
                if(!timed_waiter){error(p,"All guest threads are waiting without a supported wake source");break;}
                const struct timespec delay={.tv_sec=0,.tv_nsec=1000000};nanosleep(&delay,NULL);
                clock_gettime(CLOCK_MONOTONIC,&end);elapsed=(double)(end.tv_sec-start.tv_sec)*1000+(double)(end.tv_nsec-start.tv_nsec)/1e6;
                continue;
            }
            if(chosen!=p->current_thread)p->thread_switches++;
            load_thread_fields(p,chosen);guest_thread *active=p->threads+chosen;
            if(uc_context_restore(p->cpu,active->context)!=UC_ERR_OK){error(p,"Guest thread restoration failed");break;}
            entry=reg(p,UC_ARM64_REG_PC);next=(chosen+1)%THREAD_COUNT;
            p->resume_requested=false;
            p->cpu_error=uc_emu_start(p->cpu,entry,0,(uint64_t)((15000-elapsed)*1000),200000);
            clock_gettime(CLOCK_MONOTONIC,&end);
            elapsed=(double)(end.tv_sec-start.tv_sec)*1000+(double)(end.tv_nsec-start.tv_nsec)/1e6;
            if(p->exited||p->error[0])break;
            bool memory_fault=p->cpu_error==UC_ERR_READ_UNMAPPED||p->cpu_error==UC_ERR_WRITE_UNMAPPED||
                p->cpu_error==UC_ERR_FETCH_UNMAPPED||p->cpu_error==UC_ERR_READ_PROT||
                p->cpu_error==UC_ERR_WRITE_PROT||p->cpu_error==UC_ERR_FETCH_PROT;
            if(memory_fault&&deliver_memory_signal(p))p->cpu_error=UC_ERR_OK;
            if(p->cpu_error!=UC_ERR_OK)break;
            save_thread_fields(p);
            if(!active->exited&&uc_context_save(p->cpu,active->context)!=UC_ERR_OK){error(p,"Guest thread save failed");break;}
        }
        if(elapsed>=15000&&!p->exited&&!p->error[0])error(p,"Guest process time budget exhausted");}
    unsigned closed=0;for(int i=3;i<FD_COUNT;i++)if(p->fds[i].used){if(p->fds[i].host>=0)close(p->fds[i].host);free(p->fds[i].data);closed++;}
    bool completed=ok&&p->cpu_error==UC_ERR_OK&&p->exited&&!p->exit_code&&!p->error[0];
    FILE *out=fopen(report_path,"w");if(!out){for(unsigned i=0;i<THREAD_COUNT;i++)if(p->threads[i].context)uc_context_free(p->threads[i].context);
        if(p->cpu)uc_close(p->cpu);free(p);return 3;}
    fprintf(out,"{\"scope\":\"Experimental ARM64 Linux userspace process\",\"completed\":%s,\"exited\":%s,\"exitCode\":%d,\"cpuError\":%d,\"elapsedMs\":%.3f,\"output\":",
        completed?"true":"false",p->exited?"true":"false",p->exit_code,p->cpu_error,elapsed);json_string(out,p->output);
    fputs(",\"error\":",out);json_string(out,p->error);
    fprintf(out,",\"faultAddress\":\"%llx\",\"faultPC\":\"%llx\",\"faultType\":%d,\"rip\":\"%llx\",\"syscalls\":%u,\"unsupportedCalls\":%u,\"fdPeak\":%u,\"fdsReleasedOnCleanup\":%u,\"recentCalls\":[",
        (unsigned long long)p->fault_address,(unsigned long long)p->fault_pc,p->fault_type,(unsigned long long)(p->cpu?reg(p,UC_ARM64_REG_PC):0),p->call_count,p->unsupported,p->fd_peak,closed);
    unsigned count=p->call_count<CALL_RECORD_COUNT?p->call_count:CALL_RECORD_COUNT,start=p->call_count-count;
    for(unsigned i=0;i<count;i++){call_record *r=p->calls+((start+i)%CALL_RECORD_COUNT);fprintf(out,"%s{\"number\":%llu,\"result\":%lld,\"tid\":%u,\"pc\":\"%llx\",\"args\":[",i?",":"",(unsigned long long)r->number,(long long)r->result,r->tid,(unsigned long long)r->pc);
        for(unsigned j=0;j<6;j++)fprintf(out,"%s\"%llx\"",j?",":"",(unsigned long long)r->a[j]);fputs("]}",out);}
    fputs("],\"arm64Registers\":[",out);
    for(unsigned i=0;i<31;i++)fprintf(out,"%s\"%llx\"",i?",":"",(unsigned long long)(p->cpu?reg(p,xreg(i)):0));
    fprintf(out,"],\"threadsCreated\":%u,\"threadPeak\":%u,\"threadSwitches\":%u,\"memorySignalsDelivered\":%u,\"signalReturns\":%u,\"androidBooted\":false,\"guestGPUAccelerationTested\":false,\"gameplayQualified\":false,\"fpsQualified\":false}\n",p->threads_created,p->thread_peak,p->thread_switches,p->signals_delivered,p->signal_returns);
    fclose(out);for(unsigned i=0;i<THREAD_COUNT;i++)if(p->threads[i].context)uc_context_free(p->threads[i].context);
    if(p->cpu)uc_close(p->cpu);free(p);return completed?0:1;
}
int pc_android_linux_process(const char *root,const char *program,const char *argument,const char *report_path) {
    return pc_android_linux_process_argv(root,program,argument&&*argument?1:0,&argument,report_path);
}
int pc_android_linux_debugger_state(void) {
#ifdef __APPLE__
    int mib[]={CTL_KERN,KERN_PROC,KERN_PROC_PID,getpid()};struct kinfo_proc info={0};size_t size=sizeof(info);
    if(sysctl(mib,4,&info,&size,NULL,0)||size!=sizeof(info))return -1;
    return (info.kp_proc.p_flag&P_TRACED)?1:0;
#else
    return -1;
#endif
}
#ifdef PC_ANDROID_LINUX_CLI
int main(int argc,char **argv){if(argc<4){fprintf(stderr,"usage: process root program [arguments ...] report.json\n");return 2;}
    return pc_android_linux_process_argv(argv[1],argv[2],(unsigned)(argc-4),(const char *const *)(argv+3),argv[argc-1]);}
#endif
