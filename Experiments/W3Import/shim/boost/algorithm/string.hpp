#pragma once
#include <algorithm>
#include <cctype>
#include <string>
namespace boost {
inline bool contains(const std::string & s, const std::string & t) { return s.find(t) != std::string::npos; }
inline std::string to_lower_copy(std::string s) { for (auto & c : s) c = char(std::tolower((unsigned char)c)); return s; }
inline bool icontains(const std::string & s, const std::string & t) { return contains(to_lower_copy(s), to_lower_copy(t)); }
inline bool starts_with(const std::string & s, const std::string & t) { return s.compare(0, t.size(), t) == 0; }
inline bool istarts_with(const std::string & s, const std::string & t) { return starts_with(to_lower_copy(s), to_lower_copy(t)); }
inline bool iequals(const std::string & a, const std::string & b) { return to_lower_copy(a) == to_lower_copy(b); }
inline void trim(std::string & s) { size_t a = s.find_first_not_of(" \t\r\n"); size_t b = s.find_last_not_of(" \t\r\n"); s = a == std::string::npos ? std::string() : s.substr(a, b - a + 1); }
}
