"""Exercise the board patch bodies with host doubles for the XNU APIs."""
from pathlib import Path
import subprocess
import tempfile
import unittest


TESTS = Path(__file__).resolve().parent
PATCHES = TESTS.parent / 'profiles/os/ios-27.0.1-24A446-iphone16pro/patches/xnu'


class PlatformAdapters(unittest.TestCase):
    def run_adapter(self, name, fixture, compiler, standard):
        # These patches each add one contiguous client to an existing XNU file.
        patch = (PATCHES / f'shennong-{name}.patch').read_text().splitlines()
        self.assertIn(f'shennong-{name}.patch', (PATCHES / 'series').read_text().splitlines())
        body = '\n'.join(line[1:] for line in patch if line.startswith('+') and not line.startswith('+++'))
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            (work / 'adapter.inc').write_text(body + '\n')
            subprocess.run([compiler, '-std=' + standard, '-Wall', '-Werror', '-O2', '-I', work,
                            TESTS / fixture, '-o', work / 'exercise'], check=True)
            subprocess.run([work / 'exercise'], check=True, timeout=10)

    def test_physical_ipi_routing_and_interrupt_state(self):
        self.run_adapter('immediate-ipi', 'physical_ipi.c', 'clang', 'c11')

    def test_dictionary_rpc_dispatch_and_reply_validation(self):
        self.run_adapter('platform-rpc', 'platform_rpc.cpp', 'clang++', 'c++17')
