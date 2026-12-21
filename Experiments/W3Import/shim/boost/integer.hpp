#pragma once
#include <cstdint>
#include <type_traits>
namespace boost {
template <int Bits> struct uint_t { typedef typename std::conditional<(Bits <= 8), std::uint8_t, typename std::conditional<(Bits <= 16), std::uint16_t,
    typename std::conditional<(Bits <= 32), std::uint32_t, std::uint64_t>::type>::type>::type least; typedef least fast; typedef least exact; };
template <int Bits> struct int_t { typedef typename std::conditional<(Bits <= 8), std::int8_t, typename std::conditional<(Bits <= 16), std::int16_t,
    typename std::conditional<(Bits <= 32), std::int32_t, std::int64_t>::type>::type>::type least; typedef least fast; typedef least exact; };
}
