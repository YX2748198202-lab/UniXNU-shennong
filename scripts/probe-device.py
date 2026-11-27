#!/usr/bin/env python3
"""Collect only allowlisted facts from a single Xiaomi 14 Pro."""
import argparse
import json
import re
import subprocess
import sys

IDENT = r"[A-Za-z0-9_.-]{1,80}"
PROPS = {
    "android_version": ("ro.build.version.release", r"[0-9]{1,3}(?:\.[0-9]{1,3}){0,2}"),
    "android_sdk": ("ro.build.version.sdk", r"[0-9]{1,3}"),
    "build_incremental": ("ro.build.version.incremental", IDENT),
    "build_fingerprint": ("ro.build.fingerprint", rf"{IDENT}/{IDENT}/{IDENT}:{IDENT}/{IDENT}/{IDENT}:{IDENT}/{IDENT}"),
    "platform": ("ro.board.platform", IDENT),
    "slot_suffix": ("ro.boot.slot_suffix", r"_[ab]"),
    "android_reported_flash_locked": ("ro.boot.flash.locked", r"[01]"),
    "android_reported_vbmeta_state": ("ro.boot.vbmeta.device_state", r"locked|unlocked"),
    "android_reported_verified_boot": ("ro.boot.verifiedbootstate", r"green|yellow|orange|red"),
    "android_reported_verity_mode": ("ro.boot.veritymode", r"enforcing|eio|logging|disabled|restart"),
}
READS = {
    "kernel_release": (("uname", "-r"), IDENT),
    "page_size_bytes": (("getconf", "PAGE_SIZE"), r"4096|16384|65536"),
    "online_cpus": (("cat", "/sys/devices/system/cpu/online"), r"[0-9]{1,3}(?:[-,][0-9]{1,3}){0,15}"),
    "soc_id": (("cat", "/sys/devices/soc0/soc_id"), r"[0-9]{1,6}"),
    "soc_revision": (("cat", "/sys/devices/soc0/revision"), r"[0-9]{1,3}(?:\.[0-9]{1,3}){0,2}"),
}
PARTITIONS = tuple(f"{name}_{slot}" for name in ("boot", "init_boot", "vendor_boot", "dtbo", "vbmeta")
                   for slot in ("a", "b")) + ("super", "userdata")


class Refusal(Exception):
    pass


def transport(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=12, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise Refusal("platform-tools command unavailable or timed out") from None


def field(value, pattern, serial):
    # Never reproduce an enumerated serial, including inside a field of otherwise valid syntax.
    return value if serial not in value and re.fullmatch(pattern, value, re.ASCII) else None


def single(listing, adb):
    if listing.returncode:
        raise Refusal("device enumeration failed")
    lines = [line.strip() for line in listing.stdout.splitlines() if line.strip()]
    if adb and lines[:1] == ["List of devices attached"]:
        lines = lines[1:]
    if len(lines) != 1:
        raise Refusal("expected exactly one visible device; disconnect other targets")
    parts = lines[0].split()
    if (len(parts) != 2 or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:\[\]-]{0,127}", parts[0])
            or parts[1] != ("device" if adb else "fastboot")):
        raise Refusal("single visible device is not in the requested authorized state")
    return parts[0]


def collect_adb(tool, run=transport):
    serial = single(run([tool, "devices"]), adb=True)

    def shell(*args):
        result = run([tool, "-s", serial, "shell", *args])
        return result.stdout.strip() if not result.returncode else ""

    if (shell("getprop", "ro.product.device"), shell("getprop", "ro.product.model")) != ("shennong", "23116PN5BC"):
        raise Refusal("ADB identity mismatch")
    result = {"schema": 1, "transport": "adb", "product": "shennong", "model": "23116PN5BC"}
    result.update({key: field(shell("getprop", prop), pat, serial) for key, (prop, pat) in PROPS.items()})
    result.update({key: field(shell(*args), pat, serial) for key, (args, pat) in READS.items()})
    return result


def collect_fastboot(tool, run=transport):
    serial = single(run([tool, "devices"]), adb=False)

    def getvar(key, pattern):
        result = run([tool, "-s", serial, "getvar", key])
        if result.returncode:
            return None
        lines = [s.strip().removeprefix("(bootloader) ") for s in (result.stdout + "\n" + result.stderr).splitlines()]
        matches = [s[len(key) + 1:].strip() for s in lines if s.startswith(key + ":")]
        return field(matches[0], pattern, serial) if len(matches) == 1 else None

    if getvar("is-userspace", r"yes|no") != "no":
        raise Refusal("Bootloader Fastboot not confirmed (fastbootd or unsupported is-userspace)")
    if getvar("product", r"shennong") != "shennong":
        raise Refusal("Fastboot product mismatch or unavailable")
    result = {"schema": 1, "transport": "bootloader-fastboot", "product": "shennong",
              "unlocked": getvar("unlocked", r"yes|no"), "current_slot": getvar("current-slot", r"[ab]"),
              "partition_size_bytes": {}}
    for partition in PARTITIONS:
        size = getvar(f"partition-size:{partition}", r"0[xX][0-9a-fA-F]{1,16}")
        result["partition_size_bytes"][partition] = (int(size, 16) or None) if size else None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transport", choices=("adb", "fastboot"))
    parser.add_argument("--tool", help="path to the adb or fastboot executable")
    args = parser.parse_args()
    try:
        collect = collect_adb if args.transport == "adb" else collect_fastboot
        print(json.dumps(collect(args.tool or args.transport), indent=2, sort_keys=True))
    except Refusal as exc:
        print(f"probe: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
