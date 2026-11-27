#!/usr/bin/env bash
# Build only the standalone UEFI diagnostic, never an Android boot image.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
if [[ $# != 2 ]]; then echo "usage: $0 MU_BASECORE OUTPUT_DIR" >&2; exit 2; fi
edk=$(realpath -e -- "$1")
revision=$(python3 -c 'import sys,tomllib; print(tomllib.load(open(sys.argv[1], "rb"))["source"]["edk2"]["commit"])' "$root/unixnu.lock")
[[ $(git -C "$edk" rev-parse HEAD) == "$revision" ]] || { echo 'Mu Basecore revision mismatch' >&2; exit 1; }
modules=(MdePkg/Library/BaseFdtLib/libfdt MdePkg/Library/MipiSysTLib/mipisyst BaseTools/Source/C/BrotliCompress/brotli)
status=$(git -C "$edk" submodule status -- "${modules[@]}")
[[ $(wc -l <<< "$status") == ${#modules[@]} ]] && ! grep -q '^[^ ]' <<< "$status" || {
    echo 'Mu Basecore submodules missing or not at their gitlinks' >&2; exit 1;
}
[[ -z $(git -C "$edk" status --porcelain --untracked-files=no) ]] || { echo 'Mu Basecore tracked sources modified' >&2; exit 1; }
mkdir -p -- "$2"
export WORKSPACE; WORKSPACE=$(realpath -e -- "$2")
export PACKAGES_PATH="$root/package:$edk" EDK_TOOLS_PATH="$edk/BaseTools" CONF_PATH="$WORKSPACE/Build/Conf"
export PYTHON_COMMAND=python3 CLANG_BIN="${CLANG_BIN:-$(dirname -- "$(command -v clang)")}/"
export PATH="$EDK_TOOLS_PATH/BinWrappers/PosixLike:$EDK_TOOLS_PATH/Source/C/bin:$PATH"
jobs=${JOBS:-4}
if [[ ! -x $EDK_TOOLS_PATH/Source/C/bin/GenFw ]]; then
    make -C "$EDK_TOOLS_PATH/Source/C" -j"$jobs"
fi
mkdir -p -- "$CONF_PATH"
for config in target tools_def build_rule; do
    cp -- "$EDK_TOOLS_PATH/Conf/$config.template" "$CONF_PATH/$config.txt"
done
app="$WORKSPACE/Build/ShennongProbe/DEBUG_CLANGPDB/AARCH64/ShennongProbe.efi"
cd -- "$WORKSPACE"
build -p ShennongProbe/ShennongProbe.dsc -a AARCH64 -b DEBUG -t CLANGPDB -n "$jobs"
inspection=$(llvm-readobj --file-headers --coff-imports --coff-basereloc "$app")
grep -q 'IMAGE_FILE_MACHINE_ARM64' <<< "$inspection"
grep -q 'IMAGE_SUBSYSTEM_EFI_APPLICATION' <<< "$inspection"
if grep -q '^Import {' <<< "$inspection"; then echo 'unexpected PE imports' >&2; exit 1; fi
printf '%s\n' "$inspection" > "$WORKSPACE/handoff-pe.txt"
sha256sum -- "$app"
