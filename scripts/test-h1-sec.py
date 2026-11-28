#!/usr/bin/env python3
"""Check exact H1 marker bytes and reject an unexpected splash FDT in RAM."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import time


DISPLAY = 0xfc400000
BAND = 1440 * 16
MARKER = b"".join(struct.pack("<I", color) * (BAND * rows) for color, rows in
                  ((0xffffffff, 1), (0xff202020, 2), (0xffffffff, 1), (0xff202020, 2)))
GUARD = 4096
GLYPH_ROWS = dict(zip("0123456789ABCDEFIN", (
    "0e11131519110e", "040c040404040e", "0e11010204081f", "1e01010e01011e",
    "02060a121f0202", "1f10101e01011e", "0608101e11110e", "1f010204080808",
    "0e11110e11110e", "0e11110f01020c", "0e11111f111111", "1e11111e11111e",
    "0e11101010110e", "1e11111111111e", "1f10101e10101f", "1f10101e101010",
    "0e04040404040e", "11191513111111",
)))


def measurement_raster(el, image_base, fdt_base, fdt_size):
    dark = struct.pack("<I", 0xff202020)
    white = struct.pack("<I", 0xffffffff)
    raster = bytearray(dark * (len(MARKER) // 4))
    lines = (f"E {el:X}", f"I {image_base:016X}", f"D {fdt_base:016X}", f"N {fdt_size:08X}")
    for line, value in enumerate(lines):
        for column, letter in enumerate(value):
            if letter == " ":
                continue
            for y, row in enumerate(bytes.fromhex(GLYPH_ROWS[letter])):
                for x in range(5):
                    if row & (1 << (4 - x)):
                        for subrow in range(3):
                            y_pixel = 3 + line * 23 + y * 3 + subrow
                            x_pixel = 100 + column * 24 + x * 4
                            offset = 4 * (y_pixel * 1440 + x_pixel)
                            raster[offset:offset + 16] = white * 4
    return raster, lines


def check(qemu, image, dtb, dump, expected, el=2):
    virtualization = "on" if el == 2 else "off"
    command = [qemu, "-machine", f"virt,virtualization={virtualization}", "-cpu", "cortex-a76", "-m", "3G",
               "-nodefaults", "-nographic", "-monitor", "none", "-serial", "none",
               "-kernel", str(image), "-dtb", str(dtb), "-qmp", "stdio"]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as vm:
        def reply():
            while line := vm.stdout.readline():
                result = json.loads(line)
                if "event" not in result:
                    return result
            raise RuntimeError(f"QEMU QMP closed, status {vm.poll()}")

        def run(command, **arguments):
            vm.stdin.write(json.dumps({"execute": command, "arguments": arguments}) + "\n")
            vm.stdin.flush()
            result = reply()
            if "return" not in result:
                raise RuntimeError(result)
            return result["return"]

        try:
            if "QMP" not in reply():
                raise RuntimeError("QEMU did not open QMP")
            run("qmp_capabilities")
            time.sleep(1)
            run("stop")
            if expected is None:
                roms = run("human-monitor-command", **{"command-line": "info roms"})
                loaded = dict((name, int(base, 16)) for base, name in re.findall(
                    r'^addr=([0-9a-f]+) size=\S+ mem=ram name="([^"]+)"', roms, re.MULTILINE))
                fdt_address = loaded["dtb"]
                header = dump.with_suffix(".fdt-header")
                run("pmemsave", val=fdt_address, size=8, filename=str(header))
                magic, total = struct.unpack(">II", header.read_bytes())
                if magic != 0xd00dfeed or not 40 <= total <= 2 * 1024 * 1024:
                    raise RuntimeError("invalid QEMU FDT header")
                expected, lines = measurement_raster(el, loaded[str(image)], fdt_address, total)
                print("EL and addresses verified from the fixture: " + " / ".join(lines))
            run("pmemsave", val=DISPLAY - GUARD, size=len(MARKER) + 2 * GUARD, filename=str(dump))
            if dump.read_bytes() != bytes(GUARD) + expected + bytes(GUARD):
                raise RuntimeError(f"{dtb.name}: marker or guard bytes differ")
            run("quit")
        finally:
            if vm.poll() is None:
                vm.kill()
        print(f"{dtb.name}: {len(expected)} marker bytes and {2 * GUARD} guard bytes match")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qemu", default="qemu-system-aarch64")
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--virt-dtb", required=True, type=Path)
    parser.add_argument("--measure", action="store_true", help="check the measurements emitted by the --measure image")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="shennong-h1-") as temp:
        work = Path(temp)
        cases = [("matched", DISPLAY, MARKER, 2)]
        if args.measure:
            cases = [("matched-el2", DISPLAY, None, 2), ("matched-el1", DISPLAY, None, 1)]
        cases.append(("wrong-base", DISPLAY + 4096, bytes(len(MARKER)), 2))
        for name, base, expected, el in cases:
            dtb = work / f"{name}.dtb"
            dtb.write_bytes(args.virt_dtb.read_bytes())
            path = "/reserved-memory/splash_region"
            subprocess.run(["fdtput", "-p", "-c", str(dtb), path], check=True)
            subprocess.run(["fdtput", "-t", "x", str(dtb), path, "reg",
                            "0", f"{base:x}", "0", "2b00000"], check=True)
            check(args.qemu, args.image.resolve(), dtb, work / f"{name}.bin", expected, el)


if __name__ == "__main__":
    main()
