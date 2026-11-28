#!/usr/bin/env python3
"""Check strict fileset prelink against the pinned original iPhone KernelCache."""

import argparse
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
ROOTS = (
    "com.apple.filesystems.apfs",
    "com.apple.driver.AppleMobileFileIntegrity",
    "com.apple.security.AppleImage4",
    "com.apple.kext.CoreTrust",
)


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
    return {'split_segment_sites': split_sites, 'chained_fixup_sites': fixup_sites}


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("source_output", type=Path, help="Output from build-iphone-kernel.sh")
    parser.add_argument("--kernelcache", type=Path, help="Use an existing decompressed original cache")
    args = parser.parse_args()

    upstream, out = (path.resolve(strict=True) for path in (args.upstream, args.source_output))
    rev = subprocess.check_output(["git", "-C", upstream, "rev-parse", "HEAD"], text=True).strip()
    if rev != (ROOT / "upstream.rev").read_text().strip():
        parser.error("UniXNU revision differs from upstream.rev")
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
    roots = [arg for root in ROOTS for arg in ("--root", root)]
    result = subprocess.run([
        sys.executable, upstream / "kits/XnuPrelink/emit_prelink.py",
        "--kernel", native, "--prelinked", cache, "--fileset-reference", reference,
        "--slide=0", "--output", output, *roots,
    ])
    report_path = output.with_suffix(".json")
    if report_path.is_file():
        report = json.loads(report_path.read_text())
        print(json.dumps({
            "build": build,
            "inputs": report["inputs"],
            "reference_sha256": report["reference_sha256"],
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
            detail = unresolved_targets(report, pairing, Image(original.data, offset))
            print(json.dumps(detail, sort_keys=True), flush=True)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
