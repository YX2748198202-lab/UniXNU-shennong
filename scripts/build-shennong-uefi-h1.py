#!/usr/bin/env python3
"""Build the first shennong SEC-to-DXE firmware test in an isolated overlay."""
import argparse
import hashlib
import os
from pathlib import Path
import runpy
import shutil
import struct
import tarfile
import subprocess


ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "package/ShennongProbe"

# Image base from the H1 phone measurement. Subranges are contained in the
# decompressed Image supplied by ABL, including the zero-filled backing RAM.
IMAGE_BASE = 0xa8080000
FD_OFFSET = 0x10000
FD_SIZE = 0x300000
STACK_SIZE = 0x40000
HEAP_SIZE = 0x1000000
FD_BASE = IMAGE_BASE + FD_OFFSET
STACK_BASE = FD_BASE + FD_SIZE
HEAP_BASE = STACK_BASE + STACK_SIZE
IMAGE_SIZE = HEAP_BASE + HEAP_SIZE - IMAGE_BASE
# Use the high end of the stock XBL Kernel region for the read-only FDT.
FDT_WINDOW_BASE = 0xb0000000
FDT_WINDOW_END = 0xb8000000


def replace(path, old, new):
    content = path.read_text()
    if content.count(old) != 1:
        raise ValueError(f"{path}: expected one instance of {old!r}")
    path.write_text(content.replace(old, new))


FIRMWARE_PIN = "874f830a22661d57e134ecc6ba97450194dcb925"
BASECORE_PIN = "cfb93724a06ff86ff5ba971413368a7809ee42a5"
COMMON_PINS = {
    "Common/Mu": "b8d46c71610318e36a661819e1e3c0b8bdda413a",
    "Common/Mu_OEM_Sample": "b70b4b7bb02c43bf9db2172dfb3ed0457e2361d6",
}


def require_revision(source, revision):
    actual = subprocess.check_output(["git", "-C", source, "rev-parse", "HEAD"], text=True).strip()
    if actual != revision:
        raise ValueError(f"{source}: expected {revision}, got {actual}")


def archive_tree(source, target, *paths):
    target.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen(["git", "-C", source, "archive", "HEAD", *paths],
                          stdout=subprocess.PIPE) as process:
        with tarfile.open(fileobj=process.stdout, mode="r|*") as archive:
            archive.extractall(target, filter="data")
        if process.wait():
            raise ValueError(f"git archive failed for {source}")


def prepare_overlay(work, source, edk, unixnu):
    require_revision(source, FIRMWARE_PIN)
    require_revision(edk, BASECORE_PIN)
    require_revision(unixnu, (ROOT / "upstream.rev").read_text().strip())
    archive_tree(source, work, "Platforms/Xiaomi/shennongPkg",
                 "Silicon/Qualcomm", "Silicon/Silicium")
    for submodule, revision in COMMON_PINS.items():
        require_revision(source / submodule, revision)
        archive_tree(source / submodule, work / submodule)

    patch = ROOT / "patches/uefi/shennong-h1.patch"
    for line in patch.read_text().splitlines():
        if line.startswith("--- a/"):
            path = work / line.removeprefix("--- a/")
            path.write_text(path.read_text())
    subprocess.run(["git", "apply", patch], cwd=work, check=True)
    conf = work / "Conf"
    conf.mkdir()
    for name in ("build_rule", "target", "tools_def"):
        shutil.copyfile(edk / "BaseTools/Conf" / f"{name}.template", conf / f"{name}.txt")


def configure(work, original_checkpoint=False):
    board = work / "Platforms/Xiaomi/shennongPkg"
    dsc = board / "shennong-diagnostic.dsc"
    fdf = board / "shennong-diagnostic.fdf"
    core = "MdeModulePkg/Core/Dxe/DxeMain.inf"
    checkpoint = "ShennongProbe/FirmwareCheckpoint.inf"
    # The checkpoint reads a GUID HOB and draws directly. It needs no dynamic
    # PCDs. The platform's default DXE PcdLib adds a protocol DEPEX, which
    # cannot be satisfied in this three-module diagnostic firmware.
    checkpoint_component = checkpoint
    if not original_checkpoint:
        checkpoint_component += (
            " {\n    <LibraryClasses>\n"
            "      PcdLib|MdePkg/Library/BasePcdLibNull/BasePcdLibNull.inf\n  }"
        )
    text = dsc.read_text().split("[Components]", 1)[0]
    if "PcdCPUCoresStackBase|0xA760D000" not in text:
        raise ValueError("unexpected shennong DSC stack binding")
    dsc.write_text(text.replace("PcdCPUCoresStackBase|0xA760D000",
                                f"PcdCPUCoresStackBase|{STACK_BASE:#x}") +
                   "[BuildOptions]\n" +
                   f"  *_CLANGPDB_AARCH64_CC_FLAGS = -DFIRMWARE_IMAGE_BASE={IMAGE_BASE:#x}ULL\n\n" +
                   f"[Components]\n  {core}\n  {checkpoint_component}\n")

    text = fdf.read_text()
    start = text.index("  APRIORI DXE {")
    end = text.index("[FV.FVMAIN_COMPACT]", start)
    fdf.write_text(text[:start] + f"  INF {core}\n  INF {checkpoint}\n\n" + text[end:])

    map_path = board / "Library/MemoryMapLib/MemoryMapLib.c"
    rows = (
        ("ImageHeader", IMAGE_BASE, FD_OFFSET, "AddMem, SYS_MEM, SYS_MEM_CAP, BsData, WRITE_BACK_XN"),
        ("UEFI_FD", FD_BASE, FD_SIZE, "AddMem, SYS_MEM, SYS_MEM_CAP, BsData, WRITE_BACK"),
        ("UEFI_Stack", STACK_BASE, STACK_SIZE, "AddMem, SYS_MEM, SYS_MEM_CAP, BsData, WRITE_BACK_XN"),
        ("DXE_Heap", HEAP_BASE, HEAP_SIZE, "AddMem, SYS_MEM, SYS_MEM_CAP, Conv, WRITE_BACK_XN"),
        ("FdtWindow", FDT_WINDOW_BASE, FDT_WINDOW_END - FDT_WINDOW_BASE,
         "NoHob, MEM_RES, SYS_MEM_CAP, Reserv, WRITE_BACK_XN"),
        # Verified existing splash reservation. The marker checks the live FDT.
        ("Display_Reserved", 0xfc400000, 0x02b00000, "AddMem, MEM_RES, SYS_MEM_CAP, Reserv, WRITE_THROUGH_XN"),
    )
    text = '#include <Library/MemoryMapLib.h>\n\n'
    text += 'STATIC EFI_MEMORY_REGION_DESCRIPTOR gMemoryDescriptor[] = {\n'
    text += ''.join(f'  {{"{name}", {base:#x}, {size:#x}, {attributes}}},\n'
                    for name, base, size, attributes in rows)
    text += '''};

VOID
GetMemoryMap (
  OUT EFI_MEMORY_REGION_DESCRIPTOR **MemoryDescriptor,
  OUT UINT8 *MemoryDescriptorCount
  )
{
  *MemoryDescriptor = gMemoryDescriptor;
  *MemoryDescriptorCount = ARRAY_SIZE (gMemoryDescriptor);
}
'''
    map_path.write_text(text)

    sec = work / "Silicon/Silicium/SiliciumPkg/Sec"
    (sec / "FirmwareMarker.c").write_text("#define H1_FIRMWARE_MARKER\n" + (PROBE / "H1Sec.c").read_text())
    replace(sec / "Sec.inf", "  Sec.c\n", "  Sec.c\n  FirmwareMarker.c\n")
    replace(sec / "Sec.c", "extern UINT64  gSecEntryArg0;",
            "extern UINT64  gSecEntryArg0;\n"
            "extern int H1FirmwareMarker(const unsigned char *, const unsigned char *, unsigned);")
    replace(sec / "Sec.c", "  // Load DXE Core\n",
            "  H1FirmwareMarker((const unsigned char *)(UINTN)gSecEntryArg0,\n"
            "                   (const unsigned char *)(UINTN)FIRMWARE_IMAGE_BASE, 2);\n\n"
            "  // Load DXE Core\n")


def build_shim(out):
    link = out / "shim.ld"
    link.write_text("ENTRY(FirmwareEntry)\n"
                    "SECTIONS { . = 0; .text : { *(.text.entry) *(.text*) *(.rodata*) } }\n")
    defines = {
        "IMAGE_BASE": IMAGE_BASE,
        "IMAGE_SIZE": IMAGE_SIZE,
        "FD_BASE": FD_BASE,
        "FDT_WINDOW_BASE": FDT_WINDOW_BASE,
        "FDT_WINDOW_END": FDT_WINDOW_END,
    }
    flags = ["--target=aarch64-none-elf", "-ffreestanding", "-fno-stack-protector",
             "-fno-vectorize", "-fno-slp-vectorize", "-mgeneral-regs-only", "-Os", "-Werror"]
    subprocess.run(["clang", *flags, *(f"-D{k}={v:#x}" for k, v in defines.items()),
                    "-c", str(PROBE / "FirmwareEntry.S"), "-o", "entry.o"], cwd=out, check=True)
    subprocess.run(["clang", *flags, "-DH1_FIRMWARE_MARKER",
                    "-c", str(PROBE / "H1Sec.c"), "-o", "marker.o"], cwd=out, check=True)
    subprocess.run(["ld.lld", "-T", str(link), "entry.o", "marker.o", "-o", "shim.elf"], cwd=out, check=True)
    subprocess.run(["llvm-objcopy", "-O", "binary", "shim.elf", "shim.bin"], cwd=out, check=True)
    shim = (out / "shim.bin").read_bytes()
    if (not 64 < len(shim) < FD_OFFSET or shim[56:60] != b"ARM\x64"
            or struct.unpack_from("<Q", shim, 16)[0] != IMAGE_SIZE):
        raise ValueError("ARM64 shim geometry differs from the firmware layout")
    return shim


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--firmware-source", type=Path, help="pinned uefi-sheng checkout with Common submodules")
    source.add_argument("--overlay", type=Path, help="existing reviewed diagnostic overlay")
    parser.add_argument("--unixnu-source", type=Path, help="pinned UniXNU checkout for --firmware-source")
    parser.add_argument("--edk", required=True, type=Path, help="matching Mu Basecore with built BaseTools")
    parser.add_argument("--dtb", required=True, type=Path)
    parser.add_argument("--reference-v0", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--original-checkpoint", action="store_true",
                        help="reproduce the first board test with its PCD dependency")
    args = parser.parse_args()

    if args.firmware_source and args.unixnu_source is None:
        parser.error("--firmware-source requires --unixnu-source")
    packing = runpy.run_path(str(ROOT / "scripts/build-h1-sec.py"))
    dtb = args.dtb.read_bytes()
    if hashlib.sha256(dtb).hexdigest() != packing["STOCK_DTB_SHA256"]:
        raise ValueError("wrong stock slot-B merged FDT")
    if IMAGE_BASE + IMAGE_SIZE > FDT_WINDOW_BASE or FDT_WINDOW_END - FDT_WINDOW_BASE < 0x200000:
        raise ValueError("firmware Image intersects the FDT window")
    out = args.out.resolve()
    out.mkdir(mode=0o700)
    shim = build_shim(out)
    work = out / "workspace"
    edk = args.edk.resolve()
    if args.overlay:
        shutil.copytree(args.overlay, work, ignore=shutil.ignore_patterns("Build", "board-build-report.txt"))
        build = work / "build-board-fv.sh"
        replace(build, "-D FD_BASE=0xA7C00000", f"-D FD_BASE={FD_BASE:#x}")
        command = ["bash", str(build), str(ROOT), str(edk)]
        env = None
    else:
        unixnu = args.unixnu_source.resolve()
        prepare_overlay(work, args.firmware_source.resolve(), edk, unixnu)
        tools = edk / "BaseTools"
        packages = [work / path for path in ("Platforms/Xiaomi", "Silicon/Qualcomm",
                    "Silicon/Silicium", "Common/Mu", "Common/Mu_OEM_Sample")]
        packages += [edk, unixnu / "package", ROOT / "package"]
        env = dict(os.environ, WORKSPACE=str(work), EDK_TOOLS_PATH=str(tools),
                   CONF_PATH=str(work / "Conf"), PYTHON_COMMAND="python3",
                   CLANG_BIN=str(Path(shutil.which("clang")).parent) + "/",
                   PACKAGES_PATH=os.pathsep.join(map(str, packages)),
                   PATH=os.pathsep.join([str(tools / "BinWrappers/PosixLike"),
                                         str(tools / "Source/C/bin"), os.environ["PATH"]]))
        command = ["build", "-p", "shennongPkg/shennong-diagnostic.dsc", "-a", "AARCH64",
                   "-b", "RELEASE", "-t", "CLANGPDB", "-n", "4",
                   "--pcd", "gQcomPkgTokenSpaceGuid.PcdBuildXblHobs=FALSE",
                   "-D", "ENABLE_SECUREBOOT=0", "-D", f"FD_BASE={FD_BASE:#x}",
                   "-D", f"FD_SIZE={FD_SIZE:#x}", "-D", f"FD_BLOCKS={FD_SIZE // 4096:#x}",
                   "-y", "board-build-report.txt", "-Y", "LIBRARY", "-Y", "PCD",
                   "-Y", "FLASH", "-Y", "DEPEX"]
    configure(work, args.original_checkpoint)
    with (out / "build.log").open("w") as log:
        subprocess.run(command, cwd=work, env=env, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    build_dir = work / "Build/shennongPkg/RELEASE_CLANGPDB"
    if not args.original_checkpoint:
        checkpoint_depex = (build_dir / "AARCH64/ShennongProbe/FirmwareCheckpoint/"
                             "OUTPUT/FirmwareCheckpoint.depex").read_bytes()
        # PI dependency opcodes TRUE (0x06), END (0x08).
        if checkpoint_depex != bytes((0x06, 0x08)):
            raise ValueError(f"DXE marker unexpectedly depends on a protocol: {checkpoint_depex.hex()}")
    fd_path = build_dir / "FV/SILICIUM_UEFI.fd"
    fd = fd_path.read_bytes()
    if len(fd) != FD_SIZE or fd[40:44] != b"_FVH":
        raise ValueError("unexpected firmware volume header or length")
    image = (shim.ljust(FD_OFFSET, b"\0") + fd).ljust(IMAGE_SIZE, b"\0")
    result = packing["pack"](image, dtb, args.reference_v0.read_bytes())
    (out / "Image").write_bytes(image)
    path = out / "shennong-unixnu-uefi-h1.img"
    path.write_bytes(result)
    print(f"Firmware volume at {FD_BASE:#x}, Image length {len(image)}, v0 length {len(result)}")
    print(f"{path}: SHA-256 {hashlib.sha256(result).hexdigest()}")


if __name__ == "__main__":
    main()
