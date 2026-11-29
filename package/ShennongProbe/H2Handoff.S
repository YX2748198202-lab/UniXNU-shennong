// SPDX-License-Identifier: BSD-2-Clause-Patent
// Visible proof of the Darwin ABI entry on shennong after ExitBootServices.
.text
.global _start
_start:
    mrs x1, CurrentEL
    cmp x1, #4
    b.ne stop
    mrs x1, sctlr_el1
    mov x2, #0x1005
    tst x1, x2
    b.ne stop
    ldr w1, [x0]
    mov w2, #0x20002
    cmp w1, w2
    b.ne stop

    // Validate the physical kernel base from boot_args using the entry offset.
    ldr x1, [x0, #0x10]
    adr x2, _start
    sub x2, x2, x1
    cmp x2, #0x1000
    b.ne stop
    ldr x1, [x0, #0x478]
    mov x2, #0x2000000
    cmp x1, x2
    b.lo stop
    ldr x2, [x0, #0x18]
    cmp x1, x2
    b.hi stop

    // Match the inherited shennong splash reservation checked by H1Sec.c.
    ldp x1, x2, [x0, #0x28]
    ldr x3, =0xfc400000
    cmp x1, x3
    b.ne stop
    cmp x2, #1
    b.ne stop
    ldp x2, x3, [x0, #0x38]
    mov x4, #5760
    cmp x2, x4
    b.ne stop
    cmp x3, #1440
    b.ne stop
    ldp x3, x4, [x0, #0x48]
    cmp x3, #256
    b.lo stop
    cmp x4, #32
    b.ne stop

    // Magenta distinguishes the fixture entry from DarwinEnter's green band.
    mov w2, #0x00ff
    movk w2, #0xffff, lsl #16
    mov x3, #1440
    lsl x3, x3, #8
draw:
    str w2, [x1], #4
    subs x3, x3, #1
    b.ne draw
    dsb sy
stop:
    wfe
    b stop
