/* Owned Windows executable: exact conversion followed by RET. */
.text
.globl PackedMain
PackedMain:
 .byte 0x0f,0x5b,0xc0
 ret
/* This closed fixture never calls the import. Retaining a real IAT reference
 * supplies the Windows import directory required by the existing PE loader. */
.section .rdata,"dr"
 .quad __imp_ExitProcess
