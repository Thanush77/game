// Reads every bundle made by make_bundles.py and compares each entry with the reference file.
#include "../w3_bundle.h"
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
static std::vector<char> slurp(const std::string &p) { std::vector<char> v; FILE *f = fopen(p.c_str(), "rb"); if (!f) return v; char b[65536]; size_t n; while ((n = fread(b, 1, sizeof b, f)) > 0) v.insert(v.end(), b, b + n); fclose(f); return v; }
int main(int, char **argv) {
    std::string dir = argv[1]; int bad = 0, checked = 0;
    for (int codec = 0; codec < 6; codec++) {
        std::string path = dir + "/codec" + std::to_string(codec) + ".bundle";
        W3Bundle *b = w3_bundle_open(path.c_str()); if (!b) { printf("FAIL open %s: %s\n", path.c_str(), w3_error()); return 1; }
        for (int i = 0; i < w3_bundle_count(b); i++) {
            W3BundleEntry e; w3_bundle_entry(b, i, &e); std::vector<char> out(e.size + 1);
            int64_t n = w3_bundle_extract(b, i, out.data(), out.size());
            std::string ref = e.name; for (auto &c : ref) if (c == '\\') c = '_';
            std::vector<char> want = slurp(dir + "/" + ref);
            bool ok = n == int64_t(want.size()) && memcmp(out.data(), want.data(), want.size()) == 0 && (e.size == 0 || w3_bundle_last_crc_status(b) == 1);
            printf("%s codec %d %-40s %8u -> %8u bytes crc %d\n", ok ? "ok  " : "FAIL", int(e.compression), e.name, e.compressedSize, e.size, w3_bundle_last_crc_status(b));
            if (!ok) { bad++; if (n < 0) printf("     %s\n", w3_error()); } checked++;
        }
        if (w3_bundle_find(b, "levels/novigrad/MIXED.w2l") < 0) { printf("FAIL find\n"); bad++; }
        w3_bundle_close(b);
    }
    // damaged input must fail cleanly, not crash
    std::vector<char> junk(4096, 7); memcpy(junk.data(), "POTATO70", 8);
    FILE *f = fopen((dir + "/junk.bundle").c_str(), "wb"); fwrite(junk.data(), 1, junk.size(), f); fclose(f);
    W3Bundle *j = w3_bundle_open((dir + "/junk.bundle").c_str()); printf("%s damaged bundle refused: %s\n", j ? "FAIL" : "ok  ", j ? "" : w3_error()); if (j) bad++;
    unsigned char lz[] = {0x1f, 'a', 0x40, 0x00}; char o[64]; printf("%s bad lz4 offset refused\n", w3_decompress(W3_LZ4, lz, sizeof lz, o, sizeof o) < 0 ? "ok  " : "FAIL");
    printf("%d entries checked, %d failed\n", checked, bad); return bad ? 1 : 0;
}
