// SPDX-License-Identifier: GPL-2.0-or-later
#include "PCGamesCloudFiles.h"
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define IO_DEVICE_ERROR 0xc0000185u
#define MAP_MAGIC 0x42474350u // "PCGB"
#define MAP_VERSION 2u
#define PROFILE_MAGIC 0x50474350u // "PCGP"
#define PROFILE_VERSION 1u
#define PROFILE_LIMIT (1u<<22)    // entries; bounds a damaged profile
#define MAX_FILES 4096u
// A prefetch transfer is short, so a read that arrives meanwhile waits little.
#define PREFETCH_BLOCKS 4u

// Ordering rules that keep a crash from exposing unfetched (zero) bytes:
// fetched data is written and synced BEFORE its blocks are marked present
// in the saved map, and an evicted block is marked absent in the saved map
// BEFORE its storage is released.
// A Telegram file ID/length alone cannot authenticate local placeholder bytes:
// a replaced sparse file of the same size must not inherit an old bitmap.
typedef struct { uint32_t magic,version,block_bytes,blocks;uint64_t size,device,inode; } MapHeader;
typedef struct { uint32_t magic,version,block_bytes,count; } ProfileHeader;
// In memory `file` is an index into files; on disk it is the remote file ID.
typedef struct { uint32_t file,block; } ProfileEntry;
typedef struct {
    int fd;
    dev_t device;ino_t inode;
    uint64_t size;
    uint32_t file,blocks;
    uint8_t *present;    // one bit per block
    uint8_t *in_flight;  // claimed by a running transfer
    uint8_t *prefetched; // fetched by the prefetcher and not read since
    uint32_t *used;      // last-use tick per block; 0 = not used in this run
    uint32_t *position;  // index in the read profile; UINT32_MAX = not in it
    char *map_path;
    // Adaptive read-ahead: 1 block after a random access, doubling up to the
    // window while reads continue where the previous fetch ended.
    uint32_t next_block,readahead;
    bool busy;           // one transfer per file at a time
} CloudFile;
struct PCCloudFiles {
    // Held only for bookkeeping, never across a fetch or a placeholder write.
    pthread_mutex_t lock;
    pthread_cond_t changed; // a transfer ended, the engine moved on, or stop
    PCCloudFetcher fetcher;
    char *state;
    CloudFile *files;
    uint32_t count,tick;
    uint8_t *buffers[PC_CLOUD_TRANSFERS];
    bool buffer_busy[PC_CLOUD_TRANSFERS];
    unsigned active,demand_waiting;
    uint64_t reserved_bytes; // in flight, counted against the limit
    bool clearing,stopping,prefetcher_running;
    pthread_t prefetcher;
    uint64_t ahead_blocks,pin_blocks;
    ProfileEntry *profile;
    uint32_t profile_count,profile_capacity,profile_saved;
    uint32_t cursor; // one past the highest profile position the engine read
    PCCloudFilesStats stats;
    // Readers (the app's progress display) never take `lock`.
    pthread_mutex_t stats_lock;
    PCCloudFilesStats published;
};
static void publish(PCCloudFiles *c) {
    pthread_mutex_lock(&c->stats_lock);c->published=c->stats;pthread_mutex_unlock(&c->stats_lock);
}
static uint64_t now_us(void) {
    struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);
    return (uint64_t)t.tv_sec*1000000u+(uint64_t)t.tv_nsec/1000u;
}

static int bit(const uint8_t *bits,uint32_t block) { return (bits[block>>3]>>(block&7))&1; }
static void set_bit(uint8_t *bits,uint32_t block,int on) {
    if(on)bits[block>>3]|=(uint8_t)(1u<<(block&7));
    else bits[block>>3]&=(uint8_t)~(1u<<(block&7));
}
static int present(const CloudFile *f,uint32_t block) { return bit(f->present,block); }
static uint64_t block_bytes(const CloudFile *f,uint32_t block) {
    uint64_t at=(uint64_t)block*PC_CLOUD_BLOCK_BYTES;
    return f->size-at<PC_CLOUD_BLOCK_BYTES ? f->size-at : PC_CLOUD_BLOCK_BYTES;
}
static size_t map_bytes(const CloudFile *f) { return ((size_t)f->blocks+7)/8; }
static uint64_t run_bytes(const CloudFile *f,uint32_t first,uint32_t n) {
    uint64_t bytes=0;for(uint32_t b=0;b<n;b++)bytes+=block_bytes(f,first+b);return bytes;
}

static int save_map(const CloudFile *f) {
    size_t length=strlen(f->map_path);
    char *temporary=malloc(length+5);if(!temporary)return -1;
    memcpy(temporary,f->map_path,length);memcpy(temporary+length,".new",5);
    MapHeader header={MAP_MAGIC,MAP_VERSION,PC_CLOUD_BLOCK_BYTES,f->blocks,f->size,
        (uint64_t)f->device,(uint64_t)f->inode};
    int fd=open(temporary,O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC,0600),ok=fd>=0;
    if(ok)ok=write(fd,&header,sizeof(header))==(ssize_t)sizeof(header) &&
        write(fd,f->present,map_bytes(f))==(ssize_t)map_bytes(f) && !fsync(fd);
    if(fd>=0 && close(fd))ok=0;
    if(ok)ok=!rename(temporary,f->map_path);
    if(!ok)unlink(temporary);
    free(temporary);return ok ? 0 : -1;
}
static void load_map(PCCloudFiles *c,CloudFile *f) {
    int fd=open(f->map_path,O_RDONLY|O_CLOEXEC);if(fd<0)return;
    MapHeader header;
    struct stat st;
    int ok=read(fd,&header,sizeof(header))==(ssize_t)sizeof(header) && header.magic==MAP_MAGIC &&
        header.version==MAP_VERSION && header.block_bytes==PC_CLOUD_BLOCK_BYTES &&
        header.blocks==f->blocks && header.size==f->size &&
        header.device==(uint64_t)f->device && header.inode==(uint64_t)f->inode &&
        !fstat(fd,&st) && (uint64_t)st.st_size==sizeof(header)+map_bytes(f) &&
        read(fd,f->present,map_bytes(f))==(ssize_t)map_bytes(f);
    close(fd);
    if(!ok) { memset(f->present,0,map_bytes(f));return; }
    if(f->blocks&7)f->present[map_bytes(f)-1]&=(uint8_t)((1u<<(f->blocks&7))-1);
    for(uint32_t i=0;i<f->blocks;i++)if(present(f,i))c->stats.cached_bytes+=block_bytes(f,i);
}
// Releases storage for one block run. The final partial filesystem block of
// a file is left allocated; it is at most 4 KiB.
static void punch(const CloudFile *f,uint64_t at,uint64_t bytes) {
    bytes&=~(uint64_t)4095;
    if(!bytes)return;
    struct fpunchhole hole={0,0,(off_t)at,(off_t)bytes};
    (void)fcntl(f->fd,F_PUNCHHOLE,&hole);
}

// ---- Read profile ----------------------------------------------------------
static char *profile_path(const PCCloudFiles *c,const char *suffix) {
    size_t length=strlen(c->state)+32;char *path=malloc(length);
    if(path)snprintf(path,length,"%s/read-profile%s",c->state,suffix);
    return path;
}
static int profile_append(PCCloudFiles *c,uint32_t index,uint32_t block) {
    CloudFile *f=&c->files[index];
    if(f->position[block]!=UINT32_MAX)return 0;
    if(c->profile_count==c->profile_capacity) {
        if(c->profile_capacity>=PROFILE_LIMIT)return -1;
        uint32_t capacity=c->profile_capacity ? c->profile_capacity*2 : 4096;
        ProfileEntry *grown=realloc(c->profile,(size_t)capacity*sizeof(*grown));if(!grown)return -1;
        c->profile=grown;c->profile_capacity=capacity;
    }
    f->position[block]=c->profile_count;
    c->profile[c->profile_count++]=(ProfileEntry){index,block};
    c->stats.profile_blocks=c->profile_count;
    return 0;
}
// Atomic replacement; entries are written with remote file IDs.
static int save_profile(PCCloudFiles *c) {
    if(c->profile_saved==c->profile_count)return 0;
    char *path=profile_path(c,""),*temporary=profile_path(c,".new");
    int ok=path && temporary;
    int fd=ok ? open(temporary,O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC,0600) : -1;ok=fd>=0;
    ProfileHeader header={PROFILE_MAGIC,PROFILE_VERSION,PC_CLOUD_BLOCK_BYTES,c->profile_count};
    if(ok)ok=write(fd,&header,sizeof(header))==(ssize_t)sizeof(header);
    ProfileEntry chunk[1024];
    for(uint32_t i=0;ok && i<c->profile_count;) {
        uint32_t n=0;
        while(n<1024 && i<c->profile_count) { chunk[n++]=(ProfileEntry){c->files[c->profile[i].file].file,c->profile[i].block};i++; }
        ok=write(fd,chunk,n*sizeof(*chunk))==(ssize_t)(n*sizeof(*chunk));
    }
    if(ok)ok=!fsync(fd);
    if(fd>=0 && close(fd))ok=0;
    if(ok)ok=!rename(temporary,path);
    if(!ok && temporary)unlink(temporary);
    if(ok)c->profile_saved=c->profile_count;
    free(path);free(temporary);return ok ? 0 : -1;
}
// Unknown files or blocks (a different game version) are skipped.
static void load_profile(PCCloudFiles *c) {
    char *path=profile_path(c,"");if(!path)return;
    int fd=open(path,O_RDONLY|O_CLOEXEC);free(path);if(fd<0)return;
    ProfileHeader header;
    if(read(fd,&header,sizeof(header))!=(ssize_t)sizeof(header) || header.magic!=PROFILE_MAGIC ||
       header.version!=PROFILE_VERSION || header.block_bytes!=PC_CLOUD_BLOCK_BYTES || header.count>PROFILE_LIMIT) {
        close(fd);return;
    }
    ProfileEntry chunk[1024];uint32_t remaining=header.count,last=0;
    while(remaining) {
        uint32_t n=remaining<1024 ? remaining : 1024;
        if(read(fd,chunk,n*sizeof(*chunk))!=(ssize_t)(n*sizeof(*chunk)))break;
        for(uint32_t k=0;k<n;k++) {
            if(last>=c->count || c->files[last].file!=chunk[k].file) {
                last=UINT32_MAX;
                for(uint32_t i=0;i<c->count;i++)if(c->files[i].file==chunk[k].file) { last=i;break; }
                if(last==UINT32_MAX) { last=0;continue; }
            }
            if(chunk[k].block<c->files[last].blocks)(void)profile_append(c,last,chunk[k].block);
        }
        remaining-=n;
    }
    close(fd);
    c->profile_saved=c->profile_count==header.count ? c->profile_count : 0;
}

PCCloudFiles *pc_cloud_files_create(const char *state_directory,uint64_t limit_bytes,const PCCloudFetcher *fetcher) {
    if(!state_directory || !fetcher || !fetcher->fetch)return NULL;
    struct stat st;
    if(stat(state_directory,&st) || !S_ISDIR(st.st_mode))return NULL;
    PCCloudFiles *c=calloc(1,sizeof(*c));if(!c)return NULL;
    c->state=strdup(state_directory);
    c->files=calloc(MAX_FILES,sizeof(*c->files));
    bool buffers=true;
    for(unsigned i=0;i<PC_CLOUD_TRANSFERS;i++)
        if(!(c->buffers[i]=malloc((size_t)PC_CLOUD_WINDOW_BLOCKS*PC_CLOUD_BLOCK_BYTES)))buffers=false;
    bool locks=!pthread_mutex_init(&c->lock,NULL);
    bool condition=locks && !pthread_cond_init(&c->changed,NULL);
    bool stats=condition && !pthread_mutex_init(&c->stats_lock,NULL);
    if(!c->state || !c->files || !buffers || !stats) {
        if(condition)pthread_cond_destroy(&c->changed);
        if(locks)pthread_mutex_destroy(&c->lock);
        for(unsigned i=0;i<PC_CLOUD_TRANSFERS;i++)free(c->buffers[i]);
        free(c->state);free(c->files);free(c);return NULL;
    }
    c->fetcher=*fetcher;c->stats.limit_bytes=limit_bytes;c->published=c->stats;
    return c;
}
int pc_cloud_files_add(PCCloudFiles *c,const char *placeholder_path,uint64_t size,uint32_t file) {
    if(!c || !placeholder_path || !size || size>(uint64_t)UINT32_MAX*PC_CLOUD_BLOCK_BYTES)return -1;
    int fd=open(placeholder_path,O_RDWR|O_CLOEXEC);if(fd<0)return -1;
    struct stat st;
    if(fstat(fd,&st) || !S_ISREG(st.st_mode) || (uint64_t)st.st_size!=size) { close(fd);return -1; }
    pthread_mutex_lock(&c->lock);
    int result=-1;
    for(uint32_t i=0;i<c->count;i++)
        if((c->files[i].device==st.st_dev && c->files[i].inode==st.st_ino) || c->files[i].file==file)goto done;
    if(c->count==MAX_FILES)goto done;
    CloudFile *f=&c->files[c->count];
    memset(f,0,sizeof(*f));
    f->fd=fd;f->device=st.st_dev;f->inode=st.st_ino;f->size=size;f->file=file;f->next_block=UINT32_MAX;f->readahead=1;
    f->blocks=(uint32_t)((size+PC_CLOUD_BLOCK_BYTES-1)/PC_CLOUD_BLOCK_BYTES);
    f->present=calloc(1,map_bytes(f));f->in_flight=calloc(1,map_bytes(f));f->prefetched=calloc(1,map_bytes(f));
    f->used=calloc(f->blocks,sizeof(*f->used));f->position=malloc((size_t)f->blocks*sizeof(*f->position));
    size_t length=strlen(c->state)+32;f->map_path=malloc(length);
    if(!f->present || !f->in_flight || !f->prefetched || !f->used || !f->position || !f->map_path) {
        free(f->present);free(f->in_flight);free(f->prefetched);free(f->used);free(f->position);free(f->map_path);
        memset(f,0,sizeof(*f));goto done;
    }
    for(uint32_t b=0;b<f->blocks;b++)f->position[b]=UINT32_MAX;
    snprintf(f->map_path,length,"%s/%u.map",c->state,file);
    load_map(c,f);
    c->count++;c->stats.files=c->count;result=0;fd=-1;
done:
    publish(c);pthread_mutex_unlock(&c->lock);
    if(fd>=0)close(fd);
    return result;
}
// Frees least recently used blocks until `incoming` more bytes fit beside the
// cached and in-flight bytes. Blocks of `keep` in [keep_first, keep_last]
// belong to the read in progress and stay; the start of the read profile
// (pinned) goes only when nothing else can.
static void make_room(PCCloudFiles *c,uint64_t incoming,const CloudFile *keep,uint32_t keep_first,uint32_t keep_last) {
    while(c->stats.cached_bytes+c->reserved_bytes+incoming>c->stats.limit_bytes) {
        CloudFile *victim=NULL;uint32_t block=0,oldest=UINT32_MAX;
        for(int pinned=0;pinned<2 && !victim;pinned++)
            for(uint32_t i=0;i<c->count;i++) {
                CloudFile *f=&c->files[i];
                for(uint32_t b=0;b<f->blocks;b++) {
                    if(!present(f,b) || (f==keep && b>=keep_first && b<=keep_last))continue;
                    if(!pinned && f->position[b]<c->pin_blocks)continue;
                    if(f->used[b]<oldest || !victim) { victim=f;block=b;oldest=f->used[b];if(!oldest)break; }
                }
                if(victim && !oldest)break;
            }
        if(!victim)return; // nothing else may go; exceed the limit rather than fail the read
        uint64_t bytes=block_bytes(victim,block);
        set_bit(victim->present,block,0);
        if(save_map(victim)) { set_bit(victim->present,block,1);return; }
        punch(victim,(uint64_t)block*PC_CLOUD_BLOCK_BYTES,bytes);
        set_bit(victim->prefetched,block,0);
        c->stats.cached_bytes-=bytes;c->stats.evicted_bytes+=bytes;
    }
}
static int write_all(int fd,const uint8_t *data,uint64_t bytes,uint64_t at) {
    while(bytes) {
        ssize_t n=pwrite(fd,data,(size_t)bytes,(off_t)at);
        if(n<0 && errno==EINTR)continue;
        if(n<=0)return -1;
        data+=n;bytes-=(uint64_t)n;at+=(uint64_t)n;
    }
    return 0;
}
// Called with the lock held, a free transfer slot and f not busy. Claims
// blocks [first, first+n) (missing, not in flight), fetches and stores them
// with the lock released, and returns with it held: 0 or -1.
static int transfer(PCCloudFiles *c,CloudFile *f,uint32_t first,uint32_t n,bool prefetch,
    const CloudFile *keep,uint32_t keep_first,uint32_t keep_last) {
    uint64_t at=(uint64_t)first*PC_CLOUD_BLOCK_BYTES,bytes=run_bytes(f,first,n);
    make_room(c,bytes,keep,keep_first,keep_last);
    unsigned buffer=0;while(c->buffer_busy[buffer])buffer++;
    c->buffer_busy[buffer]=true;c->active++;f->busy=true;c->reserved_bytes+=bytes;
    for(uint32_t b=0;b<n;b++)set_bit(f->in_flight,first+b,1);
    pthread_mutex_unlock(&c->lock);
    fprintf(stderr,"[cloud] fetch file=%u offset=%llu bytes=%llu%s\n",f->file,(unsigned long long)at,
        (unsigned long long)bytes,prefetch ? " prefetch" : "");
    int failed=c->fetcher.fetch(c->fetcher.context,f->file,at,c->buffers[buffer],(size_t)bytes) ? 1 : 0;
    // Only this transfer writes these blocks; eviction touches present blocks only.
    if(!failed && (write_all(f->fd,c->buffers[buffer],bytes,at) || fsync(f->fd)))failed=2;
    pthread_mutex_lock(&c->lock);
    if(!failed) {
        for(uint32_t b=0;b<n;b++) {
            set_bit(f->present,first+b,1);f->used[first+b]=c->tick;
            if(prefetch)set_bit(f->prefetched,first+b,1);
        }
        if(save_map(f)) {
            // Unrecorded blocks are simply fetched again next time.
            for(uint32_t b=0;b<n;b++) { set_bit(f->present,first+b,0);set_bit(f->prefetched,first+b,0); }
            failed=2;
        } else {
            c->stats.cached_bytes+=bytes;c->stats.fetched_bytes+=bytes;c->stats.fetches++;
            if(prefetch) { c->stats.prefetched_bytes+=bytes;c->stats.prefetches++; }
        }
    } else if(failed==1)c->stats.fetch_failures++;
    for(uint32_t b=0;b<n;b++)set_bit(f->in_flight,first+b,0);
    c->reserved_bytes-=bytes;f->busy=false;c->active--;c->buffer_busy[buffer]=false;
    pthread_cond_broadcast(&c->changed);publish(c);
    return failed ? -1 : 0;
}
static CloudFile *file_for_fd(PCCloudFiles *c,int fd) {
    struct stat st;
    if(fstat(fd,&st) || !S_ISREG(st.st_mode))return NULL;
    for(uint32_t i=0;i<c->count;i++)if(c->files[i].device==st.st_dev && c->files[i].inode==st.st_ino)return &c->files[i];
    return NULL;
}
uint32_t pc_cloud_files_prepare(PCCloudFiles *c,int fd,uint64_t offset,uint64_t length) {
    if(!c || !length)return 0;
    pthread_mutex_lock(&c->lock);
    CloudFile *f=file_for_fd(c,fd);
    if(!f || offset>=f->size) { pthread_mutex_unlock(&c->lock);return 0; }
    uint64_t end=length>f->size-offset ? f->size : offset+length;
    uint32_t first=(uint32_t)(offset/PC_CLOUD_BLOCK_BYTES),last=(uint32_t)((end-1)/PC_CLOUD_BLOCK_BYTES);
    if(!++c->tick)c->tick=1;
    // Record first touches in this run, in order, and the engine's position.
    uint32_t index=(uint32_t)(f-c->files),moved=0;
    for(uint32_t b=first;b<=last;b++) {
        if(present(f,b))c->stats.hits++;else c->stats.misses++;
        (void)profile_append(c,index,b); // no-op once the block has a position
        f->used[b]=c->tick;
        if(f->position[b]!=UINT32_MAX && f->position[b]>=c->cursor) { c->cursor=f->position[b]+1;moved=1; }
    }
    if(moved)pthread_cond_broadcast(&c->changed);
    uint32_t status=0;uint64_t waited_from=0;
    for(;;) {
        uint32_t missing=UINT32_MAX;bool wait=false;
        for(uint32_t b=first;b<=last;b++) {
            if(present(f,b))continue;
            missing=b;
            if(bit(f->in_flight,b) || f->busy || c->active>=PC_CLOUD_TRANSFERS || c->clearing)wait=true;
            break;
        }
        if(missing==UINT32_MAX)break;
        if(!waited_from)waited_from=now_us();
        if(wait) {
            // Another transfer has the block, the file or every slot: its end
            // is broadcast. Lower-priority prefetch does not start meanwhile.
            c->demand_waiting++;pthread_cond_wait(&c->changed,&c->lock);c->demand_waiting--;
            continue;
        }
        // Every missing block of the request is fetched; read ahead past it
        // only while this file is being read sequentially. GTA touches the
        // header of every archive at startup: a fixed 8 MiB read-ahead there
        // would download ~800 MiB that is never read.
        uint32_t i=missing;
        f->readahead=i==f->next_block ? (f->readahead<PC_CLOUD_WINDOW_BLOCKS/2 ? f->readahead*2 : PC_CLOUD_WINDOW_BLOCKS) : 1;
        uint32_t requested=last-i+1,span=requested>f->readahead ? requested : f->readahead;
        if(span>PC_CLOUD_WINDOW_BLOCKS)span=PC_CLOUD_WINDOW_BLOCKS;
        uint32_t n=1;
        while(n<span && i+n<f->blocks && !present(f,i+n) && !bit(f->in_flight,i+n))n++;
        if(transfer(c,f,i,n,false,f,first,last)) { status=IO_DEVICE_ERROR;break; }
        f->next_block=i+n;
    }
    if(waited_from)c->stats.wait_microseconds+=now_us()-waited_from;
    for(uint32_t b=first;b<=last;b++)if(present(f,b)) {
        f->used[b]=c->tick;
        if(bit(f->prefetched,b)) { set_bit(f->prefetched,b,0);c->stats.prefetch_used_bytes+=block_bytes(f,b); }
    }
    publish(c);pthread_mutex_unlock(&c->lock);
    return status;
}
uint32_t pc_cloud_files_read(PCCloudFiles *c,int fd,uint64_t offset,void *buffer,size_t length,size_t *read_bytes) {
    if(!read_bytes)return 0xc000000du; // STATUS_INVALID_PARAMETER
    *read_bytes=0;
    if(!c || fd<0 || (!buffer && length) || offset>INT64_MAX || length>(uint64_t)INT64_MAX-offset)return 0xc000000du;
    if(!length)return 0;
    for(;;) {
        uint32_t status=pc_cloud_files_prepare(c,fd,offset,length);
        if(status)return status;
        pthread_mutex_lock(&c->lock);
        // Preparation may release its lock for downloads. Recheck under the
        // same lock held across pread: another reader, prefetch, set_limit or
        // clear must not punch out a prepared block before it is copied.
        CloudFile *f=file_for_fd(c,fd);bool complete=true;
        if(f && offset<f->size) {
            uint64_t end=length>f->size-offset ? f->size : offset+length;
            uint32_t first=(uint32_t)(offset/PC_CLOUD_BLOCK_BYTES),last=(uint32_t)((end-1)/PC_CLOUD_BLOCK_BYTES);
            for(uint32_t b=first;b<=last;b++)if(!present(f,b)) { complete=false;break; }
        }
        if(!complete) { pthread_mutex_unlock(&c->lock);continue; }
        ssize_t n;
        do { n=pread(fd,buffer,length,(off_t)offset); }while(n<0 && errno==EINTR);
        pthread_mutex_unlock(&c->lock);
        if(n<0)return IO_DEVICE_ERROR;
        *read_bytes=(size_t)n;return 0;
    }
}
// Lock held. 2: nothing missing in the run; 0: cannot start now; 1/-1: a
// transfer of up to `count` consecutive blocks from `first` ended/failed.
static int prefetch_locked(PCCloudFiles *c,CloudFile *f,uint32_t first,uint32_t count) {
    uint32_t end=first+count>f->blocks || first+count<first ? f->blocks : first+count;
    uint32_t i=first;
    while(i<end && (present(f,i) || bit(f->in_flight,i)))i++;
    if(i>=end)return 2;
    if(c->stopping || c->clearing || c->demand_waiting || f->busy || c->active>=PC_CLOUD_TRANSFERS)return 0;
    uint32_t n=1;
    while(n<PREFETCH_BLOCKS && i+n<end && !present(f,i+n) && !bit(f->in_flight,i+n))n++;
    return transfer(c,f,i,n,true,NULL,0,0) ? -1 : 1;
}
int pc_cloud_files_prefetch(PCCloudFiles *c,uint32_t file,uint64_t offset,uint64_t length) {
    if(!c || !length)return 0;
    pthread_mutex_lock(&c->lock);
    CloudFile *f=NULL;
    for(uint32_t i=0;i<c->count;i++)if(c->files[i].file==file) { f=&c->files[i];break; }
    int result=0;
    if(f && offset<f->size) {
        uint64_t end=length>f->size-offset ? f->size : offset+length;
        uint32_t first=(uint32_t)(offset/PC_CLOUD_BLOCK_BYTES),last=(uint32_t)((end-1)/PC_CLOUD_BLOCK_BYTES);
        uint32_t count=last-first+1;if(count>PC_CLOUD_WINDOW_BLOCKS)count=PC_CLOUD_WINDOW_BLOCKS;
        result=prefetch_locked(c,f,first,count);
        if(result==2)result=0;
    }
    pthread_mutex_unlock(&c->lock);
    return result;
}
static void timed_wait(PCCloudFiles *c,unsigned milliseconds) {
    struct timespec t;clock_gettime(CLOCK_REALTIME,&t);
    t.tv_nsec+=(long)(milliseconds%1000)*1000000L;t.tv_sec+=milliseconds/1000+t.tv_nsec/1000000000L;t.tv_nsec%=1000000000L;
    pthread_cond_timedwait(&c->changed,&c->lock,&t);
}
// Follows the read profile ahead of the engine. A run is consecutive profile
// entries that are consecutive blocks of one file.
static void *prefetch_main(void *context) {
    PCCloudFiles *c=context;
    pthread_mutex_lock(&c->lock);
    uint32_t scan=0;
    while(!c->stopping) {
        if(c->profile_count-c->profile_saved>=256)(void)save_profile(c);
        if(scan<c->cursor)scan=c->cursor;
        uint64_t limit=(uint64_t)c->cursor+c->ahead_blocks;
        if(limit>c->profile_count)limit=c->profile_count;
        while(scan<limit) {
            const ProfileEntry *e=&c->profile[scan];
            if(!present(&c->files[e->file],e->block) && !bit(c->files[e->file].in_flight,e->block))break;
            scan++;
        }
        if(scan>=limit) { timed_wait(c,1000);continue; }
        const ProfileEntry start=c->profile[scan];
        uint32_t n=1;
        while(n<PREFETCH_BLOCKS && scan+n<limit && c->profile[scan+n].file==start.file &&
              c->profile[scan+n].block==start.block+n)n++;
        int result=prefetch_locked(c,&c->files[start.file],start.block,n);
        if(result==0)timed_wait(c,50);          // busy, or the engine is waiting
        else if(result<0) { scan+=n;timed_wait(c,1000); } // retried on a later pass
    }
    (void)save_profile(c);
    pthread_mutex_unlock(&c->lock);
    return NULL;
}
int pc_cloud_files_start_prefetcher(PCCloudFiles *c,uint64_t ahead_bytes,uint64_t pin_bytes) {
    if(!c)return -1;
    pthread_mutex_lock(&c->lock);
    int result=-1;
    if(!c->prefetcher_running) {
        load_profile(c);
        c->ahead_blocks=ahead_bytes/PC_CLOUD_BLOCK_BYTES;c->pin_blocks=pin_bytes/PC_CLOUD_BLOCK_BYTES;
        c->prefetcher_running=!pthread_create(&c->prefetcher,NULL,prefetch_main,c);
        result=c->prefetcher_running ? 0 : -1;
    }
    publish(c);pthread_mutex_unlock(&c->lock);
    return result;
}
void pc_cloud_files_set_limit(PCCloudFiles *c,uint64_t limit_bytes) {
    if(!c)return;
    pthread_mutex_lock(&c->lock);
    c->stats.limit_bytes=limit_bytes;make_room(c,0,NULL,0,0);
    publish(c);pthread_mutex_unlock(&c->lock);
}
void pc_cloud_files_stats(PCCloudFiles *c,PCCloudFilesStats *s) {
    if(!s)return;
    if(!c) { memset(s,0,sizeof(*s));return; }
    pthread_mutex_lock(&c->stats_lock);*s=c->published;pthread_mutex_unlock(&c->stats_lock);
}
int pc_cloud_files_clear(PCCloudFiles *c) {
    if(!c)return -1;
    int result=0;
    pthread_mutex_lock(&c->lock);
    c->clearing=true;
    while(c->active)pthread_cond_wait(&c->changed,&c->lock);
    for(uint32_t i=0;i<c->count;i++) {
        CloudFile *f=&c->files[i];
        memset(f->present,0,map_bytes(f));memset(f->prefetched,0,map_bytes(f));
        if(save_map(f)) { result=-1;continue; }
        punch(f,0,f->size);
    }
    c->stats.evicted_bytes+=c->stats.cached_bytes;c->stats.cached_bytes=0;
    c->clearing=false;pthread_cond_broadcast(&c->changed);
    publish(c);pthread_mutex_unlock(&c->lock);
    return result;
}
void pc_cloud_files_destroy(PCCloudFiles *c) {
    if(!c)return;
    pthread_mutex_lock(&c->lock);
    c->stopping=true;pthread_cond_broadcast(&c->changed);
    bool running=c->prefetcher_running;
    pthread_mutex_unlock(&c->lock);
    if(running)pthread_join(c->prefetcher,NULL);
    pthread_mutex_lock(&c->lock);
    while(c->active)pthread_cond_wait(&c->changed,&c->lock);
    (void)save_profile(c);
    pthread_mutex_unlock(&c->lock);
    for(uint32_t i=0;i<c->count;i++) {
        CloudFile *f=&c->files[i];
        close(f->fd);free(f->present);free(f->in_flight);free(f->prefetched);free(f->used);free(f->position);free(f->map_path);
    }
    pthread_cond_destroy(&c->changed);pthread_mutex_destroy(&c->lock);pthread_mutex_destroy(&c->stats_lock);
    for(unsigned i=0;i<PC_CLOUD_TRANSFERS;i++)free(c->buffers[i]);
    free(c->profile);free(c->files);free(c->state);free(c);
}
