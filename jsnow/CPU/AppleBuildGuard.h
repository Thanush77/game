// SPDX-License-Identifier: MIT
// jsnow's experimental native CPU port. Guest instructions remain data.
#pragma once
// Box64 and Blink both export GetSegmentBase with different CPU ABIs. Keep
// Box64's helper separate when testing/integrating both engines in one app.
#define GetSegmentBase jn_box64_segment_base
#ifdef DYNAREC
#error jsnow CPU prototype must compile without the dynamic recompiler
#endif
#ifdef HAVE_TRACE
#error Instruction tracing is excluded from the CPU prototype
#endif

#if defined(__APPLE__)
#include <libkern/OSByteOrder.h>
#include <math.h>
#define sincos __sincos
#define sincosf __sincosf
#ifndef le16toh
#define le16toh(x) OSSwapLittleToHostInt16(x)
#define le32toh(x) OSSwapLittleToHostInt32(x)
#define le64toh(x) OSSwapLittleToHostInt64(x)
#define be16toh(x) OSSwapBigToHostInt16(x)
#define be32toh(x) OSSwapBigToHostInt32(x)
#define be64toh(x) OSSwapBigToHostInt64(x)
#define htole16(x) OSSwapHostToLittleInt16(x)
#define htole32(x) OSSwapHostToLittleInt32(x)
#define htole64(x) OSSwapHostToLittleInt64(x)
#define htobe16(x) OSSwapHostToBigInt16(x)
#define htobe32(x) OSSwapHostToBigInt32(x)
#define htobe64(x) OSSwapHostToBigInt64(x)
#endif
#endif
