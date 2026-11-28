#!/usr/bin/env python3
"""Check measured placement against the pinned forward-copy BootShim layout."""
import argparse
from pathlib import Path
import struct
import sys
import tomllib


LIMIT = 1 << 64
STEP = 16  # BootShim.S _CopyLoop loads/stores two 64-bit registers.
EFI_PAGE_SIZE = 4096


def span(base, size):
    if (type(base) is not int or type(size) is not int or base < 0
            or size <= 0 or base + size >= LIMIT):
        raise ValueError('address ranges must be non-empty with a representable uint64 end')
    return base, base + size


def intersects(a, b):
    return max(a[0], b[0]) < min(a[1], b[1])


def describe(bounds):
    return f'[{bounds[0]:#x}, {bounds[1]:#x})'


def inputs(config, shim):
    with config.open('rb') as f:
        parsed = tomllib.load(f)
    if parsed['boot_shim']['requires_kernel_header'] is not True:
        raise ValueError('only the ARM64-header BootShim candidate is supported')
    fd = parsed['uefi_fd']
    target = span(fd['base'], fd['size'])
    with shim.open('rb') as f:
        header = f.read(64)
        shim_size = f.seek(0, 2)
    if len(header) != 64 or header[56:60] != b'ARM\x64':
        raise ValueError('standalone shim has no ARM64 Image header')
    text_offset, image_size = struct.unpack_from('<QQ', header, 8)
    if text_offset != fd['base'] or image_size != shim_size + fd['size']:
        raise ValueError('shim header does not match FD base and standalone shim length + FD size')
    if any(n % STEP for n in (shim_size, fd['size'], fd['base'])):
        raise ValueError('expected a 16-byte-aligned shim length, FD size and FD base')
    return shim_size, fd['size'], target


def check(entry, shim_size, fd_size, target, dtb, sec_stack=None, dxe_heap=None):
    if entry % STEP:
        raise ValueError('expected a 16-byte-aligned shim entry')
    shim = span(entry, shim_size)
    source = span(shim[1], fd_size)
    errors = []
    if source != target:
        if intersects(source, target):
            reason = ('forward copy overwrites unread payload' if target[0] > source[0]
                      else 'destination overlaps source payload')
            errors.append(reason)
        if intersects(target, shim):
            errors.append('copy destination overlaps executing shim')
    if intersects(dtb, (shim[0], source[1])):
        errors.append('DTB overlaps loaded shim/payload')
    if intersects(dtb, target):
        errors.append('DTB overlaps FD destination')
    if sec_stack is not None:
        if intersects(sec_stack, target):
            errors.append('SEC stack clear overlaps live FD')
        if intersects(sec_stack, dtb):
            errors.append('SEC stack clear overlaps DTB')
    if dxe_heap is not None:
        for name, live_range in (('live FD', target), ('DTB', dtb), ('SEC stack', sec_stack)):
            if intersects(dxe_heap, live_range):
                errors.append(f'DXE heap overlaps {name}')
    return shim, source, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--firmware-config', required=True, type=Path)
    parser.add_argument('--shim', required=True, type=Path,
                        help='standalone raw BootShim whose file end is _Payload, verified by its symbols')
    for name, help_text in (('entry', 'observed address of _Head after loading/decompression'),
                            ('dtb-base', 'observed address passed in x0'),
                            ('dtb-size', 'observed FDT totalsize at handoff'),
                            ('sec-stack-base', 'verified stack base used by the SEC entry clear loop'),
                            ('sec-stack-size', 'verified number of bytes cleared by the SEC entry'),
                            ('dxe-heap-base', 'verified SEC HOB and allocation arena base'),
                            ('dxe-heap-size', 'verified size of the SEC HOB and allocation arena')):
        parser.add_argument('--' + name, type=lambda value: int(value, 0), help=help_text)
    args = parser.parse_args()
    try:
        shim_size, fd_size, target = inputs(args.firmware_config, args.shim)
        print(f'FD destination {describe(target)}; standalone shim length {shim_size:#x} bytes')
        sec_stack = None
        if args.sec_stack_base is not None or args.sec_stack_size is not None:
            if args.sec_stack_base is None or args.sec_stack_size is None:
                raise ValueError('SEC stack check requires both --sec-stack-base and --sec-stack-size')
            sec_stack = span(args.sec_stack_base, args.sec_stack_size)
            if any(n % STEP for n in sec_stack):
                raise ValueError('expected a 16-byte-aligned SEC stack base and size')
            print(f'SEC stack clear {describe(sec_stack)}')
        else:
            print('SEC stack clear: UNKNOWN (range not supplied)')
        dxe_heap = None
        if args.dxe_heap_base is not None or args.dxe_heap_size is not None:
            if args.dxe_heap_base is None or args.dxe_heap_size is None:
                raise ValueError('DXE heap check requires both --dxe-heap-base and --dxe-heap-size')
            if sec_stack is None:
                raise ValueError('DXE heap check requires the SEC stack range')
            dxe_heap = span(args.dxe_heap_base, args.dxe_heap_size)
            if any(n % EFI_PAGE_SIZE for n in dxe_heap):
                raise ValueError('expected a 4 KiB-aligned DXE heap base and size')
            print(f'DXE heap {describe(dxe_heap)}')
        else:
            print('DXE heap: UNKNOWN (range not supplied)')
        unknown = [flag for flag, n in (('entry', args.entry), ('dtb-base', args.dtb_base),
                                       ('dtb-size', args.dtb_size)) if n is None]
        if unknown:
            raise ValueError('UNKNOWN handoff inputs: ' + ', '.join(unknown))
        dtb = span(args.dtb_base, args.dtb_size)
        shim, source, errors = check(args.entry, shim_size, fd_size, target, dtb, sec_stack, dxe_heap)
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f'Cannot assess shim layout: {error}', file=sys.stderr)
        return 2
    print(f'Loaded shim {describe(shim)}; source payload {describe(source)}; DTB {describe(dtb)}')
    for error in errors:
        print(f'REJECT: {error}')
    if not errors:
        print('Copy skipped: payload at FD destination.' if target == source
              else 'No overlap in the supplied copy and DTB ranges.')
        if sec_stack is not None:
            print('SEC stack clear does not overlap the FD or DTB.')
        if dxe_heap is not None:
            print('DXE heap does not overlap the FD, DTB or SEC stack.')
    print('Static range check only; does not establish physical mapping, cache state, ownership or boot safety.')
    return int(bool(errors))


if __name__ == '__main__':
    sys.exit(main())
