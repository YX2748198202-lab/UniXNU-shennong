#!/usr/bin/env bash
# Build the public arm64e XNU baseline in an isolated macOS checkout.
set -euo pipefail

if [[ $(uname -s) != Darwin || $# -lt 2 || $# -gt 3 ]]; then
  printf 'usage on macOS: bash %s ISOLATED_UNIXNU OUTPUT_DIR [standalone|fileset]\n' "$0" >&2
  exit 2
fi
case ${3:-standalone} in
  standalone) chained_fixups=0 ;;
  fileset) chained_fixups=1 ;;
  *) echo 'Select standalone or fileset.' >&2; exit 2 ;;
esac

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
upstream=$(cd -- "$1" && pwd -P)
out=$2
if [[ -e $out || $out != /* ]]; then
  echo 'Use a new absolute output directory.' >&2
  exit 2
fi

pin=$(<"$repo/upstream.rev")
test "$(git -C "$upstream" rev-parse HEAD)" = "$pin"
"$upstream/unixnu" --help >/dev/null

profile=ios-27.0.1-24A446-iphone16pro
mkdir -- "$out"
cp -R "$repo/profiles/os/$profile" "$upstream/profiles/os/$profile"
common=(-D "$repo" --out "$out" --os "$profile")
"$upstream/unixnu" defconfig shennong_defconfig "${common[@]}"
"$upstream/unixnu" status "${common[@]}" --json >"$out/initial.json"

armcpu="$upstream/drivers/ArmCpu"
armcpu_pin=5f3702697ed80fd2e98594de1af7e32b4b77b08b
test "$(git -C "$armcpu" rev-parse HEAD)" = "$armcpu_pin"
python3 - "$out/initial.json" <<'PY'
import json
from pathlib import Path
import sys

resolved = json.loads(Path(sys.argv[1]).read_text())
if resolved["board"]["arch"]["name"] != "arm64e":
    sys.exit("Expected an arm64e configuration")
# The source-only run needs the bootstrap compiled into prng_random.o.
config = Path(resolved["config_path"])
lines = config.read_text().splitlines()
setting = 'CONFIG_XNU_CRYPTO_BOOTSTRAP'
selected = [i for i, line in enumerate(lines) if line.startswith(setting + "=")]
if not selected:
    sys.exit(f"{setting} is missing")
lines[selected[-1]] = setting + '="source"'
config.write_text("\n".join(lines) + "\n")
if [Path(x).name for x in resolved["patch_order"] if b"shennong_platform_sleep" in Path(x).read_bytes()] != ["shennong-sleep.patch"]:
    sys.exit("Expected exactly one board sleep integration in the iPhone patch series")
for patch in resolved["patch_order"]:
    if b"arm64_platform_sleep_hook" in Path(patch).read_bytes():
        sys.exit(f"Review the optional ArmCpu sleep hook in {patch}")
PY
mkdir "$out/ArmCpu"
git -C "$armcpu" archive "$armcpu_pin" | tar -x -C "$out/ArmCpu"
git -C "$out/ArmCpu" apply "$repo/patches/armcpu/shennong-timed-sleep.patch"

# Use the final config and the very same patched module for status and build.
common+=(--local-module "driver:ArmCpu=$out/ArmCpu")
"$upstream/unixnu" status "${common[@]}" --json >"$out/resolved.json"
python3 - "$out/resolved.json" "$repo/profiles/os/$profile/profile.toml" <<'PY'
import json
from pathlib import Path
import sys
import tomllib

path, profile = map(Path, sys.argv[1:])
resolved = json.loads(path.read_text())
expected = tomllib.loads(profile.read_text())
board = resolved["board"]
if (board["os"]["name"] != expected["os"]["name"] or board["arch"]["name"] != "arm64e"
        or board["kernel"]["prelink"] != expected["kernel"]["prelink"]):
    sys.exit("Unexpected iPhone profile or prelink inputs")
modules = {(m["kind"], m["name"]): m for m in resolved["modules"]}
cpu = modules["driver", "ArmCpu"]
if not cpu["local"] or Path(cpu["path"]).resolve() != (path.parent / "ArmCpu").resolve():
    sys.exit("ArmCpu does not resolve to the patched source")
if modules["refer", "xnu"]["pin"] != expected["os"]["xnu_revision"]:
    sys.exit("Resolved XNU source differs from iPhone Profile")
if 'CONFIG_XNU_CRYPTO_BOOTSTRAP="source"' not in Path(resolved["config_path"]).read_text().splitlines():
    sys.exit("Missing source crypto bootstrap")
print("Resolved iPhone XNU", modules["refer", "xnu"]["pin"], "with local ArmCpu and roots",
      board["kernel"]["prelink"]["roots"])
PY
XNU_KERNEL_CHAINED_FIXUPS="$chained_fixups" "$upstream/unixnu" build kernel "${common[@]}" \
  --skip-prelink -j "$(sysctl -n hw.logicalcpu)"
python3 - "$out/resolved.json" "$chained_fixups" <<'PY'
import hashlib
import json
from pathlib import Path
from struct import unpack_from
import sys

resolved = json.loads(Path(sys.argv[1]).read_text())
kernel = Path(resolved["output"]) / "kernel/kernel.macho"
data = kernel.read_bytes()
magic, cpu, subtype, filetype = unpack_from("<4I", data)
if (magic, cpu, subtype & 0xff, filetype) != (0xfeedfacf, 0x100000c, 2, 2):
    sys.exit("Expected an ARM64e Mach-O executable")
native = Path(json.loads(kernel.with_suffix(".json").read_text())["native"])
if native.suffix != ".noctf":
    sys.exit("Expected the pinned XNU build output")
sealed = native.with_suffix("")
report = json.loads(sealed.with_suffix(sealed.suffix + ".crypto-hmac.json").read_text())
with sealed.open("rb") as image:
    sealed_sha256 = hashlib.file_digest(image, "sha256").hexdigest()
if sealed_sha256 != report["kernel_sha256"]:
    sys.exit("CoreCrypto POST seal record and XNU image disagree")
print(json.dumps({"arch": "arm64e", "sha256": hashlib.sha256(data).hexdigest(),
                  "bytes": len(data), "prelink_skipped": True, "sealed_xnu_sha256": sealed_sha256,
                  "link_mode": "fileset" if sys.argv[2] == "1" else "standalone"}))
PY
