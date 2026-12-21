#include "../w3_cr2w.h"
#include <cstdio>
#include <cstring>
#include <vector>
int main(int, char **argv) {
    FILE *f = fopen(argv[1], "rb"); std::vector<uint8_t> d(1 << 20); size_t n = fread(d.data(), 1, d.size(), f); fclose(f); d.resize(n);
    W3CR2W *c = w3_cr2w_open(d.data(), d.size()); if (!c) { printf("FAIL %s\n", w3_cr2w_error()); return 1; }
    int bad = 0; const char *cls = nullptr; const char *path = w3_cr2w_import(c, 0, &cls);
    printf("version %u, %d names, %d imports (%s %s), %d exports\n", w3_cr2w_version(c), w3_cr2w_name_count(c), w3_cr2w_import_count(c), cls, path, w3_cr2w_export_count(c));
    W3Export e; w3_cr2w_export(c, 0, &e); W3Property p[8]; uint32_t end = 0;
    int k = w3_cr2w_properties(c, e.offset, e.size, p, 8, &end);
    printf("%s: %d properties, list ends at %u, %u bytes after\n", e.className, k, end, e.offset + e.size - end);
    for (int i = 0; i < k; i++) printf("  %s %s (%u bytes)\n", p[i].type, p[i].name, p[i].size);
    if (k != 3 || strcmp(e.className, "CMesh") || strcmp(p[0].name, "autoHideDistance") || e.offset + e.size - end != 10) bad++;
    float v; memcpy(&v, d.data() + p[0].offset, 4); if (v != 120.0f) bad++;
    // every truncation of the file must be refused or read safely, never crash
    int refused = 0;
    for (size_t cut = 0; cut < d.size(); cut++) { W3CR2W *t = w3_cr2w_open(d.data(), cut); if (!t) { refused++; continue; } W3Export x; if (w3_cr2w_export(t, 0, &x)) w3_cr2w_properties(t, x.offset, x.size, p, 8, &end); w3_cr2w_close(t); }
    printf("%d of %zu truncations refused, none crashed\n", refused, d.size());
    w3_cr2w_close(c); printf(bad ? "FAIL\n" : "ok\n"); return bad;
}
