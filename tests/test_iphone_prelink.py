import importlib.util
from pathlib import Path
import unittest


spec = importlib.util.spec_from_file_location(
    'iphone_prelink', Path(__file__).resolve().parents[1] / 'scripts/check-iphone-prelink.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class OriginalKernelFixture:
    def function_starts(self):
        return [0x1004]

    def section(self, va):
        if 0x1000 <= va < 0x2000:
            return {'segment': '__TEXT_EXEC', 'name': '__text'}
        return None


class IPhonePrelinkTests(unittest.TestCase):
    def test_unresolved_rebased_targets_keep_each_consumer(self):
        report = {
            'inputs': {'entry': 'com.apple.kernel'},
            'reference_sha256': 'fixture',
            'missing_address_space': 'output collection',
            'collection_slide': '-0x100',
            'missing': {'first': {'0xf04': 2, '0xf10': 1}, 'second': {'0xf04': 3}},
            'statistics': {'unproven_kernel_page_references': 1},
        }
        function = {'name': '_ambiguous'}
        pairing = {
            'inputs': report['inputs'],
            'reference_sha256': 'fixture',
            'functions': {'0x1004': function},
            'data': {},
            'conflicts': [{'orig': '0x1004', 'kind': 'double-bind'}],
        }
        detail = module.unresolved_targets(report, pairing, OriginalKernelFixture())
        first, second = detail['unresolved_target_details']
        self.assertEqual(detail['unresolved_unique_targets'], 2)
        self.assertEqual(detail['unproven_kernel_page_references'], 1)
        self.assertEqual(first['donor_va'], '0x1004')
        self.assertEqual(first['kind'], 'function-start')
        self.assertEqual(first['pairing_record'], function)
        self.assertEqual(first['recorded_conflicts'], ['double-bind'])
        self.assertEqual(first['sites'], {'first': 2, 'second': 3})
        self.assertEqual(second['kind'], 'text-other')

        pairing['reference_sha256'] = 'different'
        with self.assertRaisesRegex(ValueError, 'different inputs'):
            module.unresolved_targets(report, pairing, OriginalKernelFixture())
