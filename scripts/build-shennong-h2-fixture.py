#!/usr/bin/env python3
"""Build a partition-free Mach-O and ADT that mark DarwinBoot handoff."""
import argparse
from pathlib import Path
import struct
import subprocess

MACH_BASE = 0xFFFFFFF007004000
ENTRY_OFFSET = 0x1000


def adt_node(name, properties=(), children=()):
    items = [("name", name.encode("ascii") + b"\0"), *properties]
    result = bytearray(struct.pack("<II", len(items), len(children)))
    for key, value in items:
        result += struct.pack("<32sI", key.encode("ascii"), len(value))
        result += value + bytes(-len(value) % 4)
    return result + b"".join(children)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mmu-entry-control", action="store_true",
                        help="observe handoff before disabling translation from the fixture")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(mode=0o700)
    source = Path(__file__).resolve().parents[1] / "package/ShennongProbe/H2Handoff.S"
    defines = ["-DH2_MMU_ENTRY_CONTROL"] if args.mmu_entry_control else []
    subprocess.run(["clang", "--target=aarch64-none-elf", *defines, "-c", source, "-o", "entry.o"],
                   cwd=output, check=True)
    subprocess.run(["ld.lld", f"-Ttext={MACH_BASE + ENTRY_OFFSET:#x}", "-e", "_start",
                    "entry.o", "-o", "entry.elf"], cwd=output, check=True)
    subprocess.run(["llvm-objcopy", "-O", "binary", "entry.elf", "entry.bin"], cwd=output, check=True)
    entry = (output / "entry.bin").read_bytes()
    if not 0 < len(entry) <= ENTRY_OFFSET:
        raise ValueError("handoff fixture must fit one entry page")

    # Mach-O header, __TEXT and ARM_THREAD_STATE64 follow the pinned
    # DarwinBoot Test/make-fixtures.py, with no filesystem or kernel services.
    size = 2 * ENTRY_OFFSET
    text = struct.pack("<II16sQQQQiiII", 0x19, 72, b"__TEXT", MACH_BASE, size, 0, size, 5, 5, 0, 0)
    thread = bytearray(272)
    struct.pack_into("<Q", thread, 256, MACH_BASE + ENTRY_OFFSET)
    commands = text + struct.pack("<IIII", 5, 288, 6, 68) + thread
    image = bytearray(size)
    image[:32] = struct.pack("<8I", 0xFEEDFACF, 0x100000C, 0, 2, 2, len(commands), 0, 0)
    image[32:32 + len(commands)] = commands
    image[ENTRY_OFFSET:ENTRY_OFFSET + len(entry)] = entry
    (output / "kernel.macho").write_bytes(image)

    # DarwinBoot fills these 32 initially empty exclusions from its real EFI map.
    chosen = adt_node("chosen", [("darwinboot-memory-excluded", bytes(32 * 16))])
    (output / "kernel.macho.adt").write_bytes(adt_node("device-tree", children=[chosen]))


if __name__ == "__main__":
    main()
