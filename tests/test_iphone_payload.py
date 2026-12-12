"""Contract checks for the normal UniXNU FAT payload, using only host fixtures."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = os.getenv('UNIXNU_SOURCE')


@unittest.skipUnless(UPSTREAM and all(shutil.which(x) for x in ('mformat', 'mcopy', 'mtype')),
                     'requires pinned UniXNU and mtools')
class IPhonePayloadTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.env = dict(os.environ, PYTHONPATH=str(Path(UPSTREAM).resolve() / 'scripts'))
        self.image = self.work / 'payload.img'
        self.report = self.work / 'payload.json'
        self.kernel = b'\x00\r\n\xffstrict-fileset-byte-fixture'
        self.adt = b'\x00board-adt-byte-fixture\x1a'
        self.audit_hash = hashlib.sha256(self.kernel).hexdigest()
        self.board_adt = self.work / 'board.adt'
        self.board_adt.write_bytes(self.adt)

    def assemble(self, kernel, adt):
        files = self.work / 'stage/EFI/UniXNU/Payloads'
        files.mkdir(parents=True, exist_ok=True)
        for name, data in (('kernel.macho', kernel), ('kernel.macho.adt', adt)):
            path = files / name
            if data is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(data)
        subprocess.run(
            [sys.executable, '-c',
             'from pathlib import Path; import sys; from unixnu.payload import write_volume; '
             'write_volume(Path(sys.argv[1]), Path(sys.argv[2]), "UNIXNU", 48)',
             self.work / 'stage', self.image],
            env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
        )
        with self.image.open('rb') as volume:
            image_hash = hashlib.file_digest(volume, 'sha256').hexdigest()
        self.report.write_text(json.dumps({
            'kernel_sha256': self.audit_hash, 'payload_kernel_sha256': self.audit_hash,
            'adt_sha256': hashlib.sha256(self.adt).hexdigest(), 'payload_sha256': image_hash,
            'payload_bytes': self.image.stat().st_size,
        }))

    def verify(self):
        return subprocess.run([sys.executable, ROOT / 'scripts/check-iphone-payload.py',
                               self.image, self.report, self.audit_hash, self.board_adt],
                              capture_output=True, text=True, check=False)

    def test_reads_back_original_binary_bytes(self):
        self.assemble(self.kernel, self.adt)
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stderr)
        checked = json.loads(result.stdout)
        self.assertEqual(checked['kernel_sha256'], self.audit_hash)
        self.assertIs(checked['payload_readback_verified'], True)
        self.assertIs(checked['runtime_qualified'], False)

    def test_matching_report_and_fat_cannot_use_a_different_board_adt(self):
        wrong_adt = b'other board ADT'
        self.assemble(self.kernel, wrong_adt)
        record = json.loads(self.report.read_text())
        record['adt_sha256'] = hashlib.sha256(wrong_adt).hexdigest()
        self.report.write_text(json.dumps(record))
        result = self.verify()
        self.assertEqual(result.returncode, 1)
        self.assertIn('Staged ADT hash differs from the independent board ADT', result.stderr)

    def test_neither_matching_report_nor_fat_hash_can_hide_swapped_member(self):
        for kernel, adt, error in (
            (b'other kernel', self.adt, 'FAT kernel hash differs'),
            (self.kernel, b'other ADT', 'FAT ADT hash differs'),
            (self.kernel, None, 'Cannot read kernel.macho.adt'),
        ):
            with self.subTest(error=error):
                self.assemble(kernel, adt)
                result = self.verify()
                self.assertEqual(result.returncode, 1)
                self.assertIn(error, result.stderr)
