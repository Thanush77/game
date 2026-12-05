/* Owned, controlled Windows-ABI callee contracts for caller qualification.
 * These are NEVER linked into original game execution. All integer flags,
 * vector registers and unspecified GPRs are preserved. Scratch uses owned
 * RIP globals, so no additional guest-stack bytes are changed by a model. */
.text
.globl _jn_empty_locale_model
_jn_empty_locale_model:
 movq %rax,_jn_empty_model_saved_rax(%rip)
 movq %rcx,_jn_empty_locale_local_witness(%rip)
 movq %rdx,_jn_empty_locale_argument_witness(%rip)
 movq _jn_empty_model_counts(%rip),%rax
 leaq 1(%rax),%rax
 movq %rax,_jn_empty_model_counts(%rip)
 movq _jn_empty_locale_first(%rip),%rax
 movq %rax,0(%rcx)
 movq _jn_empty_locale_second(%rip),%rax
 movq %rax,8(%rcx)
 movq _jn_empty_locale_ptd(%rip),%rax
 movq %rax,16(%rcx)
 movzbl _jn_empty_cleanup_flag(%rip),%eax
 movb %al,24(%rcx)
 movq _jn_empty_model_saved_rax(%rip),%rax
 retq
.globl _jn_empty_errno_model
_jn_empty_errno_model:
 movq _jn_empty_model_counts+8(%rip),%rax
 leaq 1(%rax),%rax
 movq %rax,_jn_empty_model_counts+8(%rip)
 leaq _jn_empty_errno_value(%rip),%rax
 retq
.globl _jn_empty_cookie_model
_jn_empty_cookie_model:
 movq %rax,_jn_empty_model_saved_rax(%rip)
 movq %rcx,_jn_empty_cookie_witness(%rip)
 movq _jn_empty_model_counts+16(%rip),%rax
 leaq 1(%rax),%rax
 movq %rax,_jn_empty_model_counts+16(%rip)
 movq _jn_empty_model_saved_rax(%rip),%rax
 retq
