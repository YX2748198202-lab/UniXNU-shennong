// Enter the board firmware volume in the ABL-loaded Image without copying it.
.section .text.entry,"ax"
.globl FirmwareEntry
FirmwareEntry:
    adr     x1, FirmwareEntry
    b       Start
    .quad   0x80000
    .quad   IMAGE_SIZE
    .quad   0xa
    .quad   0, 0, 0
    .ascii  "ARM\x64"
    .long   0

Start:
    ldr     x9, =IMAGE_BASE
    cmp     x1, x9
    b.ne    Stop
    mrs     x9, CurrentEL
    cmp     x9, #4
    b.ne    Stop
    mrs     x9, sctlr_el1
    tst     x9, #1
    b.ne    Stop
    tbnz    x9, #2, Stop
    tst     x0, #7
    b.ne    Stop
    ldr     x9, =FDT_WINDOW_BASE
    cmp     x0, x9
    b.lo    Stop
    ldr     x9, =FDT_WINDOW_END - 0x200000
    cmp     x0, x9
    b.hi    Stop

    msr     daifset, #0xf
    mov     x19, x0
    adr     x9, ShimStackTop
    mov     sp, x9
    mov     w2, #1
    bl      H1FirmwareMarker
    cbz     w0, Stop
    mov     x0, x19
    ldr     x9, =FD_BASE
    dsb     sy
    ic      iallu
    dsb     sy
    isb
    br      x9

Stop:
    wfe
    b       Stop
    .ltorg

.balign 16
    .space 1024
ShimStackTop:
