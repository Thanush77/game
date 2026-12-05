/* Owned executable only. The target is declared as an owned preparation root;
 * no CALL has this function entry as its continuation. */
.intel_syntax noprefix
.text
.globl DeclaredRetMain
DeclaredRetMain:
    .byte 0x48,0x87,0x2c,0x24,0xc3
.balign 16,0xcc
DeclaredRetOther:
    ret
.balign 16,0xcc
DeclaredRetCall:
    call DeclaredRetOther
    ret
.balign 4096,0xcc
DeclaredRetTarget:
    nop
    ret
.section .rdata,"dr"
    .quad __imp_ExitProcess
