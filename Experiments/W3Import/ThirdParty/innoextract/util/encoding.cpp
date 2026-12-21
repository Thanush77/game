// Altered for HALLOW's W3Import (replaces innoextract's encoding.cpp, which uses iconv or Win32):
// UTF-16LE (every Unicode installer, all Inno Setup 6) and Windows-1252 to UTF-8; other code pages are passed through as
// Latin-1 and noted as a warning.
#include "util/encoding.hpp"
#include "util/log.hpp"
#include <sstream>
namespace util {
namespace {
void put(std::string & to, std::uint32_t c) {
	if (c < 0x80) to += char(c);
	else if (c < 0x800) { to += char(0xC0 | (c >> 6)); to += char(0x80 | (c & 63)); }
	else if (c < 0x10000) { to += char(0xE0 | (c >> 12)); to += char(0x80 | ((c >> 6) & 63)); to += char(0x80 | (c & 63)); }
	else { to += char(0xF0 | (c >> 18)); to += char(0x80 | ((c >> 12) & 63)); to += char(0x80 | ((c >> 6) & 63)); to += char(0x80 | (c & 63)); }
}
const std::uint16_t cp1252_80[32] = { 0x20AC, 0x81, 0x201A, 0x0192, 0x201E, 0x2026, 0x2020, 0x2021, 0x02C6, 0x2030, 0x0160, 0x2039, 0x0152, 0x8D, 0x017D, 0x8F,
	0x90, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2013, 0x2014, 0x02DC, 0x2122, 0x0161, 0x203A, 0x0153, 0x9D, 0x017E, 0x0178 };
}
void utf16le_to_wtf8(const std::string & from, std::string & to) {
	to.clear(); size_t n = from.size() / 2;
	for (size_t i = 0; i < n; i++) {
		std::uint32_t c = std::uint8_t(from[2 * i]) | std::uint32_t(std::uint8_t(from[2 * i + 1])) << 8;
		if (c >= 0xD800 && c < 0xDC00 && i + 1 < n) {
			std::uint32_t d = std::uint8_t(from[2 * i + 2]) | std::uint32_t(std::uint8_t(from[2 * i + 3])) << 8;
			if (d >= 0xDC00 && d < 0xE000) { c = 0x10000 + ((c - 0xD800) << 10) + (d - 0xDC00); i++; }
		}
		put(to, c);
	}
}
void to_utf8(std::string & data, codepage_id codepage, const std::bitset<256> *) {
	std::string out;
	if (codepage == cp_utf16le) { utf16le_to_wtf8(data, out); data.swap(out); return; }
	bool ascii = true; for (char c : data) if (std::uint8_t(c) >= 0x80) { ascii = false; break; }
	if (ascii) return;
	if (codepage != cp_windows1252 && codepage != cp_ascii) { log_warning << "code page " << codepage << " read as Latin-1"; }
	for (char ch : data) { std::uint8_t c = std::uint8_t(ch); put(out, (codepage == cp_windows1252 && c >= 0x80 && c < 0xA0) ? cp1252_80[c - 0x80] : c); }
	data.swap(out);
}
void from_utf8(const std::string & from, std::string & to, codepage_id) { to = from; }
std::string encoding_name(codepage_id codepage) { std::ostringstream o; o << "CP" << codepage; return o.str(); }
}
