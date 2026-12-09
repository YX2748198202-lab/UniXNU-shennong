"""Exercise the shennong v0 envelope and FAT transport with host-only bytes."""

import ctypes
import hashlib
from pathlib import Path
import runpy
import struct
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
ASSEMBLY = runpy.run_path(str(ROOT / "scripts/build-shennong-iphone-bootimg.py"))
V0 = ASSEMBLY["module"]("build-h1-sec.py")
PAGE = V0["PAGE"]


def reference():
    header = bytearray(PAGE)
    header[:8] = b"ANDROID!"
    struct.pack_into("<10I", header, 8, 1, 0x8000, 0, 0, 0, 0, 0x1e00000, PAGE, 0, 0)
    return bytes(header)


class AndroidEnvelopeTests(unittest.TestCase):
    def test_preserves_empty_ramdisk_format_and_id(self):
        image = bytes([0x42]) * 8192
        dtb = b"fixture-fdt"
        boot = V0["pack"](image, dtb, reference())
        kernel_size, _, ramdisk_size, address = struct.unpack_from("<4I", boot, 8)
        kernel = boot[PAGE:PAGE + kernel_size]
        expected_id = hashlib.sha1(kernel + struct.pack("<3I", kernel_size, 0, 0)).digest()
        self.assertEqual((ramdisk_size, address), (0, 0))
        self.assertEqual(boot[576:608], expected_id.ljust(32, b"\0"))
        self.assertEqual(len(boot), V0["align"](PAGE + kernel_size, PAGE))

    def test_nonempty_ramdisk_rejects_corruption_and_truncated_padding(self):
        image, dtb, fat = b"fixture-image", b"fixture-fdt", bytes(range(256)) * 2
        address = PAGE * 10
        boot = V0["pack"](image, dtb, reference(), ramdisk=fat, ramdisk_address=address)
        offset = V0["readback_v0"](boot, image, dtb, fat, address)
        tampered = bytearray(boot)
        tampered[offset + 5] ^= 1
        with self.assertRaisesRegex(ValueError, "ramdisk bytes differ"):
            V0["readback_v0"](tampered, image, dtb, fat, address)
        with self.assertRaisesRegex(ValueError, "ramdisk boundary differs"):
            V0["readback_v0"](boot[:-1], image, dtb, fat, address)
        with self.assertRaisesRegex(ValueError, "page-aligned"):
            V0["pack"](image, dtb, reference(), ramdisk=fat, ramdisk_address=address + 1)


class BoardAssemblyTests(unittest.TestCase):
    def test_requires_exact_donor_in_emitter_report(self):
        pinned = tomllib.loads(ASSEMBLY["PROFILE"].read_text())["kernel"]["prelink"]["kernelcache_sha256"]
        verify = ASSEMBLY["require_iphone_donor"]
        verify({"inputs": {"kernelcache_sha256": pinned, "entry": "com.apple.kernel"}})
        for other in ({}, {"inputs": {"kernelcache_sha256": "0" * 64, "entry": "com.apple.kernel"}},
                      {"inputs": {"kernelcache_sha256": pinned, "entry": "com.apple.other"}}):
            with self.subTest(other=other):
                with self.assertRaisesRegex(ValueError, "pinned 24A446 iPhone donor"):
                    verify(other)

    def test_projects_fd_at_the_measured_shim_offset_and_recovers_fat(self):
        # All addresses in this test are synthetic geometry, not board inputs.
        fd = b"\0" * 40 + b"_FVH" + b"\xff" * (PAGE - 44)
        dtb = struct.pack(">II", 0xd00dfeed, 8)
        fat = b"F" * 512
        build_shim_results = []

        def build_shim(_, image_bytes, *, payload_bytes):
            self.assertEqual(payload_bytes, len(fat))
            shim = bytearray(64)
            struct.pack_into("<Q", shim, 16, image_bytes)
            shim[56:60] = b"ARM\x64"
            build_shim_results.append(bytes(shim))
            return bytes(shim)

        layout = {"IMAGE_BASE": 16 * PAGE, "FD_BASE": 17 * PAGE, "FD_OFFSET": PAGE,
                  "H2_NATIVE_FD_SIZE": PAGE, "STACK_SIZE": PAGE,
                  "H2_NATIVE_HEAP_SIZE": {"mapped": PAGE}, "build_shim": build_shim}
        fw = {"fd_base": 17 * PAGE, "fd_bytes": PAGE, "dtb_sha256": hashlib.sha256(dtb).hexdigest(),
              "fd_sha256": hashlib.sha256(fd).hexdigest(), "image_base": 16 * PAGE,
              "image_end": 20 * PAGE, "payload_included": False}
        v0 = dict(V0, OS4_STOCK_DTB_SHA256=fw["dtb_sha256"])
        assemble = ASSEMBLY["assemble_v0"]
        modules = {"build-shennong-uefi-h1.py": layout, "build-h1-sec.py": v0}
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(assemble.__globals__, module=modules.__getitem__):
                boot, recovered, result = assemble(fd, fw, dtb, reference(), fat, PAGE, Path(directory))
                for changed in (dict(fw, image_end=fw["image_end"] + PAGE),
                                dict(fw, fd_sha256="0" * 64)):
                    with self.assertRaisesRegex(ValueError, "FD or Image layout differs"):
                        assemble(fd, changed, dtb, reference(), fat, PAGE, Path(directory))
            self.assertEqual(recovered.read_bytes(), fat)
        combined = build_shim_results[0].ljust(PAGE, b"\0") + fd + bytes(2 * PAGE)
        self.assertEqual(V0["readback_v0"](boot, combined, dtb, fat, PAGE),
                         result["boot_v0_ramdisk_file_offset"])
        self.assertIs(result["initrd_runtime_layout_verified"], False)
        self.assertEqual(result["initrd_guard_payload_bytes"], len(fat))


class InitrdHandoffTests(unittest.TestCase):
    # Synthetic addresses; the device's physical initrd placement is unknown.
    window_base = 0x40000000
    window_end = 0x40100000
    dtb_base = 0x40080000
    payload_bytes = 4096

    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        library = Path(scratch.name) / "handoff.so"
        source = r"""
#include "H1Sec.c"

int check(const unsigned char *fdt, uintptr_t physical)
{
    const uint64_t image[8] = {[2] = 4096};
    return FindSplashAt(fdt, (const unsigned char *)image, physical);
}
"""
        subprocess.run(
            ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             "-shared", "-fPIC", "-DH1_HANDOFF_HOST_TEST",
             f"-DH1_PAYLOAD_BYTES={cls.payload_bytes}",
             f"-DFDT_WINDOW_BASE={cls.window_base:#x}",
             f"-DFDT_WINDOW_END={cls.window_end:#x}",
             "-I", str(ROOT / "package/ShennongProbe"),
             "-x", "c", "-", "-o", str(library)], input=source, text=True, check=True)
        cls.check = ctypes.CDLL(str(library)).check
        cls.check.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
        cls.check.restype = ctypes.c_int

    @staticmethod
    def fixture(ranges, *, chosen=b"chosen", extra_node=False):
        names = b"reg\0linux,initrd-start\0linux,initrd-end\0"

        def words(*values):
            return struct.pack(f">{len(values)}I", *values)

        def padded(data):
            return data + bytes((-len(data)) % 4)

        def node(name):
            return words(1) + padded(name + b"\0")

        def prop(name, value):
            return words(3, len(value), names.index(name + b"\0")) + padded(value)

        begin = node(b"") + node(b"reserved-memory") + node(b"splash_region")
        splash = prop(b"reg", words(0, 0xfc400000, 0, 0x02b00000))
        chosen_node = node(chosen) + b"".join(prop(key, value) for key, value in ranges) + words(2)
        child = node(b"chosen@0") + words(2) if extra_node else b""
        tree = begin + splash + words(2, 2) + child + chosen_node + words(2, 9)
        header = words(0xd00dfeed, 56 + len(tree) + len(names), 56, 56 + len(tree),
                       40, 17, 16, 0, len(names), len(tree))
        return header + bytes(16) + tree + names

    @staticmethod
    def pair(start, end, width=4):
        return [(b"linux,initrd-start", start.to_bytes(width, "big")),
                (b"linux,initrd-end", end.to_bytes(width, "big"))]

    def test_accepts_disjoint_mapped_payload_in_32_and_64_bit_cells(self):
        for width in (4, 8):
            with self.subTest(width=width):
                live = self.pair(self.dtb_base - self.payload_bytes, self.dtb_base, width)
                self.assertEqual(self.check(self.fixture(live), self.dtb_base), 1)

    def test_rejects_wrong_extent_overlap_and_unmapped_end(self):
        base = self.dtb_base
        size = self.payload_bytes
        cases = [(base, base + size), (base - 4, base - 4 + size),
                 (base + size, base + 2 * size - 1), (base + size, base),
                 (self.window_base - size, self.window_base),
                 (self.window_end - size + 1, self.window_end + 1),
                 ((1 << 64) - size, 0)]
        for start, end in cases:
            with self.subTest(start=start, end=end):
                self.assertEqual(self.check(self.fixture(self.pair(start, end, 8)), base), 0)
        live = self.fixture(self.pair(base - size, base))
        self.assertEqual(self.check(live, self.window_end - 8), 0)

    def test_rejects_incomplete_duplicate_or_ambiguous_chosen_properties(self):
        start, end = self.pair(self.dtb_base - self.payload_bytes, self.dtb_base)
        for ranges in ([], [start], [start, start, end],
                       [start, (end[0], end[1][:2])]):
            with self.subTest(ranges=ranges):
                self.assertEqual(self.check(self.fixture(ranges), self.dtb_base), 0)
        self.assertEqual(self.check(self.fixture([start, end], chosen=b"other"), self.dtb_base), 0)
        self.assertEqual(self.check(self.fixture([start, end], extra_node=True), self.dtb_base), 0)
