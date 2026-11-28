"""Exercise the pinned UniXNU FDT-to-ADT contract, without device access."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = os.environ.get('UNIXNU_SOURCE')
# Arbitrary test-only values. Never change the production DTS to match these.
TEST_RAM_BASE = 0x80000000
TEST_RAM_SIZE = 0x10000000
TEST_COUNTER_HZ = 12345678


def read_adt(blob):
    """Read this fixture's ADT into a map of paths to raw property bytes."""
    nodes = {}

    def visit(offset, parent):
        props, children = struct.unpack_from('<II', blob, offset)
        offset += 8
        values = {}
        for _ in range(props):
            key, size = struct.unpack_from('<32sI', blob, offset)
            offset += 36
            values[key.rstrip(b'\0').decode('ascii')] = blob[offset:offset + size]
            offset += (size + 3) & ~3
        name = values['name'].rstrip(b'\0').decode('ascii')
        path = '/' if parent is None else f'{parent.rstrip("/")}/{name}'
        nodes[path] = values
        for _ in range(children):
            offset = visit(offset, path)
        return offset

    if visit(0, None) != len(blob):
        raise ValueError('unexpected trailing ADT data')
    return nodes


@unittest.skipUnless(UPSTREAM, 'Set UNIXNU_SOURCE to run the pinned DTS/ADT tests')
class DeviceTreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        upstream = Path(UPSTREAM).resolve()
        revision = subprocess.check_output(['git', '-C', upstream, 'rev-parse', 'HEAD'], text=True).strip()
        expected = (ROOT / 'upstream.rev').read_text().strip()
        if revision != expected:
            raise ValueError(f'Expected UniXNU {expected}, found {revision}')
        sys.path.insert(0, str(upstream / 'scripts'))
        try:
            from unixnu import devicetree
        finally:
            sys.path.pop(0)
        cls.converter = devicetree

    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def compile(self, ram=False, counter=False):
        source = ROOT / 'dts/shennong.dts'
        if ram or counter:
            overlay = []
            if ram:
                overlay.append(f'/ {{ memory@{TEST_RAM_BASE:x} {{ device_type = "memory"; '
                               f'reg = <0 {TEST_RAM_BASE:#x} 0 {TEST_RAM_SIZE:#x}>; }}; }};')
            if counter:
                overlay.append(f'/ {{ cpus {{ timebase-frequency = <{TEST_COUNTER_HZ}>; }}; }};')
            fixture = self.work / 'fixture.dts'
            fixture.write_text(source.read_text() + '\n' + '\n'.join(overlay) + '\n')
            source = fixture
        dtb = self.work / 'hardware.dtb'
        subprocess.run(['dtc', '-I', 'dts', '-O', 'dtb', '-i', ROOT / 'soc/sm8650/dts',
                        '-o', dtb, source], check=True)
        return dtb

    def test_real_board_refuses_adt_without_measured_dram(self):
        dtb = self.compile()
        with self.assertRaisesRegex(self.converter.Error, 'requires one contiguous DRAM range'):
            self.converter.generate(dtb, {})

    def test_ram_alone_still_requires_counter_evidence(self):
        dtb = self.compile(ram=True)
        with self.assertRaisesRegex(self.converter.Error, 'timebase-frequency'):
            self.converter.generate(dtb, {})

    def test_synthetic_fixture_encodes_cpu_psci_and_gic(self):
        dtb = self.compile(ram=True, counter=True)
        nodes = read_adt(self.converter.generate(dtb, {}))
        self.assertEqual(nodes['/chosen']['dram-base'], struct.pack('<Q', TEST_RAM_BASE))
        self.assertEqual(nodes['/chosen']['dram-size'], struct.pack('<Q', TEST_RAM_SIZE))
        self.assertIn(b'xiaomi,shennong\0', nodes['/']['compatible'])
        self.assertEqual(nodes['/psci']['method'], b'smc\0')
        cpus = [nodes[path] for path in sorted(nodes) if path.startswith('/cpus/cpu')]
        self.assertEqual([struct.unpack('<I', node['reg'])[0] for node in cpus],
                         list(range(0, 0x800, 0x100)))
        self.assertEqual([node['state'] for node in cpus], [b'running\0'] + [b'waiting\0'] * 7)
        self.assertTrue(all(node['timebase-frequency'] == struct.pack('<I', TEST_COUNTER_HZ) for node in cpus))
        _, base, _ = struct.unpack('<QQQ', nodes['/arm-io']['ranges'])
        intc = nodes['/arm-io/intc']
        first, first_size, second, second_size = struct.unpack('<QQQQ', intc['reg'])
        self.assertEqual((base + first, first_size, base + second, second_size),
                         (0x17100000, 0x10000, 0x17180000, 0x200000))
        self.assertEqual(intc['redistributor-stride'], struct.pack('<Q', 0x40000))
        self.assertEqual([path for path in nodes if path.startswith('/arm-io/')], ['/arm-io/intc'])

    def test_iphone_profile_selects_verified_os_volume(self):
        profile_path = ROOT / 'profiles/os/ios-27.0.1-24A446-iphone16pro/profile.toml'
        profile = tomllib.loads(profile_path.read_text())
        dtb = self.compile(ram=True, counter=True)
        nodes = read_adt(self.converter.generate(dtb, profile))
        root = profile['root']
        expected = (b'<dict><key>IOProviderClass</key><string>IOMedia</string>'
                    b'<key>IOPropertyMatch</key><dict><key>UUID</key><string>'
                    + root['os_volume_uuid'].encode()
                    + b'</string></dict></dict>\0')
        self.assertEqual(nodes['/chosen']['root-matching'], expected)
        self.assertNotIn(root['systemos_volume_uuid'].encode(), nodes['/chosen']['root-matching'])
        self.assertNotIn('RootPolicies', nodes['/chosen/memory-map'])
