/* Owned instruction fixture. The divisor lives in writable owned data; no
 * original title/asset is embedded or patched. */
.intel_syntax noprefix
.text
.globl SignedDivMemory32Main
SignedDivMemory32Main:
    idiv DWORD PTR [rbx + 36]
    ret
.data
.balign 16
SignedDivMemory32Data:
    .long 7
    .space 28
.section .rdata,"dr"
    /* The bounded PE loader requires a real, unused import directory. */
    .quad __imp_ExitProcess
