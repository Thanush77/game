/* Owned nonreturning observation gates. Original method bytes are unchanged. */
.text
.globl _jn_owned_native_enter
_jn_owned_native_enter:
 pushq %rbp
 pushq %rbx
 pushq %r12
 pushq %r13
 pushq %r14
 pushq %r15
 movq %rsp,_jn_owned_host_rsp(%rip)
 movdqu _jn_owned_native_input+160(%rip),%xmm0
 movdqu _jn_owned_native_input+176(%rip),%xmm1
 movdqu _jn_owned_native_input+192(%rip),%xmm2
 movdqu _jn_owned_native_input+208(%rip),%xmm3
 movdqu _jn_owned_native_input+224(%rip),%xmm4
 movdqu _jn_owned_native_input+240(%rip),%xmm5
 movdqu _jn_owned_native_input+256(%rip),%xmm6
 movdqu _jn_owned_native_input+272(%rip),%xmm7
 movdqu _jn_owned_native_input+288(%rip),%xmm8
 movdqu _jn_owned_native_input+304(%rip),%xmm9
 movdqu _jn_owned_native_input+320(%rip),%xmm10
 movdqu _jn_owned_native_input+336(%rip),%xmm11
 movdqu _jn_owned_native_input+352(%rip),%xmm12
 movdqu _jn_owned_native_input+368(%rip),%xmm13
 movdqu _jn_owned_native_input+384(%rip),%xmm14
 movdqu _jn_owned_native_input+400(%rip),%xmm15
 /* Set flags on the host stack; the observer must not write guest bytes. */
 pushq _jn_owned_native_input+424(%rip)
 popfq
 movq _jn_owned_native_input+32(%rip),%rsp
 movq _jn_owned_native_input+0(%rip),%rax
 movq _jn_owned_native_input+8(%rip),%rcx
 movq _jn_owned_native_input+16(%rip),%rdx
 movq _jn_owned_native_input+24(%rip),%rbx
 movq _jn_owned_native_input+40(%rip),%rbp
 movq _jn_owned_native_input+48(%rip),%rsi
 movq _jn_owned_native_input+56(%rip),%rdi
 movq _jn_owned_native_input+64(%rip),%r8
 movq _jn_owned_native_input+72(%rip),%r9
 movq _jn_owned_native_input+80(%rip),%r10
 movq _jn_owned_native_input+88(%rip),%r11
 movq _jn_owned_native_input+96(%rip),%r12
 movq _jn_owned_native_input+104(%rip),%r13
 movq _jn_owned_native_input+112(%rip),%r14
 movq _jn_owned_native_input+120(%rip),%r15
 jmpq *_jn_owned_native_entry(%rip)
.globl _jn_owned_native_return
_jn_owned_native_return:
 movl $1,_jn_owned_native_kind(%rip)
 jmp L_owned_capture
.globl _jn_owned_native_slot100
_jn_owned_native_slot100:
 movl $2,_jn_owned_native_kind(%rip)
 jmp L_owned_capture
.globl _jn_owned_native_slot50
_jn_owned_native_slot50:
 movl $3,_jn_owned_native_kind(%rip)
 jmp L_owned_capture
.globl _jn_owned_native_helper
_jn_owned_native_helper:
 movl $4,_jn_owned_native_kind(%rip)
 jmp L_owned_capture
L_owned_capture:
 movq %rax,_jn_owned_native_output+0(%rip)
 movq %rcx,_jn_owned_native_output+8(%rip)
 movq %rdx,_jn_owned_native_output+16(%rip)
 movq %rbx,_jn_owned_native_output+24(%rip)
 movq %rsp,_jn_owned_native_output+32(%rip)
 movq %rbp,_jn_owned_native_output+40(%rip)
 movq %rsi,_jn_owned_native_output+48(%rip)
 movq %rdi,_jn_owned_native_output+56(%rip)
 movq %r8,_jn_owned_native_output+64(%rip)
 movq %r9,_jn_owned_native_output+72(%rip)
 movq %r10,_jn_owned_native_output+80(%rip)
 movq %r11,_jn_owned_native_output+88(%rip)
 movq %r12,_jn_owned_native_output+96(%rip)
 movq %r13,_jn_owned_native_output+104(%rip)
 movq %r14,_jn_owned_native_output+112(%rip)
 movq %r15,_jn_owned_native_output+120(%rip)
 movdqu %xmm0,_jn_owned_native_output+160(%rip)
 movdqu %xmm1,_jn_owned_native_output+176(%rip)
 movdqu %xmm2,_jn_owned_native_output+192(%rip)
 movdqu %xmm3,_jn_owned_native_output+208(%rip)
 movdqu %xmm4,_jn_owned_native_output+224(%rip)
 movdqu %xmm5,_jn_owned_native_output+240(%rip)
 movdqu %xmm6,_jn_owned_native_output+256(%rip)
 movdqu %xmm7,_jn_owned_native_output+272(%rip)
 movdqu %xmm8,_jn_owned_native_output+288(%rip)
 movdqu %xmm9,_jn_owned_native_output+304(%rip)
 movdqu %xmm10,_jn_owned_native_output+320(%rip)
 movdqu %xmm11,_jn_owned_native_output+336(%rip)
 movdqu %xmm12,_jn_owned_native_output+352(%rip)
 movdqu %xmm13,_jn_owned_native_output+368(%rip)
 movdqu %xmm14,_jn_owned_native_output+384(%rip)
 movdqu %xmm15,_jn_owned_native_output+400(%rip)
 movq _jn_owned_host_rsp(%rip),%rsp
 pushfq
 popq _jn_owned_native_flags(%rip)
 popq %r15
 popq %r14
 popq %r13
 popq %r12
 popq %rbx
 popq %rbp
 retq
