#!/usr/bin/env python3
"""Verify the entry and initial translation granules of native iPhone XNU."""

import argparse
import hashlib
import json
from pathlib import Path
import runpy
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


def initial_tcr(code):
    # start.s common_start expands MOV64 x1, TCR_EL1_BOOT to four MOVKs.
    # The pinned arm64e profile writes the resulting value directly to TCR_EL1.
    words = [word for word, in struct.iter_unpack('<I', code[:len(code) & ~3])]
    matches = []
    for end in range(4, len(words)):
        if words[end] != 0xd5182041:  # MSR TCR_EL1, x1
            continue
        sequence = words[end - 4:end]
        shifts = (48, 32, 16, 0)
        if all((word & 0xffe0001f) == (0xf2800001 | ((shift // 16) << 21))
               for word, shift in zip(sequence, shifts)):
            matches.append(sum(((word >> 5) & 0xffff) << shift for word, shift in zip(sequence, shifts)))
    if len(matches) != 1:
        raise ValueError('Expected one complete MOV64/MSR TCR_EL1 sequence near _start_first_cpu')
    return matches[0]


def audit(image, start_first_cpu, version, *, standalone=False):
    if len(image) < 32:
        raise ValueError('Truncated Mach-O header')
    magic, cpu, subtype, kind, count, size = struct.unpack_from('<6I', image)
    if (magic, cpu, subtype & 0xffffff, kind) != (0xfeedfacf, 0x100000c, 2, 2):
        raise ValueError('Expected a thin ARM64e MH_EXECUTE')
    end = 32 + size
    if end > len(image) or count > size // 8:
        raise ValueError('Invalid Mach-O load command table')
    cursor = 32
    entries, deployments, startup = [], [], []
    executable_ranges = []
    threaded_starts = []
    for _ in range(count):
        if cursor + 8 > end:
            raise ValueError('Truncated Mach-O load command')
        command, length = struct.unpack_from('<II', image, cursor)
        if length < 8 or length % 8 or cursor + length > end:
            raise ValueError('Invalid Mach-O load command size')
        if standalone and command in (0x80000034, 0x80000035):
            raise ValueError('Standalone XNU cannot require collection fixups or fileset members')
        if command == 0x19:  # LC_SEGMENT_64
            if length < 72:
                raise ValueError('Truncated LC_SEGMENT_64')
            va, vmsize, fileoff, filesize, _, initprot = struct.unpack_from('<4Q2I', image, cursor + 24)
            if filesize > vmsize or fileoff + filesize > len(image):
                raise ValueError('Invalid segment file extent')
            if standalone:
                nsects, = struct.unpack_from('<I', image, cursor + 64)
                if 72 + nsects * 80 != length:
                    raise ValueError('Invalid standalone segment section table')
                for i in range(nsects):
                    sect, seg, address, size_bytes, position = struct.unpack_from(
                        '<16s16sQQI', image, cursor + 72 + i * 80)
                    if (sect.rstrip(b'\0'), seg.rstrip(b'\0')) == (b'__thread_starts', b'__TEXT'):
                        if (size_bytes < 8 or size_bytes % 4 or not (fileoff <= position
                                and position + size_bytes <= fileoff + filesize)
                                or va + position - fileoff != address):
                            raise ValueError('Invalid file-backed __thread_starts')
                        threaded_starts.append(size_bytes)
            if initprot & 4:
                executable_ranges.append((va, va + filesize))
                if va <= start_first_cpu < va + filesize:
                    start = fileoff + start_first_cpu - va
                    startup.append(image[start:min(start + 4096, fileoff + filesize)])
        elif command == 0x32:  # LC_BUILD_VERSION
            if length < 24:
                raise ValueError('Truncated LC_BUILD_VERSION')
            deployments.append(struct.unpack_from('<II', image, cursor + 8))
        elif command == 0x25:  # LC_VERSION_MIN_IPHONEOS
            if length != 16:
                raise ValueError('Invalid LC_VERSION_MIN_IPHONEOS')
            deployments.append((2, struct.unpack_from('<I', image, cursor + 8)[0]))
        elif command == 5:  # LC_UNIXTHREAD
            if length != 288 or struct.unpack_from('<II', image, cursor + 8) != (6, 68):
                raise ValueError('Unsupported ARM64 thread state')
            entries.append(struct.unpack_from('<Q', image, cursor + 272)[0])
        cursor += length

    if cursor != end or len(entries) != 1 or len(startup) != 1 or start_first_cpu % 4:
        raise ValueError('Expected one XNU entry and one file-backed executable _start_first_cpu')
    if standalone and len(threaded_starts) != 1:
        raise ValueError('Expected one __TEXT,__thread_starts in standalone XNU')
    if deployments != [(2, version_field(version))]:
        raise ValueError(f'Expected one iOS {version} deployment command, got {deployments}')
    entry, = entries
    if entry % 4 or sum(start <= entry and entry + 4 <= limit for start, limit in executable_ranges) != 1:
        raise ValueError('XNU entry is outside a unique file-backed executable segment')
    tcr = initial_tcr(startup[0])
    if (tcr >> 14) & 3 != 0 or (tcr >> 30) & 3 != 2:
        raise ValueError(f'Initial TCR does not specify 4 KiB for both granules: {tcr:#x}')
    return {'sha256': hashlib.sha256(image).hexdigest(), 'cpu_subtype': subtype,
            'ios_deployment': version, 'entry_va': hex(entry), 'initial_tcr': hex(tcr),
            'tg0_bytes': 4096, 'tg1_bytes': 4096}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kernel', type=Path)
    parser.add_argument('--ios-deployment', required=True)
    parser.add_argument('--standalone-upstream', type=Path,
                        help='Validate standalone fixups and run the pinned DarwinBoot parser')
    parser.add_argument('--nm', help='Existing compatible nm program (default: xcrun nm)')
    args = parser.parse_args()
    try:
        command = [args.nm] if args.nm else ['xcrun', 'nm']
        symbols = subprocess.check_output([*command, '-g', args.kernel], text=True)
        # Darwin nm reports text outside __TEXT,__text as S. audit() checks
        # the symbol's actual file-backed executable segment in both cases.
        addresses = [int(fields[0], 16) for line in symbols.splitlines() if len(fields := line.split()) == 3
                     and fields[1] in ('T', 'S') and fields[2] == '_start_first_cpu']
        if len(addresses) != 1:
            raise ValueError('Expected one defined global _start_first_cpu text symbol')
        data = args.kernel.read_bytes()
        result = audit(data, addresses[0], args.ios_deployment,
                       standalone=args.standalone_upstream is not None)
        if args.standalone_upstream is not None:
            upstream = args.standalone_upstream.resolve(strict=True)
            pin = (Path(__file__).resolve().parents[1] / 'upstream.rev').read_text().strip()
            actual = subprocess.check_output(['git', '-C', upstream, 'rev-parse', 'HEAD'], text=True).strip()
            if pin != actual:
                raise ValueError('UniXNU revision differs from upstream.rev')
            undefined = subprocess.check_output([*command, '-u', args.kernel], text=True)
            if undefined.strip():
                raise ValueError('Standalone kernel has undefined symbols: ' + undefined.strip())
            verify = runpy.run_path(str(Path(__file__).with_name('check-iphone-prelink.py')))
            revision = verify['verify_darwinboot_parser'](upstream, args.kernel)
            result.update(format='MH_EXECUTE', artifact_kind='kernel-entry-source',
                          bytes=len(data), darwinboot_revision=revision, darwinboot_parser_accepted=True,
                          donor_kexts_added=False, runtime_qualified=False)
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'XNU audit: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
