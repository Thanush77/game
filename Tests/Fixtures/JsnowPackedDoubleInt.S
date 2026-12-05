/* Closed owned fixture, exact conversion forms, no original game code/data. */
.text
.globl PackedDoubleMain
PackedDoubleMain:
 .byte 0x66,0x0f,0xe6,0xc2
 .byte 0xf3,0x0f,0xe6,0xd0
 ret
.section .rdata,"dr"
 .quad __imp_ExitProcess
