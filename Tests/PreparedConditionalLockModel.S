/* Owned Windows-ABI EnterCriticalSection contract model for caller checks.
 * NEVER linked into game execution. This controlled model preserves every
 * integer/vector register and flags; its only effects are owned witnesses.
 * MOV/LEA and RIP globals avoid writing extra bytes on the guest stack. */
.text
.globl _jn_lock_import_model
_jn_lock_import_model:
 movq %rax,_jn_lock_model_saved_rax(%rip)
 movq %rcx,_jn_lock_model_rcx(%rip)
 movq %rsp,_jn_lock_model_rsp(%rip)
 movq (%rsp),%rax
 movq %rax,_jn_lock_model_return(%rip)
 movq _jn_lock_model_count(%rip),%rax
 leaq 1(%rax),%rax
 movq %rax,_jn_lock_model_count(%rip)
 movq _jn_lock_model_saved_rax(%rip),%rax
 retq
