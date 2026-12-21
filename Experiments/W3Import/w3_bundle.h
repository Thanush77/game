// W3Import: reads The Witcher 3's own .bundle files (REDengine 3, magic "POTATO70") from the player's own installed copy.
// Plain C interface so the phone app (Swift) and the desktop tests share one implementation.
//
// Layout (learned from the community's format notes; this code is written from that description, not copied):
//   0x00  char[8]  "POTATO70"
//   0x08  u32      bundle size in bytes
//   0x0C  u32      unused (dummy size)
//   0x10  u32      size of the table of contents (it runs from 0x20 to 0x20 + this)
//   0x14  12 bytes unknown
//   0x20  entries, 0x140 bytes each:
//         char[256] name (NUL-terminated, Latin-1, backslash separated)   u8[16] hash   u32 unused
//         u32 size   u32 compressed size   u32 offset of the data in the bundle   u32 date   u32 time
//         u8[16] zero   u32 CRC32 of the uncompressed data   u32 compression
//   compression: 0 none, 1 zlib, 2 Snappy (raw), 3 Doboz, 4 and 5 LZ4 (raw block)
#pragma once
#include <stdint.h>
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct W3Bundle W3Bundle;
typedef struct {
    char name[257];
    uint32_t size, compressedSize, offset, crc, compression;
} W3BundleEntry;

enum { W3_NONE = 0, W3_ZLIB = 1, W3_SNAPPY = 2, W3_DOBOZ = 3, W3_LZ4 = 4, W3_LZ4HC = 5 };

W3Bundle *w3_bundle_open(const char *path);                 // NULL: see w3_error()
int32_t w3_bundle_count(const W3Bundle *b);
int32_t w3_bundle_entry(const W3Bundle *b, int32_t i, W3BundleEntry *out);   // 1 on success
int32_t w3_bundle_find(const W3Bundle *b, const char *name);  // index, or -1 (case-insensitive, / and \ alike)
// Decompresses entry i into out (capacity >= entry size). Returns the bytes written, or -1 (see w3_error()).
int64_t w3_bundle_extract(W3Bundle *b, int32_t i, void *out, size_t capacity);
// The checksum of the last extracted entry: 1 matches CRC32, 2 matches CRC32C, 0 the bundle gives none, -1 neither matches.
// Not treated as an error yet: which checksum the game uses is not confirmed against a real bundle.
int32_t w3_bundle_last_crc_status(const W3Bundle *b);
void w3_bundle_close(W3Bundle *b);

// The codecs on their own (also used by the texture cache reader). Return bytes written or -1.
int64_t w3_decompress(uint32_t compression, const void *src, size_t srcSize, void *dst, size_t dstSize);
uint32_t w3_crc32(const void *data, size_t size);
uint32_t w3_crc32c(const void *data, size_t size);
const char *w3_error(void);

#ifdef __cplusplus
}
#endif
