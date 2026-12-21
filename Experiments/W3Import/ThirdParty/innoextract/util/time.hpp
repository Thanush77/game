// Altered for HALLOW's W3Import: only the conversion the setup readers use.
#ifndef INNOEXTRACT_UTIL_TIME_HPP
#define INNOEXTRACT_UTIL_TIME_HPP
#include <ctime>
#include <cstdint>
namespace util {
typedef std::int64_t time;
inline time parse_time(std::tm tm) {             // UTC calendar time to seconds since 1970 (days-from-civil)
	int y = tm.tm_year + 1900, m = tm.tm_mon + 1; y -= m <= 2; long era = (y >= 0 ? y : y - 399) / 400; unsigned yoe = unsigned(y - era * 400);
	unsigned doy = (153 * unsigned(m + (m > 2 ? -3 : 9)) + 2) / 5 + unsigned(tm.tm_mday) - 1; unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
	long days = era * 146097 + long(doe) - 719468; return time(days) * 86400 + tm.tm_hour * 3600 + tm.tm_min * 60 + tm.tm_sec;
}
}
#endif
