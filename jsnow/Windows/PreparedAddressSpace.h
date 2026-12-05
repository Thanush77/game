#ifndef JSNOW_PREPARED_ADDRESS_SPACE_H
#define JSNOW_PREPARED_ADDRESS_SPACE_H
#include <stdint.h>

#define JN_PREPARED_STACK_BASE UINT64_C(0x70000000)
#define JN_PREPARED_STACK_BYTES UINT64_C(0x10000)
/* Opt-in internal worker reservations. Legacy 64KiB stacks keep their guest
 * addresses; each sized worker owns one disjoint, at-most1MiB slot. */
#define JN_PREPARED_WORKER_STACK_BASE UINT64_C(0x70400000)
#define JN_PREPARED_WORKER_STACK_BYTES UINT64_C(0x600000)
#define JN_PREPARED_WORKER_STACK_STRIDE UINT64_C(0x200000)
#define JN_PREPARED_WORKER_STACK_MAX_BYTES UINT64_C(0x100000)
#define JN_PREPARED_THREAD_BASE UINT64_C(0x71000000)
#define JN_PREPARED_THREAD_BYTES UINT64_C(0x12000)
#define JN_PREPARED_HEAP_BASE UINT64_C(0x72000000)
#define JN_PREPARED_HEAP_BYTES UINT64_C(0x400000)
/* Core-owned, process-shared guest data reservations. These are guest virtual
 * addresses, never host pointers. A bounded prototype, not a RAM/speed claim. */
#define JN_PREPARED_VM_BASE UINT64_C(0x3000000000)
#define JN_PREPARED_VM_BYTES UINT64_C(0x400000000)
/* Explicit trusted Mac-bakery diagnostic profile, not a device entitlement,
 * physical RAM promise, or an executable-memory grant. Default remains1GiB. */
#if defined(JN_PREPARED_MAC_STARTUP_VM_2G)
#if !defined(__APPLE__)
#error "The startup VM profile requires macOS"
#else
#include <TargetConditionals.h>
#if !TARGET_OS_OSX
#error "The startup VM profile is not qualified for iPhone or other platforms"
#endif
#endif
#define JN_PREPARED_VM_LIMIT UINT64_C(0x80000000)
#else
#define JN_PREPARED_VM_LIMIT UINT64_C(0x40000000)
#endif
#define JN_PREPARED_VM_ALLOCATIONS 64U
#define JN_PREPARED_GRAPHICS_OBJECT_BASE UINT64_C(0x2000000000)
#define JN_PREPARED_GRAPHICS_OBJECT_BYTES UINT64_C(0x10000)
#define JN_PREPARED_GRAPHICS_MAP_BASE UINT64_C(0x2100000000)
#define JN_PREPARED_GRAPHICS_MAP_BYTES UINT64_C(0x204000000)
#define JN_PREPARED_CALLBACK_BASE UINT64_C(0x580000000000)
#define JN_PREPARED_CALLBACK_BYTES UINT64_C(0x1000000000)
#define JN_PREPARED_GRAPHICS_MAP_STRIDE UINT64_C(0x4000000)
#define JN_PREPARED_GRAPHICS_OBJECT_LIMIT 128U

/* Existing process-owned output capture exposed by core GetStdHandle/WriteFile.
 * An opaque virtual character-device handle, never a memory or host address. */
#define JN_PREPARED_STDOUT_CAPABILITY UINT64_C(0xfedc0001)

#endif
