#include "../ThirdParty/Compat/WineIOSMemoryRead.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int main(void) {
    vm_size_t page = (vm_size_t)sysconf(_SC_PAGESIZE);
    vm_address_t source = 0, destination = 0;
    assert(vm_allocate(mach_task_self(), &source, page, VM_FLAGS_ANYWHERE) == KERN_SUCCESS);
    assert(vm_allocate(mach_task_self(), &destination, page, VM_FLAGS_ANYWHERE) == KERN_SUCCESS);
    for (size_t i = 0; i < page; ++i) ((unsigned char *)source)[i] = (unsigned char)(i * 37 + 11);
    mach_vm_size_t copied = 99;
    assert(mach_vm_read_overwrite(mach_task_self(), source, page, destination, &copied) == KERN_SUCCESS);
    assert(copied == page && memcmp((void *)source, (void *)destination, page) == 0);
    copied = 99;
    assert(mach_vm_read_overwrite(mach_task_self(), UINT64_MAX - 2, 8, destination, &copied) == KERN_INVALID_ARGUMENT && copied == 0);
    assert(mach_vm_read_overwrite(mach_task_self(), source, 8, UINT64_MAX - 2, &copied) == KERN_INVALID_ARGUMENT);
    assert(mach_vm_read_overwrite(MACH_PORT_NULL, source, 8, destination, &copied) == KERN_INVALID_ARGUMENT);
    assert(mach_vm_read_overwrite(mach_task_self(), source, 8, destination, NULL) == KERN_INVALID_ARGUMENT);
    assert(vm_protect(mach_task_self(), source, page, FALSE, VM_PROT_NONE) == KERN_SUCCESS);
    copied = 99;
    assert(mach_vm_read_overwrite(mach_task_self(), source, 8, destination, &copied) != KERN_SUCCESS && copied == 0);
    assert(vm_deallocate(mach_task_self(), source, page) == KERN_SUCCESS);
    assert(vm_deallocate(mach_task_self(), destination, page) == KERN_SUCCESS);
    puts("PASS: public memory read, exact bytes/count, overflow, task, null-output and unreadable-page checks");
    return 0;
}
