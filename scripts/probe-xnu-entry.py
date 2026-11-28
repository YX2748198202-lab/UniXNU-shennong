#!/usr/bin/env python3
"""Observe source XNU startup or BSD through a read-only QEMU ESP."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


BOOT_CONFIGURATION = """version = 1
[boot]
timeout = 1
default = "early-xnu"
[kits]
autoload = false
[[driver]]
path = "Payloads/DarwinBoot.efi"
[[entry]]
id = "early-xnu"
title = "Source XNU entry"
type = "xnu"
path = "Payloads/kernel.macho"
args = "-v serial=3 debug=0x14e kt_fixed_zones=120"
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('upstream', 'kernel', 'unixnu', 'darwinboot', 'firmware', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--nm', default='nm')
    parser.add_argument('--checkpoint', choices=('machine_startup', 'bsd_init'), default='machine_startup')
    parser.add_argument('--no-startup-trace', action='store_true',
                        help='Run the BSD control without the intermediate machine startup breakpoint')
    args = parser.parse_args()
    if args.no_startup_trace and args.checkpoint != 'bsd_init':
        parser.error('--no-startup-trace requires --checkpoint bsd_init')

    upstream = args.upstream.resolve(strict=True)
    expected_revision = (Path(__file__).resolve().parents[1] / 'upstream.rev').read_text().strip()
    actual_revision = subprocess.check_output(['git', '-C', upstream, 'rev-parse', 'HEAD'], text=True).strip()
    if actual_revision != expected_revision:
        parser.error('UniXNU revision differs from upstream.rev')

    kernel = args.kernel.resolve(strict=True)
    nm = subprocess.check_output([args.nm, kernel], text=True)
    checkpoint = f'_{args.checkpoint}'
    names = ('_machine_startup', '_panic')
    if checkpoint != '_machine_startup':
        names += (checkpoint,)
    symbols = {name: [] for name in names}
    for line in nm.splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[1] in ('T', 'S', 't', 's') and fields[2] in symbols:
            symbols[fields[2]].append(int(fields[0], 16))
    if not all(len(addresses) == 1 for addresses in symbols.values()):
        parser.error('Expected one defined text symbol for each XNU checkpoint')
    startup = symbols['_machine_startup'][0]
    target = symbols[checkpoint][0]
    panic = symbols['_panic'][0]

    output = args.output.resolve()
    output.mkdir()
    esp = output / 'esp'
    boot = esp / 'EFI/BOOT'
    payload = esp / 'EFI/UniXNU/Payloads'
    boot.mkdir(parents=True)
    payload.mkdir(parents=True)
    firmware = args.firmware.resolve(strict=True)
    inputs = {}
    for source, destination in ((args.unixnu, boot / 'BOOTAA64.EFI'),
                                (args.darwinboot, payload / 'DarwinBoot.efi'),
                                (kernel, payload / 'kernel.macho')):
        shutil.copyfile(source, destination)
        with destination.open('rb') as stream:
            inputs[destination.name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    with firmware.open('rb') as stream:
        inputs['firmware'] = hashlib.file_digest(stream, 'sha256').hexdigest()
    (output / 'inputs.json').write_text(json.dumps(inputs, indent=2) + '\n')
    (payload.parent / 'unixnu.toml').write_text(BOOT_CONFIGURATION)

    subprocess.run([sys.executable, upstream / 'scripts/qemu-entry/make-dt.py', '--armvirt',
                    '--output', payload / 'kernel.macho.adt'], check=True)
    command = [
        sys.executable, upstream / 'scripts/qemu-entry/gdb-stop.py', hex(target),
        '--fixture', output, '--esp', esp, '--kernel', payload / 'kernel.macho', '--firmware', firmware,
        '--system-registers', '--timeout', '45', '--qemu-memory-mib', '1024', '--gic-version', '3',
        '--also-stop', hex(panic),
    ]
    trace_startup = target != startup and not args.no_startup_trace
    if trace_startup:
        command += ['--trace-address', hex(startup)]
    result = subprocess.run(command)
    if result.returncode:
        return result.returncode
    report = json.loads((output / 'gdb-stop.json').read_text())
    startup_observed = any(int(event['pc'], 16) == startup for event in report['trace_events'])
    if int(report['pc'], 16) != target:
        print(f"XNU stopped at {report['pc']} before {checkpoint} ({target:#x})", file=sys.stderr)
        if int(report['pc'], 16) == panic:
            diagnosis = {
                'kernel_sha256': inputs['kernel.macho'],
                'startup_trace_enabled': trace_startup,
                'startup_observed': startup_observed,
                'panic_format': report['argument_memory'].get('x0', '')[:240],
                'caller': report['x30'],
                'saved_return_addresses': [frame['lr'] for frame in report['frame_chain']],
            }
            payload = json.dumps(diagnosis)
            (output / 'panic-summary.json').write_text(payload + '\n')
            print(payload, file=sys.stderr)
        return 1
    if trace_startup and not startup_observed:
        print('BSD checkpoint was hit without the expected machine startup trace', file=sys.stderr)
        return 1
    print(f"QEMU reached {checkpoint} ({target:#x}), input SHA-256 {inputs['kernel.macho']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
