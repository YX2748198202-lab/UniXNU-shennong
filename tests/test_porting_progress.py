import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import porting_progress as progress


class PortingTests(unittest.TestCase):
    def setUp(self):
        self.device = dict(kind='device', revision='a' * 40, reference='docs/engineering-state.md',
                           command='fastboot boot test.img', result='shennong 24A446 production firmware=test '
                           + 'image_sha256=' + 'b' * 64 + ' verdict=pass')
        self.old = {'area': [dict(id=progress.IPHONE, status='host-verified', evidence=[]),
                             dict(id='cellular', status='planned', evidence=[])]}
        self.new = copy.deepcopy(self.old)
        self.new['area'][0].update(status='device-verified', evidence=[self.device])

    def test_promotion(self):
        progress.check_evidence(self.new, self.old)
        self.old['area'][0]['evidence'] = [dict(self.device, result='old')]
        with self.assertRaisesRegex(ValueError, 'promotion'):
            progress.check_evidence(self.new, self.old)

    def test_no_inherited_or_failed_proof(self):
        valid = self.device['result']
        for term in ('21H461', 'firmware=', 'image_sha256=', 'verdict=fail', 'verdict=unknown'):
            self.device['result'] = (valid.replace('24A446', term) if term == '21H461' else
                                     valid.replace(term, '') if term.endswith('=') else
                                     valid.replace('verdict=pass', term))
            with self.subTest(term=term), self.assertRaises(ValueError):
                progress.check_evidence(self.new, self.old)

    def test_preserves_manual_history(self):
        text = f'before\n{progress.START}\nold\n{progress.END}\nmanual log'
        updated = progress.replace_view(text, 'current')
        self.assertEqual(updated, progress.replace_view(updated, 'current'))
        self.assertTrue(updated.endswith('\nmanual log'))
        for bad in (text * 2, progress.END + progress.START, 'missing'):
            with self.assertRaises(ValueError):
                progress.replace_view(bad, 'current')

    def test_artifact_boundary(self):
        report = dict(format='MH_FILESET', inputs=dict(kernelcache_sha256='donor', native_sha256='1' * 64),
                      reference_sha256='2' * 64, matcher_version=8, matcher_signature='matcher',
                      closure=['Image4'], collection_base='0x1000', collection_slide='0x0',
                      native_link_address='0x1000',
                      missing={'Image4': {'0x1000': 3}}, candidate_sha256='2' * 64, candidate_written=False,
                      runtime_qualified=False, loadable=False, stubbed={})
        reviewed = dict(report, missing={'Image4': {'0x1000': 1}})
        result = progress.prelink_result(report, reviewed, 'donor')
        self.assertIn('sites=3->1', result)
        self.assertNotIn('2' * 64, result)
        for change in (dict(closure=['other']), dict(candidate_written=True), dict(stubbed={'one': 1}),
                       dict(reference_sha256='different'), dict(missing={'Image4': {'one': -1}})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                progress.prelink_result(report, dict(reviewed, **change), 'donor')
        with self.assertRaisesRegex(ValueError, 'donor'):
            progress.prelink_result(report, reviewed, 'different')

    def test_status_downgrade(self):
        self.new['area'][0]['status'] = 'host-verified'
        old = {'area': [dict(id=progress.IPHONE, status='device-verified', evidence=[]),
                        dict(id='cellular', status='planned', evidence=[])]}
        with self.assertRaisesRegex(ValueError, 'downgraded'):
            progress.check_evidence(self.new, old)
