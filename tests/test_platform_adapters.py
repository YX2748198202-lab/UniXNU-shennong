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

    def test_timed_platform_sleep(self):
        import os
        import shutil
        if not os.getenv('UNIXNU_SOURCE'):
            self.skipTest('requires the pinned ArmCpu source')
        module = Path(os.environ['UNIXNU_SOURCE']) / 'drivers/ArmCpu'
        patch = TESTS.parent / 'patches/armcpu/shennong-timed-sleep.patch'
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            shutil.copyfile(module / 'ArmCpu.cpp', work / 'ArmCpu.cpp')
            subprocess.run(['git', 'apply', patch], cwd=work, check=True)
            source = (work / 'ArmCpu.cpp').read_text()
            for file, start, stop in (
                ('configure', 'gSleepWakeAfterS = wakeAfter;', '\n  }'),
                ('deadline', 'uint64_t delta, wakeAt;', 'const uint64_t tickTicks'),
                ('provider', 'extern "C" void shennong_platform_sleep (boolean_t bootCpu)\n{',
                 'void ArmCpu::enableCPUTimeBase'),
            ):
                begin = source.index(start)
                (work / f'{file}.inc').write_text(source[begin:source.index(stop, begin)] + '\n')
            subprocess.run(['clang++', '-std=c++17', '-Wall', '-Werror', '-O2', '-I', work,
                            TESTS / 'timed_sleep.cpp', '-o', work / 'exercise'], check=True)
            subprocess.run([work / 'exercise'], check=True, timeout=10)
