#include "PreparedModuleLifetime.h"
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>

struct JNModuleLifetime { JNModuleLifetimeSnapshot state; };
/* One bounded, nonreused namespace across processes, mappings, callback
 * instances and unload tickets. IDs are not host pointers or Windows layouts. */
static atomic_uint_fast64_t next_lifetime_identity=1;
static uint64_t identity(void) {
    uint_fast64_t value=atomic_load_explicit(&next_lifetime_identity,memory_order_relaxed);
    for(;;) {
        if(value>UINT32_MAX)return 0;
        if(atomic_compare_exchange_weak_explicit(&next_lifetime_identity,&value,value+1,
                memory_order_relaxed,memory_order_relaxed))return value;
    }
}
static JNModuleLifetimeEntry *module(JNModuleLifetime *owner,JNModuleKey key) {
    if(!key.base || !key.generation)return NULL;
    for(unsigned i=0;i<JN_LIFETIME_MODULE_LIMIT;i++) {
        JNModuleLifetimeEntry *entry=owner->state.modules+i;
        if(entry->phase && entry->key.base==key.base && entry->key.generation==key.generation)return entry;
    }
    return NULL;
}
static JNModuleCallbackEntry *callback(JNModuleLifetime *owner,uint64_t token) {
    if(token)for(unsigned i=0;i<JN_LIFETIME_CALLBACK_LIMIT;i++)
        if(owner->state.callbacks[i].token==token)return owner->state.callbacks+i;
    return NULL;
}
JNModuleLifetime *jn_module_lifetime_create(uint32_t process) {
    if(!process)return NULL;
    JNModuleLifetime *owner=calloc(1,sizeof(*owner));
    if(owner)owner->state.process=process;return owner;
}
int jn_module_lifetime_destroy(JNModuleLifetime *owner) {
    if(!owner)return JN_LIFETIME_INPUT;
    for(unsigned i=0;i<JN_LIFETIME_MODULE_LIMIT;i++)if(owner->state.modules[i].phase)return JN_LIFETIME_PENDING;
    for(unsigned i=0;i<JN_LIFETIME_CALLBACK_LIMIT;i++)if(owner->state.callbacks[i].token)return JN_LIFETIME_PENDING;
    free(owner);return JN_LIFETIME_OK;
}
int jn_module_register_attached(JNModuleLifetime *owner,uint64_t base,uint64_t bytes,uint32_t references,JNModuleKey *output) {
    const uint64_t ceiling=UINT64_C(0x800000000000);
    if(!owner || !output || !references || !base || (base&4095) || !bytes || (bytes&4095) ||
       base>=ceiling || bytes>ceiling-base)return JN_LIFETIME_INPUT;
    JNModuleLifetimeEntry *free_entry=NULL;
    for(unsigned i=0;i<JN_LIFETIME_MODULE_LIMIT;i++) {
        JNModuleLifetimeEntry *entry=owner->state.modules+i;
        if(!entry->phase) { if(!free_entry)free_entry=entry;continue; }
        if(base<entry->key.base+entry->bytes && entry->key.base<base+bytes)return JN_LIFETIME_INPUT;
    }
    if(!free_entry)return JN_LIFETIME_CAPACITY;
    uint64_t generation=identity();if(!generation)return JN_LIFETIME_EXHAUSTED;
    *free_entry=(JNModuleLifetimeEntry){.key={base,generation},.bytes=bytes,.references=references,.phase=JN_MODULE_ATTACHED};
    *output=free_entry->key;return JN_LIFETIME_OK;
}
int jn_module_borrow(JNModuleLifetime *owner,uint64_t base,JNModuleKey *output) {
    if(!owner || !output)return JN_LIFETIME_INPUT;
    for(unsigned i=0;i<JN_LIFETIME_MODULE_LIMIT;i++) {
        JNModuleLifetimeEntry *entry=owner->state.modules+i;
        if(entry->phase && entry->key.base==base) {
            if(entry->phase!=JN_MODULE_ATTACHED)return JN_LIFETIME_PENDING;
            *output=entry->key;return JN_LIFETIME_OK;
        }
    }
    return JN_LIFETIME_NOT_FOUND;
}
int jn_module_acquire(JNModuleLifetime *owner,JNModuleKey key) {
    if(!owner)return JN_LIFETIME_INPUT;
    JNModuleLifetimeEntry *entry=module(owner,key);if(!entry)return JN_LIFETIME_NOT_FOUND;
    if(entry->phase!=JN_MODULE_ATTACHED)return JN_LIFETIME_PENDING;
    if(entry->references==UINT32_MAX)return JN_LIFETIME_EXHAUSTED;
    entry->references++;return JN_LIFETIME_OK;
}
static int prepare_release(JNModuleLifetimeEntry *entry,JNModuleUnload *action) {
    /* Identity allocation precedes all state mutation so exhaustion leaves
     * the last live reference and callback obligation untouched. */
    if(entry->references==1) {
        uint64_t ticket=identity();if(!ticket)return JN_LIFETIME_EXHAUSTED;
        *action=(JNModuleUnload){entry->key.base,entry->key.generation,ticket};
    } else *action=(JNModuleUnload){0};
    return JN_LIFETIME_OK;
}
static void commit_release(JNModuleLifetimeEntry *entry,JNModuleUnload action) {
    entry->references--;
    if(action.ticket) { entry->ticket=action.ticket;entry->phase=JN_MODULE_DETACH; }
}
int jn_module_release(JNModuleLifetime *owner,JNModuleKey key,JNModuleUnload *output) {
    if(!owner || !output)return JN_LIFETIME_INPUT;
    JNModuleLifetimeEntry *entry=module(owner,key);if(!entry)return JN_LIFETIME_NOT_FOUND;
    if(entry->phase!=JN_MODULE_ATTACHED)return JN_LIFETIME_PENDING;
    if(entry->references<=entry->deferred)return JN_LIFETIME_NO_REFERENCE;
    JNModuleUnload action;int status=prepare_release(entry,&action);if(status)return status;
    commit_release(entry,action);*output=action;return JN_LIFETIME_OK;
}
int jn_module_callback_begin(JNModuleLifetime *owner,uint32_t worker,uint64_t *output) {
    if(!owner || !worker || !output)return JN_LIFETIME_INPUT;
    JNModuleCallbackEntry *free_entry=NULL;
    for(unsigned i=0;i<JN_LIFETIME_CALLBACK_LIMIT;i++) {
        JNModuleCallbackEntry *entry=owner->state.callbacks+i;
        if(entry->token && entry->worker==worker)return JN_LIFETIME_UNSUPPORTED;
        if(!entry->token && !free_entry)free_entry=entry;
    }
    if(!free_entry)return JN_LIFETIME_CAPACITY;
    uint64_t token=identity();if(!token)return JN_LIFETIME_EXHAUSTED;
    *free_entry=(JNModuleCallbackEntry){.token=token,.worker=worker};*output=token;return JN_LIFETIME_OK;
}
int jn_module_callback_defer_release(JNModuleLifetime *owner,uint64_t token,uint32_t worker,JNModuleKey key) {
    if(!owner)return JN_LIFETIME_INPUT;
    JNModuleCallbackEntry *instance=callback(owner,token);if(!instance)return JN_LIFETIME_NOT_FOUND;
    if(instance->worker!=worker)return JN_LIFETIME_WRONG_WORKER;
    if(instance->release.generation)return JN_LIFETIME_UNSUPPORTED;
    JNModuleLifetimeEntry *entry=module(owner,key);if(!entry)return JN_LIFETIME_NOT_FOUND;
    if(entry->phase!=JN_MODULE_ATTACHED)return JN_LIFETIME_PENDING;
    if(entry->references<=entry->deferred)return JN_LIFETIME_NO_REFERENCE;
    instance->release=key;entry->deferred++;return JN_LIFETIME_OK;
}
int jn_module_callback_complete(JNModuleLifetime *owner,uint64_t token,uint32_t worker,JNModuleUnload *output) {
    if(!owner || !output)return JN_LIFETIME_INPUT;
    JNModuleCallbackEntry *instance=callback(owner,token);if(!instance)return JN_LIFETIME_NOT_FOUND;
    if(instance->worker!=worker)return JN_LIFETIME_WRONG_WORKER;
    JNModuleUnload action={0};JNModuleLifetimeEntry *entry=NULL;
    if(instance->release.generation) {
        entry=module(owner,instance->release);
        if(!entry || entry->phase!=JN_MODULE_ATTACHED || !entry->deferred || entry->references<entry->deferred)
            return JN_LIFETIME_PENDING;
        int status=prepare_release(entry,&action);if(status)return status;
    }
    if(entry) { entry->deferred--;commit_release(entry,action); }
    memset(instance,0,sizeof(*instance));*output=action;return JN_LIFETIME_OK;
}
static int acknowledge(JNModuleLifetime *owner,JNModuleUnload action,unsigned expected) {
    if(!owner || !action.ticket)return JN_LIFETIME_INPUT;
    JNModuleLifetimeEntry *entry=module(owner,(JNModuleKey){action.base,action.generation});
    if(!entry)return JN_LIFETIME_NOT_FOUND;
    if(entry->phase!=expected || entry->ticket!=action.ticket)return JN_LIFETIME_PENDING;
    if(expected==JN_MODULE_DETACH)entry->phase=JN_MODULE_UNMAP;
    else memset(entry,0,sizeof(*entry));
    return JN_LIFETIME_OK;
}
int jn_module_detach_completed(JNModuleLifetime *owner,JNModuleUnload action) { return acknowledge(owner,action,JN_MODULE_DETACH); }
int jn_module_unmap_completed(JNModuleLifetime *owner,JNModuleUnload action) { return acknowledge(owner,action,JN_MODULE_UNMAP); }
int jn_module_lifetime_inspect(const JNModuleLifetime *owner,JNModuleLifetimeSnapshot *output) {
    if(!owner || !output)return JN_LIFETIME_INPUT;
    *output=owner->state;return JN_LIFETIME_OK;
}
