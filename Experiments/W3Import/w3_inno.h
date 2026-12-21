// W3Import: unpacks the player's own GOG installer (Inno Setup: setup_*.exe plus its -N.bin slices) on the phone, so no
// Windows PC is needed. The installer's headers are read with code from innoextract (ThirdParty/innoextract, zlib
// licence, altered to build without Boost); the data path (slices, chunks, filters, GOG Galaxy parts) is in w3_inno.cpp.
// Not supported: password-protected installers, and GOG's older installers whose .bin files are RAR archives.
#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct W3Installer W3Installer;
typedef struct {
    char path[1024];         // destination, relative, '/' separated ({app}, {tmp} ... prefixes kept as in the installer)
    uint64_t size;           // bytes after extraction
    int32_t parts;           // data pieces (GOG Galaxy files are split into deflated parts; 1 for ordinary files)
    int32_t checksumType;    // 0 none, 1 Adler32, 2 CRC32, 3 MD5, 4 SHA1, 5 SHA256
} W3InnoFile;

// Opens setup_*.exe; the -N.bin slices are looked for next to it. NULL: see w3_inno_error().
W3Installer *w3_inno_open(const char *setupPath);
const char *w3_inno_version(const W3Installer *in);       // "Inno Setup Setup Data (6.3.0)" ...
const char *w3_inno_app_name(const W3Installer *in);
int32_t w3_inno_file_count(const W3Installer *in);
int32_t w3_inno_file(const W3Installer *in, int32_t i, W3InnoFile *out);
uint64_t w3_inno_slice_count(const W3Installer *in);

// The installer parts (slices) the chosen files are stored in, lowest first: writes up to `capacity` slice numbers
// (0 = the first .bin, or the .exe itself for a single-file installer) and returns how many there are in all.
int32_t w3_inno_slices_for(const W3Installer *in, const int32_t *indices, int32_t count, uint32_t *out, int32_t capacity);
// The file name a slice is looked for under (next to the .exe), e.g. "setup_game-3.bin"; "" for a single-file installer.
int32_t w3_inno_slice_name(const W3Installer *in, uint32_t slice, char *out, int32_t capacity);

// progress: bytes written so far, bytes to write in all, the file being written. Return 0 to stop.
typedef int32_t (*W3InnoProgress)(uint64_t done, uint64_t total, const char *file, void *user);

// Writes the chosen files (indices from w3_inno_file) under outDir, each checked against the installer's checksum.
// Files are taken in installer order, so each compressed chunk is read once. Returns the number of files written,
// or -1 (see w3_inno_error(); files finished before the error stay written).
int32_t w3_inno_extract(W3Installer *in, const int32_t *indices, int32_t count, const char *outDir, W3InnoProgress progress, void *user);

// For a phone with little free space, the installer parts can come one at a time. Called with event 0 before a part
// (slice) is opened: return 1 once it is in place next to the .exe, 0 to stop. Called with event 1 once nothing more will
// be read from it (the app may then delete it). Set to NULL to read the parts as they are.
typedef int32_t (*W3InnoSliceEvent)(uint32_t slice, int32_t event, void *user);
void w3_inno_set_slice_events(W3Installer *in, W3InnoSliceEvent events, void *user);

void w3_inno_close(W3Installer *in);
const char *w3_inno_error(void);
// Warnings from reading the headers (for the log), one per line.
const char *w3_inno_warnings(const W3Installer *in);

#ifdef __cplusplus
}
#endif
