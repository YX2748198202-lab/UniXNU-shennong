#!/usr/bin/env python3
"""Read back the shennong FD emitted by build-shennong-uefi-fv.py."""

import hashlib
import lzma
import re
import struct
from uuid import UUID

FFS2 = UUID("8c8ce578-8a3d-4f1c-9935-896185c32dd3")
CONTAINER = UUID("9e21fd93-9c72-4c15-8c4b-e77f1db2d792")
LZMA_GUID = UUID("ee4e5898-3914-4259-9d6e-dc7bd79403cf")
APRIORI = UUID("fc510ee7-ffdc-11d4-bd41-0080c73c8881")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def u24(data, offset):
    return int.from_bytes(data[offset:offset + 3], "little")


def files(volume):
    require(len(volume) >= 72, "Truncated firmware volume")
    length, signature, flags, header = struct.unpack_from("<Q4sIH", volume, 32)
    require(length == len(volume) and signature == b"_FVH" and flags & 0x800
            and volume[55] == 2 and volume[16:32] == FFS2.bytes_le,
            "Unexpected firmware volume header")
    require(72 <= header <= length and header % 2 == 0
            and sum(struct.unpack_from(f"<{header // 2}H", volume)) % 65536 == 0,
            "Invalid firmware volume header checksum")
    blocks, block_bytes, zero1, zero2 = struct.unpack_from("<4I", volume, 56)
    require(blocks * block_bytes == length and (zero1, zero2) == (0, 0),
            "Unexpected firmware volume block map")
    offset = (header + 7) & ~7
    result = {}
    while offset + 24 <= length and volume[offset:offset + 24] != b"\xff" * 24:
        guid = UUID(bytes_le=volume[offset:offset + 16])
        check, kind, attributes = volume[offset + 17:offset + 20]
        size = u24(volume, offset + 20)
        state = volume[offset + 23]
        end = offset + size
        require(24 <= size and end <= length and not attributes & 1, "Invalid FFS bounds")
        require(state == 0xf8 and (sum(volume[offset:offset + 24]) - check - state) % 256 == 0,
                f"Invalid FFS header for {guid}")
        body = volume[offset + 24:end]
        require((sum(body) + check) % 256 == 0 if attributes & 0x40 else check == 0xaa,
                f"Invalid FFS data checksum for {guid}")
        if kind != 0xf0:
            require(guid not in result, f"Repeated FFS GUID {guid}")
            result[guid] = kind, offset + 24, body
        offset = (end + 7) & ~7
    require(all(byte == 0xff for byte in volume[offset:]), "Unexpected firmware volume tail")
    return result


def sections(data):
    offset = 0
    while offset < len(data):
        require(offset + 4 <= len(data), "Truncated FFS section")
        size = u24(data, offset)
        end = offset + size
        require(4 <= size and end <= len(data), "Invalid FFS section size")
        yield data[offset + 3], offset + 4, data[offset + 4:end]
        offset = (end + 3) & ~3


def check_pe(data, module):
    """Check that the embedded EFI image enters a mapped ARM64 code section."""
    require(len(data) >= 64 and data[:2] == b"MZ", f"Missing DOS header in {module}")
    pe, = struct.unpack_from("<I", data, 0x3c)
    require(64 <= pe <= len(data) - 24 and data[pe:pe + 4] == b"PE\0\0",
            f"Missing PE signature in {module}")
    machine, count = struct.unpack_from("<HH", data, pe + 4)
    optional, = struct.unpack_from("<H", data, pe + 20)
    start = pe + 24
    table = start + optional
    require(machine == 0xaa64 and optional >= 112 and table + count * 40 <= len(data),
            f"Invalid ARM64 PE headers in {module}")
    magic, = struct.unpack_from("<H", data, start)
    entry, = struct.unpack_from("<I", data, start + 16)
    subsystem, = struct.unpack_from("<H", data, start + 68)
    want_subsystem = 10 if module == "UniXNU" else 12 if module in {
        "CapsuleRuntimeDxe", "VariableRuntimeDxe", "ResetSystemRuntimeDxe",
        "EmbeddedMonotonicCounter", "RealTimeClock", "RuntimeDxe"
    } else 11
    require(magic == 0x20b and entry != 0 and subsystem == want_subsystem,
            f"Unexpected EFI subsystem or entry in {module}")
    for offset in range(table, table + count * 40, 40):
        virtual_bytes, virtual, raw_bytes, raw = struct.unpack_from("<4I", data, offset + 8)
        attributes, = struct.unpack_from("<I", data, offset + 36)
        if virtual <= entry < virtual + min(virtual_bytes, raw_bytes):
            require(raw + raw_bytes <= len(data) and attributes & 0x20000000,
                    f"EFI entry is outside executable bytes in {module}")
            return
    raise ValueError(f"No mapped EFI entry in {module}")


def verify(fd, sources, build_dir, pcds, report):
    sources = {UUID(guid): inf for guid, inf in sources.items()}
    sec_guid = next(guid for guid, inf in sources.items() if inf == "SiliciumPkg/Sec/Sec.inf")
    pcd_guid = next(guid for guid, inf in sources.items() if inf.endswith("/PCD/Dxe/Pcd.inf"))
    data = fd.read_bytes()
    outer = files(data)
    require(outer.keys() == {sec_guid, CONTAINER} and outer[sec_guid][0] == 3
            and outer[CONTAINER][0] == 11, "Unexpected outer FV modules")
    _, sec_offset, sec = outer[sec_guid]
    [(te_offset, te)] = [(offset, body) for kind, offset, body in sections(sec) if kind == 0x12]
    require(len(te) >= 40, "Truncated SEC TE header")
    signature, machine, number, _, stripped, entry = struct.unpack_from("<HHBBHI", te)
    branch, = struct.unpack_from("<I", data)
    target = (((branch & 0x3ffffff) ^ 0x2000000) - 0x2000000) * 4
    require((signature, machine) == (0x5a56, 0xaa64) and number > 0 and stripped >= 40
            and branch >> 26 == 5 and target == sec_offset + te_offset + entry - stripped + 40
            and sec_offset + te_offset + 40 <= target < sec_offset + te_offset + len(te),
            "SEC ARM64 reset vector does not enter the embedded TE module")

    [(kind, _, guided)] = sections(outer[CONTAINER][2])
    require(kind == 2 and len(guided) >= 20 and guided[:16] == LZMA_GUID.bytes_le
            and struct.unpack_from("<HH", guided, 16) == (24, 1),
            "Unexpected nested FV compression header")
    reference = (build_dir / "FV/FVMAIN.Fv").read_bytes()
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE, memlimit=64 << 20)
    decoded = decoder.decompress(guided[20:], max_length=len(reference) + 9)
    require(decoder.eof and not decoder.unused_data and len(decoded) == len(reference) + 8,
            "Unexpected decompressed FV length")
    require([(kind, body) for kind, _, body in sections(decoded)] ==
            [(0x19, b""), (0x17, reference)], "Nested FV differs from the generated FV")
    inner = files(reference)
    require(inner.keys() == (sources.keys() - {sec_guid}) | {APRIORI},
            "Unexpected inner FV module set")
    require(inner[APRIORI][0] == 2 and
            [(typ, body) for typ, _, body in sections(inner[APRIORI][2])] ==
            [(0x19, pcd_guid.bytes_le)], "Unexpected DXE APRIORI dispatch")

    built = {}
    for guid, inf in sources.items():
        if guid == sec_guid:
            continue
        file_type, _, content = inner[guid]
        contents = list(sections(content))
        [name] = [body.decode("utf-16-le").rstrip("\0")
                  for typ, _, body in contents if typ == 0x15]
        require(re.fullmatch(r"[a-zA-Z0-9_]+", name), f"Invalid UI name for {inf}")
        [pe] = [body for typ, _, body in contents if typ == 0x10]
        want_type = 5 if name == "DxeCore" else 9 if name == "UniXNU" else 7
        require(file_type == want_type and pe == (build_dir / "AARCH64" / f"{name}.efi").read_bytes(),
                f"Unexpected FFS type or EFI bytes for {inf}")
        check_pe(pe, name)
        built[name] = hashlib.sha256(pe).hexdigest()

    build_report = report.read_text()
    for name, value in pcds.items():
        values = set(re.findall(rf"^\s*(?:\*\w\s+)?{name}\s*:\s*(?:FIXED|FLAG)\s+"
                                r"\(BOOLEAN\)\s*=\s*([01])\s*$", build_report, re.M))
        require(values == {str(value)}, f"Unexpected build PCD {name}: {values}")
    nv_addresses = set(re.findall(
        r"^\s*PcdEmuVariableNvStoreReserved\s*:\s*FIXED\s+\(UINT64\)\s*=\s*(0x[0-9a-fA-F]+)",
        build_report, re.M,
    ))
    require(nv_addresses == {"0x0"}, "Variable store does not use a private RAM allocation")
    for module, library in (("VariableRuntimeDxe", "BaseVariableFlashInfoLib"),
                            ("CapsuleRuntimeDxe", "DxeCapsuleLibNull"),
                            ("BdsDxe", "PlatformBootManagerLibNull")):
        match = re.search(rf"^Module Name:\s+{module}\n(.*?)(?=^Module Name:|\Z)",
                          build_report, re.M | re.S)
        require(match and f"/{library}/{library}.inf" in match[1],
                f"Unexpected library binding for {module}")
    return {"fd_sha256": hashlib.sha256(data).hexdigest(), "sec_entry_offset": target,
            "inner_fv_sha256": hashlib.sha256(reference).hexdigest(), "efi_sha256": built,
            "verified_pcds": pcds}
