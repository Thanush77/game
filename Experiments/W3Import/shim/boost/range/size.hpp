#pragma once
#include <cstddef>
#include <iterator>
namespace boost { template <class T, std::size_t N> constexpr std::size_t size(const T (&)[N]) { return N; }
                  template <class C> auto size(const C & c) -> decltype(c.size()) { return c.size(); } }
