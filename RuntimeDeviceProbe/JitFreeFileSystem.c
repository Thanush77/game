// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeFileSystem.h"
#ifdef PC_BLINK_OPCODE_HISTOGRAM
static PCJitFreeImageRecord image_records[512];
static unsigned image_record_count;
unsigned pc_jf_image_records(const PCJitFreeImageRecord **records) { *records=image_records;return image_record_count; }
#endif
#include "JitFreePEImage.h"
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef PC_JF_FILE_TRACE
#include <stdio.h>
#endif

#define HANDLE_BASE 0x100000ULL
#define HANDLE_COUNT 128
#define PATH_BYTES 4096
#define READ_LIMIT (16*1024*1024U)
// NtReadFile accepts any ULONG length, as on Windows. The host reads it in
// bounded pieces copied straight into the already-validated guest buffer.
#define READ_CHUNK (1024*1024U)
// OBJECT_ATTRIBUTES.Attributes for file opens. Accepted bits change nothing in
// a read-only open that already refuses symlinks, except OBJ_INHERIT, which is
// recorded per handle. Child-process inheritance itself is not provided here.
#define OBJ_INHERIT_FLAG 0x2U
#define OBJ_CASE_INSENSITIVE_FLAG 0x40U
#define OBJ_KERNEL_HANDLE_FLAG 0x200U
#define OBJ_ACCEPTED_FLAGS (0x2U|0x40U|0x80U|0x400U|0x800U|0x1000U) // INHERIT, CASE_INSENSITIVE, OPENIF, FORCE_ACCESS_CHECK, IGNORE_IMPERSONATED_DEVICEMAP, DONT_REPARSE
#define OBJ_VALID_FLAGS 0x1ff2U
#define SUCCESS 0U
#define NOT_IMPLEMENTED 0xc0000002U
#define ACCESS_VIOLATION 0xc0000005U
#define INVALID_HANDLE 0xc0000008U
#define INVALID_PARAMETER 0xc000000dU
#define NO_MEMORY 0xc0000017U
#define ACCESS_DENIED 0xc0000022U
#define BUFFER_TOO_SMALL 0xc0000023U
#define NAME_INVALID 0xc0000033U
#define NAME_NOT_FOUND 0xc0000034U
#define PATH_NOT_FOUND 0xc000003aU
#define SHARING_VIOLATION 0xc0000043U
#define END_OF_FILE 0xc0000011U
#define NOT_SUPPORTED 0xc00000bbU
#define IS_DIRECTORY 0xc00000baU
#define TOO_MANY_FILES 0xc000011fU
#define READ_ACCESS 0x80000001U
#define SHARE_READ_ACCESS (READ_ACCESS|0x20U)
#define SECTION_HANDLE_BASE 0x200000ULL
#define SECTION_COUNT 128
#define VIEW_COUNT 128
#define PAGE 4096ULL
#define GRANULARITY 65536ULL
#define VIEW_FIRST 0x400000000ULL
#define ADDRESS_END 0x00007fffffff0000ULL
#define VIEW_LIMIT (64*1024*1024ULL)
#define IMAGE_VIEW_LIMIT (256*1024*1024ULL)
#define TOTAL_VIEW_LIMIT (512*1024*1024ULL)
#define SEC_IMAGE 0x01000000U
#define SEC_COMMIT 0x08000000U
#define SEC_FILE 0x00800000U
typedef struct {
    struct stat stat;
    uint16_t name[256];
    uint16_t chars;
} DirectoryEntry;

typedef struct {
    int fd;
    uint32_t access, sharing;
    uint64_t handle, position;
    dev_t device;
    ino_t inode;
    uint32_t directory, inheritable;
    DirectoryEntry *entries;
    size_t entry_count,entry_capacity,entry_position;
    uint16_t directory_mask[128];
    size_t directory_mask_chars;
    unsigned directory_initialized;
} File;
typedef struct {
    unsigned references;
    size_t size;
    uint8_t *bytes;
} AnonymousSection;
typedef struct {
    int fd;
    uint64_t handle, size, file_size;
    uint32_t access, protection, sharing;
    dev_t device;
    ino_t inode;
    PCJitFreePEImage *image;
    AnonymousSection *anonymous;
} Section;
typedef struct {
    uint64_t base;
    size_t length;
    void *bytes;
    uint32_t permissions, sharing, allocation_protect;
    dev_t device;
    ino_t inode;
    uint32_t is_image;
    uint32_t *image_pages;
    PCJitFreePEMetadata image;
    AnonymousSection *anonymous;
    size_t anonymous_offset;
} View;
struct PCJitFreeFileSystem {
    uc_engine *uc;
    int root,game_root;
    uint64_t next_handle;
    File files[HANDLE_COUNT];
    uint64_t next_section_handle;
    size_t mapped_bytes, template_bytes, anonymous_bytes,directory_bytes;
    Section sections[SECTION_COUNT];
    View views[VIEW_COUNT];
    PCJitFreeResult *result;
    size_t read_chunk; // 0 selects READ_CHUNK
};
typedef struct {
    PCJitFreeFileSystem *fs;
    PCJitFreeGuestAccess access;
    void *context;
    uint32_t *status;
    uc_err *error;
} Call;

static int page_permissions(uint32_t protection,uint32_t *permissions) {
    switch (protection) {
    case 1: *permissions=UC_PROT_NONE;return 1;
    case 2: *permissions=UC_PROT_READ;return 1;
    case 4: case 8: *permissions=UC_PROT_READ|UC_PROT_WRITE;return 1;
    case 16: *permissions=UC_PROT_EXEC;return 1;
    case 32: *permissions=UC_PROT_READ|UC_PROT_EXEC;return 1;
    case 64: case 128: *permissions=UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC;return 1;
    default: return 0;
    }
}
static uint32_t image_protection(uint32_t permissions) {
    if (permissions&UC_PROT_EXEC) return permissions&UC_PROT_WRITE ? 128 : permissions&UC_PROT_READ ? 32 : 16;
    return permissions&UC_PROT_WRITE ? 8 : permissions&UC_PROT_READ ? 2 : 1;
}

static uint32_t host_status(int value) {
    switch (value) {
    case ENOENT: return NAME_NOT_FOUND;
    case ENOTDIR: return PATH_NOT_FOUND;
    case EACCES: case EPERM: case ELOOP: return ACCESS_DENIED;
    case ENAMETOOLONG: return NAME_INVALID;
    case EMFILE: case ENFILE: return TOO_MANY_FILES;
    case ENOMEM: return NO_MEMORY;
    case EINVAL: case EOVERFLOW: return INVALID_PARAMETER;
    default: return 0xc0000185U; // STATUS_IO_DEVICE_ERROR, never synthetic success.
    }
}
static int memory(Call *c,uint64_t address,size_t bytes,uint32_t permission) {
    if (bytes && (!address || !c->access(c->context,address,bytes,permission))) {
        *c->status=ACCESS_VIOLATION; c->fs->result->rejected_pointers++; return 0;
    }
    return 1;
}
static int get(Call *c,uint64_t address,void *value,size_t bytes) {
    if (!memory(c,address,bytes,UC_PROT_READ)) return 0;
    *c->error=uc_mem_read(c->fs->uc,address,value,bytes);
    return *c->error==UC_ERR_OK;
}
static int put(Call *c,uint64_t address,const void *value,size_t bytes) {
    if (!memory(c,address,bytes,UC_PROT_WRITE)) return 0;
    *c->error=uc_mem_write(c->fs->uc,address,value,bytes);
    return *c->error==UC_ERR_OK;
}
static void io_result(Call *c,uint64_t io,uint32_t status,uint64_t count) {
    uint64_t block[2]={status,count};
    *c->status=status; put(c,io,block,sizeof(block));
}
static int overlap(uint64_t first,size_t first_bytes,uint64_t second,size_t second_bytes) {
    // Pointer spans were already validated before this comparison.
    return first_bytes && second_bytes && first<second+second_bytes && second<first+first_bytes;
}
static File *file(Call *c,uint64_t handle) {
    for (unsigned i=0;i<HANDLE_COUNT;i++)
        if (c->fs->files[i].fd>=0 && c->fs->files[i].handle==handle) return &c->fs->files[i];
    *c->status=INVALID_HANDLE; return NULL;
}
#ifdef PC_JF_FILE_TRACE
// Diagnostic reads only: no status, counter or guest-memory side effects, so a
// rejection is reported identically whether or not tracing is compiled in.
static int peek(Call *c,uint64_t address,void *value,size_t bytes) {
    return address && c->access(c->context,address,bytes,UC_PROT_READ) &&
        uc_mem_read(c->fs->uc,address,value,bytes)==UC_ERR_OK;
}
static void trace_object_name(Call *c,uint64_t object) {
    uint8_t attr[48],string[16];uint64_t root=0,name=0,buffer=0;uint32_t flags=0;uint16_t bytes=0;
    if(!peek(c,object,attr,sizeof(attr))) { fputs(" path=<unreadable-attributes>",stderr);return; }
    memcpy(&root,attr+8,8);memcpy(&name,attr+16,8);memcpy(&flags,attr+24,4);
    fprintf(stderr," root=%llx flags=%x",(unsigned long long)root,flags);
    if(!peek(c,name,string,sizeof(string))) { fputs(" path=<unreadable-name>",stderr);return; }
    memcpy(&bytes,string,2);memcpy(&buffer,string+8,8);
    uint16_t text[1024];size_t count=bytes/2;if(count>1024)count=1024;
    if(count && !peek(c,buffer,text,count*2)) { fputs(" path=<unreadable-text>",stderr);return; }
    fputs(" path=\"",stderr);
    for(size_t i=0;i<count;i++) {
        if(text[i]>=32 && text[i]<127 && text[i]!='"')fputc(text[i],stderr);
        else fprintf(stderr,"\\u%04x",text[i]);
    }
    fputc('"',stderr);
}
#endif
// Every rejected file request names its operation, the failed check and, when
// one was supplied, the object name, before the failing status is returned.
static void reject(Call *c,const char *operation,const char *reason,uint64_t value,uint64_t object,uint32_t status) {
#ifdef PC_JF_FILE_TRACE
    fprintf(stderr,"[file-reject] op=%s reason=%s value=%llx status=%x",operation,reason,(unsigned long long)value,status);
    if(object)trace_object_name(c,object);
    fputc('\n',stderr);
#else
    (void)c;(void)operation;(void)reason;(void)value;(void)object;(void)status;
#endif
}
static int ascii_equal(const char *a,const char *b) {
    while (*a && *b) {
        unsigned char x=(unsigned char)*a++,y=(unsigned char)*b++;
        if (x>='A' && x<='Z') x+=32;
        if (y>='A' && y<='Z') y+=32;
        if (x!=y) return 0;
    }
    return !*a && !*b;
}
static int open_component(int parent,const char *name,int directory,int insensitive) {
    int flags=O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK|(directory ? O_DIRECTORY : 0);
    int fd=openat(parent,name,flags);
    if (fd>=0 || errno!=ENOENT || !insensitive) return fd;
    // ASCII case-insensitive lookup for Windows asset names. Exact Unicode
    // names also work; full Unicode case folding remains unsupported.
    int scan=openat(parent,".",O_RDONLY|O_DIRECTORY|O_CLOEXEC);
    if (scan<0) return -1;
    DIR *dir=fdopendir(scan);
    if (!dir) { int saved=errno;close(scan);errno=saved;return -1; }
    char match[PATH_BYTES]={0}; unsigned count=0, matches=0;
    struct dirent *entry;
    errno=0;
    while ((entry=readdir(dir))) {
        if (++count>65536) { closedir(dir);errno=EOVERFLOW;return -1; }
        if (ascii_equal(entry->d_name,name)) {
            size_t size=strlen(entry->d_name);
            if (size>=sizeof(match)) { closedir(dir);errno=ENAMETOOLONG;return -1; }
            memcpy(match,entry->d_name,size+1);matches++;
        }
    }
    int saved=errno; closedir(dir);
    if (saved) { errno=saved;return -1; }
    if (matches!=1) { errno=matches ? EINVAL : ENOENT;return -1; }
    return openat(parent,match,flags);
}
static uint32_t open_path(int root,char *path,int insensitive,int *opened) {
    if(!path[0]) {
        int fd=fcntl(root,F_DUPFD_CLOEXEC,0);
        if(fd<0)return host_status(errno);
        *opened=fd;return SUCCESS;
    }
    // Reject malformed/traversing paths before opening any component.
    for (const char *p=path;;) {
        const char *end=strchr(p,'/');size_t size=end ? (size_t)(end-p) : strlen(p);
        if (!size || (size==1 && p[0]=='.') || (size==2 && p[0]=='.' && p[1]=='.')) return NAME_INVALID;
        if (!end) break;
        p=end+1;
    }
    int parent=fcntl(root,F_DUPFD_CLOEXEC,0);
    if (parent<0) return host_status(errno);
    char *component=path;
    for (;;) {
        char *slash=strchr(component,'/');
        if (slash) *slash=0;
        if (!component[0] || !strcmp(component,".") || !strcmp(component,"..")) {
            close(parent);return NAME_INVALID;
        }
        int next=open_component(parent,component,slash!=NULL,insensitive),saved=errno;
        close(parent);
        if (next<0) return (saved==ENOENT && slash) ? PATH_NOT_FOUND : host_status(saved);
        if (!slash) { *opened=next;return SUCCESS; }
        parent=next;component=slash+1;
    }
}
static uint32_t utf16_path(const uint16_t *text,size_t first,size_t count,char path[PATH_BYTES]) {
    size_t out=0;
    for(size_t i=first;i<count;i++) {
        uint32_t ch=text[i];
        if(ch>=0xd800 && ch<=0xdbff) {
            if(++i>=count || text[i]<0xdc00 || text[i]>0xdfff)return NAME_INVALID;
            ch=0x10000+((ch-0xd800)<<10)+(text[i]-0xdc00);
        } else if(ch>=0xdc00 && ch<=0xdfff)return NAME_INVALID;
        if(ch<32 || ch==':' || ch=='/' || ch=='*' || ch=='?' || ch=='"' || ch=='<' || ch=='>' || ch=='|')return NAME_INVALID;
        if(ch=='\\')ch='/';
        size_t size=ch<0x80 ? 1 : ch<0x800 ? 2 : ch<0x10000 ? 3 : 4;
        if(out+size>=PATH_BYTES)return NAME_INVALID;
        if(size==1)path[out++]=(char)ch;
        else {
            path[out++]=(char)((size==2 ? 0xc0 : size==3 ? 0xe0 : 0xf0)|(ch>>(6*(size-1))));
            for(size_t j=size-1;j>0;j--)path[out++]=(char)(0x80|((ch>>(6*(j-1)))&0x3f));
        }
    }
    path[out]=0;return SUCCESS;
}
uint32_t pc_jf_files_open_executable_at(int root,const uint16_t *text,size_t chars,int *output) {
    return pc_jf_files_open_executable_at_roots(root,-1,text,chars,output);
}
uint32_t pc_jf_files_open_executable_at_roots(int c_root,int d_root,
    const uint16_t *text,size_t chars,int *output) {
    if(!output)return INVALID_PARAMETER;
    *output=-1;
    if(!text || chars<4 || chars>1023 || text[1]!=':' || text[2]!='\\')return NOT_SUPPORTED;
    int root;
    if(text[0]=='C' || text[0]=='c')root=c_root;
    else if(text[0]=='D' || text[0]=='d') { if(d_root<0)return NOT_SUPPORTED;root=d_root; }
    else return NOT_SUPPORTED;
    struct stat directory;
    if(root<0 || fstat(root,&directory) || !S_ISDIR(directory.st_mode))return INVALID_HANDLE;
    char path[PATH_BYTES];uint32_t status=utf16_path(text,3,chars,path);
    if(status)return status;
    int fd=-1;status=open_path(root,path,1,&fd);if(status)return status;
    struct stat info;
    if(fstat(fd,&info)) { status=host_status(errno);close(fd);return status; }
    if(!S_ISREG(info.st_mode)) { close(fd);return 0xc00000baU; }
    *output=fd;return SUCCESS;
}
static int nt_path_failed(Call *c,const char *operation,const char *reason,uint64_t value,uint64_t object,uint32_t status) {
    *c->status=status;reject(c,operation,reason,value,object,status);return 0;
}
static _Atomic(PCJitFreeFileReadHook) read_hook;
static void *_Atomic read_hook_context;
void pc_jf_files_set_read_hook(PCJitFreeFileReadHook hook,void *context) {
    atomic_store(&read_hook_context,context);atomic_store(&read_hook,hook);
}
static uint32_t prepare_read(int fd,uint64_t offset,uint64_t length) {
    PCJitFreeFileReadHook hook=atomic_load(&read_hook);
    return hook && length ? hook(atomic_load(&read_hook_context),fd,offset,length) : SUCCESS;
}
static int nt_path(Call *c,const char *operation,uint64_t object,char path[PATH_BYTES],int *insensitive,int *root_fd,
                   uint32_t *attributes) {
    uint8_t attr[48],string[16];
    uint32_t length=0,flags=0;uint64_t root=0,name=0,security=0,qos=0,buffer=0;
    uint16_t bytes=0,maximum=0;
    if (!get(c,object,attr,sizeof(attr))) {
        if (*c->error==UC_ERR_OK) reject(c,operation,"attributes-pointer",object,0,*c->status);
        return 0;
    }
    memcpy(&length,attr,4);memcpy(&root,attr+8,8);memcpy(&name,attr+16,8);
    memcpy(&flags,attr+24,4);memcpy(&security,attr+32,8);memcpy(&qos,attr+40,8);
#ifdef PC_JF_FILE_TRACE
    fprintf(stderr,"file object length=%u root=%llx flags=%x security=%llx qos=%llx\n",length,
        (unsigned long long)root,flags,(unsigned long long)security,(unsigned long long)qos);
#endif
    if (length!=48) return nt_path_failed(c,operation,"attributes-length",length,object,INVALID_PARAMETER);
    if (!name) return nt_path_failed(c,operation,"name-null",0,object,INVALID_PARAMETER);
    // Undefined bits and a user-mode OBJ_KERNEL_HANDLE are invalid, as on Windows.
    // PERMANENT, EXCLUSIVE and OPENLINK are valid but not provided for files.
    if ((flags&~OBJ_VALID_FLAGS) || (flags&OBJ_KERNEL_HANDLE_FLAG))
        return nt_path_failed(c,operation,"attributes-flags-invalid",flags,object,INVALID_PARAMETER);
    if (flags&~OBJ_ACCEPTED_FLAGS)
        return nt_path_failed(c,operation,"attributes-flags-unsupported",flags,object,NOT_SUPPORTED);
    if (security) return nt_path_failed(c,operation,"security-descriptor",security,object,NOT_SUPPORTED);
    if (qos) return nt_path_failed(c,operation,"security-qos",qos,object,NOT_SUPPORTED);
    if (!get(c,name,string,sizeof(string))) {
        if (*c->error==UC_ERR_OK) reject(c,operation,"name-pointer",name,0,*c->status);
        return 0;
    }
    memcpy(&bytes,string,2);memcpy(&maximum,string+2,2);memcpy(&buffer,string+8,8);
    if ((bytes&1) || bytes<(root ? 2 : 14) || bytes>2048 || maximum<bytes)
        return nt_path_failed(c,operation,"name-length",bytes,object,NAME_INVALID);
    uint16_t text[1024];
    if (!get(c,buffer,text,bytes)) {
        if (*c->error==UC_ERR_OK) reject(c,operation,"name-buffer",buffer,0,*c->status);
        return 0;
    }
    size_t count=bytes/2;
    size_t first=7;
    *root_fd=c->fs->root;
    if(root) {
        File *directory=file(c,root);
        if(!directory) { reject(c,operation,"root-handle",root,object,*c->status);return 0; }
        if(!directory->directory) return nt_path_failed(c,operation,"root-not-directory",root,object,0xc0000103U);
        *root_fd=directory->fd;first=0;
    } else {
        const uint16_t prefix[]={'\\','?','?','\\','C',':','\\'};
        for (size_t i=0;i<7;i++) if (i!=4 && text[i]!=prefix[i])
            return nt_path_failed(c,operation,"prefix",i,object,NOT_SUPPORTED);
        if(text[4]=='C' || text[4]=='c')*root_fd=c->fs->root;
        else if(text[4]=='D' || text[4]=='d') {
            if(c->fs->game_root<0) return nt_path_failed(c,operation,"drive-unavailable",text[4],object,NOT_SUPPORTED);
            *root_fd=c->fs->game_root;
        } else return nt_path_failed(c,operation,"drive",text[4],object,NOT_SUPPORTED);
    }
    *c->status=utf16_path(text,first,count,path);
    if(*c->status) { reject(c,operation,"name-characters",0,object,*c->status);return 0; }
    *insensitive=(flags&OBJ_CASE_INSENSITIVE_FLAG)!=0;
    if(attributes)*attributes=flags;
    return 1;
}
static void create_file(Call *c,const uint64_t *a,int is_open) {
    const char *operation=is_open ? "NtOpenFile" : "NtCreateFile";
    uint64_t io=a[3];uint32_t options=(uint32_t)(is_open ? a[5] : a[8]);
    uint32_t access=(uint32_t)a[1],sharing=(uint32_t)(is_open ? a[4] : a[6]);
    uint64_t zero=0;
    if (!memory(c,a[0],8,UC_PROT_WRITE) || !memory(c,io,16,UC_PROT_WRITE)) return;
    if (overlap(a[0],8,io,16)) { *c->status=INVALID_PARAMETER;return; }
    if (!put(c,a[0],&zero,8)) return;
    // Read/query-only, synchronous, existing files/directories. No server-side
    // service/process/device handles are invented here.
    // Win64 ULONG arguments occupy eight-byte stack slots, but only the low
    // four bytes are defined. Real Wine leaves unrelated data in the high half.
    const char *unsupported=NULL;uint64_t value=0;
    if (!is_open && a[4]) { unsupported="allocation-size";value=a[4]; }
    else if (!is_open && (uint32_t)a[7]!=1) { unsupported="disposition";value=(uint32_t)a[7]; }
    else if (!is_open && (a[9] || (uint32_t)a[10])) { unsupported="extended-attributes";value=a[9]; }
    else if (access&~(0x80000000U|0x00000001U|0x00000008U|0x00000020U|0x00000080U|0x00100000U|0x00020000U)) {
        unsupported="access";value=access;
    } else if (sharing&~7U) { unsupported="sharing";value=sharing; }
    else if (!(options&0x30) || (options&0x30)==0x30 || (options&~0x4875U) || ((options&1) && (options&0x40))) {
        unsupported="options";value=options;
    }
    if (unsupported) {
        reject(c,operation,unsupported,value,a[2],NOT_SUPPORTED);
        io_result(c,io,NOT_SUPPORTED,0);return;
    }
    char path[PATH_BYTES];int insensitive=0,fd=-1,root_fd=-1;uint32_t attributes=0;
    if (!nt_path(c,operation,a[2],path,&insensitive,&root_fd,&attributes)) {
        if (*c->error==UC_ERR_OK) io_result(c,io,*c->status,0);
        return;
    }
    size_t path_length=strlen(path);
    if((options&1) && path_length>1 && path[path_length-1]=='/')path[path_length-1]=0;
#ifdef PC_JF_FILE_TRACE
    // open_path splits the temporary path in place; record it before that.
    fprintf(stderr,"file open path=%s ",path);
#endif
    uint32_t status=open_path(root_fd,path,insensitive,&fd);
#ifdef PC_JF_FILE_TRACE
    fprintf(stderr,"status=%x\n",status);
#endif
    if (status) { io_result(c,io,status,0);return; }
    struct stat st;
    if (fstat(fd,&st)) { status=host_status(errno);close(fd);io_result(c,io,status,0);return; }
    if (!S_ISREG(st.st_mode) && !S_ISDIR(st.st_mode)) {
        close(fd);reject(c,operation,"file-type",(uint64_t)st.st_mode,a[2],NOT_SUPPORTED);
        io_result(c,io,NOT_SUPPORTED,0);return;
    }
    if(S_ISDIR(st.st_mode) && (options&0x40)) { close(fd);io_result(c,io,IS_DIRECTORY,0);return; }
    if(!S_ISDIR(st.st_mode) && (options&1)) { close(fd);io_result(c,io,0xc0000103U,0);return; }
    File *slot=NULL;
    for (unsigned i=0;i<HANDLE_COUNT;i++) {
        File *f=&c->fs->files[i];
        if (f->fd<0) { if (!slot) slot=f;continue; }
        if (f->device==st.st_dev && f->inode==st.st_ino &&
            (access&SHARE_READ_ACCESS) && (f->access&SHARE_READ_ACCESS) &&
            (!(f->sharing&1) || !(sharing&1))) {
            close(fd);io_result(c,io,SHARING_VIOLATION,0);return;
        }
    }
    // A section or view retains the original read/share lease after the file
    // handle closes, just as a Windows file mapping retains its backing file.
    for (unsigned i=0;i<SECTION_COUNT;i++) {
        Section *s=&c->fs->sections[i];
        if (s->fd>=0 && s->device==st.st_dev && s->inode==st.st_ino &&
            (access&SHARE_READ_ACCESS) && (!(s->sharing&1) || !(sharing&1))) {
            close(fd);io_result(c,io,SHARING_VIOLATION,0);return;
        }
    }
    for (unsigned i=0;i<VIEW_COUNT;i++) {
        View *v=&c->fs->views[i];
        if (v->length && v->device==st.st_dev && v->inode==st.st_ino &&
            (access&SHARE_READ_ACCESS) && (!(v->sharing&1) || !(sharing&1))) {
            close(fd);io_result(c,io,SHARING_VIOLATION,0);return;
        }
    }
    if (!slot) { close(fd);io_result(c,io,TOO_MANY_FILES,0);return; }
    uint64_t handle=c->fs->next_handle++;
    *slot=(File){.fd=fd,.access=access,.sharing=sharing,.handle=handle,.device=st.st_dev,.inode=st.st_ino,
        .directory=S_ISDIR(st.st_mode),.inheritable=(attributes&OBJ_INHERIT_FLAG)!=0};
    c->fs->result->file_opens++;
    if (!put(c,a[0],&handle,8)) return;
    io_result(c,io,SUCCESS,1); // FILE_OPENED
}
static void read_file(Call *c,const uint64_t *a) {
#ifdef PC_JF_FILE_TRACE
    fprintf(stderr,"NtReadFile arguments:");
    for(unsigned i=0;i<9;i++)fprintf(stderr," %llx",(unsigned long long)a[i]);
    fprintf(stderr,"\n");
#endif
    uint64_t io=a[4];
    if (!memory(c,io,16,UC_PROT_WRITE)) return;
    File *f=file(c,a[0]);
    if (!f) { io_result(c,io,*c->status,0);return; }
    // ApcContext is an opaque completion value, not a requested callback.
    // Original kernelbase ReadFile supplies OVERLAPPED here even when there
    // is no APC routine/event. This filesystem has no completion-port binding
    // and completes the read immediately; do not dereference that context or
    // invent a callback. Explicit events, APC routines and keyed reads remain
    // unsupported until their independent completion semantics are supplied.
    if (a[1] || a[2] || a[8]) {
        reject(c,"NtReadFile",a[1] ? "event" : a[2] ? "apc-routine" : "key",a[1] ? a[1] : a[2] ? a[2] : a[8],0,NOT_SUPPORTED);
        io_result(c,io,NOT_SUPPORTED,0);return;
    }
    if (!(f->access&READ_ACCESS)) { io_result(c,io,ACCESS_DENIED,0);return; }
    if(f->directory) { io_result(c,io,0xc0000010U,0);return; }
    uint32_t length=(uint32_t)a[6];
    size_t bytes=length;
    // The whole guest destination is validated before any host read, so a bad
    // buffer fails without transferring data or moving the file position.
    if (!memory(c,a[5],bytes,UC_PROT_WRITE)) { io_result(c,io,*c->status,0);return; }
    if (overlap(a[5],bytes,io,16)) { io_result(c,io,INVALID_PARAMETER,0);return; }
    int64_t offset=(int64_t)f->position;
    if (a[7] && !get(c,a[7],&offset,8)) { if (*c->error==UC_ERR_OK) io_result(c,io,*c->status,0);return; }
    if (offset==-2) offset=(int64_t)f->position; // FILE_USE_FILE_POINTER_POSITION
    if (offset<0 || (uint64_t)offset>INT64_MAX-bytes) { io_result(c,io,INVALID_PARAMETER,0);return; }
    if (!bytes) { io_result(c,io,SUCCESS,0);return; }
    size_t chunk=c->fs->read_chunk ? c->fs->read_chunk : READ_CHUNK;
    if (chunk>bytes) chunk=bytes;
    unsigned char *buffer=malloc(chunk);
    if (!buffer) { io_result(c,io,NO_MEMORY,0);return; }
    // Like Wine's NtReadFile: continue until the request is satisfied or the
    // file ends; a host error returns its status with the bytes already moved.
    size_t total=0;uint32_t status=SUCCESS;
#ifdef PC_JF_FILE_TRACE
    unsigned char prefix[16];size_t prefix_bytes=0;
#endif
    while (total<bytes) {
        size_t want=bytes-total<chunk ? bytes-total : chunk;
        ssize_t count;
        status=prepare_read(f->fd,(uint64_t)offset+total,want);
        if (status) break;
        do { count=pread(f->fd,buffer,want,(off_t)((uint64_t)offset+total)); } while (count<0 && errno==EINTR);
        if (count<0) { status=host_status(errno);break; }
        if (!count) break;
        if (!put(c,a[5]+total,buffer,(size_t)count)) { free(buffer);return; }
#ifdef PC_JF_FILE_TRACE
        while (prefix_bytes<sizeof(prefix) && prefix_bytes<total+(size_t)count) {
            prefix[prefix_bytes]=buffer[prefix_bytes-total];prefix_bytes++;
        }
#endif
        total+=(size_t)count;
    }
    free(buffer);
#ifdef PC_JF_FILE_TRACE
    fprintf(stderr,"[file-read-result] offset=%lld requested=%u returned=%llu chunk=%zu status=%x prefix=",
        (long long)offset,length,(unsigned long long)total,chunk,status);
    for(size_t i=0;i<prefix_bytes;i++)fprintf(stderr,"%02x",prefix[i]);
    fputc('\n',stderr);
#endif
    f->position=(uint64_t)offset+(uint64_t)total;
    c->fs->result->file_bytes_read+=(uint64_t)total;
    if (status==SUCCESS && !total) status=END_OF_FILE;
    io_result(c,io,status,(uint64_t)total);
}
static void stat_basic_information(const struct stat *st,uint8_t data[40]) {
    struct timespec times[4]={st->st_birthtimespec,st->st_atimespec,st->st_mtimespec,st->st_ctimespec};
    memset(data,0,40);
    for(unsigned i=0;i<4;i++) {
        int64_t value=(int64_t)times[i].tv_sec*10000000LL+116444736000000000LL+times[i].tv_nsec/100;
        memcpy(data+i*8,&value,8);
    }
    uint32_t attr=S_ISDIR(st->st_mode)?0x10U:(st->st_mode&S_IWUSR)?0x80U:1U;
    memcpy(data+32,&attr,4);
}
#include "JitFreeDirectoryQuery.inc"
static void query_attributes(Call *c,const uint64_t *a,int full) {
    size_t length=full?56:40;
    if(!memory(c,a[1],length,UC_PROT_WRITE))return;
    char path[PATH_BYTES];int insensitive=0,root=-1,fd=-1;
    if(!nt_path(c,full ? "NtQueryFullAttributesFile" : "NtQueryAttributesFile",a[0],path,&insensitive,&root,NULL))return;
#ifdef PC_JF_FILE_TRACE
    fprintf(stderr,"file attributes path=%s ",path);
#endif
    *c->status=open_path(root,path,insensitive,&fd);
#ifdef PC_JF_FILE_TRACE
    fprintf(stderr,"status=%x\n",*c->status);
#endif
    if(*c->status)return;
    struct stat st;int failed=fstat(fd,&st),saved=errno;close(fd);
    if(failed) { *c->status=host_status(saved);return; }
    if(!S_ISREG(st.st_mode)&&!S_ISDIR(st.st_mode)) { *c->status=NOT_SUPPORTED;return; }
    uint8_t basic[40],data[56]={0};stat_basic_information(&st,basic);
    if(full) {
        memcpy(data,basic,32);memcpy(data+48,basic+32,4);
        int64_t allocation=S_ISDIR(st.st_mode)?0:(int64_t)st.st_blocks*512;
        int64_t bytes=S_ISDIR(st.st_mode)?0:st.st_size;
        memcpy(data+32,&allocation,8);memcpy(data+40,&bytes,8);
    } else memcpy(data,basic,40);
    if(put(c,a[1],data,length))*c->status=SUCCESS;
}
static void query_file(Call *c,const uint64_t *a,int set) {
    uint64_t io=a[1];
    if (!memory(c,io,16,UC_PROT_WRITE)) return;
    File *f=file(c,a[0]);
    if (!f) { io_result(c,io,*c->status,0);return; }
    uint32_t type=(uint32_t)a[4];size_t size=type==4 ? 40 : type==5 ? 24 : type==6 || type==14 ? 8 : 0;
    if (!size || (set && type!=14)) { io_result(c,io,NOT_IMPLEMENTED,0);return; }
    if ((uint32_t)a[3]<size) { io_result(c,io,BUFFER_TOO_SMALL,0);return; }
    if (!memory(c,a[2],size,set ? UC_PROT_READ : UC_PROT_WRITE)) { io_result(c,io,*c->status,0);return; }
    if (overlap(a[2],size,io,16)) { io_result(c,io,INVALID_PARAMETER,0);return; }
    if (set) {
        if(f->directory) { io_result(c,io,IS_DIRECTORY,0);return; }
        int64_t offset=0;
        if (!get(c,a[2],&offset,8)) return;
        if (offset<0) { io_result(c,io,INVALID_PARAMETER,0);return; }
        f->position=(uint64_t)offset;io_result(c,io,SUCCESS,0);return;
    }
    uint8_t data[40]={0};struct stat st;
    if (fstat(f->fd,&st)) { io_result(c,io,host_status(errno),0);return; }
    if (type==4) {
        stat_basic_information(&st,data);
    } else if (type==5) {
        int64_t allocation=f->directory ? 0 : (int64_t)st.st_blocks*512,size_bytes=f->directory ? 0 : st.st_size;
        uint32_t links=f->directory ? 1 : (uint32_t)st.st_nlink;
        memcpy(data,&allocation,8);memcpy(data+8,&size_bytes,8);memcpy(data+16,&links,4);
        data[21]=(uint8_t)f->directory;
    } else { uint64_t value=type==6 ? (uint64_t)st.st_ino : f->position;memcpy(data,&value,8); }
    if (!put(c,a[2],data,size)) return;
    io_result(c,io,SUCCESS,size);
}
static void query_volume(Call *c,const uint64_t *a) {
    uint64_t io=a[1];
    if(!memory(c,io,16,UC_PROT_WRITE))return;
    File *f=file(c,a[0]);
    if(!f) { io_result(c,io,*c->status,0);return; }
    if((uint32_t)a[4]!=4) { io_result(c,io,NOT_IMPLEMENTED,0);return; }
    if((uint32_t)a[3]<8) { io_result(c,io,BUFFER_TOO_SMALL,0);return; }
    if(!memory(c,a[2],8,UC_PROT_WRITE)) { io_result(c,io,*c->status,0);return; }
    if(overlap(a[2],8,io,16)) { io_result(c,io,INVALID_PARAMETER,0);return; }
    // The supplied C: capability is a mounted, read-only virtual disk.
    // No host device ID or removable-media property is exposed.
    uint32_t info[2]={7,0x22};
    if(put(c,a[2],info,sizeof(info)))io_result(c,io,SUCCESS,sizeof(info));
}

static Section *section(Call *c,uint64_t handle) {
    for (unsigned i=0;i<SECTION_COUNT;i++)
        if ((c->fs->sections[i].fd>=0 || c->fs->sections[i].anonymous) && c->fs->sections[i].handle==handle) return &c->fs->sections[i];
    *c->status=INVALID_HANDLE;return NULL;
}
static void anonymous_release(PCJitFreeFileSystem *fs,AnonymousSection *backing) {
    if(backing && !--backing->references) {
        fs->anonymous_bytes-=backing->size;free(backing->bytes);free(backing);
    }
}
static void create_anonymous_section(Call *c,const uint64_t *a,uint32_t access,uint32_t protect,int64_t requested) {
    if(requested<=0) { *c->status=INVALID_PARAMETER;return; }
    if((protect!=2 && protect!=4) || (access&~0x001f001fU)) { *c->status=NOT_SUPPORTED;return; }
    if((uint64_t)requested>VIEW_LIMIT) { *c->status=NO_MEMORY;return; }
    size_t size=((size_t)requested+PAGE-1)&~(PAGE-1);
    if(size>TOTAL_VIEW_LIMIT-c->fs->anonymous_bytes) { *c->status=NO_MEMORY;return; }
    Section *slot=NULL;
    for(unsigned i=0;i<SECTION_COUNT;i++)
        if(c->fs->sections[i].fd<0 && !c->fs->sections[i].anonymous) { slot=&c->fs->sections[i];break; }
    if(!slot) { *c->status=NO_MEMORY;return; }
    AnonymousSection *backing=calloc(1,sizeof(*backing));
    if(!backing) { *c->status=NO_MEMORY;return; }
    backing->bytes=calloc(1,size);
    if(!backing->bytes) { free(backing);*c->status=NO_MEMORY;return; }
    backing->size=size;backing->references=1;
    uint64_t handle=c->fs->next_section_handle++;
    if(!put(c,a[0],&handle,8)) { free(backing->bytes);free(backing);return; }
    *slot=(Section){.fd=-1,.handle=handle,.size=size,.access=access,.protection=protect,.anonymous=backing};
    c->fs->anonymous_bytes+=size;c->fs->result->section_creates++;
    c->fs->result->anonymous_sections_created++;*c->status=SUCCESS;
}
static int unnamed_attributes(Call *c,uint64_t address) {
    if (!address) return 1;
    uint8_t attr[48];uint32_t length=0,flags=0;uint64_t root=0,name=0,security=0,qos=0;
    if (!get(c,address,attr,sizeof(attr))) return 0;
    memcpy(&length,attr,4);memcpy(&root,attr+8,8);memcpy(&name,attr+16,8);
    memcpy(&flags,attr+24,4);memcpy(&security,attr+32,8);memcpy(&qos,attr+40,8);
    if (length!=48) { *c->status=INVALID_PARAMETER;return 0; }
    if (root || name || security || qos || (flags&~0xc2U)) { *c->status=NOT_SUPPORTED;return 0; }
    return 1;
}
static void create_section(Call *c,const uint64_t *a) {
    uint32_t access=(uint32_t)a[1],protect=(uint32_t)a[4],attributes=(uint32_t)a[5];
    int64_t requested=0;uint64_t zero=0;
    if (!memory(c,a[0],8,UC_PROT_WRITE) || (a[3] && !get(c,a[3],&requested,8))) return;
    if (a[3] && overlap(a[0],8,a[3],8)) { *c->status=INVALID_PARAMETER;return; }
    if (!unnamed_attributes(c,a[2])) return;
    if (!put(c,a[0],&zero,8)) return;
    if(!a[6] && attributes==SEC_COMMIT) { create_anonymous_section(c,a,access,protect,requested);return; }
    // SEC_IMAGE maps AMD64 bytes with image permissions. The upper Windows
    // loader remains responsible for imports, relocations and initialization.
    int image_section=attributes==SEC_IMAGE;
    if (!a[6] || (attributes!=SEC_COMMIT && !image_section) ||
        (protect!=2 && protect!=8 && protect!=32 && protect!=128) ||
        (access&~(image_section ? 0x001f001fU : 0x001f000dU))) { *c->status=NOT_SUPPORTED;return; }
    if (requested<0) { *c->status=INVALID_PARAMETER;return; }
    File *f=file(c,a[6]);if (!f) return;
    if (!(f->access&READ_ACCESS)) { *c->status=ACCESS_DENIED;return; }
    if(f->directory) { *c->status=0xc0000020U;return; }
    struct stat st;
    if (fstat(f->fd,&st)) { *c->status=host_status(errno);return; }
    if (st.st_size<=0) { *c->status=0xc0000020U;return; } // INVALID_FILE_FOR_SECTION
    if ((uint64_t)st.st_size>INT64_MAX-(PAGE-1)) { *c->status=0xc0000040U;return; }
    if ((uint64_t)requested>(uint64_t)st.st_size) { *c->status=0xc0000040U;return; }
    uint64_t size=((requested ? (uint64_t)requested : (uint64_t)st.st_size)+PAGE-1)&~(PAGE-1);
    Section *slot=NULL;
    for (unsigned i=0;i<SECTION_COUNT;i++) if (c->fs->sections[i].fd<0 && !c->fs->sections[i].anonymous) { slot=&c->fs->sections[i];break; }
    if (!slot) { *c->status=NO_MEMORY;return; }
    PCJitFreePEImage *image=NULL;
    if (image_section) {
        if (requested) { *c->status=NOT_SUPPORTED;return; }
        *c->status=prepare_read(f->fd,0,(uint64_t)st.st_size);
        if (*c->status) return;
        *c->status=pc_jf_pe_read(f->fd,(uint64_t)st.st_size,&image);
        if (*c->status) return;
        if (image->metadata.size>TOTAL_VIEW_LIMIT-c->fs->template_bytes) {
            pc_jf_pe_destroy(image);*c->status=NO_MEMORY;return;
        }
        size=image->metadata.size;
    }
    int fd=fcntl(f->fd,F_DUPFD_CLOEXEC,0);
    if (fd<0) { pc_jf_pe_destroy(image);*c->status=host_status(errno);return; }
    uint64_t handle=c->fs->next_section_handle++;
    if (!put(c,a[0],&handle,8)) { close(fd);pc_jf_pe_destroy(image);return; }
    *slot=(Section){.fd=fd,.handle=handle,.size=size,.file_size=(uint64_t)st.st_size,
        .access=access,.protection=protect,.sharing=f->sharing,.device=f->device,.inode=f->inode,.image=image};
    if (image) { c->fs->template_bytes+=image->metadata.size;c->fs->result->image_sections_created++; }
    c->fs->result->section_creates++;*c->status=SUCCESS;
}
static uc_err view_base(uc_engine *uc,uint64_t requested,size_t bytes,uint64_t *out) {
    uc_mem_region *regions=NULL;uint32_t count=0;
    uc_err error=uc_mem_regions(uc,&regions,&count);
    if (error) return error;
    uint64_t base=requested ? requested : VIEW_FIRST;
    for (uint32_t attempt=0;attempt<=count;attempt++) {
        if (base<GRANULARITY || base>=ADDRESS_END || bytes>ADDRESS_END-base) { base=0;break; }
        uint64_t next=base;
        for (uint32_t i=0;i<count;i++) {
            if (base<=regions[i].end && regions[i].begin<base+bytes) {
                if (requested || regions[i].end>ADDRESS_END-GRANULARITY) { base=0;goto done; }
                uint64_t bumped=(regions[i].end+GRANULARITY)&~(GRANULARITY-1);
                if (bumped>next) next=bumped;
            }
        }
        if (next==base) break;
        base=next;
    }
done:
    uc_free(regions);*out=base;return UC_ERR_OK;
}
static void map_section(Call *c,const uint64_t *a) {
    Section *s=section(c,a[0]);if (!s) return;
    if (a[1]!=UINT64_MAX) { *c->status=INVALID_HANDLE;return; }
    uint64_t base=0,size=0;int64_t offset=0;
    if (!memory(c,a[2],8,UC_PROT_READ|UC_PROT_WRITE) ||
        !memory(c,a[6],8,UC_PROT_READ|UC_PROT_WRITE) ||
        !get(c,a[2],&base,8) || !get(c,a[6],&size,8) ||
        (a[5] && (!memory(c,a[5],8,UC_PROT_READ|UC_PROT_WRITE) || !get(c,a[5],&offset,8)))) return;
    if (overlap(a[2],8,a[6],8) || (a[5] && (overlap(a[2],8,a[5],8) || overlap(a[6],8,a[5],8)))) {
        *c->status=INVALID_PARAMETER;return;
    }
    if (a[3] || a[4] || ((uint32_t)a[7]!=1 && (uint32_t)a[7]!=2) || (uint32_t)a[8]) {
        *c->status=NOT_SUPPORTED;return;
    }
    uint32_t protect=(uint32_t)a[9],permissions=0;
    if (protect==2) permissions=UC_PROT_READ;
    else if (protect==8 || (s->anonymous && protect==4)) permissions=UC_PROT_READ|UC_PROT_WRITE;
    else if (protect==32) permissions=UC_PROT_READ|UC_PROT_EXEC;
    else if (protect==128) permissions=UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC;
    else { *c->status=0xc0000045U;return; } // INVALID_PAGE_PROTECTION
    if (!(s->access&4) || (!s->image && (permissions&UC_PROT_EXEC) && !(s->access&8)) ||
        (s->anonymous && protect==4 && (!(s->access&2) || s->protection!=4))) {
        *c->status=ACCESS_DENIED;return;
    }
    if(s->anonymous) {
        if(protect!=2 && protect!=4) { *c->status=NOT_SUPPORTED;return; }
        // The CPU adapter cannot maintain simultaneous shared aliases yet.
        // Fail those explicitly; sequential Wine Toolhelp views retain writes.
        for(unsigned i=0;i<VIEW_COUNT;i++)
            if(c->fs->views[i].length && c->fs->views[i].anonymous==s->anonymous) { *c->status=NOT_SUPPORTED;return; }
    }
    if (!s->image && (permissions&UC_PROT_EXEC) && s->protection!=32 && s->protection!=128) {
        *c->status=0xc000004eU;return;
    }
    if (offset<0) { *c->status=INVALID_PARAMETER;return; }
    if ((base&(GRANULARITY-1)) || ((uint64_t)offset&(GRANULARITY-1))) { *c->status=0xc0000220U;return; }
    if (s->image && offset) { *c->status=NOT_SUPPORTED;return; }
    if ((uint64_t)offset>=s->size || size>s->size-(uint64_t)offset) { *c->status=0xc000001fU;return; }
    uint64_t bytes=s->image ? s->size : size ? (size+PAGE-1)&~(PAGE-1) : s->size-(uint64_t)offset;
    if (!bytes || bytes>(s->image ? IMAGE_VIEW_LIMIT : VIEW_LIMIT) || bytes>TOTAL_VIEW_LIMIT-c->fs->mapped_bytes) {
        *c->status=NO_MEMORY;return;
    }
    View *slot=NULL;
    for (unsigned i=0;i<VIEW_COUNT;i++) if (!c->fs->views[i].length) { slot=&c->fs->views[i];break; }
    if (!slot) { *c->status=NO_MEMORY;return; }
    uint64_t chosen=0;
    if (s->image && !base) {
        *c->error=view_base(c->fs->uc,s->image->metadata.preferred_base,(size_t)bytes,&chosen);
        if (*c->error) return;
    }
    if (!chosen) *c->error=view_base(c->fs->uc,base,(size_t)bytes,&chosen);
    if (*c->error) return;
    if (!chosen) { *c->status=0xc0000018U;return; }
    // Host storage is ordinary data, including guest EXEC permissions. A
    // bounded snapshot avoids host SIGBUS if an external file is truncated.
    // File views stay private; anonymous sequential views retain real content.
    void *buffer=calloc(1,(size_t)bytes);
    if (!buffer) { *c->status=NO_MEMORY;return; }
    uint64_t available=(uint64_t)offset<s->file_size ? s->file_size-(uint64_t)offset : 0;
    size_t wanted=(size_t)(available<bytes ? available : bytes),read=0;
    if (s->image) { memcpy(buffer,s->image->bytes,(size_t)bytes);wanted=0; }
    if(s->anonymous) { memcpy(buffer,s->anonymous->bytes+(size_t)offset,(size_t)bytes);wanted=0; }
    if(wanted) {
        *c->status=prepare_read(s->fd,(uint64_t)offset,wanted);
        if(*c->status) { free(buffer);return; }
    }
    while (read<wanted) {
        ssize_t got=pread(s->fd,(char *)buffer+read,wanted-read,(off_t)((uint64_t)offset+read));
        if (got<0 && errno==EINTR) continue;
        if (got<=0) { *c->status=got<0 ? host_status(errno) : 0xc0000185U;free(buffer);return; }
        read+=(size_t)got;
    }
    *c->error=uc_mem_map_ptr(c->fs->uc,chosen,(size_t)bytes,s->image ? UC_PROT_NONE : permissions,buffer);
    if (*c->error) { free(buffer);if (*c->error==UC_ERR_NOMEM) { *c->error=UC_ERR_OK;*c->status=NO_MEMORY; }return; }
    if (s->image) {
        *c->error=uc_mem_protect(c->fs->uc,chosen,s->image->metadata.headers,UC_PROT_READ);
        for (uint32_t i=0;!*c->error && i<s->image->metadata.section_count;i++) {
            const PCJitFreeSection *section=&s->image->metadata.sections[i];
            uint32_t initial=0;
            page_permissions(image_protection(section->protection),&initial);
            *c->error=uc_mem_protect(c->fs->uc,chosen+section->offset,section->size,initial);
        }
        if (*c->error) { uc_mem_unmap(c->fs->uc,chosen,(size_t)bytes);free(buffer);return; }
    }
    uint32_t *image_pages=NULL;
    if (s->image) {
        image_pages=calloc((size_t)bytes/PAGE,sizeof(*image_pages));
        if (!image_pages) { uc_mem_unmap(c->fs->uc,chosen,(size_t)bytes);free(buffer);*c->status=NO_MEMORY;return; }
        for (size_t page=0;page<bytes/PAGE;page++) image_pages[page]=1;
        for (size_t page=0;page<s->image->metadata.headers/PAGE;page++) image_pages[page]=2;
        for (uint32_t i=0;i<s->image->metadata.section_count;i++) {
            const PCJitFreeSection *section=&s->image->metadata.sections[i];
            for (size_t page=section->offset/PAGE;page<(section->offset+section->size)/PAGE;page++)
                image_pages[page]=image_protection(section->protection);
        }
    }
    // Output pointers cannot point into this new mapping: they were validated
    // against the pre-existing map, and address collisions were rejected.
    if (!put(c,a[2],&chosen,8) || !put(c,a[6],&bytes,8) ||
        (a[5] && !put(c,a[5],&offset,8))) {
        uc_mem_unmap(c->fs->uc,chosen,(size_t)bytes);free(buffer);free(image_pages);return;
    }
    *slot=(View){.base=chosen,.length=(size_t)bytes,.bytes=buffer,.permissions=permissions,.image_pages=image_pages,
        .allocation_protect=s->image ? 0x80U : protect,
        .sharing=s->sharing,.device=s->device,.inode=s->inode,.is_image=s->image!=NULL,
        .anonymous=s->anonymous,.anonymous_offset=(size_t)offset};
    if(s->anonymous) { s->anonymous->references++;c->fs->result->anonymous_views_mapped++; }
    if (s->image) {
        slot->image=s->image->metadata;c->fs->result->image_views_mapped++;
#ifdef PC_BLINK_OPCODE_HISTOGRAM
        if(image_record_count<512) {
            PCJitFreeImageRecord *record=&image_records[image_record_count++];
            snprintf(record->name,sizeof(record->name),"unknown");
#ifdef F_GETPATH
            char image_path[1024];
            if(!fcntl(s->fd,F_GETPATH,image_path)) {
                const char *leaf=strrchr(image_path,'/');snprintf(record->name,sizeof(record->name),"%s",leaf?leaf+1:image_path);
            }
#endif
            record->base=chosen;record->size=bytes;
        }
#endif
#ifdef PC_JF_FILE_TRACE
        const char *name="unknown";
#ifdef F_GETPATH
        char source_path[1024];
        if(!fcntl(s->fd,F_GETPATH,source_path)) {
            const char *leaf=strrchr(source_path,'/');name=leaf?leaf+1:source_path;
        }
#endif
        fprintf(stderr,"[file-image-map] name=%s base=%llx size=%llx preferred=%llx entry=%llx\n",name,
            (unsigned long long)chosen,(unsigned long long)bytes,
            (unsigned long long)s->image->metadata.preferred_base,
            (unsigned long long)(chosen+s->image->metadata.entry_rva));
#endif
    }
    c->fs->mapped_bytes+=(size_t)bytes;c->fs->result->section_bytes_loaded+=read;
    if (c->fs->mapped_bytes>c->fs->result->peak_guest_mapped_bytes)
        c->fs->result->peak_guest_mapped_bytes=c->fs->mapped_bytes;
    c->fs->result->section_maps++;
    *c->status=s->image && chosen!=s->image->metadata.preferred_base ? 0x40000003U : SUCCESS;
}
static void unmap_section(Call *c,const uint64_t *a) {
    if (a[0]!=UINT64_MAX) { *c->status=INVALID_HANDLE;return; }
    for (unsigned i=0;i<VIEW_COUNT;i++) {
        View *v=&c->fs->views[i];
        if (!v->length || a[1]<v->base || a[1]-v->base>=v->length) continue;
        *c->error=uc_ctl_remove_cache(c->fs->uc,v->base,v->base+v->length);
        if (*c->error) return;
        if(v->anonymous && (v->permissions&UC_PROT_WRITE)) {
            *c->error=uc_mem_read(c->fs->uc,v->base,v->anonymous->bytes+v->anonymous_offset,v->length);
            if(*c->error)return;
        }
        *c->error=uc_mem_unmap(c->fs->uc,v->base,v->length);
        if (*c->error) return;
        if(v->anonymous)c->fs->result->anonymous_views_unmapped++;
        anonymous_release(c->fs,v->anonymous);
        c->fs->mapped_bytes-=v->length;free(v->bytes);free(v->image_pages);memset(v,0,sizeof(*v));
        c->fs->result->section_unmaps++;*c->status=SUCCESS;return;
    }
    *c->status=0xc0000019U; // NOT_MAPPED_VIEW
}
// Image sections are private snapshots. Wine's loader must temporarily make
// IAT/relocation pages writable, then restore the original protection. Guest
// EXEC permissions remain interpreted data; no executable host memory exists.
static int protect_image(Call *c,const uint64_t *a) {
    uint64_t address=0,bytes=0;
    if (a[0]!=UINT64_MAX) { *c->status=INVALID_HANDLE;return 1; }
    if (!memory(c,a[1],8,UC_PROT_READ|UC_PROT_WRITE) ||
        !memory(c,a[2],8,UC_PROT_READ|UC_PROT_WRITE) ||
        !get(c,a[1],&address,8) || !get(c,a[2],&bytes,8)) return 1;
    View *view=NULL;
    for (unsigned i=0;i<VIEW_COUNT;i++) {
        View *v=&c->fs->views[i];
        if (v->length && address>=v->base && address-v->base<v->length) { view=v;break; }
    }
    if (!view) return 0; // The PRIVATE-memory provider owns other regions.
    *c->status=INVALID_PARAMETER;
    if (!view->is_image) { *c->status=NOT_SUPPORTED;return 1; }
    uint32_t permissions=0;
    if (!page_permissions((uint32_t)a[3],&permissions)) { *c->status=0xc0000045U;return 1; }
    if (!bytes || bytes>view->length-(address-view->base)) return 1;
    uint64_t base=address&~(PAGE-1),end=(address+bytes+PAGE-1)&~(PAGE-1),length=end-base;
    if (!memory(c,a[4],4,UC_PROT_WRITE)) return 1;
    if (overlap(a[1],8,a[2],8) || overlap(a[1],8,a[4],4) || overlap(a[2],8,a[4],4)) return 1;
    // Output cells inside the affected pages need a separate Windows probe
    // semantics implementation. Fail clearly rather than bypassing protection.
    if (overlap(base,(size_t)length,a[1],8) || overlap(base,(size_t)length,a[2],8) || overlap(base,(size_t)length,a[4],4)) {
        *c->status=NOT_SUPPORTED;return 1;
    }
    uint32_t old=view->image_pages[(base-view->base)/PAGE];
    *c->error=uc_ctl_remove_cache(c->fs->uc,base,end);
    if (*c->error) return 1;
    *c->error=uc_mem_protect(c->fs->uc,base,(size_t)length,permissions);
    if (*c->error) return 1;
    for (size_t page=(size_t)(base-view->base)/PAGE;page<(end-view->base)/PAGE;page++) view->image_pages[page]=(uint32_t)a[3];
    if (!put(c,a[1],&base,8) || !put(c,a[2],&length,8) || !put(c,a[4],&old,4)) return 1;
    *c->status=SUCCESS;return 1;
}
static void query_section(Call *c,const uint64_t *a) {
    Section *s=section(c,a[0]);if (!s) return;
    if (!(s->access&1)) { *c->status=ACCESS_DENIED;return; }
    uint32_t kind=(uint32_t)a[1];uint64_t length=kind==0 ? 24 : 64;
    if (kind>1) { *c->status=NOT_IMPLEMENTED;return; }
    if (a[3]<length) { *c->status=0xc0000004U;return; }
    if (kind==1 && !s->image) { *c->status=0xc0000049U;return; } // SECTION_NOT_IMAGE
    if (!memory(c,a[2],(size_t)length,UC_PROT_WRITE) || (a[4] && !memory(c,a[4],8,UC_PROT_WRITE))) return;
    if (a[4] && overlap(a[2],(size_t)length,a[4],8)) { *c->status=INVALID_PARAMETER;return; }
    uint8_t info[64]={0};
    if (!kind) {
        uint32_t attributes=s->anonymous ? SEC_COMMIT : SEC_FILE|(s->image ? SEC_IMAGE : 0);
        memcpy(info+8,&attributes,4);memcpy(info+16,&s->size,8);
    } else {
        const PCJitFreePEMetadata *m=&s->image->metadata;
        uint64_t entry=m->preferred_base+m->entry_rva;
        memcpy(info,&entry,8);memcpy(info+16,&m->stack_reserve,8);memcpy(info+24,&m->stack_commit,8);
        memcpy(info+32,&m->subsystem,4);memcpy(info+36,&m->subsystem_minor,2);memcpy(info+38,&m->subsystem_major,2);
        memcpy(info+40,&m->os_major,2);memcpy(info+42,&m->os_minor,2);memcpy(info+44,&m->characteristics,2);
        memcpy(info+46,&m->dll_characteristics,2);memcpy(info+48,&m->machine,2);
        info[50]=(uint8_t)m->contains_code;info[51]=(uint8_t)m->image_flags;
        memcpy(info+52,&m->loader_flags,4);memcpy(info+56,&m->file_size,4);memcpy(info+60,&m->checksum,4);
        c->fs->result->image_information_queries++;
    }
    if (!put(c,a[2],info,(size_t)length) || (a[4] && !put(c,a[4],&length,8))) return;
    *c->status=SUCCESS;
}
int pc_jf_files_image_matches_fd(const PCJitFreeFileSystem *fs,uint64_t base,int fd) {
    struct stat st;
    if (!fs || fd<0 || fstat(fd,&st) || !S_ISREG(st.st_mode)) return 0;
    for (unsigned i=0;i<VIEW_COUNT;i++) {
        const View *view=&fs->views[i];
        if (view->length && view->is_image && view->base==base &&
            view->device==st.st_dev && view->inode==st.st_ino) return 1;
    }
    return 0;
}
int pc_jf_files_access(const PCJitFreeFileSystem *fs,uint64_t address,size_t bytes,uint32_t permissions) {
    if (!fs || !bytes || bytes>UINT64_MAX-address) return 0;
    for (unsigned i=0;i<VIEW_COUNT;i++) {
        const View *v=&fs->views[i];
        if (!v->length || address<v->base || bytes>v->length || address-v->base>v->length-bytes) continue;
        if (!v->is_image) return (v->permissions&permissions)==permissions;
        size_t first=(size_t)(address-v->base)/PAGE,last=(size_t)(address-v->base+bytes-1)/PAGE;
        for (size_t page=first;page<=last;page++) {
            uint32_t actual=0;
            if (!page_permissions(v->image_pages[page],&actual) || (actual&permissions)!=permissions) return 0;
        }
        return 1;
    }
    return 0;
}
int pc_jf_files_query_region(const PCJitFreeFileSystem *fs,uint64_t address,
    PCJitFreeMemoryRegion *region,uint64_t *next_base) {
    if(!fs || !region || !next_base || address>=ADDRESS_END)return -1;
    uint64_t base=address&~(PAGE-1),next=ADDRESS_END;
    const View *owner=NULL;
    for(unsigned i=0;i<VIEW_COUNT;i++) {
        const View *v=&fs->views[i];if(!v->length)continue;
        if(v->base>base && v->base<next)next=v->base;
        if(base>=v->base && base-v->base<v->length)owner=v;
    }
    PCJitFreeMemoryRegion info={0};
    if(owner) {
        uint64_t end=owner->base+owner->length;
        uint32_t protection=owner->allocation_protect;
        if(owner->is_image) {
            size_t page=(size_t)(base-owner->base)/PAGE;
            protection=owner->image_pages[page++];
            while(page<owner->length/PAGE && owner->image_pages[page]==protection)page++;
            end=owner->base+page*PAGE;
        }
        info=(PCJitFreeMemoryRegion){.base=base,.allocation_base=owner->base,.region_size=end-base,
            .allocation_protect=owner->allocation_protect,.state=0x1000,.protect=protection,
            .type=owner->is_image ? SEC_IMAGE : 0x40000};
    }
    *region=info;*next_base=next;return owner!=NULL;
}

uc_err pc_jf_files_create(uc_engine *uc,int root,PCJitFreeResult *result,PCJitFreeFileSystem **out) {
    return pc_jf_files_create_with_game_root(uc,root,-1,result,out);
}
uc_err pc_jf_files_create_with_game_root(uc_engine *uc,int root,int game_root,
    PCJitFreeResult *result,PCJitFreeFileSystem **out) {
    if (!out) return UC_ERR_ARG;
    *out=NULL;struct stat st;
    if (!uc || !result || root<0 || game_root < -1) return UC_ERR_ARG;
    // Validate all borrowed inputs before dup can reuse a closed descriptor.
    // Otherwise a stale D: fd may become the newly acquired C: duplicate.
    if(fstat(root,&st) || !S_ISDIR(st.st_mode) ||
       (game_root>=0 && (fstat(game_root,&st) || !S_ISDIR(st.st_mode))))return UC_ERR_ARG;
    PCJitFreeFileSystem *fs=calloc(1,sizeof(*fs));
    if (!fs) return UC_ERR_NOMEM;
    fs->root=fcntl(root,F_DUPFD_CLOEXEC,0);fs->game_root=-1;
    if (fs->root<0 || fstat(fs->root,&st) || !S_ISDIR(st.st_mode)) {
        if(fs->root>=0)close(fs->root);free(fs);return UC_ERR_ARG;
    }
    if(game_root>=0) {
        fs->game_root=fcntl(game_root,F_DUPFD_CLOEXEC,0);
        if(fs->game_root<0 || fstat(fs->game_root,&st) || !S_ISDIR(st.st_mode)) {
            if(fs->game_root>=0)close(fs->game_root);close(fs->root);free(fs);return UC_ERR_ARG;
        }
    }
    fs->uc=uc;fs->result=result;fs->next_handle=HANDLE_BASE;fs->next_section_handle=SECTION_HANDLE_BASE;
    for (unsigned i=0;i<HANDLE_COUNT;i++) fs->files[i].fd=-1;
    for (unsigned i=0;i<SECTION_COUNT;i++) fs->sections[i].fd=-1;
    *out=fs;return UC_ERR_OK;
}
int pc_jf_files_handle_inheritable(const PCJitFreeFileSystem *fs,uint64_t handle) {
    if (!fs) return -1;
    for (unsigned i=0;i<HANDLE_COUNT;i++)
        if (fs->files[i].fd>=0 && fs->files[i].handle==handle) return fs->files[i].inheritable ? 1 : 0;
    return -1;
}
void pc_jf_files_set_read_chunk(PCJitFreeFileSystem *fs,size_t bytes) {
    if (fs) fs->read_chunk=bytes>READ_CHUNK ? READ_CHUNK : bytes;
}
void pc_jf_files_destroy(PCJitFreeFileSystem *fs) {
    if (!fs) return;
    for (unsigned i=0;i<HANDLE_COUNT;i++) {
        directory_clear(fs,&fs->files[i]);
        if (fs->files[i].fd>=0) { fs->result->outstanding_file_handles++;close(fs->files[i].fd); }
    }
    for (unsigned i=0;i<SECTION_COUNT;i++) if (fs->sections[i].fd>=0 || fs->sections[i].anonymous) {
        fs->result->outstanding_section_handles++;
        if(fs->sections[i].anonymous)fs->result->outstanding_anonymous_section_handles++;
        if(fs->sections[i].fd>=0)close(fs->sections[i].fd);
        pc_jf_pe_destroy(fs->sections[i].image);anonymous_release(fs,fs->sections[i].anonymous);
    }
    for (unsigned i=0;i<VIEW_COUNT;i++) if (fs->views[i].length) {
        fs->result->outstanding_section_views++;
        if(fs->views[i].anonymous)fs->result->outstanding_anonymous_section_views++;
        uc_err error=uc_mem_unmap(fs->uc,fs->views[i].base,fs->views[i].length);
        if (error && !fs->result->status) fs->result->status=PC_JF_CLEANUP;
        free(fs->views[i].bytes);
        free(fs->views[i].image_pages);
        anonymous_release(fs,fs->views[i].anonymous);
    }
    close(fs->root);if(fs->game_root>=0)close(fs->game_root);free(fs);
}
int pc_jf_files_nt_call(PCJitFreeFileSystem *fs,uint32_t id,const uint64_t a[11],
                        PCJitFreeGuestAccess access,void *context,uint32_t *status,uc_err *error) {
    if (!fs || !a || !access || !status || !error) return 0;
    if (id!=0x55 && id!=0x33 && id!=0x06 && id!=0x11 && id!=0x27 && id!=0x0f &&
        id!=0x4a && id!=0x28 && id!=0x2a && id!=0x51 && id!=0x50 && id!=0x49 && id!=0x3d && id!=0xbe && id!=0x35) return 0;
    Call c={fs,access,context,status,error};*error=UC_ERR_OK;*status=NOT_IMPLEMENTED;
    if (id==0x50) {
        int handled=protect_image(&c,a);
        if (handled) fs->result->section_api_calls++;
        return handled;
    }
    if (id==0x4a || id==0x28 || id==0x2a || id==0x51) fs->result->section_api_calls++;
    else if (id==0x0f) {
        for (unsigned i=0;i<SECTION_COUNT;i++) if ((fs->sections[i].fd>=0 || fs->sections[i].anonymous) && fs->sections[i].handle==a[0]) {
            if (fs->sections[i].image) {
                fs->template_bytes-=fs->sections[i].image->metadata.size;
                pc_jf_pe_destroy(fs->sections[i].image);fs->sections[i].image=NULL;
            }
            if(fs->sections[i].fd>=0)close(fs->sections[i].fd);
            fs->sections[i].fd=-1;
            anonymous_release(fs,fs->sections[i].anonymous);fs->sections[i].anonymous=NULL;
            fs->result->section_closes++;fs->result->section_api_calls++;*status=SUCCESS;return 1;
        }
        fs->result->file_api_calls++;
    } else fs->result->file_api_calls++;
#ifdef PC_JF_FILE_TRACE
    if (id==0x55) {
        fprintf(stderr,"NtCreateFile arguments:");
        for (unsigned i=0;i<11;i++) fprintf(stderr," %llx",(unsigned long long)a[i]);
        fprintf(stderr,"\n");
    }
#endif
    switch (id) {
    case 0x3d: query_attributes(&c,a,0);break;
    case 0xbe: query_attributes(&c,a,1);break;
    case 0x4a: create_section(&c,a);break;
    case 0x28: map_section(&c,a);break;
    case 0x2a: unmap_section(&c,a);break;
    case 0x51: query_section(&c,a);break;
    case 0x55: create_file(&c,a,0);break;
    case 0x33: create_file(&c,a,1);break;
    case 0x06: read_file(&c,a);break;
    case 0x35: query_directory(&c,a);break;
    case 0x11: query_file(&c,a,0);break;
    case 0x27: query_file(&c,a,1);break;
    case 0x49: query_volume(&c,a);break;
    case 0x0f: {
        File *f=file(&c,a[0]);
        if (f) { directory_clear(fs,f);close(f->fd);f->fd=-1;fs->result->file_closes++;*status=SUCCESS; }
        break;
    }
    }
    return 1;
}
