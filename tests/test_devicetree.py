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
MEASURED_RAM_BASE = 0xA8000000
MEASURED_RAM_SIZE = 0x10000000
MEASURED_COUNTER_HZ = 19200000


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

    def compile(self, source_text=None):
        source = ROOT / 'dts/shennong.dts'
        if source_text is not None:
            fixture = self.work / 'fixture.dts'
            fixture.write_text(source_text)
            source = fixture
        dtb = self.work / 'hardware.dtb'
        subprocess.run(['dtc', '-I', 'dts', '-O', 'dtb', '-i', ROOT / 'soc/sm8650/dts',
                        '-o', dtb, source], check=True)
        return dtb

    def test_board_refuses_adt_without_measured_counter(self):
        text = (ROOT / 'dts/shennong.dts').read_text()
        text = text.replace('        // Measured EL1 CNTFRQ_EL0 on shennong: 19,200,000 Hz.\n'
                            '        timebase-frequency = <19200000>;\n', '')
        dtb = self.compile(text)
        with self.assertRaisesRegex(self.converter.Error, 'timebase-frequency'):
            self.converter.generate(dtb, {})

    def test_real_board_encodes_cpu_psci_and_gic(self):
        profile = tomllib.loads(
            (ROOT / 'profiles/os/ios-27.0.1-24A446-iphone16pro/profile.toml').read_text())
        dtb = self.compile()
        nodes = read_adt(self.converter.generate(dtb, profile))
        self.assertEqual(nodes['/chosen']['dram-base'], struct.pack('<Q', MEASURED_RAM_BASE))
        self.assertEqual(nodes['/chosen']['dram-size'], struct.pack('<Q', MEASURED_RAM_SIZE))
        self.assertEqual(nodes['/chosen']['darwinboot-memory-size'],
                         struct.pack('<Q', MEASURED_RAM_SIZE))
        self.assertEqual(nodes['/chosen']['darwinboot-memory-excluded'], bytes(16 * 64))
        self.assertEqual(nodes['/chosen']['darwinboot-loader-inputs'], bytes(64))
        self.assertIn(b'xiaomi,shennong\0', nodes['/']['compatible'])
        self.assertEqual(nodes['/psci']['method'], b'smc\0')
        cpus = [nodes[path] for path in sorted(nodes) if path.startswith('/cpus/cpu')]
        self.assertEqual([struct.unpack('<I', node['reg'])[0] for node in cpus],
                         list(range(0, 0x800, 0x100)))
        self.assertEqual([node['state'] for node in cpus], [b'running\0'] + [b'waiting\0'] * 7)
        self.assertTrue(all(node['timebase-frequency'] == struct.pack('<I', MEASURED_COUNTER_HZ)
                            for node in cpus))
        _, base, _ = struct.unpack('<QQQ', nodes['/arm-io']['ranges'])
        intc = nodes['/arm-io/intc']
        first, first_size, second, second_size = struct.unpack('<QQQQ', intc['reg'])
        self.assertEqual((base + first, first_size, base + second, second_size),
                         (0x17100000, 0x10000, 0x17180000, 0x200000))
        self.assertEqual(intc['redistributor-stride'], struct.pack('<Q', 0x40000))
        self.assertEqual([path for path in nodes if path.startswith('/arm-io/')], ['/arm-io/intc'])

    def test_adt_build_entry_rejects_output_inside_repository(self):
        script = ROOT / 'scripts/build-shennong-iphone-adt.py'
        result = subprocess.run(
            [sys.executable, str(script), '--unixnu-source', str(Path(UPSTREAM)),
             '--out', str(ROOT / 'out')],
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn('Output must be outside the device repository', result.stderr)

    def test_iphone_profile_selects_verified_os_volume(self):
        profile_path = ROOT / 'profiles/os/ios-27.0.1-24A446-iphone16pro/profile.toml'
        profile = tomllib.loads(profile_path.read_text())
        dtb = self.compile()
        nodes = read_adt(self.converter.generate(dtb, profile))
        root = profile['root']
        expected = (b'<dict><key>IOProviderClass</key><string>IOMedia</string>'
                    b'<key>IOPropertyMatch</key><dict><key>UUID</key><string>'
                    + root['os_volume_uuid'].encode()
                    + b'</string></dict></dict>\0')
        self.assertEqual(nodes['/chosen']['root-matching'], expected)
        self.assertNotIn(root['systemos_volume_uuid'].encode(), nodes['/chosen']['root-matching'])
        self.assertNotIn('RootPolicies', nodes['/chosen/memory-map'])
