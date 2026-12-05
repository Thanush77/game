// SPDX-License-Identifier: GPL-2.0-or-later
// Cloud-backed game files against real sparse files on the host file system,
// with an in-memory fetcher standing in for the player's cloud storage.
#include "../RuntimeDeviceProbe/PCGamesCloudFiles.h"
#include <fcntl.h>
#include <pthread.h>
#include <stdbool.h>
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
static unsigned checks;
#define T(x) do { checks++;if(!(x)){fprintf(stderr,"cloud files line %d: %s\n",__LINE__,#x);abort();} }while(0)
#define MIB (1024ull*1024ull)
typedef struct { uint8_t *data[4];uint64_t size[4];unsigned calls,fail;uint64_t last_offset,last_length;uint32_t last_file; } Remote;
// Reading statistics while a fetch is in flight (the app's progress display
// does this) must not wait for the fetch: that froze "Play from Telegram".
static PCCloudFiles *stats_probe;static unsigned stats_reads;
static int fetch(void *context,uint32_t file,uint64_t offset,void *buffer,size_t length) {
    Remote *r=context;r->calls++;
    if(stats_probe) { PCCloudFilesStats s;pc_cloud_files_stats(stats_probe,&s);stats_reads++; }r->last_file=file;r->last_offset=offset;r->last_length=length;
    if(r->fail) { r->fail--;return -1; }
    T(file<4 && r->data[file] && offset<=r->size[file] && length<=r->size[file]-offset);
    memcpy(buffer,r->data[file]+offset,length);return 0;
}
static char root[512];
static void path(char *out,const char *name) { snprintf(out,600,"%s/%s",root,name); }
static void placeholder(const char *name,uint64_t size) {
    char p[600];path(p,name);int fd=open(p,O_RDWR|O_CREAT|O_TRUNC,0600);T(fd>=0);T(!ftruncate(fd,(off_t)size));close(fd);
}
static int open_read(const char *name) { char p[600];path(p,name);int fd=open(p,O_RDONLY);T(fd>=0);return fd; }
static int same(int fd,const Remote *r,uint32_t file,uint64_t offset,uint64_t length) {
    uint8_t *buffer=malloc(length);T(buffer);T(pread(fd,buffer,length,(off_t)offset)==(ssize_t)length);
    int equal=!memcmp(buffer,r->data[file]+offset,length);free(buffer);return equal;
}
static int zero(int fd,uint64_t offset,uint64_t length) {
    uint8_t *buffer=malloc(length);T(buffer);T(pread(fd,buffer,length,(off_t)offset)==(ssize_t)length);
    int all=1;for(uint64_t i=0;i<length;i++)if(buffer[i]) { all=0;break; }
    free(buffer);return all;
}
static uint64_t allocated(const char *name) { char p[600];path(p,name);struct stat st;T(!stat(p,&st));return (uint64_t)st.st_blocks*512; }

// ---- Download coordinator: a fetcher whose files can be held mid-download.
typedef struct {
    pthread_mutex_t lock;pthread_cond_t cond;
    bool hold[4];unsigned fail[4],active,peak,per_file[4],per_file_peak,calls[4];
    Remote *remote;
} Gate;
static int gated_fetch(void *context,uint32_t file,uint64_t offset,void *buffer,size_t length) {
    Gate *g=context;
    pthread_mutex_lock(&g->lock);
    g->active++;if(g->active>g->peak)g->peak=g->active;
    g->per_file[file]++;if(g->per_file[file]>g->per_file_peak)g->per_file_peak=g->per_file[file];
    g->calls[file]++;pthread_cond_broadcast(&g->cond);
    while(g->hold[file])pthread_cond_wait(&g->cond,&g->lock);
    int failed=0;if(g->fail[file]) { g->fail[file]--;failed=1; }
    pthread_mutex_unlock(&g->lock);
    // Not T(): `checks` belongs to the main thread.
    if(!failed) { if(offset+length>g->remote->size[file])abort();memcpy(buffer,g->remote->data[file]+offset,length); }
    pthread_mutex_lock(&g->lock);g->active--;g->per_file[file]--;pthread_cond_broadcast(&g->cond);pthread_mutex_unlock(&g->lock);
    return failed ? -1 : 0;
}
static void gate_set(Gate *g,uint32_t file,bool hold) { pthread_mutex_lock(&g->lock);g->hold[file]=hold;pthread_cond_broadcast(&g->cond);pthread_mutex_unlock(&g->lock); }
static void gate_wait_active(Gate *g,unsigned active) {
    pthread_mutex_lock(&g->lock);while(g->active<active)pthread_cond_wait(&g->cond,&g->lock);pthread_mutex_unlock(&g->lock);
}
static double milliseconds(void) { struct timespec s;clock_gettime(CLOCK_MONOTONIC,&s);return s.tv_sec*1e3+s.tv_nsec/1e6; }
typedef struct { PCCloudFiles *c;int fd;uint64_t offset,length;uint32_t status; } Reader;
static void *reader_main(void *context) { Reader *r=context;r->status=pc_cloud_files_prepare(r->c,r->fd,r->offset,r->length);return NULL; }
static PCCloudFiles *gated_cache(const char *state,Gate *g,PCCloudFetcher *fetcher) {
    *fetcher=(PCCloudFetcher){g,gated_fetch};
    PCCloudFiles *c=pc_cloud_files_create(state,64*MIB,fetcher);T(c);
    for(unsigned f=0;f<4;f++) { char name[16],p[600];snprintf(name,sizeof(name),"g%u.rpf",f);path(p,name);T(!pc_cloud_files_add(c,p,8*MIB,f)); }
    return c;
}
typedef struct { PCCloudFiles *cache;int fd;uint32_t file;Remote *remote;unsigned failed; } AtomicReader;
static void *atomic_reader_main(void *context) {
    AtomicReader *r=context;uint8_t bytes[64];
    for(unsigned i=0;i<64;i++) {
        uint64_t offset=((uint64_t)i*524287u)%(8*MIB-sizeof(bytes));size_t count=999;
        uint32_t status=pc_cloud_files_read(r->cache,r->fd,offset,bytes,sizeof(bytes),&count);
        if(status || count!=sizeof(bytes) || memcmp(bytes,r->remote->data[r->file]+offset,count)) { r->failed=1;break; }
    }
    return NULL;
}
static void atomic_read_tests(Remote *r) {
    char state[600];path(state,"state-atomic");T(!mkdir(state,0700));
    Gate gate={.remote=r};pthread_mutex_init(&gate.lock,NULL);pthread_cond_init(&gate.cond,NULL);
    PCCloudFetcher fetcher;PCCloudFiles *c=gated_cache(state,&gate,&fetcher);pc_cloud_files_set_limit(c,MIB);
    int fd=open_read("g0.rpf");uint8_t bytes[64];memset(bytes,0xa5,sizeof(bytes));size_t count=999;
    T(pc_cloud_files_read(c,-1,0,bytes,sizeof(bytes),&count)==0xc000000du && !count && bytes[0]==0xa5);
    T(pc_cloud_files_read(c,fd,UINT64_MAX,bytes,sizeof(bytes),&count)==0xc000000du && !count);
    T(!pc_cloud_files_read(c,fd,8*MIB-9,bytes,sizeof(bytes),&count) && count==9 && !memcmp(bytes,r->data[0]+8*MIB-9,9));
    T(!pc_cloud_files_read(c,fd,8*MIB,bytes,sizeof(bytes),&count) && !count);
    T(!pc_cloud_files_read(c,fd,0,NULL,0,&count) && !count);
    T(!pc_cloud_files_clear(c));gate.fail[0]=1;memset(bytes,0xa5,sizeof(bytes));
    T(pc_cloud_files_read(c,fd,0,bytes,sizeof(bytes),&count)==0xc0000185u && !count && bytes[0]==0xa5);
    close(fd);
    // A one-block cache and three simultaneous readers repeatedly evict each
    // other's ranges. Every copied read must still equal independent remote
    // bytes; prepare followed by an unprotected pread cannot guarantee this.
    AtomicReader readers[3];pthread_t threads[3];
    for(unsigned f=0;f<3;f++) {
        char name[16];snprintf(name,sizeof(name),"g%u.rpf",f);
        readers[f]=(AtomicReader){c,open_read(name),f,r,0};T(!pthread_create(&threads[f],NULL,atomic_reader_main,&readers[f]));
    }
    for(unsigned f=0;f<3;f++) { T(!pthread_join(threads[f],NULL));T(!readers[f].failed);close(readers[f].fd); }
    pc_cloud_files_destroy(c);pthread_cond_destroy(&gate.cond);pthread_mutex_destroy(&gate.lock);
}
static void coordinator_tests(Remote *r) {
    char state[600];path(state,"state2");T(!mkdir(state,0700));
    Gate g={.remote=r};pthread_mutex_init(&g.lock,NULL);pthread_cond_init(&g.cond,NULL);
    for(unsigned f=0;f<4;f++) { char name[16];snprintf(name,sizeof(name),"g%u.rpf",f);placeholder(name,8*MIB); }
    PCCloudFetcher fetcher;PCCloudFiles *c=gated_cache(state,&g,&fetcher);
    int fds[4];
    for(unsigned f=0;f<4;f++) { char name[16];snprintf(name,sizeof(name),"g%u.rpf",f);fds[f]=open_read(name); }
    struct timespec pause={0,20*1000*1000};
    // A cached read of another file, and of another block of the same file,
    // proceeds while a download is held.
    T(!pc_cloud_files_prepare(c,fds[0],0,1));T(!pc_cloud_files_prepare(c,fds[1],5*MIB,1));
    gate_set(&g,1,true);
    Reader held={c,fds[1],0,1,1};pthread_t thread;T(!pthread_create(&thread,NULL,reader_main,&held));
    gate_wait_active(&g,1);
    double began=milliseconds();
    T(!pc_cloud_files_prepare(c,fds[0],0,MIB));
    T(!pc_cloud_files_prepare(c,fds[1],5*MIB,MIB));
    double elapsed=milliseconds()-began;T(elapsed<50);
    PCCloudFilesStats s;pc_cloud_files_stats(c,&s);T(s.fetches==2); // the held one has not completed
    // A prefetch never waits: the held file is busy.
    T(pc_cloud_files_prefetch(c,1,6*MIB,MIB)==0);
    // A second reader of the same missing block waits for that one transfer.
    Reader twin={c,fds[1],0,1,1};pthread_t second;T(!pthread_create(&second,NULL,reader_main,&twin));
    nanosleep(&pause,NULL);
    gate_set(&g,1,false);T(!pthread_join(thread,NULL));T(!pthread_join(second,NULL));
    T(!held.status && !twin.status && g.calls[1]==2 && same(fds[1],r,1,0,MIB)); // block 5, then block 0 once
    // At most two transfers at once, never two for one file.
    g.peak=0;g.per_file_peak=0;
    for(unsigned f=1;f<4;f++)gate_set(&g,f,true);
    Reader three[3];pthread_t threads[3];
    for(unsigned f=1;f<4;f++) { three[f-1]=(Reader){c,fds[f],2*MIB,1,1};T(!pthread_create(&threads[f-1],NULL,reader_main,&three[f-1])); }
    gate_wait_active(&g,2);nanosleep(&pause,NULL);
    T(g.active==2 && g.peak==2);
    T(pc_cloud_files_prefetch(c,0,3*MIB,MIB)==0); // no free slot: returns at once
    for(unsigned f=1;f<4;f++)gate_set(&g,f,false);
    for(unsigned k=0;k<3;k++) { T(!pthread_join(threads[k],NULL));T(!three[k].status); }
    T(g.peak==2 && g.per_file_peak==1);
    for(unsigned f=1;f<4;f++)T(same(fds[f],r,f,2*MIB,MIB));
    // A failed transfer wakes the reader waiting for the same block, which
    // then fetches it itself.
    gate_set(&g,2,true);g.fail[2]=1;
    Reader failing={c,fds[2],7*MIB,1,0},waiting={c,fds[2],7*MIB,1,1};pthread_t a,b;
    T(!pthread_create(&a,NULL,reader_main,&failing));gate_wait_active(&g,1);
    T(!pthread_create(&b,NULL,reader_main,&waiting));nanosleep(&pause,NULL);
    gate_set(&g,2,false);T(!pthread_join(a,NULL));T(!pthread_join(b,NULL));
    T(failing.status==0xc0000185u && !waiting.status);
    T(same(fds[2],r,2,7*MIB,MIB));
    // An explicit prefetch fetches, and a later read of it counts as used.
    T(pc_cloud_files_prefetch(c,3,4*MIB,2*MIB)==1);
    pc_cloud_files_stats(c,&s);T(s.prefetched_bytes==2*MIB && s.prefetches==1);
    T(!pc_cloud_files_prepare(c,fds[3],4*MIB,2*MIB));
    pc_cloud_files_stats(c,&s);T(s.prefetch_used_bytes==2*MIB);
    pc_cloud_files_destroy(c);

    // Read profile: session 1 records an order across files; session 2 (empty
    // cache) downloads it ahead of the engine, so the same reads never wait.
    static const uint32_t order[][2]={{2,3},{0,6},{3,1},{0,7},{1,4},{2,0}};
    path(state,"state3");T(!mkdir(state,0700)); // the sessions above saved their own profile
    c=gated_cache(state,&g,&fetcher);
    T(!pc_cloud_files_clear(c));
    T(!pc_cloud_files_start_prefetcher(c,0,0));
    for(unsigned k=0;k<6;k++)T(!pc_cloud_files_prepare(c,fds[order[k][0]],order[k][1]*(uint64_t)MIB,1));
    pc_cloud_files_stats(c,&s);uint32_t recorded=s.profile_blocks;T(recorded==6);
    pc_cloud_files_destroy(c);
    c=gated_cache(state,&g,&fetcher);
    T(!pc_cloud_files_clear(c));
    T(!pc_cloud_files_start_prefetcher(c,64*MIB,0));
    pc_cloud_files_stats(c,&s);T(s.profile_blocks==recorded);
    for(unsigned spin=0;spin<500;spin++) {
        pc_cloud_files_stats(c,&s);if(s.prefetched_bytes>=recorded*(uint64_t)MIB)break;nanosleep(&pause,NULL);
    }
    T(s.prefetched_bytes==recorded*(uint64_t)MIB); // exactly the profile, nothing extra
    uint32_t before=s.misses;
    for(unsigned k=0;k<6;k++)T(!pc_cloud_files_prepare(c,fds[order[k][0]],order[k][1]*(uint64_t)MIB,1));
    pc_cloud_files_stats(c,&s);
    T(s.misses==before && s.wait_microseconds==0 && s.prefetch_used_bytes==6*MIB);
    for(unsigned k=0;k<6;k++)T(same(fds[order[k][0]],r,order[k][0],order[k][1]*(uint64_t)MIB,MIB));
    pc_cloud_files_destroy(c);
    // Pinned: with a 3 MiB limit the profile's first two blocks stay although
    // newer blocks exist; the unpinned profile blocks and the new ones go.
    c=gated_cache(state,&g,&fetcher);
    T(!pc_cloud_files_start_prefetcher(c,0,2*MIB)); // g2#3 and g0#6 pinned
    T(!pc_cloud_files_prepare(c,fds[1],0,2*MIB));    // newer than every profile block
    pc_cloud_files_set_limit(c,3*MIB);
    pc_cloud_files_stats(c,&s);T(s.cached_bytes<=3*MIB);
    T(same(fds[2],r,2,3*MIB,MIB) && same(fds[0],r,0,6*MIB,MIB));
    T(zero(fds[3],MIB,MIB) && zero(fds[0],7*MIB,MIB));
    pc_cloud_files_destroy(c);
    for(unsigned f=0;f<4;f++)close(fds[f]);
}
int main(void) {
    const char *tmp=getenv("TMPDIR");snprintf(root,sizeof(root),"%s/pcg-cloud-XXXXXX",tmp ? tmp : "/tmp");T(mkdtemp(root));
    char state[600];path(state,"state");T(!mkdir(state,0700));
    Remote r={0};
    uint64_t sizes[4]={10*MIB+MIB/2,8*MIB,8*MIB,8*MIB};
    for(unsigned f=0;f<4;f++) {
        r.size[f]=sizes[f];r.data[f]=malloc(sizes[f]);T(r.data[f]);
        uint32_t x=0x9e3779b9u*(f+1);for(uint64_t i=0;i<sizes[f];i++) { x^=x<<13;x^=x>>17;x^=x<<5;r.data[f][i]=(uint8_t)(x|1); }
    }
    PCCloudFetcher fetcher={&r,fetch};
    T(!pc_cloud_files_create("/nonexistent-pcg",MIB,&fetcher));
    PCCloudFiles *c=pc_cloud_files_create(state,64*MIB,&fetcher);T(c);
    placeholder("a.rpf",sizes[0]);placeholder("other.bin",4096);
    char p[600];path(p,"a.rpf");
    T(pc_cloud_files_add(c,p,sizes[0]+1,0));        // size must match the placeholder
    T(!pc_cloud_files_add(c,p,sizes[0],0));
    T(pc_cloud_files_add(c,p,sizes[0],5));          // same placeholder twice
    int a=open_read("a.rpf"),other=open_read("other.bin");
    T(allocated("a.rpf")<MIB);                      // sparse: nothing stored yet

    // Unregistered files and empty reads are untouched.
    T(!pc_cloud_files_prepare(c,other,0,4096) && !r.calls);
    T(!pc_cloud_files_prepare(c,a,0,0) && !r.calls);
    // First touch (a header read): only the block that is read.
    stats_probe=c;
    T(!pc_cloud_files_prepare(c,a,100,10));
    T(stats_reads==1);stats_probe=NULL;
    T(r.calls==1 && r.last_file==0 && r.last_offset==0 && r.last_length==MIB);
    T(same(a,&r,0,0,MIB));
    PCCloudFilesStats s;pc_cloud_files_stats(c,&s);T(s.cached_bytes==MIB && s.fetches==1 && s.misses==1 && s.files==1);
    // Cached range: no fetch.
    T(!pc_cloud_files_prepare(c,a,MIB/2,MIB/4) && r.calls==1);
    // Sequential reads double the read-ahead: blocks 1-2, then 3-6, then 7-10
    // (block 10 is the partial final block).
    T(!pc_cloud_files_prepare(c,a,MIB,10) && r.calls==2 && r.last_offset==MIB && r.last_length==2*MIB);
    T(!pc_cloud_files_prepare(c,a,3*MIB,10) && r.calls==3 && r.last_offset==3*MIB && r.last_length==4*MIB);
    T(!pc_cloud_files_prepare(c,a,7*MIB,10) && r.calls==4 && r.last_offset==7*MIB && r.last_length==3*MIB+MIB/2);
    T(same(a,&r,0,0,sizes[0]));
    // Past the end, and a length that would overflow.
    T(!pc_cloud_files_prepare(c,a,sizes[0],10) && r.calls==4);
    T(!pc_cloud_files_prepare(c,a,MIB,UINT64_MAX) && r.calls==4);
    pc_cloud_files_stats(c,&s);T(s.cached_bytes==sizes[0] && s.fetched_bytes==sizes[0]);
    pc_cloud_files_destroy(c);

    // Restored from the block map: nothing is fetched again.
    c=pc_cloud_files_create(state,64*MIB,&fetcher);T(c);T(!pc_cloud_files_add(c,p,sizes[0],0));
    pc_cloud_files_stats(c,&s);T(s.cached_bytes==sizes[0]);
    T(!pc_cloud_files_prepare(c,a,0,sizes[0]) && r.calls==4);
    // Clearing releases storage and the map; the next read fetches again.
    T(!pc_cloud_files_clear(c));pc_cloud_files_stats(c,&s);T(!s.cached_bytes);
    T(zero(a,0,sizes[0]-4096));T(allocated("a.rpf")<=64*1024);
    // A random access fetches one block; a larger read fetches all its missing
    // blocks at once, whatever the read-ahead.
    T(!pc_cloud_files_prepare(c,a,5*MIB,1) && r.calls==5 && r.last_offset==5*MIB && r.last_length==MIB);
    T(same(a,&r,0,5*MIB,MIB));
    T(!pc_cloud_files_prepare(c,a,0,3*MIB) && r.calls==6 && r.last_offset==0 && r.last_length==3*MIB);
    T(same(a,&r,0,0,3*MIB) && zero(a,3*MIB,2*MIB));
    pc_cloud_files_destroy(c);

    // A damaged map is ignored (bytes are fetched again, never trusted).
    char map[600];snprintf(map,sizeof(map),"%s/0.map",state);
    {int fd=open(map,O_WRONLY|O_TRUNC);T(fd>=0);T(write(fd,"garbage!",8)==8);close(fd);}
    c=pc_cloud_files_create(state,64*MIB,&fetcher);T(c);T(!pc_cloud_files_add(c,p,sizes[0],0));
    pc_cloud_files_stats(c,&s);T(!s.cached_bytes);
    // A failed fetch fails the read and records nothing; a retry succeeds.
    r.fail=1;T(pc_cloud_files_prepare(c,a,0,1)==0xc0000185u);pc_cloud_files_stats(c,&s);T(!s.cached_bytes && s.fetch_failures==1);
    T(!pc_cloud_files_prepare(c,a,0,1) && same(a,&r,0,0,MIB));
    pc_cloud_files_destroy(c);

    // A new inode with the same remote ID/length is empty. Its old map must
    // never authorize zeros as cached cloud data.
    path(p,"a.rpf");T(!unlink(p));placeholder("a.rpf",sizes[0]);
    close(a);a=open_read("a.rpf");
    c=pc_cloud_files_create(state,64*MIB,&fetcher);T(c);
    T(!pc_cloud_files_add(c,p,sizes[0],0));pc_cloud_files_stats(c,&s);T(!s.cached_bytes);
    unsigned replaced_calls=r.calls;
    T(!pc_cloud_files_prepare(c,a,0,1) && r.calls==replaced_calls+1 && same(a,&r,0,0,MIB) && zero(a,MIB,MIB));
    pc_cloud_files_destroy(c);close(a);

    // Least recently used blocks go first, never those of the read in progress.
    for(unsigned f=1;f<4;f++) { char name[16];snprintf(name,sizeof(name),"%u.rpf",f);placeholder(name,8*MIB); }
    c=pc_cloud_files_create(state,16*MIB,&fetcher);T(c);
    int fds[4];
    for(unsigned f=1;f<4;f++) { char name[16];snprintf(name,sizeof(name),"%u.rpf",f);path(p,name);T(!pc_cloud_files_add(c,p,8*MIB,f));fds[f]=open_read(name); }
    T(!pc_cloud_files_prepare(c,fds[1],0,8*MIB));     // file 1: tick 1
    T(!pc_cloud_files_prepare(c,fds[2],0,8*MIB));     // file 2: tick 2
    T(!pc_cloud_files_prepare(c,fds[1],0,1));         // file 1 block 0: tick 3
    uint64_t before=allocated("1.rpf");
    T(!pc_cloud_files_prepare(c,fds[3],0,8*MIB));     // needs 8 MiB: file 1 blocks 1..7, then file 2 block 0
    pc_cloud_files_stats(c,&s);T(s.cached_bytes==16*MIB && s.evicted_bytes==8*MIB);
    T(same(fds[1],&r,1,0,MIB) && zero(fds[1],MIB,7*MIB));
    T(zero(fds[2],0,MIB) && same(fds[2],&r,2,MIB,7*MIB));
    T(same(fds[3],&r,3,0,8*MIB));
    T(allocated("1.rpf")+6*MIB<before);
    unsigned calls=r.calls;
    T(!pc_cloud_files_prepare(c,fds[1],0,MIB) && r.calls==calls);   // kept block
    T(!pc_cloud_files_prepare(c,fds[2],0,1) && r.calls==calls+1 && r.last_file==2 && r.last_length==MIB);
    // A single read larger than the limit still completes.
    pc_cloud_files_set_limit(c,4*MIB);pc_cloud_files_stats(c,&s);T(s.cached_bytes<=4*MIB);
    T(!pc_cloud_files_prepare(c,fds[3],0,8*MIB) && same(fds[3],&r,3,0,8*MIB));
    pc_cloud_files_destroy(c);
    for(unsigned f=1;f<4;f++)close(fds[f]);
    close(other);
    coordinator_tests(&r);
    atomic_read_tests(&r);
    char command[700];snprintf(command,sizeof(command),"rm -rf '%s'",root);T(!system(command));
    for(unsigned f=0;f<4;f++)free(r.data[f]);
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"sparse placeholders, block maps, LRU eviction with hole punching, download coordinator (no lock across fetches, merged requests, 2 transfers, 1 per file), read-profile prefetch and pinning; in-memory fetcher, not Telegram\"}\n",checks);
    return 0;
}
