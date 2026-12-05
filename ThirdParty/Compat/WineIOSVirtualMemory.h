/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Original, own-task adapters using declarations from Apple's public SDK.
 * Local temporaries avoid aliasing mach_vm_* pointer types as vm_* types.
 * These operations grant no additional executable-memory permissions.
 */
#ifndef PC_WINE_IOS_VIRTUAL_MEMORY_H
#define PC_WINE_IOS_VIRTUAL_MEMORY_H
#include "WineIOSMemoryRead.h"

_Static_assert(sizeof(vm_offset_t) == sizeof(mach_vm_offset_t),
               "This adapter requires 64-bit Darwin offsets");

static inline int pc_wine_vm_range(mach_vm_address_t address, mach_vm_size_t size)
{
    return size <= UINT64_MAX - address;
}

static inline kern_return_t pc_wine_vm_allocate(vm_map_t task,
    mach_vm_address_t *address, mach_vm_size_t size, int flags)
{
    if (task != mach_task_self() || !address ||
        (!(flags & VM_FLAGS_ANYWHERE) && !pc_wine_vm_range(*address, size)))
        return KERN_INVALID_ARGUMENT;
    vm_address_t result = (vm_address_t)*address;
    kern_return_t kr = vm_allocate(task, &result, (vm_size_t)size, flags);
    if (kr == KERN_SUCCESS) *address = result;
    return kr;
}

static inline kern_return_t pc_wine_vm_deallocate(vm_map_t task,
    mach_vm_address_t address, mach_vm_size_t size)
{
    if (task != mach_task_self() || !pc_wine_vm_range(address, size))
        return KERN_INVALID_ARGUMENT;
    return vm_deallocate(task, (vm_address_t)address, (vm_size_t)size);
}

static inline kern_return_t pc_wine_vm_protect(vm_map_t task,
    mach_vm_address_t address, mach_vm_size_t size, boolean_t maximum,
    vm_prot_t protection)
{
    if (task != mach_task_self() || !pc_wine_vm_range(address, size))
        return KERN_INVALID_ARGUMENT;
    return vm_protect(task, (vm_address_t)address, (vm_size_t)size, maximum, protection);
}

static inline kern_return_t pc_wine_vm_map(vm_map_t task,
    mach_vm_address_t *address, mach_vm_size_t size, mach_vm_offset_t mask,
    int flags, mem_entry_name_port_t object, memory_object_offset_t offset,
    boolean_t copy, vm_prot_t current, vm_prot_t maximum, vm_inherit_t inheritance)
{
    if (task != mach_task_self() || !address ||
        !pc_wine_vm_range(offset, size) ||
        (!(flags & VM_FLAGS_ANYWHERE) && !pc_wine_vm_range(*address, size)))
        return KERN_INVALID_ARGUMENT;
    vm_address_t result = (vm_address_t)*address;
    kern_return_t kr = vm_map(task, &result, (vm_size_t)size, (vm_address_t)mask,
        flags, object, (vm_offset_t)offset, copy, current, maximum, inheritance);
    if (kr == KERN_SUCCESS) *address = result;
    return kr;
}

static inline kern_return_t pc_wine_vm_remap(vm_map_t target,
    mach_vm_address_t *address, mach_vm_size_t size, mach_vm_offset_t mask,
    int flags, vm_map_t source, mach_vm_address_t source_address,
    boolean_t copy, vm_prot_t *current, vm_prot_t *maximum, vm_inherit_t inheritance)
{
    if (target != mach_task_self() || source != mach_task_self() || !address ||
        !current || !maximum || !pc_wine_vm_range(source_address, size) ||
        (!(flags & VM_FLAGS_ANYWHERE) && !pc_wine_vm_range(*address, size)))
        return KERN_INVALID_ARGUMENT;
    vm_address_t result = (vm_address_t)*address;
    kern_return_t kr = vm_remap(target, &result, (vm_size_t)size, (vm_address_t)mask,
        flags, source, (vm_address_t)source_address, copy, current, maximum, inheritance);
    if (kr == KERN_SUCCESS) *address = result;
    return kr;
}

static inline kern_return_t pc_wine_vm_region(vm_map_t task,
    mach_vm_address_t *address, mach_vm_size_t *size, vm_region_flavor_t flavor,
    vm_region_info_t info, mach_msg_type_number_t *count, mach_port_t *object)
{
    if (task != mach_task_self() || !address || !size || !info || !count || !object)
        return KERN_INVALID_ARGUMENT;
    vm_address_t result_address = (vm_address_t)*address;
    vm_size_t result_size = 0;
    kern_return_t kr = vm_region_64(task, &result_address, &result_size,
        flavor, info, count, object);
    if (kr == KERN_SUCCESS) { *address = result_address; *size = result_size; }
    return kr;
}

static inline kern_return_t pc_wine_vm_region_recurse(vm_map_t task,
    mach_vm_address_t *address, mach_vm_size_t *size, natural_t *depth,
    vm_region_recurse_info_t info, mach_msg_type_number_t *count)
{
    if (task != mach_task_self() || !address || !size || !depth || !info || !count)
        return KERN_INVALID_ARGUMENT;
    vm_address_t result_address = (vm_address_t)*address;
    vm_size_t result_size = 0;
    kern_return_t kr = vm_region_recurse_64(task, &result_address, &result_size,
        depth, info, count);
    if (kr == KERN_SUCCESS) { *address = result_address; *size = result_size; }
    return kr;
}

static inline kern_return_t pc_wine_vm_write(vm_map_t task,
    mach_vm_address_t address, vm_offset_t data, mach_msg_type_number_t count)
{
    if (task != mach_task_self() || !pc_wine_vm_range(address, count) ||
        !pc_wine_vm_range(data, count)) return KERN_INVALID_ARGUMENT;
    return vm_write(task, (vm_address_t)address, data, count);
}

static inline kern_return_t pc_wine_vm_purgable_control(vm_map_t task,
    mach_vm_address_t address, vm_purgable_t control, int *state)
{
    if (task != mach_task_self() || !state || control == VM_PURGABLE_PURGE_ALL)
        return KERN_INVALID_ARGUMENT;
    return vm_purgable_control(task, (vm_address_t)address, control, state);
}

#define mach_vm_allocate pc_wine_vm_allocate
#define mach_vm_deallocate pc_wine_vm_deallocate
#define mach_vm_protect pc_wine_vm_protect
#define mach_vm_map pc_wine_vm_map
#define mach_vm_remap pc_wine_vm_remap
#define mach_vm_region pc_wine_vm_region
#define mach_vm_region_recurse pc_wine_vm_region_recurse
#define mach_vm_write pc_wine_vm_write
#define mach_vm_purgable_control pc_wine_vm_purgable_control
#endif
