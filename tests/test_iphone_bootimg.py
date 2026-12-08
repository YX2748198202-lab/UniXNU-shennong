"""Exercise the shennong v0 envelope and FAT transport with host-only bytes."""

import hashlib
from pathlib import Path
import runpy
import struct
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

        def build_shim(_, image_bytes):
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
