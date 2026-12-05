// SPDX-License-Identifier: GPL-2.0-or-later
// Game files whose bytes live in the player's cloud storage. Each such file is
// a sparse placeholder of its full size in the game folder; a range is fetched
// (in 1 MiB blocks) the first time the engine reads it, and the least recently
// used blocks are released again when the local cache exceeds its limit.
//
// Downloads never hold the cache lock: a read of bytes that are already local
// proceeds while other ranges are in flight. Requests for a block already being
// fetched wait for that transfer instead of starting another. At most
// PC_CLOUD_TRANSFERS transfers run at once, never two for the same file (the
// cloud client replaces a file's active range when asked for another one).
// The engine's reads come first: background prefetch never waits for a
// transfer and does not start one while a read is waiting.
//
// Read profile: the order in which a game first touches each block is saved in
// the state directory. A later session's prefetcher downloads the blocks that
// followed the game's current position last time, ahead of the engine, and
// keeps the start of that order (the startup working set) cached first.
#ifndef PC_GAMES_CLOUD_FILES_H
#define PC_GAMES_CLOUD_FILES_H
#include <stddef.h>
#include <stdint.h>

#define PC_CLOUD_BLOCK_BYTES (1024u*1024u)
#define PC_CLOUD_WINDOW_BLOCKS 8u
#define PC_CLOUD_TRANSFERS 2u

typedef struct PCCloudFiles PCCloudFiles;
typedef struct {
    void *context;
    // Copies [offset, offset+length) of remote file `file` into buffer and
    // returns 0, or nonzero when the bytes cannot be obtained. Called WITHOUT
    // the cache lock, from up to PC_CLOUD_TRANSFERS threads at once, but never
    // concurrently for the same file.
    int (*fetch)(void *context,uint32_t file,uint64_t offset,void *buffer,size_t length);
} PCCloudFetcher;
typedef struct {
    uint64_t cached_bytes,limit_bytes,fetched_bytes,evicted_bytes;
    uint32_t files,fetches,fetch_failures,hits,misses;
    // Time engine reads spent waiting for the network; bytes fetched by the
    // prefetcher, and how many of those the engine has read since.
    uint64_t wait_microseconds,prefetched_bytes,prefetch_used_bytes;
    uint32_t prefetches,profile_blocks;
} PCCloudFilesStats;

// state_directory holds one block map per file and the read profile; it must exist.
PCCloudFiles *pc_cloud_files_create(const char *state_directory,uint64_t limit_bytes,const PCCloudFetcher *);
// Registers a placeholder (already sized to `size`, normally sparse). Its block
// map is restored from the state directory when present and consistent.
int pc_cloud_files_add(PCCloudFiles *,const char *placeholder_path,uint64_t size,uint32_t file);
// Makes [offset, offset+length) of the host file behind fd present locally.
// Files that are not registered return 0 at once. Returns an NTSTATUS.
uint32_t pc_cloud_files_prepare(PCCloudFiles *,int fd,uint64_t offset,uint64_t length);
// Prepares and copies a host read while excluding eviction/clear of the
// requested blocks. `buffer` is owned native storage, never a guest pointer.
// A failed preparation publishes zero bytes. EOF succeeds with *read_bytes=0.
uint32_t pc_cloud_files_read(PCCloudFiles *,int fd,uint64_t offset,void *buffer,size_t length,size_t *read_bytes);
// Low-priority download of [offset, offset+length) of registered file `file`
// (at most PC_CLOUD_WINDOW_BLOCKS blocks per call). Returns at once with 0
// when nothing could start (all present, in flight, busy or a read waiting),
// 1 when bytes were fetched, -1 on a failed fetch.
int pc_cloud_files_prefetch(PCCloudFiles *,uint32_t file,uint64_t offset,uint64_t length);
// Starts the background prefetcher: it keeps up to ahead_bytes of the saved
// read profile beyond the engine's position downloaded, and the first
// pin_bytes of the profile are evicted only when nothing else can be.
// Call after every pc_cloud_files_add. 0 on success.
int pc_cloud_files_start_prefetcher(PCCloudFiles *,uint64_t ahead_bytes,uint64_t pin_bytes);
void pc_cloud_files_set_limit(PCCloudFiles *,uint64_t limit_bytes);
void pc_cloud_files_stats(PCCloudFiles *,PCCloudFilesStats *);
// Releases every cached block of every file (placeholders keep their size).
// Waits for transfers in flight to finish first.
int pc_cloud_files_clear(PCCloudFiles *);
// Stops the prefetcher, waits for transfers, saves the read profile.
void pc_cloud_files_destroy(PCCloudFiles *);
#endif
