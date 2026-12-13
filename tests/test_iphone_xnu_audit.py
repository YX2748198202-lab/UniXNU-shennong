import importlib.util
from pathlib import Path
import struct
import unittest


spec = importlib.util.spec_from_file_location(
    'iphone_xnu_audit', Path(__file__).resolve().parents[1] / 'scripts/audit-iphone-xnu.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

BASE = 0xfffffff007004000
ENTRY = BASE + 0x1000
START_FIRST_CPU = BASE + 0x1008


def fixture(subtype=0x80000002, version=27 << 16, granules=2 << 30, entry=ENTRY,
            legacy_deployment=False, threaded_starts=False, extra_command=None):
    section = struct.pack('<16s16sQQ8I', b'__thread_starts', b'__TEXT', BASE + 0x1080,
                          8, 0x1080, 2, 0, 0, 0, 0, 0, 0) if threaded_starts else b''
    text = struct.pack('<II16s4Q4I', 0x19, 72 + len(section), b'__TEXT', BASE,
                       0x2000, 0, 0x1100, 5, 5, int(threaded_starts), 0) + section
    build = (struct.pack('<4I', 0x25, 16, version, version) if legacy_deployment
             else struct.pack('<6I', 0x32, 24, 2, version, version, 0))
    thread = bytearray(288)
    struct.pack_into('<4I', thread, 0, 5, 288, 6, 68)
    struct.pack_into('<Q', thread, 272, entry)
    commands = text + build + thread + (struct.pack('<2I', extra_command, 8) if extra_command else b'')
    image = bytearray(0x1100)
    struct.pack_into('<8I', image, 0, 0xfeedfacf, 0x100000c, subtype, 2, 3 + int(extra_command is not None), len(commands), 0, 0)
    image[32:32 + len(commands)] = commands
    mov64 = [0xf2800001 | ((shift // 16) << 21) | (((granules >> shift) & 0xffff) << 5)
             for shift in (48, 32, 16, 0)]
    struct.pack_into('<5I', image, START_FIRST_CPU - BASE, *mov64, 0xd5182041)
    return image


class IPhoneXnuAuditTests(unittest.TestCase):
    def test_arm64e_4k_entry(self):
        result = module.audit(fixture(), START_FIRST_CPU, '27.0')
        self.assertEqual(result['entry_va'], hex(ENTRY))
        self.assertEqual((result['tg0_bytes'], result['tg1_bytes']), (4096, 4096))

    def test_standalone_requires_file_backed_threaded_starts_and_no_collection(self):
        image = fixture(threaded_starts=True)
        self.assertEqual(module.audit(image, START_FIRST_CPU, '27.0', standalone=True)['entry_va'], hex(ENTRY))
        with self.assertRaisesRegex(ValueError, 'Expected one __TEXT,__thread_starts'):
            module.audit(fixture(), START_FIRST_CPU, '27.0', standalone=True)
        struct.pack_into('<Q', image, 32 + 72 + 40, 0x81)
        with self.assertRaisesRegex(ValueError, 'Invalid file-backed __thread_starts'):
            module.audit(image, START_FIRST_CPU, '27.0', standalone=True)
        for cmd in (0x80000034, 0x80000035):
            with self.subTest(cmd=cmd), self.assertRaisesRegex(ValueError, 'collection fixups'):
                module.audit(fixture(threaded_starts=True, extra_command=cmd), START_FIRST_CPU,
                             '27.0', standalone=True)

    def test_rejects_wrong_slice_deployment_granules_and_unbacked_entry(self):
        cases = [({'subtype': 0}, 'ARM64e'), ({'version': 17 << 16}, 'iOS 27'),
                 ({'granules': 2 << 14 | 1 << 30}, '4 KiB'),
                 ({'entry': BASE + 0x1100}, 'file-backed executable')]
        for change, message in cases:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                module.audit(fixture(**change), START_FIRST_CPU, '27.0')

    def test_arm64e_legacy_deployment_load_command(self):
        result = module.audit(fixture(legacy_deployment=True), START_FIRST_CPU, '27.0')
        self.assertEqual(result['entry_va'], hex(ENTRY))

    def test_rejects_tcr_write_without_complete_mov64(self):
        image = fixture()
        struct.pack_into('<I', image, START_FIRST_CPU - BASE, 0xd503201f)
        with self.assertRaisesRegex(ValueError, 'complete MOV64'):
            module.audit(image, START_FIRST_CPU, '27.0')
