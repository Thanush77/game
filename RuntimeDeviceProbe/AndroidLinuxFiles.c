#include "AndroidLinuxFiles.h"
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

struct PCAndroidLinuxFiles { int roots[3]; };
typedef struct {
    int parent,mount;bool writable,exists;struct stat st;
    char leaf[NAME_MAX+1],guest[PATH_MAX];
} resolved_path;

int pc_linux_files_errno(int e) {
    switch(e) {
        case EPERM:return 1;case ENOENT:return 2;case EINTR:return 4;case EIO:return 5;
        case EBADF:return 9;case EAGAIN:return 11;case ENOMEM:return 12;case EACCES:return 13;
        case EFAULT:return 14;case EBUSY:return 16;case EEXIST:return 17;case EXDEV:return 18;
        case ENOTDIR:return 20;case EISDIR:return 21;case EINVAL:return 22;case EMFILE:return 24;
        case EFBIG:return 27;case ENOSPC:return 28;case ESPIPE:return 29;case EROFS:return 30;
        case EMLINK:return 31;case ENAMETOOLONG:return 36;case ENOSYS:return 38;
        case ENOTEMPTY:return 39;case ELOOP:return 40;case EOVERFLOW:return 75;case ENOTSUP:return 95;
        default:return 5;
    }
}
static bool prefix(const char *path,const char *base) {
    size_t n=strlen(base);return !strncmp(path,base,n)&&(!path[n]||path[n]=='/');
}
static bool writable_path(const char *path) {
    return prefix(path,"/home/xuser")||prefix(path,"/tmp")||prefix(path,"/run/user/1000");
}
static int mount_for(PCAndroidLinuxFiles *fs,const char *path,bool *writable,const char **relative) {
    *writable=false;*relative=path[0]=='/'?path+1:path;
    if(fs->roots[PC_LINUX_GAME]>=0&&prefix(path,"/games")) {
        *relative=path+6;if(**relative=='/')(*relative)++;return PC_LINUX_GAME;
    }
    if(fs->roots[PC_LINUX_STATE]>=0&&(writable_path(path)||!strcmp(path,"/home")||
        !strcmp(path,"/run")||!strcmp(path,"/run/user"))) {
        *writable=writable_path(path);return PC_LINUX_STATE;
    }
    return PC_LINUX_ENGINE;
}
// Open each existing directory without following a native symlink. The guest
// resolver follows links itself; no native path is allowed to cross a mount.
static int parent_for(PCAndroidLinuxFiles *fs,const char *guest,resolved_path *out) {
    const char *relative;out->mount=mount_for(fs,guest,&out->writable,&relative);
    int fd=dup(fs->roots[out->mount]);if(fd<0)return pc_linux_files_errno(errno);
    char path[PATH_MAX];if(strlen(relative)>=sizeof(path)){close(fd);return 36;}
    strcpy(path,relative);char *cursor=path;
    while(1) {
        char *slash=strchr(cursor,'/');
        if(!slash)break;*slash=0;
        if(*cursor){int next=openat(fd,cursor,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
            if(next<0){int e=pc_linux_files_errno(errno);close(fd);return e;}close(fd);fd=next;}
        cursor=slash+1;
    }
    if(strlen(cursor)>NAME_MAX){close(fd);return 36;}
    strcpy(out->leaf,*cursor?cursor:".");out->parent=fd;return 0;
}
static int resolve(PCAndroidLinuxFiles *fs,const char *cwd,const char *input,bool follow,bool missing,resolved_path *out) {
    memset(out,0,sizeof(*out));out->parent=-1;
    if(!fs||!cwd||!input||!*input)return 2;
    const char android[]="/data/data/com.winlator/files/rootfs";
    if(prefix(input,android))input+=sizeof(android)-1;
    char pending[PATH_MAX],done[PATH_MAX]={0};unsigned links=0;
    int n=input[0]=='/'?snprintf(pending,sizeof(pending),"%s",input):snprintf(pending,sizeof(pending),"%s/%s",cwd,input);
    if(n<0||n>=(int)sizeof(pending))return 36;
    if(!pending[0])strcpy(pending,"/");
    while(1) {
        char *start=pending;while(*start=='/')start++;
        if(!*start) {
            if(!*done)strcpy(done,"/");
            int e=parent_for(fs,done,out);if(e)return e;
            if(fstatat(out->parent,out->leaf,&out->st,AT_SYMLINK_NOFOLLOW)){
                e=pc_linux_files_errno(errno);close(out->parent);out->parent=-1;return e;}
            out->exists=true;strcpy(out->guest,done);return 0;
        }
        char *end=start;while(*end&&*end!='/')end++;
        size_t length=(size_t)(end-start);char component[NAME_MAX+1],rest[PATH_MAX];
        if(length>NAME_MAX)return 36;memcpy(component,start,length);component[length]=0;
        strcpy(rest,end);bool final=true;for(const char *r=rest;*r;r++)if(*r!='/')final=false;
        if(!strcmp(component,".")){strcpy(pending,rest);continue;}
        if(!strcmp(component,"..")) {
            if(!*done||!strcmp(done,"/"))return 13;
            char *last=strrchr(done,'/');if(last)*last=0;
            strcpy(pending,rest);continue;
        }
        size_t before=strlen(done);if(before+length+2>=sizeof(done))return 36;
        done[before]='/';memcpy(done+before+1,component,length+1);
        resolved_path at={.parent=-1};int e=parent_for(fs,done,&at);if(e)return e;
        if(fstatat(at.parent,at.leaf,&at.st,AT_SYMLINK_NOFOLLOW)) {
            e=pc_linux_files_errno(errno);
            if(e==2&&final&&missing){at.exists=false;strcpy(at.guest,done);*out=at;return 0;}
            close(at.parent);return e;
        }
        at.exists=true;
        if(S_ISLNK(at.st.st_mode)&&(!final||follow)) {
            if(++links>40){close(at.parent);return 40;}
            char target[PATH_MAX];ssize_t size=readlinkat(at.parent,at.leaf,target,sizeof(target)-1);
            close(at.parent);if(size<0)return pc_linux_files_errno(errno);target[size]=0;
            if(!size)return 2;
            if(target[0]=='/')done[0]=0;else done[before]=0;
            if(snprintf(pending,sizeof(pending),"%s%s",target,rest)>=(int)sizeof(pending))return 36;
            continue;
        }
        if((!final||rest[0])&&!S_ISDIR(at.st.st_mode)){close(at.parent);return 20;}
        if(final){strcpy(at.guest,done);*out=at;return 0;}
        close(at.parent);strcpy(pending,rest);
    }
}
static int make_dir(int root,const char *path) {
    char text[128];if(strlen(path)>=sizeof(text))return 36;strcpy(text,path);
    int fd=dup(root);if(fd<0)return pc_linux_files_errno(errno);
    char *save=NULL;
    for(char *part=strtok_r(text,"/",&save);part;part=strtok_r(NULL,"/",&save)) {
        if(mkdirat(fd,part,0700)&&errno!=EEXIST){int e=pc_linux_files_errno(errno);close(fd);return e;}
        int next=openat(fd,part,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        if(next<0){int e=pc_linux_files_errno(errno);close(fd);return e;}close(fd);fd=next;
    }
    close(fd);return 0;
}
PCAndroidLinuxFiles *pc_linux_files_create(const char *engine,const char *state,const char *game) {
    if(!engine)return NULL;PCAndroidLinuxFiles *fs=calloc(1,sizeof(*fs));if(!fs)return NULL;
    for(unsigned i=0;i<3;i++)fs->roots[i]=-1;
    const char *paths[]={engine,state,game};
    for(unsigned i=0;i<3;i++)if(paths[i]) {
        char real[PATH_MAX];if(!realpath(paths[i],real))goto fail;
        fs->roots[i]=open(real,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);if(fs->roots[i]<0)goto fail;
    }
    if(state&&(make_dir(fs->roots[1],"home/xuser")||make_dir(fs->roots[1],"tmp")||make_dir(fs->roots[1],"run/user/1000")))goto fail;
    return fs;
fail:
    pc_linux_files_destroy(fs);return NULL;
}
void pc_linux_files_destroy(PCAndroidLinuxFiles *fs) {
    if(!fs)return;for(unsigned i=0;i<3;i++)if(fs->roots[i]>=0)close(fs->roots[i]);free(fs);
}
int pc_linux_files_open(PCAndroidLinuxFiles *fs,const char *cwd,const char *path,uint64_t flags,uint32_t mode,
                        char *canonical,size_t capacity,int *mount) {
    const uint64_t allowed=3|0x40|0x80|0x100|0x200|0x400|0x800|0x1000|0x8000|0x10000|0x20000|0x80000|0x100000;
    if((flags&~allowed)||(flags&3)==3)return -22;
    bool exclusive=(flags&0xc0)==0xc0,nofollow=(flags&0x20000)!=0;
    resolved_path at;int e=resolve(fs,cwd,path,!exclusive&&!nofollow,(flags&0x40)!=0,&at);if(e)return -e;
    if(canonical&&strlen(at.guest)>=capacity){close(at.parent);return -36;}
    if(!at.writable&&((flags&3)||flags&(0x40|0x200))){close(at.parent);return -30;}
    if(nofollow&&at.exists&&S_ISLNK(at.st.st_mode)){close(at.parent);return -40;}
    int native=(int)(flags&3)|O_NOFOLLOW;
    if(flags&0x40)native|=O_CREAT;if(flags&0x80)native|=O_EXCL;
    if(flags&0x100)native|=O_NOCTTY;if(flags&0x200)native|=O_TRUNC;
    if(flags&0x400)native|=O_APPEND;if(flags&0x800)native|=O_NONBLOCK;
    if(flags&0x101000)native|=O_SYNC;
    if(flags&0x10000)native|=O_DIRECTORY;if(flags&0x80000)native|=O_CLOEXEC;
    int fd=openat(at.parent,at.leaf,native,(mode_t)(mode&0777));e=fd<0?pc_linux_files_errno(errno):0;
    close(at.parent);if(e)return -e;
    if(canonical)strcpy(canonical,at.guest);if(mount)*mount=at.mount;return fd;
}
int pc_linux_files_stat(PCAndroidLinuxFiles *fs,const char *cwd,const char *path,bool follow,struct stat *st) {
    resolved_path at;int e=resolve(fs,cwd,path,follow,false,&at);if(e)return e;
    *st=at.st;close(at.parent);return 0;
}
int pc_linux_files_canonical(PCAndroidLinuxFiles *fs,const char *cwd,const char *path,char *out,size_t capacity) {
    resolved_path at;int e=resolve(fs,cwd,path,true,false,&at);if(e)return e;
    if(!S_ISDIR(at.st.st_mode))e=20;else if(strlen(at.guest)>=capacity)e=36;else strcpy(out,at.guest);
    close(at.parent);return e;
}
int pc_linux_files_mkdir(PCAndroidLinuxFiles *fs,const char *cwd,const char *path,uint32_t mode) {
    resolved_path at;int e=resolve(fs,cwd,path,false,true,&at);if(e)return e;
    if(!at.writable)e=30;else if(mkdirat(at.parent,at.leaf,(mode_t)(mode&0777)))e=pc_linux_files_errno(errno);
    close(at.parent);return e;
}
int pc_linux_files_unlink(PCAndroidLinuxFiles *fs,const char *cwd,const char *path,bool directory) {
    resolved_path at;int e=resolve(fs,cwd,path,false,false,&at);if(e)return e;
    if(!at.writable)e=30;else if(unlinkat(at.parent,at.leaf,directory?AT_REMOVEDIR:0))e=pc_linux_files_errno(errno);
    close(at.parent);return e;
}
int pc_linux_files_symlink(PCAndroidLinuxFiles *fs,const char *cwd,const char *target,const char *path) {
    resolved_path at;int e=resolve(fs,cwd,path,false,true,&at);if(e)return e;
    if(!at.writable)e=30;else if(symlinkat(target,at.parent,at.leaf))e=pc_linux_files_errno(errno);
    close(at.parent);return e;
}
int pc_linux_files_readlink(PCAndroidLinuxFiles *fs,const char *cwd,const char *path,char *buffer,size_t capacity,size_t *length) {
    resolved_path at;int e=resolve(fs,cwd,path,false,false,&at);if(e)return e;
    if(!capacity)e=22;
    else {ssize_t n=readlinkat(at.parent,at.leaf,buffer,capacity);if(n<0)e=pc_linux_files_errno(errno);else *length=(size_t)n;}
    close(at.parent);return e;
}
int pc_linux_files_rename(PCAndroidLinuxFiles *fs,const char *cwd,const char *from,const char *to) {
    resolved_path old,new;int e=resolve(fs,cwd,from,false,false,&old);if(e)return e;
    e=resolve(fs,cwd,to,false,true,&new);if(e){close(old.parent);return e;}
    if(!old.writable||!new.writable)e=30;
    else if(old.mount!=new.mount)e=18;
    else if(renameat(old.parent,old.leaf,new.parent,new.leaf))e=pc_linux_files_errno(errno);
    close(old.parent);close(new.parent);return e;
}
int pc_linux_files_access(PCAndroidLinuxFiles *fs,const char *cwd,const char *path,unsigned mode) {
    if(mode&~7U)return 22;resolved_path at;int e=resolve(fs,cwd,path,true,false,&at);if(e)return e;
    if((mode&2)&&!at.writable)e=30;
    else if(((mode&4)&&!(at.st.st_mode&S_IRUSR))||((mode&2)&&!(at.st.st_mode&S_IWUSR))||
            ((mode&1)&&!(at.st.st_mode&S_IXUSR)))e=13;
    close(at.parent);return e;
}
