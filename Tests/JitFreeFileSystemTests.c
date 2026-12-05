// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeFileSystem.h"
#include "JitFreePEImage.h"
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#define CHECK(c) do { if (!(c)) { fprintf(stderr,"failed line %d\n",__LINE__);exit(1); } } while(0)
#define BASE 0x1000000ULL
#define IO (BASE+32)
#define ATTR (BASE+256)
#define STR (BASE+320)
#define TEXT (BASE+384)
#define DATA (BASE+4096)
static uc_engine *uc;
static PCJitFreeFileSystem *fs;
static PCJitFreeResult result;
static unsigned cases;
int32_t NtQueryPerformanceCounter(int64_t *v,int64_t *f) { *v=12345;if(f)*f=10000000;return 0; }
int32_t NtQuerySystemTime(int64_t *v) { *v=134039664000000000LL;return 0; }
static int access_memory(void *ctx,uint64_t address,size_t size,uint32_t permission) {
    (void)ctx;
    if (pc_jf_files_access(fs,address,size,permission)) return 1;
    return permission && !(permission&~(UC_PROT_READ|UC_PROT_WRITE)) &&
        address>=BASE && size<=8192 && address-BASE<=8192-size;
}
static void store(uint64_t address,const void *value,size_t bytes) {
    CHECK(uc_mem_write(uc,address,value,bytes)==UC_ERR_OK);
}
static uint64_t word(uint64_t address,size_t bytes) {
    uint64_t value=0;CHECK(uc_mem_read(uc,address,&value,bytes)==UC_ERR_OK);return value;
}
static uint32_t invoke(uint32_t id,const uint64_t args[11]) {
    uint32_t status=0;uc_err error=UC_ERR_OK;
    CHECK(pc_jf_files_nt_call(fs,id,args,access_memory,NULL,&status,&error));
    CHECK(error==UC_ERR_OK);return status;
}
static void child_loader_path_cases(int root) {
    const char *valid="c:\\SAMPLE.BIN";uint16_t text[1024];size_t length=strlen(valid);int fd=-1;
    for(size_t i=0;i<length;i++)text[i]=(unsigned char)valid[i];
    CHECK(pc_jf_files_open_executable_at(root,text,length,&fd)==0 && fd>=0);
    char value=0;CHECK(read(fd,&value,1)==1 && value=='1' && (fcntl(fd,F_GETFL)&O_ACCMODE)==O_RDONLY);
    close(fd);cases++;
    const char *invalid[]={"C:\\..\\sample.bin","C:\\nested\\..\\sample.bin","C:\\escape.bin",
        "C:\\escape-dir\\passwd","C:\\pipe","C:\\nested","C:\\absent.bin","C:\\sample.bin:stream",
        "D:\\sample.bin","sample.bin","C:\\sample.bin\\","C:\\sample.bin/secret"};
    for(size_t n=0;n<sizeof(invalid)/sizeof(invalid[0]);n++) {
        length=strlen(invalid[n]);for(size_t i=0;i<length;i++)text[i]=(unsigned char)invalid[n][i];fd=42;
        CHECK(pc_jf_files_open_executable_at(root,text,length,&fd)!=0 && fd==-1);cases++;
    }
    const uint16_t malformed[]={'C',':','\\',0xd800,'x'};fd=42;
    CHECK(pc_jf_files_open_executable_at(root,malformed,5,&fd)!=0 && fd==-1);cases++;
    CHECK(pc_jf_files_open_executable_at(root,NULL,5,&fd)!=0 && fd==-1);cases++;
    CHECK(pc_jf_files_open_executable_at(root,text,1024,&fd)!=0 && fd==-1);cases++;
    CHECK(pc_jf_files_open_executable_at(-1,text,5,&fd)!=0 && fd==-1);cases++;
    CHECK(pc_jf_files_open_executable_at(root,text,5,NULL)!=0);cases++;
}
static void name_flags(const char *value,uint32_t flags) {
    size_t count=strlen(value);CHECK(count<=1024);
    uint16_t text[1024];for (size_t i=0;i<count;i++) text[i]=(unsigned char)value[i];
    store(TEXT,text,count*2);
    uint8_t string[16]={0},attr[48]={0};uint16_t bytes=(uint16_t)(count*2);
    uint32_t length=48;uint64_t buffer=TEXT,string_address=STR;
    memcpy(string,&bytes,2);memcpy(string+2,&bytes,2);memcpy(string+8,&buffer,8);
    memcpy(attr,&length,4);memcpy(attr+16,&string_address,8);memcpy(attr+24,&flags,4);
    store(STR,string,16);store(ATTR,attr,48);
}
static void name(const char *value) { name_flags(value,0x40); }
static uint32_t open_file(const char *path,uint32_t access,uint32_t sharing,uint64_t *handle) {
    name(path);uint64_t args[11]={BASE,access,ATTR,IO,0,0x80,sharing,1,0x60,0,0};
    uint32_t status=invoke(0x55,args);if (handle) *handle=word(BASE,8);return status;
}
static uint32_t read_file(uint64_t handle,uint64_t data,size_t bytes,int64_t *offset) {
    uint64_t args[11]={handle,0,0,0,IO,data,bytes,offset ? BASE+64 : 0,0};
    if (offset) store(BASE+64,offset,8);
    return invoke(0x06,args);
}
static void close_file(uint64_t handle) { uint64_t args[11]={handle};CHECK(invoke(0x0f,args)==0); }
static uint32_t create_section(uint64_t,uint32_t,uint32_t,int64_t,uint64_t *);
static uint32_t map_section(uint64_t,uint32_t,int64_t,uint64_t,uint64_t,uint64_t *);
static uint32_t open_directory(const char *path,uint32_t access,uint64_t *handle) {
    name(path);uint64_t args[11]={BASE,access,ATTR,IO,3,0x21};
    uint32_t status=invoke(0x33,args);if(handle)*handle=word(BASE,8);return status;
}
static uint32_t open_with_flags(const char *path,uint32_t flags,int is_open,uint64_t *handle) {
    name_flags(path,flags);
    uint64_t create[11]={BASE,0x80100080,ATTR,IO,0,0x80,1,1,0x60,0,0};
    uint64_t open_args[11]={BASE,0x80100080,ATTR,IO,1,0x60};
    uint32_t status=invoke(is_open ? 0x33 : 0x55,is_open ? open_args : create);
    if(handle)*handle=word(BASE,8);
    return status;
}
static void attribute_flag_cases(void) {
    uint64_t h=0;
    // kernelbase CreateFileW adds OBJ_INHERIT for SECURITY_ATTRIBUTES.bInheritHandle.
    CHECK(open_with_flags("\\??\\C:\\sample.bin",0x42,0,&h)==0 && h);
    CHECK(pc_jf_files_handle_inheritable(fs,h)==1);
    CHECK(read_file(h,DATA,1,NULL)==0 && word(DATA,1)=='1');close_file(h);
    CHECK(pc_jf_files_handle_inheritable(fs,h)==-1);cases++;
    CHECK(open_with_flags("\\??\\C:\\sample.bin",0x40,0,&h)==0 && pc_jf_files_handle_inheritable(fs,h)==0);
    close_file(h);cases++;
    // Without OBJ_CASE_INSENSITIVE the exact name still opens. (Whether another
    // case fails depends on the host volume's own case sensitivity.)
    CHECK(open_with_flags("\\??\\C:\\sample.bin",0x2,1,&h)==0 && pc_jf_files_handle_inheritable(fs,h)==1);
    close_file(h);cases++;
    // OPENIF, FORCE_ACCESS_CHECK, IGNORE_IMPERSONATED_DEVICEMAP and DONT_REPARSE.
    const uint32_t accepted[]={0xc2,0x440,0x840,0x1040,0x1cc2};
    for(unsigned i=0;i<sizeof(accepted)/sizeof(accepted[0]);i++) {
        CHECK(open_with_flags("\\??\\C:\\sample.bin",accepted[i],(int)(i&1),&h)==0);
        CHECK(pc_jf_files_handle_inheritable(fs,h)==((accepted[i]&2) ? 1 : 0));close_file(h);cases++;
    }
    // PERMANENT, EXCLUSIVE and OPENLINK are real flags this module does not provide.
    const uint32_t unsupported[]={0x50,0x60,0x140};
    for(unsigned i=0;i<sizeof(unsupported)/sizeof(unsupported[0]);i++) {
        CHECK(open_with_flags("\\??\\C:\\sample.bin",unsupported[i],(int)(i&1),&h)==0xc00000bbU);
        CHECK(h==0 && word(IO,4)==0xc00000bbU);cases++;
    }
    // Undefined bits and a user-mode OBJ_KERNEL_HANDLE are invalid parameters.
    const uint32_t invalid[]={0x41,0x44,0x48,0x240,0x2040,0x80000040U};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
        CHECK(open_with_flags("\\??\\C:\\sample.bin",invalid[i],(int)(i&1),&h)==0xc000000dU);
        CHECK(h==0 && word(IO,4)==0xc000000dU);cases++;
    }
    uint64_t args[11]={ATTR,DATA};
    name_flags("\\??\\C:\\sample.bin",0x42);CHECK(invoke(0x3d,args)==0 && word(DATA+32,4)==0x80);cases++;
    name_flags("\\??\\C:\\sample.bin",0x240);CHECK(invoke(0x3d,args)==0xc000000dU);cases++;
    name_flags("\\??\\C:\\sample.bin",0x60);CHECK(invoke(0xbe,args)==0xc00000bbU);cases++;
    // A security descriptor or quality-of-service record stays explicitly unsupported.
    uint64_t pointer=DATA,create[11]={BASE,0x80100080,ATTR,IO,0,0x80,1,1,0x60,0,0};
    name_flags("\\??\\C:\\sample.bin",0x42);store(ATTR+32,&pointer,8);
    CHECK(invoke(0x55,create)==0xc00000bbU && word(BASE,8)==0);cases++;
    name_flags("\\??\\C:\\sample.bin",0x42);store(ATTR+40,&pointer,8);
    CHECK(invoke(0x55,create)==0xc00000bbU && word(BASE,8)==0);cases++;
    CHECK(pc_jf_files_handle_inheritable(NULL,1)==-1 && pc_jf_files_handle_inheritable(fs,0)==-1);cases++;
}
static uint8_t chunk_pattern(size_t i) { return (uint8_t)(i*7+3); }
static void check_pattern(uint64_t address,size_t first,size_t bytes,size_t sentinel_bytes) {
    uint8_t value[4096];CHECK(bytes+sentinel_bytes<=sizeof(value));
    CHECK(uc_mem_read(uc,address,value,bytes+sentinel_bytes)==UC_ERR_OK);
    for(size_t i=0;i<bytes;i++)CHECK(value[i]==chunk_pattern(first+i));
    for(size_t i=bytes;i<bytes+sentinel_bytes;i++)CHECK(value[i]==0xa5);
}
static uint64_t file_position(uint64_t handle) {
    uint64_t query[11]={handle,IO,BASE+128,8,14};
    CHECK(invoke(0x11,query)==0);return word(BASE+128,8);
}
static void chunked_read_cases(void) {
    // chunked.bin holds 5000 bytes, byte i == chunk_pattern(i). The 8 KiB test
    // window cannot hold a 16 MiB buffer, so small chunk sizes drive the same
    // loop through hundreds of host reads per request.
    uint8_t sentinel[4096];memset(sentinel,0xa5,sizeof(sentinel));
    uint64_t h=0;CHECK(open_file("\\??\\C:\\chunked.bin",0x80100080,1,&h)==0);
    const size_t chunks[]={7,1,4096,0,SIZE_MAX};
    for(unsigned k=0;k<sizeof(chunks)/sizeof(chunks[0]);k++) {
        pc_jf_files_set_read_chunk(fs,chunks[k]);
        int64_t offset=0;store(DATA,sentinel,sizeof(sentinel));
        CHECK(read_file(h,DATA,4000,&offset)==0 && word(IO,4)==0 && word(IO+8,8)==4000);
        check_pattern(DATA,0,4000,96);CHECK(file_position(h)==4000);cases++;
        // A request past the end returns the remaining bytes as success.
        offset=3000;store(DATA,sentinel,sizeof(sentinel));
        CHECK(read_file(h,DATA,4000,&offset)==0 && word(IO+8,8)==2000);
        check_pattern(DATA,3000,2000,2000);CHECK(file_position(h)==5000);cases++;
        // At or beyond the end nothing is transferred.
        offset=5000;CHECK(read_file(h,DATA,10,&offset)==0xc0000011U && word(IO+8,8)==0);
        offset=9000;CHECK(read_file(h,DATA,10,&offset)==0xc0000011U && word(IO+8,8)==0);cases++;
        // FILE_USE_FILE_POINTER_POSITION continues across chunk boundaries.
        offset=1000;CHECK(read_file(h,DATA,3000,&offset)==0 && word(IO+8,8)==3000);
        offset=-2;store(DATA,sentinel,sizeof(sentinel));
        CHECK(read_file(h,DATA,4000,&offset)==0 && word(IO+8,8)==1000);
        check_pattern(DATA,4000,1000,1000);CHECK(file_position(h)==5000);cases++;
        // Implicit position (no offset pointer) also advances by the bytes read.
        offset=0;CHECK(read_file(h,DATA,13,&offset)==0);
        CHECK(read_file(h,DATA,4000,NULL)==0 && word(IO+8,8)==4000);check_pattern(DATA,13,4000,0);
        CHECK(file_position(h)==4013);cases++;
    }
    pc_jf_files_set_read_chunk(fs,0);
    // A destination that is not wholly writable faults before any host read,
    // leaving the buffer and file position unchanged.
    int64_t offset=100;store(DATA,sentinel,sizeof(sentinel));
    CHECK(read_file(h,DATA+100,4000,&offset)==0xc0000005U && word(IO+8,8)==0);
    check_pattern(DATA,0,0,4096);CHECK(file_position(h)==4013);cases++;
    // Lengths beyond the former 16 MiB cap are no longer refused as unsupported;
    // they are validated against guest memory like any other request.
    const uint64_t large[]={0x0107c234,0x01000001,0xffffffffULL};
    for(unsigned i=0;i<sizeof(large)/sizeof(large[0]);i++) {
        offset=0;CHECK(read_file(h,DATA,(size_t)large[i],&offset)==0xc0000005U && word(IO+8,8)==0);cases++;
    }
    // The IOSB may not overlap the destination, whatever the chunk size.
    pc_jf_files_set_read_chunk(fs,7);offset=0;
    CHECK(read_file(h,IO-8,64,&offset)==0xc000000dU);cases++;
    pc_jf_files_set_read_chunk(fs,0);close_file(h);
}
// The process-wide read hook sees every host range before it is read, and a
// failing hook fails that read, section view or image with its own status.
typedef struct { unsigned calls,fail_at;int fd;uint64_t offset[16],length[16]; } HookLog;
static HookLog hook_log;
static uint32_t record_hook(void *context,int fd,uint64_t offset,uint64_t length) {
    HookLog *log=context;CHECK(log==&hook_log);
    unsigned i=log->calls++;if(i<16) { log->offset[i]=offset;log->length[i]=length; }
    log->fd=fd;
    return log->fail_at && log->calls==log->fail_at ? 0xc0000185U : 0;
}
static void read_hook_cases(void) {
    uint64_t h=0,s=0,v=0;
    CHECK(open_file("\\??\\C:\\chunked.bin",0x80100080,1,&h)==0);
    memset(&hook_log,0,sizeof(hook_log));pc_jf_files_set_read_hook(record_hook,&hook_log);
    pc_jf_files_set_read_chunk(fs,1000);int64_t offset=500;
    CHECK(read_file(h,DATA,2500,&offset)==0 && word(IO+8,8)==2500);check_pattern(DATA,500,2500,0);
    CHECK(hook_log.calls==3 && hook_log.fd>=0);
    CHECK(hook_log.offset[0]==500 && hook_log.length[0]==1000 && hook_log.offset[1]==1500 &&
          hook_log.length[1]==1000 && hook_log.offset[2]==2500 && hook_log.length[2]==500);cases++;
    // Failure on the second chunk: its status, with the first chunk's bytes reported.
    memset(&hook_log,0,sizeof(hook_log));hook_log.fail_at=2;offset=0;
    CHECK(read_file(h,DATA,2500,&offset)==0xc0000185U && word(IO,4)==0xc0000185U && word(IO+8,8)==1000);
    CHECK(file_position(h)==1000);cases++;
    pc_jf_files_set_read_chunk(fs,0);close_file(h);
    // File-backed data view: the bytes the view copies (9-byte sample.bin).
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&h)==0);
    CHECK(create_section(h,2,0x08000000,0,&s)==0);
    memset(&hook_log,0,sizeof(hook_log));hook_log.fail_at=1;
    CHECK(map_section(s,2,0,0,0,&v)==0xc0000185U);cases++;
    memset(&hook_log,0,sizeof(hook_log));
    CHECK(map_section(s,2,0,0,0,&v)==0 && word(v,1)=='1');
    CHECK(hook_log.calls==1 && hook_log.offset[0]==0 && hook_log.length[0]==9);cases++;
    uint64_t unmap[11]={UINT64_MAX,v};CHECK(invoke(0x2a,unmap)==0);
    uint64_t close_section[11]={s};CHECK(invoke(0x0f,close_section)==0);close_file(h);
    // PE image section: the whole file, before the image is parsed.
    CHECK(open_file("\\??\\C:\\image.dll",0x80000000,1,&h)==0);
    memset(&hook_log,0,sizeof(hook_log));hook_log.fail_at=1;
    CHECK(create_section(h,2,0x01000000,0,NULL)==0xc0000185U);
    CHECK(hook_log.calls==1 && hook_log.offset[0]==0 && hook_log.length[0]>0);cases++;
    pc_jf_files_set_read_hook(NULL,NULL);close_file(h);
}
static void attribute_cases(void) {
    uint64_t args[11]={ATTR,DATA};uint8_t before[64];memset(before,0xa5,sizeof(before));
    name("\\??\\C:\\SAMPLE.BIN");store(DATA,before,sizeof(before));
    CHECK(invoke(0x3d,args)==0 && word(DATA+32,4)==0x80 && word(DATA+40,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));cases++;
    uint64_t handle=0;CHECK(open_file("\\??\\C:\\sample.bin",0x00100080,0,&handle)==0);
    uint64_t info[11]={handle,IO,DATA+128,40,4};CHECK(invoke(0x11,info)==0);
    for(unsigned i=0;i<40;i+=8)CHECK(word(DATA+i,8)==word(DATA+128+i,8));close_file(handle);cases++;
    name("\\??\\C:\\sample.bin");store(DATA,before,sizeof(before));
    CHECK(invoke(0xbe,args)==0 && word(DATA+40,8)==9 && word(DATA+48,4)==0x80);
    CHECK(word(DATA+56,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));cases++;
    name("\\??\\C:\\nested");CHECK(invoke(0xbe,args)==0 && word(DATA+32,8)==0 && word(DATA+40,8)==0 && word(DATA+48,4)==0x10);cases++;
    const char *bad[]={"\\??\\C:\\absent.bin","\\??\\C:\\nested\\absent.bin","\\??\\C:\\..\\sample.bin",
        "\\??\\C:\\escape.bin","\\??\\C:\\escape-dir\\passwd","\\??\\C:\\pipe"};
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++) {
        name(bad[i]);store(DATA,before,sizeof(before));CHECK(invoke(0x3d,args)!=0);
        CHECK(word(DATA,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));cases++;
    }
    name("\\??\\C:\\sample.bin");args[1]=BASE+8190;
    CHECK(invoke(0x3d,args)==0xc0000005U && invoke(0xbe,args)==0xc0000005U);cases++;
    args[1]=DATA;args[0]=BASE+8180;CHECK(invoke(0x3d,args)==0xc0000005U);cases++;
    args[0]=ATTR;CHECK(open_directory("\\??\\C:\\nested",0x00100020,&handle)==0);
    name("absent.bin");store(ATTR+8,&handle,8);CHECK(invoke(0x3d,args)==0xc0000034U);close_file(handle);cases++;
}
static void directory_cases(void) {
    uint64_t handle=0,volume[11]={0,IO,DATA,8,4};
    // The exact directory access used by original Wine's process initializer.
    CHECK(open_directory("\\??\\C:\\",0x00100020,&handle)==0 && handle);cases++;
    volume[0]=handle;CHECK(invoke(0x49,volume)==0 && word(IO+8,8)==8);
    CHECK(word(DATA,4)==7 && word(DATA+4,4)==0x22);cases++;
    volume[3]=7;CHECK(invoke(0x49,volume)==0xc0000023U);cases++;
    volume[3]=0xfeedfeed00000008ULL;volume[4]=0xfeedfeed00000004ULL;
    CHECK(invoke(0x49,volume)==0);cases++;
    volume[2]=IO;CHECK(invoke(0x49,volume)==0xc000000dU);cases++;
    volume[2]=BASE+8190;CHECK(invoke(0x49,volume)==0xc0000005U);cases++;
    volume[2]=DATA;volume[4]=5;CHECK(invoke(0x49,volume)==0xc0000002U);cases++;
    uint64_t query[11]={handle,IO,DATA,24,5};
    CHECK(invoke(0x11,query)==0 && word(DATA,8)==0 && word(DATA+8,8)==0 &&
        word(DATA+16,4)==1 && word(DATA+20,1)==0 && word(DATA+21,1)==1);cases++;
    query[3]=40;query[4]=4;CHECK(invoke(0x11,query)==0 && word(DATA+32,4)==0x10);cases++;
    CHECK(read_file(handle,DATA,1,NULL)==0xc0000022U);cases++;
    uint64_t section=0;CHECK(create_section(handle,2,0x08000000,0,&section)==0xc0000022U);cases++;
    close_file(handle);volume[4]=4;CHECK(invoke(0x49,volume)==0xc0000008U);cases++;
    CHECK(open_directory("\\??\\C:\\nested\\",0x00100020,&handle)==0);
    close_file(handle);cases++;
    CHECK(open_directory("\\??\\C:\\nested",0x80100020,&handle)==0);
    CHECK(read_file(handle,DATA,1,NULL)==0xc0000010U);
    CHECK(create_section(handle,2,0x08000000,0,&section)==0xc0000020U);close_file(handle);cases++;
    const char *either[]={"\\??\\C:\\","\\??\\C:\\nested","\\??\\C:\\sample.bin"};
    for(unsigned i=0;i<sizeof(either)/sizeof(either[0]);i++) {
        name(either[i]);uint64_t args[11]={BASE,0x00100080,ATTR,IO,0,0x20};
        CHECK(invoke(0x33,args)==0);close_file(word(BASE,8));cases++;
    }
    uint64_t other=0;
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&handle)==0);
    CHECK(open_file("\\??\\C:\\sample.bin",0x00100080,0,&other)==0);
    close_file(other);close_file(handle);cases++;
    CHECK(open_file("\\??\\C:\\sample.bin",0x00100080,0,&other)==0);
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&handle)==0);
    close_file(handle);close_file(other);cases++;
    CHECK(open_file("\\??\\C:\\sample.bin",0x00100020,0,&handle)==0);
    CHECK(read_file(handle,DATA,1,NULL)==0xc0000022U);
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,NULL)==0xc0000043U);
    close_file(handle);cases++;
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,0,&handle)==0);
    CHECK(open_file("\\??\\C:\\sample.bin",0x00100020,1,NULL)==0xc0000043U);
    volume[0]=handle;CHECK(invoke(0x49,volume)==0);close_file(handle);cases++;
    CHECK(open_directory("\\??\\C:\\sample.bin",0x00100020,NULL)==0xc0000103U);cases++;
    const char *bad[]={"\\??\\C:\\\\","\\??\\C:\\nested\\\\","\\??\\C:\\nested\\..\\",
        "\\??\\C:\\nested\\.\\"};
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++) {
        CHECK(open_directory(bad[i],0x00100020,NULL)==0xc0000033U);cases++;
    }
    CHECK(open_directory("\\??\\C:\\escape-dir",0x00100020,NULL)!=0);cases++;
    CHECK(open_directory("\\??\\C:\\",0x00100020,&handle)==0);
    name("SAMPLE.BIN");store(ATTR+8,&handle,8);
    uint64_t relative[11]={BASE,0x80000000,ATTR,IO,1,0x60};
    CHECK(invoke(0x33,relative)==0);other=word(BASE,8);
    CHECK(read_file(other,DATA,1,NULL)==0 && word(DATA,1)=='1');close_file(other);cases++;
    const char *relative_bad[]={"..\\sample.bin","nested\\..\\sample.bin","\\sample.bin","C:\\sample.bin","escape-dir\\passwd","escape.bin"};
    for(unsigned i=0;i<sizeof(relative_bad)/sizeof(relative_bad[0]);i++) {
        name(relative_bad[i]);store(ATTR+8,&handle,8);
        CHECK(invoke(0x33,relative)!=0);cases++;
    }
    close_file(handle);name("sample.bin");store(ATTR+8,&handle,8);
    CHECK(invoke(0x33,relative)==0xc0000008U);cases++;
}
static uint32_t create_section(uint64_t file,uint32_t protect,uint32_t attributes,int64_t maximum,uint64_t *handle) {
    store(BASE+64,&maximum,8);
    uint64_t args[11]={BASE+72,file ? 0xf000dU : 0xf0007U,0,BASE+64,protect,attributes,file};
    uint32_t status=invoke(0x4a,args);if (handle) *handle=word(BASE+72,8);return status;
}
static void directory_name_is(uint64_t address,const char *expected) {
    size_t bytes=strlen(expected)*2;CHECK(word(address+60,4)==bytes);
    for(size_t i=0;i<bytes/2;i++)CHECK(word(address+94+i*2,2)==(unsigned char)expected[i]);
}
static void directory_query_cases(int root) {
    CHECK(mkdirat(root,"enumeration",0700)==0);
    int dir=openat(root,"enumeration",O_RDONLY|O_DIRECTORY|O_CLOEXEC);CHECK(dir>=0);
    const char *names[]={"One.asi","Two.ASI","plain","\xf0\x9f\x8e\xae.txt"};
    for(unsigned i=0;i<4;i++) {
        int fd=openat(dir,names[i],O_CREAT|O_WRONLY|O_EXCL,0600);CHECK(fd>=0);
        CHECK(write(fd,"xyz",3)==3);close(fd);
    }
    CHECK(symlinkat("/etc/passwd",dir,"escape.asi")==0);
    uint64_t h=0,h2=0;
    CHECK(open_directory("\\??\\C:\\enumeration",0x00100001,&h)==0);
    CHECK(open_directory("\\??\\C:\\enumeration",0x00100001,&h2)==0);
    name("*.asi");
    uint64_t a[11]={h,0,0,0,IO,DATA,512,3,0,STR,0};
    uint8_t before[512];memset(before,0xa5,sizeof(before));store(DATA,before,sizeof(before));
    CHECK(invoke(0x35,a)==0 && word(IO,4)==0 && word(IO+8,8)==220);
    CHECK(word(DATA,4)==112 && word(DATA+112,4)==0);
    directory_name_is(DATA,"One.asi");directory_name_is(DATA+112,"Two.ASI");
    CHECK(word(DATA+40,8)==3 && word(DATA+56,4)==0x80 && word(DATA+8,8)>0);
    CHECK(word(DATA+64,4)==0 && word(DATA+68,1)==0 && word(DATA+70,8)==0);
    CHECK(word(DATA+220,8)==UINT64_C(0xa5a5a5a5a5a5a5a5));cases++;
    CHECK(invoke(0x35,a)==0x80000006U && word(IO+8,8)==0);cases++;
    // Restart retains the original captured mask and ignores a later pointer.
    a[10]=1;a[8]=1;a[9]=UINT64_MAX;
    CHECK(invoke(0x35,a)==0 && word(IO+8,8)==108 && word(DATA,4)==0);
    directory_name_is(DATA,"One.asi");cases++;
    a[10]=0;a[6]=94;
    CHECK(invoke(0x35,a)==0 && word(IO+8,8)==0);cases++;
    a[6]=512;CHECK(invoke(0x35,a)==0);directory_name_is(DATA,"Two.ASI");cases++;
    CHECK(invoke(0x35,a)==0x80000006U);cases++;
    // Independent directory handles must not share POSIX enumeration offsets.
    a[0]=h2;a[9]=0;a[8]=0;a[7]=12;
    uint32_t enumeration_status=invoke(0x35,a);
    if(enumeration_status || word(IO+8,8)!=112)fprintf(stderr,"directory all status=%x bytes=%llu\n",
        enumeration_status,(unsigned long long)word(IO+8,8));
    CHECK(enumeration_status==0 && word(IO+8,8)==112);
    CHECK(word(DATA,4)==32 && word(DATA+32,4)==32 && word(DATA+64,4)==24);
    CHECK(word(DATA+88,4)==0 && word(DATA+96,4)==12 && word(DATA+100,4)==0xdfaed83cU);
    CHECK(word(DATA+108,4)==0x00740078U);cases++;
    close_file(h);close_file(h2);
    // First overflow returns full name length with only the fitting prefix.
    CHECK(open_directory("\\??\\C:\\enumeration",0x80000001,&h)==0);
    name("*.asi");a[0]=h;a[6]=97;a[7]=3;a[8]=1;a[9]=STR;a[10]=0;
    store(DATA,before,sizeof(before));CHECK(invoke(0x35,a)==0x80000005U && word(IO+8,8)==96);
    CHECK(word(DATA+60,4)==14 && word(DATA+94,2)=='O' && word(DATA+96,1)==0xa5);cases++;
    a[6]=512;CHECK(invoke(0x35,a)==0);directory_name_is(DATA,"Two.ASI");cases++;
    close_file(h);
    // Exact/no-match searches, retained exhaustion, and other real structures.
    for(unsigned kind=1;kind<=2;kind++) {
        CHECK(open_directory("\\??\\C:\\enumeration",1,&h)==0);name("plain");
        a[0]=h;a[7]=kind;a[9]=STR;
        CHECK(invoke(0x35,a)==0 && word(IO+8,8)==(kind==1 ? 74 : 78));
        CHECK(word(DATA+60,4)==10 && word(DATA+(kind==1 ? 64 : 68),2)=='p');cases++;
        close_file(h);
    }
    CHECK(open_directory("\\??\\C:\\enumeration",1,&h)==0);name("absent.asi");
    a[0]=h;a[7]=3;CHECK(invoke(0x35,a)==0xc000000fU && word(IO+8,8)==0);cases++;
    CHECK(invoke(0x35,a)==0x80000006U);cases++;close_file(h);
    // DOS_STAR generated by original kernelbase's wildcard conversion.
    CHECK(open_directory("\\??\\C:\\enumeration",1,&h)==0);name("<.asi");
    a[0]=h;a[8]=0;CHECK(invoke(0x35,a)==0 && word(IO+8,8)==220);cases++;close_file(h);
    CHECK(open_directory("\\??\\C:\\enumeration",1,&h)==0);name("*.asi");a[0]=h;
    for(unsigned index=1;index<=3;index++) {
        a[index]=1;CHECK(invoke(0x35,a)==0xc00000bbU && word(IO+8,8)==0);a[index]=0;cases++;
    }
    a[7]=99;CHECK(invoke(0x35,a)==0xc0000003U);a[7]=3;cases++;
    a[6]=93;CHECK(invoke(0x35,a)==0xc0000004U);a[6]=512;cases++;
    a[5]=IO;CHECK(invoke(0x35,a)==0xc000000dU);a[5]=DATA;cases++;
    a[5]=BASE+8180;CHECK(invoke(0x35,a)==0xc0000005U);a[5]=DATA;cases++;
    a[9]=BASE+8180;CHECK(invoke(0x35,a)==0xc0000005U);a[9]=STR;cases++;
    uint16_t bad=3;store(STR,&bad,2);CHECK(invoke(0x35,a)==0xc000000dU);cases++;
    name("*.asi");bad=0xe9;store(TEXT,&bad,2);CHECK(invoke(0x35,a)==0xc00000bbU);cases++;
    const uint16_t invalid_mask_units[]={0,'/','\\',':'};
    for(unsigned index=0;index<4;index++) {
        name("plain");store(TEXT+2,&invalid_mask_units[index],2);store(DATA,before,sizeof(before));
        CHECK(invoke(0x35,a)==0xc0000033U && word(IO,4)==0xc0000033U && word(IO+8,8)==0);
        uint8_t unchanged[512];CHECK(uc_mem_read(uc,DATA,unchanged,sizeof(unchanged))==UC_ERR_OK);
        CHECK(!memcmp(unchanged,before,sizeof(before)));cases++;
    }
    char observed_shape[62];memset(observed_shape,'a',61);observed_shape[61]=0;
    observed_shape[0]='D';observed_shape[1]=':';observed_shape[2]='\\';name(observed_shape);
    CHECK(invoke(0x35,a)==0xc0000033U && word(IO+8,8)==0);cases++;
    // Failed mask capture cannot poison the subsequent first NULL-mask call.
    a[9]=0;a[7]=12;CHECK(invoke(0x35,a)==0 && word(IO+8,8)==112);cases++;
    close_file(h);CHECK(invoke(0x35,a)==0xc0000008U);cases++;
    CHECK(open_directory("\\??\\C:\\enumeration",0x00100020,&h)==0);a[0]=h;
    CHECK(invoke(0x35,a)==0xc0000022U);close_file(h);cases++;
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&h)==0);a[0]=h;
    CHECK(invoke(0x35,a)==0xc000000dU);close_file(h);cases++;
    for(unsigned i=0;i<4;i++)CHECK(unlinkat(dir,names[i],0)==0);
    CHECK(unlinkat(dir,"escape.asi",0)==0);close(dir);
    CHECK(unlinkat(root,"enumeration",AT_REMOVEDIR)==0);
}
static uint32_t map_section(uint64_t section,uint32_t protect,int64_t offset,uint64_t size,uint64_t base,uint64_t *mapped) {
    store(BASE+80,&base,8);store(BASE+88,&offset,8);store(BASE+96,&size,8);
    uint64_t args[11]={section,UINT64_MAX,BASE+80,0,0,BASE+88,BASE+96,1,0,protect};
    uint32_t status=invoke(0x28,args);if (mapped) *mapped=word(BASE+80,8);return status;
}
static void unmap_section(uint64_t address) { uint64_t args[11]={UINT64_MAX,address};CHECK(invoke(0x2a,args)==0); }
static void section_cases(void) {
    uint64_t f=0,s=0,s2=0,v=0,copy=0;int64_t value=0;
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&f)==0);
    CHECK(create_section(f,2,0x08000000,0,&s)==0 && s>=0x200000);cases++;
    CHECK(map_section(s,2,0,0,0,&v)==0 && word(v,1)=='1' && word(v+8,1)=='9' && word(v+9,1)==0);
    PCJitFreeMemoryRegion region={0};uint64_t next_region=0;
    CHECK(pc_jf_files_query_region(fs,v+1,&region,&next_region)==1 && region.base==v &&
        region.region_size==4096 && region.allocation_base==v && region.allocation_protect==2 &&
        region.protect==2 && region.state==0x1000 && region.type==0x40000);cases++;
    CHECK(word(BASE+96,8)==4096 && !(v&65535));cases++;
    CHECK(pc_jf_files_access(fs,v,4096,UC_PROT_READ));
    CHECK(!pc_jf_files_access(fs,v,1,UC_PROT_WRITE) && !pc_jf_files_access(fs,v,1,UC_PROT_EXEC));
    CHECK(!pc_jf_files_access(fs,v+4096,1,UC_PROT_READ));cases++;
    CHECK(uc_mem_map(uc,BASE+8192,4096,UC_PROT_READ|UC_PROT_EXEC)==UC_ERR_OK);
    uint8_t writer[13]={0x48,0xb8,0,0,0,0,0,0,0,0,0xc6,0x00,'X'};
    memcpy(writer+2,&v,8);store(BASE+8192,writer,sizeof(writer));
    CHECK(uc_emu_start(uc,BASE+8192,BASE+8192+sizeof(writer),100000,100)==UC_ERR_WRITE_PROT);
    CHECK(word(v,1)=='1');cases++;
    uint64_t query[11]={s,0,DATA,24,BASE+112};
    uint64_t poisoned=UINT64_MAX;store(BASE+112,&poisoned,8);
    CHECK(invoke(0x51,query)==0 && word(DATA,8)==0 && word(DATA+8,4)==0x00800000 && word(DATA+16,8)==4096 && word(BASE+112,8)==24);cases++;
    query[3]=23;CHECK(invoke(0x51,query)==0xc0000004U);cases++;
    query[3]=24;query[1]=99;CHECK(invoke(0x51,query)==0xc0000002U);cases++;
    query[1]=0;query[2]=BASE+8190;CHECK(invoke(0x51,query)==0xc0000005U);cases++;
    query[2]=DATA;query[4]=DATA;CHECK(invoke(0x51,query)==0xc000000dU);cases++;
    close_file(f);CHECK(word(v,1)=='1');cases++;
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,0,NULL)==0xc0000043U);cases++;
    CHECK(map_section(s,8,0,9,0,&copy)==0 && pc_jf_files_access(fs,copy,1,UC_PROT_WRITE));
    CHECK(pc_jf_files_query_region(fs,copy,&region,&next_region)==1 && region.protect==8 &&
        region.allocation_protect==8 && region.type==0x40000);cases++;
    memcpy(writer+2,&copy,8);store(BASE+8192,writer,sizeof(writer));
    CHECK(uc_ctl_remove_cache(uc,BASE+8192,BASE+8192+4096)==UC_ERR_OK);
    CHECK(uc_emu_start(uc,BASE+8192,BASE+8192+sizeof(writer),100000,100)==UC_ERR_OK);
    CHECK(word(copy,1)=='X' && word(v,1)=='1');cases++;
    close_file(s);CHECK(word(copy,1)=='X' && word(v,1)=='1');cases++;
    CHECK(map_section(s,2,0,0,0,NULL)==0xc0000008U);cases++;
    unmap_section(v+8);CHECK(!pc_jf_files_access(fs,v,1,UC_PROT_READ));cases++;
    uint64_t unmap[11]={UINT64_MAX,v};CHECK(invoke(0x2a,unmap)==0xc0000019U);cases++;
    unmap[0]=0;unmap[1]=copy;CHECK(invoke(0x2a,unmap)==0xc0000008U);cases++;
    unmap_section(copy);
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,0,&f)==0);
    CHECK(read_file(f,DATA,1,NULL)==0 && word(DATA,1)=='1');cases++;
    CHECK(create_section(f,2,0x08000000,10,NULL)==0xc0000040U);cases++;
    CHECK(create_section(f,2,0x08000000,-1,NULL)==0xc000000dU);cases++;
    CHECK(create_section(f,2,0x01000000,0,NULL)==0xc000007bU);cases++;
    CHECK(create_section(f,4,0x08000000,0,NULL)==0xc00000bbU);cases++;
    CHECK(create_section(0,2,0x08000000,0,NULL)==0xc000000dU);cases++;
    CHECK(create_section(0x999999,2,0x08000000,0,NULL)==0xc0000008U);cases++;
    uint64_t create[11]={BASE+72,0xf0005,0,BASE+64,2,0x08000000,f};store(BASE+64,&value,8);
    create[0]=BASE+8190;CHECK(invoke(0x4a,create)==0xc0000005U);cases++;
    create[0]=BASE+64;CHECK(invoke(0x4a,create)==0xc000000dU);cases++;
    name("\\??\\C:\\sample.bin");create[0]=BASE+72;create[2]=ATTR;
    CHECK(invoke(0x4a,create)==0xc00000bbU);cases++;
    uint8_t attr[48]={0};uint32_t length=48,flags=0x80;
    memcpy(attr,&length,4);memcpy(attr+24,&flags,4);store(ATTR,attr,48);
    CHECK(invoke(0x4a,create)==0);s=word(BASE+72,8);cases++;
    CHECK(map_section(s,2,1,1,0,NULL)==0xc0000220U);cases++;
    CHECK(map_section(s,2,0,1,0x400000001ULL,NULL)==0xc0000220U);cases++;
    CHECK(map_section(s,2,-1,1,0,NULL)==0xc000000dU);cases++;
    CHECK(map_section(s,2,65536,1,0,NULL)==0xc000001fU);cases++;
    CHECK(map_section(s,2,0,4097,0,NULL)==0xc000001fU);cases++;
    CHECK(map_section(s,2,0,UINT64_MAX,0,NULL)==0xc000001fU);cases++;
    CHECK(map_section(s,4,0,9,0,NULL)==0xc0000045U);cases++;
    CHECK(map_section(s,32,0,9,0,NULL)==0xc0000022U);cases++;
    CHECK(map_section(s,2,0,9,0,&v)==0);cases++;
    CHECK(map_section(s,2,0,9,v,NULL)==0xc0000018U);cases++;
    uint64_t map[11]={s,UINT64_MAX,BASE+80,0,0,BASE+88,BASE+96,1,0,2};
    map[1]=0;CHECK(invoke(0x28,map)==0xc0000008U);cases++;
    map[1]=UINT64_MAX;map[2]=BASE+8190;CHECK(invoke(0x28,map)==0xc0000005U);cases++;
    map[2]=BASE+96;CHECK(invoke(0x28,map)==0xc000000dU);cases++;
    map[2]=BASE+80;map[8]=1;CHECK(invoke(0x28,map)==0xc00000bbU);cases++;
    unmap_section(v);close_file(s);close_file(f);
    CHECK(open_file("\\??\\C:\\sample.bin",0x00100080,1,&f)==0);
    CHECK(create_section(f,2,0x08000000,0,NULL)==0xc0000022U);close_file(f);cases++;
    CHECK(open_file("\\??\\C:\\large.bin",0x80000000,1,&f)==0);
    CHECK(create_section(f,2,0x08000000,0,&s)==0);
    CHECK(map_section(s,2,1LL<<32,18,0,&v)==0 && word(v+17,1)=='Z' && word(v+18,1)==0);cases++;
    unmap_section(v);
    CHECK(map_section(s,2,0,64*1024*1024+1,0,NULL)==0xc0000017U);cases++;
    CHECK(create_section(f,2,0x08000000,0,&s2)==0);
    // Low ULONG halves are defined; unrelated upper stack bytes are ignored.
    value=0;store(BASE+80,&value,8);store(BASE+88,&value,8);value=18;store(BASE+96,&value,8);
    map[0]=s2;map[2]=BASE+80;map[8]=0xdeadbeef00000000ULL;
    map[7]=0xdeadbeef00000001ULL;map[9]=0xdeadbeef00000002ULL;
    CHECK(invoke(0x28,map)==0);v=word(BASE+80,8);unmap_section(v);cases++;
    close_file(s2);close_file(s);close_file(f);
    CHECK(uc_mem_unmap(uc,BASE+8192,4096)==UC_ERR_OK);
    CHECK(open_file("\\??\\C:\\exec.bin",0x80000000,1,&f)==0);
    CHECK(create_section(f,32,0x08000000,0,&s)==0 && map_section(s,32,0,0,0,&v)==0);
    CHECK(pc_jf_files_access(fs,v,6,UC_PROT_READ|UC_PROT_EXEC));
    CHECK(uc_emu_start(uc,v,v+5,100000,100)==UC_ERR_OK);
    uint64_t answer=0;CHECK(uc_reg_read(uc,UC_X86_REG_RAX,&answer)==UC_ERR_OK && answer==42);
    unmap_section(v);close_file(s);close_file(f);cases++;
    CHECK(open_file("\\??\\C:\\empty.bin",0x80000000,1,&f)==0);
    CHECK(create_section(f,2,0x08000000,0,NULL)==0xc0000020U);close_file(f);cases++;
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&f)==0);
    uint64_t handles[128];
    for (unsigned i=0;i<128;i++) CHECK(create_section(f,2,0x08000000,0,&handles[i])==0);
    CHECK(create_section(f,2,0x08000000,0,NULL)==0xc0000017U);cases++;
    for (unsigned i=0;i<128;i++) close_file(handles[i]);
    CHECK(create_section(f,2,0x08000000,0,&s)==0);
    for (unsigned i=0;i<128;i++) CHECK(map_section(s,2,0,0,0,&handles[i])==0);
    CHECK(map_section(s,2,0,0,0,NULL)==0xc0000017U);cases++;
    for (unsigned i=0;i<128;i++) unmap_section(handles[i]);
    close_file(s);close_file(f);
    CHECK(result.section_creates==result.section_closes && result.section_maps==result.section_unmaps);
    CHECK(result.section_bytes_loaded>0 && result.peak_guest_mapped_bytes>=8192);cases++;
}
static void anonymous_section_cases(void) {
    uint64_t s=0,v=0,again=0;const uint64_t value=UINT64_C(0x123456789abcdef0);
    CHECK(create_section(0,4,0x08000000,131073,&s)==0 && s>=0x200000);cases++;
    uint64_t query[11]={s,0,DATA,24,BASE+112};
    CHECK(invoke(0x51,query)==0 && word(DATA+8,4)==0x08000000 && word(DATA+16,8)==135168);cases++;
    CHECK(map_section(s,4,65536,4096,0,&v)==0 && word(v,8)==0 &&
          pc_jf_files_access(fs,v,4096,UC_PROT_READ|UC_PROT_WRITE));cases++;
    CHECK(!pc_jf_files_access(fs,v,1,UC_PROT_EXEC));cases++;
    CHECK(map_section(s,4,0,4096,0,NULL)==0xc00000bbU && word(v,8)==0);cases++;
    // Mutate through actual guest instructions, not the host backing pointer.
    CHECK(uc_mem_map(uc,BASE+8192,4096,UC_PROT_READ|UC_PROT_EXEC)==UC_ERR_OK);
    uint8_t writer[]={0x48,0xb8,0,0,0,0,0,0,0,0,0x48,0xbb,0,0,0,0,0,0,0,0,0x48,0x89,0x18};
    memcpy(writer+2,&v,8);memcpy(writer+12,&value,8);store(BASE+8192,writer,sizeof(writer));
    CHECK(uc_emu_start(uc,BASE+8192,BASE+8192+sizeof(writer),100000,100)==UC_ERR_OK && word(v,8)==value);cases++;
    unmap_section(v);
    CHECK(map_section(s,2,65536,4096,0,&again)==0 && word(again,8)==value &&
          !pc_jf_files_access(fs,again,1,UC_PROT_WRITE));cases++;
    unmap_section(again);
    CHECK(map_section(s,4,0,4096,0,&v)==0 && word(v,8)==0);cases++;
    close_file(s);
    CHECK(map_section(s,4,0,4096,0,NULL)==0xc0000008U && word(v,8)==0);cases++;
    CHECK(create_section(0,4,0x08000000,4096,&s)==0 && map_section(s,4,0,0,0,&again)==0);cases++;
    store(v,&value,8);CHECK(word(again,8)==0 && word(v,8)==value);cases++;
    unmap_section(v);unmap_section(again);close_file(s);
    CHECK(uc_mem_unmap(uc,BASE+8192,4096)==UC_ERR_OK);
    CHECK(create_section(0,4,0x08000000,-1,NULL)==0xc000000dU);cases++;
    CHECK(create_section(0,4,0x08000000,64*1024*1024+1,NULL)==0xc0000017U);cases++;
    CHECK(create_section(0,32,0x08000000,4096,NULL)==0xc00000bbU);cases++;
    CHECK(create_section(0,4,0x01000000,4096,NULL)==0xc00000bbU);cases++;
    CHECK(create_section(0,2,0x08000000,1,&s)==0);
    CHECK(map_section(s,4,0,1,0,NULL)==0xc0000022U);cases++;
    CHECK(map_section(s,2,0,1,0,&v)==0 && word(v,8)==0);unmap_section(v);close_file(s);cases++;
    uint64_t maximum=4096,create[11]={BASE+72,5,0,BASE+64,4,0x08000000,0};store(BASE+64,&maximum,8);
    CHECK(invoke(0x4a,create)==0);s=word(BASE+72,8);
    CHECK(map_section(s,4,0,1,0,NULL)==0xc0000022U);close_file(s);cases++;
    uint64_t handles[128];
    for(unsigned i=0;i<128;i++)CHECK(create_section(0,4,0x08000000,4096,&handles[i])==0);
    CHECK(create_section(0,4,0x08000000,4096,NULL)==0xc0000017U);cases++;
    for(unsigned i=0;i<128;i++)close_file(handles[i]);
    CHECK(create_section(0,4,0x08000000,4096,&s)==0);close_file(s);cases++;
    name("\\??\\C:\\nested");
    uint64_t directory_open[11]={BASE,0x00100001,ATTR,IO,3,0x4021};
    CHECK(invoke(0x33,directory_open)==0);close_file(word(BASE,8));cases++;
    CHECK(result.section_creates==result.section_closes && result.section_maps==result.section_unmaps);cases++;
}
static void finished(uc_engine *engine,uint64_t address,uint32_t bytes,void *context) {
    (void)address;(void)bytes;*(int *)context=1;uc_emu_stop(engine);
}
static uint64_t symbol(uint64_t base,const char *name) {
    uint64_t pe=word(base+0x3c,4),exports=base+word(base+pe+24+112,4);
    uint64_t functions=base+word(exports+28,4),names=base+word(exports+32,4),ordinals=base+word(exports+36,4);
    uint32_t count=(uint32_t)word(exports+24,4);CHECK(count<=128);
    for (uint32_t i=0;i<count;i++) {
        uint64_t text=base+word(names+i*4,4);unsigned j=0;
        while (j<255 && name[j] && word(text+j,1)==(unsigned char)name[j]) j++;
        if (j<255 && !name[j] && !word(text+j,1)) return base+word(functions+word(ordinals+i*2,2)*4,4);
    }
    CHECK(0);return 0;
}
static uint64_t execute(uint64_t function) {
    const uint64_t stop=BASE+8192,sp=DATA+4096-40;int returned=0;uc_hook hook;
    store(sp,&stop,8);CHECK(uc_reg_write(uc,UC_X86_REG_RSP,&sp)==UC_ERR_OK);
    CHECK(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)finished,&returned,stop,stop)==UC_ERR_OK);
    CHECK(uc_emu_start(uc,function,0,100000,1000)==UC_ERR_OK && returned);
    CHECK(uc_hook_del(uc,hook)==UC_ERR_OK);
    uint64_t value=0;CHECK(uc_reg_read(uc,UC_X86_REG_RAX,&value)==UC_ERR_OK);return value;
}
static uint8_t *read_source(const char *path,size_t *bytes) {
    int fd=open(path,O_RDONLY|O_CLOEXEC);CHECK(fd>=0);struct stat st;CHECK(!fstat(fd,&st) && st.st_size>0 && st.st_size<16*1024*1024);
    *bytes=(size_t)st.st_size;uint8_t *data=malloc(*bytes);CHECK(data);size_t offset=0;
    while (offset<*bytes) { ssize_t n=read(fd,data+offset,*bytes-offset);CHECK(n>0);offset+=(size_t)n; }
    close(fd);return data;
}
static void put_file(int root,const char *name,const void *data,size_t bytes) {
    int fd=openat(root,name,O_CREAT|O_TRUNC|O_RDWR|O_CLOEXEC,0600);CHECK(fd>=0);size_t offset=0;
    while (offset<bytes) { ssize_t n=write(fd,(const char *)data+offset,bytes-offset);CHECK(n>0);offset+=(size_t)n; }
    close(fd);
}
static void image_cases(int root,const uint8_t *source,size_t bytes) {
    uint64_t f=0,s=0,v=0,v2=0;
    CHECK(open_file("\\??\\C:\\image.dll",0x80000000,1,&f)==0);
    CHECK(create_section(f,2,0x01000000,0,&s)==0 && result.image_sections_created==1);cases++;
    uint64_t query[11]={s,1,DATA,64,BASE+112};
    query[3]=63;CHECK(invoke(0x51,query)==0xc0000004U);cases++;
    query[3]=64;query[2]=BASE+8180;CHECK(invoke(0x51,query)==0xc0000005U);cases++;
    query[2]=DATA;
    CHECK(invoke(0x51,query)==0 && word(BASE+112,8)==64 && word(DATA+48,2)==0x8664 && word(DATA+50,1)==1);cases++;
    query[1]=0;query[3]=24;CHECK(invoke(0x51,query)==0 && word(DATA+8,4)==0x01800000);cases++;
    CHECK(map_section(s,2,0,0,0,&v)==0 && v==0x190000000ULL);cases++;
    PCJitFreeMemoryRegion region={0};uint64_t next_region=0;
    CHECK(pc_jf_files_query_region(fs,v+17,&region,&next_region)==1 && region.base==v &&
        region.allocation_base==v && region.allocation_protect==0x80 && region.state==0x1000 &&
        region.protect==2 && region.type==0x1000000 && region.region_size==4096);cases++;
    int trusted=openat(root,"image.dll",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    int wrong=openat(root,"sample.bin",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    CHECK(trusted>=0 && wrong>=0);
    CHECK(pc_jf_files_image_matches_fd(fs,v,trusted));cases++;
    CHECK(!pc_jf_files_image_matches_fd(fs,v+1,trusted) && !pc_jf_files_image_matches_fd(fs,v,wrong));cases++;
    CHECK(!pc_jf_files_image_matches_fd(NULL,v,trusted) && !pc_jf_files_image_matches_fd(fs,v,-1));cases++;
    put_file(root,"mutant.dll",source,bytes);
    int identical=openat(root,"mutant.dll",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);CHECK(identical>=0);
    CHECK(!pc_jf_files_image_matches_fd(fs,v,identical));close(identical);cases++;
    CHECK(pc_jf_files_access(fs,v,64,UC_PROT_READ) && !pc_jf_files_access(fs,v,1,UC_PROT_WRITE));cases++;
    uint64_t answer=symbol(v,"ImageAnswer"),state=symbol(v,"ImageState"),attach=symbol(v,"ImageAttachCalls"),witness=symbol(v,"ImageWitness");
    CHECK(pc_jf_files_access(fs,answer,1,UC_PROT_EXEC) && !pc_jf_files_access(fs,answer,1,UC_PROT_WRITE));cases++;
    CHECK(word(state,4)==40 && word(attach,4)==0 && word(witness,8)==state);cases++;
    CHECK(uc_mem_map(uc,BASE+8192,4096,UC_PROT_READ|UC_PROT_EXEC)==UC_ERR_OK);
    const uint8_t ret=0xc3;store(BASE+8192,&ret,1);
    CHECK(execute(answer)==42);cases++;
    CHECK(map_section(s,2,0,0,0,&v2)==0x40000003U && v2!=v);cases++;
    CHECK(pc_jf_files_image_matches_fd(fs,v2,trusted));cases++;
    uint64_t protect[11]={UINT64_MAX,BASE+80,BASE+96,4,BASE+112};
    uint64_t target=answer,size=1;
    store(BASE+80,&target,8);store(BASE+96,&size,8);
    CHECK(invoke(0x50,protect)==0 && word(BASE+80,8)==(answer&~4095ULL) && word(BASE+96,8)==4096 && word(BASE+112,4)==32);cases++;
    CHECK(pc_jf_files_access(fs,answer,1,UC_PROT_READ|UC_PROT_WRITE) && !pc_jf_files_access(fs,answer,1,UC_PROT_EXEC));
    CHECK(pc_jf_files_query_region(fs,answer,&region,&next_region)==1 && region.protect==4 &&
        region.allocation_protect==0x80 && region.allocation_base==v && region.type==0x1000000);cases++;
    CHECK(pc_jf_files_access(fs,v2+(answer-v),1,UC_PROT_EXEC) && !pc_jf_files_access(fs,v2+(answer-v),1,UC_PROT_WRITE));cases++;
    // Execute a guest byte store, then restore and execute the original code.
    uint8_t writer[13]={0x48,0xb8,0,0,0,0,0,0,0,0,0xc6,0x00,0};
    memcpy(writer+2,&answer,8);writer[12]=(uint8_t)word(answer,1);store(BASE+8192,writer,sizeof(writer));
    CHECK(uc_ctl_remove_cache(uc,BASE+8192,BASE+8192+4096)==UC_ERR_OK);
    CHECK(uc_emu_start(uc,BASE+8192,BASE+8192+sizeof(writer),100000,100)==UC_ERR_OK);cases++;
    protect[3]=0x104;CHECK(invoke(0x50,protect)==0xc0000045U && pc_jf_files_access(fs,answer,1,UC_PROT_WRITE));cases++;
    protect[3]=32;protect[4]=BASE+81;
    CHECK(invoke(0x50,protect)==0xc000000dU && pc_jf_files_access(fs,answer,1,UC_PROT_WRITE));cases++;
    protect[4]=BASE+8190;CHECK(invoke(0x50,protect)==0xc0000005U);cases++;
    protect[4]=state;CHECK(invoke(0x50,protect)==0 && word(state,4)==4);
    uint32_t forty=40;store(state,&forty,4);
    CHECK(pc_jf_files_access(fs,answer,1,UC_PROT_EXEC) && !pc_jf_files_access(fs,answer,1,UC_PROT_WRITE));cases++;
    store(BASE+8192,&ret,1);CHECK(uc_ctl_remove_cache(uc,BASE+8192,BASE+8192+4096)==UC_ERR_OK);
    CHECK(execute(answer)==42);cases++;
    // A writable output within the pages being protected remains unsupported.
    target=state;store(BASE+80,&target,8);store(BASE+96,&size,8);protect[3]=2;protect[4]=state;
    CHECK(invoke(0x50,protect)==0xc00000bbU && word(state,4)==40 && pc_jf_files_access(fs,state,4,UC_PROT_WRITE));cases++;
    protect[0]=0;CHECK(invoke(0x50,protect)==0xc0000008U);cases++;
    uint64_t second=symbol(v2,"ImageState"),value=77;
    CHECK(pc_jf_files_access(fs,second,4,UC_PROT_READ|UC_PROT_WRITE));store(second,&value,4);
    CHECK(execute(symbol(v2,"ImageAnswer"))==79 && execute(answer)==42);cases++;
    // NtMapView doesn't silently apply loader relocations to image bytes.
    CHECK(word(symbol(v2,"ImageWitness"),8)==state);cases++;
    close_file(f);close_file(s);
    CHECK(pc_jf_files_image_matches_fd(fs,v,trusted) && pc_jf_files_image_matches_fd(fs,v2,trusted));cases++;
    CHECK(execute(answer)==42 && execute(symbol(v2,"ImageAnswer"))==79);cases++;
    unmap_section(v);unmap_section(v2);CHECK(uc_mem_unmap(uc,BASE+8192,4096)==UC_ERR_OK);
    CHECK(!pc_jf_files_image_matches_fd(fs,v,trusted) && !pc_jf_files_image_matches_fd(fs,v2,trusted));cases++;
    CHECK(pc_jf_files_query_region(fs,v,&region,&next_region)==0 && !region.region_size);cases++;
    memset(&region,0x5a,sizeof(region));PCJitFreeMemoryRegion before=region;next_region=123;
    CHECK(pc_jf_files_query_region(fs,UINT64_MAX,&region,&next_region)==-1 &&
        !memcmp(&before,&region,sizeof(region)) && next_region==123);cases++;
    close(trusted);close(wrong);
    CHECK(result.image_views_mapped==2 && result.image_information_queries==1);cases++;
    int fd=openat(root,"image.dll",O_RDONLY);CHECK(fd>=0);PCJitFreePEImage *image=NULL;
    CHECK(pc_jf_pe_read(fd,bytes,&image)==0 && image && image->metadata.preferred_base==0x190000000ULL);
    CHECK(image->metadata.section_count>0 && !memcmp(image->bytes,"MZ",2));
    CHECK(pc_jf_pe_access(&image->metadata,0,64,UC_PROT_READ) && !pc_jf_pe_access(&image->metadata,0,1,UC_PROT_EXEC));
    pc_jf_pe_destroy(image);close(fd);cases++;
    uint32_t pe=0;memcpy(&pe,source+0x3c,4);size_t optional=pe+24;
    uint16_t optional_bytes=0;memcpy(&optional_bytes,source+pe+20,2);size_t table=optional+optional_bytes;
    struct Mutation { size_t offset;unsigned size;uint64_t value;uint32_t status; } mutations[]={
        {0,2,0,0xc000007bU},{0x3c,4,UINT32_MAX,0xc000007bU},{pe,4,0,0xc000007bU},
        {pe+4,2,0xaa64,0xc00000bbU},{pe+6,2,97,0xc000007bU},{pe+20,2,111,0xc000007bU},
        {optional,2,0x10b,0xc00000bbU},{optional+32,4,0,0xc000007bU},{optional+36,4,0,0xc000007bU},
        {optional+36,4,3,0xc000007bU},{optional+56,4,0xffffffff,0xc000007bU},
        {optional+60,4,0,0xc000007bU},{optional+108,4,17,0xc000007bU},
        {optional+16,4,0xfffffff0,0xc000007bU},{optional+24,8,UINT64_MAX,0xc000007bU},
        {optional+112,4,0x0ffffff0,0xc000007bU},{table+12,4,0,0xc000007bU},
        {table+16,4,UINT32_MAX,0xc000007bU},{table+20,4,0,0xc000007bU},
    };
    uint8_t *changed=malloc(bytes);CHECK(changed);
    for (unsigned i=0;i<sizeof(mutations)/sizeof(mutations[0]);i++) {
        memcpy(changed,source,bytes);struct Mutation *m=&mutations[i];CHECK(m->offset+m->size<=bytes);
        memcpy(changed+m->offset,&m->value,m->size);put_file(root,"mutant.dll",changed,bytes);
        fd=openat(root,"mutant.dll",O_RDONLY);CHECK(fd>=0);image=NULL;
        CHECK(pc_jf_pe_read(fd,bytes,&image)==m->status && !image);close(fd);cases++;
    }
    uint32_t rva=0,raw=0;memcpy(&rva,source+table+12,4);memcpy(&raw,source+table+20,4);
    CHECK(raw+208<=bytes && optional_bytes>=112+15*8);
    for (unsigned i=0;i<2;i++) {
        memcpy(changed,source,bytes);
        unsigned directory=i ? 10 : 14;uint32_t length=i ? 208 : 8;
        memcpy(changed+optional+112+directory*8,&rva,4);
        memcpy(changed+optional+116+directory*8,&length,4);
        if (i) {
            uint64_t chpe=0x190001000ULL;
            memcpy(changed+raw,&length,4);memcpy(changed+raw+200,&chpe,8);
        }
        put_file(root,"mutant.dll",changed,bytes);fd=openat(root,"mutant.dll",O_RDONLY);CHECK(fd>=0);
        image=NULL;CHECK(pc_jf_pe_read(fd,bytes,&image)==0xc00000bbU && !image);close(fd);cases++;
    }
    // A file truncated after fstat must fail without exposing a partial image.
    put_file(root,"mutant.dll",source,64);fd=openat(root,"mutant.dll",O_RDONLY);CHECK(fd>=0);
    image=NULL;CHECK(pc_jf_pe_read(fd,bytes,&image)==0xc0000185U && !image);close(fd);cases++;
    free(changed);
    fd=openat(root,"image.dll",O_RDONLY);CHECK(fd>=0);image=NULL;
    CHECK(pc_jf_pe_read(fd,32,&image)==0xc000007bU && !image);cases++;
    uint32_t raw_offset=0,raw_size=0;
    memcpy(&raw_offset,source+table+20,4);memcpy(&raw_size,source+table+16,4);
    CHECK(raw_size && pc_jf_pe_read(fd,(uint64_t)raw_offset+raw_size-1,&image)==0xc000007bU && !image);
    cases++;close(fd);
}
static unsigned open_descriptor_count(void) {
    unsigned count=0;
    for(int fd=0;fd<1024;fd++)if(fcntl(fd,F_GETFD)>=0)count++;
    return count;
}
static void two_root_cases(int c_root) {
    char game_directory[]="/tmp/pcg-jit-free-game-files-XXXXXX";CHECK(mkdtemp(game_directory));
    int d_root=open(game_directory,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);CHECK(d_root>=0);
    put_file(d_root,"sample.bin","game",4);
    put_file(d_root,"Case.bin","a",1);put_file(d_root,"case.BIN","b",1);
    struct stat upper,lower;
    CHECK(fstatat(d_root,"Case.bin",&upper,0)==0 && fstatat(d_root,"case.BIN",&lower,0)==0);
    int distinct_case_names=upper.st_dev!=lower.st_dev || upper.st_ino!=lower.st_ino;
    CHECK(mkdirat(d_root,"nested",0700)==0);
    int nested=openat(d_root,"nested",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);CHECK(nested>=0);
    put_file(nested,"sample.bin","nested-game",11);close(nested);
    CHECK(symlinkat("/etc/passwd",d_root,"escape.bin")==0);
    CHECK(symlinkat("/etc",d_root,"escape-dir")==0);
    CHECK(mkfifoat(d_root,"pipe",0600)==0);
    int fd=openat(d_root,"large.bin",O_CREAT|O_RDWR|O_EXCL,0600);CHECK(fd>=0);
    int64_t large=(1LL<<32)+37;CHECK(pwrite(fd,"Q",1,(off_t)large)==1);close(fd);
    unsigned original_fds=open_descriptor_count();
    PCJitFreeFileSystem *bad=(void *)1;
    CHECK(pc_jf_files_create_with_game_root(uc,c_root,-2,&result,&bad)==UC_ERR_ARG && !bad);cases++;
    fd=openat(d_root,"sample.bin",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);CHECK(fd>=0);
    for(unsigned i=0;i<25;i++) {
        bad=(void *)1;
        CHECK(pc_jf_files_create_with_game_root(uc,c_root,fd,&result,&bad)==UC_ERR_ARG && !bad);
        CHECK(open_descriptor_count()==original_fds+1);cases++;
    }
    close(fd);
    int stale=dup(d_root);CHECK(stale>=0);close(stale);
    CHECK(pc_jf_files_create_with_game_root(uc,c_root,stale,&result,&bad)==UC_ERR_ARG && !bad);cases++;
    CHECK(open_descriptor_count()==original_fds);cases++;
    memset(&result,0,sizeof(result));
    CHECK(pc_jf_files_create_with_game_root(uc,c_root,d_root,&result,&fs)==UC_ERR_OK);cases++;
    uint64_t c=0,d=0,directory=0;
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&c)==0);
    CHECK(open_file("\\??\\d:\\SAMPLE.BIN",0x80000000,1,&d)==0);
    CHECK(read_file(c,DATA,1,NULL)==0 && word(DATA,1)=='1');
    CHECK(read_file(d,DATA,4,NULL)==0 && word(DATA,4)==0x656d6167U);close_file(c);close_file(d);cases++;
    CHECK(open_directory("\\??\\D:\\nested",0x00100020,&directory)==0);
    name("sample.bin");store(ATTR+8,&directory,8);
    uint64_t open[11]={BASE,0x80000000,ATTR,IO,0,0x80,1,1,0x60};
    CHECK(invoke(0x55,open)==0);d=word(BASE,8);
    CHECK(read_file(d,DATA,6,NULL)==0 && word(DATA,1)=='n');close_file(d);close_file(directory);cases++;
    const char *bad_paths[]={"\\??\\D:\\..\\sample.bin","\\??\\D:\\nested\\..\\sample.bin",
        "\\??\\D:\\sample.bin:stream","\\??\\D:\\\\sample.bin","\\??\\D:\\escape.bin",
        "\\??\\D:\\escape-dir\\passwd","\\??\\D:\\pipe","\\??\\D:\\CASE.BIN",
        "\\??\\E:\\sample.bin","\\??\\UNC\\server\\share","D:\\sample.bin"};
    for(unsigned i=0;i<sizeof(bad_paths)/sizeof(bad_paths[0]);i++) {
        if(!distinct_case_names && !strcmp(bad_paths[i],"\\??\\D:\\CASE.BIN"))continue;
        uint64_t zero=0;store(BASE,&zero,8);
        uint32_t status=open_file(bad_paths[i],0x80000000,1,&d);
        if(!status || d)fprintf(stderr,"two-root rejected-path case %s status=%x output=%llx\n",bad_paths[i],status,(unsigned long long)d);
        CHECK(status!=0 && !d);cases++;
    }
    CHECK(open_file("\\??\\D:\\sample.bin",0x40000000,1,&d)==0xc00000bbU && !d);cases++;
    name("\\??\\D:\\sample.bin");uint16_t surrogate=0xd800;store(TEXT+14,&surrogate,2);
    CHECK(invoke(0x55,open)==0xc0000033U);cases++;
    CHECK(open_file("\\??\\D:\\large.bin",0x80000000,1,&d)==0);
    uint64_t query[11]={d,IO,DATA,24,5};
    CHECK(invoke(0x11,query)==0 && word(DATA+8,8)==(uint64_t)large+1);
    CHECK(read_file(d,DATA,1,&large)==0 && word(DATA,1)=='Q');close_file(d);cases++;
    const char *host_paths[]={"C:\\SAMPLE.BIN","d:\\SAMPLE.BIN"};
    for(unsigned i=0;i<2;i++) {
        uint16_t text[1024];size_t length=strlen(host_paths[i]);
        for(size_t j=0;j<length;j++)text[j]=(unsigned char)host_paths[i][j];
        fd=-1;CHECK(pc_jf_files_open_executable_at_roots(c_root,d_root,text,length,&fd)==0 && fd>=0);
        char byte=0;CHECK(read(fd,&byte,1)==1 && byte==(i ? 'g' : '1'));
        CHECK((fcntl(fd,F_GETFL)&O_ACCMODE)==O_RDONLY);close(fd);cases++;
    }
    const char *host_bad[]={"D:\\..\\sample.bin","D:\\escape.bin","D:\\escape-dir\\passwd",
        "D:\\pipe","D:\\nested","D:\\CASE.BIN","D:\\sample.bin:stream","E:\\sample.bin"};
    for(unsigned i=0;i<sizeof(host_bad)/sizeof(host_bad[0]);i++) {
        if(!distinct_case_names && !strcmp(host_bad[i],"D:\\CASE.BIN"))continue;
        uint16_t text[1024];size_t length=strlen(host_bad[i]);
        for(size_t j=0;j<length;j++)text[j]=(unsigned char)host_bad[i][j];
        fd=42;CHECK(pc_jf_files_open_executable_at_roots(c_root,d_root,text,length,&fd)!=0 && fd==-1);cases++;
    }
    // Mount identity survives closure and reuse of both borrowed descriptors.
    int c_borrow=dup(c_root),d_borrow=dup(d_root);CHECK(c_borrow>=0 && d_borrow>=0);
    PCJitFreeFileSystem *owned=NULL;
    CHECK(pc_jf_files_create_with_game_root(uc,c_borrow,d_borrow,&result,&owned)==UC_ERR_OK);
    close(c_borrow);close(d_borrow);
    CHECK(dup2(d_root,c_borrow)==c_borrow && dup2(c_root,d_borrow)==d_borrow);
    pc_jf_files_destroy(fs);fs=owned;
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&c)==0);
    CHECK(open_file("\\??\\D:\\sample.bin",0x80000000,1,&d)==0);
    CHECK(read_file(c,DATA,1,NULL)==0 && word(DATA,1)=='1');
    CHECK(read_file(d,DATA,1,NULL)==0 && word(DATA,1)=='g');close_file(c);close_file(d);
    close(c_borrow);close(d_borrow);cases++;
    pc_jf_files_destroy(fs);fs=NULL;
    CHECK(open_descriptor_count()==original_fds);cases++;
    const char *files[]={"sample.bin","Case.bin","escape.bin","escape-dir","pipe","large.bin"};
    for(unsigned i=0;i<sizeof(files)/sizeof(files[0]);i++)CHECK(unlinkat(d_root,files[i],0)==0);
    if(distinct_case_names)CHECK(unlinkat(d_root,"case.BIN",0)==0);
    nested=openat(d_root,"nested",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);CHECK(nested>=0);
    CHECK(unlinkat(nested,"sample.bin",0)==0);close(nested);
    CHECK(unlinkat(d_root,"nested",AT_REMOVEDIR)==0);close(d_root);CHECK(rmdir(game_directory)==0);
}
int main(int argc,char **argv) {
    CHECK(argc>=2);size_t image_bytes=0;uint8_t *image_source=read_source(argv[1],&image_bytes);
    // Parse the unchanged pure-AMD64 Wine libraries as well as our fixture.
    for (int i=2;i<argc;i++) {
        int fd=open(argv[i],O_RDONLY|O_CLOEXEC);struct stat st;PCJitFreePEImage *image=NULL;
        CHECK(fd>=0 && !fstat(fd,&st));
        CHECK(pc_jf_pe_read(fd,(uint64_t)st.st_size,&image)==0 && image);
        CHECK(image->metadata.machine==0x8664 && (image->metadata.characteristics&0x2000));
        CHECK(image->metadata.entry_rva && pc_jf_pe_access(&image->metadata,image->metadata.entry_rva,1,UC_PROT_EXEC));
        pc_jf_pe_destroy(image);close(fd);cases++;
    }
    char directory[]="/tmp/pcg-jit-free-files-XXXXXX";CHECK(mkdtemp(directory));
    int root=open(directory,O_RDONLY|O_DIRECTORY|O_CLOEXEC);CHECK(root>=0);
    put_file(root,"image.dll",image_source,image_bytes);
    int fd=openat(root,"sample.bin",O_CREAT|O_RDWR|O_EXCL,0600);CHECK(fd>=0);
    CHECK(write(fd,"123456789",9)==9);close(fd);
    fd=openat(root,"chunked.bin",O_CREAT|O_RDWR|O_EXCL,0600);CHECK(fd>=0);
    { uint8_t pattern[5000];for(size_t i=0;i<sizeof(pattern);i++)pattern[i]=chunk_pattern(i);
      CHECK(write(fd,pattern,sizeof(pattern))==(ssize_t)sizeof(pattern)); }
    close(fd);
    fd=openat(root,"exec.bin",O_CREAT|O_RDWR|O_EXCL,0600);CHECK(fd>=0);
    const uint8_t code[6]={0xb8,42,0,0,0,0xc3};CHECK(write(fd,code,6)==6);close(fd);
    fd=openat(root,"empty.bin",O_CREAT|O_RDWR|O_EXCL,0600);CHECK(fd>=0);close(fd);
    CHECK(mkdirat(root,"nested",0700)==0);
    CHECK(symlinkat("/etc/passwd",root,"escape.bin")==0);
    CHECK(symlinkat("/etc",root,"escape-dir")==0);
    CHECK(mkfifoat(root,"pipe",0600)==0);
    child_loader_path_cases(root);
    fd=openat(root,"large.bin",O_CREAT|O_RDWR|O_EXCL,0600);CHECK(fd>=0);
    int64_t large=(1LL<<32)+17;CHECK(pwrite(fd,"Z",1,(off_t)large)==1);close(fd);
    CHECK(uc_open(UC_ARCH_X86,UC_MODE_64,&uc)==UC_ERR_OK);
    CHECK(uc_mem_map(uc,BASE,8192,UC_PROT_READ|UC_PROT_WRITE)==UC_ERR_OK);
    CHECK(pc_jf_files_create(uc,-1,&result,&fs)==UC_ERR_ARG && !fs);cases++;
    fd=openat(root,"sample.bin",O_RDONLY);CHECK(fd>=0);
    CHECK(pc_jf_files_create(uc,fd,&result,&fs)==UC_ERR_ARG && !fs);close(fd);cases++;
    CHECK(pc_jf_files_create(uc,root,&result,&fs)==UC_ERR_OK);cases++;
    uint64_t h=0,h2=0;
    CHECK(open_file("\\??\\C:\\SAMPLE.BIN",0x80100080,1,&h)==0 && h!=0);
    CHECK(word(IO,4)==0 && word(IO+8,8)==1);cases++;
    CHECK(read_file(h,DATA,64,NULL)==0 && word(IO+8,8)==9 && word(DATA,1)=='1');cases++;
    CHECK(read_file(h,DATA,1,NULL)==0xc0000011U && word(IO+8,8)==0);cases++;
    int64_t offset=4;
    CHECK(read_file(h,DATA,3,&offset)==0 && word(DATA,1)=='5' && word(DATA+2,1)=='7');cases++;
    uint64_t query[11]={h,IO,DATA,8,14};
    CHECK(invoke(0x11,query)==0 && word(DATA,8)==7 && word(IO+8,8)==8);cases++;
    query[3]=24;query[4]=5;CHECK(invoke(0x11,query)==0 && word(DATA+8,8)==9);cases++;
    query[3]=40;query[4]=4;CHECK(invoke(0x11,query)==0 && word(DATA+32,4)!=0);cases++;
    query[3]=7;query[4]=14;CHECK(invoke(0x11,query)==0xc0000023U);cases++;
    query[3]=8;query[4]=99;CHECK(invoke(0x11,query)==0xc0000002U);cases++;
    offset=-1;store(DATA,&offset,8);query[4]=14;
    CHECK(invoke(0x27,query)==0xc000000dU);cases++;
    offset=2;store(DATA,&offset,8);CHECK(invoke(0x27,query)==0);cases++;
    CHECK(read_file(h,BASE+8190,8,NULL)==0xc0000005U);
    CHECK(invoke(0x11,query)==0 && word(DATA,8)==2);cases++;
    CHECK(read_file(h,IO,8,NULL)==0xc000000dU);cases++;
    offset=-3;CHECK(read_file(h,DATA,1,&offset)==0xc000000dU);cases++;
    offset=-2;CHECK(read_file(h,DATA,1,&offset)==0 && word(DATA,1)=='3');cases++;
    uint64_t read_args[11]={h,1,0,0,IO,DATA,1,0,0};
    CHECK(invoke(0x06,read_args)==0xc00000bbU);cases++;
    read_args[1]=0;read_args[4]=BASE+8190;CHECK(invoke(0x06,read_args)==0xc0000005U);cases++;
    CHECK(read_file(h,0,0,NULL)==0 && word(IO+8,8)==0);cases++;
    // Genuine kernelbase OVERLAPPED-without-event calls use the IOSB pointer
    // as ApcContext even though no APC callback is requested. The upper ULONG
    // argument bits are unspecified in the AMD64 ABI and cannot enlarge it.
    offset=0;store(DATA+128,&offset,8);
    uint64_t immediate_read[11]={h,0,0,IO,IO,DATA,UINT64_C(0x100000003),DATA+128,0};
    CHECK(invoke(0x06,immediate_read)==0 && word(IO+8,8)==3 && word(DATA,3)==0x333231U);cases++;
    immediate_read[3]=UINT64_MAX;immediate_read[6]=1;
    CHECK(invoke(0x06,immediate_read)==0 && word(IO+8,8)==1 && word(DATA,1)=='1');cases++;
    immediate_read[2]=1;
    CHECK(invoke(0x06,immediate_read)==0xc00000bbU && word(IO+8,8)==0);cases++;
    immediate_read[2]=0;immediate_read[1]=1;
    CHECK(invoke(0x06,immediate_read)==0xc00000bbU && word(IO+8,8)==0);cases++;
    immediate_read[1]=0;immediate_read[8]=DATA+128;
    CHECK(invoke(0x06,immediate_read)==0xc00000bbU && word(IO+8,8)==0);cases++;
    close_file(h);CHECK(read_file(h,DATA,1,NULL)==0xc0000008U);cases++;
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,0,&h2)==0 && h!=h2);
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,NULL)==0xc0000043U);cases++;
    close_file(h2);
    CHECK(open_file("\\??\\C:\\sample.bin",0x00100080,1,&h)==0);
    CHECK(read_file(h,DATA,1,NULL)==0xc0000022U);close_file(h);cases++;
    CHECK(open_file("\\??\\C:\\sample.bin",0x40000000,1,NULL)==0xc00000bbU);cases++;
    CHECK(open_file("\\??\\C:\\missing.bin",0x80000000,1,NULL)==0xc0000034U);cases++;
    CHECK(open_file("\\??\\C:\\absent\\file.bin",0x80000000,1,NULL)==0xc000003aU);cases++;
    CHECK(open_file("\\??\\C:\\nested",0x80000000,1,NULL)==0xc00000baU);cases++;
    CHECK(open_file("\\??\\C:\\escape.bin",0x80000000,1,NULL)==0xc0000022U);cases++;
    CHECK(open_file("\\??\\C:\\escape-dir\\passwd",0x80000000,1,NULL)!=0);cases++;
    CHECK(open_file("\\??\\C:\\pipe",0x80000000,1,NULL)==0xc00000bbU);cases++;
    const char *badpaths[]={"\\??\\C:\\..\\passwd","\\??\\C:\\nested\\..\\sample.bin",
        "\\??\\C:\\sample.bin:secret","\\??\\C:\\sample.bin\\", "\\??\\C:\\.\\sample.bin"};
    for (unsigned i=0;i<sizeof(badpaths)/sizeof(badpaths[0]);i++) {
        CHECK(open_file(badpaths[i],0x80000000,1,NULL)==0xc0000033U);cases++;
    }
    CHECK(open_file("\\??\\D:\\sample.bin",0x80000000,1,NULL)==0xc00000bbU);cases++;
    CHECK(open_file("\\??\\UNC\\host\\share",0x80000000,1,NULL)==0xc00000bbU);cases++;
    name("\\??\\C:\\sample.bin");uint16_t surrogate=0xd800;store(TEXT+14,&surrogate,2);
    uint64_t create[11]={BASE,0x80000000,ATTR,IO,0,0x80,1,1,0x60};
    CHECK(invoke(0x55,create)==0xc0000033U);cases++;
    name("\\??\\C:\\sample.bin");create[7]=3;CHECK(invoke(0x55,create)==0xc00000bbU);cases++;
    create[7]=1;create[8]=0x40;CHECK(invoke(0x55,create)==0xc00000bbU);cases++;
    create[8]=0x60;create[2]=BASE+8180;CHECK(invoke(0x55,create)==0xc0000005U);cases++;
    create[2]=ATTR;create[0]=IO;CHECK(invoke(0x55,create)==0xc000000dU);cases++;
    name("\\??\\C:\\sample.bin");uint64_t open_args[11]={BASE,0x80000000,ATTR,IO,1,0x60};
    CHECK(invoke(0x33,open_args)==0);h=word(BASE,8);close_file(h);cases++;
    // Real Win64 callers define only four bytes of each ULONG stack argument.
    name("\\??\\C:\\sample.bin");create[0]=BASE;create[2]=ATTR;
    create[5]=0xdeadbeef00000080ULL;create[6]=0xdeadbeef00000001ULL;
    create[7]=0xdeadbeef00000001ULL;create[8]=0xdeadbeef00000060ULL;create[10]=0xdeadbeef00000000ULL;
    CHECK(invoke(0x55,create)==0);h=word(BASE,8);
    uint64_t poisoned_read[11]={h,0,0,0,IO,DATA,0xdeadbeef00000001ULL,0,0};
    CHECK(invoke(0x06,poisoned_read)==0 && word(DATA,1)=='1');
    uint64_t poisoned_query[11]={h,IO,DATA,0xdeadbeef00000007ULL,14};
    CHECK(invoke(0x11,poisoned_query)==0xc0000023U);close_file(h);cases++;
    CHECK(open_file("\\??\\C:\\large.bin",0x80000000,1,&h)==0);
    query[0]=h;query[3]=24;query[4]=5;
    CHECK(invoke(0x11,query)==0 && word(DATA+8,8)==(uint64_t)large+1);
    CHECK(read_file(h,DATA,1,&large)==0 && word(DATA,1)=='Z');close_file(h);cases++;
    uint32_t status=0;uc_err error=UC_ERR_OK;
    CHECK(!pc_jf_files_nt_call(fs,0xffff,create,access_memory,NULL,&status,&error));cases++;
    uint64_t handles[128];
    for (unsigned i=0;i<128;i++) CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&handles[i])==0);
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,NULL)==0xc000011fU);cases++;
    for (unsigned i=0;i<128;i++) close_file(handles[i]);
    attribute_flag_cases();
    chunked_read_cases();
    read_hook_cases();
    directory_cases();
    directory_query_cases(root);
    attribute_cases();
    section_cases();
    anonymous_section_cases();
    image_cases(root,image_source,image_bytes);free(image_source);
    pc_jf_files_destroy(fs);CHECK(result.outstanding_file_handles==0);cases++;
    CHECK(result.outstanding_section_handles==0 && result.outstanding_section_views==0);cases++;
    memset(&result,0,sizeof(result));CHECK(pc_jf_files_create(uc,root,&result,&fs)==UC_ERR_OK);
    // The backend owns a duplicate, so caller closure does not invalidate it.
    close(root);CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&h)==0);
    pc_jf_files_destroy(fs);CHECK(result.outstanding_file_handles==1);cases++;
    root=open(directory,O_RDONLY|O_DIRECTORY);CHECK(root>=0);
    memset(&result,0,sizeof(result));CHECK(pc_jf_files_create(uc,root,&result,&fs)==UC_ERR_OK);
    CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&h)==0);
    uint64_t leaked_section=0,leaked_view=0;
    CHECK(create_section(h,2,0x08000000,0,&leaked_section)==0);
    CHECK(map_section(leaked_section,2,0,0,0,&leaked_view)==0);
    close_file(h);pc_jf_files_destroy(fs);
    CHECK(result.outstanding_file_handles==0 && result.outstanding_section_handles==1 && result.outstanding_section_views==1);
    uint8_t byte=0;CHECK(uc_mem_read(uc,leaked_view,&byte,1)==UC_ERR_READ_UNMAPPED);cases++;
    for (unsigned i=0;i<25;i++) {
        memset(&result,0,sizeof(result));CHECK(pc_jf_files_create(uc,root,&result,&fs)==UC_ERR_OK);
        CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&h)==0);close_file(h);
        CHECK(open_file("\\??\\C:\\sample.bin",0x80000000,1,&h)==0);
        uint64_t section=0,view=0;CHECK(create_section(h,2,0x08000000,0,&section)==0);
        CHECK(map_section(section,8,0,0,0,&view)==0 && word(view,1)=='1');
        unmap_section(view);close_file(section);close_file(h);
        pc_jf_files_destroy(fs);CHECK(result.outstanding_file_handles==0);
        CHECK(result.outstanding_section_handles==0 && result.outstanding_section_views==0);
    }
    two_root_cases(root);
    CHECK(uc_close(uc)==UC_ERR_OK);
    const char *files[]={"sample.bin","chunked.bin","large.bin","escape.bin","escape-dir","pipe","exec.bin","empty.bin","image.dll","mutant.dll"};
    for (unsigned i=0;i<sizeof(files)/sizeof(files[0]);i++) CHECK(unlinkat(root,files[i],0)==0);
    CHECK(unlinkat(root,"nested",AT_REMOVEDIR)==0);close(root);CHECK(rmdir(directory)==0);
    printf("{\"passed\":true,\"testCases\":%u,\"repeatedRuns\":25,\"largeFileOffset\":%lld,\"hostExecutableAllocationRequested\":false,\"physicalIPhoneTested\":false,\"gtaVTested\":false}\n",cases,(long long)large);
    return 0;
}
