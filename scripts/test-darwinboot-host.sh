#!/usr/bin/env bash
# Linux x86_64 UBSan experiment. Never edit upstream or its submodule checkout.
set -euo pipefail
if [[ $# != 2 || $(uname -sm) != 'Linux x86_64' ]]; then
    echo "usage (Linux x86_64): $0 UNIXNU_SOURCE OUTPUT_DIR" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
upstream=$(cd -- "$1" && pwd -P)
if [[ $(git -C "$upstream" rev-parse HEAD) != $(<"$root/upstream.rev") ]]; then
    echo 'UniXNU revision mismatch' >&2; exit 1
fi
db="$upstream/drivers/DarwinBoot"
expected=$(git -C "$upstream" rev-parse HEAD:drivers/DarwinBoot)
[[ $(git -C "$db" rev-parse HEAD) == "$expected" ]] || { echo 'DarwinBoot revision mismatch' >&2; exit 1; }
runtime=$(clang -print-file-name=libclang_rt.ubsan_standalone-x86_64.so)
[[ -f $runtime ]] || { echo 'Missing Clang UBSan shared runtime' >&2; exit 1; }
mkdir -p -- "$2"
out=$(cd -- "$2" && pwd -P)
sandbox=$(mktemp -d "$out/darwinboot-host.XXXXXXXX")
printf 'DarwinBoot %s; experiment directory: %s\n' "$expected" "$sandbox"
git -C "$db" archive "$expected" | tar -x -C "$sandbox"
python3 - "$sandbox" <<'PY'
from pathlib import Path
import sys

root = Path(sys.argv[1])
for filename, reads, writes in (
    ('test-loader-inputs.py', (16, 64), (32, 64)),
    ('test-memory-outside.py', (64,), (64,)),
    ('test-memory-window.py', (64,), (64,)),
):
    path = root / 'Test' / filename
    text = path.read_text()
    replacements = [(f'ReadUnaligned{bits}(const UINT{bits} *p)', f'ReadUnaligned{bits}(const void *p)')
                    for bits in reads]
    replacements.extend(
        (f'static void WriteUnaligned{bits}(UINT{bits} *p, UINT{bits} v) {{ memcpy(p, &v, {bits//8}); }}',
         f'static UINT{bits} WriteUnaligned{bits}(void *p, UINT{bits} v) {{ memcpy(p, &v, {bits//8}); return v; }}')
        for bits in writes)
    for before, after in replacements:
        if text.count(before) != 1:
            sys.exit(f'{filename}: test shim no longer matches pinned source: {before}')
        text = text.replace(before, after, 1)
    path.write_text(text)
PY
for file in "$sandbox"/Test/test-*.py; do
    printf '\n+ python3 %s\n' "${file##*/}"
    LD_PRELOAD="$runtime" python3 "$file"
done
