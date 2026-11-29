#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Add the bounded shennong entry checkpoint to the pinned source XNU build."""
import argparse
from pathlib import Path
import hashlib
import json
import struct
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("kernel", type=Path, help="pinned source-built ARM64 Mach-O")
parser.add_argument("output", type=Path, help="new output directory")
args = parser.parse_args()
kernel = args.kernel
out = args.output
binary = kernel.read_bytes()
if hashlib.sha256(binary).hexdigest() != "9a721bf61a69866fbebe163429f8c49c999f1603cc9d3f370553420f471c02d1":
    parser.error("unexpected source XNU SHA-256")
out.mkdir(mode=0o700)
entry = 0xfffffff007418488
vector = 0xfffffff007419000
first = 0xfffffff00741a05c
witness_hook = first + 12
aligned_start = (entry + 63) & ~63

def le_u32(data, off):
    return struct.unpack_from('<I',data,off)[0]

def branch(at, target):
    delta=target-at
    assert delta%4==0 and -(1<<27)<=delta<(1<<27)
    return struct.pack('<I',0x14000000|((delta>>2)&0x3ffffff))

count=le_u32(binary,16)
offset=32
exec_segment=None
thread_entry=None
for _ in range(count):
    command,length=struct.unpack_from('<II',binary,offset)
    assert length>=8 and offset+length<=32+le_u32(binary,20)
    if command==0x19 and binary[offset+8:offset+24].rstrip(b'\0')==b'__TEXT_EXEC':
        assert le_u32(binary,offset+60)&4
        exec_segment=struct.unpack_from('<4Q',binary,offset+24)
    if command==5:
        assert thread_entry is None and length==288
        thread_entry,=struct.unpack_from('<Q',binary,offset+272)
    offset+=length
assert thread_entry==entry and exec_segment is not None
vm,span,fileoff,filesize=exec_segment
assert filesize<=span and fileoff+filesize<=len(binary)
def mapped(address):
    assert vm<=address<vm+filesize
    return fileoff+address-vm
assert binary[mapped(entry):mapped(entry)+4]==branch(entry,first)
assert all(b==0 for b in binary[mapped(entry)+4:mapped(vector)])
assert struct.unpack_from('<4I',binary,mapped(first))==(0xd510109f,0xd5034fdf,0xaa0003f4,0xd2800015)

asm=out/'entry.S'
asm.write_text(r'''// SPDX-License-Identifier: BSD-2-Clause-Patent
// In-memory startup witness for the audited ARM64 source build.
// DarwinBoot enters with x0=boot_args and x12=verified splash base.
.text
.p2align 2
.global _start, first_cpu_witness
_start:
    mrs x9, CurrentEL
    cmp x9, #4
    b.ne halt
    mov x17, #0xfc400000
    cmp x12, x17
    b.ne halt
    mrs x9, sctlr_el1
    tbz x9, #0, halt
    adr x10, transition
    at s1e1r, x10
    isb
    mrs x11, par_el1
    tbnz x11, #0, halt
    ubfx x11, x11, #12, #40
    cmp x11, x10, lsr #12
    b.ne halt
    bic x9, x9, #1
    bic x9, x9, #4
    bic x9, x9, #0x1000
    dsb sy
    .p2align 6
transition:
    msr sctlr_el1, x9
    isb
    tlbi vmalle1
    dsb sy
    isb
    mrs x9, sctlr_el1
    mov x10, #0x1005
    tst x9, x10
    b.ne halt

    // DarwinBoot BootArgs.h places Video at 0x28. The six values
    // are base, display mode, row bytes, width, height and depth.
    ldr x10, [x0, #0x28]
    cmp x10, x17
    b.ne halt
    ldp x10, x11, [x0, #0x38]
    mov x13, #5760
    cmp x10, x13
    b.ne halt
    cmp x11, #1440
    b.ne halt
    ldp x10, x11, [x0, #0x48]
    cmp x10, #500
    b.lo halt
    cmp x11, #32
    b.ne halt

    // Solid cyan spans rows 400–449 after XNU entry with MMU off.
    ldr x13, =(5760 * 400)
    add x13, x17, x13
    mov x14, #36000
    mov w15, #0xffff
    movk w15, #0xff00, lsl #16
1:
    stp w15, w15, [x13], #8
    subs x14, x14, #1
    b.ne 1b
    dsb sy
    b xnu_first_cpu

first_cpu_witness:
    // Reached after the original OSLAR_EL1, DAIFSet and x20 setup.
    // The orange rectangle spans rows 450–499.
    mov x17, #0xfc400000
    ldr x13, =(5760 * 450)
    add x13, x17, x13
    mov x14, #36000
    mov w15, #0x8000
    movk w15, #0xffff, lsl #16
2:
    stp w15, w15, [x13], #8
    subs x14, x14, #1
    b.ne 2b
    dsb sy
halt:
    wfe
    b halt
''')
subprocess.run(['clang','--target=aarch64-none-elf','-c',asm,'-o',out/'entry.o'],check=True)
subprocess.run(['ld.lld',f'-Ttext={aligned_start:#x}',f'--defsym=xnu_first_cpu={first:#x}','-e','_start',
                out/'entry.o','-o',out/'entry.elf'],check=True)
subprocess.run(['llvm-objcopy','-O','binary',out/'entry.elf',out/'entry.bin'],check=True)
patch=(out/'entry.bin').read_bytes()
assert 4<len(patch)<=vector-aligned_start
symbols = subprocess.check_output(['llvm-nm',out/'entry.elf'],text=True)
witness=next(int(line.split()[0],16) for line in symbols.splitlines() if line.endswith(' T first_cpu_witness'))
assert any(line == f'{aligned_start:016x} T _start' for line in symbols.splitlines())
assert aligned_start < witness < aligned_start+len(patch)
modified=bytearray(binary)
modified[mapped(entry):mapped(entry)+4] = branch(entry, aligned_start)
modified[mapped(aligned_start):mapped(aligned_start)+len(patch)] = patch
modified[mapped(witness_hook):mapped(witness_hook)+4]=branch(witness_hook,witness)
output=out/'kernel.macho'
output.write_bytes(modified)
assert len(modified)==len(binary)
diff=[(mapped(entry),4),(mapped(aligned_start),len(patch)),(mapped(witness_hook),4)]
summary={'sha256':hashlib.sha256(modified).hexdigest(),'original_sha256':hashlib.sha256(binary).hexdigest(),
         'entry':hex(entry),'first_cpu':hex(first),'witness_hook':hex(witness_hook),'witness_target':hex(witness),
         'modified_file_ranges':diff,'halt':'before original LDR of boot parameters and before installing the XNU exception vectors'}
(out/'entry.json').write_text(json.dumps(summary,indent=2)+'\n')
with (out/'entry.dis').open('w') as log:
    subprocess.run(['llvm-objdump','-d',f'--start-address={entry:#x}', f'--stop-address={witness_hook+4:#x}',output],stdout=log,check=True)
print(json.dumps(summary,indent=2))
