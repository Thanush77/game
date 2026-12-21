#pragma once
namespace boost { template <unsigned long A, unsigned long B> struct static_unsigned_min { static const unsigned long value = A < B ? A : B; }; }
