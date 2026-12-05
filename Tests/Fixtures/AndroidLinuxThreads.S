// Authored AArch64 Linux thread/futex fixture, independent of Wine/Box64.
.text
.global _start
_start:
    mov x8, #222
    mov x0, #0
    mov x1, #65536
    mov x2, #3
    mov x3, #0x22
    mov x4, #-1
    mov x5, #0
    svc #0
    tbnz x0, #63, failed
    mov x19, x0
#if CASE == 1
    mrs x26, tpidr_el0
    movi v0.16b, #0x11
    mov x25, #777
    add x20, x19, #0x2000
    mov x0, #0x0f00
    movk x0, #0x13d, lsl #16
    add x1, x19, #0xf, lsl #12
    add x1, x1, #0xff0
    mov x2, x19
    mov x3, x20
    mov x4, x19
    mov x8, #220
    svc #0
    cbz x0, child
    cmp x0, #1001
    b.ne failed
    ldr w1, [x19]
    cmp w1, w0
    b.ne failed
    mov x8, #178
    svc #0
    cmp x0, #1000
    b.ne failed
1:  ldr w2, [x19, #4]
    cbnz w2, 2f
    add x0, x19, #4
    mov x1, #0
    mov x3, #0
    mov x8, #98
    svc #0
    cmp x0, #0
    b.eq 1b
    cmn x0, #11
    b.ne failed
    b 1b
2:  cmp w2, #77
    b.ne failed
3:  ldr w2, [x19]
    cbz w2, 4f
    mov x0, x19
    mov x1, #0
    mov x3, #0
    mov x8, #98
    svc #0
    b 3b
4:  mrs x0, tpidr_el0
    cmp x0, x26
    b.ne failed
    cmp x25, #777
    b.ne failed
    umov w0, v0.b[0]
    cmp w0, #0x11
    b.ne failed
    b passed
child:
    mrs x0, tpidr_el0
    cmp x0, x20
    b.ne failed
    umov w0, v0.b[0]
    cmp w0, #0x11
    b.ne failed
    movi v0.16b, #0x22
    mov x25, #999
    mov w0, #77
    str w0, [x19, #4]
    add x0, x19, #4
    mov x1, #1
    mov x2, #1
    mov x8, #98
    svc #0
    mov x0, #0
    mov x8, #93
    svc #0
#elif CASE == 2
    // Real relative timeout, without another runnable thread or fake wakeup.
    mov x0, #0
    str x0, [x19, #16]
    mov x0, #50000
    movk x0, #76, lsl #16 // 5,030,736 ns (about five milliseconds).
    str x0, [x19, #24]
    mov x0, x19
    mov x1, #0
    mov x2, #0
    add x3, x19, #16
    mov x8, #98
    svc #0
    cmn x0, #110
    b.ne failed
    b passed
#elif CASE == 3
    mov x0, x19
    mov x1, #0
    mov x2, #0
    mov x3, #0
    mov x8, #98
    svc #0
    b failed // The harness must report an unsupported wake source.
#elif CASE == 4
    mov x0, #0
    str x0, [x0] // Must remain a real unhandled fault.
    b failed
#endif
passed:
    mov x0, #1
    adr x1, message
    mov x2, #(message_end-message)
    mov x8, #64
    svc #0
    mov x0, #0
    mov x8, #94
    svc #0
failed:
    mov x0, #17
    mov x8, #94
    svc #0
message: .ascii "HALLOW Linux thread lifecycle\n"
message_end:
