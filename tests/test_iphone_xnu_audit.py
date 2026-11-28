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
TCR = BASE + 0x1008


def fixture(subtype=0x80000002, version=27 << 16, granules=2 << 30, entry=ENTRY):
    text = struct.pack('<II16s4Q4I', 0x19, 72, b'__TEXT', BASE, 0x2000, 0, 0x1100, 5, 5, 0, 0)
    build = struct.pack('<6I', 0x32, 24, 2, version, version, 0)
    thread = bytearray(288)
    struct.pack_into('<4I', thread, 0, 5, 288, 6, 68)
    struct.pack_into('<Q', thread, 272, entry)
    commands = text + build + thread
    image = bytearray(0x1100)
    struct.pack_into('<8I', image, 0, 0xfeedfacf, 0x100000c, subtype, 2, 3, len(commands), 0, 0)
    image[32:32 + len(commands)] = commands
    struct.pack_into('<Q', image, TCR - BASE, granules)
    return image


class IPhoneXnuAuditTests(unittest.TestCase):
    def test_arm64e_4k_entry(self):
        result = module.audit(fixture(), TCR, '27.0')
        self.assertEqual(result['entry_va'], hex(ENTRY))
        self.assertEqual((result['tg0_bytes'], result['tg1_bytes']), (4096, 4096))

    def test_rejects_wrong_slice_deployment_granules_and_unbacked_entry(self):
        cases = [({'subtype': 0}, 'ARM64e'), ({'version': 17 << 16}, 'iOS 27'),
                 ({'granules': 2 << 14 | 1 << 30}, '4 KiB'),
                 ({'entry': BASE + 0x1100}, 'file-backed executable')]
        for change, message in cases:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                module.audit(fixture(**change), TCR, '27.0')
