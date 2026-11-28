// Position-independent SEC entry for the Android download-boot envelope.
// x0 is the ABL FDT. The envelope's first instruction saves its base in x1.
.text
.balign 4
.globl H1Entry
H1Entry:
    tst     x1, #0xfff
    b.ne    4f
    mrs     x9, CurrentEL
    cmp     x9, #4
    b.eq    1f
    cmp     x9, #8
    b.ne    4f
    mrs     x9, sctlr_el2
    b       2f
1:
    mrs     x9, sctlr_el1
2:
    tst     x9, #1
    b.ne    4f
    tbnz    x9, #2, 4f
    msr     daifset, #0xf
    cbz     x0, 4f
    tst     x0, #7
    b.ne    4f
    lsr     x9, x0, #48
    cbnz    x9, 4f

    // Ensure the candidate and the entire possible FDT window are disjoint
    // before the first store, including the C prologue.
    ldr     x9, [x1, #16]
    add     x9, x1, x9
    cmp     x0, x9
    b.hs    3f
    add     x10, x0, #0x200, lsl #12
    cmp     x10, x1
    b.hi    4f
3:
    adr     x10, H1StackTop
    mov     sp, x10
#ifdef H1_MEASURE
    mrs     x2, CurrentEL
#endif
    bl      H1Draw
4:
    wfe
    b       4b

// Materialize scratch RAM inside the loaded image rather than using a board
// address, the inherited stack or an unallocated BSS.
.balign 16
H1Stack:
    .space 1024
H1StackTop:
