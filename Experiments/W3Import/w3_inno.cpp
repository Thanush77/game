// W3Import: Inno Setup / GOG installer extraction without Boost (see w3_inno.h).
// The header readers are innoextract's (ThirdParty/innoextract). The data path below is written for this project from
// innoextract's description of the format (stream/slice.cpp, stream/chunk.cpp, stream/exefilter.hpp,
// cli/goggalaxy.cpp): slices "idska32\x1a" + size, chunks "zlb\x1a" + compressed data, the CALL/JMP address filters, and
// GOG Galaxy files split into deflated parts.
#include "w3_inno.h"
#include "loader/offsets.hpp"
#include "setup/info.hpp"
#include "setup/data.hpp"
#include "setup/file.hpp"
#include "setup/header.hpp"
#include "setup/version.hpp"
#include "crypto/hasher.hpp"
#include "util/log.hpp"
#include <zlib.h>
extern "C" {
#include "LzmaDec.h"
#include "Lzma2Dec.h"
}
#if W3_HAVE_BZIP2
#include <bzlib.h>
#endif
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
#include <dirent.h>
#include <sys/stat.h>
#include <strings.h>

namespace {

thread_local std::string lastError;

struct fail : std::runtime_error { explicit fail(const std::string & m) : std::runtime_error(m) { } };

std::string dirOf(const std::string & p) { size_t s = p.find_last_of('/'); return s == std::string::npos ? "." : p.substr(0, s); }
std::string stemOf(const std::string & p) { size_t s = p.find_last_of('/'); std::string f = s == std::string::npos ? p : p.substr(s + 1); size_t d = f.find_last_of('.'); return d == std::string::npos ? f : f.substr(0, d); }
bool exists(const std::string & p) { struct stat st; return stat(p.c_str(), &st) == 0 && S_ISREG(st.st_mode); }

// A file in a directory whose name matches case-insensitively (installers are made on Windows).
std::string findInsensitive(const std::string & dir, const std::string & name) {
	if (exists(dir + "/" + name)) return dir + "/" + name;
	std::string hit; if (DIR * d = opendir(dir.c_str())) { while (dirent * e = readdir(d)) if (strcasecmp(e->d_name, name.c_str()) == 0) { hit = dir + "/" + e->d_name; break; } closedir(d); }
	return hit;
}

// ---- slices: the installer's data, either inside setup.exe after data_offset or in NAME-1.bin, NAME-2.bin ...
class Slices {
public:
	Slices(const std::string & exe, boost::uint32_t dataOffset, std::string base1, std::string base2, size_t perDisk)
		: exePath(exe), dataOffset(dataOffset), base1(std::move(base1)), base2(std::move(base2)), perDisk(perDisk ? perDisk : 1) { }
	W3InnoSliceEvent events = nullptr; void * eventUser = nullptr;
	~Slices() { if (f) fclose(f); }
	void seek(boost::uint32_t slice, boost::uint64_t offset) { open(slice); if (dataOffset + offset > sliceSize) throw fail("chunk starts past the end of its slice"); fseeko(f, off_t(dataOffset + offset), SEEK_SET); pos = dataOffset + offset; }
	size_t read(char * out, size_t n) {
		size_t done = 0;
		while (done < n) {
			if (pos >= sliceSize) { if (dataOffset) break; open(current + 1); fseeko(f, off_t(pos), SEEK_SET); }
			size_t want = size_t(std::min<boost::uint64_t>(n - done, sliceSize - pos));
			size_t got = fread(out + done, 1, want, f); if (got == 0) break;
			done += got; pos += got;
		}
		return done;
	}
	size_t slicesFound() const { return found; }
	std::string name(boost::uint32_t slice, const std::string & base) const {
		std::ostringstream o; o << base << '-';
		if (perDisk == 1) o << (slice + 1); else o << (slice / perDisk + 1) << char('a' + slice % perDisk);
		o << ".bin"; return o.str();
	}
private:
	void open(boost::uint32_t slice) {
		if (f && slice == current) return;
		if (dataOffset) {                                         // single-file installer: one "slice", the exe itself
			if (slice != 0) throw fail("data runs past the end of the installer");
			if (!f) { f = fopen(exePath.c_str(), "rb"); if (!f) throw fail("cannot open " + exePath); fseeko(f, 0, SEEK_END); sliceSize = boost::uint64_t(ftello(f)); }
			current = 0; return;
		}
		if (events && !events(slice, 0, eventUser)) throw fail("stopped: installer part " + std::to_string(slice + 1) + " is not there");
		std::string dir = dirOf(exePath), path = findInsensitive(dir, name(slice, base1));
		if (path.empty() && !base2.empty()) path = findInsensitive(dir, name(slice, base2));
		if (path.empty()) throw fail("missing installer part " + name(slice, base1) + " (put every .bin file next to the .exe)");
		if (f) fclose(f);
		f = fopen(path.c_str(), "rb"); if (!f) throw fail("cannot open " + path);
		char magic[8]; boost::uint32_t size = 0; unsigned char sz[4];
		if (fread(magic, 1, 8, f) != 8 || (memcmp(magic, "idska32\x1a", 8) != 0 && memcmp(magic, "idska16\x1a", 8) != 0)) throw fail(path + " is not an Inno Setup slice (maybe an older GOG RAR part, not supported)");
		if (fread(sz, 1, 4, f) != 4) throw fail(path + ": short slice header");
		size = boost::uint32_t(sz[0]) | boost::uint32_t(sz[1]) << 8 | boost::uint32_t(sz[2]) << 16 | boost::uint32_t(sz[3]) << 24;
		fseeko(f, 0, SEEK_END); boost::uint64_t fileSize = boost::uint64_t(ftello(f));
		if (size > fileSize || size < 12) throw fail(path + ": bad slice size");
		sliceSize = size; current = slice; pos = 12; found = std::max<size_t>(found, slice + 1);
	}
	std::string exePath; boost::uint32_t dataOffset; std::string base1, base2; size_t perDisk;
	FILE * f = nullptr; boost::uint32_t current = 0; boost::uint64_t sliceSize = 0, pos = 0; size_t found = 0;
};

void * lzAlloc(ISzAllocPtr, size_t n) { return ::operator new(n); }
void lzFree(ISzAllocPtr, void * p) { ::operator delete(p); }
const ISzAlloc lzAllocator = { lzAlloc, lzFree };

// ---- one compressed chunk, read as a stream of its decompressed bytes
class Chunk {
public:
	Chunk(Slices & s, const stream::chunk & c) : slices(s), left(c.size), method(c.compression) {
		if (c.encryption != stream::Plaintext) throw fail("encrypted installer data is not supported");
		slices.seek(c.first_slice, c.offset);
		char magic[4]; if (slices.read(magic, 4) != 4 || memcmp(magic, "zlb\x1a", 4) != 0) throw fail("bad chunk marker");
		if (method == stream::LZMA1) {
			unsigned char props[5]; if (raw(reinterpret_cast<char *>(props), 5) != 5) throw fail("lzma1: short properties");
			LzmaDec_Construct(&l1); if (LzmaDec_Allocate(&l1, props, 5, &lzAllocator) != SZ_OK) throw fail("lzma1: bad properties"); LzmaDec_Init(&l1); ready = true;
		} else if (method == stream::LZMA2) {
			unsigned char prop; if (raw(reinterpret_cast<char *>(&prop), 1) != 1) throw fail("lzma2: short properties");
			Lzma2Dec_Construct(&l2); if (Lzma2Dec_Allocate(&l2, prop, &lzAllocator) != SZ_OK) throw fail("lzma2: bad properties"); Lzma2Dec_Init(&l2); ready = true;
		} else if (method == stream::Zlib) {
			memset(&z, 0, sizeof z); if (inflateInit(&z) != Z_OK) throw fail("zlib: init"); ready = true;
		} else if (method == stream::BZip2) {
#if W3_HAVE_BZIP2
			memset(&bz, 0, sizeof bz); if (BZ2_bzDecompressInit(&bz, 0, 0) != BZ_OK) throw fail("bzip2: init"); ready = true;
#else
			throw fail("bzip2 installer data is not supported in this build");
#endif
		} else if (method != stream::Stored) throw fail("unknown chunk compression");
		in.resize(1 << 18);
	}
	~Chunk() {
		if (!ready) return;
		if (method == stream::LZMA1) LzmaDec_Free(&l1, &lzAllocator); else if (method == stream::LZMA2) Lzma2Dec_Free(&l2, &lzAllocator); else if (method == stream::Zlib) inflateEnd(&z);
#if W3_HAVE_BZIP2
		else if (method == stream::BZip2) BZ2_bzDecompressEnd(&bz);
#endif
	}
	// Up to n decompressed bytes; 0 at the end of the chunk.
	size_t read(char * out, size_t n) {
		if (method == stream::Stored) return raw(out, n);
		size_t done = 0;
		while (done < n && !finished) {
			if (inPos == inLen) { inLen = raw(in.data(), in.size()); inPos = 0; }
			const bool noMore = inLen == 0;
			size_t inAvail = inLen - inPos, outAvail = n - done;
			if (method == stream::LZMA1 || method == stream::LZMA2) {
				SizeT ol = outAvail, il = inAvail; ELzmaStatus st;
				SRes r = method == stream::LZMA1 ? LzmaDec_DecodeToBuf(&l1, reinterpret_cast<Byte *>(out + done), &ol, reinterpret_cast<const Byte *>(in.data() + inPos), &il, LZMA_FINISH_ANY, &st)
				                                  : Lzma2Dec_DecodeToBuf(&l2, reinterpret_cast<Byte *>(out + done), &ol, reinterpret_cast<const Byte *>(in.data() + inPos), &il, LZMA_FINISH_ANY, &st);
				if (r != SZ_OK) throw fail("lzma: corrupted installer data");
				inPos += il; done += ol;
				if (st == LZMA_STATUS_FINISHED_WITH_MARK) finished = true;
				else if (ol == 0 && il == 0) { if (noMore) finished = true; else if (inPos == inLen) continue; else throw fail("lzma: stalled"); }
			} else if (method == stream::Zlib) {
				z.next_in = reinterpret_cast<Bytef *>(in.data() + inPos); z.avail_in = uInt(inAvail); z.next_out = reinterpret_cast<Bytef *>(out + done); z.avail_out = uInt(outAvail);
				int r = inflate(&z, Z_NO_FLUSH);
				inPos += inAvail - z.avail_in; done += outAvail - z.avail_out;
				if (r == Z_STREAM_END) finished = true; else if (r != Z_OK && r != Z_BUF_ERROR) throw fail("zlib: corrupted installer data");
				else if (noMore && z.avail_out == outAvail) finished = true;
			}
#if W3_HAVE_BZIP2
			else {
				bz.next_in = in.data() + inPos; bz.avail_in = unsigned(inAvail); bz.next_out = out + done; bz.avail_out = unsigned(outAvail);
				int r = BZ2_bzDecompress(&bz);
				inPos += inAvail - bz.avail_in; done += outAvail - bz.avail_out;
				if (r == BZ_STREAM_END) finished = true; else if (r != BZ_OK) throw fail("bzip2: corrupted installer data");
				else if (noMore && bz.avail_out == outAvail) finished = true;
			}
#endif
		}
		return done;
	}
	void skip(boost::uint64_t n) { std::vector<char> b(1 << 16); while (n) { size_t k = read(b.data(), size_t(std::min<boost::uint64_t>(n, b.size()))); if (!k) throw fail("chunk ends early"); n -= k; } }
private:
	size_t raw(char * out, size_t n) { size_t k = slices.read(out, size_t(std::min<boost::uint64_t>(n, left))); left -= k; return k; }
	Slices & slices; boost::uint64_t left; stream::compression_method method;
	std::vector<char> in; size_t inPos = 0, inLen = 0; bool finished = false, ready = false;
	CLzmaDec l1; CLzma2Dec l2; z_stream z;
#if W3_HAVE_BZIP2
	bz_stream bz;
#endif
};

// ---- Inno Setup's CALL/JMP address filters for .exe and .dll files, undone byte by byte (state kept between buffers)
struct ExeFilter {
	stream::compression_filter kind = stream::NoFilter;
	// 4108
	boost::uint32_t addr = 0, addrOffset = 5; int addrLeft = 0;
	// 5200 / 5309
	boost::uint32_t offset = 0; int need = 0; unsigned char buf[4] = {0, 0, 0, 0};
	void run(const char * src, size_t n, std::string & out) {
		out.clear(); out.reserve(n + 4);
		if (kind == stream::NoFilter || kind == stream::ZlibFilter) { out.assign(src, n); return; }
		for (size_t i = 0; i < n; i++) {
			unsigned char b = (unsigned char)src[i];
			if (kind == stream::InstructionFilter4108) {
				if (addrLeft == 0) { if (b == 0xe8 || b == 0xe9) { addr = ~addrOffset + 1; addrLeft = 4; } }
				else { addr += b; b = (unsigned char)addr; addr >>= 8; addrLeft--; }
				addrOffset++; out += char(b); continue;
			}
			offset++;
			if (need == 0) {
				out += char(b);
				if ((b == 0xe8 || b == 0xe9) && 0x10000 - ((offset - 1) % 0x10000) >= 5) need = 4;
				continue;
			}
			buf[4 - need] = b; need--;
			if (need) continue;
			if (buf[3] == 0x00 || buf[3] == 0xff) {
				boost::uint32_t a = offset & 0xffffff, rel = boost::uint32_t(buf[0]) | boost::uint32_t(buf[1]) << 8 | boost::uint32_t(buf[2]) << 16;
				rel -= a; buf[0] = (unsigned char)rel; buf[1] = (unsigned char)(rel >> 8); buf[2] = (unsigned char)(rel >> 16);
				if (kind == stream::InstructionFilter5309 && (rel & 0x800000)) buf[3] = (unsigned char)~buf[3];
			}
			out.append(reinterpret_cast<char *>(buf), 4);
		}
	}
	void finish(std::string & out) { out.clear(); if (need) { out.append(reinterpret_cast<char *>(buf), size_t(4 - need)); need = 0; } }
};

// ---- GOG Galaxy installers: big files are split into deflated parts (innoextract cli/goggalaxy.cpp describes how)
std::vector<std::string> functionCall(const std::string & code, const std::string & name) {
	std::vector<std::string> args; const char * ws = " \t\r\n"; const char * sep = " \t\r\n(),'";
	size_t s = code.find_first_not_of(ws); if (s == std::string::npos) return args;
	size_t e = code.find_first_of(sep, s); if (e == std::string::npos) return args;
	size_t par = code.find_first_not_of(ws, e); if (par == std::string::npos || code[par] != '(') return args;
	if (code.compare(s, e - s, name) != 0 || e - s != name.size()) return args;
	size_t p = par + 1;
	for (;;) {
		p = code.find_first_not_of(ws, p); if (p == std::string::npos) return args;
		args.emplace_back();
		if (code[p] == '\'') {
			p++;
			for (;;) { size_t q = code.find('\'', p); if (q == std::string::npos) return args; args.back() += code.substr(p, q - p); p = q + 1; if (p < code.size() && code[p] == '\'') { args.back() += '\''; p++; } else break; }
		} else { size_t q = code.find_first_of(sep, p); if (q == std::string::npos) return args; args.back() = code.substr(p, q - p); p = q; }
		p = code.find_first_not_of(ws, p); if (p == std::string::npos) return args;
		if (code[p] == ')') break; if (code[p] != ',') return args; p++;
	}
	return args;
}
int hexValue(char c) { if (c >= '0' && c <= '9') return c - '0'; if (c >= 'a' && c <= 'f') return c - 'a' + 10; if (c >= 'A' && c <= 'F') return c - 'A' + 10; return -1; }
crypto::checksum md5From(const std::string & s) {
	crypto::checksum c; c.type = crypto::MD5; if (s.size() != 32) { c.type = crypto::None; return c; }
	for (size_t i = 0; i < 16; i++) { int a = hexValue(s[2 * i]), b = hexValue(s[2 * i + 1]); if (a < 0 || b < 0) { c.type = crypto::None; return c; } c.md5[i] = char(a << 4 | b); }
	return c;
}
bool icontains(const std::string & s, const char * t) { std::string a = s, b = t; for (auto & c : a) c = char(tolower((unsigned char)c)); for (auto & c : b) c = char(tolower((unsigned char)c)); return a.find(b) != std::string::npos; }

std::string cleanPath(std::string p) {                         // "{app}\bin\x.exe" -> "app/bin/x.exe"; never leaves the output folder
	for (auto & c : p) if (c == '\\') c = '/';
	std::string out; std::stringstream ss(p); std::string part;
	while (std::getline(ss, part, '/')) {
		if (part.empty() || part == "." || part == "..") continue;
		if (part.size() > 2 && part.front() == '{' && part.back() == '}') part = part.substr(1, part.size() - 2);
		if (!out.empty()) out += '/'; out += part;
	}
	return out;
}
void makeDirs(const std::string & path) { for (size_t i = 1; i < path.size(); i++) if (path[i] == '/') { std::string d = path.substr(0, i); mkdir(d.c_str(), 0755); } }

int checksumKind(crypto::checksum_type t) { switch (t) { case crypto::Adler32: return 1; case crypto::CRC32: return 2; case crypto::MD5: return 3; case crypto::SHA1: return 4; case crypto::SHA256: return 5; default: return 0; } }

} // namespace

struct W3Installer {
	std::string path, versionText, warnings;
	setup::info info;
	loader::offsets offsets;
	struct Out { std::string path; boost::uint64_t size; std::vector<boost::uint32_t> locations; crypto::checksum checksum; };
	std::vector<Out> files;
	W3InnoSliceEvent events = nullptr; void * eventUser = nullptr;
};

extern "C" {

const char * w3_inno_error(void) { return lastError.c_str(); }

W3Installer * w3_inno_open(const char * setupPath) {
	try {
		std::unique_ptr<W3Installer> in(new W3Installer()); in->path = setupPath;
		std::ifstream is(setupPath, std::ios_base::in | std::ios_base::binary);
		if (!is) throw fail(std::string("cannot open ") + setupPath);
		in->offsets.load(is);
		is.clear(); is.seekg(in->offsets.header_offset);
		logger::messages.clear();
		in->info.load(is, setup::info::Files | setup::info::DataEntries | setup::info::NoUnknownVersion);
		std::ostringstream v; v << in->info.version.value; in->versionText = "Inno Setup data " + std::to_string((in->info.version.value >> 24) & 255) + "." + std::to_string((in->info.version.value >> 16) & 255) + "." + std::to_string((in->info.version.value >> 8) & 255) + (in->info.version.is_unicode() ? " (unicode)" : "");
		for (auto & m : logger::messages) in->warnings += m + "\n";
		const setup::header & h = in->info.header;
		bool gog = icontains(h.app_publisher, "GOG.com") || icontains(h.app_publisher_url, "www.gog.com") || icontains(h.app_support_url, "www.gog.com") || icontains(h.app_updates_url, "www.gog.com");
		// files, with GOG Galaxy parts gathered under their first entry
		W3Installer::Out * start = nullptr; size_t partsLeft = 0;
		for (const setup::file_entry & f : in->info.files) {
			if (f.location == boost::uint32_t(-1) || f.location >= in->info.data_entries.size()) continue;   // nothing stored for it
			std::vector<std::string> head = gog ? functionCall(f.before_install, "before_install") : std::vector<std::string>();
			if (gog && head.empty()) head = functionCall(f.before_install, "before_install_dependency");
			std::vector<std::string> part = gog ? functionCall(f.after_install, "after_install") : std::vector<std::string>();
			if (gog && part.empty()) part = functionCall(f.after_install, "after_install_dependency");
			setup::data_entry & d = in->info.data_entries[f.location];
			if (!head.empty()) {
				W3Installer::Out o; o.path = cleanPath(head.size() >= 2 && !head[1].empty() ? head[1] : f.destination); o.size = 0; o.checksum = md5From(head[0]);
				in->files.push_back(o); start = &in->files.back(); partsLeft = head.size() >= 3 ? std::max<size_t>(1, std::strtoull(head[2].c_str(), nullptr, 10)) : 1;
			}
			if (!part.empty() && start && partsLeft) {
				if (part.size() < 3) throw fail("GOG part without sizes: " + f.destination);
				d.uncompressed_size = std::strtoull(part[2].c_str(), nullptr, 10); d.file.filter = stream::ZlibFilter;
				start->locations.push_back(f.location); start->size += d.uncompressed_size;
				if (--partsLeft == 0) start = nullptr;
				continue;
			}
			if (!head.empty()) { start->locations.push_back(f.location); start->size = d.file.size; start = nullptr; partsLeft = 0; continue; }   // a head without parts: plain data
			W3Installer::Out o; o.path = cleanPath(f.destination); o.size = d.file.size; o.locations.push_back(f.location); o.checksum.type = crypto::None;
			in->files.push_back(o);
		}
		// a GOG file whose parts never all appeared is incomplete: drop it rather than write a broken file
		in->files.erase(std::remove_if(in->files.begin(), in->files.end(), [](const W3Installer::Out & o) { return o.locations.empty(); }), in->files.end());
		return in.release();
	} catch (const std::exception & e) { lastError = e.what(); return nullptr; }
}

const char * w3_inno_version(const W3Installer * in) { return in ? in->versionText.c_str() : ""; }
const char * w3_inno_app_name(const W3Installer * in) { return in ? in->info.header.app_name.c_str() : ""; }
const char * w3_inno_warnings(const W3Installer * in) { return in ? in->warnings.c_str() : ""; }
int32_t w3_inno_file_count(const W3Installer * in) { return in ? int32_t(in->files.size()) : 0; }
uint64_t w3_inno_slice_count(const W3Installer * in) {
	if (!in) return 0; boost::uint32_t m = 0; for (const auto & d : in->info.data_entries) m = std::max(m, d.chunk.last_slice + 1); return m;
}
int32_t w3_inno_file(const W3Installer * in, int32_t i, W3InnoFile * out) {
	if (!in || i < 0 || i >= int32_t(in->files.size())) return 0;
	const auto & f = in->files[size_t(i)]; memset(out, 0, sizeof *out);
	snprintf(out->path, sizeof out->path, "%s", f.path.c_str()); out->size = f.size; out->parts = int32_t(f.locations.size());
	out->checksumType = f.checksum.type != crypto::None ? checksumKind(f.checksum.type) : checksumKind(in->info.data_entries[f.locations[0]].file.checksum.type);
	return 1;
}

int32_t w3_inno_slices_for(const W3Installer * in, const int32_t * indices, int32_t count, uint32_t * out, int32_t capacity) {
	if (!in) return 0; std::vector<uint32_t> s;
	for (int32_t k = 0; k < count; k++) {
		if (indices[k] < 0 || size_t(indices[k]) >= in->files.size()) continue;
		for (boost::uint32_t loc : in->files[size_t(indices[k])].locations) { const stream::chunk & c = in->info.data_entries[loc].chunk; for (boost::uint32_t i = c.first_slice; i <= c.last_slice; i++) s.push_back(i); }
	}
	std::sort(s.begin(), s.end()); s.erase(std::unique(s.begin(), s.end()), s.end());
	for (size_t i = 0; i < s.size() && int32_t(i) < capacity; i++) out[i] = s[i];
	return int32_t(s.size());
}

int32_t w3_inno_slice_name(const W3Installer * in, uint32_t slice, char * out, int32_t capacity) {
	if (!in || capacity <= 0) return 0;
	if (in->offsets.data_offset) { out[0] = 0; return 1; }
	std::string base2 = in->info.header.base_filename; for (auto & c : base2) if (c == '/' || c == '\\') c = '_';
	Slices names(in->path, 0, stemOf(in->path), base2, in->info.header.slices_per_disk);
	snprintf(out, size_t(capacity), "%s", names.name(slice, stemOf(in->path)).c_str()); return 1;
}

int32_t w3_inno_extract(W3Installer * in, const int32_t * indices, int32_t count, const char * outDir, W3InnoProgress progress, void * user) {
	int32_t written = 0;
	try {
		if (!in) throw fail("no installer");
		// what to write: per data location, the outputs (file, offset in it) it goes to
		struct Target { size_t file; boost::uint64_t at; };
		std::map<boost::uint32_t, std::vector<Target>> wanted; boost::uint64_t total = 0;
		std::vector<std::string> paths(in->files.size()); std::vector<int> partsLeft(in->files.size(), 0);
		for (int32_t k = 0; k < count; k++) {
			if (indices[k] < 0 || size_t(indices[k]) >= in->files.size()) throw fail("no such file index");
			size_t fi = size_t(indices[k]); const auto & f = in->files[fi]; boost::uint64_t at = 0;
			paths[fi] = std::string(outDir) + "/" + f.path; makeDirs(paths[fi]);
			FILE * o = fopen(paths[fi].c_str(), "wb"); if (!o) throw fail("cannot write " + paths[fi]); fclose(o);
			for (boost::uint32_t loc : f.locations) { wanted[loc].push_back(Target{fi, at}); at += in->info.data_entries[loc].uncompressed_size; }
			partsLeft[fi] = int(f.locations.size()); total += f.size;
		}
		// each chunk once, its pieces in order
		std::map<stream::chunk, std::vector<boost::uint32_t>> byChunk;
		for (auto & w : wanted) byChunk[in->info.data_entries[w.first].chunk].push_back(w.first);
		const setup::header & h = in->info.header;
		std::string base2 = h.base_filename; for (auto & c : base2) if (c == '/' || c == '\\') c = '_';
		Slices slices(in->path, in->offsets.data_offset, stemOf(in->path), base2, h.slices_per_disk);
		slices.events = in->offsets.data_offset ? nullptr : in->events; slices.eventUser = in->eventUser;
		// a part is finished once every later chunk starts after it (chunks come in order of their first part)
		boost::uint32_t released = 0;
		auto release = [&](boost::uint32_t upTo) { if (!slices.events) return; while (released < upTo) { slices.events(released, 1, slices.eventUser); released++; } };
		boost::uint64_t done = 0; std::vector<char> buf(1 << 20); std::string filtered, inflated;
		for (auto & c : byChunk) {
			// pieces with the same place, size and filter are one piece of data shared by several files (stored once)
			std::map<stream::file, std::vector<boost::uint32_t>> pieces;
			for (boost::uint32_t loc : c.second) pieces[in->info.data_entries[loc].file].push_back(loc);
			release(c.first.first_slice);
			Chunk chunk(slices, c.first); boost::uint64_t pos = 0;
			for (auto & piece : pieces) {
				const boost::uint32_t loc = piece.second[0];
				const setup::data_entry & d = in->info.data_entries[loc];
				if (d.file.offset < pos) throw fail("overlapping pieces in one chunk are not supported");
				chunk.skip(d.file.offset - pos); pos = d.file.offset;
				ExeFilter filter; filter.kind = d.file.filter;
				crypto::hasher sum(d.file.checksum.type == crypto::None ? crypto::CRC32 : d.file.checksum.type);
				const bool deflated = d.file.filter == stream::ZlibFilter;
				z_stream z; memset(&z, 0, sizeof z); if (deflated && inflateInit(&z) != Z_OK) throw fail("zlib: init");
				std::vector<Target> targets; for (boost::uint32_t l : piece.second) for (const Target & t : wanted[l]) targets.push_back(t);
				std::vector<FILE *> outs; for (const Target & t : targets) { FILE * o = fopen(paths[t.file].c_str(), "r+b"); if (!o) throw fail("cannot write " + paths[t.file]); fseeko(o, off_t(t.at), SEEK_SET); outs.push_back(o); }
				auto emit = [&](const char * p, size_t n) {
					for (FILE * o : outs) if (fwrite(p, 1, n, o) != n) throw fail("disk full while writing " + in->files[targets[0].file].path);
					done += n; if (progress && !progress(done, total, in->files[targets[0].file].path.c_str(), user)) throw fail("stopped");
				};
				auto deliver = [&](const std::string & data) {           // after the address filter: checksum, then (GOG parts) inflate
					if (data.empty()) return;
					sum.update(data.data(), data.size());
					if (!deflated) { emit(data.data(), data.size()); return; }
					z.next_in = reinterpret_cast<Bytef *>(const_cast<char *>(data.data())); z.avail_in = uInt(data.size());
					while (z.avail_in) { inflated.resize(1 << 20); z.next_out = reinterpret_cast<Bytef *>(&inflated[0]); z.avail_out = uInt(inflated.size());
						int r = inflate(&z, Z_NO_FLUSH); if (r != Z_OK && r != Z_STREAM_END && r != Z_BUF_ERROR) throw fail("zlib: corrupted GOG part");
						emit(inflated.data(), inflated.size() - z.avail_out); if (r == Z_STREAM_END) break; }
				};
				boost::uint64_t left = d.file.size;
				while (left) { size_t k = chunk.read(buf.data(), size_t(std::min<boost::uint64_t>(left, buf.size()))); if (!k) throw fail("installer data ends early"); left -= k; pos += k; filter.run(buf.data(), k, filtered); deliver(filtered); }
				filter.finish(filtered); deliver(filtered);
				if (deflated) inflateEnd(&z);
				for (FILE * o : outs) fclose(o);
				if (d.file.checksum.type != crypto::None && !(sum.finalize() == d.file.checksum)) throw fail("checksum mismatch in " + in->files[targets[0].file].path + " (damaged download?)");
				for (const Target & t : targets) if (--partsLeft[t.file] == 0) {
					const auto & f = in->files[t.file];
					if (f.checksum.type != crypto::None) {                // GOG: the whole file's MD5, read back
						crypto::hasher whole(f.checksum.type); FILE * r = fopen(paths[t.file].c_str(), "rb"); size_t n;
						if (!r) throw fail("cannot read back " + paths[t.file]);
						while ((n = fread(buf.data(), 1, buf.size(), r)) > 0) whole.update(buf.data(), n); fclose(r);
						if (!(whole.finalize() == f.checksum)) throw fail("checksum mismatch in " + f.path + " (damaged download?)");
					}
					written++;
				}
			}
		}
		if (!byChunk.empty()) { boost::uint32_t last = 0; for (auto & c : byChunk) last = std::max(last, c.first.last_slice); release(last + 1); }
		return written;
	} catch (const std::exception & e) { lastError = e.what(); return -1; }
}

void w3_inno_set_slice_events(W3Installer * in, W3InnoSliceEvent events, void * user) { if (in) { in->events = events; in->eventUser = user; } }

void w3_inno_close(W3Installer * in) { delete in; }

} // extern "C"
