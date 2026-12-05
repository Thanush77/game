/* Closed original fixture, no game code or data. */
.text
.globl PackedSqrtMain
PackedSqrtMain:
 .byte 0x0f,0x51,0xc8
 ret
.section .rdata,"dr"
 .quad __imp_ExitProcess
