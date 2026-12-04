import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

AUDIT = Path(__file__).resolve().parents[1] / 'scripts' / 'audit-fd-overlap.py'


class SourceBootProfileTests(unittest.TestCase):
    def test_retired_kernels_rejected_before_io(self):
        packager = AUDIT.with_name('build-shennong-uefi-h1.py')
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'candidate'
            for profile in ('source-kernel-21h461', 'source-kernel-clock-console'):
                with self.subTest(profile=profile):
                    result = subprocess.run(
                        [sys.executable, str(packager), '--overlay', 'absent', '--edk', 'absent',
                         '--dtb', 'absent', '--reference-v0', 'absent', '--out', str(out),
                         '--h2-native-entry', profile], text=True, capture_output=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn('fixed BCM2837 panic-log mapping', result.stderr)
                    self.assertFalse(out.exists())


@unittest.skipUnless(shutil.which('dtc') and shutil.which('fdtget'), 'requires dtc and fdtget')
class FirmwareAuditTests(unittest.TestCase):
    def run_audit(self, base, size, node='hole@1000 { reg = <0 0x1000 0 0x1000>; };'):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / 'fixture.dts'
            src.write_text(f'''/dts-v1/;
/memreserve/ 0x4000 0x200;
/ {{
    #address-cells = <2>; #size-cells = <2>;
    reserved-memory {{
        #address-cells = <2>; #size-cells = <2>; ranges;
        {node}
        dynamic {{ size = <0 0x100>; }};
    }};
}};
''')
            dtb = root / 'fixture.dtb'
            subprocess.run(['dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', str(dtb), str(src)], check=True)
            config = root / 'fixture.toml'
            config.write_text(f'[uefi_fd]\nbase = {base}\nsize = {size}\n')
            return subprocess.run([sys.executable, str(AUDIT), '--dtb', str(dtb), '--firmware-config', str(config)],
                                  text=True, capture_output=True)

    def test_full_overlap_and_exact_touch(self):
        overlap = self.run_audit(0x1000, 0x1000)
        self.assertEqual(overlap.returncode, 1, overlap.stderr)
        self.assertIn('intersection [0x1000, 0x2000) (4096 bytes)', overlap.stdout)
        self.assertIn('nodes without a resolved range: 1', overlap.stdout)
        adjacent = self.run_audit(0x2000, 1)
        self.assertEqual(adjacent.returncode, 0, adjacent.stderr)
        self.assertNotIn('OVERLAP', adjacent.stdout)

    def test_memreserve_and_later_reg_tuple(self):
        header = self.run_audit(0x41ff, 0x100)
        self.assertEqual(header.returncode, 1, header.stderr)
        self.assertIn('OVERLAP /memreserve/0', header.stdout)
        multiple = self.run_audit(0x5200, 0x500,
                                  'hole@1000 { reg = <0 0x1000 0 0x1000>, <0 0x5000 0 0x400>; };')
        self.assertEqual(multiple.returncode, 1, multiple.stderr)
        self.assertIn('intersection [0x5200, 0x5400)', multiple.stdout)

    def test_malformed_reg_and_invalid_fd(self):
        malformed = self.run_audit(0x1000, 1, 'hole@1000 { reg = <0 0x1000 0>; };')
        self.assertEqual(malformed.returncode, 2)
        self.assertIn('malformed reg', malformed.stderr)
        invalid = self.run_audit(0, 0)
        self.assertEqual(invalid.returncode, 2)
        self.assertIn('non-empty uint64', invalid.stderr)
