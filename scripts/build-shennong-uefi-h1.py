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
H2_HEAP_SIZE = 40 * 1024 * 1024
H2_NATIVE_FD_SIZE = 8 * 1024 * 1024
H3_KALLOC_BUDGET_PROFILE = "mapped-vm-kalloc-zone-budget"
H3_BOOT_OSLOG_PROFILE = "mapped-boot-oslog"
H3_BOOT_MACH_IPC_PROFILE = "mapped-boot-mach-ipc"
H3_BOOT_BSD_ENTRY_PROFILE = "mapped-boot-bsd-entry"
H3_BOOT_IOKIT_PROFILE = "mapped-boot-iokit"
H3_BOOT_LIBKERN_PROFILE = "mapped-boot-libkern"
H3_BOOT_POSTMODLOAD_PROFILE = "mapped-boot-postmodload"
H3_BOOT_POSTMODLOAD_SCAN_PROFILE = "mapped-boot-postmodload-scan"
H3_BOOT_POSTMODLOAD_ITERATIONS_PROFILE = "mapped-boot-postmodload-iterations"
H3_BOOT_POSTMODLOAD_VALUES_PROFILE = "mapped-boot-postmodload-values"
H3_BOOT_BSD_INIT_PROFILE = "mapped-boot-bsd-init"
H3_BOOT_FAILURE_PROFILE = "mapped-boot-failure"
H3_PANIC_FRAME_PROFILE = "mapped-panic-frame"
H3_SOURCE_BOARD_PROFILE = "source-kernel-21h461"
H3_SOURCE_CLOCK_PROFILE = "source-kernel-clock-console"
H3_SOURCE_DT_PANIC_PROFILE = "source-kernel-dt-panic"
H3_SOURCE_BOOTSTRAP_CONSOLE_PROFILE = "source-kernel-bootstrap-console"
H3_SOURCE_BOOTSTRAP_VM_HANDOFF_PROFILE = "source-kernel-bootstrap-vm-handoff"
H3_SOURCE_BOOTSTRAP_EARLY_C_PROFILE = "source-kernel-bootstrap-early-c"
H3_SOURCE_BOOTSTRAP_POST_MMU_PROFILE = "source-kernel-bootstrap-post-mmu"
H3_SOURCE_BOOTSTRAP_WIDE_PROFILE = "source-kernel-bootstrap-wide"
H3_SOURCE_ENTRY_MARKERS_PROFILE = "source-kernel-entry-markers"
H3_CONTINUOUS_PROFILES = (
    H3_SOURCE_BOOTSTRAP_VM_HANDOFF_PROFILE,
    H3_SOURCE_BOOTSTRAP_EARLY_C_PROFILE,
    H3_SOURCE_BOOTSTRAP_POST_MMU_PROFILE,
    H3_SOURCE_BOOTSTRAP_WIDE_PROFILE,
    H3_SOURCE_BOOTSTRAP_CONSOLE_PROFILE,
    H3_SOURCE_ENTRY_MARKERS_PROFILE,
    H3_SOURCE_DT_PANIC_PROFILE,
    H3_SOURCE_CLOCK_PROFILE,
    H3_SOURCE_BOARD_PROFILE,
    H3_BOOT_BSD_ENTRY_PROFILE, H3_BOOT_IOKIT_PROFILE,
    H3_BOOT_LIBKERN_PROFILE, H3_BOOT_POSTMODLOAD_PROFILE, H3_BOOT_POSTMODLOAD_SCAN_PROFILE,
    H3_BOOT_POSTMODLOAD_ITERATIONS_PROFILE, H3_BOOT_POSTMODLOAD_VALUES_PROFILE,
    H3_BOOT_BSD_INIT_PROFILE, H3_BOOT_FAILURE_PROFILE, H3_PANIC_FRAME_PROFILE,
)
H2_NATIVE_MAPPED_PROFILES = ("mapped", "mapped-boot-args", "mapped-bootstrap-stack",
                            "mapped-bootstrap-tables", "mapped-bootstrap-mmu", "mapped-arm-init",
                            "mapped-platform-expert", "mapped-boot-timer", "mapped-cpu-topology",
                            "mapped-boot-cpu-data", "mapped-early-rtclock", "mapped-startup-init",
                            "mapped-processor-init", "mapped-vm-bootstrap", "mapped-vm-mappings",
                            "mapped-vm-segments", "mapped-vm-protection", "mapped-vm-ttbr",
                            "mapped-vm-active", "mapped-vm-return", "mapped-arm-init-console",
                            "mapped-arm-init-kprintf", "mapped-arm-init-video", "mapped-arm-init-text", "mapped-arm-init-timebase",
                            "mapped-machine-startup", "mapped-vm-page-init", "mapped-vm-page-alloc", "mapped-vm-bucket-init", "mapped-pmap-page-array", "mapped-pmap-first-page", "mapped-pmap-first-free", "mapped-pmap-batch", "mapped-pmap-return", "mapped-vm-page-return", "mapped-zone-bootstrap", "mapped-vm-object-bootstrap", "mapped-vm-map-init", "mapped-kmem-init", "mapped-kmem-startup", "mapped-vm-fault-init", "mapped-vm-mem-return", "mapped-vm-zalloc-trace", "mapped-vm-kalloc-trace", "mapped-vm-kalloc-fixed-trace", "mapped-vm-kalloc-zone-trace", H3_KALLOC_BUDGET_PROFILE, H3_BOOT_OSLOG_PROFILE, H3_BOOT_MACH_IPC_PROFILE, *H3_CONTINUOUS_PROFILES)
H2_NATIVE_HEAP_SIZE = {"initial": 104 * 1024 * 1024, "window": 118 * 1024 * 1024,
                       **dict.fromkeys(H2_NATIVE_MAPPED_PROFILES, 118 * 1024 * 1024)}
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


DXE_CORE = "MdeModulePkg/Core/Dxe/DxeMain.inf"
PCD_DRIVER = "MdeModulePkg/Universal/PCD/Dxe/Pcd.inf"
BDS_DRIVERS = (
    PCD_DRIVER,
    "ArmPkg/Drivers/CpuDxe/CpuDxe.inf",
    "ArmPkg/Drivers/ArmGicDxe/ArmGicDxe.inf",
    "ArmPkg/Drivers/TimerDxe/TimerDxe.inf",
    "MdeModulePkg/Core/RuntimeDxe/RuntimeDxe.inf",
    "MdeModulePkg/Universal/SecurityStubDxe/SecurityStubDxe.inf",
    "MdeModulePkg/Universal/WatchdogTimerDxe/WatchdogTimer.inf",
    "MdeModulePkg/Universal/CapsuleRuntimeDxe/CapsuleRuntimeDxe.inf",
    "MdeModulePkg/Universal/Variable/RuntimeDxe/VariableRuntimeDxe.inf",
    "EmbeddedPkg/EmbeddedMonotonicCounter/EmbeddedMonotonicCounter.inf",
    "MdeModulePkg/Universal/ResetSystemRuntimeDxe/ResetSystemRuntimeDxe.inf",
    "EmbeddedPkg/RealTimeClockRuntimeDxe/RealTimeClockRuntimeDxe.inf",
    "EmbeddedPkg/MetronomeDxe/MetronomeDxe.inf",
)
BDS_MODULE = "ShennongProbe/FirmwareBds.inf"
FV_FILESYSTEM = "MdeModulePkg/Universal/FvSimpleFileSystemDxe/FvSimpleFileSystemDxe.inf"
ENGLISH_COLLATION = "MdeModulePkg/Universal/Disk/UnicodeCollation/EnglishDxe/EnglishDxe.inf"
MENU_DRIVERS = (
    "SiliciumPkg/Drivers/SimpleFbDxe/SimpleFbDxe.inf",
    ENGLISH_COLLATION,
    "MdeModulePkg/Universal/Disk/DiskIoDxe/DiskIoDxe.inf",
    "FatPkg/EnhancedFatDxe/Fat.inf",
)
MENU_APP_SHA256 = "5ff6b1c093f07ec555d488aded8acd747588399cf68199f9de0a68bf620f03ba"
MENU_WITNESS_FILES = (
    ("9b665204-a133-47a2-9396-9e2b370a4e25", "UniXNU.efi", "PE32"),
    ("fc729c13-8f8b-43d3-a5fc-bc532be2a796", "menu-fat.img", "RAW"),
)
DARWINBOOT_SHA256 = "b2ebe9ad966d0dc50b8522d8dfd0926cb6a1a4d4cce50d604b891d62615b37f8"
# Same pin, with patches/uefi/shennong-h2-transition.patch applied.
DARWINBOOT_TRANSITION_SHA256 = "4bcd6038eea489a17e268f2043814360d6ad4df4fdf43d86bf0322fdcc9af886"
# Same pin, with the transition patch and patches/uefi/shennong-h2-sctlr-checkpoint.patch applied.
DARWINBOOT_SCTLR_CHECKPOINT_SHA256 = "fc69de74527f46c1c5e0cac83b8acb545ef6aa2e5552f366ff3312516b621cac"
# Same pin, with the transition patch and patches/uefi/shennong-h2-sctlr-roundtrip.patch applied.
DARWINBOOT_SCTLR_ROUNDTRIP_SHA256 = "246808511c88dc407c88fe6a0560401d793a4cf30ff1a45ad59e1f19f05c39da"
# The MMU-on loader path accepts only the diagnostic Mach-O/ADT pair.
DARWINBOOT_MMU_ENTRY_SHA256 = "b0b90f60dbe0cc2d3fdab486cee21bdae7cabb30e2662b0dd2dbf7c6d3e0455d"
H2_MMU_ENTRY_FIXTURE_SHA256 = ("cfced36fdf5bbeec6e411c3cf2c441f575805eb1e1993ffc41660cc5a416307c",
                              "f1bc47056dea5ffa6f5d1df5c276ab1c0addbd12c2a09390df40d9cd7fbe9a33")


# Each native profile halts at a bounded checkpoint in source-built XNU.
H2_NATIVE_KERNEL_SHA256 = "d149ec470f596f19b40d6b538f2a0eae34819a6b0fd3dac3c9b3454f263767a9"
H3_VM_MAPPINGS_KERNEL_SHA256 = "a71f5b0f53c0aefe4e1cd852acab40ec2e81216542d7a0e92ae590d7706c2fe3"
H3_VM_BOOTSTRAP_KERNEL_SHA256 = "40906e509d908e7c528764f7ef028a938c349bf9af1a041d84451663ef687a49"
H3_VM_BOOTSTRAP_ADT_SHAPE_SHA256 = "fb7730667c9929995f03ba6f1a8c8cc983c453ac95ed9046c92daeb15f377c54"
H3_VM_PROTECTION_ADT_SHAPE_SHA256 = "bc04462a66a8b2f2e042d7a644160a97a4dc1c482f1fb248721cec44f94a0964"
H3_VM_RETURN_ADT_SHAPE_SHA256 = "f476e5f3f78c92667b453eb07b397ff727a03a7aa2fb6fe96e045e353d48a48f"
H3_VM_KERNEL_SHA256 = {
    H3_SOURCE_BOOTSTRAP_VM_HANDOFF_PROFILE: "757c30dccdbf4a59b0c5bb04cd134fc484f8e0d4b3c4edf9f18c9876e44c3dd7",
    H3_SOURCE_BOOTSTRAP_EARLY_C_PROFILE: "f96ac7a7e98ada015957e9fb7110ef5c70ab6c3cf271def7876199ab6b436269",
    H3_SOURCE_BOOTSTRAP_POST_MMU_PROFILE: "bea08a537e775fb91c51f61c43ff38d0187f6b167c80bb6f7ae0d58594a30ca4",
    H3_SOURCE_BOOTSTRAP_WIDE_PROFILE: "596289c377e5b521caa038d05f0af658fba8abba64a18eb343cee4ca2d9642d4",
    H3_SOURCE_BOOTSTRAP_CONSOLE_PROFILE: "4a630a5cf87906b5e2056d7654671d67132d9327f6a32a881cbfbeff5d58d867",
    H3_SOURCE_ENTRY_MARKERS_PROFILE: "10692f65c817407badb9d050f68f78ca03fe52c31ffe074deae6fc650974e928",
    H3_SOURCE_DT_PANIC_PROFILE: "02c9e6479f98a675bdb91ba903932e39a70c86e2fa342870dff89f55ec7e94de",
    H3_SOURCE_CLOCK_PROFILE: "1687e2f9f5cf3c769a11eba0b182ef8efaf1d0433d97c262b5e91f43a4972d47",
    H3_SOURCE_BOARD_PROFILE: "6f81c0440bc8c5a20bc555135338f93428aaf10d8808602fef011d1ee0efcadb",
    H3_PANIC_FRAME_PROFILE: "15c19a2bf92c796ff36363c8dd745fc0e15d4a5959bef4710bb0dd824c24e535",
    H3_BOOT_FAILURE_PROFILE: "90966019c68aee57108b8f29c4b1d45b8170abc2e5d885515b87c8df0bcc97d0",
    "mapped-vm-bootstrap": H3_VM_BOOTSTRAP_KERNEL_SHA256,
    "mapped-vm-mappings": H3_VM_MAPPINGS_KERNEL_SHA256,
    "mapped-vm-segments": "56ef4d4dd03d8be461f58b9cd9332efe9ff4faf4a6e29c3f940500aa69087f72",
    "mapped-vm-protection": "7e0aa090bf9e7fbb58ca1f3328099a9a96673fc03b07fdf8a3b14f5a986cfbcd",
    "mapped-vm-ttbr": "d8c203aef3885453700b716f8023b738f0b247254652c0d8e011454e34b0a90c",
    "mapped-vm-active": "05f7db1e5b10a5030584effdf2d233545e5f06d2454bf06b7b91dcee6bf9a246",
    "mapped-vm-return": "583b7e39ff8dd7301fd68bbbe03ffaaab69c5e43a2f95083e584d182deb5dcfa",
    "mapped-arm-init-console": "52be32fff365eeffe67059d81bec7cd0119490397692e158fc3e328c6dd1e8f1",
    "mapped-arm-init-kprintf": "ab91b201e42de884f06322d669ebbaf3872fc57f7ee93c8480e70265534adbae",
    "mapped-arm-init-video": "1db6c8a38e07195dbd5c6eb0dbbef37fa4c36051f3462b61b2be60e975dad9d7",
    "mapped-arm-init-text": "919300ca8c5a67bc6addc0eaae03077029a7807a65400e5871bfc97c7775cbe4",
    "mapped-arm-init-timebase": "471c0b16142ef9e218132a71834e9d4422570e734f9164333fde5adc4929a016",
    "mapped-machine-startup": "9c8cc660589edf4c7135d06f2e06f4567d90eb6a39ba3be7be212908ea0cae38",
    "mapped-vm-page-init": "34fbc0b0708a1971179bf7c2daece61a4d415d6898b91f0001f065a3888503da",
    "mapped-vm-page-alloc": "791526031b992f1c940edc256c14d976b02eafeca61bf89ee8fe67f4336f23a9",
    "mapped-vm-bucket-init": "a59f95fa9c109e8dd6760f8bfdea39042328046b59808fa91d404b354ba71871",
    "mapped-pmap-page-array": "25a0aa6c79ee018d4a6ac0a31890c71922294c3595e2056baa50b7dac530e36a",
    "mapped-pmap-first-page": "2730072d6a8539495b5b5bc383277cc9c246f90a2f4b3f71b40cedcb0110862a",
    "mapped-pmap-first-free": "1133bd1c34d40b42cd53c399ba67f0e0bbb56ea3f7f77e3549a5150e7e8956b4",
    "mapped-pmap-batch": "259c409781089f24db4cf3c03dde93eb1829d4079e03f77c1dd6682d852a9cb2",
    "mapped-pmap-return": "62f0f31cd6a476d44a3533a37294946737f5f232bf381af1e24e265527235d1a",
    "mapped-vm-page-return": "419a143d5d80587d3d4c19fb305532302af6efc468369391fa5c3484b793df2b",
    "mapped-zone-bootstrap": "cb975d5ba99562a395cb61c1a657695d1e46a00254e1d443564c8d924da9b4ab",
    "mapped-vm-object-bootstrap": "40cd1bf77e67bd413faf1e5480f8413c8e51a921ff025299644641e94e1079ac",
    "mapped-vm-map-init": "d8dfb0f943edbeae9442f7150931cf6ca7b3e2ac19829fb8a4940673e272a015",
    "mapped-kmem-init": "4a21cee812eeff18955e861e8a1c441fed4153cf21b51a36d26473167c49520f",
    "mapped-kmem-startup": "14a43c6794da5201b6bc835b32ce7f04ea5b1ef1bd5f969f3ab85583da1b001d",
    "mapped-vm-fault-init": "5ccc8edf40d2719d4eedf20302cb27d7157d25d5ba154f2239311dec6ac65f70",
    "mapped-vm-mem-return": "3e2106dffc4adc1556c9afce182c32d5665628d3cbb8b6392cdbee9872cb0195",
    "mapped-vm-zalloc-trace": "eef494f5a2316e9ff487983f5e45611e968d80449cfc0ae6bf65cd88ff96745e",
    "mapped-vm-kalloc-trace": "21007a8a65700f4bc39e47e855c357357eb47158ccac747d117bf156aaee2460",
    "mapped-vm-kalloc-fixed-trace": "758747eca4f4cde5c2d957e3faa84b564fa54368be5c253470f36c107a38f203",
    "mapped-vm-kalloc-zone-trace": "091aa5ea78e90a90ec6e9228d9255df08d3de2c6d0ca67372175dc21705eac91",
    H3_KALLOC_BUDGET_PROFILE: "091aa5ea78e90a90ec6e9228d9255df08d3de2c6d0ca67372175dc21705eac91",
    H3_BOOT_OSLOG_PROFILE: "3227a5bd33a38fc0054885e12a16aa19373c81ed1b76c7af02c89b3bdf7b0629",
    H3_BOOT_MACH_IPC_PROFILE: "7490a867aa9bb1117069cf03212443670b0e4fffa7a5e8c433a2be78f121aeef",
    H3_BOOT_BSD_ENTRY_PROFILE: "b6d7af9551554d674dbe0540f6f37146c5b0c1154f387356c50f082378932c1a",
    H3_BOOT_IOKIT_PROFILE: "e0a91880b7043172e8e90fe5d17de0d00fd2a10b70695d0356b16e7e7255a954",
    H3_BOOT_LIBKERN_PROFILE: "014a16b08bd05cf3fd4a0826e6abc02b0317127986202213c9443942e334f2e4",
    H3_BOOT_POSTMODLOAD_PROFILE: "7723ebe0372ffbf073f75406672f70421b2adef394e99b466cafe641e9714750",
    H3_BOOT_POSTMODLOAD_SCAN_PROFILE: "ce683dd9935433eca8bb7cb9852cd4d78fd5368cf0055f9390700bf20d6dd937",
    H3_BOOT_POSTMODLOAD_ITERATIONS_PROFILE: "7e9a89886d63552cc0661133d08fbd1842dc798a1455311c0e5c070c9f533553",
    H3_BOOT_POSTMODLOAD_VALUES_PROFILE: "25c2e96987d69c3624dc10feb48005887ced45c65b8dd60590722b34db856aa5",
    H3_BOOT_BSD_INIT_PROFILE: "da16ac78660054a285322390597ffb59f1cbe66f5cfa9f7ee22f41ec89dd98fb",
}
H3_PROCESSOR_INIT_KERNEL_SHA256 = "25415a0c6085e89e2eef94eeda06f97fc6ea498b6d36d60eadb972a80e13710f"
H3_STARTUP_INIT_KERNEL_SHA256 = "52e5024330bc17b7d7a214f285506729060369bf3bce786547d4430ff8350410"
H3_EARLY_RTCLOCK_KERNEL_SHA256 = "eab7ecbf7b7cf133808d62b9e035e42a88d3c68d67ad53228c998a783351ace2"
H3_BOOT_CPU_DATA_KERNEL_SHA256 = "27ebcfc8d61bb4a4496f35a80ead02c13d69fbe07f30c4fa23c9ceb465a83451"
H3_CPU_TOPOLOGY_SHA256 = ('0ab8c05f7e8867cafd763e92313c108e91d26e87af32efa0314c36712214a366',
                          '7298c79be138b1c1f196ed8ee2c34e874b767437974672cff3b07ad2dac9ba16')
H3_BOOT_TIMER_KERNEL_SHA256 = "1d14cd9a56521f42d954382518ac0e2914eecfc739df50dd0c1b5a58a465492e"
H3_PLATFORM_EXPERT_KERNEL_SHA256 = "0bc1e3722d8812b11277b66fae8e0eed0476f1aa5b8fcafb27d9276943a2c73c"
H3_ARM_INIT_KERNEL_SHA256 = "8abcbccda52e275a1f36b3c6a291d59f0059447905d60f358939bed65429bbb0"
H3_BOOTSTRAP_MMU_KERNEL_SHA256 = "28f0df632579a702e1c25c9dec9b26dfece854a45eb2858ece81521bc279859a"
H3_BOOTSTRAP_TABLES_KERNEL_SHA256 = "5c85e48e973045b261c7a7bdffc62f3fe557714ac7c426c5d269e1b55c551d5e"
H3_BOOTSTRAP_STACK_KERNEL_SHA256 = "ab0079ee65518c4cdac9a223c246611193ca107d868303f5e48ff4dda864956b"
H3_BOOT_ARGS_KERNEL_SHA256 = "e5296dda1f65274da225bd1dfc3f2f5d306b063da9a2d224c6773707739c48a8"
DARWINBOOT_NATIVE_WINDOW_SHA256 = "2d0ea212902fe60d667e007a6025d08f157c3e80155ef422f681e5355295d03a"
DARWINBOOT_NATIVE_MAPPED_SHA256 = "acaa2c62ea1c2edf25c315d8cdedd6de2178d477a4843a7c9acfee303e069636"


def prepare_h2_volume(work, inputs, expected, report_live_memory):
    driver, kernel, adt = inputs
    if hashlib.sha256(driver.read_bytes()).hexdigest() != expected:
        raise ValueError("DarwinBoot binary does not match the pinned AArch64 RELEASE build")
    staging = work / "ShennongProbe"
    staging.mkdir()
    for name in ("FirmwareBds.c", "FirmwareBds.inf", "FirmwareCheckpoint.c", "FirmwareCheckpoint.inf",
                 "H1Sec.c", "FirmwareHandoff.c"):
        shutil.copyfile(PROBE / name, staging / name)
    inf = staging / "FirmwareBds.inf"
    if report_live_memory:
        for name in ("FirmwareMemory.c", "FirmwareMemory.h"):
            shutil.copyfile(PROBE / name, staging / name)
        replace(inf, "  FirmwareBds.c\n", "  FirmwareBds.c\n  FirmwareMemory.c\n")
        replace(inf, "  HobLib\n", "  HobLib\n  FdtLib\n")
    else:
        replace(inf, "  FirmwareBds.c\n", "  FirmwareBds.c\n  FirmwareHandoff.c\n")
    replace(inf, "  EmbeddedPkg/EmbeddedPkg.dec\n",
            "  EmbeddedPkg/EmbeddedPkg.dec\n  UniXNUPkg/UniXNUPkg.dec\n")
    replace(inf, "  HobLib\n", "  HobLib\n  BaseMemoryLib\n")
    replace(inf, "[Protocols]\n", "[Protocols]\n"
            "  gEfiFirmwareVolume2ProtocolGuid\n  gEfiLoadedImageProtocolGuid\n  gUniXNULoaderProtocolGuid\n")
    files = (
        ("9dc10c51-bd4b-473b-ab00-e2de738340a7", driver, "DarwinBoot.efi", "PE32"),
        ("1bf6d830-ab92-4413-81dc-90ad42f21b4b", kernel, "kernel.macho", "RAW"),
        ("6e6adb59-64e6-47ce-a03b-9702283ac639", adt, "kernel.macho.adt", "RAW"),
    )
    sections = []
    for guid, source, name, kind in files:
        shutil.copyfile(source, staging / name)
        sections.append(f'  FILE FREEFORM = {guid} {{\n'
                        f'    SECTION {kind} = ShennongProbe/{name}\n'
                        f'    SECTION UI = "{name}"\n  }}\n')
    return "".join(sections)


def make_menu_fat(destination):
    env = dict(os.environ, MTOOLSRC="/dev/null", TZ="UTC", SOURCE_DATE_EPOCH="946684800")
    drive = ["-i", str(destination)]
    subprocess.run(["mformat", *drive, "-C", "-f", "1440", "-v", "SHENNONG",
                    "-N", "53484e47", "::"], env=env, check=True)
    subprocess.run(["mmd", *drive, "::EFI", "::EFI/UniXNU"], env=env, check=True)
    subprocess.run(["mcopy", *drive, str(PROBE / "menu-witness.toml"),
                    "::EFI/UniXNU/unixnu.toml"], env=env, check=True)


def prepare_menu_volume(work, app):
    staging = work / "ShennongProbe"
    staging.mkdir()
    for name in ("FirmwareBds.c", "FirmwareBds.inf", "FirmwareMenu.c", "H1Sec.c",
                 "FirmwareCheckpoint.c", "FirmwareCheckpoint.inf"):
        shutil.copyfile(PROBE / name, staging / name)
    inf = staging / "FirmwareBds.inf"
    replace(inf, "  FirmwareBds.c\n", "  FirmwareBds.c\n  FirmwareMenu.c\n")
    replace(inf, "  HobLib\n", "  HobLib\n  BaseMemoryLib\n")
    replace(inf, "[Protocols]\n", "[Protocols]\n"
            "  gEfiFirmwareVolume2ProtocolGuid\n  gEfiLoadedImageProtocolGuid\n"
            "  gEfiDevicePathProtocolGuid\n")

    sections = []
    shutil.copyfile(app, staging / "UniXNU.efi")
    make_menu_fat(staging / "menu-fat.img")
    for guid, name, kind in MENU_WITNESS_FILES:
        sections.append(f"  FILE FREEFORM = {guid} {{\n"
                        f"    SECTION {kind} = ShennongProbe/{name}\n  }}\n")
    return "".join(sections)


def bds_geometry(dtb):
    def cells(node, property_name):
        output = subprocess.check_output(
            ["fdtget", "-t", "x", str(dtb), node, property_name], text=True
        )
        return tuple(int(number, 16) for number in output.split())

    gic = "/soc/interrupt-controller@17100000"
    if (cells("/soc", "ranges") != (0, 0, 0, 0xffffffff)
            or cells(gic, "#redistributor-regions") != (1,)
            or cells("/soc/timer", "interrupts") !=
            (1, 13, 0xff08, 1, 14, 0xff08, 1, 11, 0xff08, 1, 12, 0xff08)):
        raise ValueError("unsupported board GIC or timer bindings")
    distributor, distributor_size, redistributor, redistributor_size = cells(gic, "reg")
    _, stride = cells(gic, "redistributor-stride")
    if (distributor != 0x17100000 or redistributor != 0x17180000
            or distributor_size != 0x10000 or stride < 0x20000
            or stride % 0x10000 or redistributor_size < stride
            or redistributor_size % stride):
        raise ValueError("GIC geometry does not match the pinned board profile")
    return distributor, distributor_size, redistributor, redistributor_size, stride


def configure_board_gic(work, edk, geometry):
    _, _, _, region_size, stride = geometry
    archive_tree(edk, work, "ArmPkg")
    source = work / "ArmPkg/Drivers/ArmGicDxe/GicV3/ArmGicV3Dxe.c"
    source.write_text(source.read_text())  # Normalize the pinned CRLF source in the overlay.
    replace(source, "  do {\n    Status = gCpuArch->SetMemoryAttributes (",
            f"  while (GicCpuRedistributorBase - GicRedistributorBase < {region_size:#x}) {{\n"
            "    Status = gCpuArch->SetMemoryAttributes (")
    text = source.read_text()
    start = text.index("    // Move to the next GIC Redistributor frame.")
    stop = text.index("  // The Redistributor has not been found", start)
    source.write_text(text[:start] +
                      "    if ((TypeRegister & ARM_GICR_TYPER_LAST) != 0) {\n"
                      "      break;\n"
                      "    }\n"
                      f"    GicCpuRedistributorBase += {stride:#x};\n"
                      "  }\n\n" + text[stop:])
    replace(source, "  RegValue = ArmGicV3GetControlSystemRegisterEnable ();",
            "  if (mGicRedistributorBase == 0) {\n    return EFI_NOT_FOUND;\n  }\n\n"
            "  RegValue = ArmGicV3GetControlSystemRegisterEnable ();")


def configure(work, original_checkpoint=False, geometry=None, uefi_app=False,
              h2_files=None, heap_size=HEAP_SIZE, darwinboot_sha256=DARWINBOOT_SHA256,
              fd_size=FD_SIZE, mapped_inputs=False, menu_app=None, report_live_memory=False,
              kalloc_budget_witness=False, normal_fv=None, build_root=None):
    stack_base = FD_BASE + fd_size
    heap_base = stack_base + STACK_SIZE
    board = work / "Platforms/Xiaomi/shennongPkg"
    dsc = board / "shennong-diagnostic.dsc"
    fdf = board / "shennong-diagnostic.fdf"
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
    dsc_components = [DXE_CORE, checkpoint_component]
    fv_components = [DXE_CORE, checkpoint]
    if uefi_app:
        checkpoint_app = PROBE / "FirmwareCheckpoint.inf"
        board_checkpoint = work / "ShennongProbe/FirmwareCheckpoint.inf"
        board_checkpoint.parent.mkdir()
        board_source = board_checkpoint.with_suffix(".c")
        shutil.copyfile(checkpoint_app.with_suffix(".c"), board_source)
        shutil.copyfile(PROBE / "H1Sec.c", board_source.with_name("H1Sec.c"))
        for filename in ("FirmwareApp.c", "FirmwareApp.inf"):
            shutil.copyfile(PROBE / filename, board_source.with_name(filename))
        board_checkpoint.write_text(checkpoint_app.read_text()
            .replace("  HobLib\n", "  HobLib\n  UefiBootServicesTableLib\n")
            .replace("[Depex]\n  TRUE", "[Protocols]\n  gEfiFirmwareVolume2ProtocolGuid\n"
                     "  gEfiLoadedImageProtocolGuid\n  gEfiGraphicsOutputProtocolGuid\n\n"
                     "[Depex]\n  gEfiGraphicsOutputProtocolGuid"))
        gop = "SiliciumPkg/Drivers/SimpleFbDxe/SimpleFbDxe.inf"
        app = "ShennongProbe/FirmwareApp.inf"
        null_pcd = checkpoint_component[len(checkpoint):]
        dsc_components += [gop + null_pcd, app + null_pcd]
        fv_components += [gop, app]
    if geometry and not normal_fv:
        # Schedule the third band before GIC and timer initialization.
        fv_components += [*BDS_DRIVERS, BDS_MODULE]
        bds_component = BDS_MODULE + (
            " {\n    <LibraryClasses>\n"
            "      PcdLib|MdePkg/Library/BasePcdLibNull/BasePcdLibNull.inf\n  }"
        )
        dsc_components += [*BDS_DRIVERS, bds_component]
        base = work / "Silicon/Silicium/SiliciumPkg/SiliciumPkg.dsc.inc"
        replace(base, "gEfiMdeModulePkgTokenSpaceGuid.PcdSupportUpdateCapsuleReset|TRUE",
                "gEfiMdeModulePkgTokenSpaceGuid.PcdSupportUpdateCapsuleReset|FALSE")
    if normal_fv:
        normal_bds, normal_modules = normal_fv
        fv_components = [DXE_CORE, *BDS_DRIVERS, normal_bds, *MENU_DRIVERS, *normal_modules]
        # Use the standard dispatcher with inert platform boot/recovery hooks.
        dsc_components = [
            entry + (
                " {\n    <LibraryClasses>\n"
                "      PlatformBootManagerLib|MdeModulePkg/Library/"
                "PlatformBootManagerLibNull/PlatformBootManagerLibNull.inf\n  }"
                if entry == normal_bds else ""
            ) for entry in fv_components
        ]
    fv_files = ""
    if menu_app:
        fv_files = prepare_menu_volume(work, menu_app)
        fv_components.extend(MENU_DRIVERS)
        dsc_components.extend(MENU_DRIVERS)
    if h2_files:
        fv_files = prepare_h2_volume(work, h2_files, darwinboot_sha256, report_live_memory)
        gop = "SiliciumPkg/Drivers/SimpleFbDxe/SimpleFbDxe.inf"
        fv_components.append(gop)
        dsc_components.append(gop + checkpoint_component[len(checkpoint):])
        if not mapped_inputs:
            fv_components += [ENGLISH_COLLATION, FV_FILESYSTEM]
            dsc_components += [ENGLISH_COLLATION, FV_FILESYSTEM]
    text = dsc.read_text().split("[Components]", 1)[0]
    if "PcdCPUCoresStackBase|0xA760D000" not in text:
        raise ValueError("unexpected shennong DSC stack binding")
    memory_flags = (f" -DFIRMWARE_REPORT_LIVE_MEMORY -DFIRMWARE_FDT_BASE={FDT_WINDOW_BASE:#x}ULL"
                    f" -DFIRMWARE_FDT_END={FDT_WINDOW_END:#x}ULL") if report_live_memory else ""
    reproducible_flags = f" -ffile-prefix-map={build_root}=/src" if build_root else ""
    dsc.write_text(text.replace("PcdCPUCoresStackBase|0xA760D000",
                                f"PcdCPUCoresStackBase|{stack_base:#x}") +
                   "[BuildOptions]\n" +
                   f"  *_CLANGPDB_AARCH64_CC_FLAGS = -DFIRMWARE_IMAGE_BASE={IMAGE_BASE:#x}ULL" +
                   (" -DFIRMWARE_BDS" if geometry else " -DFIRMWARE_UEFI_APP" if uefi_app else "") +
                   (" -DFIRMWARE_H2" if h2_files else "") + memory_flags +
                   (" -DFIRMWARE_MENU_WITNESS" if menu_app else "") +
                   (" -DFIRMWARE_H2_MAPPED_INPUTS" if mapped_inputs else "") +
                   (" -DFIRMWARE_KALLOC_BUDGET_WITNESS" if kalloc_budget_witness else "") + reproducible_flags + "\n\n" +
                   "[Components]\n" + "".join(f"  {entry}\n" for entry in dsc_components))

    text = fdf.read_text()
    start = text.index("  APRIORI DXE {")
    end = text.index("[FV.FVMAIN_COMPACT]", start)
    apriori = ""
    if normal_fv:
        apriori = f"  APRIORI DXE {{\n    INF {PCD_DRIVER}\n  }}\n\n"
    elif geometry:
        # PcdDxe inherits a dependency on the PCD protocol it installs.
        # Dispatch it immediately after the checkpoint to break that cycle.
        apriori = f"  APRIORI DXE {{\n    INF {checkpoint}\n    INF {PCD_DRIVER}\n  }}\n\n"
    fdf.write_text(text[:start] + apriori + "".join(f"  INF {entry}\n" for entry in fv_components)
                   + fv_files + "\n" + text[end:])

    map_path = board / "Library/MemoryMapLib/MemoryMapLib.c"
    rows = (
        ("ImageHeader", IMAGE_BASE, FD_OFFSET, "AddMem, SYS_MEM, SYS_MEM_CAP, BsData, WRITE_BACK_XN"),
        ("UEFI_FD", FD_BASE, fd_size, "AddMem, SYS_MEM, SYS_MEM_CAP, BsData, WRITE_BACK"),
        ("UEFI_Stack", stack_base, STACK_SIZE, "AddMem, SYS_MEM, SYS_MEM_CAP, BsData, WRITE_BACK_XN"),
        ("DXE_Heap", heap_base, heap_size, "AddMem, SYS_MEM, SYS_MEM_CAP, Conv, WRITE_BACK_XN"),
        ("FdtWindow", FDT_WINDOW_BASE, FDT_WINDOW_END - FDT_WINDOW_BASE,
         "NoHob, MEM_RES, SYS_MEM_CAP, Reserv, WRITE_BACK_XN"),
        # Verified existing splash reservation. The marker checks the live FDT.
        ("Display_Reserved", 0xfc400000, 0x02b00000, "AddMem, MEM_RES, SYS_MEM_CAP, Reserv, WRITE_THROUGH_XN"),
    )
    if geometry:
        distributor, distributor_size, redistributor, redistributor_size, _ = geometry
        attributes = "AddDev, MMAP_IO, UNCACHEABLE, MmIO, NS_DEVICE"
        rows += (
            ("GICD", distributor, distributor_size, attributes),
            ("GICR", redistributor, redistributor_size, attributes),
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

    if normal_fv:
        return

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


def build_shim(out, image_size=IMAGE_SIZE, *, payload_bytes=None):
    payload_flags = []
    if payload_bytes is not None:
        if not (0 < payload_bytes <= FDT_WINDOW_END - FDT_WINDOW_BASE - 40
                and payload_bytes % 512 == 0 and IMAGE_BASE + image_size <= FDT_WINDOW_BASE):
            raise ValueError("FAT payload cannot fit the mapped handoff window")
        payload_flags = [f"-DH1_PAYLOAD_BYTES={payload_bytes}",
                         f"-DFDT_WINDOW_BASE={FDT_WINDOW_BASE:#x}",
                         f"-DFDT_WINDOW_END={FDT_WINDOW_END:#x}"]
    link = out / "shim.ld"
    link.write_text("ENTRY(FirmwareEntry)\n"
                    "SECTIONS { . = 0; .text : { *(.text.entry) *(.text*) *(.rodata*) } }\n")
    defines = {
        "IMAGE_BASE": IMAGE_BASE,
        "IMAGE_SIZE": image_size,
        "FD_BASE": FD_BASE,
        "FDT_WINDOW_BASE": FDT_WINDOW_BASE,
        "FDT_WINDOW_END": FDT_WINDOW_END,
    }
    flags = ["--target=aarch64-none-elf", "-ffreestanding", "-fno-stack-protector",
             "-fno-vectorize", "-fno-slp-vectorize", "-mgeneral-regs-only", "-Os", "-Werror"]
    subprocess.run(["clang", *flags, *(f"-D{k}={v:#x}" for k, v in defines.items()),
                    "-c", str(PROBE / "FirmwareEntry.S"), "-o", "entry.o"], cwd=out, check=True)
    subprocess.run(["clang", *flags, "-DH1_FIRMWARE_MARKER", *payload_flags,
                    "-c", str(PROBE / "H1Sec.c"), "-o", "marker.o"], cwd=out, check=True)
    subprocess.run(["ld.lld", "-T", str(link), "entry.o", "marker.o", "-o", "shim.elf"], cwd=out, check=True)
    subprocess.run(["llvm-objcopy", "-O", "binary", "shim.elf", "shim.bin"], cwd=out, check=True)
    shim = (out / "shim.bin").read_bytes()
    if (not 64 < len(shim) < FD_OFFSET or shim[56:60] != b"ARM\x64"
            or struct.unpack_from("<Q", shim, 16)[0] != image_size):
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
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--uefi-app", action="store_true",
                         help="boot an embedded UEFI application on the existing framebuffer")
    profile.add_argument("--board-bds", action="store_true",
                        help="build an isolated board BDS checkpoint with RAM-only variables")
    profile.add_argument("--menu-witness", type=Path, metavar="UNIXNU_EFI",
                         help="build board BDS with the pinned UniXNU application and read-only RAM menu")
    profile.add_argument("--original-checkpoint", action="store_true",
                        help="reproduce the first board test with its PCD dependency")
    parser.add_argument("--h2-inputs", nargs=3, type=Path, metavar=("DARWINBOOT", "KERNEL", "ADT"),
                        help="add the pinned DarwinBoot, Mach-O and ADT to a board BDS build")
    h2_profile = parser.add_mutually_exclusive_group()
    h2_profile.add_argument("--h2-transition-trace", action="store_true",
                            help="require the pinned shennong DarwinBoot transition-trace build")
    h2_profile.add_argument("--h2-sctlr-checkpoint", action="store_true",
                            help="require the pinned DarwinBoot build with a pre-TLBI stripe")
    h2_profile.add_argument("--h2-sctlr-roundtrip", action="store_true",
                            help="require the pinned DarwinBoot build with a register-only SCTLR check")
    h2_profile.add_argument("--h2-mmu-entry-control", action="store_true",
                            help="require the diagnostic-only DarwinBoot and Mach-O/ADT pair")
    h2_profile.add_argument("--h2-native-entry", choices=H2_NATIVE_HEAP_SIZE,
                            help="pack the pinned source XNU checkpoint and select its memory/input policy")
    parser.add_argument("--report-live-memory", action="store_true",
                        help="inspect ABL's live FDT from UEFI BDS and halt before XNU")
    args = parser.parse_args()
    if args.h2_native_entry in (H3_SOURCE_BOARD_PROFILE, H3_SOURCE_CLOCK_PROFILE):
        parser.error("retired shennong source kernel: fixed BCM2837 panic-log mapping; use source-kernel-dt-panic")

    if args.report_live_memory and args.h2_native_entry != "mapped-arm-init-timebase":
        parser.error("--report-live-memory requires --h2-native-entry mapped-arm-init-timebase")
    if args.firmware_source and args.unixnu_source is None:
        parser.error("--firmware-source requires --unixnu-source")
    if (args.board_bds or args.uefi_app or args.menu_witness) and not args.firmware_source:
        parser.error("the selected profile requires --firmware-source")
    if args.h2_inputs and not args.board_bds:
        parser.error("--h2-inputs requires --board-bds")
    if (args.h2_transition_trace or args.h2_sctlr_checkpoint or args.h2_sctlr_roundtrip
            or args.h2_mmu_entry_control or args.h2_native_entry) and not args.h2_inputs:
        parser.error("DarwinBoot trace profiles require --h2-inputs")
    if args.menu_witness:
        if hashlib.sha256(args.menu_witness.read_bytes()).hexdigest() != MENU_APP_SHA256:
            parser.error("--menu-witness requires the reviewed UniXNU.efi input")
        if any(shutil.which(tool) is None for tool in ("mformat", "mmd", "mcopy")):
            parser.error("--menu-witness requires mformat, mmd and mcopy")
    darwinboot_sha256 = DARWINBOOT_SHA256
    if args.h2_transition_trace:
        darwinboot_sha256 = DARWINBOOT_TRANSITION_SHA256
    elif args.h2_sctlr_checkpoint:
        darwinboot_sha256 = DARWINBOOT_SCTLR_CHECKPOINT_SHA256
    elif args.h2_sctlr_roundtrip:
        darwinboot_sha256 = DARWINBOOT_SCTLR_ROUNDTRIP_SHA256
    elif args.h2_mmu_entry_control:
        fixture_digests = tuple(hashlib.sha256(path.read_bytes()).hexdigest() for path in args.h2_inputs[1:])
        if fixture_digests != H2_MMU_ENTRY_FIXTURE_SHA256:
            parser.error("--h2-mmu-entry-control requires the pinned synthetic Mach-O and ADT")
        darwinboot_sha256 = DARWINBOOT_MMU_ENTRY_SHA256
    elif args.h2_native_entry:
        fixture_digests = tuple(hashlib.sha256(path.read_bytes()).hexdigest() for path in args.h2_inputs[1:])
        kernel_sha256 = {
            "mapped-boot-args": H3_BOOT_ARGS_KERNEL_SHA256,
            "mapped-bootstrap-stack": H3_BOOTSTRAP_STACK_KERNEL_SHA256,
            "mapped-bootstrap-tables": H3_BOOTSTRAP_TABLES_KERNEL_SHA256,
            "mapped-bootstrap-mmu": H3_BOOTSTRAP_MMU_KERNEL_SHA256,
            "mapped-arm-init": H3_ARM_INIT_KERNEL_SHA256,
            "mapped-platform-expert": H3_PLATFORM_EXPERT_KERNEL_SHA256,
            "mapped-boot-timer": H3_BOOT_TIMER_KERNEL_SHA256,
        }.get(args.h2_native_entry, H2_NATIVE_KERNEL_SHA256)
        expected = (kernel_sha256, H2_MMU_ENTRY_FIXTURE_SHA256[1])
        if args.h2_native_entry == "mapped-cpu-topology":
            expected = H3_CPU_TOPOLOGY_SHA256
        elif args.h2_native_entry == "mapped-boot-cpu-data":
            expected = (H3_BOOT_CPU_DATA_KERNEL_SHA256, H3_CPU_TOPOLOGY_SHA256[1])
        elif args.h2_native_entry == "mapped-early-rtclock":
            expected = (H3_EARLY_RTCLOCK_KERNEL_SHA256, H3_CPU_TOPOLOGY_SHA256[1])
        elif args.h2_native_entry == "mapped-startup-init":
            expected = (H3_STARTUP_INIT_KERNEL_SHA256, H3_CPU_TOPOLOGY_SHA256[1])
        elif args.h2_native_entry == "mapped-processor-init":
            expected = (H3_PROCESSOR_INIT_KERNEL_SHA256, H3_CPU_TOPOLOGY_SHA256[1])
        elif args.h2_native_entry in H3_VM_KERNEL_SHA256:
            # Only the private one-run seed bytes may vary in this fixture.
            adt = args.h2_inputs[2].read_bytes()
            tag = struct.pack("<32sI", b"random-seed", 64)
            if adt.count(tag) != 1:
                parser.error("VM bootstrap ADT requires one 64-byte random seed")
            seed_start = adt.index(tag) + len(tag)
            seed_end = seed_start + 64
            seed = adt[seed_start:seed_end]
            if len(seed) != 64 or not any(seed):
                parser.error("VM bootstrap ADT seed must be complete and nonzero")
            normalized = adt[:seed_start] + bytes(64) + adt[seed_end:]
            fixture_digests = (fixture_digests[0], hashlib.sha256(normalized).hexdigest())
            adt_shape_sha256 = {
                "mapped-vm-protection": H3_VM_PROTECTION_ADT_SHAPE_SHA256,
                "mapped-vm-ttbr": H3_VM_PROTECTION_ADT_SHAPE_SHA256,
                "mapped-vm-active": H3_VM_PROTECTION_ADT_SHAPE_SHA256,
                "mapped-vm-return": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-arm-init-console": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-arm-init-kprintf": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-arm-init-video": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-arm-init-text": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-arm-init-timebase": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-machine-startup": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-page-init": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-page-alloc": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-bucket-init": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-pmap-page-array": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-pmap-first-page": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-pmap-first-free": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-pmap-batch": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-pmap-return": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-page-return": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-zone-bootstrap": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-object-bootstrap": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-map-init": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-kmem-init": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-kmem-startup": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-fault-init": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-mem-return": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-zalloc-trace": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-kalloc-trace": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-kalloc-fixed-trace": H3_VM_RETURN_ADT_SHAPE_SHA256,
                "mapped-vm-kalloc-zone-trace": H3_VM_RETURN_ADT_SHAPE_SHA256,
                H3_KALLOC_BUDGET_PROFILE: H3_VM_RETURN_ADT_SHAPE_SHA256,
                H3_BOOT_OSLOG_PROFILE: H3_VM_RETURN_ADT_SHAPE_SHA256,
                H3_BOOT_MACH_IPC_PROFILE: H3_VM_RETURN_ADT_SHAPE_SHA256,
                **dict.fromkeys(H3_CONTINUOUS_PROFILES,
                                "04db4245c8e71560084c284554fc9899bf69f71736bbe3c8a9d3539b4164f6e3"),
            }.get(args.h2_native_entry, H3_VM_BOOTSTRAP_ADT_SHAPE_SHA256)
            expected = (H3_VM_KERNEL_SHA256[args.h2_native_entry], adt_shape_sha256)
        if fixture_digests != expected:
            parser.error("--h2-native-entry requires the pinned source XNU checkpoint and ADT")
        darwinboot_sha256 = DARWINBOOT_NATIVE_MAPPED_SHA256
        if args.h2_native_entry == "initial":
            darwinboot_sha256 = DARWINBOOT_MMU_ENTRY_SHA256
        elif args.h2_native_entry == "window":
            darwinboot_sha256 = DARWINBOOT_NATIVE_WINDOW_SHA256
    packing = runpy.run_path(str(ROOT / "scripts/build-h1-sec.py"))
    dtb = args.dtb.read_bytes()
    allowed_dtb_digests = {packing["STOCK_DTB_SHA256"]}
    if args.h2_native_entry in ("mapped-pmap-page-array", "mapped-pmap-first-page", "mapped-pmap-first-free", "mapped-pmap-batch", "mapped-pmap-return", "mapped-vm-page-return", "mapped-zone-bootstrap", "mapped-vm-object-bootstrap", "mapped-vm-map-init", "mapped-kmem-init", "mapped-kmem-startup", "mapped-vm-fault-init", "mapped-vm-mem-return", "mapped-vm-zalloc-trace", "mapped-vm-kalloc-trace", "mapped-vm-kalloc-fixed-trace", "mapped-vm-kalloc-zone-trace", H3_KALLOC_BUDGET_PROFILE, H3_BOOT_OSLOG_PROFILE, H3_BOOT_MACH_IPC_PROFILE):
        allowed_dtb_digests.add(packing["OS4_STOCK_DTB_SHA256"])
    if args.h2_native_entry in H3_CONTINUOUS_PROFILES:
        allowed_dtb_digests = {packing["OS4_STOCK_DTB_SHA256"]}
    if hashlib.sha256(dtb).hexdigest() not in allowed_dtb_digests:
        raise ValueError("unexpected stock merged FDT for this firmware profile")
    # The sparse-window diagnostic needs a 32 MiB relocation head plus DXE
    # allocations. Keep this candidate smaller than the black-screen 48 MiB
    # heap build while retaining room for the pinned loader's allocation.
    heap_size = H2_HEAP_SIZE if args.h2_inputs else HEAP_SIZE
    fd_size = FD_SIZE
    if args.h2_native_entry:
        fd_size = H2_NATIVE_FD_SIZE
        heap_size = H2_NATIVE_HEAP_SIZE[args.h2_native_entry]
    if args.menu_witness:
        fd_size = H2_NATIVE_FD_SIZE
        heap_size = H2_NATIVE_HEAP_SIZE["mapped"]
    image_size = FD_OFFSET + fd_size + STACK_SIZE + heap_size
    if IMAGE_BASE + image_size > FDT_WINDOW_BASE or FDT_WINDOW_END - FDT_WINDOW_BASE < 0x200000:
        raise ValueError("firmware Image intersects the FDT window")
    if args.h2_native_entry or args.menu_witness:
        auditor = runpy.run_path(str(ROOT / "scripts/audit-fd-overlap.py"))
        regions, _ = auditor["static_regions"](args.dtb)
        for name, start, end in regions:
            if max(IMAGE_BASE, start) < min(IMAGE_BASE + image_size, end):
                raise ValueError(f"firmware Image intersects {name}")
    geometry = bds_geometry(args.dtb) if args.board_bds or args.menu_witness else None
    out = args.out.resolve()
    out.mkdir(mode=0o700)
    shim = build_shim(out, image_size)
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
        if geometry:
            configure_board_gic(work, edk, geometry)
            packages.append(work)
        if args.uefi_app:
            packages.append(work)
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
                   "-D", f"FD_SIZE={fd_size:#x}", "-D", f"FD_BLOCKS={fd_size // 4096:#x}",
                   "-y", "board-build-report.txt", "-Y", "LIBRARY", "-Y", "PCD",
                   "-Y", "FLASH", "-Y", "DEPEX"]
    configure(work, args.original_checkpoint, geometry, args.uefi_app, args.h2_inputs,
              heap_size, darwinboot_sha256, fd_size, args.h2_native_entry in H2_NATIVE_MAPPED_PROFILES,
              args.menu_witness, args.report_live_memory,
              kalloc_budget_witness=args.h2_native_entry in (H3_KALLOC_BUDGET_PROFILE, H3_BOOT_OSLOG_PROFILE, H3_BOOT_MACH_IPC_PROFILE, *H3_CONTINUOUS_PROFILES))
    with (out / "build.log").open("w") as log:
        subprocess.run(command, cwd=work, env=env, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    build_dir = work / "Build/shennongPkg/RELEASE_CLANGPDB"
    if not (args.original_checkpoint or args.uefi_app):
        checkpoint_depex = (build_dir / "AARCH64/ShennongProbe/FirmwareCheckpoint/"
                             "OUTPUT/FirmwareCheckpoint.depex").read_bytes()
        # PI dependency opcodes TRUE (0x06), END (0x08).
        if checkpoint_depex != bytes((0x06, 0x08)):
            raise ValueError(f"DXE marker unexpectedly depends on a protocol: {checkpoint_depex.hex()}")
    if geometry:
        bds_depex = (build_dir / "AARCH64/ShennongProbe/FirmwareBds/"
                     "OUTPUT/FirmwareBds.depex").read_bytes()
        if bds_depex != bytes((0x06, 0x08)):
            raise ValueError(f"unexpected board BDS dependency: {bds_depex.hex()}")
    fd_path = build_dir / "FV/SILICIUM_UEFI.fd"
    fd = fd_path.read_bytes()
    if len(fd) != fd_size or fd[40:44] != b"_FVH":
        raise ValueError("unexpected firmware volume header or length")
    image = (shim.ljust(FD_OFFSET, b"\0") + fd).ljust(image_size, b"\0")
    result = packing["pack"](image, dtb, args.reference_v0.read_bytes())
    (out / "Image").write_bytes(image)
    suffix = "h2" if args.h2_inputs else "bds" if geometry else "app" if args.uefi_app else "h1"
    if args.menu_witness:
        suffix = "menu"
    if args.report_live_memory:
        suffix = "live-memory"
    path = out / f"shennong-unixnu-uefi-{suffix}.img"
    path.write_bytes(result)
    print(f"Firmware volume at {FD_BASE:#x}, Image length {len(image)}, v0 length {len(result)}")
    print(f"{path}: SHA-256 {hashlib.sha256(result).hexdigest()}")


if __name__ == "__main__":
    main()
