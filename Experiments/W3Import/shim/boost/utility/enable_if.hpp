#pragma once
#include <type_traits>
namespace boost { template <bool B, class T = void> struct enable_if_c : std::enable_if<B, T> { }; }
