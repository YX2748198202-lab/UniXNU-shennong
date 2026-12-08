#!/usr/bin/env python3
"""Build a shennong v0 download image with one position-independent SEC file."""
import argparse
import gzip
import hashlib
from pathlib import Path
import random
import struct
import subprocess
import uuid
import zlib


PAGE = 4096
STOCK_DTB_SHA256 = "f7786201dc7e33ff318f7803bf448e999b1a7bf55e390af70cb76f4202581403"
OS4_STOCK_DTB_SHA256 = "6088a2918537d7d20f5d9f22b47c187b5f0800d4c98d2688977d74f1d2dc45f1"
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


def v0_id(kernel, ramdisk):
    identifier = hashlib.sha1(kernel)
    identifier.update(struct.pack("<I", len(kernel)))
    identifier.update(ramdisk)
    identifier.update(struct.pack("<II", len(ramdisk), 0))
    return identifier.digest().ljust(32, b"\0")


def pack(payload, dtb, reference, *, ramdisk=b"", ramdisk_address=0):
    # Reuse the reviewed legacy v0 header. Its ramdisk and second stage
    # are empty. An input ramdisk supplies an explicit v0 header address.
    require(reference[:8] == b"ANDROID!" and len(reference) >= PAGE, "expected Android v0 reference")
    fields = struct.unpack_from("<10I", reference, 8)
    require(fields[1:9] == (0x8000, 0, 0, 0, 0, 0x1e00000, PAGE, 0),
            "unexpected Android v0 reference fields")
    require(not any(reference[48:576] + reference[608:PAGE]), "reference has an extra header payload")
    require(0 <= ramdisk_address < 1 << 32 and bool(ramdisk) == bool(ramdisk_address)
            and ramdisk_address % PAGE == 0 and len(ramdisk) < 1 << 32,
            "ramdisk requires a nonzero, page-aligned v0 header address")
    kernel = gzip.compress(payload, mtime=0) + dtb
    header = bytearray(reference[:PAGE])
    struct.pack_into("<I", header, 8, len(kernel))
    struct.pack_into("<II", header, 16, len(ramdisk), ramdisk_address)
    header[576:608] = v0_id(kernel, ramdisk)

    image = (bytes(header) + kernel + bytes(align(len(kernel), PAGE) - len(kernel))
             + ramdisk + bytes(align(len(ramdisk), PAGE) - len(ramdisk)))
    readback_v0(image, payload, dtb, ramdisk, ramdisk_address)
    return image


def readback_v0(image, payload, dtb, ramdisk, ramdisk_address):
    require(image[:8] == b"ANDROID!" and len(image) >= PAGE, "expected Android v0 image")
    kernel_size, kernel_address, ramdisk_size, address, second_size, second_address, tags, page, version = (
        struct.unpack_from("<9I", image, 8)
    )
    require((kernel_address, second_size, second_address, tags, page, version)
            == (0x8000, 0, 0, 0x1e00000, PAGE, 0), "unexpected Android v0 image fields")
    kernel_end = PAGE + kernel_size
    offset = align(kernel_end, PAGE)
    end = offset + ramdisk_size
    require((ramdisk_size, address) == (len(ramdisk), ramdisk_address)
            and len(image) == align(end, PAGE), "v0 ramdisk boundary differs")
    require(not any(image[kernel_end:offset]) and not any(image[end:]), "nonzero v0 padding")
    require(image[offset:end] == ramdisk, "v0 ramdisk bytes differ")
    kernel = image[PAGE:kernel_end]
    require(image[576:608] == v0_id(kernel, ramdisk), "v0 header ID differs")
    decoder = zlib.decompressobj(wbits=31)
    observed = decoder.decompress(kernel, len(payload) + 1)
    require(decoder.eof and observed == payload and decoder.unused_data == dtb,
            "v0 gzip member or appended FDT did not round trip")
    return offset


def match_placement(payload, firmware, dtb):
    """Match the raw Image length and the page-rounded v0 kernel field."""
    require(len(firmware) > len(payload), "firmware must be larger than the SEC probe")
    require(firmware[56:60] == b"ARM\x64" and struct.unpack_from("<Q", firmware, 16)[0] == len(firmware),
            "expected a complete ARM64 Image with a matching declared length")
    goal = align(len(gzip.compress(firmware, mtime=0)) + len(dtb), PAGE)
    prefix = bytearray(payload)
    struct.pack_into("<Q", prefix, 16, len(firmware))
    tail_size = len(firmware) - len(prefix)
    noise = random.Random(0).randbytes(tail_size)
    zeros = bytes(tail_size)

    def candidate(noise_size):
        return prefix + noise[:noise_size] + zeros[noise_size:]

    # The measured SEC and its in-image stack are unchanged. Vary the amount
    # of compressible data after the firmware volume and check the final size.
    low, high = 0, tail_size
    while low < high:
        mid = (low + high) // 2
        size = len(gzip.compress(candidate(mid), mtime=0)) + len(dtb)
        if align(size, PAGE) < goal:
            low = mid + 1
        else:
            high = mid
    padded = candidate(low)
    require(align(len(gzip.compress(padded, mtime=0)) + len(dtb), PAGE) == goal,
            "could not match the firmware's page-rounded kernel field")
    return padded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dtb", required=True, type=Path)
    parser.add_argument("--reference-v0", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--clang", default="clang-21")
    parser.add_argument("--link", default="lld-link-21")
    parser.add_argument("--measure", action="store_true", help="display entry EL, image base, FDT base and FDT size")
    parser.add_argument("--match-payload", type=Path, metavar="ARM64_IMAGE",
                        help="with --measure, match the placement dimensions of a raw BootShim + FD")
    args = parser.parse_args()
    if args.match_payload and not args.measure:
        parser.error("--match-payload requires --measure")

    dtb = args.dtb.read_bytes()
    allowed_digests = {STOCK_DTB_SHA256}
    if args.measure and not args.match_payload:
        allowed_digests.add(OS4_STOCK_DTB_SHA256)
    require(hashlib.sha256(dtb).hexdigest() in allowed_digests, "unexpected stock merged FDT for this diagnostic")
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
    volume = payload[64:]
    if args.match_payload:
        payload = match_placement(payload, args.match_payload.read_bytes(), dtb)
    image = pack(payload, dtb, args.reference_v0.read_bytes())
    if args.match_payload:
        name = "shennong-sec-placement.img"
        kernel_size, = struct.unpack_from("<I", image, 8)
        print(f"v0 kernel field: {kernel_size} bytes, {align(kernel_size, PAGE)} bytes page-rounded")
    else:
        name = "shennong-h1-measure.img" if args.measure else "shennong-h1-sec.img"
    (args.out / "Image").write_bytes(payload)
    (args.out / "H1.fv").write_bytes(volume)
    (args.out / name).write_bytes(image)
    print(f"ARM64 Image: {len(payload)} bytes; FV: {len(volume)} bytes")
    print(f"Android v0 image: {len(image)} bytes; SHA-256 {hashlib.sha256(image).hexdigest()}")


if __name__ == "__main__":
    main()
