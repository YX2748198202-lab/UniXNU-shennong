#!/usr/bin/env python3
"""Check exact H1 marker bytes and reject an unexpected splash FDT in RAM."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import time


DISPLAY = 0xfc400000
BAND = 1440 * 16
MARKER = b"".join(struct.pack("<I", color) * (BAND * rows) for color, rows in
                  ((0xffffffff, 1), (0xff202020, 2), (0xffffffff, 1), (0xff202020, 2)))
GUARD = 4096


def check(qemu, image, dtb, dump, expected):
    command = [qemu, "-machine", "virt,virtualization=on", "-cpu", "cortex-a76", "-m", "3G",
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
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="shennong-h1-") as temp:
        work = Path(temp)
        for name, base, expected in (("matched", DISPLAY, MARKER),
                                     ("wrong-base", DISPLAY + 4096, bytes(len(MARKER)))):
            dtb = work / f"{name}.dtb"
            dtb.write_bytes(args.virt_dtb.read_bytes())
            path = "/reserved-memory/splash_region"
            subprocess.run(["fdtput", "-p", "-c", str(dtb), path], check=True)
            subprocess.run(["fdtput", "-t", "x", str(dtb), path, "reg",
                            "0", f"{base:x}", "0", "2b00000"], check=True)
            check(args.qemu, args.image.resolve(), dtb, work / f"{name}.bin", expected)


if __name__ == "__main__":
    main()
