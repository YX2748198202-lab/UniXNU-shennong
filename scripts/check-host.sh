#!/usr/bin/env bash
# Check the host configuration without fetching target assets or accessing a phone.
set -euo pipefail
if (( $# < 2 || $# > 3 )); then
    echo "usage: $0 UNIXNU_SOURCE OUTPUT_DIR [BASE_COMMIT]" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
export UNIXNU_SOURCE
UNIXNU_SOURCE=$(cd -- "$1" && pwd -P)
revision=$(<"$root/upstream.rev")
[[ $(git -C "$UNIXNU_SOURCE" rev-parse HEAD) == "$revision" ]] || {
    echo "Expected UniXNU $revision" >&2; exit 1;
}
submodules=$(git -C "$UNIXNU_SOURCE" submodule status --recursive)
if [[ -z $submodules ]] || grep -q '^[^ ]' <<< "$submodules"; then
    echo 'Missing or mismatched UniXNU submodules' >&2
    exit 1
fi
if [[ -n $(git -C "$UNIXNU_SOURCE" status --porcelain=v1 --untracked-files=no --ignore-submodules=untracked) ]]; then
    echo 'Pinned upstream has tracked changes' >&2
    exit 1
fi
mkdir -p -- "$2"
out=$(cd -- "$2" && pwd -P)
export PYTHONDONTWRITEBYTECODE=1
record=(check --device "$root")
if [[ -n ${3:-} ]]; then record+=(--base "$3"); fi
python3 "$UNIXNU_SOURCE/scripts/porting-record.py" "${record[@]}"
python3 "$root/scripts/porting_progress.py" "${record[@]:3}"
"$UNIXNU_SOURCE/unixnu" defconfig shennong_defconfig -D "$root" --out "$out"
"$UNIXNU_SOURCE/unixnu" status --json -D "$root" --out "$out" > "$out/shennong-status.json"
python3 - "$root" "$out/shennong-status.json" <<'PY'
import json
from pathlib import Path
import sys
import tomllib

root, status_path = map(Path, sys.argv[1:])
with status_path.open('rb') as stream:
    resolved = json.load(stream)
with (root / 'board.toml').open('rb') as stream:
    board = tomllib.load(stream)
with (root / 'unixnu.lock').open('rb') as stream:
    locked = tomllib.load(stream)['source']
if not (resolved['schema_version'] == 2 and resolved['name'] == 'shennong' and resolved['configured']
        and Path(resolved['profiles']['soc']).resolve() == root / 'soc/sm8650'
        and resolved['board']['board']['os_profile'] == board['board']['os_profile']
        and set(board['components']['include']) <= {entry['id'] for entry in resolved['components']}):
    sys.exit('Unexpected shennong profile, configuration, or component resolution')
for module in resolved['modules']:
    if module['origin'] == 'git':
        expected = locked.get(module['name'], {}).get('commit')
        if not expected or expected != module['pin']:
            sys.exit(f"Missing or mismatched source pin: {module['name']}")
print('Resolved shennong configuration and checked source pins')
PY
python3 -m unittest discover -s "$root/tests" -v
