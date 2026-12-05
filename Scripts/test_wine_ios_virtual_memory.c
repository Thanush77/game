/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Real public-VM operations on allocations owned by this test process.
 * No executable mappings, other-task operations or global purge requests.
 */
#include "../ThirdParty/Compat/WineIOSVirtualMemory.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static unsigned checks;
#define CHECK(condition) do { ++checks; if (!(condition)) { \
    fprintf(stderr, "Failed at line %d: %s\n", __LINE__, #condition); exit(1); } } while (0)

int main(void)
{
    vm_map_t task = mach_task_self();
    mach_vm_size_t page = (mach_vm_size_t)sysconf(_SC_PAGESIZE);
    mach_vm_address_t source = 0, dest = 0, alias = 0, mapped = 0, purgeable = 0;
    CHECK(mach_vm_allocate(task, &source, page, VM_FLAGS_ANYWHERE) == KERN_SUCCESS);
    CHECK(mach_vm_allocate(task, &dest, page, VM_FLAGS_ANYWHERE) == KERN_SUCCESS);
    for (size_t i = 0; i < page; ++i) ((unsigned char *)source)[i] = (unsigned char)(i * 37 + 11);
    CHECK(mach_vm_write(task, dest, (vm_offset_t)source, (mach_msg_type_number_t)page) == KERN_SUCCESS);
    CHECK(memcmp((void *)source, (void *)dest, page) == 0);

    vm_prot_t current = 0, maximum = 0;
    CHECK(mach_vm_remap(task, &alias, page, 0, VM_FLAGS_ANYWHERE, task, source,
        FALSE, &current, &maximum, VM_INHERIT_NONE) == KERN_SUCCESS);
    CHECK((current & (VM_PROT_READ | VM_PROT_WRITE)) == (VM_PROT_READ | VM_PROT_WRITE));
    CHECK(alias != source && memcmp((void *)alias, (void *)source, page) == 0);
    ((unsigned char *)alias)[page - 1] = 123;
    CHECK(((unsigned char *)source)[page - 1] == 123);
    mach_vm_size_t copied = 0;
    CHECK(mach_vm_read_overwrite(task, source, page, dest, &copied) == KERN_SUCCESS);
    CHECK(copied == page && memcmp((void *)dest, (void *)alias, page) == 0);

    CHECK(mach_vm_protect(task, source, page, FALSE, VM_PROT_READ) == KERN_SUCCESS);
    vm_region_basic_info_data_64_t basic = {0};
    mach_msg_type_number_t count = VM_REGION_BASIC_INFO_COUNT_64;
    mach_vm_address_t query = source;
    mach_vm_size_t size = 0;
    mach_port_t object = MACH_PORT_NULL;
    CHECK(mach_vm_region(task, &query, &size, VM_REGION_BASIC_INFO_64,
        (vm_region_info_t)&basic, &count, &object) == KERN_SUCCESS);
    CHECK(query <= source && source - query < size);
    CHECK(basic.protection == VM_PROT_READ);
    if (object != MACH_PORT_NULL) CHECK(mach_port_deallocate(task, object) == KERN_SUCCESS);
    CHECK(mach_vm_write(task, source, (vm_offset_t)dest, 1) != KERN_SUCCESS);

    natural_t depth = 0;
    vm_region_submap_info_data_64_t submap = {0};
    unsigned iterations = 0;
    do {
        CHECK(++iterations < 64);
        query = source; size = 0; count = VM_REGION_SUBMAP_INFO_COUNT_64;
        CHECK(mach_vm_region_recurse(task, &query, &size, &depth,
            (vm_region_recurse_info_t)&submap, &count) == KERN_SUCCESS);
        if (submap.is_submap) ++depth;
    } while (submap.is_submap);
    CHECK(query <= source && source - query < size);
    CHECK(submap.protection == VM_PROT_READ);
    CHECK(mach_vm_protect(task, source, page, FALSE, VM_PROT_READ | VM_PROT_WRITE) == KERN_SUCCESS);

    CHECK(mach_vm_map(task, &mapped, page, 0, VM_FLAGS_ANYWHERE, MACH_PORT_NULL,
        0, FALSE, VM_PROT_READ | VM_PROT_WRITE, VM_PROT_READ | VM_PROT_WRITE,
        VM_INHERIT_NONE) == KERN_SUCCESS);
    CHECK(((unsigned char *)mapped)[0] == 0 && ((unsigned char *)mapped)[page - 1] == 0);
    CHECK(mach_vm_write(task, mapped, (vm_offset_t)source, (mach_msg_type_number_t)page) == KERN_SUCCESS);
    CHECK(memcmp((void *)source, (void *)mapped, page) == 0);

    CHECK(mach_vm_allocate(task, &purgeable, page, VM_FLAGS_ANYWHERE | VM_FLAGS_PURGABLE) == KERN_SUCCESS);
    int state = -1;
    CHECK(mach_vm_purgable_control(task, purgeable, VM_PURGABLE_GET_STATE, &state) == KERN_SUCCESS);
    CHECK((state & VM_PURGABLE_STATE_MASK) == VM_PURGABLE_NONVOLATILE);
    CHECK(mach_vm_purgable_control(task, purgeable, VM_PURGABLE_PURGE_ALL, &state) == KERN_INVALID_ARGUMENT);

    // Reject malformed ranges, pointers and unsupported target tasks without
    // touching either valid allocations or sentinel output values.
    mach_vm_address_t sentinel = 17;
    CHECK(mach_vm_allocate(MACH_PORT_NULL, &sentinel, page, VM_FLAGS_ANYWHERE) == KERN_INVALID_ARGUMENT);
    CHECK(sentinel == 17);
    CHECK(mach_vm_allocate(task, NULL, page, VM_FLAGS_ANYWHERE) == KERN_INVALID_ARGUMENT);
    sentinel = UINT64_MAX - 1;
    CHECK(mach_vm_allocate(task, &sentinel, 4, VM_FLAGS_FIXED) == KERN_INVALID_ARGUMENT);
    CHECK(sentinel == UINT64_MAX - 1);
    CHECK(mach_vm_deallocate(task, UINT64_MAX - 1, 4) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_deallocate(MACH_PORT_NULL, source, page) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_protect(task, UINT64_MAX - 1, 4, FALSE, VM_PROT_READ) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_protect(MACH_PORT_NULL, source, page, FALSE, VM_PROT_READ) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_map(task, NULL, page, 0, VM_FLAGS_ANYWHERE, MACH_PORT_NULL,
        0, FALSE, VM_PROT_READ, VM_PROT_READ, VM_INHERIT_NONE) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_map(task, &sentinel, page, 0, VM_FLAGS_ANYWHERE, MACH_PORT_NULL,
        UINT64_MAX - 1, FALSE, VM_PROT_READ, VM_PROT_READ, VM_INHERIT_NONE) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_remap(task, &sentinel, page, 0, VM_FLAGS_ANYWHERE, MACH_PORT_NULL,
        source, FALSE, &current, &maximum, VM_INHERIT_NONE) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_remap(task, &sentinel, page, 0, VM_FLAGS_ANYWHERE, task,
        source, FALSE, NULL, &maximum, VM_INHERIT_NONE) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_region(task, NULL, &size, VM_REGION_BASIC_INFO_64,
        (vm_region_info_t)&basic, &count, &object) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_region_recurse(task, &query, &size, NULL,
        (vm_region_recurse_info_t)&submap, &count) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_write(task, UINT64_MAX - 1, (vm_offset_t)source, 4) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_write(task, dest, (vm_offset_t)(UINT64_MAX - 1), 4) == KERN_INVALID_ARGUMENT);
    CHECK(mach_vm_purgable_control(task, purgeable, VM_PURGABLE_GET_STATE, NULL) == KERN_INVALID_ARGUMENT);
    CHECK(((unsigned char *)source)[page - 1] == 123);

    CHECK(mach_vm_deallocate(task, alias, page) == KERN_SUCCESS);
    CHECK(mach_vm_deallocate(task, source, page) == KERN_SUCCESS);
    CHECK(mach_vm_deallocate(task, dest, page) == KERN_SUCCESS);
    CHECK(mach_vm_deallocate(task, mapped, page) == KERN_SUCCESS);
    CHECK(mach_vm_deallocate(task, purgeable, page) == KERN_SUCCESS);
    printf("{\"result\":\"PASS\",\"checks\":%u,\"pageBytes\":%llu,\"scope\":\"Host public VM adapter operations\"}\n",
        checks, (unsigned long long)page);
    return 0;
}
