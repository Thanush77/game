.text
.globl HelloMain
HelloMain:
    subq $40, %rsp
#ifdef JN_HELLO_PARTITIONED
    .rept 1100
    nop
    .endr
#endif
#ifdef JN_HELLO_SMALL_IMMEDIATES
    movabsq $0x1122334455667788, %rax
    movb $0xaa, %ah
    movb $0xbb, %al
    movabsq $0x112233445566aabb, %rdx
    cmpq %rdx, %rax
    jne hello_failed
    movw $0xccdd, %ax
    movabsq $0x112233445566ccdd, %rdx
    cmpq %rdx, %rax
    jne hello_failed
    movabsq $0x123456789abcde00, %r8
    movb $0x5a, %r8b
    movabsq $0x123456789abcde5a, %rdx
    cmpq %rdx, %r8
    jne hello_failed
    movb $0x6b, %sil
    cmpb $0x6b, %sil
    jne hello_failed
    movb $0x7f, %al
    xorl %ecx, %ecx
    cmpl $1, %ecx
    incb %al
    jno hello_failed
    jnc hello_failed
    cmpb $0x80, %al
    jne hello_failed
    decb %al
    jno hello_failed
    jc hello_failed
    cmpb $0x7f, %al
    jne hello_failed
    movw $0x7fff, %ax
    incw %ax
    jno hello_failed
    cmpw $0x8000, %ax
    jne hello_failed
#endif
#ifdef JN_HELLO_LONG_SESSION
    movl $200000, %ecx
    xorl %eax, %eax
hello_long_next:
    addl %ecx, %eax
    movl %eax, hello_total(%rip)
    decl %ecx
    jne hello_long_next
    movl hello_total(%rip), %edx
    cmpl $2820230816, %edx
    jne hello_failed
#endif
#ifdef JN_HELLO_BACKEND_CALLS
    movl $22, %ecx
    callq *__imp_Sleep(%rip)
    movl $33, %ecx
    callq *__imp_Sleep(%rip)
#endif
#ifdef JN_HELLO_CMOV_NOP
    movq $-1, %r12
    movl $7, %eax
    xorl %ecx, %ecx
    cmovnel %eax, %r12d
    movabsq $0xffffffff, %rdx
    cmpq %rdx, %r12
    jne hello_failed
    movl $9, %r13d
    cmovneq %rdx, %r13
    cmpq $9, %r13
    jne hello_failed
    testl %ecx, %ecx
    cmovel %eax, %r13d
    cmpl $7, %r13d
    jne hello_failed
    .byte 0x66,0x66,0x66,0x2e,0x0f,0x1f,0x84,0,0,0,0,0
    nop
#endif
#ifdef JN_HELLO_INVALID_INDIRECT
    xorl %eax, %eax
    callq *%rax
#endif
#ifdef JN_HELLO_INVALID_RETURN
    callq hello_invalid_return
#endif
#ifdef JN_HELLO_INVALID_TAIL_RETURN
    callq hello_invalid_tail_return
#endif
#ifdef JN_HELLO_INVALID_REGISTER_TAIL
    callq hello_invalid_register_tail
#endif
#if defined(JN_HELLO_INTERNAL_CALLS) || defined(JN_HELLO_INDIRECT_CALLS)
    movl $77, %ebx
    movl $91, %r12d
    movl $5, %ecx
#ifdef JN_HELLO_INDIRECT_CALLS
    leaq hello_call_wrapper(%rip), %r11
    callq *%r11
#else
    callq hello_call_wrapper
#endif
    cmpl $15, %eax
    jne hello_failed
    cmpl $77, %ebx
    jne hello_failed
    cmpl $91, %r12d
    jne hello_failed
#endif
#ifdef JN_HELLO_BAD_STDOUT
    movl $-10, %ecx
#else
    movl $-11, %ecx
#endif
#ifdef JN_HELLO_IMPORT_TAIL
    callq hello_import_thunk
#elif defined(JN_HELLO_REGISTER_TAIL)
    movq __imp_GetStdHandle(%rip), %rax
    callq hello_register_thunk
#elif defined(JN_HELLO_INDIRECT_CALLS)
    movq __imp_GetStdHandle(%rip), %rax
    callq *%rax
#else
    callq *__imp_GetStdHandle(%rip)
#endif
    movq %rax, %rcx
    leaq hello_message(%rip), %rdx
    movl $(hello_message_end-hello_message), %r8d
#ifdef JN_HELLO_READONLY_COUNT
    leaq hello_message(%rip), %r9
#else
    leaq hello_written(%rip), %r9
#endif
    movq $0, 32(%rsp)
    callq *__imp_WriteFile(%rip)
    testl %eax, %eax
    je hello_failed
    movl hello_written(%rip), %ecx
    cmpl $(hello_message_end-hello_message), %ecx
    jne hello_failed
    xorl %ecx, %ecx
    callq *__imp_ExitProcess(%rip)
hello_failed:
    movl $17, %ecx
    callq *__imp_ExitProcess(%rip)
#if defined(JN_HELLO_INTERNAL_CALLS) || defined(JN_HELLO_INDIRECT_CALLS)
hello_call_wrapper:
    pushq %rbx
    pushq %r12
    subq $40, %rsp
    movq %rsp, %r12
    movl %ecx, %ebx
#ifdef JN_HELLO_INDIRECT_CALLS
    leaq hello_accumulate(%rip), %rax
    movq %rax, 32(%rsp)
    callq *32(%r12)
#else
    callq hello_accumulate
#endif
    addq $40, %rsp
    popq %r12
    popq %rbx
    retq
hello_accumulate:
    xorl %eax, %eax
hello_accumulate_next:
    addl %ecx, %eax
    decl %ecx
    jne hello_accumulate_next
    retq
#endif
#ifdef JN_HELLO_INVALID_RETURN
hello_invalid_return:
    movq $0, (%rsp)
    retq
#endif
#ifdef JN_HELLO_IMPORT_TAIL
hello_import_thunk:
    jmpq *__imp_GetStdHandle(%rip)
#endif
#ifdef JN_HELLO_INVALID_TAIL_RETURN
hello_invalid_tail_return:
    leaq hello_failed(%rip), %rax
    movq %rax, (%rsp)
    jmpq *__imp_GetStdHandle(%rip)
#endif
#ifdef JN_HELLO_REGISTER_TAIL
hello_register_thunk:
    jmpq *%rax
#endif
#ifdef JN_HELLO_INVALID_REGISTER_TAIL
hello_invalid_register_tail:
    leaq hello_failed(%rip), %rax
    movq %rax, (%rsp)
    movq __imp_GetStdHandle(%rip), %rax
    jmpq *%rax
#endif
.section .rdata,"dr"
hello_message:
#ifdef JN_HELLO_SECOND_MESSAGE
    .ascii "JSNOW: a different Windows message!\r\n"
#else
    .ascii "JSNOW: hello from Windows x64!\r\n"
#endif
hello_message_end:
.data
.p2align 2
hello_written:
    .long 0
hello_total:
    .long 0
