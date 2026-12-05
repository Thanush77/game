.intel_syntax noprefix
.text
.globl UnpackMemoryMain
UnpackMemoryMain:
    unpcklps xmm2, [rip + UnpackMemoryData]
    ret
.section .rdata,"dr"
.balign 16
UnpackMemoryData:
    .long 0x3f800000, 0x40000000, 0x7fc00000, 0x80000000
    /* The bounded PE loader requires an import directory. Retain a genuine
       unused import reference; this fixture does not invoke it. */
    .quad __imp_ExitProcess
