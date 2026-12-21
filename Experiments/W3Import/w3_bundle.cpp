// W3Import: The Witcher 3 .bundle reader and its codecs. See w3_bundle.h for the layout.
// zlib comes from the system (-lz); Doboz is the original library (ThirdParty/doboz, zlib licence, unmodified);
// LZ4 block and Snappy decoding are written here from their public format descriptions.
#include "w3_bundle.h"
#include "ThirdParty/doboz/Decompressor.h"
#include <zlib.h>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <cctype>

namespace {

thread_local std::string lastError;
int64_t fail(const std::string &m) { lastError = m; return -1; }

uint32_t rd32(const uint8_t *p) { return uint32_t(p[0]) | uint32_t(p[1]) << 8 | uint32_t(p[2]) << 16 | uint32_t(p[3]) << 24; }

// LZ4 block format: sequences of [token][literal length+][literals][offset u16][match length+]; the last sequence has no match.
int64_t lz4Block(const uint8_t *src, size_t n, uint8_t *dst, size_t cap) {
    size_t ip = 0, op = 0;
    while (ip < n) {
        uint8_t token = src[ip++];
        size_t lit = token >> 4;
        if (lit == 15) { uint8_t b; do { if (ip >= n) return fail("lz4: truncated literal length"); b = src[ip++]; lit += b; } while (b == 255); }
        if (ip + lit > n || op + lit > cap) return fail("lz4: literals run past the end");
        memcpy(dst + op, src + ip, lit); ip += lit; op += lit;
        if (ip >= n) break;                                         // the last sequence: literals only
        if (ip + 2 > n) return fail("lz4: truncated offset");
        size_t off = size_t(src[ip]) | size_t(src[ip + 1]) << 8; ip += 2;
        if (off == 0 || off > op) return fail("lz4: bad offset");
        size_t len = (token & 15);
        if (len == 15) { uint8_t b; do { if (ip >= n) return fail("lz4: truncated match length"); b = src[ip++]; len += b; } while (b == 255); }
        len += 4;
        if (op + len > cap) return fail("lz4: match runs past the end");
        const uint8_t *m = dst + op - off;
        for (size_t k = 0; k < len; k++) dst[op + k] = m[k];        // byte by byte: the match may overlap the output
        op += len;
    }
    return int64_t(op);
}

// Snappy raw format: varint uncompressed length, then literals and copies (1, 2 or 4 byte offsets).
int64_t snappyRaw(const uint8_t *src, size_t n, uint8_t *dst, size_t cap) {
    size_t ip = 0; uint64_t total = 0; int shift = 0;
    while (true) { if (ip >= n || shift > 35) return fail("snappy: bad length"); uint8_t b = src[ip++]; total |= uint64_t(b & 127) << shift; if (!(b & 128)) break; shift += 7; }
    if (total > cap) return fail("snappy: output too small");
    size_t op = 0;
    while (ip < n) {
        uint8_t tag = src[ip++]; size_t len, off;
        switch (tag & 3) {
        case 0: {
            len = tag >> 2;
            if (len >= 60) { int bytes = int(len) - 59; if (ip + bytes > n) return fail("snappy: truncated literal"); len = 0; for (int k = 0; k < bytes; k++) len |= size_t(src[ip + k]) << (8 * k); ip += bytes; }
            len += 1;
            if (ip + len > n || op + len > total) return fail("snappy: literal runs past the end");
            memcpy(dst + op, src + ip, len); ip += len; op += len; continue;
        }
        case 1: if (ip >= n) return fail("snappy: truncated copy"); len = ((tag >> 2) & 7) + 4; off = size_t(tag >> 5) << 8 | src[ip++]; break;
        case 2: if (ip + 2 > n) return fail("snappy: truncated copy"); len = (tag >> 2) + 1; off = size_t(src[ip]) | size_t(src[ip + 1]) << 8; ip += 2; break;
        default: if (ip + 4 > n) return fail("snappy: truncated copy"); len = (tag >> 2) + 1; off = rd32(src + ip); ip += 4; break;
        }
        if (off == 0 || off > op || op + len > total) return fail("snappy: bad copy");
        for (size_t k = 0; k < len; k++) dst[op + k] = dst[op - off + k];
        op += len;
    }
    if (op != total) return fail("snappy: output shorter than its stated length");
    return int64_t(op);
}

uint32_t crcTable[256], crcTableC[256]; bool crcReady = false;
void crcInit() {
    if (crcReady) return;
    for (uint32_t i = 0; i < 256; i++) {
        uint32_t c = i, d = i;
        for (int k = 0; k < 8; k++) { c = (c & 1) ? 0xEDB88320u ^ (c >> 1) : c >> 1; d = (d & 1) ? 0x82F63B78u ^ (d >> 1) : d >> 1; }
        crcTable[i] = c; crcTableC[i] = d;
    }
    crcReady = true;
}

std::string lower(std::string s) { for (auto &c : s) { c = char(tolower((unsigned char)c)); if (c == '/') c = '\\'; } return s; }

} // namespace

struct W3Bundle {
    FILE *f = nullptr; uint64_t fileSize = 0;
    std::vector<W3BundleEntry> entries; std::vector<std::string> keys;
    std::vector<uint8_t> scratch; int32_t crcStatus = 0;
};

extern "C" {

const char *w3_error(void) { return lastError.c_str(); }

uint32_t w3_crc32(const void *data, size_t size) {
    crcInit(); uint32_t c = 0xFFFFFFFFu; const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < size; i++) c = crcTable[(c ^ p[i]) & 255] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}
uint32_t w3_crc32c(const void *data, size_t size) {
    crcInit(); uint32_t c = 0xFFFFFFFFu; const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < size; i++) c = crcTableC[(c ^ p[i]) & 255] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}

int64_t w3_decompress(uint32_t compression, const void *src, size_t srcSize, void *dst, size_t dstSize) {
    const uint8_t *s = (const uint8_t *)src; uint8_t *d = (uint8_t *)dst;
    switch (compression) {
    case W3_NONE:
        if (srcSize > dstSize) return fail("stored entry larger than its stated size");
        memcpy(d, s, srcSize); return int64_t(srcSize);
    case W3_ZLIB: {
        uLongf out = uLongf(dstSize);
        int r = uncompress(d, &out, s, uLong(srcSize));
        if (r != Z_OK) return fail("zlib: error " + std::to_string(r));
        return int64_t(out);
    }
    case W3_SNAPPY: return snappyRaw(s, srcSize, d, dstSize);
    case W3_DOBOZ: {
        doboz::Decompressor z; doboz::CompressionInfo info;
        if (z.getCompressionInfo(s, srcSize, info) != doboz::RESULT_OK) return fail("doboz: bad header");
        if (info.uncompressedSize > dstSize) return fail("doboz: output too small");
        if (z.decompress(s, srcSize, d, size_t(info.uncompressedSize)) != doboz::RESULT_OK) return fail("doboz: corrupted data");
        return int64_t(info.uncompressedSize);
    }
    case W3_LZ4: case W3_LZ4HC: return lz4Block(s, srcSize, d, dstSize);
    default: return fail("unknown compression " + std::to_string(compression));
    }
}

W3Bundle *w3_bundle_open(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) { lastError = std::string("cannot open ") + path; return nullptr; }
    uint8_t h[32];
    if (fread(h, 1, 32, f) != 32 || memcmp(h, "POTATO70", 8) != 0) { fclose(f); lastError = std::string(path) + " is not a Witcher 3 bundle (no POTATO70)"; return nullptr; }
    fseeko(f, 0, SEEK_END); uint64_t fileSize = uint64_t(ftello(f));
    uint32_t tocSize = rd32(h + 16);
    if (tocSize % 0x140 != 0 || 0x20ull + tocSize > fileSize) { fclose(f); lastError = std::string(path) + ": table of contents does not fit the file"; return nullptr; }
    std::vector<uint8_t> toc(tocSize);
    fseeko(f, 0x20, SEEK_SET);
    if (fread(toc.data(), 1, tocSize, f) != tocSize) { fclose(f); lastError = std::string(path) + ": short read"; return nullptr; }
    auto *b = new W3Bundle(); b->f = f; b->fileSize = fileSize;
    for (uint32_t o = 0; o < tocSize; o += 0x140) {
        const uint8_t *e = toc.data() + o; W3BundleEntry x; memset(&x, 0, sizeof x);
        memcpy(x.name, e, 256); x.name[256] = 0;
        x.size = rd32(e + 0x114); x.compressedSize = rd32(e + 0x118); x.offset = rd32(e + 0x11C);
        x.crc = rd32(e + 0x138); x.compression = rd32(e + 0x13C);
        if (uint64_t(x.offset) + x.compressedSize > fileSize) { w3_bundle_close(b); lastError = std::string("entry ") + x.name + " runs past the end of the bundle"; return nullptr; }
        b->entries.push_back(x); b->keys.push_back(lower(x.name));
    }
    return b;
}

int32_t w3_bundle_count(const W3Bundle *b) { return b ? int32_t(b->entries.size()) : 0; }
int32_t w3_bundle_entry(const W3Bundle *b, int32_t i, W3BundleEntry *out) {
    if (!b || i < 0 || i >= int32_t(b->entries.size())) return 0;
    *out = b->entries[size_t(i)]; return 1;
}
int32_t w3_bundle_find(const W3Bundle *b, const char *name) {
    if (!b) return -1;
    std::string k = lower(name);
    for (size_t i = 0; i < b->keys.size(); i++) if (b->keys[i] == k) return int32_t(i);
    return -1;
}
int64_t w3_bundle_extract(W3Bundle *b, int32_t i, void *out, size_t capacity) {
    if (!b || i < 0 || i >= int32_t(b->entries.size())) return fail("no such entry");
    const W3BundleEntry &e = b->entries[size_t(i)];
    if (capacity < e.size) return fail("output buffer smaller than the entry");
    b->scratch.resize(e.compressedSize);
    fseeko(b->f, off_t(e.offset), SEEK_SET);
    if (fread(b->scratch.data(), 1, e.compressedSize, b->f) != e.compressedSize) return fail("short read");
    int64_t n = w3_decompress(e.compression, b->scratch.data(), e.compressedSize, out, e.size);
    if (n < 0) return n;
    if (uint64_t(n) != e.size) return fail(std::string(e.name) + ": decompressed to " + std::to_string(n) + " bytes, expected " + std::to_string(e.size));
    b->crcStatus = e.crc == 0 ? 0 : (w3_crc32(out, size_t(n)) == e.crc ? 1 : (w3_crc32c(out, size_t(n)) == e.crc ? 2 : -1));
    return n;
}
int32_t w3_bundle_last_crc_status(const W3Bundle *b) { return b ? b->crcStatus : 0; }
void w3_bundle_close(W3Bundle *b) { if (!b) return; if (b->f) fclose(b->f); delete b; }

} // extern "C"
