"""Keep the GitHub views of the upstream porting record in sync."""
import argparse
import hashlib
from html import escape
import json
from pathlib import Path
import re
import subprocess
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[1]
START = '<!-- porting:begin -->'
END = '<!-- porting:end -->'
IPHONE = 'ios27-iphone-userland'
PROFILE = ROOT / 'profiles/os/ios-27.0.1-24A446-iphone16pro/profile.toml'
LEVELS = {'planned': 0, 'not-applicable': 0, 'implemented': 1,
          'host-verified': 2, 'device-verified': 3}


def prelink_result(initial, reviewed, donor):
    """Describe the paired reports, never promote a computed candidate digest to an image."""
    for key in ('inputs', 'reference_sha256', 'closure', 'matcher_version', 'matcher_signature',
                'collection_base', 'collection_slide', 'native_link_address'):
        if not initial.get(key) or initial[key] != reviewed.get(key):
            raise ValueError(f'unpaired prelink reports: {key}')
    native = reviewed['inputs']['native_sha256']
    if (reviewed['inputs']['kernelcache_sha256'] != donor
            or not re.fullmatch(r'[0-9a-f]{64}', native)
            or not re.fullmatch(r'[0-9a-f]{64}', reviewed['reference_sha256'])
            or not isinstance(reviewed['closure'], list) or not reviewed['closure']
            or len(set(reviewed['closure'])) != len(reviewed['closure'])):
        raise ValueError('wrong donor or native digest')
    counts = []
    for report in (initial, reviewed):
        if report['format'] != 'MH_FILESET' or report['stubbed'] or report.get('allow_missing'):
            raise ValueError('not a strict Fileset report')
        missing = report['missing']
        if not isinstance(missing, dict) or any(
                not isinstance(bundle, str) or not isinstance(addresses, dict)
                or any(not re.fullmatch(r'0x[0-9a-fA-F]+', address)
                       or type(count) is not int or count < 1 for address, count in addresses.items())
                for bundle, addresses in missing.items()):
            raise ValueError('invalid missing-site report')
        sites = [n for addresses in missing.values() for n in addresses.values()]
        if any(type(n) is not int or n < 1 for n in sites):
            raise ValueError('invalid missing site count')
        if sites and any(report[k] is not False for k in ('candidate_written', 'loadable', 'runtime_qualified')):
            raise ValueError('unresolved sites with a claimed candidate')
        counts.append(sum(sites))
    return (f"24A446 production: closure={len(reviewed['closure'])} sites={counts[0]}->{counts[1]} "
            f"remaining={','.join(sorted(reviewed['missing'])) or 'none'} native_sha256={native} "
            f"candidate_written={json.dumps(reviewed['candidate_written'])} "
            f"runtime_qualified={json.dumps(reviewed['runtime_qualified'])}")


def artifact_result(path):
    donor = tomllib.loads(PROFILE.read_text())['kernel']['prelink']['kernelcache_sha256']
    with zipfile.ZipFile(path) as archive:
        for name in ('kernel.json', 'kernel.reviewed.json'):
            if archive.namelist().count(name) != 1 or archive.getinfo(name).file_size > 8 * 1024 * 1024:
                raise ValueError(f'missing, ambiguous or oversized report: {name}')
        raw = archive.read('kernel.reviewed.json')
        result = prelink_result(json.loads(archive.read('kernel.json')), json.loads(raw), donor)
        return f'{result} reviewed_sha256={hashlib.sha256(raw).hexdigest()}'


def check_evidence(record, base):
    previous = {a['id']: a for a in base.get('area', [])}
    ids = {a['id'] for a in record['area']}
    missing = (set(previous) | {IPHONE, 'cellular'}) - ids
    if missing:
        raise ValueError(f'missing areas: {sorted(missing)}')
    for area in record['area']:
        name, status = area['id'], area['status']
        old = previous.get(name, {})
        if base and LEVELS[status] < LEVELS[old.get('status', 'planned')]:
            raise ValueError(f'{name}: status cannot be downgraded')
        evidence = area.get('evidence', [])
        previous_ids = {(e['kind'], e.get('revision'), e['reference'], e.get('command'))
                        for e in old.get('evidence', [])}
        fresh = [e for e in evidence if (e['kind'], e.get('revision'), e['reference'], e.get('command'))
                 not in previous_ids]
        for item in evidence:
            if item['kind'] != 'device':
                continue
            result = item['result']
            if name == IPHONE and ('24A446 production' not in result or '21H461' in result):
                raise ValueError(f'{name}: device evidence must identify 24A446 production')
            if (base and item not in old.get('evidence', [])) or name == IPHONE:
                for pattern in (r'\bshennong\b', r'\bfirmware=\S+', r'\bimage_sha256=[a-f0-9]{64}\b',
                                r'\bverdict=(pass|fail|unknown)\b'):
                    if not re.search(pattern, result):
                        raise ValueError(f'{name}: missing device identity or outcome: {pattern}')
                if len(re.findall(r'\bverdict=', result)) != 1 or not re.search(r'\b(21H461|24A446|UEFI|SEC)\b', result):
                    raise ValueError(f'{name}: ambiguous verdict or missing route')
        if not base or LEVELS[status] <= LEVELS[old.get('status', 'planned')]:
            continue
        kind = {'implemented': 'source', 'host-verified': 'host', 'device-verified': 'device'}[status]
        if not any(e['kind'] == kind and (kind == 'source' or
                   re.findall(r'\bverdict=(\w+)', e['result']) == ['pass'])
                   for e in fresh):
            raise ValueError(f'{name}: promotion requires new {kind} evidence for the accepted scope')


def cell(value):
    return escape(' '.join(value.split()), quote=False).replace('|', '&#124;')


def views(record, raw):
    summary = cell(record['device']['summary'])
    lines = [n for n, line in enumerate(raw.splitlines(), 1) if line.strip() == '[[area]]']
    table = [summary, '', '## 子系统进度', '',
             '点领域查看配置、步骤、修复和原始证据。Host / Device 为历史记录条数，包含失败和对照，不能当作通过次数。', '',
             '| 领域 | 记录等级 | Host / Device | 当前范围 | 下一步 |', '| --- | --- | --- | --- | --- |']
    for area, number in zip(record['area'], lines, strict=True):
        kinds = [e['kind'] for e in area.get('evidence', [])]
        table.append(f"| [{area['id']}](../porting.toml#L{number}) | `{area['status']}` "
                     f"| {kinds.count('host')} / {kinds.count('device')} "
                     f"| {cell(area['limits'][0])} | {cell(area['next_action'][0])} |")
    return {'README.md': summary, 'docs/PROGRESS.md': '\n'.join(table)}


def replace_view(text, view):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError('expected one ordered porting marker pair')
    return text.partition(START)[0] + START + '\n\n' + view + '\n\n' + END + text.partition(END)[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--artifact', type=Path, help='summarize a production diagnostics ZIP without extracting it')
    parser.add_argument('--run', type=int, help='verify the ZIP against this recorded Actions run')
    parser.add_argument('--base', help='compare evidence with the delivery base')
    args = parser.parse_args()
    raw = (ROOT / 'porting.toml').read_text(encoding='utf-8')
    record = tomllib.loads(raw)
    if args.artifact:
        result = artifact_result(args.artifact)
        print(result)
        if args.run is not None:
            url = f'https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/{args.run}'
            if not any(e['kind'] == 'host' and e['reference'] == url and result in e['result']
                       for a in record['area'] if a['id'] == IPHONE for e in a['evidence']):
                parser.error('artifact does not match recorded run')
        return
    if args.run is not None:
        parser.error('--run requires --artifact')
    base = {}
    if args.base:
        base = tomllib.loads(subprocess.check_output(
            ['git', 'show', f'{args.base}:porting.toml'], cwd=ROOT, encoding='utf-8'))
    check_evidence(record, base)
    stale = []
    for filename, view in views(record, raw).items():
        path = ROOT / filename
        text = path.read_text(encoding='utf-8')
        updated = replace_view(text, view)
        if updated != text:
            if args.write:
                path.write_text(updated, encoding='utf-8')
            else:
                stale.append(filename)
    if stale:
        parser.error(f'{stale} out of sync; run python3 scripts/porting_progress.py --write')
    print(f"Porting views and evidence checked: {len(record['area'])} areas")


if __name__ == '__main__':
    main()
