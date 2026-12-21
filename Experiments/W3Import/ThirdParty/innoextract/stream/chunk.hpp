// Altered for HALLOW's W3Import: the data types only; reading chunks is done by w3_inno.cpp without Boost.Iostreams.
#ifndef INNOEXTRACT_STREAM_CHUNK_HPP
#define INNOEXTRACT_STREAM_CHUNK_HPP
#include <stddef.h>
#include <ios>
#include <string>
#include <boost/cstdint.hpp>
#include "util/enum.hpp"
namespace stream {
struct chunk_error : public std::ios_base::failure { explicit chunk_error(const std::string & msg) : std::ios_base::failure(msg) { } };
enum compression_method { Stored, Zlib, BZip2, LZMA1, LZMA2, UnknownCompression };
enum encryption_method { Plaintext, ARC4_MD5, ARC4_SHA1, XChaCha20 };
struct chunk {
	boost::uint32_t first_slice, last_slice, sort_offset, offset; boost::uint64_t size;
	compression_method compression; encryption_method encryption;
	bool operator<(const chunk & o) const;
	bool operator==(const chunk & o) const;
};
}
NAMED_ENUM(stream::compression_method)
NAMED_ENUM(stream::encryption_method)
#endif
