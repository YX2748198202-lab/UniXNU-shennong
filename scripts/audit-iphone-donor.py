#!/usr/bin/env python3
"""Audit original iPhone donor metadata and optionally inspect an APFS image on macOS."""

import argparse
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from types import SimpleNamespace
import zipfile

ROOT = Path(__file__).resolve().parents[1]
IDENTITY = ("iPhone17,1", "d93ap", 0x8140, 0x0C)
VARIANTS = {
    "Customer Erase Install (IPSW)": "Erase",
    "Customer Upgrade Install (IPSW)": "Update",
}
IMAGES = ("OS", "Cryptex1,SystemOS")
SMALL_COMPONENTS = {
    "SystemVolume": b"isys",
    "Cryptex1,SystemVolume": b"cssy",
    "KernelCache": b"krnl",
    "DeviceTree": b"dtre",
    "StaticTrustCache": b"trst",
    "Cryptex1,SystemTrustCache": b"trcs",
}
MACHO_COMPONENTS = {
    "com.apple.filesystems.apfs",
    "com.apple.driver.AppleMobileFileIntegrity",
    "com.apple.kext.CoreTrust",
    "com.apple.security.AppleImage4",
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def select_identities(manifest, version, build):
    product, board, chip, board_id = IDENTITY
    require(manifest["ProductBuildVersion"] == build and manifest["ProductVersion"] == version,
            "Unexpected donor version or build")
    require(product in manifest["SupportedProductTypes"], "IPSW does not support the donor ProductType")
    result = {}
    for entry in manifest["BuildIdentities"]:
        info = entry["Info"]
        variant = info["Variant"]
        if (info["DeviceClass"] != board or variant not in VARIANTS
                or int(entry["ApChipID"], 16) != chip or int(entry["ApBoardID"], 16) != board_id):
            continue
        mode = VARIANTS[variant]
        require(info["RestoreBehavior"] == mode and mode not in result,
                f"Unexpected or duplicate restore identity for {variant}")
        result[mode] = entry["Manifest"]
    require(result.keys() == set(VARIANTS.values()), "Missing donor erase or upgrade identity")
    return result


def component_records(archive, identities, cache, der):
    records = {}
    for name in (*IMAGES, *SMALL_COMPONENTS):
        erase, update = (identities[mode][name] for mode in ("Erase", "Update"))
        member = erase["Info"]["Path"]
        personalizes = name in SMALL_COMPONENTS
        require(erase["Digest"] == update["Digest"] and len(erase["Digest"]) == 48,
                f"{name} has different or invalid manifest SHA-384")
        require(all(item["Info"]["Path"] == member and item["Info"]["Personalize"] is personalizes
                    for item in (erase, update)), f"{name} disagrees across restore identities")
        info = archive.getinfo(member)
        record = {"member": member, "bytes": info.file_size, "zip_crc32": f"{info.CRC:08x}",
                  "manifest_sha384": erase["Digest"].hex(), "personalize": personalizes}
        if name in IMAGES:
            with archive.open(info) as source:
                require(source.read(4) == b"AEA1", f"{name} has unexpected container magic")
            record["container"] = "AEA1"
        else:
            limit = (128 if name == "KernelCache" else 4) << 20
            require(0 < info.file_size <= limit, f"{name} exceeds audit read limit")
            data = archive.read(info)
            require(hashlib.sha384(data).digest() == erase["Digest"], f"{name} digest differs from manifest")
            tag, start, size = der(data, 0)
            require(tag == 0x30 and start + size == len(data), f"{name} has invalid DER extent")
            tag, first, size = der(data, start)
            require(tag == 0x16 and data[first:first + size] == b"IM4P", f"{name} is not an IM4P")
            tag, first, size = der(data, first + size)
            payload_type = data[first:first + size]
            expected = SMALL_COMPONENTS[name]
            require(tag == 0x16 and payload_type == expected,
                    f"{name} has IM4P type {payload_type!r}, expected {expected!r}")
            if name == "KernelCache":
                cache.write_bytes(data)
            record.update(sha256=hashlib.sha256(data).hexdigest(), im4p_type=payload_type.decode("ascii"))
        records[name] = record
    return records


def inspect_kernel(path, pin):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    require(not pin or digest == pin, "Decompressed KernelCache differs from its pin")
    from struct import unpack_from

    require(len(data) >= 32, "Truncated Mach-O header")
    magic, cpu, subtype, filetype, count, command_bytes, _, _ = unpack_from("<8I", data)
    require(magic == 0xFEEDFACF, "Expected a little-endian Mach-O header")
    require(cpu == 0x0100000C and subtype & 0xFF == 2 and filetype == 0xC,
            "Expected a 64-bit ARM64e Mach-O fileset")
    cursor = 32
    end = cursor + command_bytes
    require(end <= len(data), "Load commands exceed the kernelcache extent")
    members = set()
    for _ in range(count):
        require(cursor + 8 <= end, "Truncated Mach-O load command")
        command, size = unpack_from("<2I", data, cursor)
        require(size >= 8 and size % 8 == 0 and cursor + size <= end, "Invalid Mach-O load command")
        if command == 0x80000035:
            require(size >= 32, "Truncated LC_FILESET_ENTRY")
            offset, name_offset = unpack_from("<QI", data, cursor + 16)
            require(32 <= name_offset < size and offset + 4 <= len(data), "Invalid fileset member bounds")
            name_end = data.find(b"\0", cursor + name_offset, cursor + size)
            require(name_end != -1 and data[offset:offset + 4] == b"\xcf\xfa\xed\xfe",
                    "Invalid fileset member name or Mach-O header")
            member = data[cursor + name_offset:name_end].decode("ascii")
            require(member not in members, f"Duplicate fileset member {member}")
            members.add(member)
        cursor += size
    require(cursor == end, "Mach-O load command extent mismatch")
    missing = MACHO_COMPONENTS - members
    require(not missing, f"Missing expected security or APFS fileset entries: {', '.join(sorted(missing))}")
    return {"sha256": digest, "bytes": len(data), "cpu_subtype": f"0x{subtype:08x}", "fileset_entries": len(members),
            "selected_components": sorted(MACHO_COMPONENTS), "historical_pin_matched": bool(pin)}


def macos_plist(command):
    result = subprocess.run(command, capture_output=True)
    require(result.returncode == 0, f"{Path(command[0]).name} {command[1]} failed ({result.returncode})")
    return plistlib.loads(result.stdout)


def volume_inventory(image):
    attached = macos_plist(["/usr/bin/hdiutil", "attach", "-readonly", "-nomount", "-plist", str(image)])
    attached_ids = set()
    whole_disk = None
    try:
        for entity in attached["system-entities"]:
            dev = entity.get("dev-entry", "").removeprefix("/dev/")
            if not re.fullmatch(r"disk[0-9]+(?:s[0-9]+)*", dev):
                continue
            attached_ids.add(dev)
            if whole_disk is None and re.fullmatch(r"disk[0-9]+", dev):
                whole_disk = dev
        require(whole_disk is not None, "hdiutil reported no base device")
        layout = macos_plist(["/usr/sbin/diskutil", "apfs", "list", "-plist"])
        volumes = []
        for container in layout["Containers"]:
            stores = {store.get("DeviceIdentifier") for store in container.get("PhysicalStores", [])}
            if stores & attached_ids:
                volumes.extend(
                    {"uuid": volume["APFSVolumeUUID"], "roles": volume.get("Roles", [])}
                    for volume in container.get("Volumes", [])
                )
        require(volumes, "No APFS volumes reported for the attached donor image")
        return volumes
    finally:
        if whole_disk:
            result = subprocess.run(["/usr/bin/hdiutil", "detach", "/dev/" + whole_disk], capture_output=True)
            require(result.returncode == 0, f"hdiutil detach failed ({result.returncode})")


def inspect_image(archive, identities, cache, name, sha256_pin, range_stream, decrypt_aea, error_type):
    entries = [identities[mode][name] for mode in ("Erase", "Update")]
    member = entries[0]["Info"]["Path"]
    expected = entries[0]["Digest"]
    require(len(expected) == 48 and all(
        entry["Digest"] == expected and entry["Info"]["Path"] == member
        and entry["Info"]["Personalize"] is False for entry in entries
    ), "Disk image metadata differs between restore identities")
    info = archive.getinfo(member)
    free = shutil.disk_usage(cache).free
    minimum = 2 * info.file_size + (1 << 30)
    require(free >= minimum,
            f"Insufficient temporary space for {name}: {free} bytes free, {minimum} required")
    packed = cache / Path(member).name
    require(packed.suffix == ".aea", "Expected a .aea disk image")
    sha256 = hashlib.sha256()
    with archive.open(info) as source, packed.open("xb") as output:
        # ZipFile.open consumed the local member header. Prefetch the member data.
        if range_stream is None:
            prefetch = nullcontext()
        else:
            prefetch = range_stream.prefetch(range_stream.tell(), info.compress_size, 6)
        with prefetch:
            require(source.peek(4)[:4] == b"AEA1", "Disk image has unexpected container magic")
            while chunk := source.read(8 << 20):
                sha256.update(chunk)
                output.write(chunk)
    if sha256_pin:
        require(sha256.hexdigest() == sha256_pin, "Encrypted disk image SHA-256 differs from the whole-archive member pin")
    packed.with_suffix(".aea.json").write_text(json.dumps({"member": member, "sha256": sha256.hexdigest()}))
    try:
        image = decrypt_aea(packed)
    except error_type:
        raise ValueError("Pinned UniXNU AEA decryption failed") from None
    record = json.loads(image.with_suffix(image.suffix + ".json").read_text())
    with image.open("rb") as plain:
        decrypted_sha384 = hashlib.file_digest(plain, "sha384").digest()
    return {"component": name, "member": member, "aea_sha256": sha256.hexdigest(),
            "manifest_sha384": expected.hex(), "decrypted_matches_manifest_sha384": decrypted_sha384 == expected,
            "decrypted_image_sha256": record["sha256"], "decrypted_image_bytes": record["size"],
            "volumes": volume_inventory(image), "boot_root_authenticated": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", help="Donor build from donors/iphone17-1.toml")
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--ipsw", type=Path, help="Use a local IPSW after checking the whole-archive SHA-256")
    parser.add_argument("--inspect-image", choices=IMAGES, help="macOS only: decrypt and list APFS volume metadata")
    args = parser.parse_args()
    if args.inspect_image and sys.platform != "darwin":
        parser.exit(2, "audit: image inspection requires macOS aea, hdiutil and diskutil\n")
    upstream = args.upstream.resolve(strict=True)
    sys.path.insert(0, str(upstream / "scripts"))
    from unixnu.ipsw import RangeFile, _der, decrypt_aea, kernelcache
    from unixnu.util import Error, sha256_file

    try:
        inputs = tomllib.loads((ROOT / "donors/iphone17-1.toml").read_text())[args.build]
        image_pin = inputs.get("aea_sha256", {}).get(args.inspect_image)
        if args.inspect_image and not args.ipsw:
            require(image_pin, "No encrypted image pin measured from the complete IPSW")
        if args.ipsw:
            require(args.ipsw.stat().st_size == inputs["bytes"], "Local IPSW length differs from catalog")
            require(sha256_file(args.ipsw) == inputs["archive_sha256"], "Local IPSW SHA-256 differs from catalog")
            stream = args.ipsw.open("rb")
        else:
            stream = RangeFile(inputs["url"], block=2 << 20, retries=5)
            require(stream.size == inputs["bytes"], "Remote IPSW length differs from catalog")
        with stream, zipfile.ZipFile(stream) as archive, tempfile.TemporaryDirectory(prefix="iphone17-1-audit-") as temp:
            manifest_data = archive.read("BuildManifest.plist")
            manifest = plistlib.loads(manifest_data)
            identities = select_identities(manifest, inputs["version"], args.build)
            cache = Path(temp)
            if args.inspect_image:
                image = inspect_image(archive, identities, cache, args.inspect_image, image_pin,
                                      None if args.ipsw else stream, decrypt_aea, Error)
                print(json.dumps({"build": args.build, "product": IDENTITY[0],
                                  "whole_archive_sha256_verified": bool(args.ipsw), **image}, indent=2))
                require(image["decrypted_matches_manifest_sha384"],
                        f"{args.inspect_image} decrypted SHA-384 differs from the donor manifest")
                return
            packed = cache / "kernelcache.im4p"
            records = component_records(archive, identities, packed, _der)
            context = SimpleNamespace(board={"kernel": {"prelink": {}}})
            source = SimpleNamespace(cache=cache, read=lambda component: packed.read_bytes())
            pin = inputs.get("kernelcache_sha256")
            kernel = inspect_kernel(kernelcache(context, source), pin)
            result = {"product": IDENTITY[0], "device_class": IDENTITY[1], "version": inputs["version"], "build": args.build,
                      "manifest_sha256": hashlib.sha256(manifest_data).hexdigest(), "components": records, "kernelcache": kernel,
                      "whole_archive_sha256_verified": bool(args.ipsw), "aea_decrypted": False, "boot_root_authenticated": False}
        print(json.dumps(result, indent=2))
    except (Error, ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"audit: {exc}\n")


if __name__ == "__main__":
    main()
