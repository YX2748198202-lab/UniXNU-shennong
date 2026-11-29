// SPDX-License-Identifier: BSD-2-Clause-Patent
// Visible proof of the Darwin ABI entry on shennong after ExitBootServices.
.text

#ifdef H2_MMU_ENTRY_CONTROL
// A 50-row marker on the shennong splash left by the authenticated stock FDT.
// x0 holds boot_args and x9 holds the original SCTLR. Preserve both.
.macro H2EntryMarker RowOffset, Low, High
    ldr x10, =0xfc400000 + \RowOffset
    mov w11, #\Low
    movk w11, #\High, lsl #16
    mov x12, #36000
.Ldraw_entry\@:
    stp w11, w11, [x10], #8
    subs x12, x12, #1
    b.ne .Ldraw_entry\@
    dsb sy
.endm
#endif

.global _start
_start:
    mrs x1, CurrentEL
    cmp x1, #4
    b.ne stop
#ifdef H2_MMU_ENTRY_CONTROL
    mrs x9, sctlr_el1
    tbz x9, #0, stop

    // Violet at row 300 confirms the actual branch with SCTLR.M still set.
    H2EntryMarker 1728000, 0x60ff, 0xff80

    // The assembly and its constants fit on the entry page. Verify that
    // the transition block can still be fetched at its current address.
    adr x10, .Ldisable_mmu
    at s1e1r, x10
    isb
    mrs x11, par_el1
    tbnz x11, #0, .Ltranslation_failed
    ubfx x11, x11, #12, #40
    cmp x11, x10, lsr #12
    b.ne .Ltranslation_failed

    // White at row 350 confirms successful identity translation.
    H2EntryMarker 2016000, 0xffff, 0xffff
    bic x9, x9, #1
    bic x9, x9, #4
    bic x9, x9, #0x1000
    dsb sy
    .p2align 6
.Ldisable_mmu:
    msr sctlr_el1, x9
    isb
    tlbi vmalle1
    dsb sy
    isb
    b .Lcheck_native_entry

.Ltranslation_failed:
    // Orange at row 350 reports a translation fault or non-identity map.
    H2EntryMarker 2016000, 0x8000, 0xffff
    b stop
.Lcheck_native_entry:
#endif
    mrs x1, sctlr_el1
    mov x2, #0x1005
    tst x1, x2
    b.ne stop

    // Use the same shennong splash base and stride checked by H1Sec.c and
    // SimpleFbDxe. Paint on entry without dereferencing boot_args.
    ldr x1, =0xfc400000
    mov w2, #0xffff
    movk w2, #0xff00, lsl #16
    mov x3, #1440
    lsl x3, x3, #7
entry_band:
    str w2, [x1], #4
    subs x3, x3, #1
    b.ne entry_band
    dsb sy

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

    // Keep the cyan entry band and paint magenta underneath after ABI checks.
    mov w2, #0x00ff
    movk w2, #0xffff, lsl #16
    mov x3, #1440
    lsl x3, x3, #7
    add x1, x1, x3, lsl #2
draw:
    str w2, [x1], #4
    subs x3, x3, #1
    b.ne draw
    dsb sy
stop:
    wfe
    b stop
