#!/usr/bin/env python3
"""Build and read back the normal UniXNU board firmware volume on the host."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BDS = "MdeModulePkg/Universal/BdsDxe/BdsDxe.inf"
MODULES = (
    "UniXNUPkg/Application/UniXNU/UniXNU.inf",
    "UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.inf",
    "UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.inf",
    "DarwinBootPkg/Driver/DarwinBoot.inf",
)
PCDS = {
    "PcdEmuVariableNvModeEnable": 1,
    "PcdSupportUpdateCapsuleReset": 0,
    "PcdCapsuleInRamSupport": 0,
    "PcdCapsuleOnDiskSupport": 0,
    "PcdCapsuleFmpSupport": 0,
    "PcdPlatformRecoverySupport": 0,
}
BASECORE_SUBMODULES = (
    "MdePkg/Library/BaseFdtLib/libfdt",
    "MdePkg/Library/MipiSysTLib/mipisyst",
    "BaseTools/Source/C/BrotliCompress/brotli",
    "MdeModulePkg/Library/BrotliCustomDecompressLib/brotli",
)


def logged(command, workspace, env, log):
    with log.open("w") as stream:
        print(shlex.join(map(str, command)), file=stream, flush=True)
        result = subprocess.run(command, cwd=workspace, env=env, stdout=stream,
                                stderr=subprocess.STDOUT)
    if result.returncode:
        raise SystemExit(f"Build exited {result.returncode}. See {log}")


def build(args):
    transport = runpy.run_path(str(ROOT / "scripts/build-shennong-uefi-h1.py"))
    stock = runpy.run_path(str(ROOT / "scripts/build-h1-sec.py"))
    archive = transport["archive_tree"]
    require_revision = transport["require_revision"]
    os4 = hashlib.sha256(args.dtb.read_bytes()).hexdigest()
    if os4 != stock["OS4_STOCK_DTB_SHA256"]:
        raise ValueError("Expected the pinned OS4 merged DTB")
    geometry = transport["bds_geometry"](args.dtb)
    audit = runpy.run_path(str(ROOT / "scripts/audit-fd-overlap.py"))
    ranges, unresolved = audit["static_regions"](args.dtb)
    fd_size = transport["H2_NATIVE_FD_SIZE"]
    heap_size = transport["H2_NATIVE_HEAP_SIZE"]["mapped"]
    fd_base = transport["FD_BASE"]
    image_base = transport["IMAGE_BASE"]
    image_end = fd_base + fd_size + transport["STACK_SIZE"] + heap_size
    if image_end > transport["FDT_WINDOW_BASE"]:
        raise ValueError("The Image overlaps the FDT placement window")
    for node, start, end in ranges:
        if max(image_base, start) < min(image_end, end):
            raise ValueError(f"The Image overlaps {node}")

    source = args.unixnu_source.resolve(strict=True)
    edk_source = args.edk.resolve(strict=True)
    board_source = args.firmware_source.resolve(strict=True)
    out = args.out.resolve()
    loader = source / "drivers/DarwinBoot"
    pins = {}
    for role, checkout, pin in (
        ("unixnu", source, (ROOT / "upstream.rev").read_text().strip()),
        ("darwinboot", loader, subprocess.check_output(
            ["git", "-C", source, "rev-parse", "HEAD:drivers/DarwinBoot"], text=True).strip()),
        ("mu_basecore", edk_source, transport["BASECORE_PIN"]),
        ("board_firmware", board_source, transport["FIRMWARE_PIN"]),
    ):
        require_revision(checkout, pin)
        pins[role] = pin
        if checkout == out or checkout in out.parents:
            raise ValueError("Output must be outside the input checkouts")
    if ROOT == out or ROOT in out.parents:
        raise ValueError("Output must be outside the device repository")
    os.umask(0o077)
    out.mkdir()
    edk = out / "Mu_Basecore"
    workspace = out / "workspace"
    archive(edk_source, edk)
    for name in BASECORE_SUBMODULES:
        pin = subprocess.check_output(
            ["git", "-C", edk_source, "rev-parse", f"HEAD:{name}"], text=True).strip()
        require_revision(edk_source / name, pin)
        archive(edk_source / name, edk / name)
    archive(source, workspace, "package/UniXNUPkg")
    archive(loader, workspace / "loader", "DarwinBootPkg")

    transport["prepare_overlay"](workspace, board_source, edk_source, source)
    transport["configure_board_gic"](workspace, edk_source, geometry)
    transport["configure"](workspace, geometry=geometry, fd_size=fd_size, heap_size=heap_size,
                           normal_fv=(BDS, MODULES), build_root=out)
    tools = edk / "BaseTools"
    packages = [workspace / name for name in (
        "Platforms/Xiaomi", "Silicon/Qualcomm", "Silicon/Silicium", "Common/Mu",
        "Common/Mu_OEM_Sample", "package", "loader",
    )]
    packages += [workspace, edk]
    clang = shutil.which("clang")
    if not clang:
        raise ValueError("clang is required")
    env = dict(os.environ, WORKSPACE=str(workspace), CONF_PATH=str(workspace / "Conf"),
               PYTHON_COMMAND="python3", EDK_TOOLS_PATH=str(tools),
               CLANG_BIN=str(Path(clang).parent) + "/",
               PACKAGES_PATH=os.pathsep.join(map(str, packages)),
               PATH=os.pathsep.join([str(tools / "BinWrappers/PosixLike"),
                                     str(tools / "Source/C/bin"), os.environ["PATH"]]))
    logged(["make", "-C", tools / "Source/C", "-j", str(args.jobs)],
           workspace, env, out / "base-tools.log")
    report = out / "board-build-report.txt"
    command = ["build", "-p", "shennongPkg/shennong-diagnostic.dsc", "-a", "AARCH64",
               "-b", "RELEASE", "-t", "CLANGPDB", "-n", str(args.jobs),
               "-D", f"FD_BASE={fd_base:#x}", "-D", f"FD_SIZE={fd_size:#x}",
               "-D", f"FD_BLOCKS={fd_size // 4096:#x}", "-D", "ENABLE_SECUREBOOT=0",
               "--pcd", "gQcomPkgTokenSpaceGuid.PcdBuildXblHobs=FALSE",
               "-y", report, "-Y", "LIBRARY", "-Y", "PCD", "-Y", "FLASH", "-Y", "DEPEX"]
    for pcd, enabled in PCDS.items():
        command += ["--pcd", f"gEfiMdeModulePkgTokenSpaceGuid.{pcd}={str(bool(enabled)).upper()}"]
    logged(command, workspace, env, out / "build.log")

    build_dir = workspace / "Build/shennongPkg/RELEASE_CLANGPDB"
    fd = build_dir / "FV/SILICIUM_UEFI.fd"
    if fd.stat().st_size != fd_size:
        raise ValueError("Board FD length differs from the build geometry")
    # VolInfo follows the guided compression section in the actual FD.
    readback = out / "fv-readback.txt"
    logged([tools / "Source/C/bin/VolInfo", fd], workspace, env, readback)
    sources = {}
    for inf in (transport["DXE_CORE"], *transport["BDS_DRIVERS"], BDS,
                *transport["MENU_DRIVERS"], *MODULES, "SiliciumPkg/Sec/Sec.inf"):
        path = next((base / inf for base in packages if (base / inf).is_file()), None)
        if path is None:
            raise ValueError(f"Missing INF {inf}")
        guid = re.search(r"^\s*FILE_GUID\s*=\s*([0-9A-Fa-f-]{36})", path.read_text(), re.M)
        if not guid:
            raise ValueError(f"Missing FFS GUID in {inf}")
        key = guid[1].lower()
        if key in sources:
            raise ValueError(f"Duplicate module GUID in {inf}")
        sources[key] = inf
    fm = runpy.run_path(str(ROOT / "scripts/check-shennong-uefi-fv.py"))
    evidence = fm["verify"](fd, sources, build_dir, PCDS, report)
    evidence.update({"source_pins": pins, "dtb_sha256": os4,
                     "fd_base": fd_base, "fd_bytes": fd_size, "image_base": image_base,
                     "image_end": image_end, "static_ranges_checked": len(ranges),
                     "unresolved_reservations": len(unresolved),
                     "hardware_tested": False, "payload_included": False})
    (out / "fv.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
    print(f"{fd}: SHA-256 {evidence['fd_sha256']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("firmware-source", "unixnu-source", "edk", "dtb", "out"):
        parser.add_argument(f"--{argument}", required=True, type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    try:
        build(args)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
