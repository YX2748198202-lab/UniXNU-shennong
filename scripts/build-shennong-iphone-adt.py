#!/usr/bin/env python3
"""Compile the shennong DTS and emit the pinned iPhone ADT on the host."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tomllib


ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles/os/ios-27.0.1-24A446-iphone16pro/profile.toml"
RAM_PROPERTY = (0, 0xA8000000, 0, 0x10000000)
TIMEBASE_HZ = 19_200_000


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fdt_cells(dtb, node, prop):
    output = subprocess.check_output(
        ["fdtget", "-t", "x", str(dtb), node, prop], text=True
    )
    return tuple(int(value, 16) for value in output.split())


def build(args):
    source = args.unixnu_source.resolve(strict=True)
    out = args.out.resolve()
    if out == ROOT or ROOT in out.parents:
        raise ValueError("Output must be outside the device repository")
    expected = (ROOT / "upstream.rev").read_text().strip()
    actual = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual != expected:
        raise ValueError(f"Expected UniXNU {expected}, found {actual}")

    profile = tomllib.loads(PROFILE.read_text())
    adt = profile.get("payload", {}).get("adt", {})
    if (adt.get("owned_memory_size") != f"0x{RAM_PROPERTY[3]:x}"
            or adt.get("owned_memory_excluded_ranges") != "64"
            or adt.get("loader_inputs") is not True):
        raise ValueError("iPhone profile does not select the reviewed OS4 handoff")

    out.mkdir(parents=True, exist_ok=True)
    dtb = out / "hardware.dtb"
    subprocess.run(
        [
            "dtc",
            "-I",
            "dts",
            "-O",
            "dtb",
            "-i",
            str(ROOT / "soc/sm8650/dts"),
            "-o",
            str(dtb),
            str(ROOT / "dts/shennong.dts"),
        ],
        check=True,
    )
    if fdt_cells(dtb, "/memory", "reg") != RAM_PROPERTY:
        raise ValueError("DTS memory range differs from the OS4 XBL Kernel window")
    if fdt_cells(dtb, "/cpus", "timebase-frequency") != (TIMEBASE_HZ,):
        raise ValueError("DTS timebase differs from the measured CNTFRQ_EL0")

    sys.path.insert(0, str(source / "scripts"))
    from unixnu import devicetree

    image = devicetree.generate(dtb, profile, unique_chip_id=args.unique_chip_id)
    adt_path = out / "kernel.macho.adt"
    adt_path.write_bytes(image)
    report = {
        "unixnu_revision": actual,
        "profile": profile["os"]["name"],
        "hardware_dtb_sha256": digest(dtb),
        "adt_sha256": digest(adt_path),
        "adt_bytes": len(image),
        "dram_base": RAM_PROPERTY[1],
        "dram_size": RAM_PROPERTY[3],
        "timebase_hz": TIMEBASE_HZ,
        "excluded_range_slots": 64,
        "loader_inputs": True,
        "hardware_tested": False,
        "initrd_runtime_layout_verified": False,
    }
    (out / "adt.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unixnu-source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--unique-chip-id")
    args = parser.parse_args()
    try:
        build(args)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
