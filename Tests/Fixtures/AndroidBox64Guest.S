// Authored x86-64 Linux executable for the real Winlator Box64 runtime.
.text
.global _start
_start:
#if CASE == 2
    mov $1000000, %ecx
    xor %eax, %eax
1:  add $1, %eax
    sub $1, %ecx
    jnz 1b
    cmp $1000000, %eax
    jne failed
    // Packed arithmetic must execute through the same real Box64 runtime.
    movdqu vector_a(%rip), %xmm0
    movdqu vector_b(%rip), %xmm1
    mulps %xmm1, %xmm0
    cvttps2dq %xmm0, %xmm0
    movd %xmm0, %eax
    cmp $12, %eax
    jne failed
#elif CASE == 3
    // x86-generated guest instructions are translated by Box64 and then
    // interpreted as ARM64 data; no iOS executable mapping is requested.
    mov $9, %eax
    xor %edi, %edi
    mov $4096, %esi
    mov $3, %edx
    mov $0x22, %r10d
    mov $-1, %r8
    xor %r9d, %r9d
    syscall
    test %rax, %rax
    js failed
    mov %rax, %r12
    movl $0x00002ab8, (%r12)
    movw $0xc300, 4(%r12)
    mov $1, %r13d
2:  mov $10, %eax
    mov %r12, %rdi
    mov $4096, %esi
    mov $5, %edx
    syscall
    test %rax, %rax
    jnz failed
    call *%r12
    lea 41(%r13), %edx
    cmp %edx, %eax
    jne failed
    cmp $2, %r13d
    je 3f
    mov $10, %eax
    mov %r12, %rdi
    mov $4096, %esi
    mov $3, %edx
    syscall
    test %rax, %rax
    jnz failed
    movb $43, 1(%r12)
    inc %r13d
    jmp 2b
3:  mov $11, %eax
    mov %r12, %rdi
    mov $4096, %esi
    syscall
    test %rax, %rax
    jnz failed
#elif CASE == 4
    // Exercise real read-only guest file handles, not just console output.
    mov $2, %eax
    lea fixture_path(%rip), %rdi
    xor %esi, %esi
    xor %edx, %edx
    syscall
    test %rax, %rax
    js failed
    mov %eax, %r12d
    sub $32, %rsp
    xor %eax, %eax
    mov %r12d, %edi
    mov %rsp, %rsi
    mov $16, %edx
    syscall
    cmp $16, %eax
    jne failed
    movabs $0x742d574f4c4c4148, %rax
    cmp %rax, (%rsp)
    jne failed
    mov $3, %eax
    mov %r12d, %edi
    syscall
    test %rax, %rax
    jnz failed
    add $32, %rsp
#elif CASE == 5
    // Unsupported operations and invalid buffers must remain real failures.
    mov $9999, %eax
    syscall
    cmp $-38, %rax
    jne failed
    mov $1, %eax
    mov $1, %edi
    xor %esi, %esi
    mov $16, %edx
    syscall
    cmp $-14, %rax
    jne failed
#endif
    mov $1, %eax
    mov $1, %edi
    lea message(%rip), %rsi
    mov $message_end-message, %edx
    syscall
    xor %edi, %edi
    mov $60, %eax
    syscall
failed:
    mov $17, %edi
    mov $60, %eax
    syscall
#if CASE == 2
vector_a: .long 0x40400000, 0x40000000, 0x3f800000, 0x40800000
vector_b: .long 0x40800000, 0x40800000, 0x40800000, 0x40800000
#elif CASE == 4
fixture_path: .asciz "/usr/local/share/hallow-test.txt"
#endif
message: .ascii "HALLOW x86 guest through Box64\n"
message_end:
