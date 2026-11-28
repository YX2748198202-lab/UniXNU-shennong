from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest


AUDIT = Path(__file__).resolve().parents[1] / 'scripts' / 'audit-shim-layout.py'


class ShimLayoutTests(unittest.TestCase):
    def audit(self, *args, header_base=0x4000, image_size=0x140, magic=b'ARM\x64'):
        # Synthetic locations test the interval math, not board addresses.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = root / 'fixture.toml'
            config.write_text('[boot_shim]\nrequires_kernel_header = true\n'
                              '[uefi_fd]\nbase = 0x4000\nsize = 0x100\n')
            shim = root / 'fixture.bin'
            header = bytearray(64)
            struct.pack_into('<QQ', header, 8, header_base, image_size)
            header[56:60] = magic
            shim.write_bytes(header)
            return subprocess.run([sys.executable, str(AUDIT), '--firmware-config', str(config),
                                   '--shim', str(shim), *args], text=True, capture_output=True)

    def check_entry(self, entry, *, dtb=0x5000, size=0x100):
        return self.audit('--entry', hex(entry), '--dtb-base', hex(dtb), '--dtb-size', hex(size))

    def test_disjoint_adjacent_and_in_place(self):
        for entry in (0x2000, 0x4100, 0x3ec0, 0x3fc0):
            with self.subTest(entry=entry):
                result = self.check_entry(entry)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('Copy skipped' if entry == 0x3fc0 else 'No overlap', result.stdout)

    def test_forward_overwrites_unread_payload(self):
        result = self.check_entry(0x3f40)
        self.assertEqual(result.returncode, 1)
        self.assertIn('overwrites unread payload', result.stdout)

    def test_destination_overlaps_executing_shim(self):
        for entry in (0x4020, 0x40c0):
            with self.subTest(entry=entry):
                result = self.check_entry(entry)
                self.assertEqual(result.returncode, 1)
                self.assertIn('overlaps executing shim', result.stdout)
        self.assertIn('overlaps source payload', self.check_entry(0x4020).stdout)

    def test_dtb_cannot_overlap_loaded_source_or_destination(self):
        for dtb, reason in ((0x2000, 'loaded shim/payload'), (0x40ff, 'FD destination')):
            with self.subTest(dtb=dtb):
                result = self.check_entry(0x2000, dtb=dtb)
                self.assertEqual(result.returncode, 1)
                self.assertIn(reason, result.stdout)
        self.assertEqual(self.check_entry(0x2000, dtb=0x4100).returncode, 0)

    def test_sec_stack_clear_checks_live_ranges(self):
        handoff = ('--entry', '0x2000', '--dtb-base', '0x4200', '--dtb-size', '0x100')
        for base, exit_code, message in (
                ('0x40f0', 1, 'SEC stack clear overlaps live FD'),
                ('0x42f0', 1, 'SEC stack clear overlaps DTB'),
                ('0x4100', 0, 'SEC stack clear does not overlap the FD or DTB'),
                ('0x2040', 0, 'SEC stack clear does not overlap the FD or DTB')):
            with self.subTest(base=base):
                result = self.audit(*handoff, '--sec-stack-base', base, '--sec-stack-size', '0x100')
                self.assertEqual(result.returncode, exit_code, result.stderr)
                self.assertIn(message, result.stdout)

    def test_sec_stack_arguments_are_explicit_and_aligned(self):
        handoff = ('--entry', '0x2000', '--dtb-base', '0x4200', '--dtb-size', '0x100')
        self.assertIn('SEC stack clear: UNKNOWN', self.audit(*handoff).stdout)
        for args, message in (
                (('--sec-stack-base', '0x4100'), 'requires both'),
                (('--sec-stack-base', '0x4100', '--sec-stack-size', '0x11'), '16-byte-aligned')):
            with self.subTest(args=args):
                result = self.audit(*handoff, *args)
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)

    def test_dxe_heap_checks_all_live_ranges(self):
        handoff = ('--entry', '0x1000', '--dtb-base', '0x5000', '--dtb-size', '0x100',
                   '--sec-stack-base', '0x6000', '--sec-stack-size', '0x100')
        for base, expected in (('0x4000', 'live FD'), ('0x5000', 'DTB'), ('0x6000', 'SEC stack')):
            with self.subTest(base=base):
                result = self.audit(*handoff, '--dxe-heap-base', base, '--dxe-heap-size', '0x1000')
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(f'DXE heap overlaps {expected}', result.stdout)

        for base in ('0x1000', '0x7000'):
            with self.subTest(base=base):
                result = self.audit(*handoff, '--dxe-heap-base', base, '--dxe-heap-size', '0x1000')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('DXE heap does not overlap', result.stdout)

    def test_dxe_heap_requires_valid_range_and_stack(self):
        handoff = ('--entry', '0x1000', '--dtb-base', '0x5000', '--dtb-size', '0x100')
        stack = ('--sec-stack-base', '0x6000', '--sec-stack-size', '0x100')
        self.assertIn('DXE heap: UNKNOWN', self.audit(*handoff, *stack).stdout)
        for args, message in (
                ((*stack, '--dxe-heap-base', '0x7000'), 'requires both'),
                (('--dxe-heap-base', '0x7000', '--dxe-heap-size', '0x1000'), 'requires the SEC stack'),
                ((*stack, '--dxe-heap-base', '0x7001', '--dxe-heap-size', '0x1000'), '4 KiB-aligned'),
                ((*stack, '--dxe-heap-base', '0x7000', '--dxe-heap-size', '0x1010'), '4 KiB-aligned')):
            with self.subTest(args=args):
                result = self.audit(*handoff, *args)
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertIn(message, result.stderr)

    def test_bad_or_unknown_input_fails_closed(self):
        for result in (self.audit(), self.audit(header_base=0x5000), self.audit(image_size=0x100),
                       self.audit(magic=b'BAD!'), self.check_entry(0x2001),
                       self.check_entry((1 << 64) - 0x140), self.check_entry(0x2000, size=0)):
            self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn('UNKNOWN handoff inputs', self.audit().stderr)
        self.assertIn('shim header does not match', self.audit(header_base=0x5000).stderr)
