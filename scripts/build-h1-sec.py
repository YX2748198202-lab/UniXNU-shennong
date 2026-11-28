#!/usr/bin/env python3
"""Build a shennong v0 download image with one position-independent SEC file."""
import argparse
import gzip
import hashlib
from pathlib import Path
import struct
import subprocess
import uuid
import zlib


PAGE = 4096
STOCK_DTB_SHA256 = "f7786201dc7e33ff318f7803bf448e999b1a7bf55e390af70cb76f4202581403"
FFS2 = uuid.UUID("8c8ce578-8a3d-4f1c-9935-896185c32dd3")
H1_SEC = uuid.UUID("66750a63-902b-4408-9b1a-7d9ff412b5c1")


def require(condition, description):
    if not condition:
        raise ValueError(description)


def align(value, boundary):
    return (value + boundary - 1) & -boundary


def size3(value):
    return value.to_bytes(3, "little")


def pe_entry(pe):
    """Verify that the PE can be executed at its file location without fixups."""
    require(pe[:2] == b"MZ", "SEC file has no DOS header")
    nt = struct.unpack_from("<I", pe, 0x3c)[0]
    require(pe[nt:nt + 4] == b"PE\0\0", "SEC file has no PE header")
    machine, sections = struct.unpack_from("<HH", pe, nt + 4)
    optional_size = struct.unpack_from("<H", pe, nt + 20)[0]
    optional = nt + 24
    magic = struct.unpack_from("<H", pe, optional)[0]
    entry = struct.unpack_from("<I", pe, optional + 16)[0]
    subsystem = struct.unpack_from("<H", pe, optional + 68)[0]
    require(machine == 0xaa64 and magic == 0x20b and subsystem == 11,
            "SEC PE must be ARM64 EFI boot service code")
    require(not any(pe[optional + 112:optional + optional_size]), "SEC PE has a data directory")
    table = optional + optional_size
    executable_entry = False
    for index in range(sections):
        header = table + index * 40
        virtual_size, rva, raw_size, raw = struct.unpack_from("<4I", pe, header + 8)
        flags = struct.unpack_from("<I", pe, header + 36)[0]
        require(rva == raw and 0 < virtual_size <= raw_size and raw + raw_size <= len(pe),
                "SEC PE section needs a loader or unbacked RAM")
        if flags & 0x20000000 and rva <= entry < rva + virtual_size:
            executable_entry = True
    require(executable_entry, "SEC entry is outside executable bytes")
    return entry


def make_payload(pe):
    # Align the XIP PE to an ARM64 ADRP page so all PE-relative references
    # remain valid even when the bootloader chooses a different load address.
    padding_size = PAGE - (64 + 72 + 24 + 4)
    padding = size3(padding_size) + b"\x19" + bytes(padding_size - 4)
    sections = padding + size3(4 + len(pe)) + b"\x10" + pe
    ffs = bytearray(H1_SEC.bytes_le + b"\0\xaa\x03\0" + size3(24 + len(sections)) + b"\x07")
    ffs[16] = -(sum(ffs) - ffs[17] - ffs[23]) & 0xff
    ffs[23] ^= 0xff
    volume_size = align(72 + len(ffs) + len(sections), PAGE)
    volume = bytearray(16) + FFS2.bytes_le
    volume += struct.pack("<Q4sIHHHBB", volume_size, b"_FVH", 0x0004feff, 72, 0, 0, 0, 2)
    volume += struct.pack("<4I", volume_size // PAGE, PAGE, 0, 0)
    struct.pack_into("<H", volume, 50, -sum(struct.unpack("<36H", volume)) & 0xffff)
    volume += ffs + sections
    volume += b"\xff" * (volume_size - len(volume))

    target = 64 + 72 + 24 + len(padding) + 4 + pe_entry(pe)
    require(target % 4 == 0 and (target - 4) // 4 < 1 << 25, "SEC branch is out of range")
    # ADR x1, . puts the real loaded Image address in x1. B enters the SEC PE.
    header = struct.pack("<II6QII", 0x10000001, 0x14000000 | ((target - 4) // 4),
                         0x80000, 64 + volume_size, 0xa, 0, 0, 0, 0x644d5241, 0)
    return header + volume


def pack(payload, dtb, reference):
    # Copy only the reviewed legacy v0 envelope parameters, including its empty
    # ramdisk, second stage and command line. The kernel field is rebuilt.
    require(reference[:8] == b"ANDROID!" and len(reference) >= PAGE, "expected Android v0 reference")
    fields = struct.unpack_from("<10I", reference, 8)
    require(fields[1:9] == (0x8000, 0, 0, 0, 0, 0x1e00000, PAGE, 0),
            "unexpected Android v0 reference fields")
    require(not any(reference[48:576] + reference[608:PAGE]), "reference has an extra header payload")
    kernel = gzip.compress(payload, mtime=0) + dtb
    header = bytearray(reference[:PAGE])
    struct.pack_into("<I", header, 8, len(kernel))
    identifier = hashlib.sha1(kernel + struct.pack("<3I", len(kernel), 0, 0)).digest()
    header[576:608] = identifier.ljust(32, b"\0")

    image = bytes(header) + kernel + bytes(align(len(kernel), PAGE) - len(kernel))
    decoder = zlib.decompressobj(wbits=31)
    observed = decoder.decompress(image[PAGE:PAGE + len(kernel)], len(payload) + 1)
    require(decoder.eof and observed == payload and decoder.unused_data == dtb,
            "v0 gzip member or appended FDT did not round trip")
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dtb", required=True, type=Path)
    parser.add_argument("--reference-v0", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--clang", default="clang-21")
    parser.add_argument("--link", default="lld-link-21")
    parser.add_argument("--measure", action="store_true", help="display entry EL, image base, FDT base and FDT size")
    args = parser.parse_args()

    dtb = args.dtb.read_bytes()
    require(hashlib.sha256(dtb).hexdigest() == STOCK_DTB_SHA256, "wrong stock slot-B merged FDT")
    require(struct.unpack_from(">II", dtb) == (0xd00dfeed, len(dtb)), "invalid FDT header")
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    source = Path(__file__).resolve().parents[1] / "package" / "ShennongProbe"
    compile_flags = (
        "--target=aarch64-pc-windows-msvc", "-ffreestanding", "-fno-stack-protector",
        "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-vectorize",
        "-fno-slp-vectorize", "-mgeneral-regs-only", "-Os", "-Wall", "-Wextra", "-Werror",
    )
    if args.measure:
        compile_flags += ("-DH1_MEASURE",)
    for name, extension in (("entry", "S"), ("draw", "c")):
        subprocess.run([args.clang, *compile_flags, "-c", str(source / f"H1Sec.{extension}"),
                        "-o", f"{name}.obj"], cwd=args.out, check=True)
    subprocess.run([args.link, "/machine:arm64", "/subsystem:efi_boot_service_driver",
                    "/entry:H1Entry", "/nodefaultlib", "/driver", "/align:512", "/filealign:512",
                    "/timestamp:0", "/out:sec.efi", "entry.obj", "draw.obj"],
                   cwd=args.out, check=True)
    payload = make_payload((args.out / "sec.efi").read_bytes())
    (args.out / "Image").write_bytes(payload)
    (args.out / "H1.fv").write_bytes(payload[64:])
    image = pack(payload, dtb, args.reference_v0.read_bytes())
    name = "shennong-h1-measure.img" if args.measure else "shennong-h1-sec.img"
    (args.out / name).write_bytes(image)
    print(f"ARM64 Image: {len(payload)} bytes; FV: {len(payload) - 64} bytes")
    print(f"Android v0 image: {len(image)} bytes; SHA-256 {hashlib.sha256(image).hexdigest()}")


if __name__ == "__main__":
    main()
