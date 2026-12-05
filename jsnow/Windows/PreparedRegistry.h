#ifndef JSNOW_PREPARED_REGISTRY_H
#define JSNOW_PREPARED_REGISTRY_H
#include <stddef.h>
#include <stdint.h>

/* Serialized, process-owned, read-only virtual Windows registry snapshot.
 * Configuration is explicit; this never reads the Mac/iOS registry, invents
 * publisher/license data or claims to implement every Windows registry mode. */
typedef struct JNPreparedRegistry JNPreparedRegistry;
enum {
    JN_REGISTRY_OK=0, JN_REGISTRY_NOT_FOUND=2, JN_REGISTRY_ACCESS_DENIED=5,
    JN_REGISTRY_INVALID_HANDLE=6, JN_REGISTRY_INVALID_PARAMETER=87,
    JN_REGISTRY_MORE_DATA=234,
    JN_REGISTRY_UNSUPPORTED=-1, JN_REGISTRY_LIMIT=-2
};
enum {
    JN_REGISTRY_CLASSES_ROOT=0, JN_REGISTRY_CURRENT_USER=1,
    JN_REGISTRY_LOCAL_MACHINE=2, JN_REGISTRY_USERS=3,
    JN_REGISTRY_CURRENT_CONFIG=5
};
#define JN_REGISTRY_KEY_READ UINT32_C(0x20019)
#define JN_REGISTRY_MAX_PATH 512U
#define JN_REGISTRY_MAX_VALUE_NAME 128U

JNPreparedRegistry *jn_prepared_registry_create(void);
void jn_prepared_registry_destroy(JNPreparedRegistry *);
/* Configure parents before children. Names use the admitted ASCII subset of
 * Windows' case-insensitive namespace; backslash separates components.
 * No leading/trailing/repeated separators, links, aliases or 32-bit view.
 * Failure is atomic; duplicate keys/values reject instead of replacing data.
 * allowed_access must be a subset of KEY_READ. Values retain exact W-form
 * bytes, including absent terminators. DWORD/QWORD sizes must be 4/8. */
int jn_prepared_registry_add_key(JNPreparedRegistry *,unsigned root,const char *path,uint32_t allowed_access);
int jn_prepared_registry_add_value(JNPreparedRegistry *,unsigned root,const char *path,
                                   const char *name,uint32_t type,const void *bytes,size_t count);
int jn_prepared_registry_seal(JNPreparedRegistry *);
/* Emit canonical sign-extended predefined HKEY constants. The Windows APIs
 * recognize these roots by their lower DWORD, including noncanonical aliases. */
uint64_t jn_prepared_registry_root(unsigned root);
/* Operate only after seal. Negative results are explicit unsupported/runtime
 * capacity stops, NOT successful LSTATUS values or simulated Windows errors.
 * Handles are opaque, never host pointers, and unique across instances.
 * options=0; native 64-bit or explicit KEY_WOW64_64KEY view only. The sealed
 * read-only security policy denies requested writes. Valid absent keys return
 * ERROR_FILE_NOT_FOUND and clear result, like RegOpenKeyExW. Negative
 * unsupported/capacity results leave output unchanged and require a guest stop. NULL/empty path refreshes
 * a predefined root, but duplicates a non-predefined key handle. */
int jn_prepared_registry_open(JNPreparedRegistry *,uint64_t parent,const char *path,
                              uint32_t options,uint32_t access,uint64_t *result);
/* Exact RegQueryValueExW data semantics for the configured snapshot. The
 * bridge must validate all guest pointers before calling this native API.
 * On MORE_DATA, type/required size are reported and data stays unchanged.
 * A NULL data pointer permits size/type queries; count may be NULL only when
 * data is NULL. Native output objects must not overlap. No ANSI conversion. */
int jn_prepared_registry_query_w(JNPreparedRegistry *,uint64_t handle,const char *name,
                                 uint32_t *type,void *data,uint32_t *count);
/* Closing typed handles invalidates them. Predefined-root closure is outside
 * this bounded subset; it is not reported as a fabricated success. */
int jn_prepared_registry_close(JNPreparedRegistry *,uint64_t handle);
#endif
