// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeNativeObjectCache.h"
#include <pthread.h>
#include <stdlib.h>
#include <string.h>

#define KEY_BYTES 256u
#define DEPENDENCIES 3u
typedef struct {
    uint8_t key[KEY_BYTES];
    size_t bytes;
    uint64_t object, dependencies[DEPENDENCIES], tick;
    unsigned count;
} Entry;
struct PCJitFreeNativeObjectCache {
    pthread_mutex_t lock;
    PCJitFreeNativeObjectOwnership owner;
    PCJitFreeNativeObjectCacheStats stats;
    uint64_t tick;
    unsigned capacity;
    Entry entries[];
};
static uint64_t tick(PCJitFreeNativeObjectCache *c) {
    // Exhausting 64 bits is not realistic, but keep eviction order valid.
    if(c->tick==UINT64_MAX) {
        for(unsigned i=0;i<c->capacity;i++)c->entries[i].tick=c->entries[i].object ? 1 : 0;
        c->tick=1;
    }
    return ++c->tick;
}
static void clear(PCJitFreeNativeObjectCache *c,Entry *e) {
    if(!e->object)return;
    c->owner.release(c->owner.context,e->object);
    for(unsigned i=0;i<e->count;i++)c->owner.release(c->owner.context,e->dependencies[i]);
    c->stats.retained_objects-=1+e->count;c->stats.live_entries--;
    memset(e,0,sizeof(*e));
}
PCJitFreeNativeObjectCache *pc_jf_native_cache_create(unsigned capacity,PCJitFreeNativeObjectOwnership owner) {
    if(!capacity || capacity>256 || !owner.retain || !owner.release)return NULL;
    PCJitFreeNativeObjectCache *c=calloc(1,sizeof(*c)+capacity*sizeof(Entry));
    if(!c)return NULL;
    if(pthread_mutex_init(&c->lock,NULL)) { free(c);return NULL; }
    c->capacity=capacity;c->owner=owner;return c;
}
uint64_t pc_jf_native_cache_get(PCJitFreeNativeObjectCache *c,const void *key,size_t bytes) {
    if(!c || !key || !bytes || bytes>KEY_BYTES)return 0;
    pthread_mutex_lock(&c->lock);
    uint64_t object=0;
    for(unsigned i=0;i<c->capacity;i++) {
        Entry *e=&c->entries[i];
        if(e->object && e->bytes==bytes && !memcmp(e->key,key,bytes)) {
            c->owner.retain(c->owner.context,e->object);
            object=e->object;e->tick=tick(c);c->stats.hits++;break;
        }
    }
    if(!object)c->stats.misses++;
    pthread_mutex_unlock(&c->lock);return object;
}
int pc_jf_native_cache_put(PCJitFreeNativeObjectCache *c,const void *key,size_t bytes,
                         uint64_t object,const uint64_t *dependencies,unsigned count) {
    if(!c || !key || !bytes || bytes>KEY_BYTES || !object || count>DEPENDENCIES || (count && !dependencies))return 0;
    for(unsigned i=0;i<count;i++)if(!dependencies[i])return 0;
    pthread_mutex_lock(&c->lock);
    Entry *victim=NULL;
    for(unsigned i=0;i<c->capacity;i++) {
        Entry *e=&c->entries[i];
        if(e->object && e->bytes==bytes && !memcmp(e->key,key,bytes)) {
            // Keep the first immutable result; caller still owns its new one.
            e->tick=tick(c);pthread_mutex_unlock(&c->lock);return 1;
        }
        if(!victim || (!e->object && victim->object) || (e->object && victim->object && e->tick<victim->tick))victim=e;
    }
    // Retain before eviction even when result/dependency identity overlaps it.
    c->owner.retain(c->owner.context,object);
    for(unsigned i=0;i<count;i++)c->owner.retain(c->owner.context,dependencies[i]);
    if(victim->object) { clear(c,victim);c->stats.evictions++; }
    memcpy(victim->key,key,bytes);victim->bytes=bytes;victim->object=object;
    if(count)memcpy(victim->dependencies,dependencies,count*sizeof(uint64_t));
    victim->count=count;victim->tick=tick(c);
    c->stats.insertions++;c->stats.live_entries++;c->stats.retained_objects+=1+count;
    pthread_mutex_unlock(&c->lock);return 1;
}
void pc_jf_native_cache_stats(PCJitFreeNativeObjectCache *c,PCJitFreeNativeObjectCacheStats *out) {
    if(!out)return;
    if(!c) { memset(out,0,sizeof(*out));return; }
    pthread_mutex_lock(&c->lock);*out=c->stats;pthread_mutex_unlock(&c->lock);
}
void pc_jf_native_cache_destroy(PCJitFreeNativeObjectCache *c) {
    if(!c)return;
    // The provider must be quiescent before destruction.
    for(unsigned i=0;i<c->capacity;i++)clear(c,&c->entries[i]);
    pthread_mutex_destroy(&c->lock);free(c);
}
