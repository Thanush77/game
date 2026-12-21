// W3Import: CR2W structure reader (see w3_cr2w.h). Every offset and count is checked against the file size, so a damaged
// or unexpected file gives an error, never a crash.
#include "w3_cr2w.h"
#include <cstring>
#include <string>
#include <vector>

namespace {
thread_local std::string lastError;
uint16_t r16(const uint8_t *p) { return uint16_t(p[0] | p[1] << 8); }
uint32_t r32(const uint8_t *p) { return uint32_t(p[0]) | uint32_t(p[1]) << 8 | uint32_t(p[2]) << 16 | uint32_t(p[3]) << 24; }
}

struct W3CR2W {
    std::vector<uint8_t> bytes; uint32_t version = 0;
    std::vector<std::string> names; std::vector<std::pair<std::string, std::string>> imports;   // path, class
    struct Exp { std::string cls; uint32_t parent, size, offset; uint16_t flags; };
    std::vector<Exp> exports; uint32_t buffers = 0;
};

extern "C" {

const char *w3_cr2w_error(void) { return lastError.c_str(); }

W3CR2W *w3_cr2w_open(const void *data, size_t size) {
    const uint8_t *d = (const uint8_t *)data;
    if (size < 4 + 36 + 120 || memcmp(d, "CR2W", 4) != 0) { lastError = "not a CR2W file"; return nullptr; }
    auto *f = new W3CR2W(); f->bytes.assign(d, d + size); const uint8_t *b = f->bytes.data();
    f->version = r32(b + 4);
    uint32_t off[10], cnt[10];
    for (int t = 0; t < 10; t++) { off[t] = r32(b + 40 + t * 12); cnt[t] = r32(b + 44 + t * 12); }
    auto fits = [&](uint64_t o, uint64_t n) { return o + n <= size; };
    const uint32_t entry[7] = {1, 8, 8, 16, 24, 24, 24};
    for (int t = 0; t < 7; t++) if (cnt[t] && !fits(off[t], uint64_t(cnt[t]) * entry[t])) { delete f; lastError = "table " + std::to_string(t) + " runs past the end"; return nullptr; }
    auto str = [&](uint32_t o) -> std::string { if (o >= cnt[0]) return std::string(); const char *s = (const char *)b + off[0] + o; size_t m = strnlen(s, cnt[0] - o); return std::string(s, m); };
    for (uint32_t i = 0; i < cnt[1]; i++) f->names.push_back(str(r32(b + off[1] + i * 8)));
    auto name = [&](uint32_t i) { return i < f->names.size() ? f->names[i] : std::string("?"); };
    for (uint32_t i = 0; i < cnt[2]; i++) { const uint8_t *e = b + off[2] + i * 8; f->imports.push_back({str(r32(e)), name(r16(e + 4))}); }
    for (uint32_t i = 0; i < cnt[4]; i++) {
        const uint8_t *e = b + off[4] + i * 24; W3CR2W::Exp x{name(r16(e)), r32(e + 4), r32(e + 8), r32(e + 12), r16(e + 2)};
        if (!fits(x.offset, x.size)) { delete f; lastError = "export " + std::to_string(i) + " runs past the end"; return nullptr; }
        f->exports.push_back(x);
    }
    f->buffers = cnt[5];
    return f;
}

uint32_t w3_cr2w_version(const W3CR2W *f) { return f ? f->version : 0; }
int32_t w3_cr2w_name_count(const W3CR2W *f) { return f ? int32_t(f->names.size()) : 0; }
const char *w3_cr2w_name(const W3CR2W *f, int32_t i) { return f && i >= 0 && i < int32_t(f->names.size()) ? f->names[size_t(i)].c_str() : ""; }
int32_t w3_cr2w_import_count(const W3CR2W *f) { return f ? int32_t(f->imports.size()) : 0; }
const char *w3_cr2w_import(const W3CR2W *f, int32_t i, const char **cls) {
    if (!f || i < 0 || i >= int32_t(f->imports.size())) return "";
    if (cls) *cls = f->imports[size_t(i)].second.c_str(); return f->imports[size_t(i)].first.c_str();
}
int32_t w3_cr2w_export_count(const W3CR2W *f) { return f ? int32_t(f->exports.size()) : 0; }
int32_t w3_cr2w_export(const W3CR2W *f, int32_t i, W3Export *out) {
    if (!f || i < 0 || i >= int32_t(f->exports.size())) return 0;
    const auto &x = f->exports[size_t(i)]; out->className = x.cls.c_str(); out->parent = x.parent; out->offset = x.offset; out->size = x.size; out->flags = x.flags; return 1;
}
int32_t w3_cr2w_buffer_count(const W3CR2W *f) { return f ? int32_t(f->buffers) : 0; }
const uint8_t *w3_cr2w_bytes(const W3CR2W *f, size_t *size) { if (!f) return nullptr; if (size) *size = f->bytes.size(); return f->bytes.data(); }

int32_t w3_cr2w_properties(const W3CR2W *f, uint32_t offset, uint32_t limit, W3Property *out, int32_t capacity, uint32_t *end) {
    if (!f) return -1;
    const uint8_t *b = f->bytes.data(); uint64_t stop = std::min<uint64_t>(uint64_t(offset) + limit, f->bytes.size());
    uint64_t p = offset; int32_t n = 0;
    if (p >= stop) { lastError = "property list outside the file"; return -1; }
    int8_t lead = int8_t(b[p++]);
    if (lead == 1) p += 4; else if (lead != 0) { lastError = "property list does not start with 0 (" + std::to_string(lead) + ")"; return -1; }
    for (;;) {
        if (p + 2 > stop) { lastError = "property list runs past its end"; return -1; }
        uint16_t nm = r16(b + p); p += 2;
        if (nm == 0) break;
        if (p + 6 > stop) { lastError = "property header runs past its end"; return -1; }
        uint16_t ty = r16(b + p); uint32_t sz = r32(b + p + 2);
        if (nm >= f->names.size() || ty >= f->names.size() || sz < 4 || p + 2 + sz > stop) { lastError = "bad property at " + std::to_string(p - 2); return -1; }
        if (n < capacity) { out[n].name = f->names[nm].c_str(); out[n].type = f->names[ty].c_str(); out[n].offset = uint32_t(p + 6); out[n].size = sz - 4; }
        n++; p += 2 + sz;
    }
    if (end) *end = uint32_t(p);
    return n;
}

void w3_cr2w_close(W3CR2W *f) { delete f; }

} // extern "C"
