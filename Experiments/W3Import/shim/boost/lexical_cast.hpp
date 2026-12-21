#pragma once
#include <sstream>
#include <stdexcept>
#include <string>
namespace boost {
struct bad_lexical_cast : std::bad_cast { const char * what() const noexcept override { return "bad lexical cast"; } };
template <class T> T lexical_cast(const std::string & s) { std::istringstream is(s); T v; is >> v; if (is.fail() || !is.eof()) { if (!(is >> std::ws).eof() || is.fail()) throw bad_lexical_cast(); } return v; }
template <class T> T lexical_cast(const char * s, std::size_t n) { return lexical_cast<T>(std::string(s, n)); }
}
