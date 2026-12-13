import hashlib
import importlib.util
import json
import os
import shutil
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch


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
    def test_prelink_roots_are_loaded_from_profile(self):
        profile = module.ROOT / "profiles/os" / module.PROFILE / "profile.toml"
        self.assertEqual(module.load_prelink_roots(profile), (
            "com.apple.filesystems.apfs",
            "com.apple.driver.AppleMobileFileIntegrity",
            "com.apple.security.AppleImage4",
            "com.apple.kext.CoreTrust",
        ))

    def test_prelink_roots_reject_duplicates_and_empty_values(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory) / "profile.toml"
            profile.write_text("[kernel.prelink]\nroots = [\"a\", \"a\"]\n")
            with self.assertRaisesRegex(ValueError, "unique"):
                module.load_prelink_roots(profile)

    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE'), 'requires pinned Mach-O scanner')
    def test_reset_time_requires_writable_epoch_and_timestamp_store(self):
        kit = str(Path(os.environ['UNIXNU_SOURCE']) / 'kits/XnuPrelink')
        image = OriginalKernelFixture()
        section = {'segment': '__DATA', 'name': '__data'}
        def check():
            return module.reset_time_error(image, 0x1000, {'_wake_conttime': {0x1010}}, [0x1000, 0x100c])
        with patch.object(sys, 'path', [kit, *sys.path]), patch.object(image, 'section', return_value=section), \
                patch.object(image, 'read', create=True) as read:
            # ADRP X8, page; STR X0, [X8, #16]; RET.
            read.return_value = struct.pack('<III', 0x90000008, 0xf9000900, 0xd65f03c0)
            self.assertIsNone(check())
            section['segment'] = '__DATA_CONST'
            self.assertIsNotNone(check())
            section['segment'] = '__DATA'
            for word in (0xd65f03c0, 0xf9000901, 0xf9400900, 0xf9000500):
                read.return_value = struct.pack('<III', 0x90000008, word, 0xd65f03c0)
                self.assertIsNotNone(check())

    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE'), 'requires pinned Mach-O scanner')
    def test_image4_monitor_selector_and_loader_buffer_calls(self):
        kit = str(Path(os.environ['UNIXNU_SOURCE']) / 'kits/XnuPrelink')
        body = 0xfffffff00b120000
        transfer, dispatch, reclaim = 0xfffffff00b11c810, 0xfffffff00b11bfe0, 0xfffffff00b11c8f4

        def fixture(selector, calls):
            # Synthetic MOVZ and BL instructions. No donor bytes are included.
            words = [0x52800000 | (selector << 5)]
            for target in calls:
                pc = body + len(words) * 4
                words.append(0x94000000 | (((target - pc) // 4) & 0x3ffffff))
            return struct.pack(f'<{len(words)}I', *words)

        with patch.object(sys, 'path', [kit, *sys.path]):
            verify = module.verify_image4_dispatch
            for selector, count in ((0x34, 0), (0x35, 0), (0x36, 2), (0x37, 1)):
                calls = [transfer] * count + [dispatch] + [reclaim] * count
                verify(selector, body, fixture(selector, calls))
                with self.assertRaisesRegex(ValueError, 'selector'):
                    verify(selector, body, fixture(selector ^ 1, calls))
            for calls in ([transfer, dispatch], [dispatch, transfer, reclaim], [transfer, reclaim],
                          [transfer, dispatch, dispatch, reclaim], [reclaim, dispatch, transfer]):
                with self.assertRaises(ValueError):
                    verify(0x37, body, fixture(0x37, calls))

    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE'), 'requires pinned Mach-O scanner')
    def test_sleep_requires_distinct_provider_and_resume_calls(self):
        kit = str(Path(os.environ['UNIXNU_SOURCE']) / 'kits/XnuPrelink')
        image = OriginalKernelFixture()
        starts = [0x1000, 0x100c, 0x1020, 0x1030, 0x1040]
        deps = {'_shennong_platform_sleep': {0x1020}, '_arm_init_cpu': {0x1030},
                '_arm64_prepare_for_sleep': {0x1040}}
        with patch.object(sys, 'path', [kit, *sys.path]), patch.object(
                image, 'read', create=True, return_value=struct.pack('<III', 0x94000008, 0x9400000b, 0xd503201f)) as read:
            verify = module.sleep_provider_error
            self.assertIsNone(verify(image, 0x1000, deps, starts))
            for bad in ({}, deps | {'_arm_init_cpu': {0x1020}}, deps | {'_arm_init_cpu': {0x1030, 0x1040}}):
                self.assertIsNotNone(verify(image, 0x1000, bad, starts))
            for words in ((0x94000008, 0xd503201f, 0xd503201f), (0x94000008, 0x9400000b, 0x1400000e)):
                read.return_value = struct.pack('<III', *words)
                self.assertIsNotNone(verify(image, 0x1000, deps, starts))

    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE'), 'requires pinned Mach-O scanner')
    def test_image4_storage_requires_direct_native_provider(self):
        kit = str(Path(os.environ['UNIXNU_SOURCE']) / 'kits/XnuPrelink')
        image = OriginalKernelFixture()
        starts = [0x1000, 0x1004, 0x1020]
        providers = {'_xnu_image4_storage_data': {0x1020}}
        # b 0x1020 from 0x1000. A same-named provider without that edge is insufficient.
        with patch.object(sys, 'path', [kit, *sys.path]), patch.object(
                image, 'read', create=True, return_value=struct.pack('<I', 0x14000008)) as read:
            verify = module.image4_storage_error
            self.assertIsNone(verify(image, 0x1000, providers, starts))
            for bad in ({}, {'_xnu_image4_storage_data': {0x1004, 0x1020}},
                        providers | {'_ppl_image4_storage_data': {0x1030}},
                        providers | {'_txm_image4_storage_data': {0x1030}}):
                self.assertIsNotNone(verify(image, 0x1000, bad, starts))
            self.assertIsNotNone(verify(image, 0x1000, providers, starts[:-1]))
            read.return_value = struct.pack('<I', 0x14000001)
            self.assertIsNotNone(verify(image, 0x1000, providers, starts))

    def test_image4_inventory_only_reports_exact_defined_entries(self):
        fixture = OriginalKernelFixture()
        with patch.object(fixture, 'symbols', create=True, return_value={
            4: ['_kernel_image4_monitor_trap', '_txm_image4_monitor_trap.extra'],
            8: ['_xnu_image4_storage_data'],
            12: ['_xnu_image4_monitor_trap'],
            16: ['__kernel_image4_monitor_trap'],
            20: ['_ppl_image4_storage_data'],
        }):
            self.assertEqual(module.image4_provider_symbols(fixture), {
                'kernel': ['monitor_trap'],
                'xnu': ['storage_data', 'monitor_trap'],
                'ppl': ['storage_data'],
            })
        with patch.object(fixture, 'symbols', create=True, return_value={}):
            self.assertEqual(module.image4_provider_symbols(fixture), {})

    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE'), 'requires the pinned upstream profiles')
    def test_profile_patch_series_resolves_in_the_isolated_upstream(self):
        upstream = Path(os.environ['UNIXNU_SOURCE']).resolve()
        series = module.ROOT / 'profiles/os' / module.PROFILE / 'patches/xnu/series'
        installed_profile = upstream / 'profiles/os' / module.PROFILE
        local_profile = series.parents[2]
        for line in series.read_text().splitlines():
            entry = line.strip()
            if not entry or entry.startswith('#'):
                continue
            if entry.startswith('arch:'):
                patch = (upstream / 'profiles/arch/arm64e' / entry.removeprefix('arch:')).resolve()
            else:
                patch = (installed_profile / 'patches/xnu' / entry).resolve()
                if patch.is_relative_to(installed_profile):
                    # build-iphone-kernel.sh copies this profile into upstream.
                    patch = local_profile / patch.relative_to(installed_profile)
            with self.subTest(entry=entry):
                self.assertTrue(patch.is_file(), patch)

    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE'), 'requires the pinned XnuPrelink fixture')
    def test_continuous_time_digest_matches_reviewed_xnuprelink_body(self):
        fixture_path = Path(os.environ['UNIXNU_SOURCE']) / 'kits/XnuPrelink/fixtures/fileset-24A446-symbols.json'
        fixture = json.loads(fixture_path.read_text())
        config_path = module.ROOT / 'profiles/os' / module.PROFILE / 'reviewed-functions.toml'
        config = tomllib.loads(config_path.read_text())
        symbol = '_mach_continuous_time'
        expected, = (entry for entry in fixture['functions'] if entry['native_symbol'] == symbol)
        actual, = (entry for entry in config['function'] if entry['symbol'] == symbol)
        self.assertEqual((actual['size'], actual['sha256']),
                         (expected['original_size'], expected['original_sha256']))

    def test_darwinboot_parser_acceptance_requires_exact_strict_output(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            path = folder / 'kernel.macho'
            path.write_bytes(b'fileset fixture')
            report = {'format': 'MH_FILESET', 'mapping_complete': True,
                      'candidate_written': True, 'allow_missing': False,
                      'missing': {}, 'stubbed': {}, 'candidate_bytes': path.stat().st_size,
                      'candidate_sha256': module.digest(path)}
            for override in ({'candidate_written': False}, {'allow_missing': True},
                             {'missing': {'owner': {'0x1': 1}}}, {'stubbed': {'owner': {'0x1': 1}}},
                             {'stub_symbol': 'stub'}, {'candidate_sha256': 'wrong'}, {'candidate_bytes': 0}):
                with self.subTest(override=override), patch.object(module.subprocess, 'run') as spawn:
                    with self.assertRaises(ValueError):
                        module.verify_darwinboot_candidate(folder, path, report | override)
                    spawn.assert_not_called()

            darwinboot = folder / 'drivers/DarwinBoot'
            for rel in ('Test/test-kernel-parser.py', 'DarwinBootPkg/Driver/DarwinBoot.c'):
                file = darwinboot / rel
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b'pinned contents')
            with patch.object(module.subprocess, 'check_output',
                              side_effect=['pin\n', b'pinned contents', b'pinned contents']), \
                    patch.object(module.subprocess, 'run') as spawn:
                verified = module.verify_darwinboot_candidate(folder, path, report)
                spawn.assert_called_once_with([sys.executable, '-E', darwinboot / 'Test/test-kernel-parser.py',
                                               path], check=True, stdout=subprocess.PIPE,
                                               stderr=subprocess.STDOUT, text=True)
                self.assertTrue(verified['darwinboot_parser_accepted'])
                self.assertFalse(verified['runtime_qualified'])

    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE') and shutil.which('clang'),
                         'requires the pinned DarwinBoot parser and clang')
    def test_darwinboot_parser_reads_fileset_membership(self):
        upstream = Path(os.environ['UNIXNU_SOURCE'])
        base, length, member = 0xfffffff007004000, 8192, 4096
        subtype = 0x80000002

        def segment(va, offset, size):
            return struct.pack('<II16sQQQQIIII', 0x19, 72, b'__TEXT', va, size,
                               offset, size, 5, 5, 0, 0)

        def header(kind, flags, *commands):
            size = sum(map(len, commands))
            return struct.pack('<8I', 0xfeedfacf, 0x100000c, subtype, kind,
                               len(commands), size, flags, 0) + b''.join(commands)

        thread = bytearray(288)
        struct.pack_into('<4I', thread, 0, 5, 288, 6, 68)
        struct.pack_into('<Q', thread, 272, base + member + 1024)
        entry = struct.pack('<IIQQII24s', 0x80000035, 56, base + member,
                            member, 32, 0, b'com.apple.kernel')
        container = header(12, 0, segment(base, 0, length), thread, entry)
        nested = header(2, 0x80000000, segment(base + member, member, member), thread)
        payload = bytearray(length)
        payload[:len(container)] = container
        payload[member:member + len(nested)] = nested
        report = {'format': 'MH_FILESET', 'mapping_complete': True,
                  'candidate_written': True, 'allow_missing': False,
                  'missing': {}, 'stubbed': {}, 'candidate_bytes': length}
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'fixture.macho'
            path.write_bytes(payload)
            report['candidate_sha256'] = module.digest(path)
            verified = module.verify_darwinboot_candidate(upstream, path, report)
            self.assertTrue(verified['darwinboot_parser_accepted'])
            self.assertFalse(verified['runtime_qualified'])

            # A matching file hash cannot hide a shifted entry VA.
            struct.pack_into('<Q', payload, 32 + 72 + 288 + 8, base + member + 8)
            path.write_bytes(payload)
            report['candidate_sha256'] = module.digest(path)
            with self.assertRaisesRegex(ValueError, 'Pinned DarwinBoot parser exited 1'):
                module.verify_darwinboot_candidate(upstream, path, report)

    def test_panic_hook_requires_writable_initialized_arm64e_callback(self):
        slot, callback, dispatch = 0x2000, 0x4000, 0x5000
        symbols = {slot: ['_PE_arm_debug_panic_hook'], callback: ['_PE_arm_panic_hook'],
                   dispatch: ['_PE_panic_hook']}
        section = {'segment': '__DATA', 'name': '__data', 'va': slot, 'size': 8}
        initial = (callback, 1, 0, 0x2abe, 0)

        class Fixture:
            def symbols(self):
                return symbols

            def section(self, va):
                return section

            def function_starts(self):
                return [callback, dispatch]

            def fixups(self):
                return {slot: initial}

        image = Fixture()
        self.assertEqual(module.native_panic_hook(image), (slot, None))
        for change in ({'segment': '__TEXT', 'name': '__const'}, {'segment': '__DATA_CONST'},
                       {'size': 7}, {'name': '__bss'}):
            with self.subTest(change=change), patch.dict(section, change):
                self.assertIsNone(module.native_panic_hook(image)[0])
        for bad in (None, (callback, 0, None, None, None), (dispatch, *initial[1:]),
                    (callback, 1, 0, 0, 0), (callback, 1, 1, 0x2abe, 0), (callback, 1, 0, 0x2abe, 1)):
            with self.subTest(bad=bad), patch.object(image, 'fixups', return_value={slot: bad}):
                self.assertIsNone(module.native_panic_hook(image)[0])
        with patch.dict(symbols, {slot + 8: symbols[slot]}):
            self.assertIsNone(module.native_panic_hook(image)[0])
        with patch.object(image, 'function_starts', return_value=[dispatch]):
            self.assertIsNone(module.native_panic_hook(image)[0])

    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE'), 'requires pinned XnuPrelink')
    def test_watchdog_hook_does_not_override_pairs_or_accept_wrong_inputs(self):
        kit = str(Path(os.environ['UNIXNU_SOURCE']) / 'kits/XnuPrelink')
        donor, native = OriginalKernelFixture(), OriginalKernelFixture()
        donor.data, native.data = b'donor', b'native'
        cfg = {'address': 16, 'kernelcache_sha256': hashlib.sha256(donor.data).hexdigest()}
        pairing = {'data': {}, 'functions': {}, 'inputs': {
            'entry': 'com.apple.kernel', 'kernelcache_sha256': cfg['kernelcache_sha256'],
            'native_sha256': hashlib.sha256(native.data).hexdigest()}}
        args = cfg, donor, donor, native, pairing
        with patch.object(sys, 'path', [kit, *sys.path]):
            self.assertEqual(module.bind_watchdog_hook(*args, set()), ([], {}))
            with patch.dict(cfg, kernelcache_sha256='other'), self.assertRaisesRegex(ValueError, 'KernelCache'):
                module.bind_watchdog_hook(*args, {'0x10'})
            with patch.dict(pairing['inputs'], native_sha256='other'), self.assertRaisesRegex(ValueError, 'inputs'):
                module.bind_watchdog_hook(*args, {'0x10'})
            with patch.object(module, 'verify_watchdog_import'), patch.object(module, 'native_panic_hook') as hook:
                hook.return_value = (None, 'read-only')
                self.assertEqual(module.bind_watchdog_hook(*args, {'0x10'})[0], [])
                self.assertFalse(pairing['data'])
                hook.return_value = (0x2000, None)
                module.bind_watchdog_hook(*args, {'0x10'})
                self.assertEqual(pairing['data']['0x10']['native'], '0x2000')
                with self.assertRaisesRegex(ValueError, 'overwrite'):
                    module.bind_watchdog_hook(*args, {'0x10'})

    def test_vfs_smr_needs_object_and_both_chained_startup_entries(self):
        domain, callback, start = 0x2000, 0x4000, 0x8000
        data = struct.pack('<5Q24s', 2, 2, 0, 0, 0, b'VFS')
        hooks = (struct.pack('<II16x', 1, 0xffffffff)
                 + struct.pack('<II16x', 7, 0xffffffff))

        class Fixture:
            def section(self, va):
                for base, size, seg, name in (
                    (domain, len(data), '__DATA', '__data'),
                    (start, len(hooks), '__KLDDATA', '__init_entry_set'),
                ):
                    if base <= va < base + size:
                        return {'va': base, 'size': size, 'segment': seg, 'name': name}

            def read(self, va, length):
                base, payload = (start, hooks) if va >= start else (domain, data)
                return payload[va - base:va - base + length]

        fixups = {
            start + 8: (callback, 1, 0, 10942, 0),
            start + 16: (domain, 0, None, None, None),
            start + 32: (callback, 1, 0, 10942, 0),
            start + 40: (domain, 0, None, None, None),
        }
        image = Fixture()
        verify = module.verify_smr_domain
        self.assertTrue(verify(image, fixups, domain, callback, (1, 7), 'VFS'))
        self.assertFalse(verify(image, fixups, domain, callback, (1, 7), 'other'))
        self.assertFalse(verify(image, fixups, domain + 8, callback, (1, 7), 'VFS'))
        self.assertFalse(verify(image, fixups, domain, callback + 4, (1, 7), 'VFS'))
        patched = dict(fixups)
        del patched[start + 40]
        self.assertFalse(verify(image, patched, domain, callback, (1, 7), 'VFS'))
        patched = dict(fixups)
        patched[domain + 16] = (domain, 0, None, None, None)
        self.assertFalse(verify(image, patched, domain, callback, (1, 7), 'VFS'))
        patched = dict(fixups)
        patched[start + 32] = (callback, 1, 2, 10942, 0)
        self.assertFalse(verify(image, patched, domain, callback, (1, 7), 'VFS'))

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


    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE'), 'requires the pinned XnuPrelink readers')
    def test_reviewed_metaclass_slot_requires_complete_matching_evidence(self):
        # Synthetic ADRP/ADD pairs set x0 to the class object and x1 to its name.
        # BL at 0x1020 then calls the constructor at 0x1100.
        words = (0xd503201f,) * 4 + (0x90000000, 0x91080000, 0x90000001,
                                                0x910c0021, 0x94000038)
        entry = {'class': 'IOCPU', 'address': 0x1400, 'object': 0x1200,
                 'call': 0x1020, 'argument': 0}
        donor_fixup = (entry['object'], 0, None, None, None)

        class DonorFixture:
            data = b'donor'

            def read(self, va, length):
                return struct.pack('<9I', *words)[va - 0x1000:va - 0x1000 + length]

            def cstring(self, va):
                return 'IOCPU' if va == 0x1300 else None

            def section(self, va):
                return {'segment': '__DATA_CONST'} if va == entry['address'] else None

            def fixups(self):
                return {entry['address']: donor_fixup}

        class NativeFixture:
            data = b'native'

            def symbols(self):
                return {0x2000: ['__ZN5IOCPU9metaClassE'], 0x2100: ['__ZN5IOCPU10gMetaClassE']}

            def fixups(self):
                return {0x2000: (0x2100, 0, None, None, None)}

        donor = DonorFixture()
        native = NativeFixture()
        config = {'constructor': 0x1100, 'slot': [entry],
                  'kernelcache_sha256': hashlib.sha256(donor.data).hexdigest()}
        pairing = {'functions': {}, 'data': {},
                   'inputs': {'kernelcache_sha256': config['kernelcache_sha256'],
                              'native_sha256': hashlib.sha256(native.data).hexdigest(),
                              'entry': 'com.apple.kernel'}}
        address = hex(entry['address'])
        kit = Path(os.environ['UNIXNU_SOURCE']) / 'kits/XnuPrelink'
        with patch.object(sys, 'path', [str(kit), *sys.path]):
            with patch.object(donor, 'section', return_value=None):
                with self.assertRaisesRegex(ValueError, 'donor slot does not point'):
                    module.verify_donor_metaclass(entry, config, donor, donor.fixups())
            with patch.object(native, 'fixups', return_value={0x2000: (0x2100, 1, 0, 0, 0)}):
                accepted, unavailable = module.bind_native_metaclass_slots(
                    config, donor, donor, native, pairing, {address})
                self.assertFalse(accepted)
                self.assertIn('pointer authentication', unavailable['IOCPU'])
                self.assertFalse(pairing['data'])
            accepted, unavailable = module.bind_native_metaclass_slots(
                config, donor, donor, native, pairing, {address})
        self.assertEqual(accepted, ['IOCPU'])
        self.assertFalse(unavailable)
        self.assertEqual(pairing['data'][address]['native'], '0x2000')


    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE'), 'requires the pinned XnuPrelink readers')
    def test_ossymbol_global_requires_equivalent_linked_initializers(self):
        # x0 points at the literal at 0x1300; BL calls 0x1100;
        # the returned x0 is stored in the pointer slot at 0x1400.
        words = (0x90000000, 0x910c0000, 0x9400003e, 0x90000008, 0xf9020100)
        entry = {'symbol': '_symbol', 'literal': 'key', 'address': 0x1400,
                 'store': 0x1010, 'native_initializer': '_init'}
        constructor = 0x1100

        class Fixture:
            def __init__(self, data):
                self.data = data
                self.words = words

            def section(self, va):
                for name, base, size in (('__text', 0x1000, 0x120), ('__common', 0x1400, 8)):
                    if base <= va < base + size:
                        return {'name': name, 'va': base, 'size': size,
                                'segment': '__TEXT_EXEC' if name == '__text' else '__DATA'}

            def read(self, va, length):
                return struct.pack('<5I', *self.words)[va - 0x1000:va - 0x1000 + length]

            def cstring(self, va):
                return 'key' if va == 0x1300 else None

            def fixups(self):
                return {}

            def symbols(self):
                return {0x1000: ['_init'], 0x1100: ['__ZN8OSSymbol17withCStringNoCopyEPKc'],
                        0x1400: ['_symbol']}

            def function_starts(self):
                return [0x1000, 0x1014, 0x1100]

        donor, native = Fixture(b'donor'), Fixture(b'native')
        sha = lambda image: hashlib.sha256(image.data).hexdigest()
        config = {'constructor': constructor, 'global': [entry], 'kernelcache_sha256': sha(donor)}
        pairing = {'functions': {}, 'data': {},
                   'inputs': {'kernelcache_sha256': sha(donor), 'native_sha256': sha(native),
                              'entry': 'com.apple.kernel'}}
        address = hex(entry['address'])
        kit = Path(os.environ['UNIXNU_SOURCE']) / 'kits/XnuPrelink'

        def bind():
            return module.bind_native_ossymbol_globals(config, donor, donor, native, pairing, {address})

        with patch.object(sys, 'path', [str(kit), *sys.path]):
            for changes, factory in (({'literal': 'wrong'}, constructor), ({}, constructor + 4)):
                with self.assertRaisesRegex(ValueError, 'initializer differs'):
                    module.verify_donor_ossymbol_global(entry | changes, factory, donor, {})
            with self.assertRaisesRegex(ValueError, 'invalid donor'):
                module.verify_donor_ossymbol_global(entry, constructor, donor, {0x1400: ()})
            for index in (2, 4):  # Wrong factory or store address.
                bad_words = list(words)
                bad_words[index] ^= 0x400 if index == 4 else 0x1
                with patch.object(donor, 'words', bad_words):
                    with self.assertRaisesRegex(ValueError, 'initializer differs'):
                        bind()
            for symbols, reason in ((native.symbols() | {0x1410: ['_symbol']}, 'ambiguous'),
                                    (native.symbols() | {0x1400: [], 0x1410: ['_symbol']}, 'plain')):
                with patch.object(native, 'symbols', return_value=symbols):
                    accepted, unavailable = bind()
                    self.assertFalse(accepted)
                    self.assertIn(reason, unavailable['_symbol'])
            with patch.object(native, 'cstring', return_value='different'):
                accepted, unavailable = bind()
                self.assertFalse(accepted)
                self.assertIn('not uniquely verified', unavailable['_symbol'])
            self.assertFalse(pairing['data'])
            self.assertEqual(bind(), (['_symbol'], {}))
            self.assertEqual(pairing['data'][address]['native'], '0x1400')
            with self.assertRaisesRegex(ValueError, 'Refuse to overwrite'):
                bind()


    def test_authenticated_method_slot_checks_target_and_pac_layout(self):
        class TableFixture:
            def section(self, va):
                return {'segment': '__DATA_CONST', 'name': '__const', 'va': 0x1000, 'size': 0x20}

            def read(self, va, length):
                return bytes(length)

        table = TableFixture()
        fixups = {0x1018: (0x2000, 1, 0, 215, 1)}
        verify = module.authenticated_method_slot
        self.assertTrue(verify(table, fixups, 0x1000, 0x18, 0x2000, (1, 0, 215, 1)))
        for offset, target, metadata in (
            (0x10, 0x2000, (1, 0, 215, 1)),
            (0x18, 0x2004, (1, 0, 215, 1)),
            (0x18, 0x2000, (1, 0, 215, 0)),
            (0x18, 0x2000, (1, 0, 20578, 1)),
            (0x20, 0x2000, (1, 0, 215, 1)),
        ):
            with self.subTest(offset=offset, target=target, metadata=metadata):
                self.assertFalse(verify(table, fixups, 0x1000, offset, target, metadata))
        self.assertFalse(verify(table, fixups | {0x1008: (0, 0, 0, 0, 0)},
                                0x1000, 0x18, 0x2000, (1, 0, 215, 1)))

    @unittest.skipUnless(os.getenv('UNIXNU_SOURCE'), 'requires the pinned XnuPrelink readers')
    def test_reviewed_function_binding_checks_body_and_unique_native_entry(self):
        body = bytes.fromhex('7f2303d5ff0f5fd6')
        entry = {'address': 0x1000, 'symbol': '_printf', 'size': len(body),
                 'sha256': hashlib.sha256(body).hexdigest()}

        class FunctionFixture:
            def __init__(self, data, start):
                self.data = data
                self.start = start

            def function_starts(self):
                return [self.start, self.start + len(body)]

            def section(self, address):
                if self.start <= address < self.start + 0x100:
                    return {'segment': '__TEXT_EXEC', 'name': '__text',
                            'va': self.start, 'size': 0x100}
                return None

            def read(self, address, length):
                offset = address - self.start
                return body[offset:offset + length]

            def symbols(self):
                return {self.start: ['_printf']}

        donor = FunctionFixture(b'donor', 0x1000)
        native = FunctionFixture(b'native', 0x2000)
        sha = lambda image: hashlib.sha256(image.data).hexdigest()
        config = {'function': [entry], 'kernelcache_sha256': sha(donor)}
        pairing = {'functions': {}, 'data': {},
                   'inputs': {'kernelcache_sha256': sha(donor), 'native_sha256': sha(native),
                              'entry': 'com.apple.kernel'}}
        kit = Path(os.environ['UNIXNU_SOURCE']) / 'kits/XnuPrelink'

        def bind():
            return module.bind_reviewed_functions(config, donor, donor, native, pairing, {'0x1000'})

        # A changed layout can move the same required entry from missing to matched.
        # Neither an unexpected automatic target nor an empty provider is acceptable.
        clock = '_ml_set_reset_time'
        checked = dict(config, function=[dict(entry, symbol=clock)])
        def verify_auto(mapped):
            auto = dict(pairing, functions={'0x1000': mapped})
            return module.bind_reviewed_functions(checked, donor, donor, native, auto, set())

        with patch.object(sys, 'path', [str(kit), *sys.path]), \
                patch('fileset_names.external_definitions', return_value={clock: 0x2000}), \
                patch.object(native, 'symbols', return_value={0x2000: [clock]}), \
                patch.object(module, 'reset_time_error', return_value=None) as check:
            self.assertEqual(verify_auto({'native': '0x2000', 'addend': 0}), ([clock], {}))
            check.assert_called_once()
            for mapped in ({}, {'native': '0x2004'}, {'native': '0x2000', 'addend': 4}):
                with self.assertRaisesRegex(ValueError, 'unexpected automatic binding'):
                    verify_auto(mapped)
            check.return_value = 'empty provider'
            with self.assertRaisesRegex(ValueError, 'empty provider'):
                verify_auto({'native': '0x2000'})

        with patch.object(sys, 'path', [str(kit), *sys.path]):
            with patch('fileset_names.external_definitions', return_value={'_printf': 0x2000}):
                with patch.object(donor, 'read', return_value=bytes(len(body))):
                    with self.assertRaisesRegex(ValueError, 'function bytes differ'):
                        bind()
                with patch.object(native, 'function_starts', return_value=[0x2004]):
                    accepted, unavailable = bind()
                    self.assertFalse(accepted)
                    self.assertIn('unique native function entry', unavailable['_printf'])
                with patch.object(native, 'symbols', return_value={0x2000: ['_printf'], 0x2004: ['_printf']}):
                    accepted, unavailable = bind()
                    self.assertFalse(accepted)
                    self.assertIn('unique native function entry', unavailable['_printf'])
                entry['requires_pair'] = {'address': 0x1010, 'symbol': '_alloc'}
                with patch('fileset_names.external_definitions',
                           return_value={'_printf': 0x2000, '_alloc': 0x2008}), \
                        patch.object(native, 'symbols', return_value={0x2000: ['_printf'], 0x2008: ['_alloc']}):
                    self.assertIn('companion binding', bind()[1]['_printf'])
                    pairing['functions']['0x1010'] = {'native': '0x2004'}
                    self.assertIn('companion binding', bind()[1]['_printf'])
                    pairing['functions']['0x1010'] = {'native': '0x2008'}
                    self.assertEqual(bind(), (['_printf'], {}))
                    del pairing['functions']['0x1000'], pairing['functions']['0x1010']
                del entry['requires_pair']
                native_code = struct.pack('<2I', 0x94000004, 0xd65f03c0)  # bl 0x2010, ret
                native_shape = struct.pack('<2I', 0x94000000, 0xd65f03c0)
                entry['native_body'] = {'size': 8,
                                        'shape_sha256': hashlib.sha256(native_shape).hexdigest(),
                                        'operands': [{'offset': 0, 'symbol': '_callee'}]}
                with patch.object(native, 'symbols', return_value={0x2000: ['_printf'],
                                                                   0x2010: ['_callee']}), \
                        patch.object(native, 'read', return_value=native_code) as read:
                    self.assertEqual(bind(), (['_printf'], {}))
                    del pairing['functions']['0x1000']
                    read.return_value = struct.pack('<2I', 0x94000005, 0xd65f03c0)
                    self.assertIn('body or operands differ', bind()[1]['_printf'])
                    read.return_value = struct.pack('<2I', 0xd65f03c0, 0xd503201f)
                    self.assertIn('body or operands differ', bind()[1]['_printf'])
                del entry['native_body']
                entry['imports'] = [
                    {'owner': 'fixture.consumer', 'site': 0x3008, 'key': 0,
                     'diversity': 7, 'address_diversity': 1},
                    {'owner': 'fixture.second', 'site': 0x4008, 'key': 0,
                     'diversity': 11, 'address_diversity': 1},
                ]
                entries = {'fixture.consumer': (0x3000, 0x300), 'fixture.second': (0x4000, 0x400)}
                with patch.object(donor, 'entries', entries, create=True), \
                        patch.object(donor, 'fixups', create=True) as fixups, \
                        patch('kc_image.Image') as consumer:
                    expected = (0x1000, 1, 0, 7, 1)
                    for bad in ((0x1004, 1, 0, 7, 1), (0x1000, 1, 0, 7, 0)):
                        fixups.return_value = {0x3008: bad}
                        with self.assertRaisesRegex(ValueError, 'authentication import differs'):
                            bind()
                    fixups.return_value = {0x3008: expected}
                    consumer.return_value.section.return_value = None
                    with self.assertRaisesRegex(ValueError, 'authentication import differs'):
                        bind()
                    section = {'segment': '__DATA_CONST', 'name': '__auth_got',
                               'va': 0x3008, 'size': 8}
                    consumer.return_value.section.return_value = section | {'size': 4}
                    with self.assertRaisesRegex(ValueError, 'authentication import differs'):
                        bind()
                    second = section | {'va': 0x4008}
                    consumer.return_value.section.side_effect = {0x3008: section, 0x4008: second}.get
                    with self.assertRaisesRegex(ValueError, 'authentication import differs in fixture.second'):
                        bind()
                    self.assertFalse(pairing['functions'])
                    fixups.return_value = {0x3008: expected, 0x4008: (0x1000, 1, 0, 11, 1)}
                    self.assertEqual(bind(), (['_printf'], {}))
                    consumer.assert_called_with(donor.data, 0x400)
                    consumer.return_value.section.assert_called_with(0x4008)
                    with self.assertRaisesRegex(ValueError, 'Refuse to overwrite'):
                        bind()
                self.assertEqual(pairing['functions']['0x1000']['native'], '0x2000')
