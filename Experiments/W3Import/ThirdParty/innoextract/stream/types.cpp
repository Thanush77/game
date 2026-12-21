// Altered for HALLOW's W3Import: the comparison operators of innoextract's stream/chunk.cpp and stream/file.cpp.
#include "stream/chunk.hpp"
#include "stream/file.hpp"
namespace stream {
bool chunk::operator<(const chunk & o) const {
	if (first_slice != o.first_slice) return first_slice < o.first_slice;
	if (sort_offset != o.sort_offset) return sort_offset < o.sort_offset;
	if (size != o.size) return size < o.size;
	if (compression != o.compression) return compression < o.compression;
	if (encryption != o.encryption) return encryption < o.encryption;
	return false;
}
bool chunk::operator==(const chunk & o) const {
	return first_slice == o.first_slice && sort_offset == o.sort_offset && size == o.size && compression == o.compression && encryption == o.encryption;
}
}
namespace stream {
bool file::operator<(const file & o) const {
	if (offset != o.offset) return offset < o.offset;
	if (size != o.size) return size < o.size;
	if (filter != o.filter) return filter < o.filter;
	return false;
}
bool file::operator==(const file & o) const { return offset == o.offset && size == o.size && filter == o.filter; }
}
// The names innoextract's stream/chunk.cpp gives these enums (used by setup/header.cpp's stored-enum reader).
NAMES(stream::compression_method, "Compression Method", "stored", "zlib", "bzip2", "lzma1", "lzma2", "unknown")
NAMES(stream::encryption_method, "Encryption Method", "plaintext", "rc4 + md5", "rc4 + sha1", "xchacha20")
