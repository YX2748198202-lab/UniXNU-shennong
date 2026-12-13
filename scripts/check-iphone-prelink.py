#!/usr/bin/env python3
"""Check strict fileset prelink against the pinned original iPhone KernelCache."""

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tomllib


ROOT = Path(__file__).resolve().parents[1]
PROFILE = "ios-27.0.1-24A446-iphone16pro"


def load_prelink_roots(profile_path):
    """Load the audited production root components from the OS profile."""
    with profile_path.open("rb") as stream:
        profile = tomllib.load(stream)
    try:
        roots = profile["kernel"]["prelink"]["roots"]
    except (KeyError, TypeError) as error:
        raise ValueError(f"{profile_path}: missing [kernel.prelink].roots") from error
    if (not isinstance(roots, list) or not roots
            or any(not isinstance(root, str) or not root for root in roots)
            or len(set(roots)) != len(roots)):
        raise ValueError(f"{profile_path}: roots must be a non-empty list of unique names")
    return tuple(roots)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetched_cache_path(stdout, output):
    # The pinned CLI prints its IPSW diagnostic lines to stdout before the path.
    records = [line for line in stdout.splitlines() if line.strip()]
    if not records:
        raise ValueError("IPSW fetch did not report a KernelCache path")
    path = Path(records[-1].strip())
    if not path.is_absolute():
        raise ValueError("IPSW fetch did not report an absolute KernelCache path")
    path = path.resolve(strict=True)
    if path.name != "kernelcache.decompressed" or not path.is_relative_to(output):
        raise ValueError("IPSW fetch reported an unexpected KernelCache path")
    return path


def image4_provider_symbols(kernel):
    """Report linked Image4 storage and trap entry definitions without inferring equivalence."""
    definitions = {name for names in kernel.symbols().values() for name in names}
    providers = {}
    for name in ('kernel', 'xnu', 'ppl', 'txm'):
        services = [service for service in ('storage_data', 'monitor_trap')
                    if f'_{name}_image4_{service}' in definitions]
        if services:
            providers[name] = services
    return providers


def require_fileset_input(upstream, path):
    # Use the pinned emitter's readers so preflight accepts the same format.
    sys.path.insert(0, str(upstream / 'kits/XnuPrelink'))
    from fileset_layout import split_references
    from kc_image import Image, LC_DYLD_CHAINED_FIXUPS

    kernel = Image(path.read_bytes())
    split_sites = sum(1 for _ in split_references(kernel))
    if not split_sites or not kernel.command(LC_DYLD_CHAINED_FIXUPS):
        raise ValueError('Expected nonempty split-segment v2 and chained fixups')
    fixup_sites = len(kernel.fixups())
    if not fixup_sites:
        raise ValueError('Expected nonempty native chained fixups')
    return {'split_segment_sites': split_sites, 'chained_fixup_sites': fixup_sites,
            'native_image4_linked_symbols': image4_provider_symbols(kernel)}


def unresolved_targets(report, pairing, original_kernel):
    """Group unresolved sites by donor VA and retain only address and symbol metadata."""
    if report['missing_address_space'] != 'output collection':
        raise ValueError('Unexpected prelink report address space')
    if (pairing.get('inputs') != report['inputs']
            or pairing.get('reference_sha256') != report['reference_sha256']):
        raise ValueError('Prelink pairing and emission report use different inputs')

    slide = int(report['collection_slide'], 16)
    mask = (1 << 64) - 1
    owners = defaultdict(Counter)
    for module, targets in report['missing'].items():
        for address, count in targets.items():
            original_va = (int(address, 16) - slide) & mask
            owners[original_va][module] += count

    starts = set(original_kernel.function_starts())
    conflicts = defaultdict(set)
    for conflict in pairing['conflicts']:
        conflicts[int(conflict['orig'], 16)].add(conflict['kind'])
    summary = Counter()
    targets = []
    for va, sites in sorted(owners.items(), key=lambda item: (-sum(item[1].values()), item[0])):
        key = hex(va)
        section = original_kernel.section(va)
        segment_name = section['segment'] if section else None
        section_name = section['name'] if section else None
        if va in starts:
            kind = 'function-start'
        elif segment_name == '__TEXT_EXEC':
            kind = 'text-other'
        elif section:
            kind = 'non-executable-section'
        else:
            kind = 'outside-section'
        summary[kind] += 1
        targets.append({
            'donor_va': key,
            'kind': kind,
            'segment': segment_name,
            'section': section_name,
            'pairing_record': pairing['functions'].get(key) or pairing['data'].get(key),
            'recorded_conflicts': sorted(conflicts[va]),
            'sites': dict(sorted(sites.items())),
        })
    return {
        'unresolved_unique_targets': len(targets),
        'targets_by_kind': dict(summary),
        'unproven_kernel_page_references': report['statistics'].get('unproven_kernel_page_references', 0),
        # The pinned matcher records at most its first 100 conflicts.
        'matcher_conflict_sample_size': len(pairing['conflicts']),
        'unresolved_target_details': targets,
    }


def verify_donor_metaclass(entry, config, kernel, fixups):
    from kc_image import scan

    call = entry['call']
    start = call - 32
    calls, refs, _ = scan(kernel.read(start, 36), start)
    if (call, config['constructor'], True) not in calls:
        raise ValueError(f"{entry['class']}: reviewed OSMetaClass constructor call differs")
    arguments = {}
    for site, target, kind in refs:
        if kind == 'add':
            register = struct.unpack('<I', kernel.read(site, 4))[0] & 31
            arguments[register] = target
    # Zone-enabled constructors prepare the object in x19 and copy it to x0.
    if entry['argument'] == 0 and 0 not in arguments:
        if struct.unpack('<I', kernel.read(call - 8, 4))[0] == 0xaa1303e0:
            arguments[0] = arguments.get(19)
    cls = entry['class']
    name = arguments.get(1)
    if (arguments.get(entry['argument']) != entry['object'] or name is None
            or kernel.cstring(name) != entry.get('child', cls)):
        raise ValueError(f'{cls}: reviewed OSMetaClass constructor arguments differ')
    slot = entry['address']
    fixup = fixups.get(slot)
    section = kernel.section(slot)
    if (fixup is None or fixup[0] != entry['object'] or section is None
            or section['segment'] != '__DATA_CONST'):
        raise ValueError(f'{cls}: reviewed donor slot does not point to its metaclass')
    return fixup


def bind_native_metaclass_slots(config, donor, donor_kernel, native, pairing, missing):
    from fileset_emit import validate_map

    inputs = validate_map(donor.data, native.data, pairing)
    if inputs['kernelcache_sha256'] != config['kernelcache_sha256']:
        raise ValueError('Reviewed metaclass slots use a different KernelCache')
    donor_fixups, native_fixups = donor.fixups(), native.fixups()
    names = defaultdict(set)
    for address, symbols in native.symbols().items():
        for symbol in symbols:
            names[symbol].add(address)
    accepted, unavailable = [], {}
    for entry in config['slot']:
        address = hex(entry['address'])
        if address not in missing:
            continue
        donor_fixup = verify_donor_metaclass(entry, config, donor_kernel, donor_fixups)
        cls = entry['class']
        prefix = f'__ZN{len(cls)}{cls}'
        symbol = prefix + '9metaClassE'
        slots = names[symbol]
        objects = names[prefix + '10gMetaClassE']
        if len(slots) != 1 or len(objects) != 1:
            unavailable[cls] = 'native slot or metaclass symbol is absent or ambiguous'
            continue
        slot, = slots
        obj, = objects
        native_fixup = native_fixups.get(slot)
        if native_fixup is None or native_fixup[0] != obj:
            unavailable[cls] = 'native slot lacks a fixup to the metaclass'
            continue
        if native_fixup[1:] != donor_fixup[1:]:
            unavailable[cls] = 'native slot uses different pointer authentication metadata'
            continue
        if address in pairing['functions'] or address in pairing['data']:
            raise ValueError(f'Refuse to overwrite an existing binding at {address}')
        pairing['data'][address] = {'native': hex(slot), 'name': symbol, 'how': 'reviewed-metaclass-slot'}
        accepted.append(cls)
    return accepted, unavailable


def common_pointer_slot(kernel, address):
    section = kernel.section(address)
    return (address % 8 == 0 and section is not None
            and section['segment'] == '__DATA'
            and section['name'] in ('__common', '__bss')
            and address + 8 <= section['va'] + section['size'])


def ossymbol_initializer(kernel, store, address, constructor, literal, *, lower_bound=0):
    """Recognize a straight-line x0 literal, direct factory call, and x0 store."""
    from kc_image import scan

    if store % 4:
        return False
    for span in (20, 16):
        start = store + 4 - span
        text = kernel.section(start)
        if (start < lower_bound or text is None or text['segment'] not in ('__TEXT_EXEC', '__TEXT')
                or text['name'] != '__text' or store + 4 > text['va'] + text['size']):
            continue
        code = kernel.read(start, span)
        *setup, _, page, save = struct.unpack('<' + 'I' * (span // 4), code)
        if (page & 0x9f000000 != 0x90000000 or save & 0xffc0001f != 0xf9000000
                or page & 31 == 31 or page & 31 != (save >> 5) & 31):
            continue
        if (span == 20 and setup[0] & 0x9f00001f == 0x90000000
                and setup[1] & 0xffc003ff == 0x91000000):
            literal_site = (start + 4, 'add')
        elif span == 16 and setup[0] & 0x9f00001f == 0x10000000:
            literal_site = (start, 'adr')
        elif (span == 20 and setup[0] & 0x9f00001f == 0x10000000
              and setup[1] == 0xd503201f):
            literal_site = (start, 'adr')
        else:
            continue
        calls, refs, _ = scan(code, start)
        if (calls == [(store - 8, constructor, True)] and len(refs) == 2
                and (refs[0][0], refs[0][2]) == literal_site
                and kernel.cstring(refs[0][1]) == literal and refs[1] == (store, address, 'ldst')):
            return True
    return False


def verify_donor_ossymbol_global(entry, constructor, kernel, fixups):
    address = entry['address']
    if not common_pointer_slot(kernel, address) or address in fixups:
        raise ValueError(f"{entry['symbol']}: invalid donor OSSymbol storage")
    if not ossymbol_initializer(kernel, entry['store'], address, constructor, entry['literal']):
        raise ValueError(f"{entry['symbol']}: donor OSSymbol initializer differs")


def native_ossymbol_initializer(native, entry, slot, names, function_starts):
    # The same symbol name in BSS does not establish that it is initialized.
    initializer = names[entry['native_initializer']]
    factory = names['__ZN8OSSymbol17withCStringNoCopyEPKc']
    if len(initializer) != 1 or len(factory) != 1:
        return False
    start, = initializer
    constructor, = factory
    text = native.section(start)
    if (text is None or text['segment'] not in ('__TEXT_EXEC', '__TEXT')
            or text['name'] != '__text' or start not in function_starts
            or native.section(constructor) != text):
        return False
    end = min((address for address in function_starts if address > start),
              default=text['va'] + text['size'])
    end = min(end, text['va'] + text['size'])
    return sum(ossymbol_initializer(native, store, slot, constructor, entry['literal'], lower_bound=start)
               for store in range(start + 12, end, 4)
               if struct.unpack('<I', native.read(store, 4))[0] & 0xffc0001f == 0xf9000000) == 1


def bind_native_ossymbol_globals(config, donor, donor_kernel, native, pairing, missing):
    from fileset_emit import validate_map

    inputs = validate_map(donor.data, native.data, pairing)
    if inputs['kernelcache_sha256'] != config['kernelcache_sha256']:
        raise ValueError('Reviewed OSSymbol globals use a different KernelCache')
    donor_fixups, native_fixups = donor.fixups(), native.fixups()
    function_starts = set(native.function_starts())
    names = defaultdict(set)
    for address, symbols in native.symbols().items():
        for symbol in symbols:
            names[symbol].add(address)

    accepted, unavailable = [], {}
    for entry in config['global']:
        address = hex(entry['address'])
        if address not in missing:
            continue
        verify_donor_ossymbol_global(entry, config['constructor'], donor_kernel, donor_fixups)
        symbol = entry['symbol']
        locations = names[symbol]
        if len(locations) != 1:
            unavailable[symbol] = 'native symbol is absent or ambiguous'
            continue
        slot, = locations
        if not common_pointer_slot(native, slot) or slot in native_fixups:
            unavailable[symbol] = 'native symbol is not a plain zero-initialized data slot'
            continue
        if address in pairing['functions'] or address in pairing['data']:
            raise ValueError(f'Refuse to overwrite an existing binding at {address}')
        if not native_ossymbol_initializer(native, entry, slot, names, function_starts):
            unavailable[symbol] = 'native literal/factory/store was not uniquely verified'
            continue
        pairing['data'][address] = {'native': hex(slot), 'name': symbol,
                                    'how': 'reviewed-ossymbol-global'}
        accepted.append(symbol)
    return accepted, unavailable


def authenticated_method_slot(image, fixups, table, offset, target, metadata):
    """Check a C++ vtable slot and its authenticated target without rebinding the table."""
    section = image.section(table)
    return (offset >= 16 and offset % 8 == 0 and section is not None
            and (section['segment'], section['name']) in
            (('__DATA_CONST', '__const'), ('__AUTH_CONST', '__const'), ('__DATA', '__const'))
            and table % 8 == 0 and table + offset + 8 <= section['va'] + section['size']
            and image.read(table, 16) == bytes(16)
            and table not in fixups and table + 8 not in fixups
            and fixups.get(table + offset) == (target, *metadata))


def verify_image4_storage_caller(consumer, entry):
    from kc_image import scan

    call = entry['consumer']['call']
    code = consumer.read(call - 20, 88)
    if hashlib.sha256(code).hexdigest() != entry['consumer']['context_sha256']:
        raise ValueError('AppleImage4 storage argument or response checks changed')
    calls, _, _ = scan(code, call - 20)
    targets = [target for site, target, linked in calls if site == call and linked]
    if len(targets) != 1:
        raise ValueError('Missing AppleImage4 storage call')
    stub, = targets
    section = consumer.section(stub)
    _, refs, _ = scan(consumer.read(stub, 16), stub)
    if (not section or section['name'] != '__auth_stubs'
            or (stub + 4, entry['imports'][0]['site'], 'add') not in refs):
        raise ValueError('AppleImage4 storage call does not use the reviewed import')


def verify_image4_dispatch(selector, body, code):
    """Check call sites, not an execution trace or a successful policy decision."""
    from kc_image import scan

    branches, _, _ = scan(code, body)
    dispatch = [pc for pc, target, linked in branches if target == 0xfffffff00b11bfe0 and linked]
    if len(dispatch) != 1:
        raise ValueError(f'Image4_V2 dispatcher changed at {body:#x}')
    words = struct.iter_unpack('<I', code[:dispatch[0] - body])
    if sum((word & ~31) == (0x52800000 | (selector << 5)) for word, in words) != 1:
        raise ValueError(f'Image4_V2 selector changed at {body:#x}')
    if selector >= 0x36:
        count = 2 if selector == 0x36 else 1
        transfers = [pc for pc, target, linked in branches if linked and target == 0xfffffff00b11c810]
        reclaims = [pc for pc, target, linked in branches if linked and target == 0xfffffff00b11c8f4]
        if (len(transfers) != count or len(reclaims) != count
                or not max(transfers) < dispatch[0] < min(reclaims)):
            raise ValueError(f'Image4_V2 buffer handoff changed at {body:#x}')


def image4_v2_contract(donor, kernel):
    """Read the pinned 24A446 Image4 imports. Never turn monitor calls into local bindings."""
    from kc_image import Image, scan

    consumer = Image(donor.data, donor.entries['com.apple.security.Image4'][1])
    fixups = donor.fixups()
    starts = sorted(kernel.function_starts())

    def imported(call):
        branches, _, _ = scan(consumer.read(call, 4), call)
        if len(branches) != 1 or not branches[0][2]:
            raise ValueError(f'Image4 expected a call at {call:#x}')
        stub = branches[0][1]
        _, refs, _ = scan(consumer.read(stub, 16), stub)
        slots = [value for pc, value, kind in refs if pc == stub + 4 and kind == 'add']
        if (len(slots) != 1 or (consumer.section(stub) or {}).get('name') != '__auth_stubs'
                or (consumer.section(slots[0]) or {}).get('name') != '__auth_got'
                or fixups.get(slots[0], ())[1:] != (1, 0, 0, 1)):
            raise ValueError(f'Image4 import authentication differs at {call:#x}')
        return fixups[slots[0]][0]

    def function(entry):
        index = bisect_right(starts, entry)
        if not 0 < index < len(starts) or starts[index - 1] != entry:
            raise ValueError(f'Image4 entry not in function starts at {entry:#x}')
        return kernel.read(entry, starts[index] - entry)

    # The registered interface is distinct from the TXM command entry points.
    register = 0xfffffff00a8697fc
    table = 0xfffffff0083ac7f8
    _, refs, _ = scan(consumer.read(register - 16, 16), register - 16)
    if imported(register) != 0xfffffff00b2a425c or (register - 4, table, 'add') not in refs:
        raise ValueError('Image4_V2 registration changed')
    methods = set(consumer.function_starts())
    callbacks = []
    for i, tag in enumerate((0xd507, 0xeed9, 0x0a98, 0x629a, 0x50c7, 0xaa38)):
        pointer = fixups.get(table + i * 8, ())
        if pointer[1:] != (1, 0, tag, 0) or pointer[0] not in methods:
            raise ValueError(f'Image4_V2 callback {i} changed')
        callbacks.append(hex(pointer[0]))

    services = {}
    for selector, caller in enumerate((0xfffffff00a869a44, 0xfffffff00a869f1c,
                                        0xfffffff00a86a180, 0xfffffff00a86a1b0), 0x34):
        entry = body = imported(caller)
        if selector >= 0x36:
            # Two policy loaders reject empty buffers before tail-calling the transfer helper.
            branches, _, _ = scan(function(entry), entry)
            if len(branches) != 1 or branches[0][2]:
                raise ValueError(f'Image4_V2 loader changed at {entry:#x}')
            body = branches[0][1]
        verify_image4_dispatch(selector, body, function(body))
        services[hex(selector)] = hex(entry)
    return {'registered_callbacks': callbacks, 'monitor_entries': services}


def reset_time_error(native, entry, locations, starts):
    """The unpatched non-Apple setter may compile to a bare return."""
    from kc_image import scan

    epochs = locations.get('_wake_conttime', ())
    index = bisect_right(starts, entry)
    if len(epochs) != 1 or index >= len(starts):
        return 'missing reset epoch or setter extent'
    epoch, = epochs
    section = native.section(epoch) or {}
    if epoch % 8 or section.get('segment') != '__DATA' or section.get('name') != '__data':
        return 'expected an aligned writable reset epoch'
    code = native.read(entry, starts[index] - entry)
    _, refs, _ = scan(code, entry)
    # STR X0, [Xn, #imm] stores the incoming 64-bit timestamp.
    if not any(target == epoch and kind == 'ldst' and
               struct.unpack_from('<I', code, pc - entry)[0] & 0xffc0001f == 0xf9000000
               for pc, target, kind in refs):
        return 'ml_set_reset_time does not store the incoming epoch'
    return None


def sleep_provider_error(native, entry, locations, starts):
    """Reject the stock non-Apple WFI loop and a provider without boot CPU resume."""
    from kc_image import scan

    index = bisect_right(starts, entry)
    if index == len(starts):
        return 'missing ml_arm_sleep extent'
    calls, _, _ = scan(native.read(entry, starts[index] - entry), entry)
    edges = [target for _, target, linked in calls if linked]
    expected = set()
    for name in ('_shennong_platform_sleep', '_arm_init_cpu'):
        candidates = locations.get(name, ())
        if len(candidates) != 1:
            return f'missing or ambiguous sleep dependency {name}'
        target, = candidates
        if target not in starts or target not in edges or target == entry or target in expected:
            return f'unverified ml_arm_sleep edge to {name}'
        expected.add(target)
    if any(target in locations.get('_arm64_prepare_for_sleep', ()) for _, target, _ in calls):
        return 'ml_arm_sleep still reaches the unsupported low-power path'
    return None


def image4_storage_error(native, wrapper, locations, starts):
    """Check the public storage API forwards to the pinned XNU backend."""
    from kc_image import scan

    providers = locations.get('_xnu_image4_storage_data', set())
    if len(providers) != 1 or any(locations.get(f'_{p}_image4_storage_data') for p in ('ppl', 'txm')):
        return 'expected the unique XNU Image4 storage provider'
    provider, = providers
    index = bisect_right(starts, wrapper)
    if provider == wrapper or provider not in starts or index == len(starts):
        return 'missing distinct Image4 storage implementation'
    body = native.read(wrapper, starts[index] - wrapper)
    calls, _, _ = scan(body, wrapper)
    if [target for _, target, _ in calls] != [provider]:
        return 'kernel_image4_storage_data does not dispatch directly to XNU'
    return None


def reviewed_donor_functions(config, donor, donor_kernel, selected=None):
    from kc_image import Image

    if hashlib.sha256(donor.data).hexdigest() != config['kernelcache_sha256']:
        raise ValueError('Reviewed functions use a different KernelCache')

    original_starts = sorted(set(donor_kernel.function_starts()))
    donor_fixups = None
    for entry in config['function']:
        address = entry['address']
        key = hex(address)
        if selected is not None and key not in selected:
            continue
        symbol = entry['symbol']
        section = donor_kernel.section(address)
        index = bisect_right(original_starts, address)
        if (not index or original_starts[index - 1] != address or section is None
                or (section['segment'], section['name']) != ('__TEXT_EXEC', '__text')):
            raise ValueError(f'{symbol}: reviewed donor function start is absent')
        end = section['va'] + section['size']
        if index < len(original_starts):
            end = min(end, original_starts[index])
        if (end - address != entry['size']
                or hashlib.sha256(donor_kernel.read(address, end - address)).hexdigest() != entry['sha256']):
            raise ValueError(f'{symbol}: reviewed donor function bytes differ')
        # All declared consumer slots must still name the reviewed entry.
        for anchor in entry.get('imports', ()):
            if donor_fixups is None:
                donor_fixups = donor.fixups()
            _, consumer_offset = donor.entries[anchor['owner']]
            site = anchor['site']
            consumer_slot = Image(donor.data, consumer_offset).section(site)
            expected = (address, 1, anchor['key'], anchor['diversity'], anchor['address_diversity'])
            if (consumer_slot is None or (consumer_slot['segment'], consumer_slot['name'])
                    != ('__DATA_CONST', '__auth_got')
                    or site % 8 or site + 8 > consumer_slot['va'] + consumer_slot['size']
                    or donor_fixups.get(site) != expected):
                raise ValueError(f"{symbol}: reviewed donor authentication import differs in {anchor['owner']}")
        if symbol == '_kernel_image4_storage_data':
            verify_image4_storage_caller(Image(donor.data, donor.entries['com.apple.security.AppleImage4'][1]), entry)
        method = entry.get('method')
        if method is not None:
            if donor_fixups is None:
                donor_fixups = donor.fixups()
            _, consumer_offset = donor.entries[method['donor_owner']]
            consumer = Image(donor.data, consumer_offset)
            metadata = (1, 0, method['diversity'], 1)
            offset = method['offset']
            if not authenticated_method_slot(consumer, donor_fixups, method['donor_table'],
                                             offset, address, metadata):
                raise ValueError(f'{symbol}: reviewed donor method slot differs')
        yield entry


def reviewed_native_body_error(image, address, limit, review, locations):
    from kc_image import scan

    size = review['size']
    if size <= 0 or size % 4 or address + size > limit:
        return 'reviewed native function body or operands differ: invalid function extent'
    code = image.read(address, size)
    if len(code) != size:
        return 'reviewed native function body or operands differ: invalid function extent'
    calls, refs, shape = scan(code, address)
    if hashlib.sha256(struct.pack(f'<{len(shape)}I', *shape)).hexdigest() != review['shape_sha256']:
        return 'reviewed native function body or operands differ: instruction shape'

    # The shape masks relocations. Resolve each masked operand to the
    # reviewed named code or data target, including any structure offset.
    actual = {site - address: target for site, target, _ in calls
              if not address <= target < address + size}
    actual.update((site - address, target) for site, target, _ in refs)
    expected = {}
    for operand in review['operands']:
        targets = locations.get(operand['symbol'], ())
        if len(targets) != 1:
            return f'reviewed native function body or operands differ: ambiguous or missing {operand["symbol"]}'
        expected[operand['offset']] = next(iter(targets)) + operand.get('addend', 0)
    if actual != expected:
        return 'reviewed native function body or operands differ: resolved targets'
    return None


def bind_reviewed_functions(config, donor, donor_kernel, native, pairing, missing):
    from fileset_emit import validate_map
    from fileset_names import external_definitions

    validate_map(donor.data, native.data, pairing)
    native_fixups = None
    ordered_starts = sorted(set(native.function_starts()))
    native_starts = set(ordered_starts)
    definitions = external_definitions(native)
    locations = defaultdict(set)
    for address, symbols in native.symbols().items():
        for symbol in symbols:
            locations[symbol].add(address)
    accepted, unavailable = [], {}
    # The matcher can select the sleep entry on its own after a layout change.
    # Check these two board-specific implementations even on an automatic match.
    required = {'_ml_arm_sleep': sleep_provider_error, '_ml_set_reset_time': reset_time_error}
    selected = missing | {hex(e['address']) for e in config['function'] if e['symbol'] in required}
    for entry in reviewed_donor_functions(config, donor, donor_kernel, selected):
        key = hex(entry['address'])
        symbol = entry['symbol']
        method = entry.get('method')
        if method is not None:
            offset = method['offset']
            metadata = (1, 0, method['diversity'], 1)
        target = definitions.get(symbol)
        target_section = native.section(target) if target is not None else None
        if (locations[symbol] != {target} or target not in native_starts or target_section is None
                or target_section['segment'] not in ('__TEXT_EXEC', '__TEXT')
                or target_section['name'] != '__text'):
            if symbol in required and key not in missing:
                raise ValueError(f'{symbol}: missing native entry for automatic binding')
            unavailable[symbol] = 'unique native function entry was not found'
            continue
        if method is not None:
            if native_fixups is None:
                native_fixups = native.fixups()
            tables = locations[method['native_table_symbol']]
            if len(tables) != 1 or not authenticated_method_slot(
                    native, native_fixups, next(iter(tables)), offset, target, metadata):
                unavailable[symbol] = 'unique native authenticated method slot was not verified'
                continue
        if symbol == '_kernel_image4_storage_data':
            error = image4_storage_error(native, target, locations, ordered_starts)
            if error:
                unavailable[symbol] = error
                continue
        if symbol in required:
            error = required[symbol](native, target, locations, ordered_starts)
            if key not in missing:
                mapped = pairing['functions'].get(key, {})
                if error or int(mapped.get('native', '0'), 16) != target or mapped.get('addend', 0):
                    raise ValueError(f'{symbol}: {error or "unexpected automatic binding"}')
                accepted.append(symbol)
                continue
            if error:
                unavailable[symbol] = error
                continue
        review = entry.get('native_body')
        if review is not None:
            limit = target_section['va'] + target_section['size']
            index = bisect_right(ordered_starts, target)
            if index < len(ordered_starts):
                limit = min(limit, ordered_starts[index])
            error = reviewed_native_body_error(native, target, limit, review, locations)
            if error is not None:
                unavailable[symbol] = error
                continue
        companion = entry.get('requires_pair')
        if companion is not None:
            # The release path must agree with the allocator already selected
            # by the matcher; a different native zone could corrupt the heap.
            companion_symbol = companion['symbol']
            companion_target = definitions.get(companion_symbol)
            mapped = pairing['functions'].get(hex(companion['address']))
            if (mapped is None or companion_target not in native_starts
                    or locations[companion_symbol] != {companion_target}
                    or int(mapped['native'], 16) != companion_target):
                unavailable[symbol] = 'required native companion binding was not verified'
                continue
        if key in pairing['functions'] or key in pairing['data']:
            raise ValueError(f'Refuse to overwrite an existing binding at {key}')
        pairing['functions'][key] = {'native': hex(target), 'name': symbol, 'addend': 0,
                                     'how': 'reviewed-function-by-donor-digest'}
        accepted.append(symbol)
    return accepted, unavailable


def verify_smr_domain(kernel, fixups, address, initializer, stages, label):
    # ac9718fb osfmk/kern/smr.h:798-857: struct smr is 64-byte aligned,
    # with two initial clock sequences, three zero words and a 24-byte name.
    expected = struct.pack('<5Q24s', 2, 2, 0, 0, 0, label.encode('ascii'))
    section = kernel.section(address)
    if (address % len(expected) or section is None
            or (section['segment'], section['name']) != ('__DATA', '__data')
            or address + len(expected) > section['va'] + section['size']
            or kernel.read(address, len(expected)) != expected
            or any(address <= site < address + len(expected) for site in fixups)):
        return False

    # startup.h:845-870 and smr.h:840-848: the same domain must be the
    # argument to the real initializer at both TUNABLES and ZALLOC.
    found = defaultdict(list)
    for site, pointer in fixups.items():
        if pointer != (address, 0, None, None, None):
            continue
        section = kernel.section(site)
        if section is None or section['name'] != '__init_entry_set':
            continue
        entry = site - 16
        if entry < section['va'] or (entry - section['va']) % 24:
            continue
        callback = fixups.get(site - 8)
        phase, rank = struct.unpack('<II', kernel.read(entry, 8))
        if (callback is not None and callback[:3] == (initializer, 1, 0)
                and rank == 0xffffffff):
            found[phase].append(entry)
    return len(found) == len(stages) and all(len(found[phase]) == 1 for phase in stages)


def bind_reviewed_vfs_smr(config, donor, donor_kernel, native, pairing, missing):
    from fileset_emit import validate_map

    inputs = validate_map(donor.data, native.data, pairing)
    if inputs['kernelcache_sha256'] != config['kernelcache_sha256']:
        raise ValueError('Reviewed VFS SMR domain uses a different KernelCache')

    address = config['address']
    key = hex(address)
    if key not in missing:
        return [], {}
    symbol = '__vfs_smr'  # The object, not the C pointer vfs_smr.
    stages = (1, 7)  # STARTUP_SUB_TUNABLES, STARTUP_SUB_ZALLOC at the pinned source.
    original_init = config['initializer']
    starts = sorted(set(donor_kernel.function_starts()))
    index = bisect_right(starts, original_init)
    section = donor_kernel.section(original_init)
    if (not index or starts[index - 1] != original_init or section is None
            or (section['segment'], section['name']) != ('__TEXT_EXEC', '__text')):
        raise ValueError('Reviewed VFS SMR initializer is not a donor function')
    end = section['va'] + section['size']
    if index < len(starts):
        end = min(end, starts[index])
    if (end - original_init != config['initializer_size']
            or hashlib.sha256(donor_kernel.read(original_init, end - original_init)).hexdigest()
            != config['initializer_sha256']):
        raise ValueError('Reviewed VFS SMR donor initializer bytes differ')
    if not verify_smr_domain(donor_kernel, donor.fixups(), address, original_init, stages, 'VFS'):
        raise ValueError('Reviewed donor VFS SMR state or startup registrations differ')

    locations = defaultdict(set)
    for va, names in native.symbols().items():
        for name in names:
            locations[name].add(va)
    domains, initializers = locations[symbol], locations['___smr_domain_init']
    if len(domains) != 1 or len(initializers) != 1:
        return [], {symbol: 'native SMR object or initializer is absent or ambiguous'}
    target, = domains
    initializer, = initializers
    if (initializer not in set(native.function_starts())
            or not verify_smr_domain(native, native.fixups(), target, initializer, stages, 'VFS')):
        return [], {symbol: 'native SMR object lacks the reviewed state or startup registrations'}
    if key in pairing['functions'] or key in pairing['data']:
        raise ValueError(f'Refuse to overwrite an existing binding at {key}')
    pairing['data'][key] = {'native': hex(target), 'name': symbol,
                            'how': 'reviewed-vfs-smr-startup-domain'}
    return [symbol], {}


def verify_watchdog_import(config, donor, kernel):
    """Verify the release donor's *slot*, not the null callback value it contains."""
    from kc_image import Image, scan

    if hashlib.sha256(donor.data).hexdigest() != config['kernelcache_sha256']:
        raise ValueError('Watchdog review uses a different KernelCache')
    address, slot, pc = (config[name] for name in ('address', 'slot', 'registration'))
    owner = Image(donor.data, donor.entries['com.apple.driver.AppleARMWatchdogTimer'][1])
    section, got = kernel.section(address), owner.section(slot)
    fixups = donor.fixups()
    if (not section or (section['segment'], section['name']) != ('__TEXT', '__const')
            or address % 8 or address + 8 > section['va'] + section['size']
            or kernel.read(address, 8) != bytes(8) or address in fixups
            or not got or (got['segment'], got['name']) != ('__DATA_CONST', '__got')
            or slot % 8 or slot + 8 > got['va'] + got['size']
            or fixups.get(slot) != (address, 0, None, None, None)):
        raise ValueError('Reviewed watchdog import or panic slot differs')
    code = owner.read(pc, 0x70)
    _, refs, _ = scan(code, pc)
    if (hashlib.sha256(code).hexdigest() != config['registration_sha256']
            or (pc + 0x44, slot, 'ldst') not in refs):
        raise ValueError('Watchdog panic registration differs')


def native_panic_hook(native):
    """Only a writable, initialized DEVELOPMENT/DEBUG callback has the reviewed ABI."""
    names = ('_PE_arm_debug_panic_hook', '_PE_arm_panic_hook', '_PE_panic_hook')
    locations = {name: [] for name in names}
    for address, symbols in native.symbols().items():
        for name in symbols:
            if name in locations:
                locations[name].append(address)
    if any(len(values) != 1 for values in locations.values()):
        return None, f'expected unique panic symbols: {locations}'
    slot, initial, dispatch = (locations[name][0] for name in names)
    section = native.section(slot)
    if (not section or (section['segment'], section['name']) != ('__DATA', '__data')
            or slot % 8 or slot + 8 > section['va'] + section['size']):
        return None, 'panic hook is not a writable aligned data slot'
    starts = set(native.function_starts())
    if initial == dispatch or not {initial, dispatch} <= starts:
        return None, 'panic callback or dispatcher lacks a distinct function entry'
    # Clang arm64e __builtin_ptrauth_type_discriminator(void (*)(const char *))
    # equals the PACIA discriminator in the pinned watchdog registration.
    fixup = native.fixups().get(slot)
    if fixup != (initial, 1, 0, 0x2abe, 0):
        return None, f'panic initializer or pointer authentication differs: {fixup}'
    return slot, None


def bind_watchdog_hook(config, donor, kernel, native, pairing, missing):
    from fileset_emit import validate_map

    key = hex(config['address'])
    if key not in missing:
        return [], {}
    validate_map(donor.data, native.data, pairing)
    verify_watchdog_import(config, donor, kernel)
    if key in pairing['data'] or key in pairing['functions']:
        raise ValueError(f'Refuse to overwrite an existing binding at {key}')
    symbol = '_PE_arm_debug_panic_hook'
    slot, error = native_panic_hook(native)
    if error:
        return [], {symbol: error}
    pairing['data'][key] = {'native': hex(slot), 'name': symbol,
                            'how': 'reviewed-watchdog-panic-hook'}
    return [symbol], {}


def verify_darwinboot_candidate(upstream, path, report):
    """Check strict emission and the production parser without qualifying runtime."""
    if (report.get('format') != 'MH_FILESET' or report.get('mapping_complete') is not True
            or report.get('candidate_written') is not True or report.get('allow_missing') is not False
            or report.get('missing') != {} or report.get('stubbed') != {}
            or report.get('stub_symbol') is not None):
        raise ValueError('Expected a strict, complete fileset emission without stubs')
    if not path.is_file() or path.stat().st_size != report.get('candidate_bytes'):
        raise ValueError('Prelinked fileset is missing or has the wrong size')
    sha256 = digest(path)
    if sha256 != report.get('candidate_sha256'):
        raise ValueError('Prelinked fileset SHA-256 disagrees with emitter report')

    revision = verify_darwinboot_parser(upstream, path)
    return {'darwinboot_parser_accepted': True, 'darwinboot_revision': revision,
            'sha256': sha256, 'bytes': report['candidate_bytes'], 'runtime_qualified': False}


def verify_darwinboot_parser(upstream, path):
    darwinboot = upstream / 'drivers/DarwinBoot'
    revision = subprocess.check_output(
        ['git', '-C', upstream, 'rev-parse', 'HEAD:drivers/DarwinBoot'], text=True).strip()
    for name in ('Test/test-kernel-parser.py', 'DarwinBootPkg/Driver/DarwinBoot.c'):
        committed = subprocess.check_output(['git', '-C', darwinboot, 'show', f'{revision}:{name}'])
        if (darwinboot / name).read_bytes() != committed:
            raise ValueError(f'DarwinBoot parser test input differs from pin: {name}')
    try:
        subprocess.run([sys.executable, '-E', darwinboot / 'Test/test-kernel-parser.py', path],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    except subprocess.CalledProcessError as error:
        raise ValueError(f'Pinned DarwinBoot parser exited {error.returncode}: {error.stdout.strip()}') from error
    return revision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("source_output", nargs="?", type=Path, help="Output from build-iphone-kernel.sh")
    parser.add_argument("--kernelcache", type=Path, help="Use an existing decompressed original cache")
    parser.add_argument("--verify-reviewed-donor-only", action="store_true",
                        help="Check every reviewed function against a local KernelCache without a native build")
    args = parser.parse_args()

    if args.verify_reviewed_donor_only:
        if not args.kernelcache or args.source_output is not None:
            parser.error("--verify-reviewed-donor-only requires --kernelcache and takes no source_output")
    elif args.source_output is None:
        parser.error("source_output is required for strict prelink")
    upstream = args.upstream.resolve(strict=True)
    rev = subprocess.check_output(["git", "-C", upstream, "rev-parse", "HEAD"], text=True).strip()
    if rev != (ROOT / "upstream.rev").read_text().strip():
        parser.error("UniXNU revision differs from upstream.rev")
    functions_path = ROOT / 'profiles/os' / PROFILE / 'reviewed-functions.toml'
    functions_config = tomllib.loads(functions_path.read_text())
    hook_config = tomllib.loads(functions_path.with_name('panic-hook.toml').read_text())
    if args.verify_reviewed_donor_only:
        sys.path.insert(0, str(upstream / 'kits/XnuPrelink'))
        from kc_image import Image

        try:
            donor = Image(args.kernelcache.read_bytes())
            _, offset = donor.entries['com.apple.kernel']
            kernel = Image(donor.data, offset)
            verify_watchdog_import(hook_config, donor, kernel)
            entries = list(reviewed_donor_functions(functions_config, donor, kernel))
            v2 = image4_v2_contract(donor, kernel)
        except (KeyError, OSError, ValueError, struct.error) as error:
            parser.error(str(error))
        print(json.dumps({'image4_v2': v2, 'reviewed_watchdog_import': True, 'reviewed_donor_functions': len(entries),
                          'authenticated_imports': sum(len(entry.get('imports', ())) for entry in entries),
                          'authenticated_method_slots': sum('method' in entry for entry in entries)}))
        return 0

    out = args.source_output.resolve(strict=True)
    resolved = json.loads((out / "resolved.json").read_text())
    board = resolved["board"]
    profile = board["os"]
    build = board["ipsw"]["build"]
    if (profile["name"], profile["target"], board["arch"]["name"], build) != (PROFILE, "ios", "arm64e", "24A446"):
        parser.error("Expected the 24A446 iPhone ARM64e build output")
    pin = tomllib.loads((ROOT / "donors/iphone17-1.toml").read_text())[build]["kernelcache_sha256"]
    if board["kernel"]["prelink"]["kernelcache_sha256"] != pin:
        parser.error("The resolved profile and donor catalog disagree")
    work = Path(resolved["output"]).resolve(strict=True)
    if not work.is_relative_to(out):
        parser.error("Build tree is outside source_output")
    tree = work / "tree"
    native = work / "kernel/kernel.macho"
    record = json.loads(native.with_suffix(".json").read_text())
    if record["mode"] != "native-only" or digest(native) != record["candidate_sha256"]:
        parser.error("Use the verified native-only XNU from the same build")
    try:
        print(json.dumps(require_fileset_input(upstream, native), sort_keys=True), flush=True)
    except (ValueError, OSError, struct.error) as error:
        parser.error(f'{error}. Build native input with build-iphone-kernel.sh ISOLATED_UNIXNU OUTPUT_DIR fileset.')
    if args.kernelcache:
        cache = args.kernelcache.resolve(strict=True)
    else:
        stdout = subprocess.check_output([
            upstream / "unixnu", "ipsw", "fetch", "-D", ROOT, "--out", out,
            "--os", PROFILE, "KernelCache",
        ], text=True)
        try:
            cache = fetched_cache_path(stdout, out)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    if digest(cache) != pin:
        parser.error("Original KernelCache differs from the iPhone donor pin")

    env = dict(os.environ, UNIXNU_XNU_TARGET=profile["target"],
               UNIXNU_XNU_DARWIN=profile["darwin"], UNIXNU_XNU_VERSION=profile["xnu_version"],
               UNIXNU_IOS_VERSION=profile["ios_version"])
    reference_build = subprocess.run([
        sys.executable, upstream / "scripts/build-fileset-release-reference.py",
        "--tree", tree, "--lto",
    ], env=env)
    if reference_build.returncode:
        logs = list((tree / "build/xnu/fileset-reference").glob("lto-*/lto-build.log"))
        if logs:
            last_log = max(logs, key=lambda log: log.stat().st_mtime_ns)
            lines = last_log.read_text(errors="replace").splitlines()
            errors = [line for line in lines if re.search(r"error:|undefined symbol|Undefined symbols|^make.*Error", line)]
            print("\n".join(errors[:12] or lines[-12:]), file=sys.stderr)
        return reference_build.returncode

    reference = tree / "build/xnu/fileset-reference/mach.release.bcm2837.unstripped.noctf"
    reference_record = json.loads(reference.with_suffix(".json").read_text())
    if digest(reference) != reference_record["sha256"]:
        parser.error("RELEASE reference does not match its build report")

    output_dir = out / "strict-prelink"
    output_dir.mkdir()
    output = output_dir / "kernel.macho"
    roots = [arg for root in load_prelink_roots(ROOT / "profiles/os" / PROFILE / "profile.toml")
             for arg in ("--root", root)]
    command = [
        sys.executable, upstream / "kits/XnuPrelink/emit_prelink.py",
        "--kernel", native, "--prelinked", cache, "--fileset-reference", reference,
        "--slide=0", *roots,
    ]
    result = subprocess.run([*command, "--output", output])
    emitted = output
    report_path = output.with_suffix(".json")
    if report_path.is_file():
        report = json.loads(report_path.read_text())
        print(json.dumps({
            "build": build,
            "inputs": report["inputs"],
            "reference_sha256": report["reference_sha256"],
            "roots": list(load_prelink_roots(ROOT / "profiles/os" / PROFILE / "profile.toml")),
            "closure_size": len(report["closure"]),
            "unresolved_sites": {name: sum(sites.values()) for name, sites in report["missing"].items()},
            "mapping_complete": report["mapping_complete"],
            "candidate_written": report["candidate_written"],
            "runtime_qualified": report["runtime_qualified"],
        }, sort_keys=True))
        if report['missing']:
            from kc_image import Image

            pairing = json.loads(output.with_suffix('.map.json').read_text())
            original = Image(cache.read_bytes())
            _, offset = original.entries[report['inputs']['entry']]
            donor_kernel = Image(original.data, offset)
            detail = unresolved_targets(report, pairing, donor_kernel)
            print(json.dumps(detail, sort_keys=True), flush=True)
            config_path = ROOT / 'profiles/os' / PROFILE / 'metaclass-slots.toml'
            config = tomllib.loads(config_path.read_text())
            missing = {target['donor_va'] for target in detail['unresolved_target_details']}
            native_image = Image(native.read_bytes())
            globals_config = tomllib.loads(config_path.with_name('ossymbol-globals.toml').read_text())
            smr_config = tomllib.loads(config_path.with_name('vfs-smr.toml').read_text())
            try:
                accepted, unavailable = bind_native_metaclass_slots(
                    config, original, donor_kernel, native_image, pairing, missing)
                accepted_globals, unavailable_globals = bind_native_ossymbol_globals(
                    globals_config, original, donor_kernel, native_image, pairing, missing)
                accepted_functions, unavailable_functions = bind_reviewed_functions(
                    functions_config, original, donor_kernel, native_image, pairing, missing)
                accepted_hook, unavailable_hook = bind_watchdog_hook(
                    hook_config, original, donor_kernel, native_image, pairing, missing)
                accepted_smr, unavailable_smr = bind_reviewed_vfs_smr(
                    smr_config, original, donor_kernel, native_image, pairing, missing)
            except (ValueError, struct.error) as error:
                parser.error(str(error))
            print(json.dumps({'verified_metaclass_slots': accepted, 'unavailable_metaclass_slots': unavailable}),
                  flush=True)
            print(json.dumps({'verified_ossymbol_globals': accepted_globals,
                              'unavailable_ossymbol_globals': unavailable_globals}), flush=True)
            print(json.dumps({'verified_function_bindings': accepted_functions,
                              'unavailable_function_bindings': unavailable_functions}), flush=True)
            print(json.dumps({'verified_vfs_smr': accepted_smr, 'unavailable_vfs_smr': unavailable_smr}),
                  flush=True)
            print(json.dumps({'verified_watchdog_hook': accepted_hook,
                              'unavailable_watchdog_hook': unavailable_hook}), flush=True)
            if accepted or accepted_globals or accepted_functions or accepted_smr or accepted_hook:
                reviewed_map = output_dir / 'kernel.reviewed.map.json'
                reviewed_output = output_dir / 'kernel.reviewed.macho'
                reviewed_map.write_text(json.dumps(pairing, indent=2) + '\n')
                result = subprocess.run([*command, '--fileset-map', reviewed_map, '--output', reviewed_output])
                emitted = reviewed_output
                reviewed_report_path = reviewed_output.with_suffix('.json')
                if reviewed_report_path.is_file():
                    reviewed = json.loads(reviewed_report_path.read_text())
                    print(json.dumps({
                        'reviewed_unresolved_sites': sum(sum(sites.values()) for sites in reviewed['missing'].values()),
                        'candidate_written': reviewed['candidate_written'],
                        'runtime_qualified': reviewed['runtime_qualified'],
                    }), flush=True)
                    if reviewed['missing']:
                        print(json.dumps({'reviewed_remaining_targets': unresolved_targets(
                            reviewed, pairing, donor_kernel)}, sort_keys=True), flush=True)
    if result.returncode:
        return result.returncode
    try:
        emitted_report = json.loads(emitted.with_suffix('.json').read_text())
        print(json.dumps(verify_darwinboot_candidate(upstream, emitted, emitted_report),
                         sort_keys=True), flush=True)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(f'DarwinBoot host parser verification failed: {error}')
    return 0


if __name__ == "__main__":
    sys.exit(main())
