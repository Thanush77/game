#ifndef HALLOW_ANDROID_LINUX_FILES_H
#define HALLOW_ANDROID_LINUX_FILES_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/stat.h>

typedef struct PCAndroidLinuxFiles PCAndroidLinuxFiles;
enum { PC_LINUX_ENGINE=0, PC_LINUX_STATE=1, PC_LINUX_GAME=2 };
// Engine/game mounts are read-only. Only /home/xuser, /tmp and
// /run/user/1000 map to state. Native directory handles anchor every lookup;
// guest absolute symlinks resolve inside the guest namespace.
PCAndroidLinuxFiles *pc_linux_files_create(const char *engine,const char *state,const char *game);
void pc_linux_files_destroy(PCAndroidLinuxFiles *);
// FD returns are native descriptors or negative Linux errno. Other operations
// return zero or positive Linux errno. Canonical paths are guest paths.
int pc_linux_files_open(PCAndroidLinuxFiles *,const char *cwd,const char *path,uint64_t flags,
                        uint32_t mode,char *canonical,size_t capacity,int *mount);
int pc_linux_files_stat(PCAndroidLinuxFiles *,const char *cwd,const char *path,bool follow,struct stat *);
int pc_linux_files_canonical(PCAndroidLinuxFiles *,const char *cwd,const char *path,char *,size_t);
int pc_linux_files_mkdir(PCAndroidLinuxFiles *,const char *cwd,const char *path,uint32_t mode);
int pc_linux_files_unlink(PCAndroidLinuxFiles *,const char *cwd,const char *path,bool directory);
int pc_linux_files_symlink(PCAndroidLinuxFiles *,const char *cwd,const char *target,const char *path);
int pc_linux_files_readlink(PCAndroidLinuxFiles *,const char *cwd,const char *path,char *buffer,size_t capacity,size_t *length);
int pc_linux_files_rename(PCAndroidLinuxFiles *,const char *cwd,const char *from,const char *to);
int pc_linux_files_access(PCAndroidLinuxFiles *,const char *cwd,const char *path,unsigned mode);
int pc_linux_files_errno(int native_error);
#endif
