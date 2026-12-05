/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Original adapter for Wine's in-process diagnostic memory reads.
 * Calls the public SDK vm_read_overwrite API on 64-bit Darwin only.
 */
#ifndef PC_WINE_IOS_MEMORY_READ_H
#define PC_WINE_IOS_MEMORY_READ_H
#include <mach/mach.h>
#include <stdint.h>

_Static_assert(sizeof(vm_address_t) == sizeof(mach_vm_address_t),
               "This adapter requires a 64-bit Darwin address space");
_Static_assert(sizeof(vm_size_t) == sizeof(mach_vm_size_t),
               "This adapter requires 64-bit public VM sizes");

static inline kern_return_t pc_wine_vm_read_overwrite(
    vm_map_t task, mach_vm_address_t source, mach_vm_size_t length,
    mach_vm_address_t destination, mach_vm_size_t *out_size)
{
    if (!out_size) return KERN_INVALID_ARGUMENT;
    *out_size = 0;
    /* These bridge callers inspect their own process, never another task. */
    if (task != mach_task_self() || length > UINT64_MAX - source ||
        length > UINT64_MAX - destination) return KERN_INVALID_ARGUMENT;
    vm_size_t copied = 0;
    kern_return_t result = vm_read_overwrite(task, (vm_address_t)source,
        (vm_size_t)length, (vm_address_t)destination, &copied);
    if (result == KERN_SUCCESS) *out_size = (mach_vm_size_t)copied;
    return result;
}

/* A later declaration in the candidate's shim inherits internal linkage.
 * No unsupported mach_vm_read_overwrite reference reaches the object. */
#define mach_vm_read_overwrite pc_wine_vm_read_overwrite
#endif
