#!/usr/bin/env python3
"""Assemble the shennong Image-backed FD and a strictly verified iPhone FAT payload."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles/os/ios-27.0.1-24A446-iphone16pro/profile.toml"


def module(name):
    return runpy.run_path(str(ROOT / "scripts" / name))


def assemble_v0(fd, report, dtb, reference, fat, header_address, scratch):
    transport = module("build-shennong-uefi-h1.py")
    v0 = module("build-h1-sec.py")
    image_base = transport["IMAGE_BASE"]
    fd_base = transport["FD_BASE"]
    fd_bytes = transport["H2_NATIVE_FD_SIZE"]
    image_bytes = (transport["FD_OFFSET"] + fd_bytes + transport["STACK_SIZE"]
                   + transport["H2_NATIVE_HEAP_SIZE"]["mapped"])
    expected = {
        "fd_base": fd_base,
        "fd_bytes": fd_bytes,
        "fd_sha256": hashlib.sha256(fd).hexdigest(),
        "image_base": image_base,
        "image_end": image_base + image_bytes,
        "dtb_sha256": v0["OS4_STOCK_DTB_SHA256"],
        "payload_included": False,
    }
    if (len(fd) != fd_bytes or fd[40:44] != b"_FVH"
            or any(report.get(key) != value for key, value in expected.items())):
        raise ValueError("FD or Image layout differs from the board firmware readback report")
    if (hashlib.sha256(dtb).hexdigest() != expected["dtb_sha256"]
            or struct.unpack_from(">II", dtb) != (0xd00dfeed, len(dtb))):
        raise ValueError("Expected the pinned OS4 merged DTB")
    if not fat or len(fat) % 512:
        raise ValueError("Expected a nonempty FAT payload with 512-byte sectors")

    shim = transport["build_shim"](scratch, image_bytes, payload_bytes=len(fat))
    image = (shim.ljust(fd_base - image_base, b"\0") + fd).ljust(image_bytes, b"\0")
    boot = v0["pack"](image, dtb, reference, ramdisk=fat, ramdisk_address=header_address)
    fat_offset = v0["readback_v0"](boot, image, dtb, fat, header_address)
    extracted = scratch / "readback-fat.img"
    extracted.write_bytes(boot[fat_offset:fat_offset + len(fat)])
    return boot, extracted, {
        **expected,
        "image_bytes": image_bytes,
        "shim_sha256": hashlib.sha256(shim).hexdigest(),
        "boot_bytes": len(boot),
        "boot_sha256": hashlib.sha256(boot).hexdigest(),
        "boot_v0_ramdisk_file_offset": fat_offset,
        "boot_v0_ramdisk_header_address": header_address,
        "initrd_guard_payload_bytes": len(fat),
        "initrd_runtime_layout_verified": False,
        "hardware_tested": False,
    }


def require_iphone_donor(report):
    with PROFILE.open("rb") as file:
        pinned = tomllib.load(file)["kernel"]["prelink"]["kernelcache_sha256"]
    inputs = report.get("inputs")
    if (not isinstance(inputs, dict) or inputs.get("kernelcache_sha256") != pinned
            or inputs.get("entry") != "com.apple.kernel"):
        raise ValueError("Expected a fileset report for the pinned 24A446 iPhone donor")


def build(args):
    out = args.out.resolve()
    if out == ROOT or ROOT in out.parents:
        raise ValueError("Output must be outside the device repository")
    if out.exists():
        raise ValueError("Output directory already exists")
    upstream = args.unixnu_source.resolve(strict=True)
    transport = module("build-shennong-uefi-h1.py")
    transport["require_revision"](upstream, (ROOT / "upstream.rev").read_text().strip())
    prelink = module("check-iphone-prelink.py")
    prelink_report = read_object(args.prelink_report)
    require_iphone_donor(prelink_report)
    strict = prelink["verify_darwinboot_candidate"](upstream, args.kernel, prelink_report)
    firmware = read_object(args.fv_report)
    fw_pins = firmware.get("source_pins")
    if (not isinstance(fw_pins, dict)
            or fw_pins.get("unixnu") != (ROOT / "upstream.rev").read_text().strip()
            or fw_pins.get("darwinboot") != strict["darwinboot_revision"]):
        raise ValueError("Board FD and strict kernel parser must use the same pinned DarwinBoot")
    payload = read_object(args.payload_report)
    pack_fat = module("check-iphone-payload.py")
    fat_bytes = args.fat.read_bytes()
    expected_adt = pack_fat["digest"](args.board_adt)
    # Validate the exact bytes recovered from the final Android package.
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix=".shennong-boot-", dir=out.parent) as directory:
        scratch = Path(directory)
        boot, extracted, report = assemble_v0(
            args.fd.read_bytes(), firmware, args.dtb.read_bytes(),
            args.reference_v0.read_bytes(), fat_bytes, args.ramdisk_header_address, scratch)
        report.update(pack_fat["verify"](extracted, payload, strict["sha256"], expected_adt))
        report["ramdisk_header_address_source"] = args.ramdisk_header_address_source
        report["darwinboot_revision"] = strict["darwinboot_revision"]
        report["payload_included"] = True
        release = scratch / "release"
        release.mkdir()
        (release / "boot.img").write_bytes(boot)
        (release / "boot.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        release.rename(out)
    print(f"{out / 'boot.img'}: SHA-256 {report['boot_sha256']}")


def read_object(path):
    record = json.loads(path.read_text())
    if not isinstance(record, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("unixnu-source", "fd", "fv-report", "dtb", "reference-v0", "fat",
                 "payload-report", "kernel", "prelink-report", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--board-adt", type=Path, required=True,
                        help="Independent ADT from the board build, not extracted from the payload.")
    parser.add_argument("--ramdisk-header-address", type=lambda value: int(value, 0), required=True,
                        help="v0 header field only. Do not infer the physical initrd location from it.")
    parser.add_argument("--ramdisk-header-address-source", required=True,
                        help="source for the v0 header field, recorded in the output report")
    args = parser.parse_args()
    if not args.ramdisk_header_address_source.strip():
        parser.error("--ramdisk-header-address-source must not be empty")
    try:
        build(args)
    except (OSError, ValueError, struct.error, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
