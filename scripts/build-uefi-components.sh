#!/usr/bin/env bash
# Build the pinned menu and loader components in isolation for host inspection.
set -euo pipefail

if (( $# != 3 )); then
    echo "usage: $0 UNIXNU_SOURCE MU_BASECORE NEW_OUTPUT_DIR" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
unixnu=$(realpath -e -- "$1")
basecore=$(realpath -e -- "$2")
output=$(realpath -m -- "$3")
case "$output/" in
    "$root/"*|"$unixnu/"*|"$basecore/"*)
        echo 'Output must be outside the source checkouts' >&2
        exit 2 ;;
esac
require_pin() {
    local repo=$1 pin=$2
    if [[ $(git -C "$repo" rev-parse HEAD) != "$pin" ]]; then
        echo "Expected $repo at $pin" >&2
        exit 1
    fi
}
export PYTHON_COMMAND=python3
for tool in clang lld-link llvm-readobj make; do command -v "$tool" >/dev/null; done
require_pin "$unixnu" "$(<"$root/upstream.rev")"
require_pin "$basecore" "$(python3 -c 'import sys,tomllib; print(tomllib.load(open(sys.argv[1],"rb"))["source"]["edk2"]["commit"])' "$root/unixnu.lock")"
loader="$unixnu/drivers/DarwinBoot"
require_pin "$loader" "$(git -C "$unixnu" rev-parse HEAD:drivers/DarwinBoot)"
modules=(MdePkg/Library/BaseFdtLib/libfdt MdePkg/Library/MipiSysTLib/mipisyst BaseTools/Source/C/BrotliCompress/brotli)
for module in "${modules[@]}"; do
    require_pin "$basecore/$module" "$(git -C "$basecore" rev-parse "HEAD:$module")"
done

umask 077
mkdir -- "$output"
archive() {
    local repo=$1 dest=$2
    shift 2
    mkdir -p -- "$dest"
    git -C "$repo" archive HEAD "$@" | tar -xf - -C "$dest"
}
export WORKSPACE="$output/workspace"
edk="$output/Mu_Basecore"
archive "$basecore" "$edk"
for module in "${modules[@]}"; do
    archive "$basecore/$module" "$edk/$module"
done
archive "$unixnu" "$WORKSPACE" package/UniXNUPkg
archive "$loader" "$WORKSPACE/loader"

# DarwinBoot's release DSC keeps debug assertions in linked libraries. Map
# the copied source paths so __FILE__ strings are stable across output dirs.
printf '\n[BuildOptions]\n  *_CLANGPDB_AARCH64_CC_FLAGS = -ffile-prefix-map=%s=/src\n' \
    "$output" >> "$WORKSPACE/loader/DarwinBootPkg/DarwinBoot.dsc"

export EDK_TOOLS_PATH="$edk/BaseTools" CONF_PATH="$output/Conf"
export PACKAGES_PATH="$WORKSPACE/package:$WORKSPACE/loader:$edk"
export CLANG_BIN="$(dirname -- "$(command -v clang)")/"
export PATH="$EDK_TOOLS_PATH/BinWrappers/PosixLike:$EDK_TOOLS_PATH/Source/C/bin:$PATH"
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(git -C "$unixnu" log -1 --format=%ct)
mkdir -- "$CONF_PATH"
for name in target tools_def build_rule; do
    cp -- "$EDK_TOOLS_PATH/Conf/$name.template" "$CONF_PATH/$name.txt"
done
run_logged() {
    local log=$1
    shift
    if "$@" >"$log" 2>&1; then return; else
        local code=$?
        tail -n 35 -- "$log" >&2
        echo "Exit $code. Full log at $log" >&2
        return "$code"
    fi
}

jobs=${JOBS:-4}
cd -- "$WORKSPACE"
run_logged "$output/base-tools.log" make -C "$EDK_TOOLS_PATH/Source/C" -j "$jobs"
build_module() {
    local name=$1 dsc=$2 inf=$3 path=$4 subsystem=$5
    run_logged "$output/$name.log" build -a AARCH64 -b RELEASE -t CLANGPDB -n "$jobs" -p "$dsc" -m "$inf"
    local image="$path/RELEASE_CLANGPDB/AARCH64/$name.efi"
    local headers="$output/$name.pe.txt"
    llvm-readobj --file-headers --coff-imports "$image" > "$headers"
    if ! grep -Fq 'Machine: IMAGE_FILE_MACHINE_ARM64 ' "$headers" ||
        ! grep -Fq "Subsystem: IMAGE_SUBSYSTEM_EFI_$subsystem " "$headers" ||
        ! grep -Eq 'AddressOfEntryPoint: 0x[0-9A-Fa-f]*[1-9A-Fa-f][0-9A-Fa-f]*$' "$headers" ||
        grep -q '^Import {' "$headers"; then
        echo "Unexpected PE headers or imports in $image" >&2
        exit 1
    fi
    sha256sum -- "$image"
}
menu=UniXNUPkg/UniXNUPkg.dsc
build_module UniXNU "$menu" UniXNUPkg/Application/UniXNU/UniXNU.inf Build/UniXNU APPLICATION
build_module UniXNUDxe "$menu" UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.inf Build/UniXNU BOOT_SERVICE_DRIVER
build_module UniXNURamDiskDxe "$menu" UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.inf Build/UniXNU BOOT_SERVICE_DRIVER
build_module DarwinBoot DarwinBootPkg/DarwinBoot.dsc DarwinBootPkg/Driver/DarwinBoot.inf build/DarwinBoot BOOT_SERVICE_DRIVER
