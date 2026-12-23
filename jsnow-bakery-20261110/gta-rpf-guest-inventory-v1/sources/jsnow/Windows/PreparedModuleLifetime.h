#ifndef JSNOW_PREPARED_MODULE_LIFETIME_H
#define JSNOW_PREPARED_MODULE_LIFETIME_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

/* Internal loader/dispatcher bookkeeping, NOT a guest-facing Windows API.
 * Call only under the process executor's serialization. Worker IDs must come
 * from trusted runtime identity, never a mutable guest TEB or API argument.
 * No PE loading, guest callback execution, DllMain, unmap or synchronization is
 * performed here. The loader must perform and acknowledge those operations.
 * Do not report a Windows unload complete merely because a ticket was issued. */
#define JN_LIFETIME_MODULE_LIMIT 32U
#define JN_LIFETIME_CALLBACK_LIMIT 64U
enum {
    JN_LIFETIME_OK=0, JN_LIFETIME_INPUT=1, JN_LIFETIME_NOT_FOUND=2,
    JN_LIFETIME_CAPACITY=3, JN_LIFETIME_WRONG_WORKER=4,
    JN_LIFETIME_PENDING=5, JN_LIFETIME_NO_REFERENCE=6,
    JN_LIFETIME_UNSUPPORTED=7, JN_LIFETIME_EXHAUSTED=8
};
enum { JN_MODULE_EMPTY=0, JN_MODULE_ATTACHED=1, JN_MODULE_DETACH=2, JN_MODULE_UNMAP=3 };
typedef struct JNModuleLifetime JNModuleLifetime;
typedef struct { uint64_t base,generation; } JNModuleKey;
typedef struct { uint64_t base,generation,ticket; } JNModuleUnload;
typedef struct {
    JNModuleKey key;
    uint64_t bytes,ticket;
    uint32_t references,deferred,phase;
} JNModuleLifetimeEntry;
typedef struct {
    uint64_t token;
    uint32_t worker;
    JNModuleKey release;
} JNModuleCallbackEntry;
typedef struct {
    uint32_t process;
    JNModuleLifetimeEntry modules[JN_LIFETIME_MODULE_LIMIT];
    JNModuleCallbackEntry callbacks[JN_LIFETIME_CALLBACK_LIMIT];
} JNModuleLifetimeSnapshot;

JNModuleLifetime *jn_module_lifetime_create(uint32_t process);
/* Refuses to discard attached mappings, pending unloads or live callbacks. */
int jn_module_lifetime_destroy(JNModuleLifetime *);
/* Trusted loader only, AFTER validated mapping and successful attachment.
 * Page-aligned private module ranges and ordinary acquired references only.
 * Pinned modules, data-only mappings and dependency cycles are not modeled. */
int jn_module_register_attached(JNModuleLifetime *,uint64_t base,uint64_t bytes,uint32_t references,JNModuleKey *);
int jn_module_borrow(JNModuleLifetime *,uint64_t base,JNModuleKey *);
int jn_module_acquire(JNModuleLifetime *,JNModuleKey);
/* An empty action means refs remain. A ticket requires actual DLL detach,
 * then actual unmap before the respective acknowledgments below. */
int jn_module_release(JNModuleLifetime *,JNModuleKey,JNModuleUnload *);
/* Trusted dispatcher only, AFTER entry to a real worker callback. These calls
 * do not create a worker, run guest code or invent a TP_CALLBACK_INSTANCE.
 * One active callback per worker; reentrant/nested dispatch remains unsupported. */
int jn_module_callback_begin(JNModuleLifetime *,uint32_t worker,uint64_t *token);
/* Transfers responsibility for ONE acquired reference, without incrementing
 * it. Ordinary release cannot consume that reserved reference. Repeated
 * requests are explicit unsupported, not guessed Windows repeat semantics. */
int jn_module_callback_defer_release(JNModuleLifetime *,uint64_t token,uint32_t worker,JNModuleKey);
/* Dispatcher calls only AFTER callback return/finalization is established.
 * A successful call retires the instance even if an unload ticket is issued. */
int jn_module_callback_complete(JNModuleLifetime *,uint64_t token,uint32_t worker,JNModuleUnload *);
int jn_module_detach_completed(JNModuleLifetime *,JNModuleUnload);
int jn_module_unmap_completed(JNModuleLifetime *,JNModuleUnload);
int jn_module_lifetime_inspect(const JNModuleLifetime *,JNModuleLifetimeSnapshot *);
#ifdef __cplusplus
}
#endif
#endif
