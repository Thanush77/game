// Altered for HALLOW's W3Import (replaces innoextract's block.cpp, which is built on Boost.Iostreams): a setup header
// block is read whole, its 4096-byte sub-blocks checked by CRC32, and decompressed into memory (LZMA1 with the LZMA SDK,
// or zlib). The format follows innoextract's description.
#include "stream/block.hpp"
#include "setup/version.hpp"
#include "crypto/crc32.hpp"
#include "util/load.hpp"
#include <sstream>
#include <vector>
#include <zlib.h>
extern "C" {
#include "LzmaDec.h"
}
namespace stream {
namespace {
void *lzAlloc(ISzAllocPtr, size_t n) { return ::operator new(n); }
void lzFree(ISzAllocPtr, void *p) { ::operator delete(p); }
const ISzAlloc lzAllocator = { lzAlloc, lzFree };
}
// Inno Setup's LZMA1 stream: 5 property bytes, then raw LZMA data without a size (it ends with the input).
std::string inno_lzma1_decode(const std::string & in) {
	if (in.size() < 5) throw block_error("lzma: no properties");
	CLzmaDec dec; LzmaDec_Construct(&dec);
	if (LzmaDec_Allocate(&dec, reinterpret_cast<const Byte *>(in.data()), LZMA_PROPS_SIZE, &lzAllocator) != SZ_OK) throw block_error("lzma: bad properties");
	LzmaDec_Init(&dec);
	std::string out; std::vector<Byte> buf(1 << 16); size_t pos = 5;
	for (;;) {
		SizeT outLen = buf.size(), inLen = in.size() - pos; ELzmaStatus st;
		SRes r = LzmaDec_DecodeToBuf(&dec, buf.data(), &outLen, reinterpret_cast<const Byte *>(in.data()) + pos, &inLen, LZMA_FINISH_ANY, &st);
		pos += inLen; out.append(reinterpret_cast<const char *>(buf.data()), outLen);
		if (r != SZ_OK) { LzmaDec_Free(&dec, &lzAllocator); throw block_error("lzma: corrupted data"); }
		if (st == LZMA_STATUS_FINISHED_WITH_MARK || (inLen == 0 && outLen == 0)) break;
	}
	LzmaDec_Free(&dec, &lzAllocator);
	return out;
}
block_reader::pointer block_reader::get(std::istream & base, const setup::version & version) {
	boost::uint32_t expected = util::load<boost::uint32_t>(base);
	crypto::crc32 actual; actual.init();
	boost::uint32_t stored_size; int compression;               // 0 stored, 1 zlib, 2 lzma1
	if (version >= INNO_VERSION(4, 0, 9)) {
		stored_size = actual.load<boost::uint32_t>(base); boost::uint8_t compressed = actual.load<boost::uint8_t>(base);
		compression = compressed ? (version >= INNO_VERSION(4, 1, 6) ? 2 : 1) : 0;
	} else {
		boost::uint32_t csize = actual.load<boost::uint32_t>(base), usize = actual.load<boost::uint32_t>(base);
		if (csize == boost::uint32_t(-1)) { stored_size = usize; compression = 0; } else { stored_size = csize; compression = 1; }
		stored_size += boost::uint32_t((boost::uint64_t(stored_size) + 4095) / 4096 * 4);
	}
	if (base.fail() || actual.finalize() != expected) throw block_error("block header CRC32 mismatch");
	std::string raw(stored_size, '\0');
	if (!base.read(&raw[0], std::streamsize(stored_size))) throw block_error("unexpected block end");
	std::string data; data.reserve(stored_size);
	for (size_t p = 0; p < raw.size(); ) {                       // [CRC32][up to 4096 bytes] ...
		if (raw.size() - p < 5) throw block_error("unexpected block end");
		boost::uint32_t crc = util::little_endian::load<boost::uint32_t>(raw.data() + p); p += 4;
		size_t n = std::min<size_t>(4096, raw.size() - p);
		crypto::crc32 c; c.init(); c.update(raw.data() + p, n);
		if (c.finalize() != crc) throw block_error("block CRC32 mismatch");
		data.append(raw, p, n); p += n;
	}
	std::string out;
	if (compression == 0) out.swap(data);
	else if (compression == 2) out = inno_lzma1_decode(data);
	else {
		z_stream z = {}; inflateInit(&z); z.next_in = reinterpret_cast<Bytef *>(&data[0]); z.avail_in = uInt(data.size());
		std::vector<char> buf(1 << 16); int r;
		do { z.next_out = reinterpret_cast<Bytef *>(buf.data()); z.avail_out = uInt(buf.size()); r = inflate(&z, Z_NO_FLUSH); out.append(buf.data(), buf.size() - z.avail_out); }
		while (r == Z_OK);
		inflateEnd(&z); if (r != Z_STREAM_END) throw block_error("zlib: corrupted block");
	}
	std::unique_ptr<std::istringstream> s(new std::istringstream(out));
	s->exceptions(std::ios_base::badbit | std::ios_base::failbit);
	return pointer(s.release());
}
}
