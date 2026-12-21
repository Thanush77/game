// Altered for HALLOW's W3Import: the data types only; see chunk.hpp.
#ifndef INNOEXTRACT_STREAM_FILE_HPP
#define INNOEXTRACT_STREAM_FILE_HPP
#include <istream>
#include "crypto/checksum.hpp"
namespace stream {
enum compression_filter { NoFilter, InstructionFilter4108, InstructionFilter5200, InstructionFilter5309, ZlibFilter };
struct file {
	boost::uint64_t offset, size; crypto::checksum checksum; compression_filter filter;
	bool operator<(const file & o) const;
	bool operator==(const file & o) const;
};
}
#endif
