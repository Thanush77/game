/* SysV/macOS Intel oracle: exact XCHG qword[RSP],RBP;RET bytes. The only
 * destination is an owned landing pad. No original image runs here. */
#if defined(__x86_64__)
.text
.globl _jn_declared_ret_intel
_jn_declared_ret_intel:
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    movq %rsp,%r12
    movq %rdi,%r13
    /* input: old top, arithmetic flags; output begins at offset16. */
    pushq 0(%r13)
    leaq 1f(%rip),%rbp
    pushfq
    popq %r14
    movq %r14,%rax
    andq $-2262,%rax /* clear CF/PF/AF/ZF/SF/OF (0x8d5) */
    movq 8(%r13),%rdx
    andq $0x8d5,%rdx
    orq %rdx,%rax
    pushq %rax
    popfq
    movq %rsp,16(%r13)
    movq %rbp,24(%r13)
    .byte 0x48,0x87,0x2c,0x24,0xc3
1:
    movq %rbp,32(%r13)
    movq %rsp,40(%r13)
    movq -8(%rsp),%rax
    movq %rax,48(%r13)
    pushfq
    popq %rax
    movq %rax,56(%r13)
    pushq %r14
    popfq
    movq %r12,%rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
#endif
