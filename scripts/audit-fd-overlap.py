#!/usr/bin/env python3
"""Host-only overlap check for a candidate FD and a static, merged FDT."""
import argparse
from pathlib import Path
import re
import struct
import subprocess
import sys
import tomllib

LIMIT = 1 << 64
RESERVED = '/reserved-memory'


def interval(base, size):
    if not (type(base) is int and type(size) is int and 0 <= base < LIMIT and 0 < size <= LIMIT - base):
        raise ValueError('non-empty uint64 address range required')
    return base, base + size


def words(text):
    cells = text.split()
    if any(not re.fullmatch(r'[0-9a-fA-F]{1,8}', cell) for cell in cells):
        raise ValueError('invalid FDT cell')
    return [int(cell, 16) for cell in cells]


def memreserve(dtb):
    # Only the standard v17 header and block ordering are needed for this audit.
    data = dtb.read_bytes()
    magic, total, structure, _, offset, version, *_ = struct.unpack_from('>10I', data)
    if not (magic == 0xd00dfeed and version == 17 and 40 <= offset <= structure <= total == len(data)
            and offset % 8 == 0):
        raise ValueError('expected an individual FDT v17 with a bounded reservation block')
    for index, at in enumerate(range(offset, structure, 16)):
        if at + 16 > structure:
            break
        base, size = struct.unpack_from('>QQ', data, at)
        if (base, size) == (0, 0):
            return
        yield (f'/memreserve/{index}', *interval(base, size))
    raise ValueError('missing FDT reservation-map terminator')


def static_regions(dtb):
    def fdt(options, *args):
        return subprocess.run(['fdtget', *options, str(dtb), *args], check=True,
                              text=True, capture_output=True).stdout

    def cells(node, prop):
        return words(fdt(('-t', 'x'), node, prop))

    def names(flag, node):
        return fdt((flag,), node).splitlines()

    ranges = list(memreserve(dtb))
    for node in ('/', RESERVED):
        if cells(node, '#address-cells') != [2] or cells(node, '#size-cells') != [2]:
            raise ValueError(f'{node}: only explicit 2 address/2 size cells are supported')
    if cells(RESERVED, 'ranges'):
        raise ValueError('non-identity reserved-memory ranges are not supported')
    unresolved = []
    for name in names('-l', RESERVED):
        node = f'{RESERVED}/{name}'
        props = names('-p', node)
        reg = cells(node, 'reg') if 'reg' in props else []
        if len(reg) % 4 or ('reg' in props and not reg):
            raise ValueError(f'{node}: malformed reg')
        if not reg:
            unresolved.append(node)
        for at in range(0, len(reg), 4):
            addr_hi, addr_lo, size_hi, size_lo = reg[at:at+4]
            addr, size = (addr_hi << 32) | addr_lo, (size_hi << 32) | size_lo
            if not size:
                unresolved.append(node)
                continue
            ranges.append((node, *interval(addr, size)))
    return ranges, sorted(set(unresolved))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--firmware-config', type=Path, required=True, help='candidate TOML containing [uefi_fd]')
    parser.add_argument('--dtb', type=Path, required=True, help='merged reference tree, not a DTB bundle')
    args = parser.parse_args()
    try:
        with args.firmware_config.open('rb') as handle:
            fd = tomllib.load(handle)['uefi_fd']
        base, end = interval(fd['base'], fd['size'])
        regions, unresolved = static_regions(args.dtb)
    except (OSError, subprocess.CalledProcessError, ValueError, TypeError, KeyError, struct.error) as error:
        detail = (error.stderr or '').strip() if isinstance(error, subprocess.CalledProcessError) else ''
        print(f'FD audit input error: {error}' + (f': {detail}' if detail else ''), file=sys.stderr)
        return 2
    print(f'Candidate FD: [0x{base:x}, 0x{end:x})')
    print(f'Static ranges checked: {len(regions)}; nodes without a resolved range: {len(unresolved)}')
    collisions = 0
    for node, start, stop in regions:
        low, high = max(base, start), min(end, stop)
        if low < high:
            collisions += 1
            print(f'OVERLAP {node} [0x{start:x}, 0x{stop:x}), intersection [0x{low:x}, 0x{high:x}) ({high-low} bytes)')
    print('Static check only; no runtime allocation, ownership, or boot safety established.')
    return int(collisions > 0)


if __name__ == '__main__':
    sys.exit(main())
