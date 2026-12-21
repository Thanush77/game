// Altered for HALLOW's W3Import: no terminal colours on the phone.
#ifndef INNOEXTRACT_UTIL_CONSOLE_HPP
#define INNOEXTRACT_UTIL_CONSOLE_HPP
#include <ostream>
namespace color { struct shell_command { }; static const shell_command reset = {}, white = {}, dim_white = {}, current = {};
inline std::ostream & operator<<(std::ostream & os, shell_command) { return os; } }
#endif
