#!/usr/bin/env python3
"""Verify the entry and initial translation granules of native iPhone XNU."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys


def version_field(version):
    parts = [int(part) for part in version.split('.')]
    if (not 1 <= len(parts) <= 3 or not 0 <= parts[0] <= 0xffff
            or any(not 0 <= part <= 255 for part in parts[1:])):
        raise ValueError(f'Invalid deployment version {version!r}')
    parts += [0] * (3 - len(parts))
    return (parts[0] << 16) | (parts[1] << 8) | parts[2]


def audit(image, sysreg_restore, version):
    if len(image) < 32:
        raise ValueError('Truncated Mach-O header')
    magic, cpu, subtype, kind, count, size = struct.unpack_from('<6I', image)
    if (magic, cpu, subtype & 0xffffff, kind) != (0xfeedfacf, 0x100000c, 2, 2):
        raise ValueError('Expected a thin ARM64e MH_EXECUTE')
    end = 32 + size
    if end > len(image) or count > size // 8:
        raise ValueError('Invalid Mach-O load command table')
    cursor = 32
    entries, deployments, tcrs = [], [], []
    executable_ranges = []
    for _ in range(count):
        if cursor + 8 > end:
            raise ValueError('Truncated Mach-O load command')
        command, length = struct.unpack_from('<II', image, cursor)
        if length < 8 or length % 8 or cursor + length > end:
            raise ValueError('Invalid Mach-O load command size')
        if command == 0x19:  # LC_SEGMENT_64
            if length < 72:
                raise ValueError('Truncated LC_SEGMENT_64')
            va, vmsize, fileoff, filesize, _, initprot = struct.unpack_from('<4Q2I', image, cursor + 24)
            if filesize > vmsize or fileoff + filesize > len(image):
                raise ValueError('Invalid segment file extent')
            if va <= sysreg_restore and sysreg_restore + 8 <= va + filesize:
                tcrs.append(struct.unpack_from('<Q', image, fileoff + sysreg_restore - va)[0])
            if initprot & 4:
                executable_ranges.append((va, va + filesize))
        elif command == 0x32:  # LC_BUILD_VERSION
            if length < 24:
                raise ValueError('Truncated LC_BUILD_VERSION')
            deployments.append(struct.unpack_from('<II', image, cursor + 8))
        elif command == 5:  # LC_UNIXTHREAD
            if length != 288 or struct.unpack_from('<II', image, cursor + 8) != (6, 68):
                raise ValueError('Unsupported ARM64 thread state')
            entries.append(struct.unpack_from('<Q', image, cursor + 272)[0])
        cursor += length

    if cursor != end or len(entries) != 1 or len(tcrs) != 1:
        raise ValueError('Expected one XNU entry and one file-backed _sysreg_restore')
    if deployments != [(2, version_field(version))]:
        raise ValueError(f'Expected one iOS {version} deployment command, got {deployments}')
    entry, = entries
    if entry % 4 or sum(start <= entry and entry + 4 <= limit for start, limit in executable_ranges) != 1:
        raise ValueError('XNU entry is outside a unique file-backed executable segment')
    tcr, = tcrs
    if (tcr >> 14) & 3 != 0 or (tcr >> 30) & 3 != 2:
        raise ValueError(f'Initial TCR does not specify 4 KiB for both granules: {tcr:#x}')
    return {'sha256': hashlib.sha256(image).hexdigest(), 'cpu_subtype': subtype,
            'ios_deployment': version, 'entry_va': hex(entry), 'initial_tcr': hex(tcr),
            'tg0_bytes': 4096, 'tg1_bytes': 4096}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kernel', type=Path)
    parser.add_argument('--ios-deployment', required=True)
    parser.add_argument('--nm', help='Existing compatible nm program (default: xcrun nm)')
    args = parser.parse_args()
    try:
        command = [args.nm] if args.nm else ['xcrun', 'nm']
        symbols = subprocess.check_output([*command, '-g', args.kernel], text=True)
        addresses = [int(fields[0], 16) for line in symbols.splitlines() if len(fields := line.split()) == 3
                     and fields[1].upper() != 'U' and fields[2] == '_sysreg_restore']
        if len(addresses) != 1:
            raise ValueError('Expected one defined global _sysreg_restore symbol')
        print(json.dumps(audit(args.kernel.read_bytes(), addresses[0], args.ios_deployment), sort_keys=True))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'XNU audit: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
