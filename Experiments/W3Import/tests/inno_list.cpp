// Lists an installer and extracts files whose path contains a filter string, checking every checksum.
#include "../w3_inno.h"
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <chrono>
static int32_t progress(uint64_t done, uint64_t total, const char *, void *) { static uint64_t last = 0; if (done - last > (64u << 20) || done == total) { fprintf(stderr, "  %.0f of %.0f MB\n", done / 1048576.0, total / 1048576.0); last = done; } return 1; }
int main(int argc, char ** argv) {
	if (argc < 2) { fprintf(stderr, "inno_list SETUP.exe [OUT_DIR filter|all]\n"); return 2; }
	auto t0 = std::chrono::steady_clock::now();
	W3Installer * in = w3_inno_open(argv[1]); if (!in) { printf("FAIL open: %s\n", w3_inno_error()); return 1; }
	double openS = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
	printf("app: %s\nformat: %s\nfiles: %d  slices: %llu  headers read in %.2f s\n", w3_inno_app_name(in), w3_inno_version(in), w3_inno_file_count(in), (unsigned long long)w3_inno_slice_count(in), openS);
	if (*w3_inno_warnings(in)) printf("warnings:\n%s", w3_inno_warnings(in));
	uint64_t total = 0; int multi = 0;
	for (int i = 0; i < w3_inno_file_count(in); i++) { W3InnoFile f; w3_inno_file(in, i, &f); total += f.size; if (f.parts > 1) multi++; if (i < 8) printf("  %10llu  %s  parts=%d sum=%d\n", (unsigned long long)f.size, f.path, f.parts, f.checksumType); }
	printf("  ... %.1f MB in all, %d split files\n", total / 1048576.0, multi);
	if (argc >= 4) {
		std::vector<int32_t> pick; for (int i = 0; i < w3_inno_file_count(in); i++) { W3InnoFile f; w3_inno_file(in, i, &f); if (!strcmp(argv[3], "all") || strstr(f.path, argv[3])) pick.push_back(i); }
		t0 = std::chrono::steady_clock::now();
		int32_t n = w3_inno_extract(in, pick.data(), int32_t(pick.size()), argv[2], progress, nullptr);
		double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
		if (n < 0) { printf("FAIL extract: %s\n", w3_inno_error()); return 1; }
		printf("extracted %d of %zu chosen files in %.1f s, every checksum matched\n", n, pick.size(), s);
	}
	w3_inno_close(in); return 0;
}
