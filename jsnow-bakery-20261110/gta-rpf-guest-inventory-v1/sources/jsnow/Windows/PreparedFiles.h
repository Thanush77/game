#ifndef JSNOW_PREPARED_FILES_H
#define JSNOW_PREPARED_FILES_H
#include <stdint.h>
#include <stddef.h>

/* Serialized, process-owned logical filesystem. No host filenames, OS symlinks
 * or persistent asset cache. Catalog paths/IDs/sizes are copied before seal.
 * First scope: ASCII DOS C: paths under MAX_PATH; Unicode, devices and UNC stop.
 * Caller/provider must outlive synchronous operations; cancel may be called
 * reentrantly by a provider, other operations/destruction must not be. */
typedef struct JNPreparedFiles JNPreparedFiles;
typedef struct {
    void *context;
    /* Exactly bytes requested, never a successful short read. The provider
     * owns account/chunk/checksum validation. No network is implied here. */
    int (*read)(void *,uint32_t file,uint64_t offset,void *output,size_t bytes);
} JNPreparedFileProvider;
enum { JN_FILES_OK=0, JN_FILES_UNSUPPORTED=-1, JN_FILES_UNAVAILABLE=-2,
       JN_FILES_CANCELLED=-3, JN_FILES_FILE=1, JN_FILES_DIRECTORY=2, JN_FILES_LINK=3 };
enum { JN_FILES_PATH_BYTES=260, JN_FILES_MAX_NODES=2048, JN_FILES_MAX_READ=8*1024*1024 };
typedef struct { unsigned kind,writable,directory_link;uint32_t file;uint64_t bytes; } JNPreparedFileInfo;
/* Privilege/developer flags describe only this isolated guest volume. They
 * grant no physical OS rights. Root C:\ is initially a writable empty directory. */
JNPreparedFiles *jn_prepared_files_create(const JNPreparedFileProvider *,int link_privilege,int developer_mode);
void jn_prepared_files_destroy(JNPreparedFiles *);
int jn_prepared_files_directory(JNPreparedFiles *,const char *absolute,int writable);
int jn_prepared_files_file(JNPreparedFiles *,const char *absolute,uint32_t file,uint64_t bytes);
int jn_prepared_files_seal(JNPreparedFiles *);
int jn_prepared_files_sealed(const JNPreparedFiles *);
/* Nonnegative errors are real modeled Windows errors; negative means an
 * unsupported mode, unavailable provider or cancellation, never Win32 success. */
int jn_prepared_files_link(JNPreparedFiles *,const char *name,const char *target,uint32_t flags);
int jn_prepared_files_info(const JNPreparedFiles *,const char *path,int follow,JNPreparedFileInfo *);
int jn_prepared_files_target(const JNPreparedFiles *,const char *path,char output[JN_FILES_PATH_BYTES]);
int jn_prepared_files_remove_link(JNPreparedFiles *,const char *path,int directory);
int jn_prepared_files_read(JNPreparedFiles *,const char *path,uint64_t offset,void *,size_t bytes,size_t *read);
void jn_prepared_files_cancel(JNPreparedFiles *);
size_t jn_prepared_files_count(const JNPreparedFiles *);
#endif
