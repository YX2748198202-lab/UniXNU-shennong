#!/usr/bin/env python3
"""Audit the final sealed 21H461 ARM64 Mach-O and its linker record."""
import argparse
import hashlib
import hmac
from pathlib import Path
import struct
import subprocess


def check(kernel, archives):
    data = kernel.read_bytes()
    magic, cpu, sub, kind, count, size = struct.unpack_from('<6I', data)
    if (magic, cpu, sub & 0xffffff, kind) != (0xfeedfacf, 0x100000c, 0, 2):
        raise ValueError('expected native ARM64 MH_EXECUTE')
    symbols = {s.split()[-1] for s in subprocess.check_output(
        ['llvm-nm', '-j', str(kernel)], text=True).splitlines() if s.strip()}
    if any('IOAESAccelerator' in s or 'NativeAES' in s for s in symbols):
        raise ValueError('donor AES symbols in kernel')
    for name in ('_source_corecrypto14_bootstrap', '_corecrypto_kext_start', '_fipspost_post'):
        if name not in symbols:
            raise ValueError(f'missing {name}')
    linked = archives.read_text()
    if 'libSoftwareAES.a' in linked or 'libcorecrypto_kernel_noasm-namespaced.a' not in linked:
        raise ValueError('unexpected crypto archive selection')
    cursor = 32
    end = cursor + size
    text = None
    fields = []
    for _ in range(count):
        cmd, length = struct.unpack_from('<II', data, cursor)
        if length < 8 or cursor + length > end or end > len(data):
            raise ValueError('invalid Mach-O load command')
        if cmd == 0x19:
            nsects, = struct.unpack_from('<I', data, cursor + 64)
            if 72 + nsects * 80 != length:
                raise ValueError('invalid segment')
            for i in range(nsects):
                sect, seg, _, n, off = struct.unpack_from('<16s16sQQI', data, cursor+72+80*i)
                sect, seg = sect.rstrip(b'\0'), seg.rstrip(b'\0')
                if sect == b'__fips_hmacs' or (text is None and sect == b'__text' and seg in (b'__TEXT', b'__TEXT_EXEC')):
                    if not n or off + n > len(data):
                        raise ValueError('invalid POST section')
                    if sect == b'__fips_hmacs':
                        fields.append(data[off:off+n])
                    else:
                        text = memoryview(data)[off:off+n]
        cursor += length
    if cursor != end or text is None or fields != [hmac.digest(b'\0', text, 'sha256')]:
        raise ValueError('source CoreCrypto POST HMAC mismatch')
    return f'{len(data)} bytes, SHA-256 {hashlib.sha256(data).hexdigest()}, POST field matches linked text'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kernel', type=Path)
    parser.add_argument('linkarchives', type=Path)
    args = parser.parse_args()
    print(check(args.kernel, args.linkarchives))
