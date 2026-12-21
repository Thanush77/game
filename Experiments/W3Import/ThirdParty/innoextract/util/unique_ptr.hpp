// Altered for HALLOW's W3Import: std::unique_ptr.
#ifndef INNOEXTRACT_UTIL_UNIQUE_PTR_HPP
#define INNOEXTRACT_UTIL_UNIQUE_PTR_HPP
#include <memory>
namespace util { template <class T> struct unique_ptr { typedef std::unique_ptr<T> type; }; }
#endif
