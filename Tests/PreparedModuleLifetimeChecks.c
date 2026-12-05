#define _DARWIN_C_SOURCE 1
/* The actual implementation is included to allow narrowly scoped allocator/
 * reference-ceiling fault injection in this owned test, never in a game. */
#include "../jsnow/Windows/PreparedModuleLifetime.c"
#include <pthread.h>
#include <stdio.h>
#include <sys/mman.h>

static atomic_uint checks;
#define CHECK(x) do { atomic_fetch_add(&checks,1);if(!(x)) { fprintf(stderr,"lifetime line %d: %s\n",__LINE__,#x);abort(); } } while(0)
#define OK(x) CHECK((x)==JN_LIFETIME_OK)
#define REJECT(owner,expr,status) do { \
    JNModuleLifetimeSnapshot before={0},after={0}; \
    OK(jn_module_lifetime_inspect(owner,&before));CHECK((expr)==(status)); \
    OK(jn_module_lifetime_inspect(owner,&after));CHECK(!memcmp(&before,&after,sizeof(before))); \
} while(0)
static JNModuleLifetimeEntry view(JNModuleLifetime *owner,JNModuleKey key) {
    JNModuleLifetimeSnapshot snapshot={0};OK(jn_module_lifetime_inspect(owner,&snapshot));
    for(unsigned i=0;i<JN_LIFETIME_MODULE_LIMIT;i++)if(snapshot.modules[i].key.generation==key.generation)return snapshot.modules[i];
    CHECK(0);return (JNModuleLifetimeEntry){0};
}
static void finish(JNModuleLifetime *owner,JNModuleUnload action) {
    CHECK(action.ticket);OK(jn_module_detach_completed(owner,action));OK(jn_module_unmap_completed(owner,action));
}
static void model_checks(void) {
    CHECK(!jn_module_lifetime_create(0));JNModuleLifetime *owner=jn_module_lifetime_create(1),*foreign=jn_module_lifetime_create(2);
    CHECK(owner && foreign);JNModuleKey key={0},other={0},output={123,456};
    OK(jn_module_register_attached(owner,0x180000000,8192,1,&key));
    OK(jn_module_register_attached(foreign,0x180000000,8192,1,&other));CHECK(key.generation!=other.generation);
    OK(jn_module_borrow(owner,key.base,&output));CHECK(output.generation==key.generation && view(owner,key).references==1);
    OK(jn_module_borrow(owner,key.base,&output));CHECK(view(owner,key).references==1); // no artificial AddRef
    OK(jn_module_acquire(owner,key));CHECK(view(owner,key).references==2);
    JNModuleUnload action={0};OK(jn_module_release(owner,key,&action));CHECK(!action.ticket && view(owner,key).references==1);
    REJECT(owner,jn_module_acquire(owner,other),JN_LIFETIME_NOT_FOUND);
    REJECT(owner,jn_module_register_attached(owner,key.base+4096,8192,1,&output),JN_LIFETIME_INPUT);
    const uint64_t bad[][2]={{0,4096},{1,4096},{4096,0},{4096,1},{UINT64_C(0x800000000000),4096},
                             {UINT64_C(0x7ffffffff000),8192},{UINT64_MAX-4095,8192}};
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++)REJECT(owner,jn_module_register_attached(owner,bad[i][0],bad[i][1],1,&output),JN_LIFETIME_INPUT);
    REJECT(owner,jn_module_register_attached(owner,0x200000,4096,0,&output),JN_LIFETIME_INPUT);
    uint64_t token=0,foreign_token=0;OK(jn_module_callback_begin(owner,11,&token));OK(jn_module_callback_begin(foreign,22,&foreign_token));CHECK(token!=foreign_token);
    REJECT(owner,jn_module_callback_begin(owner,11,&foreign_token),JN_LIFETIME_UNSUPPORTED);
    REJECT(owner,jn_module_callback_defer_release(owner,token,12,key),JN_LIFETIME_WRONG_WORKER);
    REJECT(owner,jn_module_callback_defer_release(owner,foreign_token,22,key),JN_LIFETIME_NOT_FOUND);
    REJECT(owner,jn_module_callback_defer_release(owner,token,11,other),JN_LIFETIME_NOT_FOUND);
    OK(jn_module_callback_defer_release(owner,token,11,key));
    CHECK(view(owner,key).references==1 && view(owner,key).deferred==1);
    REJECT(owner,jn_module_callback_defer_release(owner,token,11,key),JN_LIFETIME_UNSUPPORTED);
    JNModuleUnload unchanged={91,92,93};action=unchanged;
    REJECT(owner,jn_module_release(owner,key,&action),JN_LIFETIME_NO_REFERENCE);CHECK(!memcmp(&unchanged,&action,sizeof(action)));
    REJECT(owner,jn_module_callback_complete(owner,token,12,&action),JN_LIFETIME_WRONG_WORKER);CHECK(!memcmp(&unchanged,&action,sizeof(action)));
    REJECT(owner,jn_module_lifetime_destroy(owner),JN_LIFETIME_PENDING);
    OK(jn_module_callback_complete(owner,token,11,&action));CHECK(action.ticket && view(owner,key).phase==JN_MODULE_DETACH);
    CHECK(view(owner,key).references==0 && view(owner,key).deferred==0);
    REJECT(owner,jn_module_callback_complete(owner,token,11,&unchanged),JN_LIFETIME_NOT_FOUND);
    REJECT(owner,jn_module_unmap_completed(owner,action),JN_LIFETIME_PENDING);
    REJECT(owner,jn_module_acquire(owner,key),JN_LIFETIME_PENDING);
    REJECT(owner,jn_module_borrow(owner,key.base,&output),JN_LIFETIME_PENDING);
    JNModuleUnload wrong=action;wrong.ticket++;REJECT(owner,jn_module_detach_completed(owner,wrong),JN_LIFETIME_PENDING);
    wrong=action;wrong.generation++;REJECT(owner,jn_module_detach_completed(owner,wrong),JN_LIFETIME_NOT_FOUND);
    REJECT(foreign,jn_module_detach_completed(foreign,action),JN_LIFETIME_NOT_FOUND);
    OK(jn_module_detach_completed(owner,action));CHECK(view(owner,key).phase==JN_MODULE_UNMAP);
    REJECT(owner,jn_module_detach_completed(owner,action),JN_LIFETIME_PENDING);
    REJECT(owner,jn_module_register_attached(owner,key.base,4096,1,&output),JN_LIFETIME_INPUT);
    OK(jn_module_unmap_completed(owner,action));
    REJECT(owner,jn_module_unmap_completed(owner,action),JN_LIFETIME_NOT_FOUND);
    REJECT(owner,jn_module_borrow(owner,key.base,&output),JN_LIFETIME_NOT_FOUND);
    JNModuleKey replacement;OK(jn_module_register_attached(owner,key.base,8192,1,&replacement));
    CHECK(replacement.generation!=key.generation);REJECT(owner,jn_module_acquire(owner,key),JN_LIFETIME_NOT_FOUND);
    uint64_t next=0;OK(jn_module_callback_begin(owner,11,&next));CHECK(next!=token);
    REJECT(owner,jn_module_callback_defer_release(owner,token,11,replacement),JN_LIFETIME_NOT_FOUND);
    /* A callback with nothing deferred retires normally. A deferred release
     * drops one of two refs and leaves the mapping attached until a later free. */
    OK(jn_module_callback_complete(owner,next,11,&action));CHECK(!action.ticket);
    OK(jn_module_acquire(owner,replacement));OK(jn_module_callback_begin(owner,11,&next));
    OK(jn_module_callback_defer_release(owner,next,11,replacement));
    OK(jn_module_callback_complete(owner,next,11,&action));CHECK(!action.ticket && view(owner,replacement).references==1);
    OK(jn_module_release(owner,replacement,&action));finish(owner,action);OK(jn_module_lifetime_destroy(owner));
    OK(jn_module_callback_complete(foreign,foreign_token,22,&action));CHECK(!action.ticket);
    OK(jn_module_release(foreign,other,&action));finish(foreign,action);OK(jn_module_lifetime_destroy(foreign));
}
static void capacity_checks(void) {
    JNModuleLifetime *owner=jn_module_lifetime_create(3);CHECK(owner);
    JNModuleKey keys[JN_LIFETIME_MODULE_LIMIT],extra={7,8};uint64_t tokens[JN_LIFETIME_CALLBACK_LIMIT],sentinel=99;
    for(unsigned i=0;i<JN_LIFETIME_MODULE_LIMIT;i++)OK(jn_module_register_attached(owner,0x200000+(uint64_t)i*4096,4096,1,keys+i));
    REJECT(owner,jn_module_register_attached(owner,0x300000,4096,1,&extra),JN_LIFETIME_CAPACITY);CHECK(extra.base==7 && extra.generation==8);
    for(unsigned i=0;i<JN_LIFETIME_CALLBACK_LIMIT;i++)OK(jn_module_callback_begin(owner,100+i,tokens+i));
    REJECT(owner,jn_module_callback_begin(owner,200,&sentinel),JN_LIFETIME_CAPACITY);CHECK(sentinel==99);
    for(unsigned i=0;i<JN_LIFETIME_CALLBACK_LIMIT;i++) { JNModuleUnload action;OK(jn_module_callback_complete(owner,tokens[i],100+i,&action));CHECK(!action.ticket); }
    for(unsigned i=0;i<JN_LIFETIME_MODULE_LIMIT;i++) { JNModuleUnload action;OK(jn_module_release(owner,keys[i],&action));finish(owner,action); }
    OK(jn_module_lifetime_destroy(owner));
}
typedef struct {
    pthread_mutex_t lock;pthread_cond_t changed;
    JNModuleLifetime *owner;JNModuleKey key;JNModuleUnload action;
    uint64_t *mapping,token;unsigned entered,proceed,returned,detaches,unmaps;
} RealMapping;
/* The dispatcher holds the lock across entry/return. This distinct function
 * is the owned callback body; completion is performed only after it returns. */
static void owned_callback_body(RealMapping *demo) {
    OK(jn_module_callback_begin(demo->owner,777,&demo->token));
    OK(jn_module_callback_defer_release(demo->owner,demo->token,777,demo->key));
    CHECK(demo->mapping[0]==7);demo->entered=1;pthread_cond_broadcast(&demo->changed);
    while(!demo->proceed)pthread_cond_wait(&demo->changed,&demo->lock);
    demo->mapping[0]=9;
    CHECK(!demo->returned && !demo->action.ticket && !demo->detaches && !demo->unmaps);
    CHECK(view(demo->owner,demo->key).phase==JN_MODULE_ATTACHED);
}
static void *host_callback(void *opaque) {
    RealMapping *demo=opaque;pthread_mutex_lock(&demo->lock);
    owned_callback_body(demo);
    /* The owned body has actually returned to its host dispatcher. This is
     * still not translated Windows worker execution or guest finalization. */
    demo->returned=1;
    OK(jn_module_callback_complete(demo->owner,demo->token,777,&demo->action));
    pthread_cond_broadcast(&demo->changed);pthread_mutex_unlock(&demo->lock);return NULL;
}
static void real_mapping_check(void) {
    RealMapping demo={0};CHECK(!pthread_mutex_init(&demo.lock,NULL));CHECK(!pthread_cond_init(&demo.changed,NULL));
    demo.owner=jn_module_lifetime_create(4);CHECK(demo.owner);
    demo.mapping=mmap(NULL,4096,PROT_READ|PROT_WRITE,MAP_ANON|MAP_PRIVATE,-1,0);CHECK(demo.mapping!=MAP_FAILED);demo.mapping[0]=7;
    OK(jn_module_register_attached(demo.owner,0x190000000,4096,2,&demo.key));
    pthread_t worker;CHECK(!pthread_create(&worker,NULL,host_callback,&demo));
    pthread_mutex_lock(&demo.lock);while(!demo.entered)pthread_cond_wait(&demo.changed,&demo.lock);
    CHECK(demo.mapping[0]==7 && !demo.returned && !demo.detaches && !demo.unmaps);
    JNModuleUnload no_action={0};OK(jn_module_release(demo.owner,demo.key,&no_action));CHECK(!no_action.ticket);
    REJECT(demo.owner,jn_module_release(demo.owner,demo.key,&no_action),JN_LIFETIME_NO_REFERENCE);
    CHECK(demo.mapping[0]==7 && view(demo.owner,demo.key).deferred==1);
    demo.proceed=1;pthread_cond_broadcast(&demo.changed);
    while(!demo.returned)pthread_cond_wait(&demo.changed,&demo.lock);
    CHECK(demo.mapping[0]==9 && demo.action.ticket && view(demo.owner,demo.key).phase==JN_MODULE_DETACH);
    REJECT(demo.owner,jn_module_unmap_completed(demo.owner,demo.action),JN_LIFETIME_PENDING);
    /* The controlled native fixture owns the mapping and its detach action.
     * This demonstrates ordering of actual host memory teardown, NOT DllMain
     * execution or PE loading. Acknowledgments alone never unmap memory. */
    CHECK(demo.returned);demo.mapping[1]=42;demo.detaches++;
    OK(jn_module_detach_completed(demo.owner,demo.action));
    CHECK(demo.mapping[0]==9 && demo.mapping[1]==42 && demo.detaches==1);
    CHECK(!munmap(demo.mapping,4096));demo.mapping=NULL;demo.unmaps++;
    OK(jn_module_unmap_completed(demo.owner,demo.action));
    REJECT(demo.owner,jn_module_unmap_completed(demo.owner,demo.action),JN_LIFETIME_NOT_FOUND);
    CHECK(demo.detaches==1 && demo.unmaps==1);
    pthread_mutex_unlock(&demo.lock);CHECK(!pthread_join(worker,NULL));
    OK(jn_module_lifetime_destroy(demo.owner));CHECK(!pthread_cond_destroy(&demo.changed));CHECK(!pthread_mutex_destroy(&demo.lock));
}
#define STRESS_CYCLES 256U
typedef struct { unsigned index;uint64_t identities[STRESS_CYCLES*3]; } IdentityThread;
static void *identity_worker(void *opaque) {
    IdentityThread *worker=opaque;JNModuleLifetime *owner=jn_module_lifetime_create(10+worker->index);CHECK(owner);
    for(unsigned i=0;i<STRESS_CYCLES;i++) {
        JNModuleKey key;uint64_t token;JNModuleUnload action;
        OK(jn_module_register_attached(owner,0x200000,4096,1,&key));OK(jn_module_callback_begin(owner,33,&token));
        OK(jn_module_callback_defer_release(owner,token,33,key));OK(jn_module_callback_complete(owner,token,33,&action));
        worker->identities[3*i]=key.generation;worker->identities[3*i+1]=token;worker->identities[3*i+2]=action.ticket;
        finish(owner,action);
    }
    OK(jn_module_lifetime_destroy(owner));return NULL;
}
static int compare_id(const void *a,const void *b) { uint64_t x=*(const uint64_t *)a,y=*(const uint64_t *)b;return (x>y)-(x<y); }
static void identity_checks(void) {
    IdentityThread workers[4]={0};pthread_t threads[4];uint64_t all[4*STRESS_CYCLES*3];
    for(unsigned i=0;i<4;i++) { workers[i].index=i;CHECK(!pthread_create(threads+i,NULL,identity_worker,workers+i)); }
    for(unsigned i=0;i<4;i++) { CHECK(!pthread_join(threads[i],NULL));memcpy(all+i*STRESS_CYCLES*3,workers[i].identities,sizeof(workers[i].identities)); }
    qsort(all,sizeof(all)/sizeof(all[0]),sizeof(all[0]),compare_id);
    CHECK(all[0]);for(unsigned i=1;i<sizeof(all)/sizeof(all[0]);i++)CHECK(all[i]!=all[i-1]);
}
static void fault_checks(void) {
    JNModuleLifetime *owner=jn_module_lifetime_create(20);CHECK(owner);JNModuleKey key,plain,overflow;uint64_t token;
    OK(jn_module_register_attached(owner,0x200000,4096,1,&key));OK(jn_module_register_attached(owner,0x300000,4096,1,&plain));
    OK(jn_module_register_attached(owner,0x400000,4096,UINT32_MAX,&overflow));
    REJECT(owner,jn_module_acquire(owner,overflow),JN_LIFETIME_EXHAUSTED);
    OK(jn_module_callback_begin(owner,55,&token));OK(jn_module_callback_defer_release(owner,token,55,key));
    /* Private final test: saturate the ACTUAL production allocator. Do not
     * rewind it. Existing obligations must survive exhaustion unchanged. */
    atomic_store(&next_lifetime_identity,UINT32_MAX);
    uint64_t last=0;OK(jn_module_callback_begin(owner,56,&last));CHECK(last==UINT32_MAX);
    uint64_t unchanged=88;REJECT(owner,jn_module_callback_begin(owner,57,&unchanged),JN_LIFETIME_EXHAUSTED);CHECK(unchanged==88);
    JNModuleKey output={77,88};REJECT(owner,jn_module_register_attached(owner,0x500000,4096,1,&output),JN_LIFETIME_EXHAUSTED);
    CHECK(output.base==77 && output.generation==88);
    JNModuleUnload action={99,100,101};REJECT(owner,jn_module_release(owner,plain,&action),JN_LIFETIME_EXHAUSTED);
    CHECK(action.base==99 && action.generation==100 && action.ticket==101);
    REJECT(owner,jn_module_callback_complete(owner,token,55,&action),JN_LIFETIME_EXHAUSTED);
    CHECK(view(owner,key).references==1 && view(owner,key).deferred==1);
    CHECK(atomic_load(&next_lifetime_identity)==(uint64_t)UINT32_MAX+1);
    REJECT(owner,jn_module_lifetime_destroy(owner),JN_LIFETIME_PENDING);
    /* Only disposable logical test records remain. Free the owned fault
     * fixture to satisfy ASan; production refuses this incomplete teardown. */
    free(owner);
}
int main(void) {
    model_checks();capacity_checks();real_mapping_check();identity_checks();fault_checks();
    printf("{\"checks\":%u,\"borrowDoesNotAcquire\":true,\"oneReferenceTransferred\":true,\"ordinaryReleaseCannotStealDeferredReference\":true,\"callbackCompletionExactlyOnce\":true,\"detachBeforeUnmap\":true,\"staleForeignAndWrongWorkerRejected\":true,\"rejectionStateAndOutputsPreserved\":true,\"mappingGenerationNotReused\":true,\"moduleCapacity\":32,\"callbackCapacity\":64,\"hostMappingCallbacks\":1,\"hostMappingUnmaps\":1,\"hostCallbackBodyReturnedBeforeCompletion\":true,\"allocatorThreads\":4,\"allocatorIdentitiesChecked\":3072,\"privateCeilingFaultsPreserveObligations\":true,\"actualWindowsDllExecuted\":false,\"guestWorkerExecuted\":false,\"gameExecuted\":false}\n",atomic_load(&checks));
    return 0;
}
