#!/usr/bin/env python3
"""Read back the kernel and ADT from a normal UniXNU FAT payload (host only)."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


PAYLOADS = '::/EFI/UniXNU/Payloads'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def fat_digest(image, name):
    with tempfile.TemporaryFile() as errors:
        with subprocess.Popen(['mtype', '-i', str(image), f'{PAYLOADS}/{name}'],
                              stdout=subprocess.PIPE, stderr=errors) as reader:
            value = hashlib.file_digest(reader.stdout, 'sha256').hexdigest()
            if reader.wait() != 0:
                errors.seek(0)
                detail = errors.read(2048).decode(errors='replace').strip()
                raise ValueError(f'Cannot read {name} from the FAT payload: {detail}')
    return value


def verify(image, record, expected_kernel, expected_adt):
    # The expected hash is from the independently verified strict fileset,
    # never from the payload report (which hashes files before FAT assembly).
    if not re.fullmatch(r'[0-9a-f]{64}', expected_kernel):
        raise ValueError('Expected the audited fileset SHA-256')
    if not re.fullmatch(r'[0-9a-f]{64}', expected_adt):
        raise ValueError('Expected the independent board ADT SHA-256')
    if any(record.get(field) != expected_kernel
           for field in ('kernel_sha256', 'payload_kernel_sha256')):
        raise ValueError('Staged kernel hash differs from the audited fileset')
    if record.get('adt_sha256') != expected_adt:
        raise ValueError('Staged ADT hash differs from the independent board ADT')
    if record.get('payload_bytes') != image.stat().st_size:
        raise ValueError('Payload byte count differs from the build report')
    image_hash = digest(image)
    if record.get('payload_sha256') != image_hash:
        raise ValueError('Payload hash differs from the build report')
    kernel = fat_digest(image, 'kernel.macho')
    if kernel != expected_kernel:
        raise ValueError('FAT kernel hash differs from the audited fileset')
    adt = fat_digest(image, 'kernel.macho.adt')
    if adt != expected_adt:
        raise ValueError('FAT ADT hash differs from the independent board ADT')
    return {'kernel_sha256': kernel, 'adt_sha256': adt, 'payload_sha256': image_hash,
            'payload_readback_verified': True, 'runtime_qualified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('report', type=Path, help='payload.json from unixnu build payload')
    parser.add_argument('kernel_sha256', help='SHA-256 from the strict fileset DarwinBoot check')
    parser.add_argument('board_adt', type=Path, help='Independent ADT from the board build')
    args = parser.parse_args()
    try:
        record = json.loads(args.report.read_text())
        if not isinstance(record, dict):
            raise ValueError('Expected a payload build report object')
        result = verify(args.image.resolve(strict=True), record, args.kernel_sha256,
                        digest(args.board_adt))
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    sys.exit(main())
