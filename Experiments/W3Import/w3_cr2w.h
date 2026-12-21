// W3Import: the structure of REDengine 3 resource files ("CR2W": .w2mesh, .xbm, .w2ent, .w2l, .w2w, ...), the files inside
// The Witcher 3's bundles. Written from the community's format notes, not from their code.
//
//   'CR2W', then a 36-byte header: u32 version, u32 flags, u64 timestamp, u32 build, u32 file size, u32 buffer size,
//   u32 crc32, u32 chunk count; then 10 tables of { u32 offset, u32 count, u32 crc32 }:
//     0 strings (offset, byte size)   1 names {u32 string offset, u32 hash}   2 imports {u32 path offset, u16 class, u16 flags}
//     3 properties (16 bytes)         4 exports {u16 class, u16 flags, u32 parent, u32 size, u32 offset, u32 template, u32 crc}
//     5 buffers {u32 flags, u32 index, u32 offset, u32 disk size, u32 memory size, u32 crc}
//     6 embedded {u32 import, u32 path, u64 hash, u32 offset, u32 size}
//   An export's data: one byte 0, then properties {u16 name, u16 type, u32 size counting these 4 bytes, value} until a
//   name of 0, then data particular to the class (for meshes and textures, the cooked render data).
#pragma once
#include <stdint.h>
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct W3CR2W W3CR2W;
typedef struct { const char *className; uint32_t parent, offset, size; uint16_t flags; } W3Export;
typedef struct { const char *name, *type; uint32_t offset, size; } W3Property;   // offset/size: the value, in the file

W3CR2W *w3_cr2w_open(const void *data, size_t size);       // copies the bytes; NULL: see w3_cr2w_error()
uint32_t w3_cr2w_version(const W3CR2W *f);
int32_t w3_cr2w_name_count(const W3CR2W *f);
const char *w3_cr2w_name(const W3CR2W *f, int32_t i);
int32_t w3_cr2w_import_count(const W3CR2W *f);
const char *w3_cr2w_import(const W3CR2W *f, int32_t i, const char **className);
int32_t w3_cr2w_export_count(const W3CR2W *f);
int32_t w3_cr2w_export(const W3CR2W *f, int32_t i, W3Export *out);
int32_t w3_cr2w_buffer_count(const W3CR2W *f);
// The properties stored at `offset` (an export's data offset, or a struct value's offset): writes up to `capacity`,
// returns how many there are, or -1 if they do not parse (w3_cr2w_error()). `end` receives where the list ends.
int32_t w3_cr2w_properties(const W3CR2W *f, uint32_t offset, uint32_t limit, W3Property *out, int32_t capacity, uint32_t *end);
const uint8_t *w3_cr2w_bytes(const W3CR2W *f, size_t *size);
void w3_cr2w_close(W3CR2W *f);
const char *w3_cr2w_error(void);

#ifdef __cplusplus
}
#endif
