#!/usr/bin/env python3
"""PowerShell-to-WSL launcher for a device checkout on a WSL UNC share."""
import os
from pathlib import Path
import re
import subprocess
import sys


def main(args):
    if not args or args == ['--'] or (args[0] == '--bash' and len(args) != 2):
        print('usage: python scripts/invoke-wsl.py -- PROGRAM [ARG ...]\n'
              '       python scripts/invoke-wsl.py --bash SCRIPT', file=sys.stderr)
        return 2
    root = Path(os.path.abspath(__file__)).parent.parent
    match = re.fullmatch(r'\\\\(?:wsl\.localhost|wsl\$)\\([^\\]+)\\(.+)', str(root), re.I)
    if sys.platform != 'win32' or not match:
        print('Run this launcher with Windows Python from a checkout under a WSL UNC share.', file=sys.stderr)
        return 2
    distro, path = match.groups()
    wsl = str(Path(os.environ['SystemRoot']) / 'System32' / 'wsl.exe')
    env = dict(os.environ, WSL_UTF8='1')
    registered = subprocess.run([wsl, '--list', '--quiet'], env=env, stdout=subprocess.PIPE)
    if registered.returncode:
        return registered.returncode
    output = registered.stdout
    encoding = 'utf-16-le' if b'\0' in output else 'utf-8-sig'
    names = output.decode(encoding).removeprefix('\ufeff').splitlines()
    if distro.casefold() not in {name.strip().casefold() for name in names}:
        print(f'Checkout distribution {distro!r} is not registered.', file=sys.stderr)
        return 2
    if args[0] == '--bash':
        script = args[1].replace('\r\n', '\n').replace('\r', '\n')
        args = ['/usr/bin/env', '-u', 'BASH_ENV', '/bin/bash', '--noprofile', '--norc',
                '-e', '-o', 'pipefail', '-c', script]
    elif args[0] == '--':
        args = args[1:]
    return subprocess.call([wsl, '--distribution', distro, '--cd', '/' + path.replace('\\', '/'),
                            '--exec', *args], env=env)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
