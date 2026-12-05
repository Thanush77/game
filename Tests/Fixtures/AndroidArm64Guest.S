// Authored Linux AArch64 processes for the isolated Android execution prototype.
// Assemble each case separately with -DCASE=<1..4>; no Android/game code.
.text
.global _start
_start:
#if CASE == 1
    mov x0, #1
    adr x1, message
    mov x2, #message_end-message
    mov x8, #64
    svc #0
    mov x0, #0
    mov x8, #93
    svc #0
message: .ascii "HALLOW ARM64 Linux guest\n"
message_end:
#elif CASE == 2
    // Create guest memory, generate ARM64 code, protect/execute it, then
    // rewrite and execute again. The host never branches into guest bytes.
    mov x0, #0
    mov x1, #4096
    mov x2, #3
    mov x3, #0x22
    mov x4, #-1
    mov x5, #0
    mov x8, #222
    svc #0
    mov x19, x0
    movz w9, #0x0540
    movk w9, #0x5280, lsl #16 // mov w0,42
    str w9, [x19]
    movz w9, #0x03c0
    movk w9, #0xd65f, lsl #16 // ret
    str w9, [x19,#4]
    mov x0, x19
    mov x1, #4096
    mov x2, #5
    mov x8, #226
    svc #0
    blr x19
    mov x20, x0
    mov x0, x19
    mov x1, #4096
    mov x2, #3
    mov x8, #226
    svc #0
    movz w9, #0x0560
    movk w9, #0x5280, lsl #16 // mov w0,43
    str w9, [x19]
    mov x0, x19
    mov x1, #4096
    mov x2, #5
    mov x8, #226
    svc #0
    blr x19
    mov x21, x0
    cmp x20, #42
    b.ne failed
    cmp x21, #43
    b.ne failed
    mov x0, #0
    b exit
failed:
    mov x0, #1
exit:
    mov x8, #93
    svc #0
#elif CASE == 3
    movi v0.4s, #7
    movi v1.4s, #6
    add v2.4s, v0.4s, v1.4s
    umov w20, v2.s[3]
    cmp x20, #13
    cset x0, ne
    mov x8, #93
    svc #0
#elif CASE == 4
    mov x19, #0
    movz x1, #0x4240
    movk x1, #0x000f, lsl #16 // 1,000,000 iterations
loop:
    add x19, x19, #1
    subs x1, x1, #1
    b.ne loop
    mov x0, #0
    mov x8, #93
    svc #0
#else
#error Unsupported authored guest case
#endif
