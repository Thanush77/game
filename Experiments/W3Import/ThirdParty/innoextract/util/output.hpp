// Altered for HALLOW's W3Import: only what the setup readers use for messages.
#ifndef INNOEXTRACT_UTIL_OUTPUT_HPP
#define INNOEXTRACT_UTIL_OUTPUT_HPP
#include <ostream>
#include <iomanip>
template <class T> struct print_hex_t { T v; };
template <class T> print_hex_t<T> print_hex(T v) { return print_hex_t<T>{v}; }
template <class T> std::ostream & operator<<(std::ostream & os, const print_hex_t<T> & h) { return os << "0x" << std::hex << (unsigned long long)h.v << std::dec; }
inline std::ostream & operator<<(std::ostream & os, const print_hex_t<char *> &) { return os << "(bytes)"; }
#endif
