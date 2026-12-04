#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Add the bounded shennong entry checkpoint to the pinned source XNU build."""
import argparse
from pathlib import Path
import hashlib
import json
import runpy
import secrets
import struct
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("kernel", type=Path, help="pinned source-built ARM64 Mach-O")
modes = parser.add_mutually_exclusive_group()
modes.add_argument("--boot-args", action="store_true",
                    help="run the original XNU vector setup and boot_args loads before halting")
modes.add_argument("--bootstrap-stack", action="store_true",
                   help="set and read back both original stack pointers before clearing tables")
modes.add_argument("--bootstrap-tables", action="store_true",
                   help="build and read back bounded native tables before programming the MMU")
modes.add_argument("--bootstrap-mmu", action="store_true",
                   help="run the native MMU switch and verify execution at both aliases")
modes.add_argument("--arm-init", action="store_true",
                   help="follow the native MMU path into the original arm_init stack prologue")
modes.add_argument("--platform-expert", action="store_true",
                   help="verify the original boot argument copy and early Platform Expert")
modes.add_argument("--boot-timer", action="store_true",
                   help="run the native timer event setup with the measured ARM timebase")
modes.add_argument("--cpu-topology", type=Path, metavar="STOCK_FDT",
                   help="verify native XNU topology parsing for the measured shennong boot core")
modes.add_argument("--boot-cpu-data", type=Path, metavar="STOCK_FDT",
                   help="verify native boot CPU data and current-thread setup")
modes.add_argument("--early-rtclock", type=Path, metavar="STOCK_FDT",
                   help="verify native early rtclock initialization and time conversion")
modes.add_argument("--startup-init", type=Path, metavar="STOCK_FDT",
                   help="verify native startup entries through locks and the long-term timer queue")
modes.add_argument("--processor-init", type=Path, metavar="STOCK_FDT",
                   help="verify native boot-CPU and boot processor-set initialization")
modes.add_argument("--vm-bootstrap", type=Path, metavar="STOCK_FDT",
                   help="verify the first two native VM bootstrap table allocations")
modes.add_argument("--vm-mappings", type=Path, metavar="STOCK_FDT",
                   help="bound the native VM memory limit and verify the first L1 table expansion")
modes.add_argument("--vm-segments", type=Path, metavar="STOCK_FDT",
                   help="verify native Mach-O segment reads before arm_vm_prot_init")
modes.add_argument("--vm-protection", type=Path, metavar="STOCK_FDT",
                   help="verify native segment protection descriptors before activating the tables")
modes.add_argument("--vm-ttbr", type=Path, metavar="STOCK_FDT",
                   help="verify the native TTBR replacement and execution on the new tables")
modes.add_argument("--vm-active", type=Path, metavar="STOCK_FDT",
                   help="verify native page-table pointers through the active physical aperture")
modes.add_argument("--vm-return", type=Path, metavar="STOCK_FDT",
                   help="verify native arm_vm_init return after bounded pmap and L3 table allocation")
modes.add_argument("--arm-init-console", type=Path, metavar="STOCK_FDT",
                   help="verify native arm_init reaches early kprintf startup with no UART")
modes.add_argument("--arm-init-kprintf", type=Path, metavar="STOCK_FDT",
                   help="verify native kprintf and serial selection before platform video setup")
modes.add_argument("--arm-init-video", type=Path, metavar="STOCK_FDT",
                   help="verify native framebuffer console setup without the BCM2837 panic log")
modes.add_argument("--arm-init-text", type=Path, metavar="STOCK_FDT",
                   help="verify bounded text output through the native early XNU console")
modes.add_argument("--arm-init-timebase", type=Path, metavar="STOCK_FDT",
                   help="verify native boot CPU idle state and masked architectural timer setup")
modes.add_argument("--machine-startup", type=Path, metavar="STOCK_FDT",
                   help="run native machine_startup and machine_conf with the bounded boot core")
modes.add_argument("--vm-page-init", type=Path, metavar="STOCK_FDT",
                   help="run native kernel_bootstrap through VM metadata setup before PMAP_STEAL")
modes.add_argument("--vm-page-alloc", type=Path, metavar="STOCK_FDT",
                   help="verify native PMAP_STEAL and the first VM bucket and lock mappings")
modes.add_argument("--vm-bucket-init", type=Path, metavar="STOCK_FDT",
                   help="verify native bucket, spinlock and tag bitmap initialization before pmap_startup")
modes.add_argument("--pmap-page-array", type=Path, metavar="STOCK_FDT",
                   help="verify native pmap_startup resident-page allocation before free-page enumeration")
modes.add_argument("--pmap-first-page", type=Path, metavar="STOCK_FDT",
                   help="verify the first physical page and native Low Globals publication")
modes.add_argument("--pmap-first-free", type=Path, metavar="STOCK_FDT",
                   help="verify the native initialization and startup enqueue of the first free page")
modes.add_argument("--pmap-batch", type=Path, metavar="STOCK_FDT",
                   help="verify a bounded 256-page native pmap_startup batch and free queues")
modes.add_argument("--pmap-return", type=Path, metavar="STOCK_FDT",
                   help="verify native pmap_startup returns with loader-owned RAM")
modes.add_argument("--vm-page-return", type=Path, metavar="STOCK_FDT",
                   help="verify native vm_page_bootstrap return and the initial wired-page count")
modes.add_argument("--zone-bootstrap", type=Path, metavar="STOCK_FDT",
                   help="verify native zone_bootstrap and the expand/trim thread-call records")
modes.add_argument("--vm-object-bootstrap", type=Path, metavar="STOCK_FDT",
                   help="verify native vm_object_bootstrap and its static objects before retiring pages")
modes.add_argument("--vm-map-init", type=Path, metavar="STOCK_FDT",
                   help="verify native vm_map_init publishes its early zones before kmem_init")
modes.add_argument("--kmem-init", type=Path, metavar="STOCK_FDT",
                   help="verify native kmem_init returns with kernel_map in its early zone")
modes.add_argument("--kmem-startup", type=Path, metavar="STOCK_FDT",
                   help="verify the native STARTUP_SUB_KMEM phase before vm_fault_init")
modes.add_argument("--vm-fault-init", type=Path, metavar="STOCK_FDT",
                   help="verify native vm_fault_init returns with a bounded throttle threshold")
modes.add_argument("--vm-mem-return", type=Path, metavar="STOCK_FDT",
                   help="verify ZALLOC and the full vm_mem_bootstrap caller return in one boot")
modes.add_argument("--vm-zalloc-trace", type=Path, metavar="STOCK_FDT",
                   help="trace native ZALLOC callback progress and VM bootstrap return")
modes.add_argument("--vm-kalloc-trace", type=Path, metavar="STOCK_FDT",
                   help="trace native kalloc_init heap, scratch allocation and type setup")
modes.add_argument("--vm-kalloc-fixed-trace", type=Path, metavar="STOCK_FDT",
                   help="trace fixed-size kalloc views and their Mach-O parsing")
modes.add_argument("--vm-kalloc-zone-trace", type=Path, metavar="STOCK_FDT",
                   help="trace native fixed-size kalloc zone creation and assertions")
modes.add_argument("--boot-oslog", type=Path, metavar="STOCK_FDT",
                   help="trace native kernel_bootstrap through the OSLOG startup phase")
modes.add_argument("--boot-mach-ipc", type=Path, metavar="STOCK_FDT",
                   help="trace early native kernel_bootstrap through Mach IPC startup without enabling interrupts")
modes.add_argument("--boot-bsd-entry", type=Path, metavar="OS4_STOCK_FDT",
                   help="follow native XNU startup to the bsd_init entry boundary")
trace = parser.add_mutually_exclusive_group()
trace.add_argument("--trace-iokit", action="store_true",
                   help="add I/O Kit substage markers to the continuous BSD-entry boot")
trace.add_argument("--trace-libkern", action="store_true",
                   help="trace libkern metaclass setup and constructor execution")
trace.add_argument("--trace-postmodload", action="store_true",
                   help="trace libkern registration through I/O Kit and BSD entry")
trace.add_argument("--trace-postmodload-scan", action="store_true",
                   help="trace the native postModLoad duplicate scan and lock transitions")
trace.add_argument("--trace-postmodload-iterations", action="store_true",
                   help="trace individual class-scan iterations and native registration")
trace.add_argument("--trace-postmodload-values", action="store_true",
                   help="record the native class count and latest scan indices")
trace.add_argument("--trace-boot-failure", action="store_true",
                   help="capture a native synchronous exception or panic without drawing inside the class scan")
trace.add_argument("--trace-panic-frame", action="store_true",
                   help="render the first native 64-bit fatal exception frame in full-size blocks")
parser.add_argument("--run-bsd", action="store_true",
                    help="run native BSD initialization up to the root-device lookup")
parser.add_argument("--unixnu-source", type=Path, help="pinned UniXNU source for --boot-bsd-entry")
parser.add_argument("output", type=Path, help="new output directory")
args = parser.parse_args()
trace_failure = args.trace_boot_failure or args.trace_panic_frame
trace_postmodload = (args.trace_postmodload or args.trace_postmodload_scan
                     or args.trace_postmodload_iterations or args.trace_postmodload_values
                     or trace_failure)
scan_iteration_first_tile = 832
scan_iteration_stride = 8
scan_individual_iterations = 8
scan_value_first_tile = 832
startup_fdt = args.startup_init or args.processor_init
continuous = args.boot_bsd_entry is not None
if args.run_bsd and not (continuous and (args.trace_postmodload_values or trace_failure)):
    parser.error("--run-bsd requires --boot-bsd-entry and a compatible trace option")
if trace_failure and not args.run_bsd:
    parser.error("failure capture requires --run-bsd")
failure_sites = (
    (0xfffffff0074155b0, 0xd5385201, "boot_sync_exception"),
    (0xfffffff0079d4cfc, 0xd10083ff, "boot_panic"),
)
# Pinned Mach-O: the first successful panic-state exchange falls through
# this CBNZ. The failed exchange retries and the already-recorded path
# enters the native diagnostic without crossing this instruction.
panic_frame_site = (0xfffffff0079e0f28, 0x35ffffaa, "boot_panic_frame")
panic_frame_rows = ("esr", "pc_high", "pc_low", "lr_high", "lr_low",
                    "far_high", "far_low", "reason_low")
failure_tiles = {
    "exception_seen": 824,
    "panic_seen": 825,
    "exception_esr": 833,
    "exception_elr_low": 834,
    "exception_far_low": 835,
    "panic_return_address_low": 836,
}
stop_sites = {"bsd_before_root", "bsd_before_mount"} if args.run_bsd else {"bsd_entry"}
if continuous != (args.unixnu_source is not None):
    parser.error("--boot-bsd-entry requires --unixnu-source and vice versa")
if (args.trace_iokit or args.trace_libkern or trace_postmodload) and not continuous:
    parser.error("the continuous trace options require --boot-bsd-entry")
boot_mach_ipc = args.boot_mach_ipc is not None or continuous
boot_oslog_fdt = args.boot_oslog or args.boot_mach_ipc or args.boot_bsd_entry
zalloc_fdt = (args.vm_zalloc_trace or args.vm_kalloc_trace or
              args.vm_kalloc_fixed_trace or args.vm_kalloc_zone_trace or boot_oslog_fdt)
vm_mem_fdt = args.vm_mem_return or zalloc_fdt
vm_fault_fdt = args.vm_fault_init or vm_mem_fdt
kmem_startup_fdt = args.kmem_startup or vm_fault_fdt
kmem_init_fdt = args.kmem_init or kmem_startup_fdt
vm_map_init_fdt = args.vm_map_init or kmem_init_fdt
vm_object_bootstrap_fdt = args.vm_object_bootstrap or vm_map_init_fdt
zone_bootstrap_fdt = args.zone_bootstrap or vm_object_bootstrap_fdt
vm_page_return_fdt = args.vm_page_return or zone_bootstrap_fdt
pmap_return_fdt = args.pmap_return or vm_page_return_fdt
pmap_first_free_fdt = args.pmap_first_free or args.pmap_batch or pmap_return_fdt
pmap_first_page_fdt = args.pmap_first_page or pmap_first_free_fdt
pmap_array_fdt = args.pmap_page_array or pmap_first_page_fdt
vm_bucket_init_fdt = args.vm_bucket_init or pmap_array_fdt
vm_page_alloc_fdt = args.vm_page_alloc or vm_bucket_init_fdt
vm_page_init_fdt = args.vm_page_init or vm_page_alloc_fdt
machine_startup_fdt = args.machine_startup or vm_page_init_fdt
arm_init_timebase = args.arm_init_timebase or machine_startup_fdt
arm_init_video = args.arm_init_video or args.arm_init_text or arm_init_timebase
arm_init_kprintf = args.arm_init_kprintf or arm_init_video
arm_init_console = args.arm_init_console or arm_init_kprintf
vm_return = args.vm_return or arm_init_console
vm_active = args.vm_active or vm_return
vm_ttbr = args.vm_ttbr or vm_active
vm_protection = args.vm_protection or vm_ttbr
vm_mappings = args.vm_mappings or args.vm_segments or vm_protection
vm_fdt = args.vm_bootstrap or vm_mappings
continue_after_rtclock = startup_fdt is not None or vm_fdt is not None
stock_cpu_fdt = args.cpu_topology or args.boot_cpu_data or args.early_rtclock or startup_fdt or vm_fdt
check_rtclock = args.early_rtclock is not None or continue_after_rtclock
check_boot_cpu_data = args.boot_cpu_data is not None or check_rtclock
check_timer = args.boot_timer or stock_cpu_fdt is not None
check_platform_expert = args.platform_expert or check_timer
check_arm_init = args.arm_init or check_platform_expert
check_mmu = args.bootstrap_mmu or check_arm_init
check_tables = args.bootstrap_tables or check_mmu
check_stack = args.bootstrap_stack or check_tables
check_boot_args = args.boot_args or check_stack
kernel = args.kernel
out = args.output
binary = kernel.read_bytes()
if hashlib.sha256(binary).hexdigest() != "9a721bf61a69866fbebe163429f8c49c999f1603cc9d3f370553420f471c02d1":
    parser.error("unexpected source XNU SHA-256")
adt = None
adt_size = 656
adt_children = 1
boot_affinity = None
if stock_cpu_fdt is not None:
    stock_digest = "f7786201dc7e33ff318f7803bf448e999b1a7bf55e390af70cb76f4202581403"
    allowed_stock_digests = {stock_digest}
    if pmap_first_page_fdt is not None:
        packing = runpy.run_path(str(Path(__file__).with_name("build-h1-sec.py")))
        allowed_stock_digests.add(packing["OS4_STOCK_DTB_SHA256"])
    if continuous:
        allowed_stock_digests = {packing["OS4_STOCK_DTB_SHA256"]}
    stock_fdt = stock_cpu_fdt.read_bytes()
    if hashlib.sha256(stock_fdt).hexdigest() not in allowed_stock_digests:
        parser.error("unexpected stock shennong FDT SHA-256")

    def fdt_cells(node, prop):
        return [int(cell, 16) for cell in subprocess.check_output(
            ["fdtget", "-t", "x", stock_cpu_fdt, node, prop], text=True).split()]

    # MPIDR from the 2026-11-29 WFE device witness. Keep Aff3 and Aff2
    # in the comparison, even though this XNU's lookup uses Aff1/Aff0.
    mpidr_affinity_mask = 0xff00ffffff
    boot_affinity = 0x0000000081000000 & mpidr_affinity_mask
    if (fdt_cells("/cpus", "#address-cells"), fdt_cells("/cpus", "#size-cells")) != ([2], [0]):
        parser.error("unexpected stock FDT CPU address format")
    matching = []
    for name in subprocess.check_output(["fdtget", "-l", stock_cpu_fdt, "/cpus"], text=True).splitlines():
        if name.startswith("cpu@"):
            high, low = fdt_cells(f"/cpus/{name}", "reg")
            if (high << 32 | low) == boot_affinity:
                matching.append(name)
    if len(matching) != 1 or boot_affinity > 0xffff:
        parser.error("measured boot affinity must match one representable stock CPU")
    node = runpy.run_path(str(Path(__file__).with_name("build-shennong-h2-fixture.py")))["adt_node"]
    chosen_properties = [("darwinboot-memory-excluded", bytes(32 * 16))]
    if vm_fdt is not None:
        # The bounded RAM diagnostic consumes a fresh seed at arm_vm_init.
        chosen_properties.append(("random-seed", secrets.token_bytes(64)))
    # Native arm_vm_prot_init looks up chosen/memory-map. This RAM fixture
    # carries no TrustCache or AuxKC, so supply an empty container.
    chosen_children = [node("memory-map")] if vm_protection is not None else []
    if continuous:
        source = args.unixnu_source.resolve()
        revision = (Path(__file__).resolve().parents[1] / "upstream.rev").read_text().strip()
        for module in ("__init__.py", "util.py", "devicetree.py"):
            path = f"scripts/unixnu/{module}"
            pinned = subprocess.check_output(["git", "-C", source, "show", f"{revision}:{path}"])
            if (source / path).read_bytes() != pinned:
                parser.error(f"unexpected UniXNU source content: {path}")
        sys.path.insert(0, str(source / "scripts"))
        from unixnu import devicetree as dt

        chosen_properties.extend(dt.empty_nvram_proxy())
        root = dt.read_fdt(stock_fdt)
        soc = next(entry for entry in root.children if entry.name == "soc")
        gic = next(entry for entry in soc.children if entry.name == "interrupt-controller@17100000")
        if (not gic.enabled() or gic.strings("compatible") != ["arm,gic-v3"]
                or gic.scalar("#redistributor-regions") != 1 or len(dt.registers(gic)) != 2):
            parser.error("unexpected OS4 GICv3 description")
        base, length = dt.arm_io_window([gic])
        # Only the properties consumed by ArmCpu::mapGic. The stock
        # FDT interrupt specifier uses a different binding from this ADT.
        regions = [(dt.physical(gic.parent, address, size) - base, size)
                   for address, size in dt.registers(gic)]
        stride_cells = gic.cells("redistributor-stride")
        if len(stride_cells) not in (1, 2):
            parser.error("unexpected OS4 GIC redistributor stride field")
        properties = [
            ("compatible", gic.properties["compatible"]),
            ("reg", b"".join(struct.pack("<QQ", *pair) for pair in regions)),
            ("redistributor-stride", struct.pack("<Q", dt.number(stride_cells))),
        ]
        arm_io = node("arm-io", [
            ("device_type", b"arm-io\0"), ("#address-cells", struct.pack("<I", 2)),
            ("#size-cells", struct.pack("<I", 2)), ("ranges", struct.pack("<QQQ", 0, base, length)),
        ], [node("intc", properties)])
    chosen = node("chosen", chosen_properties, children=chosen_children)
    boot = node(matching[0], [("state", b"running\0"), ("reg", struct.pack("<I", boot_affinity)),
                              ("device_type", b"cpu\0")])
    children = [chosen, node("cpus", children=[boot])]
    if vm_return is not None:
        # pmap_compute_max_asids requires /defaults. Let the pinned kernel
        # choose MAX_ASIDS by omitting the optional pmap-max-asids property.
        children.append(node("defaults"))
    if continuous:
        children.extend((arm_io, node("options")))
    adt = node("device-tree", children=children)
    adt_size = len(adt)
    adt_children = len(children)
    # DarwinBoot PlaceImage puts Args on a 16 KiB boundary and Tree on
    # the next 4 KiB page. Keep Tree before the following 16 KiB boundary.
    max_adt = 3 * 4096 if continuous else 4095
    if not 0 < adt_size <= max_adt:
        parser.error("diagnostic ADT exceeds its boot allocation")

out.mkdir(mode=0o700)
if adt is not None:
    (out / "kernel.macho.adt").write_bytes(adt)
entry = 0xfffffff007418488
vector = 0xfffffff007419000
first = 0xfffffff00741a05c
witness_hook = first + (48 if check_boot_args else 12)
stack_hook = first + (0x78 if check_tables else 0x68)
tables_hook = first + 0x230
mmu_pre_hook = 0xfffffff00741a340
mmu_post_hook = 0xfffffff00741a358
arm_init = 0xfffffff0079e0298
arm_init_post_hook = arm_init + 0x3c
arm_init_guard = 0xfffffff007acc828
boot_copy_hook = 0xfffffff0079e0828
pe_return_hook = 0xfffffff0079e0850
const_boot_args = 0xfffffff00716fcf0
boot_args_pointer = 0xfffffff007170170
pe_state = 0xfffffff007201c40
dt_root = 0xfffffff007201868
aligned_start = (entry + 63) & ~63

def le_u32(data, off):
    return struct.unpack_from('<I',data,off)[0]

def branch(at, target, *, link=False):
    delta = target - at
    assert delta % 4 == 0 and -(1 << 27) <= delta < (1 << 27)
    opcode = 0x94000000 if link else 0x14000000
    return struct.pack('<I', opcode | ((delta >> 2) & 0x3ffffff))

count=le_u32(binary,16)
offset=32
exec_segment=None
thread_entry=None
segments = {}
for _ in range(count):
    command,length=struct.unpack_from('<II',binary,offset)
    assert length>=8 and offset+length<=32+le_u32(binary,20)
    if command == 0x19:
        name = binary[offset + 8:offset + 24].rstrip(b'\0')
        segments[name] = struct.unpack_from('<4Q', binary, offset + 24)
        if name == b'__TEXT_EXEC':
            assert le_u32(binary,offset+60)&4
            exec_segment = segments[name]
    if command==5:
        assert thread_entry is None and length==288
        thread_entry,=struct.unpack_from('<Q',binary,offset+272)
    offset+=length
assert thread_entry==entry and exec_segment is not None
vm,span,fileoff,filesize=exec_segment
assert filesize<=span and fileoff+filesize<=len(binary)
def mapped(address):
    assert vm<=address<vm+filesize
    return fileoff+address-vm
assert binary[mapped(entry):mapped(entry)+4]==branch(entry,first)
assert all(b==0 for b in binary[mapped(entry)+4:mapped(vector)])
assert struct.unpack_from('<4I', binary, mapped(first)) == (0xd510109f, 0xd5034fdf, 0xaa0003f4, 0xd2800015)
if check_boot_args:
    # Pin the original entry instructions this mode executes before the hook.
    # MOV x21, VBAR setup, three base/size loads, bootstrap pointer, and flags.
    expected = (0xd2800015, 0xf0ffffe0, 0x91000000, 0xd518c000,
                0xf9400696, 0xf9400a97, 0xf9400e98, 0x90ffead9,
                0xf9423a9a, 0xd51bd07f)
    assert struct.unpack_from('<10I', binary, mapped(first + 12)) == expected
if check_stack:
    # Pinned original TPIDR clears and SP_EL1/SP_EL0 initialization.
    assert struct.unpack_from('<15I', binary, mapped(witness_hook)) == (
        0xD51BD07F, 0xD51BD05F, 0xD0003BA0, 0x91000000, 0x8B160000,
        0xCB170000, 0xD50041BF, 0x9100001F, 0xD0003B60, 0x91000000,
        0x8B160000, 0xCB170000, 0xD50040BF, 0x9100001F, 0xD0002E3E)
    symtab = subprocess.check_output(['llvm-nm', '-n', kernel], text=True)
    assert 'fffffff007b88000 S _intstack_top\n' in symtab
    assert 'fffffff007b90000 S _excepstack_top\n' in symtab
if check_tables:
    assert 'fffffff007172000 S _bootstrap_pagetables\n' in symtab
    assert struct.unpack_from('<9I', binary, mapped(first + 0x68)) == (
        0xD0002E3E, 0x910A63DE, 0x8B1603DE, 0xCB1703DE, 0xD2800000,
        0xAA1903E1, 0xD2800202, 0xD377D842, 0xF8008420)
    assert struct.unpack_from('<2I', binary, mapped(tables_hook - 4)) == (0xD5033B9F, 0x14000001)
if check_mmu:
    # Preserve the native SCTLR write and ISB, and pin both replaced instructions.
    assert struct.unpack_from('<7I', binary, mapped(mmu_pre_hook)) == (
        0xF2E00000, 0xF2C00000, 0xF2A68A80, 0xF28B27A0,
        0xD5181000, 0xD5033FDF, 0xF2E00001)
    const_vm, _, const_file, const_size = segments[b'__DATA_CONST']
    tcr_offset = 0xfffffff00716fca0 - const_vm
    assert 0 <= tcr_offset <= const_size - 8
    assert struct.unpack_from('<Q', binary, const_file + tcr_offset) == (0x22A51A251A,)
    # The live x23 check pins the same low 21 bits as this Mach-O base.
    # All instructions fetched with translation enabled and the installed
    # vector table are inside the executable block checked by read_mapping.
    assert entry >> 21 == mmu_post_hook >> 21 == (0xfffffff007414000 + 0x7ff) >> 21

if check_arm_init:
    assert f'{arm_init:016x} s _arm_init\n' in symtab
    assert f'{arm_init_guard:016x} S ___stack_chk_guard\n'.lower() in symtab.lower()
    # Pin the return into C and every native instruction executed there.
    assert struct.unpack_from('<4I', binary, mapped(mmu_post_hook + 0x24)) == (
        0xB5000095, 0x8B160280, 0xCB170000, 0xD65F03C0)
    assert struct.unpack_from('<16I', binary, mapped(arm_init)) == (
        0xD10343FF, 0xA9076FFC, 0xA90867FA, 0xA9095FF8,
        0xA90A57F6, 0xA90B4FF4, 0xA90C7BFD, 0x910303FD,
        0xAA0003F3, 0xD503201F, 0xD503201F, 0x58762B28,
        0xF81A83A8, 0xA903FFFF, 0xB90037FF, 0x97E8BFB7)
    # DarwinBoot zero-fills the tail of __DATA. The guard is in that tail.
    data_vm, data_span, _, data_size = segments[b'__DATA']
    assert data_vm + data_size <= arm_init_guard <= data_vm + data_span - 8
    stack_vm, stack_span, _, _ = segments[b'__BOOTDATA']
    assert stack_vm <= 0xfffffff007b88000 - 0xd0 < 0xfffffff007b88000 <= stack_vm + stack_span

if check_platform_expert:
    # The locked executable is not a fileset. This build has no rebase
    # entries on the native arm_init path before the boot_args copy.
    assert le_u32(binary, 12) == 2 and not (le_u32(binary, 24) & 0x80000000)
    assert struct.unpack_from('<6I', binary, mapped(arm_init_post_hook + 0x14)) == (
        0xf0ffbbe9, 0x91317d29, 0xf0ffbbea, 0x91317d4a, 0xeb09015f, 0x1a9f07eb)
    assert le_u32(binary, mapped(0xfffffff0074101b0)) == 0xd65f03c0
    assert struct.unpack_from('<11I', binary, mapped(boot_copy_hook)) == (
        0x940019d2, 0x90ffbc88, 0xf900b914, 0x102b0173, 0xd503201f, 0xaa1303e0,
        0x97e8adc3, 0x52800000, 0xaa1403e1, 0x97ff1508, 0x97e8f9e4)
    for addr, name in ((const_boot_args, '_const_boot_args'), (boot_args_pointer, '_BootArgs'),
                       (pe_state, '_PE_state'), (dt_root, '_DTRootNode')):
        assert f'{addr:016x} S {name}\n' in symtab

if check_timer:
    # The original ARM entry calls these routines in this exact order.
    assert struct.unpack_from('<4I', binary, mapped(pe_return_hook)) == (
        0x97e8f9e4, 0x97e8f6e9, 0x97e8f6d2, 0x97e8f9df)
    assert 'fffffff007acf5b0 S _gPEClockFrequencyInfo\n' in symtab
    assert 'fffffff007182428 s _arm64_eventi\n' in symtab
    assert le_u32(binary, mapped(0xfffffff00741efe0)) == 0xd65f03c0
    assert struct.unpack_from('<5I', binary, mapped(0xfffffff00741e3b0)) == (
        0xd538e109, 0xaa081128, 0xb2400d08, 0xd518e108, 0xd65f03c0)

topology_symbols = {
    "parse_cpu_topology": (0xfffffff00741c168, "_ml_parse_cpu_topology"),
    "cpu_count": (0xfffffff00741cf28, "_ml_get_cpu_count"),
    "cluster_count": (0xfffffff00741cf34, "_ml_get_cluster_count"),
    "boot_cpu_number": (0xfffffff00741cf40, "_ml_get_boot_cpu_number"),
    "cpu_number": (0xfffffff00741cf60, "_ml_get_cpu_number"),
}
if stock_cpu_fdt is not None:
    for addr, name in topology_symbols.values():
        assert f"{addr:016x} S {name}\n" in symtab

topology_call = 0xfffffff0079e08e4
cpu_bootstrap_call = 0xfffffff0079e0964
boot_cpu_data = 0xfffffff007a36860
bootstrap_thread = 0xfffffff007b25d00
if check_boot_cpu_data:
    assert le_u32(binary, mapped(topology_call)) == 0x97e8ee21
    assert le_u32(binary, mapped(cpu_bootstrap_call)) == 0x97e8ab4f
    assert f'{boot_cpu_data:016x} S _percpu_slot_cpu_data\n' in symtab
    assert 'fffffff007a8b068 S _CpuDataEntries\n' in symtab
    assert 'fffffff007168994 S _master_cpu\n' in symtab
    assert struct.unpack_from('<5I', binary, mapped(cpu_bootstrap_call - 20)) == (
        0x97ffe220, 0xaa0003f4, 0xa91ccc1f, 0x97e8e775, 0xb901da9f)

rtclock_return_hook = 0xfffffff0079e096c
if check_rtclock:
    assert struct.unpack_from('<3I', binary, mapped(cpu_bootstrap_call)) == (
        0x97e8ab4f, 0x97e90607, 0xb0ffb4e0)
    assert le_u32(binary, mapped(0xfffffff00740b6a0)) == 0xd65f03c0
    assert 'fffffff0074228fc S _absolutetime_to_nanoseconds\n' in symtab
    assert 'fffffff007422938 S _nanoseconds_to_absolutetime\n' in symtab
    # rtclock.c:136-141 and the locked callback's stores define this layout.
    assert struct.unpack_from('<2I', binary, mapped(0xfffffff007422264)) == (
        0x29002568, 0xd65f03c0)

timer_return_hook = 0xfffffff0079e0980
if startup_fdt is not None:
    assert struct.unpack_from('<6I', binary, mapped(rtclock_return_hook)) == (
        0xb0ffb4e0, 0x91147000, 0x97f429e0, 0x97ffe10e, 0x97e42d0d, 0x97e8acab)
    startup_symbols = {
        "startup_phase": (0xfffffff007169280, "s _startup_phase"),
        "startup_entry_cur": (0xfffffff007b259e8, "s _startup_entry_cur"),
        "longterm": (0xfffffff0079fa828, "D _timer_longterm"),
        "longterm_queue": (0xfffffff007af08d0, "b _timer_longterm_queue"),
        "scan_limit_us": (0xfffffff0079fa808, "D _timer_scan_limit_us"),
        "scan_interval_us": (0xfffffff0079fa810, "D _timer_scan_interval_us"),
        "scan_limit_abs": (0xfffffff007af08e0, "b _timer_scan_limit_abs"),
        "scan_interval_abs": (0xfffffff007af08e8, "b _timer_scan_interval_abs"),
    }
    for address, name in startup_symbols.values():
        assert f"{address:016x} {name}\n" in symtab
if startup_fdt is not None or zalloc_fdt is not None:
    first_entry = 0xfffffff007b0c000
    end_entries = 0xfffffff007b23790
    for segment_vm, _, file_start, file_length in segments.values():
        if segment_vm <= first_entry < end_entries <= segment_vm + file_length:
            start = file_start + first_entry - segment_vm
            end = start + end_entries - first_entry
            entries = list(struct.iter_unpack("<IIQQ", binary[start:end]))
            first_unrun = first_entry + sum(subsystem <= 3 for subsystem, *_ in entries) * 24
            if zalloc_fdt is not None:
                first_zalloc = first_entry + sum(subsystem < 7 for subsystem, *_ in entries) * 24
                zalloc_entries = [entry for entry in entries if entry[0] == 7]
                assert len(zalloc_entries) == 768
                assert {callback for _, rank, callback, _ in zalloc_entries if rank == 0} == {
                    0xfffffff0079db7e4, 0xfffffff0079de1d4, 0xfffffff0079dfd54,
                }
            if boot_mach_ipc:
                # The native startup sorter orders by subsystem, then by rank.
                # Index each phase-13 record by its live cursor, not file order.
                mach_ipc_entries = [record for record in entries if record[0] == 13]
                assert len(mach_ipc_entries) == 37
                first_mach_ipc = first_entry + 24 * sum(record[0] < 13 for record in entries)
            assert first_entry < first_unrun < end_entries
            break
    else:
        parser.error("locked XNU startup entry table missing")

processor_return_hook = 0xfffffff0079e0988
if args.processor_init is not None:
    assert struct.unpack_from('<3I', binary, mapped(timer_return_hook)) == (
        0x97e8acab, 0x97e32ae7, 0xb0ffb4e0)
    # _cpu_init sets cpu_running and the timer deadline. _processor_bootstrap
    # and _processor_init publish the boot processor and its processor set.
    processor_symbols = {
        "cpu_init": (0xfffffff00740bc2c, "S _cpu_init"),
        "boot_processor": (0xfffffff007a34180, "S _percpu_slot_processor"),
        "processor_array": (0xfffffff007a3d6c0, "S _processor_array"),
        "pset0": (0xfffffff007a3d900, "S _pset0"),
    }
    for address, name in processor_symbols.values():
        assert f"{address:016x} {name}\n" in symtab

vm_call = 0xfffffff0079e0a10
vm_tables_hook = 0xfffffff0074103f4
vm_mappings_hook = 0xfffffff0074104d4
vm_segments_hook = 0xfffffff007410b18
if vm_fdt is not None:
    assert le_u32(binary, mapped(vm_call)) == 0x97e8bde9
    assert struct.unpack_from('<8I', binary, mapped(0xfffffff0074101b4)) == (
        0xd10643ff, 0xa9136ffc, 0xa91467fa, 0xa9155ff8, 0xa91657f6, 0xa9174ff4, 0xa9187bfd, 0x910603fd)
    assert struct.unpack_from('<4I', binary, mapped(vm_tables_hook - 12)) == (
        0xf9400260, 0x52820001, 0x94175b4c, 0xb0ffeb08)
    if vm_mappings is not None:
        assert struct.unpack_from('<4I', binary, mapped(0xfffffff007410438)) == (
            0xf9408f73, 0xeb1c027f, 0xb0ffeb0a, 0x54000482)
        assert struct.unpack_from('<4I', binary, mapped(vm_mappings_hook - 8)) == (
            0xf9009956, 0x17ffffe9, 0x90ffdfb4, 0x91000294)
        assert "fffffff007182000 S _avail_end\n" in symtab
    vm_symbols = {
        "native_vm_init": (0xfffffff0074101b4, "_arm_vm_init"),
        "invalid_tte": (0xfffffff00716fb98, "_invalid_tte"),
        "cpu_tte": (0xfffffff00716fba8, "_cpu_tte"),
        "avail_start": (0xfffffff007171138, "_avail_start"),
    }
    for address, name in vm_symbols.values():
        assert f"{address:016x} S {name}\n" in symtab

if args.vm_segments is not None or vm_protection is not None:
    # The pinned arm_vm_init has published the segment fields before this call.
    assert le_u32(binary, mapped(vm_segments_hook)) == 0x97fffb56
    assert "fffffff00740f870 S _arm_vm_prot_init\n" in symtab
if args.vm_segments is not None:
    addresses = {cols[2]: int(cols[0], 16) for line in symtab.splitlines()
                 if len(cols := line.split()) == 3 and cols[1] in ("s", "S")}
    segment_rows = []
    for segment, stem in ((b"__TEXT", "TEXT"), (b"__TEXT_EXEC", "TEXTEXEC"),
                          (b"__DATA_CONST", "DATACONST"), (b"__DATA", "DATA")):
        vmaddr, vmsize, _, _ = segments[segment]
        assert vmsize > 0
        segment_rows.append((addresses[f"_seg{stem}B"], addresses[f"_segSize{stem}"],
                             vmaddr, vmsize))
if vm_protection is not None:
    # Each mapping call can allocate at most one L3 page per touched L2
    # slot. The pinned standalone image has no fileset or auxiliary ranges.
    assert le_u32(binary, 12) == 2
    assert all(segments[name][1] == 0 for name in
               (b"__PRELINK_TEXT", b"__PLK_DATA_CONST", b"__PLK_TEXT_EXEC"))
    assert b"__HIBDATA" not in segments
    # Include every nonempty segment, the three stack guards, and a
    # conservative allowance for the aligned edges of each mapping call.
    l2_block = 1 << 21
    max_pages = 3 + sum((addr % l2_block + size + l2_block - 1) // l2_block + 2
                        for addr, size, _, _ in segments.values() if size)
    assert max_pages <= (1 << 20) // (1 << 12)
if args.vm_protection is not None:
    # Compare read-only (AP[2]), privileged execute-never (PXN) and UXN.
    ro, pxn, uxn, af = 1 << 7, 1 << 53, 1 << 54, 1 << 10
    protection_rows = [(segments[name][0], ap | uxn | af)
                       for name, ap in ((b"__TEXT", ro | pxn),
                                        (b"__TEXT_EXEC", ro),
                                        (b"__DATA_CONST", pxn),
                                        (b"__DATA", pxn))]

if vm_ttbr is not None:
    ttbr_switch_hook = 0xfffffff007410d00
    ttbr_complete_hook = 0xfffffff007410d5c if vm_active is not None else 0xfffffff007410d24
    ttbr1_setter = 0xfffffff00741e7bc
    ttbr0_setter = 0xfffffff00741e7cc
    # The pinned setters and intervening path have no stack access and
    # preserve x14-x17. Do not rely on this for other kernels.
    assert struct.unpack_from('<10I', binary, mapped(ttbr_switch_hook)) == (
        0x940036af, 0xf0ffeaf3, 0x912e8273, 0xf9400268, 0x9240bd00,
        0x940036ae, 0xd508831f, 0xd5033b9f, 0xd5033fdf, 0xb0ffeb08)
    assert struct.unpack_from('<8I', binary, mapped(ttbr1_setter)) == (
        0xd5033f9f, 0xd5182020, 0xd5033fdf, 0xd65f03c0,
        0xd5033b9f, 0xd5182000, 0xd5033fdf, 0xd65f03c0)
    assert le_u32(binary, mapped(0xfffffff007410a24)) == 0xf9002ffa
    assert le_u32(binary, mapped(0xfffffff007410c00)) == 0xf9402ffa
    executable_start, executable_size, _, _ = segments[b"__TEXT_EXEC"]
    ttbr_code_block = aligned_start & ~(l2_block - 1)
    assert executable_start <= ttbr_code_block
    assert ttbr_code_block + l2_block <= executable_start + executable_size
    assert all(address >> 21 == ttbr_code_block >> 21 for address in (
        ttbr_switch_hook, ttbr_complete_hook, ttbr1_setter, ttbr0_setter,
        vector, 0xfffffff007414000))
    assert "fffffff007414000 S _ExceptionVectorsBase\n" in symtab
    assert "fffffff00716fba0 S _invalid_ttep\n" in symtab
    if vm_active is not None:
        assert struct.unpack_from('<15I', binary, mapped(0xfffffff007410d24)) == (
            0xb0ffeb08, 0xb9004114, 0xf9400360, 0xaa1603fb, 0xaa1803f6,
            0x97fff942, 0xf0ffeae8, 0xd503201f, 0xf905d500, 0xf9400260,
            0x97fff93d, 0xf0ffeae8, 0xd503201f, 0xf905cd00, 0xf940c708)
        phystokv = 0xfffffff00740f240
        assert "fffffff00740f240 S _phystokv\n" in symtab
        assert phystokv >> 21 == ttbr_code_block >> 21
        assert "fffffff007171040 s _kva_active\n" in symtab
        assert "fffffff007171028 S _physmap_base\n" in symtab
        assert "fffffff00716fbb0 S _cpu_ttep\n" in symtab
        # The fixed phystokv return paths use x0 and x8-x11, without a stack.
        # The guarded roots are inside the physical aperture or the linear
        # boot-argument range, so the out-of-range panic path is unreachable.
        writable_pages = (0xfffffff00716f000, 0xfffffff007171000)
        data_base, data_size, _, _ = segments[b"__DATA_CONST"]
        assert all(data_base <= page < data_base + data_size for page in writable_pages)
        assert all(page >> 30 == ttbr_code_block >> 30 for page in writable_pages)
        assert writable_pages[0] >> 21 == writable_pages[1] >> 21

if vm_return is not None:
    vm_return_symbols = {
        "mem_size": (0xfffffff007a8c1d0, "S _mem_size"),
        "first_avail": (0xfffffff007182130, "S _first_avail"),
        "low_glo": (0xfffffff007a00000, "D _lowGlo"),
        "phystokv": (phystokv, "S _phystokv"),
    }
    for address, name in vm_return_symbols.values():
        assert f"{address:016x} {name}\n" in symtab
    assert le_u32(binary, mapped(0xfffffff0074110d4)) == 0x97ff825c  # bl _pmap_bootstrap
    assert le_u32(binary, mapped(0xfffffff007411408)) == 0xd65f03c0  # ret

if arm_init_console is not None:
    console_hook = 0xfffffff0079e0a3c
    # The intervening instructions do not address SP or repurpose x22/x23.
    # The native calls preserve those registers and use stack below SP.
    assert struct.unpack_from('<11I', binary, mapped(vm_call + 4)) == (
        0xb0ffbc08, 0xd503201f, 0xb9451908, 0x34000048, 0x97e8d419,
        0x97ff115a, 0x97ff17bf, 0xaa0003f3, 0x52800080, 0x97ffe111,
        0xb0ffb4e0)
    startup_phase_address = 0xfffffff007169280
    assert f"{startup_phase_address:016x} s _startup_phase\n" in symtab

    if arm_init_kprintf is not None:
        # Keep the original kprintf and serial selection. Stop before the
        # pinned PE_create_console path can map the Apple panic-log area.
        console_hook = 0xfffffff0079e0b58
        assert struct.unpack_from("<7I", binary, mapped(0xfffffff0079e0a3c)) == (
            0xb0ffb4e0, 0x91155400, 0x97ff172f, 0xf0ffbc74,
            0x91232294, 0xb900029f, 0x90ffb320)
        assert le_u32(binary, mapped(console_hook)) == 0x97ff152a  # bl _PE_create_console
        pe_kputc = 0xfffffff007201d48
        console_write_unbuffered = 0xfffffff0073e0a58
        assert f"{pe_kputc:016x} S _PE_kputc\n" in symtab
        assert f"{console_write_unbuffered:016x} S _console_write_unbuffered\n" in symtab

    if arm_init_video is not None:
        # Preserve the PE_create_console prologue and original video tail.
        # Skip the intervening BCM2837 panic-region mapping and clear.
        assert struct.unpack_from("<5I", binary, mapped(0xfffffff0079a6000)) == (
            0xa9bd57f6, 0xa9014ff4, 0xa9027bfd, 0x910083fd, 0x52880013)
        assert le_u32(binary, mapped(0xfffffff0079a6014)) == 0x52980000
        assert struct.unpack_from("<5I", binary, mapped(0xfffffff0079a6094)) == (
            0xf0ffc2c0, 0x91312000, 0xf9401408, 0xf100011f, 0x1a941681)
        assert struct.unpack_from("<4I", binary, mapped(console_hook)) == (
            0x97ff152a, 0x52800000, 0x97ff0f48, 0x52800020)
        console_hook = 0xfffffff0079e0b64
        video_symbols = {
            "pe_putc": (0xfffffff007201ba0, "S _PE_putc"),
            "console_write_char": (0xfffffff0073e0afc, "S _console_write_char"),
            "vinfo": (0xfffffff007a8a970, "S _vinfo"),
        }
        if args.arm_init_text is not None:
            console_text_start = console_hook + 4
            console_text_end = 0xfffffff0079e0d68
            assert le_u32(binary, mapped(console_text_start)) == 0x97e8ae24
            assert f"{console_text_end:016x} s _io_map_init\n" in symtab
            video_symbols.update({
                "console_disabled": (0xfffffff007a8a960, "S _disableConsoleOutput"),
                "console_index": (0xfffffff00716f8f8, "S _cons_ops_index"),
                "gc_initialized": (0xfffffff007af4e00, "b _gc_initialized"),
                "gc_enabled": (0xfffffff007af4e04, "b _gc_enabled"),
                "gc_x": (0xfffffff007af4e18, "b _gc_x"),
                "gc_y": (0xfffffff007af4e1c, "b _gc_y"),
                "vc_color_back": (0xfffffff007af5400, "b _vc_color_back"),
                "vc_color_fore": (0xfffffff007af5404, "b _vc_color_fore"),
                "iso_font": (0xfffffff0079fbfe0, "D _iso_font"),
            })
        if arm_init_timebase is not None:
            platform_halt = 0xfffffff0079e0ba8
            # The literal pool requires 8-byte section alignment.
            platform_tail = (platform_halt + 4 + 7) & ~7
            platform_config_branch = 0xfffffff0079e0b88
            platform_end = 0xfffffff0079e0d68
            assert f"{platform_end:016x} s _io_map_init\n" in symtab
            # Only this pinned native tail is reachable before the new halt.
            assert struct.unpack_from("<17I", binary, mapped(console_hook + 4)) == (
                0x97e8ae24, 0x102ae7a1, 0xd503201f, 0x52800020, 0x97ff143d,
                0xd0ffbd08, 0x91069108, 0x39400108, 0x36000a48, 0x97e8f093,
                0x52800020, 0x97e8ad96, 0x97e7f7a8, 0x97ff1999, 0x52800020,
                0x97e8f5f0, 0xa9027fff)
            video_symbols.update({
                "late_soc_phys": (0xfffffff007acf450, "S _gSocPhys"),
                "late_idle_enable": (0xfffffff007a8b058, "S _idle_enable"),
                "late_reset_data": (0xfffffff007182180, "S _ResetHandlerData"),
                "late_resume_cpu": (0xfffffff00741a000, "S _resume_idle_cpu"),
                "late_kperf_status": (0xfffffff007a8a91c, "S _kperf_status"),
                "late_kptimer": (0xfffffff0079fbf28, "d _kptimer"),
                "late_stop_clocks": (0xfffffff007201da0, "S _bootarg_stop_clocks"),
            })
            assert le_u32(binary, mapped(0xfffffff0079a50e0)) == 0xd65f03c0  # pe_init_fiq
        if machine_startup_fdt is not None:
            machine_startup = 0xfffffff00741bd30
            machine_bootstrap_branch = machine_startup + 16
            video_symbols.update({
                "machine_startup": (machine_startup, "S _machine_startup"),
                "machine_info": (0xfffffff007a3d5c0, "S _machine_info"),
                "machine_dram_base": (0xfffffff007170178, "S _gDramBase"),
                "machine_dram_size": (0xfffffff007170180, "S _gDramSize"),
                "machine_boot_args": (0xfffffff00716fcf0, "S _const_boot_args"),
                "machine_random": (0xfffffff0073ebcbc, "S _early_random"),
                "machine_stack_guard": (arm_init_guard, "S ___stack_chk_guard"),
            })
            # Keep the native stack frame and machine_conf call.
            # Redirect only its final branch to kernel_bootstrap.
            assert struct.unpack_from("<5I", binary, mapped(machine_startup)) == (
                0xa9bf7bfd, 0x910003fd, 0x97ffff5d, 0xa8c17bfd, 0x17faaf69)
            assert struct.unpack_from("<8I", binary, mapped(0xfffffff0079e0c28)) == (
                0x97e82c25, 0x9270dc08, 0x1075dfc9, 0xd503201f,
                0xf9000128, 0xf0ffbc60, 0x9133c000, 0x97e8ec3b)
        if vm_page_init_fdt is not None:
            kernel_bootstrap = 0xfffffff0072c7ae4
            vm_mem_bootstrap = 0xfffffff0079dccd0
            vm_page_bootstrap = 0xfffffff0079df0c0
            vm_page_init_hook = 0xfffffff0079df888
            # The witness unwinds only the three pinned native frames.
            assert struct.unpack_from("<4I", binary, mapped(kernel_bootstrap)) == (
                0xd10183ff, 0xa9044ff4, 0xa9057bfd, 0x910143fd)
            assert struct.unpack_from("<4I", binary, mapped(vm_mem_bootstrap)) == (
                0xd10083ff, 0xa9017bfd, 0x910043fd, 0xa9007fff)
            assert struct.unpack_from("<8I", binary, mapped(vm_page_bootstrap)) == (
                0xd10243ff, 0xa9036ffc, 0xa90467fa, 0xa9055ff8,
                0xa90657f6, 0xa9074ff4, 0xa9087bfd, 0x910203fd)
            assert struct.unpack_from("<9I", binary, mapped(vm_page_init_hook - 32)) == (
                0x1053f308, 0xd503201f, 0x52800049, 0x72a01fe9, 0xb9001909,
                0x90000549, 0xf9077128, 0x528000a0, 0x97ffe57d)
            video_symbols.update({
                "kernel_bootstrap": (kernel_bootstrap, "s _kernel_bootstrap"),
                "vm_mem_bootstrap": (vm_mem_bootstrap, "s _vm_mem_bootstrap"),
                "vm_page_bootstrap": (vm_page_bootstrap, "s _vm_page_bootstrap"),
                "vm_sites_static": (0xfffffff007a87248, "S _vm_allocation_sites_static"),
                "vm_sites": (0xfffffff007a876e8, "S _vm_allocation_sites"),
            })
        if vm_page_alloc_fdt is not None:
            vm_page_alloc_calls = {
                0xfffffff0079df960: 0x97e73d68,
                0xfffffff0079df988: 0x97e73d5e,
            }
            vm_page_alloc_hook = 0xfffffff0079df994
            assert all(le_u32(binary, mapped(at)) == opcode
                       for at, opcode in vm_page_alloc_calls.items())
            assert struct.unpack_from("<4I", binary, mapped(vm_page_alloc_hook - 8)) == (
                0xf0ffbc73, 0xf9054260, 0xb94a56a8, 0x34000248)
            vm_page_alloc_patch_start = vm_page_alloc_hook
            vm_page_alloc_patch_end = 0xfffffff0079dfbf8
            if vm_bucket_init_fdt is not None:
                vm_bucket_halt = 0xfffffff0079dfab8
                assert le_u32(binary, mapped(vm_bucket_halt)) == 0x97e73add  # BL _pmap_startup
                # Link into file-backed padding after __hib_text in the pinned __TEXT_EXEC.
                vm_page_alloc_patch_start = 0xfffffff0079e7650
                vm_page_alloc_patch_end = 0xfffffff0079e8000
                padding = binary[mapped(vm_page_alloc_patch_start):mapped(vm_page_alloc_patch_end - 1) + 1]
                assert len(padding) == vm_page_alloc_patch_end - vm_page_alloc_patch_start
                assert not any(padding)
                video_symbols.update({
                    "vm_page_array_end": (0xfffffff007a84bd0, "S _vm_page_array_ending_addr"),
                    "vm_free_tag_bits": (0xfffffff007af4980, "b _free_tag_bits"),
                })
                assert "fffffff0073ae62c S _pmap_startup\n" in symtab
                if pmap_array_fdt is not None:
                    pmap_array_call = 0xfffffff0073ae73c
                    pmap_array_halt = 0xfffffff0073ae830
                    assert struct.unpack_from("<3I", binary, mapped(pmap_array_call - 8)) == (
                        0xd2800001, 0x52800022, 0x940001f1)
                    assert struct.unpack_from("<2I", binary, mapped(pmap_array_halt - 4)) == (
                        0xf905eb68, 0x37f83077)
                    video_symbols.update({
                        "pmap_startup": (0xfffffff0073ae62c, "S _pmap_startup"),
                        "vm_pages": (0xfffffff00716ea60, "S _vm_pages"),
                        "vm_page_array_start": (0xfffffff00716ea90, "S _vm_page_array_beginning_addr"),
                    })
                    if pmap_first_page_fdt is not None:
                        pmap_first_page_halt = 0xfffffff0073ae8e0
                        pmap_array_resume = pmap_array_halt + 4
                        assert le_u32(binary, mapped(0xfffffff0073ae85c)) == 0x94010f62  # BL _pmap_next_page
                        assert struct.unpack_from("<2I", binary, mapped(pmap_first_page_halt - 4)) == (
                            0x94019cad, 0xb9404fe0)  # BL _patch_low_glo_vm_page_info; LDR w0, [sp, #0x4c]
                        assert struct.unpack_from("<10I", binary, mapped(0xfffffff007415b90)) == (
                            0xf0002f48, 0x91022108, 0xa9000500, 0x2a0203e9, 0xf9001109,
                            0x90ffeae9, 0xd503201f, 0xb9812129, 0xf9002109, 0xd65f03c0)
                        video_symbols.update({
                            "vm_first_phys_ppnum": (0xfffffff007a8a718, "S _vm_first_phys_ppnum"),
                            "avail_page_count": (0xfffffff007af562c, "b _avail_page_count"),
                        })
                        if pmap_first_free_fdt is not None:
                            pmap_first_free_halt = 0xfffffff0073ae99c
                            assert struct.unpack_from("<4I", binary, mapped(pmap_first_free_halt - 12)) == (
                                0x34000068, 0xf9453300, 0x94000240, 0x52800037)
                            assert struct.unpack_from("<5I", binary, mapped(0xfffffff0073ae900)) == (
                                0x3d800100, 0x92800009, 0xf9000d09, 0x52800029, 0xb9002d09)
                            assert struct.unpack_from("<4I", binary, mapped(0xfffffff0073af3dc)) == (
                                0x32100548, 0xb9002408, 0xf00036c8, 0xb946f909)
                            assert struct.unpack_from("<4I", binary, mapped(0xfffffff0073af528)) == (
                                0x0a080188, 0xb00036ac, 0x9134018c, 0x8b081988)
                            video_symbols.update({
                                "vm_himemory_mode": (0xfffffff0079fbc1c, "D _vm_himemory_mode"),
                                "vm_fill": (0xfffffff007af497c, "b _fill"),
                                "vm_lopage_free_limit": (0xfffffff007a84b10, "S _vm_lopage_free_limit"),
                                "vm_page_secluded_target": (0xfffffff007a84bac, "S _vm_page_secluded_target"),
                                "vm_pages_count": (0xfffffff007a84b2c, "S _vm_pages_count"),
                                "vm_page_free_count": (0xfffffff007a8a6f8, "S _vm_page_free_count"),
                                "vm_color_mask": (0xfffffff007a8a804, "S _vm_color_mask"),
                                "vm_colors": (0xfffffff007a8a868, "S _vm_colors"),
                                "vm_page_queue_free": (0xfffffff007a84d00, "S _vm_page_queue_free"),
                            })
                            if args.pmap_batch is not None:
                                pmap_batch_next = 0xfffffff0073ae9c4
                                pmap_batch_release = 0xfffffff0073aeab8
                                pmap_batch_exit = 0xfffffff0073aeac4
                                assert struct.unpack_from("<2I", binary, mapped(pmap_batch_next)) == (
                                    0x910133e0, 0x94010f07)
                                assert struct.unpack_from("<2I", binary, mapped(pmap_batch_release - 4)) == (
                                    0x940001f9, 0x17ffffbf)
                                assert le_u32(binary, mapped(pmap_batch_exit)) == 0xb94b2f28
                            if pmap_return_fdt is not None:
                                pmap_return_tail = 0xfffffff0073aeac4
                                pmap_return_call = vm_bucket_halt + 4
                                assert le_u32(binary, mapped(pmap_return_tail)) == 0xb94b2f28
                                assert le_u32(binary, mapped(pmap_return_call)) == 0xf94002b3
                                assert struct.unpack_from("<2I", binary, mapped(0xfffffff0073aed5c)) == (
                                    0x9102c3ff, 0xd65f03c0)  # ADD SP, SP, #0xb0; RET
                                video_symbols.update({
                                    "vm_max_kernel_address": (0xfffffff0070097c8, "S _vm_max_kernel_address"),
                                    "vm_page_pages": (0xfffffff007a8a71c, "S _vm_page_pages"),
                                    "vm_delayed_count": (0xfffffff007a84bcc, "S _vm_delayed_count"),
                                    "vm_pressure_enabled": (0xfffffff007a84468, "S _vm_pressure_events_enabled"),
                                    "vm_pressure_limit": (0xfffffff007aa9d74, "S _memorystatus_available_pages_pressure"),
                                    "vm_memorystatus_available": (0xfffffff007a11b4c, "D _memorystatus_available_pages"),
                                })
                                if vm_page_return_fdt is not None:
                                    vm_page_return_call = 0xfffffff0079dccf8
                                    assert struct.unpack_from("<4I", binary, mapped(vm_page_return_call - 12)) == (
                                        0x910023e0, 0x910003e1, 0x940008f3, 0xf0ffb440)
                                    assert struct.unpack_from("<2I", binary, mapped(0xfffffff0079dfbd8)) == (
                                        0x910243ff, 0xd65f03c0)  # ADD SP, SP, #0x90; RET
                                    video_symbols.update({
                                        "vm_page_wire_count": (0xfffffff007a84be0, "S _vm_page_wire_count"),
                                        "vm_initial_wire_count": (0xfffffff007a8a700, "S _vm_page_wire_count_initial"),
                                        "vm_max_mem": (0xfffffff007a8c1f0, "S _max_mem"),
                                        "vm_lopage_free_count": (0xfffffff007a84b0c, "S _vm_lopage_free_count"),
                                        "vm_secluded_count": (0xfffffff007a8a6fc, "S _vm_page_secluded_count"),
                                    })
                                    if zone_bootstrap_fdt is not None:
                                        zone_return_call = 0xfffffff0079dcd08
                                        assert struct.unpack_from("<5I", binary, mapped(vm_page_return_call)) == (
                                            0xf0ffb440, 0x91165000, 0x97f438fd, 0x97fff701, 0xf0ffb440)
                                        assert struct.unpack_from("<2I", binary, mapped(0xfffffff0072e334c)) == (
                                            0xa9058801, 0xa9077c1f)  # tc_func/param0 and submit/finish.
                                        assert struct.unpack_from("<4I", binary, mapped(0xfffffff0072e3374)) == (
                                            0x52804608, 0x52804409, 0x1a880128, 0x79008408)
                                        video_symbols.update({
                                            "zone_max_cpu_number": (0xfffffff00741b738, "s _ml_early_cpu_max_number"),
                                            "zone_early_cpus": (0xfffffff00716bb08, "s _zpercpu_early_count"),
                                            "zone_expand_callout": (0xfffffff007af35b8, "b _zone_expand_callout"),
                                            "zone_trim_callout": (0xfffffff007af3410, "b _zone_trim_callout"),
                                            "zone_expand_async": (0xfffffff0073030ac, "s _zone_expand_async"),
                                            "zone_trim_async": (0xfffffff007303154, "s _zone_trim_async"),
                                        })
                                        if vm_object_bootstrap_fdt is not None:
                                            vm_object_return_call = 0xfffffff0079dcd18
                                            assert struct.unpack_from("<5I", binary, mapped(zone_return_call)) == (
                                                0xf0ffb440, 0x91168c00, 0x97f438f9, 0x94000839, 0x97e781d1)
                                            # Pin the zone layout and native static-object stores used below.
                                            for address, instruction in (
                                                (0xfffffff0073020c0, 0x79006ab4),  # zone element size at +0x34
                                                (0xfffffff0073024b8, 0xf90002b5),  # zone self pointer
                                                (0xfffffff007385e88, 0xa90c2268),  # object uplq at +0xc0
                                                (0xfffffff007385f0c, 0xf9000e68),  # object size at +0x18
                                                (0xfffffff0079dee0c, 0x52802001),  # 256-byte zone elements
                                                (0xfffffff0079dee44, 0xb25e77e0),  # static object size
                                                (0xfffffff0079dee64, 0xb900727f),  # copy strategy at +0x70
                                                (0xfffffff0079dee70, 0x32080108),  # no_tag_update bit
                                            ):
                                                assert struct.unpack_from("<I", binary, mapped(address))[0] == instruction
                                            video_symbols.update({
                                                "vm_object_zone": (0xfffffff00716ea28, "S _vm_object_zone"),
                                                "vm_object_zone_array": (0xfffffff007a41dc0, "s _zone_array"),
                                                "vm_object_num_zones": (0xfffffff007a6cfd8, "s _num_zones"),
                                                "vm_object_cached_list": (0xfffffff007af47d0, "b _vm_object_cached_list"),
                                                "vm_object_reaper_queue": (0xfffffff007af47e0, "b _vm_object_reaper_queue"),
                                                "vm_object_kernel": (0xfffffff00716e9f0, "S _kernel_object_default"),
                                                "vm_object_compressor": (0xfffffff00716e9f8, "S _compressor_object"),
                                                "vm_object_retired": (0xfffffff00716ea00, "S _retired_pages_object"),
                                                "vm_object_exclaves": (0xfffffff00716ea08, "S _exclaves_object"),
                                                "vm_object_kernel_store": (0xfffffff007af43c0, "b _kernel_object_store"),
                                                "vm_object_compressor_store": (0xfffffff007af44c0, "b _compressor_object_store"),
                                                "vm_object_retired_store": (0xfffffff007af45c0, "b _retired_pages_object_store"),
                                                "vm_object_exclaves_store": (0xfffffff007af46c0, "b _exclaves_object_store"),
                                            })
                                            text_vm, _, text_off, text_filesize = segments[b"__TEXT"]
                                            name_offset = 0xfffffff00706e108 - text_vm
                                            name = b"vm objects\0"
                                            assert 0 <= name_offset <= text_filesize - len(name)
                                            assert binary[text_off + name_offset:text_off + name_offset + len(name)] == name
                                            if vm_map_init_fdt is not None:
                                                vm_map_return_call = 0xfffffff0079dcd2c
                                                assert struct.unpack_from("<6I", binary, mapped(vm_object_return_call)) == (
                                                    0x97e781d1, 0xf0ffb440, 0x9116dc00,
                                                    0x97f438f4, 0x94000690, 0xf0ffb440)
                                                for address, instruction in (
                                                    (0xfffffff0073bd45c, 0xd65f03c0),  # native retire hook is a RET
                                                    (0xfffffff0079dbb68, 0xf141001f),  # early page buffer capacity
                                                    (0xfffffff0079dbb70, 0xb0000af3),  # early page buffer base
                                                    (0xfffffff0079de828, 0x103224d3),  # first fixed zone slot
                                                    (0xfffffff0079de868, 0xb940aa68),  # native free-element count
                                                ):
                                                    assert le_u32(binary, mapped(address)) == instruction
                                                video_symbols.update({
                                                    "vm_map_data": (0xfffffff007b78de8, "s _map_data"),
                                                    "vm_map_data_size": (0xfffffff007b78df0, "s _map_data_size"),
                                                    "vm_map_kentry_data": (0xfffffff007b78df8, "s _kentry_data"),
                                                    "vm_map_kentry_size": (0xfffffff007b78e00, "s _kentry_data_size"),
                                                    "vm_map_holes_data": (0xfffffff007b78e08, "s _map_holes_data"),
                                                    "vm_map_holes_size": (0xfffffff007b78e10, "s _map_holes_data_size"),
                                                    "vm_map_early_pages": (0xfffffff007b38000, "s _zone_early_pages_to_cram"),
                                                })
                                                if kmem_init_fdt is not None:
                                                    kmem_return_call = 0xfffffff0079dcd40
                                                    assert struct.unpack_from("<7I", binary, mapped(vm_map_return_call)) == (
                                                        0xf0ffb440, 0x91170c00, 0x97f438f0, 0xa94003e1,
                                                        0x94000530, 0x528000c0, 0x97fff04e)
                                                    assert struct.unpack_from("<2I", binary, mapped(0xfffffff0079de248)) == (
                                                        0x97e5feb8, 0xf90002a0)  # VM map create and publication.
                                                    video_symbols["kmem_kernel_map"] = (
                                                        0xfffffff00716e850, "S _kernel_map")
                                                    if kmem_startup_fdt is not None:
                                                        kmem_startup_return_call = 0xfffffff0079dcd48
                                                        assert struct.unpack_from("<6I", binary, mapped(kmem_return_call)) == (
                                                            0x528000c0, 0x97fff04e, 0xf0ffb440,
                                                            0x91173400, 0x97f438e9, 0x97ffff58)
                                                        assert le_u32(binary, mapped(0xfffffff0079d8f74)) == 0xb90282b3
                                                        video_symbols["kmem_startup_phase"] = (
                                                            0xfffffff007169280, "s _startup_phase")
                                                        if vm_fault_fdt is not None:
                                                            vm_fault_return_call = 0xfffffff0079dcd58
                                                            assert struct.unpack_from("<3I", binary, mapped(kmem_startup_return_call + 12)) == (
                                                                0x97ffff58, 0x528000e0, 0x97fff048)
                                                            assert le_u32(binary, mapped(0xfffffff0079dcb18)) == 0xf9043528
                                                            video_symbols.update({
                                                                "vm_fault_threshold": (0xfffffff007a76868, "S _vm_hard_throttle_threshold"),
                                                                "vm_fault_sane_size": (0xfffffff007a8c1e8, "S _sane_size"),
                                                            })
                                                            if vm_mem_fdt is not None:
                                                                vm_zalloc_return_call = vm_fault_return_call + 8
                                                                vm_mem_return_call = 0xfffffff0072c7b54
                                                                # The video profile already bypasses this BCM2837-only block.
                                                                vm_trace_start = 0xfffffff0079a6018
                                                                vm_trace_end = 0xfffffff0079a6094
                                                                assert le_u32(binary, mapped(vm_trace_start)) == 0x72a781e0
                                                                assert le_u32(binary, mapped(vm_trace_end - 4)) == 0x94010424
                                                                assert le_u32(binary, mapped(vm_zalloc_return_call)) == 0xd0ffbc88
                                                                assert video_symbols["kmem_kernel_map"][0] & ~0xfff == 0xfffffff00716e000
                                                                assert struct.unpack_from("<3I", binary, mapped(vm_mem_return_call - 4)) == (
                                                                    0x941c5460, 0xb0003e28, 0xd503201f)
                                                                assert struct.unpack_from("<3I", binary, mapped(0xfffffff0079dcd84)) == (
                                                                    0xa9417bfd, 0x910083ff, 0xd65f03c0)
            if boot_oslog_fdt is not None:
                # The original ATM and OSLOG calls stay in place.
                boot_oslog_hooks = (
                    (0xfffffff0072c7b98, 0xb9428688, "boot_machine_info_done"),
                    (0xfffffff0072c7bd4, 0x52800180, "boot_atm_done"),
                    (0xfffffff0072c7bdc, 0xb9428688, "boot_oslog_done"),
                )
                assert le_u32(binary, mapped(0xfffffff0072c7b94)) == 0x29002928
                assert le_u32(binary, mapped(0xfffffff0072c7bd0)) == 0x94018c98
                assert le_u32(binary, mapped(0xfffffff0072c7bd8)) == 0x941c44a9
                for at, original, _ in boot_oslog_hooks:
                    assert le_u32(binary, mapped(at)) == original
                video_symbols["boot_mem_size"] = (0xfffffff007a8c1d0, "S _mem_size")
            if boot_mach_ipc:
                # startup.c:454-493 and the pinned _kernel_bootstrap.
                # Keep the native calls and observe their return sites.
                boot_mach_ipc_hooks = (
                    (0xfffffff0072c7c18, 0x941c7a62, 0xb9428688, "boot_ubsan_done", 779),
                    (0xfffffff0072c7c60, 0x94047da4, 0xd2800000, "boot_telemetry_done", 780),
                    (0xfffffff0072c7cf0, 0x94046105, 0xb9428688, "boot_console_done", 781),
                    (0xfffffff0072c7d2c, 0x97fddb21, 0xb9428688, "boot_stackshot_done", 782),
                    (0xfffffff0072c7d68, 0x97ffabd8, 0xb9428688, "boot_sched_done", 783),
                    (0xfffffff0072c7da4, 0x941b7f50, 0x528001a0, "boot_mac_policy_done", 784),
                    (0xfffffff0072c7dac, 0x941c4435, 0xb9428688, "boot_mach_ipc_done", 785),
                )
                for at, native_call, original, _, _ in boot_mach_ipc_hooks:
                    assert struct.unpack_from("<2I", binary, mapped(at - 4)) == (native_call, original)
            if continuous:
                # The stock tree lacks a validated bus clock for the legacy
                # Apple clock discovery. Retain the existing CNTFRQ path.
                early_clock_call = 0xfffffff0079a5d64
                assert le_u32(binary, mapped(early_clock_call)) == 0x97fffce0
                # A non-null target denotes a displaced BL. Its witness
                # tail-branches so the native callee returns to its caller.
                continuous_sites = (
                    (0xfffffff0072c7e5c, 0xb9428688, None, "machine_init_return", 786),
                    (0xfffffff0072c81fc, 0x940001b4, 0xfffffff0072c88cc, "load_context_enter", 787),
                    (0xfffffff0072c8370, 0xd10143ff, None, "bootstrap_thread_enter", 788),
                    (0xfffffff0072c8620, 0x941b747a, 0xfffffff0079a5808, "iokit_enter", 789),
                    (0xfffffff0072c8624, 0x94054dac, 0xfffffff00741bcd4, "iokit_return", 790),
                    (0xfffffff0072c8648, 0x9403e838, 0xfffffff0073c2728, "screen_acquired", 791),
                    (0xfffffff0072c87cc, 0x9401550e, 0xfffffff00731dc04, "lockdown_return", 792),
                    (0xfffffff0076e81b8, 0xd10483ff, None, "bsd_entry", 793),
                )
                if args.trace_iokit:
                    # pexpert/arm/pe_init.c PE_init_iokit and
                    # iokit/Kernel/IOStartIOKit.cpp InitIOKit. Keep ABI and
                    # argument/return registers intact at each boundary.
                    continuous_sites += (
                        (0xfffffff0079a5838, 0x9111c108, None, "pe_printf_return", 794),
                        (0xfffffff0079a5ba0, 0x97fd03a6, 0xfffffff0078e6a38, "init_iokit_enter", 795),
                        (0xfffffff0078e6a78, 0x97ff1388, 0xfffffff0078ab898, "iolib_return", 796),
                        (0xfffffff0078e6a7c, 0x94019261, 0xfffffff00794b400, "libkern_return", 797),
                        (0xfffffff0078e6ad0, 0xaa1303e1, None, "root_nub_init_enter", 798),
                        (0xfffffff0078e6adc, 0xf9414a80, None, "root_nub_init_ok", 799),
                        (0xfffffff0078e6b34, 0x9403b872, 0xfffffff0079d4cfc, "root_nub_init_panic", 800),
                        (0xfffffff0079a5ba4, 0x97fd03e5, 0xfffffff0078e6b38, "configure_iokit_enter", 801),
                        (0xfffffff0079a5ba8, 0xa9467bfd, None, "configure_iokit_return", 802),
                    )
                if args.trace_libkern or trace_postmodload:
                    # OSRuntime.cpp:137–155, 182–245 and 480–526. The
                    # constructor loop's BLR uses x8 as its original target.
                    continuous_sites += (
                        (0xfffffff0078e6a78, 0x97ff1388, 0xfffffff0078ab898, "iolib_return", 794),
                        (0xfffffff0078ab8bc, 0xd2800000, None, "metaclass_locks_return", 795),
                        (0xfffffff0078ab994, 0xaa0003f8, None, "premodload_nonnull", 796),
                        (0xfffffff0078abe2c, 0xd63f0100, "x8", "constructor_enter", 797),
                        (0xfffffff0078abe30, 0xf100075a, None, "constructor_return", 798),
                        (0xfffffff0078ab9ec, 0x97ff76f2, 0xfffffff0078895b4, "postmodload_enter", 799),
                        (0xfffffff0078ab8cc, 0x52800029, None, "cpp_runtime_ok", 800),
                        (0xfffffff0078ab8f8, 0x9404a501, 0xfffffff0079d4cfc, "cpp_runtime_panic", 801),
                        (0xfffffff0078e6a7c, 0x94019261, 0xfffffff00794b400, "libkern_return", 802),
                    )
                postmodload_sites = ()
                if trace_postmodload:
                    # OSMetaClass.cpp:818–978, OSRuntime.cpp and IOStartIOKit.cpp.
                    # Only replay non-PC-relative instructions at non-call sites.
                    postmodload_body = (0xfffffff0078895b4, 0xd10243ff, None, "postmodload_body", 803)
                    postmodload_setup = (
                        (0xfffffff007889744, 0xb949b6e9, None, "postmodload_handle_ok", 804),
                        (0xfffffff007889760, 0x94001547, 0xfffffff00788ec7c, "class_dict_create", 805),
                        (0xfffffff007889768, 0xf9008900, None, "class_dict_return", 806),
                        (0xfffffff007889770, 0xf9400008, None, "class_dict_nonnull", 807),
                        (0xfffffff007889788, 0xf94086c8, None, "class_dict_options_return", 808),
                        (0xfffffff007889794, 0xaa0003f3, None, "kext_name_symbol_return", 809),
                        (0xfffffff0078897a8, 0x940031f8, 0xfffffff007895f88, "kernel_kext_lookup", 810),
                        (0xfffffff0078897b8, 0xf9413f40, None, "kernel_kext_found", 811),
                        (0xfffffff0078897c0, 0xf94086c8, None, "duplicate_scan_enter", 812),
                    )
                    if args.trace_postmodload_scan:
                        # OSMetaClass.cpp:871–918. Reuse the tiles for the
                        # verified dictionary setup between entry and registration.
                        postmodload_setup = (
                            (0xfffffff0078897c0, 0xf94086c8, None, "duplicate_scan_enter", 804),
                            (0xfffffff007889800, 0xf9408b40, None, "scan_class_pointer_loaded", 805),
                            (0xfffffff007889810, 0xd63f0100, "x8", "scan_dictionary_lookup_enter", 806),
                            (0xfffffff007889818, 0xaa0003f5, None, "scan_dictionary_match", 807),
                            (0xfffffff0078899e8, 0xf94086c8, None, "scan_duplicate_class", 808),
                            (0xfffffff007889838, 0x52800008, None, "scan_superclass_enter", 809),
                            (0xfffffff007889848, 0xb9411b69, None, "scan_superclass_end", 810),
                            (0xfffffff00788992c, 0x97e83503, 0xfffffff007296d38, "scan_unlock_enter", 811),
                            (0xfffffff007889930, 0xf94086c8, None, "scan_unlock_return", 812),
                        )
                    postmodload_entry = (postmodload_body,)
                    if args.trace_postmodload_iterations:
                        # OSMetaClass.cpp:879–918 and the pinned Mach-O. The
                        # live x25 is the zero-based index until the ADD at the back edge.
                        postmodload_entry = ()
                        postmodload_setup = (
                            (0xfffffff0078899e8, 0xf94086c8, None, "scan_duplicate_class", 806),
                            (0xfffffff007889928, 0xf9413f40, None, "scan_complete", 807),
                            (0xfffffff00788992c, 0x97e83503, 0xfffffff007296d38, "scan_unlock_enter", 811),
                            (0xfffffff007889930, 0xf94086c8, None, "scan_unlock_return", 812),
                            (0xfffffff0078897f8, 0xf9400d08, None, "scan_class_array_read", scan_iteration_first_tile),
                            (0xfffffff007889800, 0xf9408b40, None, "scan_class_pointer_loaded", scan_iteration_first_tile + 1),
                            (0xfffffff007889848, 0xb9411b69, None, "scan_superclass_end", scan_iteration_first_tile + 2),
                            (0xfffffff007889854, 0xb9011b68, None, "scan_depth_store_enter", scan_iteration_first_tile + 3),
                            (0xfffffff0078897e4, 0x91000739, None, "scan_iteration_advance", scan_iteration_first_tile + 4),
                        )
                    postmodload_sites = (*postmodload_entry, *postmodload_setup,
                        (0xfffffff007889948, 0xf94086c8, None, "class_registration_enter", 813),
                        (0xfffffff0078899b0, 0x91000718, None, "class_add_ok", 814),
                        (0xfffffff0078899e0, 0xb909b6ff, None, "class_registration_unlocked", 815),
                        (0xfffffff007889644, 0xf94086c8, None, "kext_release_done", 816),
                        (0xfffffff0078896a8, 0x97e835a4, 0xfffffff007296d38, "stalled_lock_release", 817),
                        (0xfffffff0078896b0, 0xa9487bfd, None, "postmodload_epilogue", 818),
                        (0xfffffff0078ab9f4, 0xaa0003f4, None, "postmodload_error_return", 819),
                        (0xfffffff0078e6adc, 0xf9414a80, None, "root_nub_init_ok", 820),
                        (0xfffffff0079a5ba4, 0x97fd03e5, 0xfffffff0078e6b38, "configure_iokit_enter", 821),
                        (0xfffffff0079a5ba8, 0xa9467bfd, None, "configure_iokit_return", 822),
                    )
                    if args.trace_postmodload_values or trace_failure:
                        # OSMetaClass.cpp:879–918 and the pinned Mach-O: w9 is
                        # the nonzero count after CBZ, x25 the current index
                        # until the native back-edge ADD.
                        postmodload_sites = (
                            (0xfffffff0078897cc, 0xd2800019, None, "scan_count", scan_value_first_tile),
                            (0xfffffff0078897f8, 0xf9400d08, None, "scan_latest_entry", scan_value_first_tile + 1),
                            (0xfffffff0078897e4, 0x91000739, None, "scan_latest_advance", scan_value_first_tile + 2),
                            (0xfffffff0078899e8, 0xf94086c8, None, "scan_duplicate_class", 806),
                            (0xfffffff007889928, 0xf9413f40, None, "scan_complete", 807),
                            (0xfffffff00788992c, 0x97e83503, 0xfffffff007296d38, "scan_unlock_enter", 811),
                            (0xfffffff007889930, 0xf94086c8, None, "scan_unlock_return", 812),
                            *(site for site in postmodload_sites if 813 <= site[4] <= 822
                              and site[3] not in {"kext_release_done", "stalled_lock_release"}),
                        )
                    if trace_failure:
                        # Preserve scan completion evidence without executing a drawing
                        # routine for each metaclass or its native index increment.
                        postmodload_sites = tuple(site for site in postmodload_sites
                                                  if site[4] < scan_value_first_tile
                                                  and site[3] not in {"scan_unlock_enter", "root_nub_init_ok"})
                        sites = failure_sites if args.trace_boot_failure else (panic_frame_site,)
                        for at, original, _ in sites:
                            assert le_u32(binary, mapped(at)) == original
                    if args.run_bsd:
                        # bsd/kern/bsd_init.c and the pinned Mach-O: resume
                        # bsd_init's prologue and observe vfsinit returning.
                        # Fence root lookup and mount at their native call sites.
                        postmodload_sites = (
                            *(site for site in postmodload_sites
                              if site[3] not in {"configure_iokit_enter", "configure_iokit_return",
                                                 "postmodload_epilogue"}),
                            (0xfffffff0076e8618, 0xb9002bff, None, "bsd_vfsinit_return", 821),
                            (0xfffffff0076e8898, 0x940a5b99, 0xfffffff00797f6fc, "bsd_before_root", 822),
                            (0xfffffff0076e88dc, 0x97f6c4a8, 0xfffffff007499b7c, "bsd_before_mount", 823),
                        )
                    # File-backed alignment between the final panic call in
                    # mask_user_saved_state_cpsr and the low reset vector.
                    postmodload_trace_start = 0xfffffff007417e28
                    postmodload_trace_end = 0xfffffff007418000
                    assert le_u32(binary, mapped(postmodload_trace_start - 4)) == 0x94172557
                    assert f"{postmodload_trace_end:016x} S _LowResetVectorBase\n" in symtab
                    assert not any(binary[mapped(postmodload_trace_start):mapped(postmodload_trace_end)])
                assert le_u32(binary, mapped(0xfffffff0072c7e58)) == 0x94054f27
                assert le_u32(binary, mapped(0xfffffff0072c8860)) == 0x94107e56
                for at, original, target, _, _ in continuous_sites + postmodload_sites:
                    assert le_u32(binary, mapped(at)) == original
                    if isinstance(target, int):
                        assert binary[mapped(at):mapped(at) + 4] == branch(at, target, link=True)
                    elif target == "x8":
                        assert original == 0xd63f0100  # blr x8
            if zalloc_fdt is not None:
                # The tail of the ARM64 lock code is zero-filled alignment padding
                # before the exception vectors in the fixed executable segment.
                zalloc_trace_start = 0xfffffff007413b34
                zalloc_trace_end = 0xfffffff007414000
                assert le_u32(binary, mapped(zalloc_trace_start - 4)) == 0x941734d7
                assert f"{zalloc_trace_end:016x} S _ExceptionVectorsBase\n" in symtab
                assert not any(binary[mapped(zalloc_trace_start):mapped(zalloc_trace_end)])
                callback_enter, callback_return = 0xfffffff0079d8f28, 0xfffffff0079d8f30
                assert struct.unpack_from("<4I", binary, mapped(callback_enter)) == (
                    0xa94082e8, 0xd63f0100, 0x910062f7, 0xf904f6d7)
                zalloc_stage_calls = (
                    (0xfffffff0079db948, 0xfffffff0079dae58, "zalloc_metadata"),
                    (0xfffffff0079db11c, 0xfffffff0072fa08c, "zalloc_meta_populate"),
                    (0xfffffff0079db1d8, 0xfffffff007357e00, "zalloc_memory_populate"),
                )
                for at, target, name in zalloc_stage_calls:
                    assert binary[mapped(at):mapped(at) + 4] == branch(at, target, link=True)
                    video_symbols[name] = (target, {
                        "zalloc_metadata": "s _zone_metadata_init",
                        "zalloc_meta_populate": "s _zone_meta_populate",
                        "zalloc_memory_populate": "s _kernel_memory_populate",
                    }[name])
                kalloc_stages = ()
                if (args.vm_kalloc_trace is not None or args.vm_kalloc_fixed_trace is not None or
                        args.vm_kalloc_zone_trace is not None):
                    # kalloc.c:2018-2058 and the locked Mach-O _kalloc_init.
                    kalloc_stages = (
                        (0xfffffff0079d78bc, 0xfffffff0079d54f8, "kalloc_data_heap", "_kalloc_zone_init", True, ()),
                        (0xfffffff0079d78e4, 0xfffffff0079d54f8, "kalloc_shared_heap", "_kalloc_zone_init", True, ()),
                        (0xfffffff0079d7910, 0xfffffff007356b90, "kalloc_scratch_alloc", "_kmem_alloc_guard", True, ()),
                        (0xfffffff0079d791c, 0xfffffff0079d7370, "kalloc_fixed_views", "_kalloc_type_view_init_fixed", True, ()),
                        (0xfffffff0079d7928, 0xfffffff0079e7120, "kalloc_scratch_zero", "_bzero", True, ()),
                        (0xfffffff0079d7934, 0xfffffff0079d7694, "kalloc_var_views", "_kalloc_type_view_init_var", True, ()),
                        (0xfffffff0079d7958, 0xfffffff0073594e0, "kalloc_scratch_free", "_kmem_free_guard", False, ()),
                        (0xfffffff0079d55a8, 0xfffffff0072fa504, "kalloc_heap_name", "_zalloc_permanent_tag", True,
                         ("kalloc_data_heap", "kalloc_shared_heap")),
                        (0xfffffff0079d55ec, 0xfffffff007301ba4, "kalloc_heap_zone", "_zone_create_ext", True,
                         ("kalloc_data_heap", "kalloc_shared_heap")),
                        (0xfffffff007356dc8, 0xfffffff0073bb380, "kalloc_scratch_pages", "_vm_page_alloc_list", True,
                         ("kalloc_scratch_alloc",)),
                        (0xfffffff007356e90, 0xfffffff007359634, "kalloc_scratch_policy", "_kmem_apply_security_policy", True,
                         ("kalloc_scratch_alloc",)),
                        (0xfffffff007356eac, 0xfffffff00735fcd4, "kalloc_scratch_space", "_vm_map_find_space", True,
                         ("kalloc_scratch_alloc",)),
                        (0xfffffff0073570f8, 0xfffffff0073577a8, "kalloc_scratch_populate",
                         "_kernel_memory_populate_object_and_unlock", True, ("kalloc_scratch_alloc",)),
                    )
                    if args.vm_kalloc_fixed_trace is not None:
                        # Keep the outer boundaries and reuse the previously
                        # verified inner heap/scratch tiles for fixed views.
                        kalloc_stages = kalloc_stages[:7] + (
                            (0xfffffff0079d737c, 0xfffffff0073ebcbc, "kalloc_fixed_random",
                             "_early_random", True, ()),
                            (0xfffffff0079d73d0, 0xfffffff0079d5de0, "kalloc_fixed_parse",
                             "_kalloc_type_view_parse", True, ()),
                            (0xfffffff0079d740c, 0xfffffff0077aae6c, "kalloc_fixed_sort",
                             "_qsort", True, ()),
                            (0xfffffff0079d7420, 0xfffffff0079d6554, "kalloc_fixed_iterators",
                             "_kalloc_type_create_iterators_fixed", True, ()),
                            (0xfffffff0079d7434, 0xfffffff0079d70ac, "kalloc_fixed_zones",
                             "_kalloc_type_create_zones_fixed", False, ()),
                            (0xfffffff0079d5e20, 0xfffffff0079a4dd0, "kalloc_fixed_format",
                             "_PE_get_primary_kc_format", True, ("kalloc_fixed_parse",)),
                            (0xfffffff0079d5f60, 0xfffffff0079d5bb8, "kalloc_fixed_copy_static",
                             "_kalloc_type_view_copy", True, ("kalloc_fixed_parse",)),
                            (0xfffffff0079d5fa4, 0xfffffff0079d5bb8, "kalloc_fixed_copy_kcgen",
                             "_kalloc_type_view_copy", True, ("kalloc_fixed_parse",)),
                            (0xfffffff0079d5fc0, 0xfffffff0078c3560, "kalloc_fixed_prelink",
                             "_getsectbynamefromheader", True, ("kalloc_fixed_parse",)),
                        )
                        assert struct.unpack_from("<2I", binary, mapped(0xfffffff0079d5df8)) == (
                            0xa90e7bfd, 0x910383fd)

                    if args.vm_kalloc_zone_trace is not None:
                        # kalloc.c:1747-1828 and the pinned Mach-O. Keep the
                        # enclosing calls, then trace native zone policy and
                        # each class's construction without changing results.
                        kalloc_stages = kalloc_stages[:7] + (
                            (0xfffffff0079d7434, 0xfffffff0079d70ac, "kalloc_fixed_zones",
                             "_kalloc_type_create_zones_fixed", False, ()),
                            (0xfffffff0079d713c, 0xfffffff00728eb38, "kalloc_zone_policy",
                             "_kalloc_type_apply_policy", True, ()),
                            (0xfffffff0079d71c8, 0xfffffff0079d6c20, "kalloc_zone_for_size",
                             "_kalloc_type_create_zone_for_size", True, ()),
                            (0xfffffff0079d6f88, 0xfffffff0079d6e08, "kalloc_distribute_skip_list",
                             "_kalloc_type_build_skip_list", True, ()),
                            (0xfffffff0079d6fa0, 0xfffffff0079d6d44, "kalloc_distribute_zone_count",
                             "_kalloc_type_zones_for_type", True, ()),
                            (0xfffffff0079d72a4, 0xfffffff0079d6f44, "kalloc_zone_distribute",
                             "_kalloc_type_distribute_zone_for_type", True, ()),
                            (0xfffffff0079d6fec, 0xfffffff00728e834, "kalloc_distribute_assign_direct",
                             "_kalloc_type_assign_zone_fixed", True, ()),
                            (0xfffffff0079d7084, 0xfffffff00728e834, "kalloc_distribute_assign_loop",
                             "_kalloc_type_assign_zone_fixed", True, ()),
                            (0xfffffff0079d7338, 0xfffffff0079d4d30, "kalloc_zone_assert_count",
                             "_Assert", True, ()),
                            (0xfffffff0079d7350, 0xfffffff0079d4d30, "kalloc_zone_assert_shuffle",
                             "_Assert", True, ()),
                            (0xfffffff0079d7368, 0xfffffff0079d4d30, "kalloc_zone_assert_used",
                             "_Assert", True, ()),
                            (0xfffffff0079d736c, 0xfffffff0079e5dd0, "kalloc_zone_stack_check",
                             "___stack_chk_fail", True, ()),
                        )

                        # The distribute call has two stack-passed zone pointers.
                        # Check both the caller's store and callee's load.
                        assert le_u32(binary, mapped(0xfffffff0079d7288)) == 0xa90027eb
                        assert le_u32(binary, mapped(0xfffffff0079d6f7c)) == 0xa9414fb5

                    # Scoped wrappers rely on these two frame chains and the leaf
                    # kmem_alloc_guard's tail branch. Fail closed if they change.
                    assert struct.unpack_from("<2I", binary, mapped(0xfffffff007356bb0)) == (
                        0xa90d7bfd, 0x910343fd)
                    assert le_u32(binary, mapped(0xfffffff007356b94)) == 0x14000001
                    assert struct.unpack_from("<2I", binary, mapped(0xfffffff0079d5510)) == (
                        0xa90d7bfd, 0x910343fd)
                    symbol_names = {}
                    for line in symtab.splitlines():
                        fields = line.split(maxsplit=2)
                        if len(fields) == 3:
                            address, kind, symbol = fields
                            symbol_names[(address, symbol)] = kind
                    for at, target, name, symbol, link, _ in kalloc_stages:
                        assert binary[mapped(at):mapped(at) + 4] == branch(at, target, link=link)
                        kind = symbol_names[(f"{target:016x}", symbol)]
                        video_symbols[name] = (target, f"{kind} {symbol}")
            video_symbols.update({
                "vm_alloc_native": (0xfffffff0073aef00, "s _pmap_steal_memory_internal"),
                "vm_alloc_pte": (0xfffffff007325ab8, "s _pmap_pte"),
                "vm_alloc_pmap": (0xfffffff00716fb90, "S _kernel_pmap"),
                "vm_alloc_virt_start": (0xfffffff007a8a6e8, "S _virtual_space_start"),
                "vm_alloc_virt_end": (0xfffffff007a8a6f0, "S _virtual_space_end"),
                "vm_alloc_shift": (0xfffffff007171120, "S _PAGE_SHIFT_CONST"),
                "vm_alloc_phys_base": (0xfffffff007171108, "S _gPhysBase"),
                "vm_alloc_phys_size": (0xfffffff007171128, "S _gPhysSize"),
                "vm_alloc_phase": (0xfffffff007169280, "s _startup_phase"),
                "vm_alloc_counts": (0xfffffff00716ea54, "S _vm_page_bucket_count"),
                "vm_alloc_buckets": (0xfffffff00716ea78, "S _vm_page_buckets"),
            })
        for address, name in video_symbols.values():
            assert f"{address:016x} {name}\n" in symtab

asm=out/'entry.S'
asm.write_text(r'''// SPDX-License-Identifier: BSD-2-Clause-Patent
// In-memory startup witness for the audited ARM64 source build.
// DarwinBoot enters with x0=boot_args and x12=verified splash base.
.text
.p2align 2
.global _start, first_cpu_witness
_start:
    mrs x9, CurrentEL
    cmp x9, #4
    b.ne halt
    mov x17, #0xfc400000
    cmp x12, x17
    b.ne halt
    mrs x9, sctlr_el1
    tbz x9, #0, halt
    adr x10, transition
    at s1e1r, x10
    isb
    mrs x11, par_el1
    tbnz x11, #0, halt
    ubfx x11, x11, #12, #40
    cmp x11, x10, lsr #12
    b.ne halt
    bic x9, x9, #1
    bic x9, x9, #4
    bic x9, x9, #0x1000
    dsb sy
    .p2align 6
transition:
    msr sctlr_el1, x9
    isb
    tlbi vmalle1
    dsb sy
    isb
    mrs x9, sctlr_el1
    mov x10, #0x1005
    tst x9, x10
    b.ne halt

    // DarwinBoot BootArgs.h places Video at 0x28. The six values
    // are base, display mode, row bytes, width, height and depth.
    ldr x10, [x0, #0x28]
    cmp x10, x17
    b.ne halt
    ldp x10, x11, [x0, #0x38]
    mov x13, #5760
    cmp x10, x13
    b.ne halt
    cmp x11, #1440
    b.ne halt
    ldp x10, x11, [x0, #0x48]
#if defined(SHENNONG_ARM_INIT_VIDEO)
    cmp x10, #3200
    b.ne halt
#elif defined(SHENNONG_BOOTSTRAP_MMU)
    cmp x10, #650
#elif defined(SHENNONG_BOOTSTRAP_TABLES)
    cmp x10, #600
#elif defined(SHENNONG_BOOTSTRAP_STACK)
    cmp x10, #550
#else
    cmp x10, #500
#endif
#ifndef SHENNONG_ARM_INIT_VIDEO
    b.lo halt
#endif
    cmp x11, #32
    b.ne halt

    // Solid cyan spans rows 400–449 after XNU entry with MMU off.
    ldr x13, =(5760 * 400)
    add x13, x17, x13
    mov x14, #36000
    mov w15, #0xffff
    movk w15, #0xff00, lsl #16
1:
    stp w15, w15, [x13], #8
    subs x14, x14, #1
    b.ne 1b
    dsb sy
    b xnu_first_cpu

first_cpu_witness:
#ifdef SHENNONG_BOOT_ARGS
    // Compare the original VBAR write and boot_args results before touching
    // the bootstrap stacks or page tables. X0 still holds the vector address.
    isb
    mrs x9, vbar_el1
    cmp x9, x0
    b.ne failed
    tst x9, #0x7ff
    b.ne failed

    // The slot-B firmware fixture sets revision/version to 2, uses the linked
    // Mach-O base and advertises DarwinBoot's 256 MiB diagnostic window.
    ldr w9, [x20]
    mov w10, #2
    movk w10, #2, lsl #16
    cmp w9, w10
    b.ne failed
    ldr x9, =xnu_virtual_base
    cmp x22, x9
    b.ne failed
    adr x10, _start
    subs x10, x10, x23
    b.lo failed
    ldr x9, =xnu_entry_offset
    cmp x10, x9
    b.ne failed
    mov x9, #0x10000000
    cmp x24, x9
    b.ne failed
    cbnz x26, failed

#ifdef SHENNONG_BOOTSTRAP_STACK
    mov x16, #1
#endif
    // Magenta reports the VBAR and arguments passed. Red reports a mismatch.
    mov w15, #0x00ff
    movk w15, #0xffff, lsl #16
    b draw_result
failed:
#ifdef SHENNONG_BOOTSTRAP_STACK
    mov x16, #0
#endif
    mov w15, #0
    movk w15, #0xffff, lsl #16
draw_result:
    mov x17, #0xfc400000
    ldr x13, =(5760 * 450)
    add x13, x17, x13
    mov x14, #36000
#else
    // Reached after the original OSLAR_EL1, DAIFSet and x20 setup.
    // The orange rectangle spans rows 450–499.
    mov x17, #0xfc400000
    ldr x13, =(5760 * 450)
    add x13, x17, x13
    mov x14, #36000
    mov w15, #0x8000
    movk w15, #0xffff, lsl #16
#endif
2:
    stp w15, w15, [x13], #8
    subs x14, x14, #1
    b.ne 2b
    dsb sy
#ifdef SHENNONG_BOOTSTRAP_STACK
    cbz x16, halt
    // The hook replaced this original instruction. Replay it and continue
    // at the next native instruction to avoid reentering the argument check.
    msr TPIDRRO_EL0, xzr
    b xnu_stack_resume

.global bootstrap_stack_witness
bootstrap_stack_witness:
    // The native sequence writes linked virtual addresses before enabling
    // translation. Read registers only. The diagnostic never uses either SP.
    mrs x9, SPSel
    cbnz x9, stack_failed
    mov x9, sp
    ldr x10, =xnu_intstack_top
    cmp x9, x10
    b.ne stack_failed
    msr SPSel, #1
    mov x9, sp
    msr SPSel, #0
    ldr x10, =xnu_excepstack_top
    cmp x9, x10
    b.ne stack_failed
#ifdef SHENNONG_BOOTSTRAP_TABLES
    mov x16, #1
#endif
    mov w15, #0xffff
    movk w15, #0xffff, lsl #16
    b draw_stack_result
stack_failed:
#ifdef SHENNONG_BOOTSTRAP_TABLES
    mov x16, #0
#endif
    mov w15, #0
    movk w15, #0xffff, lsl #16
draw_stack_result:
    mov x17, #0xfc400000
    ldr x13, =(5760 * 500)
    add x13, x17, x13
    mov x14, #36000
3:
    stp w15, w15, [x13], #8
    subs x14, x14, #1
    b.ne 3b
    dsb sy
#ifdef SHENNONG_BOOTSTRAP_TABLES
    cbz x16, halt

    // aarch64/start.s clears 16 pages at x25 before making descriptors.
    // Verify that the destination is the pinned array in the loaded
    // segment and that none of it reaches the boot_args allocation.
    tst x25, #0xfff
    b.ne tables_guard_failed
    and x9, x23, #0x1fffff
    cmp x9, #0x4000
    b.ne tables_guard_failed
    ldr x9, =(0x171000 + 0x1000 - 0x4000)
    adds x9, x23, x9
    b.cs tables_guard_failed
    cmp x25, x9
    b.ne tables_guard_failed
    adds x9, x25, #16, lsl #12
    b.cs tables_guard_failed
    cmp x9, x20
    b.hi tables_guard_failed
    adds x9, x23, x24
    b.cs tables_guard_failed
    lsr x9, x9, #38
    cbnz x9, tables_guard_failed
    // Replay the original instruction replaced by the pre-write hook.
    mov x0, #0
    b xnu_tables_resume

.global bootstrap_tables_witness
bootstrap_tables_witness:
    // The original code has built the tables and executed DSB ISH.
#ifdef SHENNONG_BOOTSTRAP_MMU
    mov x6, x30
    eor x10, x22, x23
    tst x10, #0x1fffff
    b.ne tables_failed
#endif
    adr x14, _start
    mov x13, x14
    mov x9, x25
    bl read_mapping
    sub x13, x14, x23
    add x13, x13, x22
    add x9, x25, #1, lsl #12
    bl read_mapping
    ldr x13, =xnu_intstack_top
    sub x13, x13, #8
    sub x14, x13, x22
    add x14, x14, x23
    add x9, x25, #1, lsl #12
    bl read_mapping
#ifdef SHENNONG_ARM_INIT
    // Check the live translations before allowing the C prologue to write RAM.
    ldr x13, =xnu_arm_init
    cmp x13, x6
    b.ne tables_failed
    bl arm_init_read_mapping
    ldr x13, =xnu_arm_init_post
    bl arm_init_read_mapping
    ldr x13, =xnu_intstack_top
    sub x13, x13, #0xd0
    bl arm_init_read_mapping
    ldr x13, =xnu_arm_init_guard
    bl arm_init_read_mapping
    ldr x13, =xnu_exception_vectors
    bl arm_init_read_mapping
    subs x13, x20, x23
    b.lo tables_failed
    add x13, x13, x22
    bl arm_init_read_mapping
    add x13, x13, #0x1f
    bl arm_init_read_mapping
#endif
#ifdef SHENNONG_BOOTSTRAP_MMU
    mov x30, x6
    mov x16, #1
#endif
    mov w15, #0xff
    movk w15, #0xff00, lsl #16
    b draw_tables_result
tables_guard_failed:
#ifdef SHENNONG_BOOTSTRAP_MMU
    mov x16, #0
#endif
    mov w15, #0x8000
    movk w15, #0xffff, lsl #16
    b draw_tables_result
tables_failed:
#ifdef SHENNONG_BOOTSTRAP_MMU
    mov x16, #0
#endif
    mov w15, #0
    movk w15, #0xffff, lsl #16
draw_tables_result:
    mov x17, #0xfc400000
    ldr x13, =(5760 * 550)
    add x13, x17, x13
    mov x14, #36000
4:
    stp w15, w15, [x13], #8
    subs x14, x14, #1
    b.ne 4b
    dsb sy
#ifdef SHENNONG_BOOTSTRAP_MMU
    cbnz x16, xnu_common_start
#endif
    b halt

// x9 is the L1 root, x13 the address to translate, x14 the expected PA.
read_mapping:
    ubfx x10, x13, #30, #8
    ldr x11, [x9, x10, lsl #3]
#ifdef SHENNONG_BOOTSTRAP_MMU
    // Only accept the exact table attributes emitted by the pinned build.
    bic x10, x11, #0xfffffffff000
#else
    and x10, x11, #0xfff
#endif
    cmp x10, #3
    b.ne tables_failed
    and x12, x11, #0xfffffffff000
    add x10, x25, #2, lsl #12
    cmp x12, x10
    b.lo tables_failed
    add x10, x25, #16, lsl #12
    cmp x12, x10
    b.hs tables_failed
    ubfx x10, x13, #21, #9
    ldr x11, [x12, x10, lsl #3]
#ifdef SHENNONG_BOOTSTRAP_MMU
    bic x10, x11, #0xffffffe00000
#else
    and x10, x11, #0x7ff
#endif
    cmp x10, #0x601
    b.ne tables_failed
    and x11, x11, #0xffffffe00000
    and x10, x13, #0x1fffff
    orr x11, x11, x10
    cmp x11, x14
    b.ne tables_failed
    ret
#ifdef SHENNONG_ARM_INIT
arm_init_read_mapping:
    subs x14, x13, x22
    b.lo tables_failed
    cmp x14, x24
    b.hs tables_failed
    adds x14, x14, x23
    b.cs tables_failed
    add x9, x25, #1, lsl #12
    b read_mapping
#endif
#ifdef SHENNONG_BOOTSTRAP_MMU
.global mmu_pre_witness
mmu_pre_witness:
    // Read back the native register writes while the old physical display
    // path is still usable. No load or store uses either bootstrap SP.
    mrs x9, tcr_el1
    ldr x10, =0x22a51a251a
    cmp x9, x10
    b.ne mmu_failed
    mrs x9, ttbr0_el1
    cmp x9, x25
    b.ne mmu_failed
    mrs x9, ttbr1_el1
    add x10, x25, #1, lsl #12
    cmp x9, x10
    b.ne mmu_failed
    mrs x9, mair_el1
    ldr x10, =0x0c0804ff00bb44ff
    cmp x9, x10
    b.ne mmu_failed
    mov w15, #0xff00
    movk w15, #0xffff, lsl #16
    bl draw_mmu_result
    // The call only uses scratch registers. Restore the native return target.
    mov x30, x19
    movk x0, #0, lsl #48
    b xnu_mmu_resume

#ifdef SHENNONG_ARM_INIT
.global arm_init_witness
arm_init_witness:
    // The native RET reached high virtual memory and the prologue ran.
    // Check its actual stack stores and read the original virtual boot_args.
    adr x10, arm_init_witness
    lsr x10, x10, #48
    add x10, x10, #1
    tst x10, #0xffff
    b.ne arm_init_failed
    mrs x9, sctlr_el1
    mov x10, #0x1005
    and x11, x9, x10
    cmp x11, x10
    b.ne arm_init_failed
    mrs x10, vbar_el1
    ldr x11, =xnu_exception_vectors
    cmp x10, x11
    b.ne arm_init_failed
    ldr x10, =xnu_intstack_top
    sub x10, x10, #0xd0
    cmp sp, x10
    b.ne arm_init_failed
#ifndef SHENNONG_VM_RETURN
    // Earlier hardware checkpoints cover the frame pointer and saved LR.
    add x10, x10, #0xc0
    cmp x29, x10
    b.ne arm_init_failed
    ldr x10, [sp, #0xc8]
    ldr x11, =xnu_arm_init
    cmp x10, x11
    b.ne arm_init_failed
#endif
    ldur x10, [x29, #-0x58]
    cmp x10, x8
    b.ne arm_init_failed
    add x10, x20, x22
    sub x10, x10, x23
    cmp x0, x10
    b.ne arm_init_failed
    cmp x19, x10
    b.ne arm_init_failed
    ldp x10, x11, [x0, #8]
    cmp x10, x22
    b.ne arm_init_failed
    cmp x11, x23
    b.ne arm_init_failed
#ifdef SHENNONG_PLATFORM_EXPERT
    // Replay the displaced call. The pinned TBI routine consists of RET.
    bl xnu_set_kernel_tbi
    b xnu_arm_init_resume
#else
    mov x16, #1
    b arm_init_return
#endif
arm_init_failed:
    mov x16, #0
arm_init_return:
    mrs x9, sctlr_el1
    adr x8, mmu_identity_return
    sub x8, x8, x22
    add x8, x8, x23
    br x8
#ifdef SHENNONG_PLATFORM_EXPERT
.global boot_copy_witness, pe_return_witness
boot_copy_witness:
    // The original memmove reads the ABI-sized object from DarwinBoot.
    ldr x8, =xnu_const_boot_args
    cmp x0, x8
    b.ne arm_init_failed
    cmp x1, x19
    b.ne arm_init_failed
    cmp x2, #0x480
    b.ne arm_init_failed
    ldp x8, x9, [x19, #8]
    cmp x8, x22
    b.ne arm_init_failed
    cmp x9, x23
    b.ne arm_init_failed
    ldr w8, [x19, #0x68]
#ifdef SHENNONG_BOOT_BSD_ENTRY
    mov w9, #SHENNONG_ADT_SIZE
    cmp w8, w9
#else
    cmp w8, #SHENNONG_ADT_SIZE
#endif
    b.ne arm_init_failed
    ldr x8, [x19, #0x60]
    add x9, x19, #1, lsl #12
    cmp x8, x9
    b.ne arm_init_failed
    sub x10, x8, x22
#ifdef SHENNONG_BOOT_BSD_ENTRY
    mov x11, #SHENNONG_ADT_SIZE
    add x10, x10, x11
#else
    add x10, x10, #SHENNONG_ADT_SIZE
#endif
    ldr x11, [x19, #0x18]
    cmp x10, x11
    b.hi arm_init_failed
    mrs x9, cpacr_el1
    tbz x9, #20, arm_init_failed
    // The ADT is on the page after args. The first word is the root
    // property count, followed by the diagnostic root child count.
#ifdef SHENNONG_BOOT_BSD_ENTRY
    bl boot_adt_check_pages
#else
    at s1e1r, x8
    isb
    mrs x9, par_el1
    tbnz x9, #0, arm_init_failed
    ubfx x9, x9, #12, #40
    sub x10, x8, x22
    add x10, x10, x23
    cmp x9, x10, lsr #12
    b.ne arm_init_failed
#endif
    ldr x9, [x8]
    mov x10, #1
#ifdef SHENNONG_CPU_TOPOLOGY
    movk x10, #SHENNONG_ADT_CHILDREN, lsl #32
#else
    orr x10, x10, #0x100000000
#endif
    cmp x9, x10
    b.ne arm_init_failed
    bl xnu_copy_boot_args
#ifndef SHENNONG_VM_RETURN
    // Compare the full native copy before the original _BootArgs store.
    mov x10, #0
1:
    ldr x8, [x19, x10]
    ldr x9, [x20, x10]
    cmp x8, x9
    b.ne arm_init_failed
    add x10, x10, #8
    cmp x10, #0x480
    b.lo 1b
#endif
    b xnu_copy_resume

pe_return_witness:
#ifndef SHENNONG_VM_RETURN
    // This gate runs after PE_init_platform(FALSE, args) returns.
    ldr x8, =xnu_boot_args_pointer
    ldr x8, [x8]
    cmp x8, x20
    b.ne arm_init_failed
    ldr x9, =xnu_pe_state
    ldr w10, [x9]
    cmp w10, #1
    b.ne arm_init_failed
    ldp x11, x12, [x9, #0x98]
    ldr x13, [x20, #0x60]
    cmp x11, x13
    b.ne arm_init_failed
    cmp x12, x20
    b.ne arm_init_failed
    ldr x10, [x9, #0xa8]
    cmp x10, #SHENNONG_ADT_SIZE
    b.ne arm_init_failed
    ldr x9, =xnu_dt_root
    ldp x11, x12, [x9]
    cmp x11, x13
    b.ne arm_init_failed
    cmp x12, x10
    b.ne arm_init_failed
    ldr x11, [x9, #0x10]
    add x12, x13, x10
    cmp x11, x12
    b.ne arm_init_failed
    ldr w10, [x9, #0x18]
    cmp w10, #1
    b.ne arm_init_failed
#endif
#ifdef SHENNONG_BOOT_TIMER
    b boot_timer_witness
#else
    mov x16, #1
    b arm_init_return
#endif
#endif
#else
.global mmu_post_witness
mmu_post_witness:
    // This branch runs after the original SCTLR write and ISB. Use only
    // registers until back at the identity alias with translation off.
    mrs x9, sctlr_el1
    mov x10, #0x1005
    and x11, x9, x10
    cmp x11, x10
    b.ne mmu_post_failed
    adr x7, mmu_virtual_entry
    sub x7, x7, x23
    add x7, x7, x22
    adr x8, mmu_identity_return
    br x7
mmu_virtual_entry:
    adr x11, mmu_virtual_entry
    cmp x11, x7
    cset x16, eq
    br x8
mmu_post_failed:
    mov x16, #0
#endif
#ifdef SHENNONG_BOOT_TIMER
boot_timer_witness:
    // CNTFRQ_EL0 and MPIDR_EL1 are read at the same EL1 entry under test.
    mrs x27, cntfrq_el0
    mrs x28, mpidr_el1
#if !defined(SHENNONG_VM_TTBR)
    mov w8, #0x4240
    movk w8, #0xf, lsl #16
    udiv x10, x27, x8
    cbz x10, arm_init_failed
    // ceil(log2(ticks per microsecond)) - 1, clamped to zero.
    sub x10, x10, #1
    clz x9, x10
    mov w10, #63
    subs w26, w10, w9
    csel w26, w26, wzr, ge
    cmp w26, #16
    b.hs arm_init_failed

#endif
    // pe_identify_machine returned without arm-io in this bounded ADT.
    // Feed only the timebase consumed by the original WFE configuration.
    ldr x25, =xnu_pe_timebase_hz
    ldr x8, [x25]
    cbnz x8, arm_init_failed
    mrs x24, cntkctl_el1
#if !defined(SHENNONG_VM_TTBR)
    isb
    mrs x21, cntvct_el0
#endif
    str x27, [x25]
    bl xnu_configure_apple_timer
    bl xnu_configure_wfe
#if defined(SHENNONG_VM_TTBR)
    // The native timer calls still run. Prior device tests cover these readbacks.
    bl xnu_init_wfe
    msr cntkctl_el1, x24
    isb
#else
    ldr x8, =xnu_arm64_eventi
    ldr w9, [x8]
    cmp w9, w26
    b.ne boot_timer_restore_failed
    bl xnu_init_wfe
    isb
    mrs x9, cntkctl_el1
    orr x10, x24, x26, lsl #4
    orr x10, x10, #0xf
    cmp x9, x10
    b.ne boot_timer_restore_failed
    mrs x9, cntvct_el0
    cmp x9, x21
    b.ls boot_timer_restore_failed
    mov x16, #1
    b boot_timer_restore
boot_timer_restore_failed:
    mov x16, #0
boot_timer_restore:
    msr cntkctl_el1, x24
    isb
    mrs x9, cntkctl_el1
    cmp x9, x24
    csel x16, x16, xzr, eq
#endif
    str xzr, [x25]
#ifdef SHENNONG_CPU_TOPOLOGY
#if !defined(SHENNONG_VM_TTBR)
    cbz x16, arm_init_return
#endif
    // Full affinity must still match the measured boot core.
    ldr x9, =0xff00ffffff
    and x9, x28, x9
    cmp x9, #SHENNONG_BOOT_AFFINITY
    b.ne arm_init_failed
#ifdef SHENNONG_BOOT_CPU_DATA
    // Resume the original arm_init after the three timer calls.
    // The original parser call re-enters our verifier below.
    b xnu_after_timer
.global topology_call_witness
topology_call_witness:
#endif

    // Run the original parser against the one-core ADT and verify the
    // public topology accessors. This does not start other cores.
    bl xnu_parse_cpu_topology
#if !defined(SHENNONG_VM_ACTIVE)
    bl xnu_cpu_count
    cmp w0, #1
    b.ne arm_init_failed
    bl xnu_cluster_count
    cmp w0, #1
    b.ne arm_init_failed
    bl xnu_boot_cpu_number
    cbnz w0, arm_init_failed
    mov w0, w28
    bl xnu_cpu_number
    cbnz w0, arm_init_failed
#endif
#ifdef SHENNONG_BOOT_CPU_DATA
    b xnu_after_topology

.global boot_cpu_data_witness
boot_cpu_data_witness:
    // The locked arm_init published BootCpuData and installed the native
    // bootstrap thread. Stop before cpu_bootstrap enables further services.
    ldr x8, =xnu_boot_cpu_data
    cmp x19, x8
    b.ne arm_init_failed
    // The active-aperture witness retains the boot CPU and thread identity
    // guards and leaves the already tested topology and stack readbacks out.
#if !defined(SHENNONG_VM_ACTIVE)
    ldr x8, =xnu_master_cpu
    ldr w9, [x8]
    cbnz w9, arm_init_failed
    ldrh w9, [x19]
    cbnz w9, arm_init_failed
    ldp x8, x9, [x19, #0x10]
    ldr x10, =xnu_intstack_top
    cmp x8, x10
    b.ne arm_init_failed
    cmp x9, x10
    b.ne arm_init_failed
    ldr x8, [x19, #0x20]
    ldr x10, =xnu_excepstack_top
    cmp x8, x10
    b.ne arm_init_failed
    ldr x8, =xnu_cpu_data_entries
    ldp x9, x10, [x8]
    cmp x10, x19
    b.ne arm_init_failed
    sub x11, x19, x22
    add x11, x11, x23
    cmp x9, x11
    b.ne arm_init_failed
#endif
    ldr x8, =xnu_bootstrap_thread
    cmp x20, x8
    b.ne arm_init_failed
    mrs x9, tpidr_el1
    cmp x9, x20
    b.ne arm_init_failed
    ldr x9, [x19, #0x28]
    cmp x9, x20
    b.ne arm_init_failed
    ldp x9, x10, [x20, #0x1c8]
    cbnz x9, arm_init_failed
    cmp x10, x19
    b.ne arm_init_failed
    ldr w9, [x20, #0x1d8]
    cbnz w9, arm_init_failed
#ifdef SHENNONG_EARLY_RTCLOCK
    // The minimal ADT has no arm-io clock properties. Supply only the
    // architectural timebase measured at this entry, then let the original
    // rtclock callback publish the ratio and integer divisors.
    ldr x25, =xnu_pe_timebase_hz
    str x27, [x25]
    bl xnu_cpu_bootstrap
    b xnu_resume_rtclock

.global rtclock_return_witness
rtclock_return_witness:
#if !defined(SHENNONG_VM_PROTECTION) && !defined(SHENNONG_VM_TTBR)
    // The protection checkpoint omits these already verified readbacks
    // to fit the original 2,880-byte witness area. Native rtclock still runs.
    ldr x8, =xnu_rtclock_values
    ldp w9, w10, [x8]
    cmp x9, x27
    b.ne arm_init_failed
    ldr w11, =1000000
    udiv x11, x27, x11
    cmp x10, x11
    b.ne arm_init_failed
    ldp w9, w10, [x8, #8]
    cbz w10, arm_init_failed
    ldr w26, =1000000000
    mul x9, x9, x27
    mul x10, x10, x26
    cmp x9, x10
    b.ne arm_init_failed

    // One second must round-trip exactly in the native conversion helpers.
    sub sp, sp, #16
    mov x0, x27
    mov x1, sp
    bl xnu_abs_to_ns
    ldr x9, [sp]
    cmp x9, x26
    b.ne rtclock_convert_failed
    mov x0, x26
    mov x1, sp
    bl xnu_ns_to_abs
    ldr x9, [sp]
    cmp x9, x27
    b.ne rtclock_convert_failed
    add sp, sp, #16
#endif
#ifdef SHENNONG_STARTUP_INIT
    // Replay the displaced ADRP before resuming the original debug and
    // startup calls. Both timebase and native conversion remain available.
    ldr x0, =xnu_startup_message_page
    b xnu_startup_resume
#else
    str xzr, [x25]
    b rtclock_passed
#endif
#if !defined(SHENNONG_VM_PROTECTION) && !defined(SHENNONG_VM_TTBR)
rtclock_convert_failed:
    add sp, sp, #16
    str xzr, [x25]
    b arm_init_failed
#endif
rtclock_passed:
#if defined(SHENNONG_VM_BOOTSTRAP)
.global vm_call_witness
vm_call_witness:
    // DarwinBoot.c:1045–1087 allocates a contiguous head before handing over
    // TopOfKernelData. Keep both native 4 KiB writes inside this image arena.
    cbnz x0, arm_init_failed
    ldp x9, x10, [x1, #8]
    ldr x11, [x1, #0x20]
    cmp x9, x22
    b.ne arm_init_failed
    cmp x10, x23
    b.ne arm_init_failed
    mov x12, #0xa8080000
    cmp x10, x12
    b.lo arm_init_failed
    cmp x11, x10
    b.ls arm_init_failed
    tst x11, #0xfff
    b.ne arm_init_failed
#if defined(SHENNONG_VM_MAPPINGS)
    adds x12, x11, #4, lsl #12
#else
    adds x12, x11, #2, lsl #12
#endif
    b.cs arm_init_failed
    mov x13, #0xafed0000
    cmp x12, x13
    b.hi arm_init_failed
#if defined(SHENNONG_VM_MAPPINGS)
    // Restrict the copied boot_args to the allocated head. PlaceImage uses
    // the same block offset for the estimate and placement; the pinned
    // loader reserves another 32 MiB after Used in its 256 MiB window.
    mov w12, #0x2000000
    adds x12, x11, x12
    b.cs arm_init_failed
    cmp x12, x13
    csel x12, x12, x13, ls
    sub x12, x12, x10
    str x12, [x1, #0x18]
    str x12, [x1, #0x478]
#endif
#ifdef SHENNONG_VM_RETURN
    // Reserve a save area outside the callee's pinned 0x190-byte frame.
    sub sp, sp, #32
    bl xnu_native_vm_init
#ifdef SHENNONG_ARM_INIT_CONSOLE
    // Keep the old TTBR pair above SP until the continuation checkpoint.
    mrs x9, tpidr_el1
    ldr w9, [x9, #0x1d8]
    cbnz w9, vm_restore_failed_after_return
    b xnu_vm_return

.global arm_init_console_witness
arm_init_console_witness:
#ifdef SHENNONG_ARM_INIT_VIDEO
    // XNU's vc_info holds the mapped video pointer at byte offset 16.
    // Probe the writable translation for the first framebuffer page.
    ldr x9, =xnu_vinfo
    ldr x9, [x9, #16]
    at s1e1w, x9
    isb
    mrs x9, par_el1
    ubfx x10, x9, #12, #40
    mov w11, #0xc400
    movk w11, #0xf, lsl #16
    tst x9, #1
    ccmp x10, x11, #0, eq
    // Check the original PE_init_printf(FALSE) published the console writer.
    ldr x10, =xnu_pe_putc
    ldr x10, [x10]
    ldr x11, =xnu_console_write_char
    ccmp x10, x11, #0, eq
#if defined(SHENNONG_ARM_INIT_TIMEBASE)
    b platform_guard

    // Put the witnesses after the native instructions this candidate runs.
    .pushsection .shennong_platform, "ax"
#ifdef SHENNONG_VM_MEM_RETURN
    // Each checkpoint occupies a separate 64 KiB strip inside the yellow
    // band painted before MMU enable. Earlier strips survive a later stop.
    .macro vm_trace_mark offset, color
    // Keep the four page-aligned strips inside the existing rows 600–649.
    .if (\offset & 0xfff) || (\offset < 5760 * 600) || (\offset + 0x10000 > 5760 * 650)
    .error "VM trace strip outside the verified framebuffer band"
    .endif
    mov x14, #\offset
    mov w15, #\color
    adr x17, 99f
    b vm_trace_draw
99:
    .endm
#endif
platform_guard:
    b.ne platform_failed
#ifdef SHENNONG_VM_MEM_RETURN
    vm_trace_mark 0x350000, 0xffffffff
#endif
    // Keep IRQ/FIQ masked and take the no-controller path in Platform Expert.
    mrs x8, daif
    and x8, x8, #0xc0
    cmp x8, #0xc0
    b.ne platform_failed
    ldr x8, =xnu_late_soc_phys
    ldr x8, [x8]
    cbnz x8, platform_failed
    // Require inactive profiling timers and debug clock hooks.
    ldr x8, =xnu_late_kperf_status
    ldar w8, [x8]
    cmp w8, #2
    b.eq platform_failed
    ldr x8, =xnu_late_kptimer
    ldr w8, [x8, #0x10]
    cbnz w8, platform_failed
    ldr x8, =xnu_late_stop_clocks
    ldr w8, [x8]
    cbnz w8, platform_failed
    mov w0, #1
    b xnu_idle_resume

platform_witness:
    // Check the original idle initialization published the expected state.
    ldr x8, =xnu_late_idle_enable
    ldr w8, [x8]
    cmp w8, #1
    b.ne platform_failed
    ldr x8, =xnu_late_reset_data
    ldp x9, x10, [x8]
    cbnz x9, platform_failed
    ldr x8, =xnu_cpu_data_entries
    sub x8, x8, x22
    add x8, x8, x23
    cmp x10, x8
    b.ne platform_failed
    ldr x8, =xnu_boot_cpu_data
    ldr x9, [x8, #0xa8]
    ldr x10, =xnu_late_resume_cpu
    sub x10, x10, x22
    add x10, x10, x23
    cmp x9, x10
    b.ne platform_failed
    ldr w9, [x8, #0x64]
    mov w10, #0x7fffffff
    cmp w9, w10
    b.ne platform_failed
    ldp x9, x10, [x8, #0x50]
    orr x9, x9, x10
    cbnz x9, platform_failed

    // Confirm the native control writes while IRQ and FIQ remain masked.
    isb
    mrs x8, daif
    and x8, x8, #0xc0
    cmp x8, #0xc0
    b.ne platform_failed
    mrs x8, cntv_ctl_el0
    and x8, x8, #3
    cmp x8, #1
    b.ne platform_failed
    mrs x8, cntp_ctl_el0
    and x8, x8, #3
    cmp x8, #2
    b.ne platform_failed
#ifdef SHENNONG_MACHINE_STARTUP
    // Stop before any consumer of whole-board DRAM classification.
    // The diagnostic allocator remains confined to the loader-owned head.
    adrp x8, xnu_machine_dram_base
    add x8, x8, :lo12:xnu_machine_dram_base
    ldp x8, x9, [x8]
    orr x8, x8, x9
    cbnz x8, platform_failed
    bl xnu_machine_random
    and x8, x0, #0xffffffffffff00ff
    adr x9, xnu_machine_stack_guard
    str x8, [x9]
    adrp x0, xnu_machine_boot_args
    add x0, x0, :lo12:xnu_machine_boot_args
    b xnu_machine_startup

machine_conf_witness:
    adrp x8, xnu_machine_info
    add x8, x8, :lo12:xnu_machine_info
    adrp x10, xnu_mem_size
    ldr w10, [x10, :lo12:xnu_mem_size]
    ldr w9, [x8, #0xc]
    cmp w9, w10
    b.ne platform_failed
    ldr w9, [x8, #8]
    ldr w10, [x8, #0x1c]
    ldr w11, [x8, #0x24]
    cmp w9, #1
    ccmp w10, #1, #0, eq
    ccmp w11, #1, #0, eq
    b.ne platform_failed
#endif
#if defined(SHENNONG_VM_PAGE_INIT) || defined(SHENNONG_VM_PAGE_ALLOC)
    b xnu_kernel_bootstrap
#else
    mov x15, #1
    b console_restore_tables
#endif
platform_failed:
    mov x15, #0
    b console_restore_tables
    .ltorg
    .popsection
#ifdef SHENNONG_VM_PAGE_INIT
    // Replace the STARTUP_SUB_PMAP_STEAL call, after native queue,
    // lock and allocation-tag initialization has finished.
    .pushsection .shennong_vm_page_init, "ax"
vm_page_init_witness:
    adr x9, xnu_vm_sites + 0x7f8
    ldr x9, [x9]
    adr x10, xnu_vm_sites_static + 0x480
    cmp x9, x10
    ldr w9, [x10, #0x18]
    mov w10, #2
    movk w10, #0xff, lsl #16
    ccmp w9, w10, #0, eq
    cset x15, eq
    ldr x23, [sp, #0x58]
    ldr x22, [sp, #0x60]
    // Drop vm_page_bootstrap, vm_mem_bootstrap and kernel_bootstrap.
    add sp, sp, #0x110
    b console_restore_tables
    .popsection
#elif defined(SHENNONG_VM_PAGE_ALLOC)
    .pushsection .shennong_vm_page_alloc, "ax"

    // In the combined checkpoint, use one instruction for data within
    // the signed LDR literal range. Keep earlier profiles reproducible.
    .macro vm_load_near dest, symbol, scratch
#ifdef SHENNONG_VM_MEM_RETURN
    ldr \dest, \symbol
#else
    adrp \scratch, \symbol
    ldr \dest, [\scratch, :lo12:\symbol]
#endif
    .endm
vm_page_alloc_witness:
    // Native startup has returned and published both allocation addresses.
    adrp x8, xnu_vm_alloc_phase
    ldr w8, [x8, :lo12:xnu_vm_alloc_phase]
    cmp w8, #5
    b.ne vm_page_alloc_fail
    adrp x8, xnu_vm_alloc_counts
    add x8, x8, :lo12:xnu_vm_alloc_counts
    ldp w9, w10, [x8]
    adrp x8, xnu_vm_alloc_buckets
    add x8, x8, :lo12:xnu_vm_alloc_buckets
    ldp x11, x12, [x8]
    add x9, x11, x9, lsl #2
    add x9, x9, #7
    and x9, x9, #0xfffffffffffffff8
    cmp x9, x12
    b.ne vm_page_alloc_fail
    add x12, x12, x10, lsl #4
    adr x8, xnu_vm_alloc_virt_start
    ldr x8, [x8]
    cmp x12, x8
    b.ne vm_page_alloc_fail
    sub x12, x12, #1

    // Check that the native mappings cover the allocation ends and that
    // their output pages are contiguous and below the advanced cursor.
    at s1e1w, x11
    isb
    mrs x9, par_el1
    tbnz x9, #0, vm_page_alloc_fail
    at s1e1w, x12
    isb
    mrs x10, par_el1
    tbnz x10, #0, vm_page_alloc_fail
    and x9, x9, #0x000ffffffffff000
    and x10, x10, #0x000ffffffffff000
    adrp x8, xnu_vm_alloc_phys_base
    ldr x8, [x8, :lo12:xnu_vm_alloc_phys_base]
    cmp x9, x8
    b.lo vm_page_alloc_fail
    adrp x8, xnu_first_avail
    ldr x8, [x8, :lo12:xnu_first_avail]
    cmp x10, x8
    b.hs vm_page_alloc_fail
#ifdef SHENNONG_VM_BUCKET_INIT
    // Check each writable translation before the original routines write
    // through these mappings. The endpoints above bound both cursors.
    and x11, x11, #0xfffffffffffff000
    and x12, x12, #0xfffffffffffff000
    cmp x11, x12
    b.hi vm_page_alloc_fail
vm_bucket_translation_loop:
    at s1e1w, x11
    isb
    mrs x8, par_el1
    tbnz x8, #0, vm_page_alloc_fail
    and x8, x8, #0x000ffffffffff000
    cmp x8, x9
    b.ne vm_page_alloc_fail
    cmp x11, x12
    b.eq vm_bucket_resume
    cmp x9, x10
    b.hs vm_page_alloc_fail
    add x11, x11, #1, lsl #12
    add x9, x9, #1, lsl #12
    b vm_bucket_translation_loop
vm_bucket_resume:
    cmp x9, x10
    b.ne vm_page_alloc_fail
    // NULL must still follow the normal empty-bucket encoding path.
    adrp x8, xnu_vm_page_array_end
    ldr x8, [x8, :lo12:xnu_vm_page_array_end]
    cbnz x8, vm_page_alloc_fail
    ldr w8, [x21, #0xa54] // Replay the replaced first native load.
    b xnu_vm_bucket_resume

vm_bucket_witness:
    adrp x8, xnu_vm_alloc_counts
    add x8, x8, :lo12:xnu_vm_alloc_counts
    ldp w9, w10, [x8]
    cbz w9, vm_page_alloc_fail
    cbz w10, vm_page_alloc_fail
    adrp x8, xnu_vm_alloc_buckets
    add x8, x8, :lo12:xnu_vm_alloc_buckets
    ldp x11, x12, [x8]
vm_bucket_readback_loop:
    ldr w13, [x11], #4
    cbnz w13, vm_page_alloc_fail
    subs w9, w9, #1
    b.ne vm_bucket_readback_loop

    // The pinned lck_spin_init stores LCK_SPIN_TYPE and clears hwlock.
vm_bucket_lock_loop:
    ldp x13, x14, [x12], #16
    cbnz x13, vm_page_alloc_fail
    cmp x14, #0x11
    b.ne vm_page_alloc_fail
    subs w10, w10, #1
    b.ne vm_bucket_lock_loop

    // vm_tag_init sets tags 36..254 and 256..1535, MSB first in each word.
    adrp x8, xnu_vm_free_tag_bits
    add x8, x8, :lo12:xnu_vm_free_tag_bits
    ldp x9, x10, [x8], #16
    mov x11, #0xfffffff
    cmp x9, x11
    b.ne vm_page_alloc_fail
    cmn x10, #1
    b.ne vm_page_alloc_fail
    ldp x9, x10, [x8], #16
    cmn x9, #1
    b.ne vm_page_alloc_fail
    cmn x10, #2
    b.ne vm_page_alloc_fail
    mov w9, #20
vm_tag_bitmap_readback_loop:
    ldr x10, [x8], #8
    cmn x10, #1
    b.ne vm_page_alloc_fail
    subs w9, w9, #1
    b.ne vm_tag_bitmap_readback_loop
#ifdef SHENNONG_PMAP_PAGE_ARRAY
    // Keep x0, x1 and the original pmap_startup call's link register.
    b xnu_pmap_startup

vm_page_array_witness:
    // The pinned pmap_startup published [vm_pages, vm_pages + 48*npages).
    cmp w23, #0
    b.le vm_page_array_fail
    adrp x8, xnu_vm_pages
    ldr x11, [x8, :lo12:xnu_vm_pages]
    tst x11, #0xfff
    b.ne vm_page_array_fail
    adrp x8, xnu_vm_page_array_start
    ldr x8, [x8, :lo12:xnu_vm_page_array_start]
    cmp x8, x11
    b.ne vm_page_array_fail
    mov w9, #48
    umaddl x10, w23, w9, x11
    vm_load_near x8, xnu_vm_page_array_end, x8
    cmp x8, x10
    b.ne vm_page_array_fail
    vm_load_near x8, xnu_vm_alloc_virt_start, x8
    cmp x8, x10
    b.ne vm_page_array_fail
    adds x10, x10, #0xfff
    b.cs vm_page_array_fail
    and x10, x10, #0xfffffffffffff000
    sub x12, x10, x11
    adrp x8, xnu_first_avail
    ldr x9, [x8, :lo12:xnu_first_avail]
    adrp x8, xnu_avail_end
    ldr x8, [x8, :lo12:xnu_avail_end]
    cmp x9, x8
    b.hs vm_page_array_fail
    subs x9, x9, x12
    b.lo vm_page_array_fail
    adrp x8, xnu_vm_alloc_phys_base
    ldr x8, [x8, :lo12:xnu_vm_alloc_phys_base]
    cmp x9, x8
    b.lo vm_page_array_fail
vm_page_array_readback:
    at s1e1w, x11
    isb
    mrs x8, par_el1
    tbnz x8, #0, vm_page_array_fail
    and x8, x8, #0x000ffffffffff000
    cmp x8, x9
    b.ne vm_page_array_fail
    add x11, x11, #1, lsl #12
    add x9, x9, #1, lsl #12
    cmp x11, x10
    b.lo vm_page_array_readback
#ifdef SHENNONG_PMAP_FIRST_PAGE
    // Resume after the sign check on npages, already covered above.
    b xnu_pmap_array_resume

vm_first_page_witness:
    // The native first enumeration advances the physical cursor exactly once.
    ldr w10, [sp, #0x4c]
    cbz w10, vm_page_array_fail
    adrp x8, xnu_vm_first_phys_ppnum
    ldr w9, [x8, :lo12:xnu_vm_first_phys_ppnum]
    cmp w10, w9
    b.ne vm_page_array_fail
    lsl x11, x10, #12
    adrp x8, xnu_vm_alloc_phys_base
    ldr x8, [x8, :lo12:xnu_vm_alloc_phys_base]
    cmp x11, x8
    b.lo vm_page_array_fail
    add x11, x11, #0x1000
    adrp x8, xnu_first_avail
    ldr x9, [x8, :lo12:xnu_first_avail]
    cmp x11, x9
    b.ne vm_page_array_fail
    adrp x8, xnu_avail_end
    ldr x8, [x8, :lo12:xnu_avail_end]
    subs x11, x8, x9
    b.lo vm_page_array_fail
    adrp x8, xnu_avail_page_count
    ldr w9, [x8, :lo12:xnu_avail_page_count]
    cmp x9, x11, lsr #12
    b.ne vm_page_array_fail

    // Offsets are asserted against the native Low Globals writer above.
    adrp x8, xnu_low_glo
    ldp x9, x11, [x8, #0x88]
    adrp x12, xnu_vm_page_array_start
    ldr x12, [x12, :lo12:xnu_vm_page_array_start]
    cmp x9, x12
    b.ne vm_page_array_fail
    adrp x12, xnu_vm_page_array_end
    ldr x12, [x12, :lo12:xnu_vm_page_array_end]
    cmp x11, x12
    b.ne vm_page_array_fail
    ldr x9, [x8, #0xa8]
    cmp x9, x10
    b.ne vm_page_array_fail
    ldr x9, [x8, #0xc8]
    cmp x9, #12
    b.ne vm_page_array_fail
#ifdef SHENNONG_PMAP_FIRST_FREE
    // Keep the native loop bounded to the first normal-queue release.
    vm_load_near w8, xnu_vm_himemory_mode, x8
    cmp w8, #1
    b.ne vm_page_array_fail
    adrp x8, xnu_vm_fill
    ldrb w8, [x8, :lo12:xnu_vm_fill]
    cbnz w8, vm_page_array_fail
    vm_load_near w8, xnu_vm_lopage_free_limit, x8
    cbnz w8, vm_page_array_fail
    vm_load_near w8, xnu_vm_page_secluded_target, x8
    cbnz w8, vm_page_array_fail
#ifdef SHENNONG_PMAP_RETURN
    // Native releases index the 128 queue heads via this mask.
    vm_load_near w9, xnu_vm_colors, x8
    cbz w9, vm_page_array_fail
    cmp w9, #128
    b.hi vm_page_array_fail
    sub w10, w9, #1
    tst w9, w10
    b.ne vm_page_array_fail
    vm_load_near w8, xnu_vm_color_mask, x8
    cmp w8, w10
    b.ne vm_page_array_fail
#endif
    mov w14, #0
    b vm_first_free_readback

vm_first_free_witness:
    mov w14, #1
vm_first_free_readback:
    // ARM64 uses phys_page & vm_color_mask. Verify the color before indexing
    // the native array of 128 heads with 64-byte stride.
    ldr w10, [sp, #0x4c]
    vm_load_near w8, xnu_vm_color_mask, x8
    and w10, w10, w8
    vm_load_near w8, xnu_vm_colors, x8
    cmp w10, w8
    b.hs vm_page_array_fail
    cmp w10, #128
    b.hs vm_page_array_fail
    adrp x9, xnu_vm_page_queue_free
    add x9, x9, :lo12:xnu_vm_page_queue_free
    add x9, x9, x10, lsl #6
    lsr x12, x9, #6
    eor w12, w12, #0x80000000

    vm_load_near w8, xnu_vm_pages_count, x8
    cmp w8, w14
    b.ne vm_page_array_fail
    vm_load_near w8, xnu_vm_page_free_count, x8
    cmp w8, w14
    b.ne vm_page_array_fail
    ldp w10, w13, [x9]
    cmp w10, w13
    b.ne vm_page_array_fail
    cbnz w14, vm_first_free_check_link
    cmp w10, w12
    b.ne vm_page_array_fail
    // Replay the replaced load and let XNU initialize and enqueue the page.
    ldr w0, [sp, #0x4c]
    b xnu_pmap_first_page_resume

vm_first_free_check_link:
    // The first resident descriptor is represented by array index zero.
    mov w8, #0x80000000
    cmp w10, w8
    b.ne vm_page_array_fail
    adrp x11, xnu_vm_page_array_start
    ldr x11, [x11, :lo12:xnu_vm_page_array_start]
    ldp w10, w13, [x11]
    cmp w10, w12
    b.ne vm_page_array_fail
    cmp w13, w12
    b.ne vm_page_array_fail
    ldr x8, [x11, #0x18]
    cmn x8, #1
    b.ne vm_page_array_fail
    ldr w8, [x11, #0x24]
    tbnz w8, #27, vm_page_array_fail
    ubfx w8, w8, #16, #4
    cmp w8, #3
    b.ne vm_page_array_fail
    ldr w8, [x11, #0x2c]
    cmp w8, #1
    b.ne vm_page_array_fail
#ifdef SHENNONG_PMAP_BATCH
    // At the first release, the compiler holds the masked npages in x22.
    cmp x22, #256
    b.lo vm_page_array_fail
    adrp x8, xnu_avail_page_count
    ldr w8, [x8, :lo12:xnu_avail_page_count]
    cmp w8, #255
    b.lo vm_page_array_fail
    mov w23, #1
    b xnu_pmap_first_free_resume

vm_pmap_batch_next:
    // This replaces the native argument setup immediately before pmap_next_page.
    cmp x19, #256
    b.hs vm_page_array_fail
    add x0, sp, #0x4c
    b xnu_pmap_batch_next_resume

vm_pmap_batch_release:
    cmp x19, #255
    b.hs vm_pmap_batch_last
    b xnu_pmap_batch_loop
vm_pmap_batch_last:
    b.hi vm_page_array_fail

    vm_load_near w8, xnu_vm_pages_count, x8
    cmp w8, #256
    b.ne vm_page_array_fail
    vm_load_near w8, xnu_vm_page_free_count, x8
    cmp w8, #256
    b.ne vm_page_array_fail
    adrp x8, xnu_vm_first_phys_ppnum
    ldr w4, [x8, :lo12:xnu_vm_first_phys_ppnum]
    ldr w8, [sp, #0x4c]
    sub w8, w8, w4
    cmp w8, #255
    b.ne vm_page_array_fail
    add x8, x4, #256
    lsl x8, x8, #12
    adrp x9, xnu_first_avail
    ldr x9, [x9, :lo12:xnu_first_avail]
    cmp x8, x9
    b.ne vm_page_array_fail
    adrp x8, xnu_avail_end
    ldr x8, [x8, :lo12:xnu_avail_end]
    subs x8, x8, x9
    b.lo vm_page_array_fail
    adrp x9, xnu_avail_page_count
    ldr w9, [x9, :lo12:xnu_avail_page_count]
    cmp x9, x8, lsr #12
    b.ne vm_page_array_fail

    adrp x8, xnu_vm_colors
    ldr w5, [x8, :lo12:xnu_vm_colors]
    cbz w5, vm_page_array_fail
    cmp w5, #128
    b.hi vm_page_array_fail
    sub w6, w5, #1
    tst w5, w6
    b.ne vm_page_array_fail
    vm_load_near w8, xnu_vm_color_mask, x8
    cmp w8, w6
    b.ne vm_page_array_fail

    adrp x8, xnu_vm_page_array_start
    ldr x1, [x8, :lo12:xnu_vm_page_array_start]
    adrp x2, xnu_vm_page_queue_free
    add x2, x2, :lo12:xnu_vm_page_queue_free
    mov w3, #0
    mov w7, #0x80000000
vm_pmap_batch_check:
    ldr x8, [x1, #0x18]
    cmn x8, #1
    b.ne vm_page_array_fail
    ldr w8, [x1, #0x24]
    tbnz w8, #27, vm_page_array_fail
    ubfx w8, w8, #16, #4
    cmp w8, #3
    b.ne vm_page_array_fail
    ldr w8, [x1, #0x2c]
    cmp w8, #1
    b.ne vm_page_array_fail

    // Queue color follows physical page number. Array packing uses index.
    add w8, w4, w3
    and w8, w8, w6
    add x9, x2, x8, lsl #6
    lsr x10, x9, #6
    eor w10, w10, w7
    and w11, w3, w6
    orr w12, w11, w7
    ldp w8, w13, [x9]
    cmp w8, w12
    b.ne vm_page_array_fail
    add w12, w11, #256
    sub w12, w12, w5
    orr w12, w12, w7
    cmp w13, w12
    b.ne vm_page_array_fail

    ldp w8, w13, [x1]
    add w12, w3, w5
    cmp w12, #256
    orr w12, w12, w7
    csel w12, w12, w10, lo
    cmp w8, w12
    b.ne vm_page_array_fail
    subs w12, w3, w5
    orr w12, w12, w7
    csel w12, w12, w10, hs
    cmp w13, w12
    b.ne vm_page_array_fail
    add x1, x1, #48
    add w3, w3, #1
    cmp w3, #256
    b.lo vm_pmap_batch_check
#elif defined(SHENNONG_PMAP_RETURN)
    // The array allocator already checked physical ownership and every
    // writable descriptor page. The first enumeration checked the cursor
    // and remaining count. Run the unchanged native loop only if all
    // remaining physical pages plus the first fit the descriptor array.
    adrp x8, xnu_avail_page_count
    ldr w8, [x8, :lo12:xnu_avail_page_count]
    add x8, x8, #1
    cmp x8, x22
    b.hi vm_page_array_fail
    mov w23, #1
    b xnu_pmap_first_free_resume

vm_pmap_return_tail:
    // Reach the original suffix only after the native enumeration
    // exhausted the bounded interval. Check the pressure handler's early
    // return and wakeup threshold before running the native tail.
    adrp x8, xnu_first_avail
    ldr x9, [x8, :lo12:xnu_first_avail]
    adrp x8, xnu_avail_end
    ldr x10, [x8, :lo12:xnu_avail_end]
    cmp x9, x10
    b.ne vm_page_array_fail
    adrp x8, xnu_avail_page_count
    ldr w8, [x8, :lo12:xnu_avail_page_count]
    cbnz w8, vm_page_array_fail
    vm_load_near w8, xnu_vm_first_phys_ppnum, x8
    subs x10, x10, x8, lsl #12
    b.ls vm_page_array_fail
    ldr w8, [x25, #0xb2c] // Original load of vm_pages_count.
    cmp x8, x10, lsr #12
    b.ne vm_page_array_fail
    adrp x9, xnu_vm_page_free_count
    ldr w9, [x9, :lo12:xnu_vm_page_free_count]
    cmp w8, w9
    b.ne vm_page_array_fail
    vm_load_near w9, xnu_vm_delayed_count, x9
    cbnz w9, vm_page_array_fail
    vm_load_near w9, xnu_vm_pressure_enabled, x9
    cbnz w9, vm_page_array_fail
    vm_load_near w9, xnu_vm_pressure_limit, x9
    cmp w8, w9
    b.ls vm_page_array_fail
    b xnu_pmap_return_tail_resume

vm_pmap_return_witness:
    // pmap_startup restored its own 0xb0-byte frame. The common marker
    // path now only unwinds the three outer bootstrap frames.
    adr x8, xnu_vm_alloc_virt_start
    cmp x8, x21
    b.ne vm_page_alloc_fail
    ldp x9, x10, [x8]
    tst x9, #0xfff
    b.ne vm_page_alloc_fail
    // The native caller truncates its inclusive upper bound after this hook.
    adrp x8, xnu_vm_max_kernel_address
    ldr x8, [x8, :lo12:xnu_vm_max_kernel_address]
    cmp x10, x8
    b.ne vm_page_alloc_fail
    and x10, x10, #0xfffffffffffff000
    cmp x9, x10
    b.hs vm_page_alloc_fail
    vm_load_near x8, xnu_vm_page_array_end, x8
    adds x8, x8, #0xfff
    b.cs vm_page_alloc_fail
    and x8, x8, #0xfffffffffffff000
    cmp x9, x8
    b.ne vm_page_alloc_fail

    vm_load_near w9, xnu_vm_pages_count, x8
#ifdef SHENNONG_VM_FAULT_INIT
    ldr w8, xnu_vm_page_pages
#else
    adrp x8, xnu_vm_page_pages
    ldr w8, [x8, :lo12:xnu_vm_page_pages]
#endif
    cmp w9, w8
    b.ne vm_page_alloc_fail
    vm_load_near w8, xnu_vm_memorystatus_available, x8
    cmp w9, w8
    b.ne vm_page_alloc_fail
#ifdef SHENNONG_VM_PAGE_RETURN
    ldr x19, [x21] // Replay the caller's original load.
    b xnu_pmap_return_call_resume

vm_page_return_witness:
    // vm_page_bootstrap has unwound itself. Its native caller passed
    // &start at sp+8 and &end at sp in the pinned Mach-O.
    ldp x10, x9, [sp]
    adr x8, xnu_vm_alloc_virt_start
    ldp x11, x12, [x8]
    cmp x9, x11
    b.ne vm_page_return_fail
    cmp x10, x12
    b.ne vm_page_return_fail
    orr x8, x9, x10
    tst x8, #0xfff
    b.ne vm_page_return_fail
    cmp x9, x10
    b.hs vm_page_return_fail

#ifdef SHENNONG_VM_FAULT_INIT
    ldr x9, xnu_vm_max_mem
#else
    vm_load_near x9, xnu_vm_max_mem, x8
#endif
    lsr x9, x9, #12
    lsr x8, x9, #32
    cbnz x8, vm_page_return_fail
#ifdef SHENNONG_VM_FAULT_INIT
    ldr w10, xnu_vm_page_free_count
#else
    adrp x8, xnu_vm_page_free_count
    ldr w10, [x8, :lo12:xnu_vm_page_free_count]
#endif
#ifdef SHENNONG_VM_FAULT_INIT
    ldr w11, xnu_vm_lopage_free_count
#else
    vm_load_near w11, xnu_vm_lopage_free_count, x8
#endif
#ifdef SHENNONG_VM_FAULT_INIT
    ldr w12, xnu_vm_secluded_count
#else
    vm_load_near w12, xnu_vm_secluded_count, x8
#endif
    add x10, x10, x11
    add x10, x10, x12
    subs x9, x9, x10
    b.lo vm_page_return_fail
#ifdef SHENNONG_VM_FAULT_INIT
    ldr w10, xnu_vm_page_wire_count
#else
    vm_load_near w10, xnu_vm_page_wire_count, x8
#endif
    cmp x9, x10
    b.ne vm_page_return_fail
#ifdef SHENNONG_VM_FAULT_INIT
    ldr w10, xnu_vm_initial_wire_count
#else
    vm_load_near w10, xnu_vm_initial_wire_count, x8
#endif
    cmp x9, x10
#ifdef SHENNONG_ZONE_BOOTSTRAP
    b.ne vm_page_return_fail
    // Permit the next native step only for this one-core diagnostic ADT.
    // The original code computes the same count in zone_bootstrap.
    bl xnu_zone_max_cpu_number
    cbnz w0, vm_page_return_fail
    adrp x0, xnu_zone_startup_message
    b xnu_vm_page_return_resume

vm_zone_return_witness:
    adrp x8, xnu_zone_early_cpus
    ldr w8, [x8, :lo12:xnu_zone_early_cpus]
    cmp w8, #1
    b.ne vm_page_return_fail

    adrp x9, xnu_zone_expand_callout
    add x9, x9, :lo12:xnu_zone_expand_callout
    adrp x10, xnu_zone_expand_async
    add x10, x10, :lo12:xnu_zone_expand_async
    mov w12, #0x0001
    movk w12, #0x0220, lsl #16
    bl vm_zone_check_callout

    adrp x9, xnu_zone_trim_callout
    add x9, x9, :lo12:xnu_zone_trim_callout
    adrp x10, xnu_zone_trim_async
    add x10, x10, :lo12:xnu_zone_trim_async
    mov w12, #0x0003
    movk w12, #0x0220, lsl #16
    bl vm_zone_check_callout
#ifdef SHENNONG_VM_OBJECT_BOOTSTRAP
    adrp x0, xnu_zone_startup_message
    b xnu_zone_return_resume
#else
    mov x15, #1
    b vm_page_return_finish
#endif

vm_zone_check_callout:
    ldp x13, x14, [x9, #0x58]
    cmp x13, x10
    b.ne vm_page_return_fail
    cbnz x14, vm_page_return_fail
    ldr w8, [x9, #0x40]
    cmp w8, w12
    b.ne vm_page_return_fail
    ldp x13, x14, [x9, #0x70]
    orr x13, x13, x14
    cbnz x13, vm_page_return_fail
    ret

#ifdef SHENNONG_VM_OBJECT_BOOTSTRAP
vm_object_return_witness:
    // The pinned zone_index uses 256-byte entries and a 690-entry array.
    // Validate the pointer before reading any fields.
    adrp x8, xnu_vm_object_zone
    ldr x8, [x8, :lo12:xnu_vm_object_zone]
#ifdef SHENNONG_KMEM_STARTUP
    adr x9, xnu_vm_object_zone_array
#else
    adrp x9, xnu_vm_object_zone_array
    add x9, x9, :lo12:xnu_vm_object_zone_array
#endif
    sub x9, x8, x9
    tst x9, #0xff
    b.ne vm_page_return_fail
    lsr x9, x9, #8
    cmp x9, #690
    b.hs vm_page_return_fail
    adrp x10, xnu_vm_object_num_zones
    ldrh w10, [x10, :lo12:xnu_vm_object_num_zones]
    cmp x9, x10
    b.hs vm_page_return_fail
    ldr x9, [x8]
    cmp x9, x8
    b.ne vm_page_return_fail
    ldr x9, [x8, #0x10]
    adrp x10, xnu_vm_object_zone_name
    add x10, x10, :lo12:xnu_vm_object_zone_name
    cmp x9, x10
    b.ne vm_page_return_fail
    ldrh w9, [x8, #0x34]
    cmp w9, #256
    b.ne vm_page_return_fail

    adrp x8, xnu_vm_object_cached_list
    add x8, x8, :lo12:xnu_vm_object_cached_list
    bl vm_object_check_queue
    adrp x8, xnu_vm_object_reaper_queue
    add x8, x8, :lo12:xnu_vm_object_reaper_queue
    bl vm_object_check_queue

    // Both runs of addresses are contiguous in the pinned symbol table.
    adrp x9, xnu_vm_object_kernel
    add x9, x9, :lo12:xnu_vm_object_kernel
    adrp x10, xnu_vm_object_kernel_store
    add x10, x10, :lo12:xnu_vm_object_kernel_store
    ldr w8, [x10, #0xac]
    tbz w8, #24, vm_page_return_fail
    mov w11, #4
    mov x12, #-0x400000000
vm_object_check_static:
    ldr x8, [x9], #8
    cmp x8, x10
    b.ne vm_page_return_fail
    ldr x13, [x10, #0x18]
    cmp x13, x12
    b.ne vm_page_return_fail
    ldr w13, [x10, #0x70]
    cbnz w13, vm_page_return_fail
    add x8, x10, #0xc0
    bl vm_object_check_queue
    add x10, x10, #0x100
    subs w11, w11, #1
    b.ne vm_object_check_static
#ifdef SHENNONG_VM_MAP_INIT
    // PMAP_STEAL published three adjacent slices of the fixed startup buffer.
    adrp x8, xnu_vm_map_data
    add x8, x8, :lo12:xnu_vm_map_data
    adrp x9, xnu_vm_map_early_pages
    mov w11, #3
#ifdef SHENNONG_KMEM_STARTUP
    mov x13, #0x40000  // Remaining capacity in the same fixed buffer.
#endif
vm_map_check_early_ranges:
    ldp x10, x12, [x8], #16
    cmp x10, x9
    b.ne vm_page_return_fail
    cbz x12, vm_page_return_fail
    tst x12, #0xfff
    b.ne vm_page_return_fail
#ifdef SHENNONG_KMEM_STARTUP
    subs x13, x13, x12
    b.lo vm_page_return_fail
#else
    cmp x12, #0x40, lsl #12
    b.hi vm_page_return_fail
#endif
    add x9, x9, x12
    subs w11, w11, #1
    b.ne vm_map_check_early_ranges
#ifndef SHENNONG_KMEM_STARTUP
    adrp x8, xnu_vm_map_early_pages
    sub x9, x9, x8
    cmp x9, #0x40, lsl #12
    b.hi vm_page_return_fail
#endif
    adr x30, xnu_vm_object_return_resume
    b xnu_vm_map_retire_boot_pages

vm_map_return_witness:
    // The pinned vm_map_init uses slots 15, 16 and 17 for these slices.
#ifdef SHENNONG_KMEM_STARTUP
    adr x8, xnu_vm_map_first_zone
#else
    adrp x8, xnu_vm_map_first_zone
    add x8, x8, :lo12:xnu_vm_map_first_zone
#endif
    mov w9, #3
vm_map_check_zone_population:
    ldr x10, [x8]
    cmp x10, x8
    b.ne vm_page_return_fail
    ldr w10, [x8, #0xa8]
    cbz w10, vm_page_return_fail
    add x8, x8, #0x100
    subs w9, w9, #1
    b.ne vm_map_check_zone_population
#ifdef SHENNONG_KMEM_INIT
    adrp x0, xnu_zone_startup_message
    b xnu_vm_map_return_resume

kmem_return_witness:
    // The first early slice belongs to ZONE_ID_VM_MAP.
    // Read the published pointer without dereferencing it.
    adrp x8, xnu_kmem_kernel_map
    ldr x8, [x8, :lo12:xnu_kmem_kernel_map]
    adrp x9, xnu_vm_map_data_size
    ldr x10, [x9, :lo12:xnu_vm_map_data_size]
    adrp x9, xnu_vm_map_early_pages
    sub x8, x8, x9
    cmp x8, x10
    b.hs vm_page_return_fail
#ifdef SHENNONG_KMEM_STARTUP
    mov w0, #6
    b xnu_kmem_return_resume

kmem_startup_return_witness:
    adrp x8, xnu_kmem_startup_phase
    ldr w8, [x8, :lo12:xnu_kmem_startup_phase]
    cmp w8, #6
#ifdef SHENNONG_VM_FAULT_INIT
    b.ne vm_page_return_fail
    adrp x0, xnu_zone_startup_message
    b xnu_kmem_startup_return_resume

vm_fault_return_witness:
    // The pinned implementation publishes a positive fraction of sane_size.
    // Read the native threshold before STARTUP_SUB_ZALLOC.
    ldr x8, xnu_vm_fault_threshold
    cbz x8, vm_page_return_fail
    ldr x9, xnu_vm_fault_sane_size
    cmp x8, x9
#ifdef SHENNONG_VM_MEM_RETURN
    b.hs vm_page_return_fail
    vm_trace_mark 0x360000, 0xffff00ff
#ifdef SHENNONG_VM_ZALLOC_TRACE
    b zalloc_grid_reset
#else
    mov w0, #7  // Restore the original dispatcher argument.
    b xnu_vm_fault_resume
#endif

vm_mem_return_witness:
    // vm_mem_bootstrap restored its own frame. Only kernel_bootstrap's
    // 0x60-byte frame remains when we return to the diagnostic display.
    adrp x8, xnu_kmem_startup_phase
    ldr w8, [x8, :lo12:xnu_kmem_startup_phase]
    cmp w8, #7
    cset x16, eq
    cbz x16, vm_mem_return_finish
    vm_trace_mark 0x380000, 0xff00ff00
#ifdef SHENNONG_BOOT_OSLOG
    // Replay the displaced ADRP and keep the original caller frame.
    adrp x8, xnu_boot_mem_size
    b xnu_vm_mem_resume
#endif
vm_mem_return_finish:
    mov x15, x16
    add sp, sp, #0x60
    b console_restore_tables
#else
    cset x15, lo
    b vm_page_return_finish
#endif
#else
    cset x15, eq
    b vm_page_return_finish
#endif
#endif
#endif
#endif
#ifndef SHENNONG_KMEM_STARTUP
    mov x15, #1
    b vm_page_return_finish
#endif

vm_object_check_queue:
    ldp x13, x14, [x8]
    cmp x13, x8
    b.ne vm_page_return_fail
    cmp x14, x8
    b.ne vm_page_return_fail
    ret
#endif
#else
    cset x15, eq
    b vm_page_return_finish
#endif
vm_page_return_fail:
    mov x15, #0
vm_page_return_finish:
    // The native return restored x22 and x23. Drop the 0x20 and 0x60
    // caller frames and reuse the diagnostic restoration path.
    add sp, sp, #0x80
    b console_restore_tables
#else
    mov x15, #1
    b vm_page_alloc_finish
#endif
#endif
#endif
#endif
    mov x15, #1
    add sp, sp, #0xb0
    b vm_page_alloc_finish

vm_page_array_fail:
    add sp, sp, #0xb0
    b vm_page_alloc_fail
#else
    mov x15, #1
#endif
#else
    lsr x11, x11, #12
    lsr x12, x12, #12
    sub x12, x12, x11
    sub x10, x10, x9
    cmp x10, x12, lsl #12
    cset x15, eq
#endif
    b vm_page_alloc_finish

vm_page_alloc_guard:
    // Both original callers use default alignment and the same bounded
    // allocator. Allow only existing empty leaf slots before VM free lists.
#ifdef SHENNONG_PMAP_PAGE_ARRAY
    mov x15, #0
    b vm_page_alloc_guard_common
vm_page_array_alloc_guard:
    mov x15, #1
vm_page_alloc_guard_common:
    sub sp, sp, #48
    str x21, [sp, #32]
    mov x21, x15
    stp x19, x20, [sp, #16]
    stp x0, x30, [sp]
    cbnz x1, vm_page_alloc_guard_fail
    cmp x2, x21
    b.ne vm_page_alloc_guard_fail
#else
    sub sp, sp, #32
    stp x19, x20, [sp, #16]
    stp x0, x30, [sp]
    orr x8, x1, x2
    cbnz x8, vm_page_alloc_guard_fail
#endif
    cbz x0, vm_page_alloc_guard_fail
    adrp x8, xnu_vm_alloc_shift
    ldr w8, [x8, :lo12:xnu_vm_alloc_shift]
    cmp w8, #12
    b.ne vm_page_alloc_guard_fail
    adr x8, xnu_vm_alloc_virt_start
    ldp x9, x10, [x8]
#ifdef SHENNONG_PMAP_PAGE_ARRAY
    cbz x21, vm_page_alloc_align
    tst x9, #0xfff
    b.ne vm_page_alloc_guard_fail
vm_page_alloc_align:
#endif
    adds x9, x9, #7
    b.cs vm_page_alloc_guard_fail
    and x9, x9, #0xfffffffffffffff8
    adds x8, x0, #7
    b.cs vm_page_alloc_guard_fail
    and x8, x8, #0xfffffffffffffff8
    adds x20, x9, x8
    b.cs vm_page_alloc_guard_fail
    cmp x20, x10
    b.hi vm_page_alloc_guard_fail

    // Match round_page(addr) in the native allocator. A shared partial
    // page is usable only if it already has a writable translation.
    tst x9, #0xfff
    b.eq vm_page_alloc_budget
    at s1e1w, x9
    isb
    mrs x8, par_el1
    tbnz x8, #0, vm_page_alloc_guard_fail
vm_page_alloc_budget:
    adds x19, x9, #0xfff
    b.cs vm_page_alloc_guard_fail
    and x19, x19, #0xfffffffffffff000
    adds x20, x20, #0xfff
    b.cs vm_page_alloc_guard_fail
    and x20, x20, #0xfffffffffffff000
    sub x11, x20, x19
    adrp x8, xnu_first_avail
    ldr x9, [x8, :lo12:xnu_first_avail]
    adrp x8, xnu_avail_end
    ldr x10, [x8, :lo12:xnu_avail_end]
    orr x8, x9, x10
    tst x8, #0xfff
    b.ne vm_page_alloc_guard_fail
    adrp x8, xnu_vm_alloc_phys_base
    ldr x12, [x8, :lo12:xnu_vm_alloc_phys_base]
    adrp x8, xnu_vm_alloc_phys_size
    ldr x13, [x8, :lo12:xnu_vm_alloc_phys_size]
    adds x13, x12, x13
    b.cs vm_page_alloc_guard_fail
    cmp x10, x13
    b.hi vm_page_alloc_guard_fail
    cmp x9, x12
    b.lo vm_page_alloc_guard_fail
    subs x10, x10, x9
    b.lo vm_page_alloc_guard_fail
    cmp x11, x10
    b.hi vm_page_alloc_guard_fail
#ifdef SHENNONG_PMAP_PAGE_ARRAY
    // Leave at least one physical page for native startup enumeration.
    cbz x21, vm_page_alloc_pte_loop
    b.eq vm_page_alloc_guard_fail
#endif

vm_page_alloc_pte_loop:
    cmp x19, x20
    b.hs vm_page_alloc_call
    at s1e1r, x19
    isb
    mrs x8, par_el1
    tbz x8, #0, vm_page_alloc_guard_fail
    adrp x8, xnu_vm_alloc_pmap
    ldr x0, [x8, :lo12:xnu_vm_alloc_pmap]
    cbz x0, vm_page_alloc_guard_fail
    mov x1, x19
    bl xnu_vm_alloc_pte
    cbz x0, vm_page_alloc_guard_fail
    ldr x8, [x0]
    cbnz x8, vm_page_alloc_guard_fail
    add x19, x19, #1, lsl #12
    b vm_page_alloc_pte_loop
vm_page_alloc_call:
    ldp x0, x30, [sp]
    ldp x19, x20, [sp, #16]
#ifdef SHENNONG_PMAP_PAGE_ARRAY
    mov x2, x21
    ldr x21, [sp, #32]
    add sp, sp, #48
    mov x1, #0
#else
    add sp, sp, #32
    mov x1, #0
    mov x2, #0
#endif
    b xnu_vm_alloc_native

vm_page_alloc_guard_fail:
#ifdef SHENNONG_PMAP_PAGE_ARRAY
    mov x8, x21
    ldr x21, [sp, #32]
    add sp, sp, #48
    cbnz x8, vm_page_array_fail
#else
    add sp, sp, #32
#endif
vm_page_alloc_fail:
    mov x15, #0
vm_page_alloc_finish:
    ldr x23, [sp, #0x58]
    ldr x22, [sp, #0x60]
    add sp, sp, #0x110
    b console_restore_tables
    .popsection
#endif
#ifdef SHENNONG_VM_MEM_RETURN
    // XNU's video alias is live here. Check all 16 writable 4 KiB
    // translations before making any store. The existing video profile
    // proved the base page on hardware. x17 is the return PC and LR is
    // untouched, so the hooks do not introduce a native stack frame.
    .pushsection .shennong_vm_trace, "ax"
vm_trace_draw:
    ldr x8, xnu_vinfo + 16
    tst x8, #0xfff
    b.ne vm_trace_done
    add x8, x8, x14
    mov x10, #0xfc400000
    add x10, x10, x14
    add x11, x8, #0x10, lsl #12
    mov x12, x8
vm_trace_check_page:
    at s1e1w, x12
    isb
    mrs x9, par_el1
    tbnz x9, #0, vm_trace_done
    and x9, x9, #0x000ffffffffff000
    cmp x9, x10
    b.ne vm_trace_done
    add x12, x12, #1, lsl #12
    add x10, x10, #1, lsl #12
    cmp x12, x11
    b.lo vm_trace_check_page
vm_trace_paint:
    str w15, [x8], #4
    cmp x8, x11
    b.lo vm_trace_paint
    dsb sy
vm_trace_done:
    br x17

vm_zalloc_return_witness:
    vm_trace_mark 0x370000, 0xff00ffff
    adrp x8, xnu_kmem_kernel_map  // Replay the displaced page address.
    b xnu_vm_zalloc_resume
    .popsection
#endif
#ifdef SHENNONG_VM_ZALLOC_TRACE
    .pushsection .shennong_zalloc_trace, "ax"
    .equ zalloc_enter_color, 0xffff00ff
    .equ zalloc_return_color, 0xff00ff00

zalloc_grid_reset:
    // Only this pre-dispatch hook clears the tiles. Keep the earlier bands.
    mov w3, #0
zalloc_grid_reset_tile:
    mov w14, w3
    mov w15, #0xff000000
    bl zalloc_grid_draw
    add w3, w3, #1
    cmp w3, #ZALLOC_GRID_TILES
    b.lo zalloc_grid_reset_tile
    mov w0, #7
    b xnu_vm_fault_resume

zalloc_callback_enter:
#ifdef SHENNONG_BOOT_OSLOG
    cmp w19, #12
    b.eq boot_oslog_callback_enter
#endif
#if defined(SHENNONG_BOOT_MACH_IPC) && !defined(SHENNONG_BOOT_BSD_ENTRY)
    cmp w19, #13
    b.eq boot_mach_ipc_callback_enter
#endif
    cmp w19, #7
    b.ne zalloc_callback_enter_resume
    mov w15, #zalloc_enter_color
    bl zalloc_callback_index
    bl zalloc_grid_draw
zalloc_callback_enter_resume:
    ldp x8, x0, [x23, #8]
    b xnu_zalloc_callback_enter_resume  // Execute the original BLR.

zalloc_callback_return:
#ifdef SHENNONG_BOOT_OSLOG
    cmp w19, #12
    b.eq boot_oslog_callback_return
#endif
#if defined(SHENNONG_BOOT_MACH_IPC) && !defined(SHENNONG_BOOT_BSD_ENTRY)
    cmp w19, #13
    b.eq boot_mach_ipc_callback_return
#endif
    cmp w19, #7
    b.ne zalloc_callback_return_resume
    mov w15, #zalloc_return_color
    bl zalloc_callback_index
    bl zalloc_grid_draw
zalloc_callback_return_resume:
    add x23, x23, #24
    b xnu_zalloc_callback_return_resume

#ifdef SHENNONG_BOOT_OSLOG
boot_oslog_callback_enter:
    mov w15, #zalloc_enter_color
    bl boot_oslog_phase_tile
    bl zalloc_grid_draw
    b zalloc_callback_enter_resume

boot_oslog_callback_return:
    mov w15, #zalloc_return_color
    bl boot_oslog_phase_tile
    bl zalloc_grid_draw
    b zalloc_callback_return_resume

boot_oslog_phase_tile:
    // The pinned dispatcher uses x23 as the unincremented record pointer.
    ldr w14, [x23]
    sub w14, w14, #8
    cmp w14, #4
    b.hi zalloc_trace_failed
    add w14, w14, #774
    ret

boot_machine_info_done:
    mov w14, #771
    mov w15, #zalloc_return_color
    bl zalloc_grid_draw
    ldr w8, [x20, #0x284]
    b xnu_boot_machine_info_resume

boot_atm_done:
    mov w14, #772
    mov w15, #zalloc_return_color
    bl zalloc_grid_draw
    mov w0, #12
    b xnu_boot_atm_resume

boot_oslog_done:
    mov w14, #773
    mov w15, #0xffff0000
    adrp x8, xnu_kmem_startup_phase
    ldr w8, [x8, :lo12:xnu_kmem_startup_phase]
    cmp w8, #12
    b.ne boot_oslog_show
    mov w15, #zalloc_return_color
boot_oslog_show:
#ifdef SHENNONG_BOOT_MACH_IPC
    str x30, [sp, #-16]!
    bl zalloc_grid_draw
    ldr x30, [sp], #16
    adrp x8, xnu_kmem_startup_phase
    ldr w8, [x8, :lo12:xnu_kmem_startup_phase]
    cmp w8, #12
    b.ne halt
    ldr w8, [x20, #0x284]
    b xnu_boot_oslog_resume
#else
    bl zalloc_grid_draw
    b halt
#endif
#endif

#ifdef SHENNONG_BOOT_MACH_IPC
    .macro boot_observe_return name, tile, displaced
\name:
    str x30, [sp, #-16]!
    mov w14, #\tile
    mov w15, #zalloc_return_color
    bl zalloc_grid_draw
    ldr x30, [sp], #16
    .inst \displaced
    b xnu_\name\()_resume
    .endm
    // SHENNONG_BOOT_MACH_IPC_RETURNS

#ifndef SHENNONG_BOOT_BSD_ENTRY
boot_mach_ipc_index:
    ldr w14, [x23]
    cmp w14, #13
    b.ne zalloc_trace_failed
    adrp x8, xnu_first_mach_ipc
    add x8, x8, :lo12:xnu_first_mach_ipc
    sub x8, x23, x8
    mov x9, #24
    udiv x14, x8, x9
    msub x8, x14, x9, x8
    cbnz x8, zalloc_trace_failed
    cmp x14, #SHENNONG_MACH_IPC_CALLBACKS
    b.hs zalloc_trace_failed
    add w14, w14, #786
    ret

boot_mach_ipc_callback_enter:
    mov w15, #zalloc_enter_color
    bl boot_mach_ipc_index
    bl zalloc_grid_draw
    b zalloc_callback_enter_resume

boot_mach_ipc_callback_return:
    mov w15, #zalloc_return_color
    bl boot_mach_ipc_index
    bl zalloc_grid_draw
    b zalloc_callback_return_resume

#endif

boot_mach_ipc_done:
    mov w14, #785
    mov w15, #0xffff0000
    adrp x8, xnu_kmem_startup_phase
    ldr w8, [x8, :lo12:xnu_kmem_startup_phase]
    cmp w8, #13
    b.ne boot_mach_ipc_show
    mov w15, #zalloc_return_color
boot_mach_ipc_show:
#ifdef SHENNONG_BOOT_BSD_ENTRY
    str x30, [sp, #-16]!
    bl zalloc_grid_draw
    ldr x30, [sp], #16
    adrp x8, xnu_kmem_startup_phase
    ldr w8, [x8, :lo12:xnu_kmem_startup_phase]
    cmp w8, #13
    b.ne halt
    ldr w8, [x20, #0x284]
    b xnu_boot_mach_ipc_done_resume

boot_adt_check_pages:
    sub x10, x8, x22
    add x10, x10, x23
    mov x11, #((SHENNONG_ADT_SIZE + 4095) >> 12)
    mov x12, x8
1:
    at s1e1r, x12
    isb
    mrs x9, par_el1
    tbnz x9, #0, arm_init_failed
    ubfx x9, x9, #12, #40
    cmp x9, x10, lsr #12
    b.ne arm_init_failed
    add x12, x12, #1, lsl #12
    add x10, x10, #1, lsl #12
    subs x11, x11, #1
    b.ne 1b
    ret

    .macro continuous_hook name, tile, displaced, stop=0, indirect=0
\name:
    stp x14, x30, [sp, #-16]!
    mov w14, #\tile
    bl continuous_draw
    ldp x14, x30, [sp], #16
    .if \stop
    msr daifset, #3
    b halt  // Stop at the boundary selected by the build profile.
    .elseif \indirect
    br x8
    .elseif \displaced == 0
    b xnu_\name\()_target
    .else
    .inst \displaced
    b xnu_\name\()_resume
    .endif
    .endm
    // SHENNONG_CONTINUOUS_SITES

continuous_draw:
    // Preserve state at non-call hooks, including flags and PAR_EL1.
    stp x8, x9, [sp, #-96]!
    stp x10, x11, [sp, #16]
    stp x12, x13, [sp, #32]
    stp x15, x30, [sp, #48]
    mrs x9, daif
    msr daifset, #3
    mrs x10, par_el1
    mrs x11, nzcv
    stp x9, x10, [sp, #64]
    str x11, [sp, #80]
#ifdef SHENNONG_POSTMODLOAD_ITERATIONS
    // Each of the first eight indices has its own cells. Later indices share
    // the final group. Only the indexed scan hooks use tiles at or above BASE.
    cmp w14, #SHENNONG_SCAN_TILE_BASE
    b.hs continuous_draw_scan_iteration
continuous_draw_tile:
    .pushsection .shennong_postmodload_trace, "ax"
continuous_draw_scan_iteration:
    mov x9, #SHENNONG_SCAN_INDIVIDUAL
    cmp x25, x9
    csel w9, w25, w9, lo
    add w14, w14, w9, lsl #SHENNONG_SCAN_STRIDE_SHIFT
    b continuous_draw_tile
    .popsection
#endif
    mov w15, #zalloc_return_color
#ifdef SHENNONG_POSTMODLOAD_VALUES
    cmp w14, #SHENNONG_SCAN_VALUE_BASE
    b.hs continuous_draw_scan_value
continuous_draw_value_ready:
    .pushsection .shennong_postmodload_trace, "ax"
#ifdef SHENNONG_TRACE_BOOT_FAILURE
    .macro boot_failure_draw tile
    mov w14, #\tile
    bl continuous_draw
    .endm

boot_sync_exception:
    stp x14, x25, [sp, #-32]!
    str x30, [sp, #16]
    boot_failure_draw SHENNONG_EXCEPTION_SEEN
    mrs x25, esr_el1
    boot_failure_draw SHENNONG_EXCEPTION_ESR
    mrs x25, elr_el1
    boot_failure_draw SHENNONG_EXCEPTION_ELR_LOW
    mrs x25, far_el1
    boot_failure_draw SHENNONG_EXCEPTION_FAR_LOW
    ldr x30, [sp, #16]
    ldp x14, x25, [sp], #32
    mrs x1, esr_el1
    b xnu_boot_sync_exception_resume

boot_panic:
    stp x14, x25, [sp, #-32]!
    str x30, [sp, #16]
    boot_failure_draw SHENNONG_PANIC_SEEN
    ldr x25, [sp, #16]
    boot_failure_draw SHENNONG_PANIC_RETURN_ADDRESS_LOW
    ldr x30, [sp, #16]
    ldp x14, x25, [sp], #32
    sub sp, sp, #0x20
    b xnu_boot_panic_resume
#endif
continuous_draw_scan_value:
    mov w15, w25
    b.ne 1f
    ldr w15, [sp, #8]  // Saved native w9, the count.
1:
    orr x15, x15, #(1 << 32)
    b continuous_draw_value_ready
    .popsection
#endif
    bl zalloc_grid_draw
    ldr x11, [sp, #80]
    ldp x9, x10, [sp, #64]
    msr nzcv, x11
    msr par_el1, x10
    msr daif, x9
    ldp x15, x30, [sp, #48]
    ldp x12, x13, [sp, #32]
    ldp x10, x11, [sp, #16]
    ldp x8, x9, [sp], #96
    ret
#else
    bl zalloc_grid_draw
    b halt  // Before PMAP_ACTIVATE_KERNEL and machine_init.
#endif
#endif

#ifdef SHENNONG_TRACE_PANIC_FRAME
    .pushsection .shennong_postmodload_trace, "ax"
boot_panic_frame:
    // Preserve the CBNZ at the native exchange, including the retry target.
    cbz w10, panic_frame_acquired
    b xnu_panic_frame_retry
panic_frame_acquired:
    // The native function passes x20 = arm_saved_state_t *, w21 = flavor.
    // Offsets match its native loads through 0xfffffff0079e1028.
    // Compare the flavor without changing the incoming NZCV.
    stp x8, x9, [sp, #-16]!
    sub w8, w21, #0x15
    cbz w8, panic_frame_supported
    ldp x8, x9, [sp], #16
    b xnu_panic_frame_resume
panic_frame_supported:
    ldp x8, x9, [sp], #16
    stp x8, x9, [sp, #-144]!
    stp x10, x11, [sp, #16]
    stp x12, x13, [sp, #32]
    stp x14, x15, [sp, #48]
    stp x25, x26, [sp, #64]
    stp x27, x30, [sp, #80]
    mrs x8, daif
    msr daifset, #3
    mrs x9, par_el1
    stp x8, x9, [sp, #96]
    mrs x8, nzcv
    str x8, [sp, #-16]!

    ldr w8, [x20, #0x120]
    ldr x9, [x20, #0x108]
    lsr x10, x9, #32
    ldr x11, [x20, #0xf8]
    lsr x12, x11, #32
    ldr x13, [x20, #0x118]
    lsr x14, x13, #32
    stp w8, w10, [sp, #128]
    stp w9, w12, [sp, #136]
    stp w11, w14, [sp, #144]
    stp w13, w19, [sp, #152]

    add x27, sp, #128
    mov w26, #SHENNONG_PANIC_FRAME_FIRST
panic_frame_row:
    ldr w25, [x27], #4
panic_frame_bit:
    mov w14, w26
    mov w8, #0xff00ffff
    mov w9, #0xffffff00
    tst w25, #0x80000000
    csel w15, w9, w8, ne
    bl zalloc_grid_draw
    lsl w25, w25, #1
    add w26, w26, #1
    tst w26, #31
    b.ne panic_frame_bit
    cmp w26, #SHENNONG_PANIC_FRAME_END
    b.lo panic_frame_row

    ldr x8, [sp], #16
    msr nzcv, x8
    ldp x8, x9, [sp, #96]
    msr par_el1, x9
    msr daif, x8
    ldp x27, x30, [sp, #80]
    ldp x25, x26, [sp, #64]
    ldp x14, x15, [sp, #48]
    ldp x12, x13, [sp, #32]
    ldp x10, x11, [sp, #16]
    ldp x8, x9, [sp], #144
    b xnu_panic_frame_resume
    .popsection
#endif

zalloc_callback_index:
    // x23 is the live sorted startup cursor, before the native increment.
    adrp x8, xnu_first_zalloc
    add x8, x8, :lo12:xnu_first_zalloc
    sub x8, x23, x8
    mov x9, #24
    udiv x14, x8, x9
    msub x8, x14, x9, x8
    cbnz x8, zalloc_trace_failed
    cmp x14, #768
    b.hs zalloc_trace_failed
    ret

    .macro zalloc_stage name, cell, target, stack_pair=0
\name\()_witness:
    .if \stack_pair
    sub sp, sp, #32
    str x30, [sp, #16]
    .else
    str x30, [sp, #-16]!
    .endif
    mov w14, #\cell
    mov w15, #zalloc_enter_color
    bl zalloc_grid_draw
    .if \stack_pair
    // Forward the caller's two stack arguments at the callee's SP.
    ldp x16, x17, [sp, #32]
    stp x16, x17, [sp]
    .endif
    bl xnu_\target
\name\()_after_native:
    mov w14, #\cell
    mov w15, #zalloc_return_color
    bl zalloc_grid_draw
    .if \stack_pair
    ldr x30, [sp, #16]
    add sp, sp, #32
    .else
    ldr x30, [sp], #16
    .endif
    ret
    .endm
    zalloc_stage zalloc_metadata, 768, zalloc_metadata
    zalloc_stage zalloc_meta_populate, 769, zalloc_meta_populate
    zalloc_stage zalloc_memory_populate, 770, zalloc_memory_populate

    // Shared helper hooks check the saved parent LR before claiming a tile.
    .macro zalloc_scoped_stage name, cell, parent, alternate=
\name\()_witness:
    ldr x8, [x29, #8]
    adr x9, \parent\()_after_native
    cmp x8, x9
    b.eq \name\()_trace_witness
    .ifnb \alternate
    adr x9, \alternate\()_after_native
    cmp x8, x9
    b.eq \name\()_trace_witness
    .endif
    b xnu_\name
    zalloc_stage \name\()_trace, \cell, \name
    .endm
    // SHENNONG_KALLOC_STAGES

#ifdef SHENNONG_BOOT_BSD_ENTRY
    .set grid_fault, grid_done
#else
    .set grid_fault, zalloc_trace_failed
#endif
zalloc_grid_draw:
    // 32 columns by 25 rows. Each 32x8 tile occupies a 40x12 cell.
    // Use only x8-x17 so the original callback arguments survive.
    lsr w9, w14, #5
    and w10, w14, #31
    mov w11, #12
    mov w12, #672
    madd w9, w9, w11, w12
    mov w11, #160
    mov w12, #320
    madd w10, w10, w11, w12
    mov x13, #5760
    madd w14, w9, w13, w10
    adrp x8, xnu_vinfo + 16
    ldr x8, [x8, :lo12:xnu_vinfo + 16]
    tst x8, #0xfff
    b.ne grid_fault
    add x8, x8, x14
    and x12, x8, #0xfffffffffffff000
    and x14, x14, #0xfffffffffffff000
    mov x10, #0xfc400000
    add x10, x10, x14
    mov x11, #(7 * 5760 + 127)
    add x11, x8, x11
    and x11, x11, #0xfffffffffffff000
zalloc_grid_check_page:
    at s1e1w, x12
    isb
    mrs x9, par_el1
    tbnz x9, #0, grid_fault
    and x9, x9, #0x000ffffffffff000
    cmp x9, x10
    b.ne grid_fault
    add x12, x12, #1, lsl #12
    add x10, x10, #1, lsl #12
    cmp x12, x11
    b.ls zalloc_grid_check_page

#ifdef SHENNONG_POSTMODLOAD_VALUES
    tbnz x15, #32, zalloc_grid_bits
#endif
    mov w11, #8
zalloc_grid_row:
    mov x12, x8
    add x9, x8, #128
zalloc_grid_pixel:
    stp w15, w15, [x12], #8
    cmp x12, x9
    b.lo zalloc_grid_pixel
    add x8, x8, x13
    subs w11, w11, #1
    b.ne zalloc_grid_row
zalloc_grid_flush:
    dsb sy
grid_done:
    ret

#ifdef SHENNONG_POSTMODLOAD_VALUES
    .pushsection .shennong_postmodload_trace, "ax"
zalloc_grid_bits:
    // Use the already validated 32x8 rectangle. The upper and lower halves
    // display the high and low 16 bits, respectively, two pixels per bit.
    mov w11, #8
1:
    mov w10, w15
    cmp w11, #4
    b.hi 2f
    lsl w10, w10, #16
2:
    mov x12, x8
    add x9, x8, #128
3:
    adds w10, w10, w10
    csetm w14, cs
#ifdef SHENNONG_TRACE_BOOT_FAILURE
    // Add a blue-to-red transition to improve camera separation.
    and w14, w14, #0x00ff00ff
    eor w14, w14, #0x000000ff
    orr w14, w14, #0x0000ff00  // Cyan zero, yellow one.
#else
    and w14, w14, #0x00ff0000
    eor w14, w14, #0x0000ff00  // Green zero, yellow one.
#endif
    orr w14, w14, #0xff000000
    stp w14, w14, [x12], #8
    cmp x12, x9
    b.lo 3b
    add x8, x8, x13
    subs w11, w11, #1
    b.ne 1b
    b zalloc_grid_flush
    .popsection
#endif

zalloc_trace_failed:
    // Report failure on the previously checked magenta strip if still mapped.
    // Never store through an invalid framebuffer translation.
    vm_trace_mark 0x360000, 0xffff0000
    b halt
    .popsection
#endif
#elif defined(SHENNONG_ARM_INIT_TEXT)
    b arm_init_text_witness

    // This diagnostic halts before arm_init's platform tail. Place the
    // text helper in that unused part of the locked Mach-O, not over VBAR.
    .pushsection .shennong_text, "ax"
arm_init_text_witness:
    b.ne console_text_failed

    // Fixed vc_info layout. Check the dimensions used by the native painter.
    ldr x9, =xnu_vinfo
    ldp w10, w11, [x9]
    cmp w10, #3200
    b.ne console_text_failed
    cmp w11, #1440
    b.ne console_text_failed
    ldp w10, w11, [x9, #8]
    cmp w10, #32
    b.ne console_text_failed
    mov w26, #5760
    cmp w11, w26
    b.ne console_text_failed
    ldr x25, [x9, #16]
    tst x25, #0xfff
    b.ne console_text_failed

    // Cursor at column 82, row 42. An 8x16 glyph uses 32 bytes per scan
    // line. Include the final cursor cell in the 15-cell write bounds.
    ldr x10, =(42 * 16 * 5760 + 82 * 32)
    add x24, x25, x10
    mov x21, x24
    mov w20, #16
console_text_check_row:
    mov x0, x21
    bl console_text_check_page
    cbnz w0, console_text_failed
    add x0, x21, #479
    bl console_text_check_page
    cbnz w0, console_text_failed
    add x21, x21, x26
    subs w20, w20, #1
    b.ne console_text_check_row

    // The video terminal is initialized but still disabled. Opt in for
    // this single line, without gc_enable's full-screen clear or allocation.
    adrp x8, xnu_console_disabled
    ldr w9, [x8, :lo12:xnu_console_disabled]
    cbnz w9, console_text_failed
    adrp x8, xnu_console_index
    ldr w9, [x8, :lo12:xnu_console_index]
    cmp w9, #1
    b.ne console_text_failed
    adrp x8, xnu_gc_initialized
    ldr w9, [x8, :lo12:xnu_gc_initialized]
    cmp w9, #1
    b.ne console_text_failed
    ldr x27, =xnu_gc_enabled
    ldr w9, [x27]
    cbnz w9, console_text_failed
    ldr x8, =xnu_gc_x
    mov w9, #82
    mov w10, #42
    stp w9, w10, [x8]
    ldr x21, =xnu_pe_putc
    ldr x21, [x21]
    adr x19, console_text
    mov w9, #1
    str w9, [x27]
console_text_emit:
    ldrb w0, [x19], #1
    cbz w0, console_text_emitted
    blr x21
    b console_text_emit
console_text_emitted:
    str wzr, [x27]
    dsb sy
    ldr x8, =xnu_gc_x
    ldp w9, w10, [x8]
    cmp w9, #96
    b.ne console_text_failed
    cmp w10, #42
    b.ne console_text_failed

    // Compare the native first glyph with the original ISO font mask.
    ldr x8, =xnu_iso_font
    add x8, x8, #(88 * 16)     // ASCII X
    adrp x9, xnu_vc_color_back
    ldr w9, [x9, :lo12:xnu_vc_color_back]
    adrp x10, xnu_vc_color_fore
    ldr w10, [x10, :lo12:xnu_vc_color_fore]
    cmp w9, w10
    b.eq console_text_failed
    mov w12, #16
console_text_verify_row:
    ldrb w11, [x8], #1
    mov x13, x24
    mov w14, #8
console_text_verify_pixel:
    tst w11, #1
    csel w15, w10, w9, ne
    ldr w16, [x13], #4
    cmp w15, w16
    b.ne console_text_failed
    lsr w11, w11, #1
    subs w14, w14, #1
    b.ne console_text_verify_pixel
    add x24, x24, x26
    subs w12, w12, #1
    b.ne console_text_verify_row
    mov x15, #1
    b console_restore_tables

console_text_failed:
    mov x15, #0
    b console_restore_tables

console_text_check_page:
    at s1e1w, x0
    isb
    mrs x9, par_el1
    ubfx x11, x9, #12, #40
    sub x10, x0, x25
    lsr x10, x10, #12
    mov w12, #0xc400
    movk w12, #0xf, lsl #16
    add x10, x10, x12
    tst x9, #1
    ccmp x10, x11, #0, eq
    cset w0, ne
    ret

console_text:
    .asciz "XNU CONSOLE OK"
    .p2align 2
    .ltorg
    .popsection
#endif
#else
    // serial_init returns zero without a SoC node. The pinned startup
    // driver publishes phase 4 after completing the KPRINTF callbacks.
    ldr x9, =xnu_console_startup_phase
    ldr w9, [x9]
    cmp w9, #4
    ccmp w19, #0, #0, eq
#ifdef SHENNONG_ARM_INIT_KPRINTF
    // Serial mode is read via the original arm_init x20 alias.
    ldr w9, [x20]
    ccmp w9, #0, #0, eq
    ldr x9, =xnu_pe_kputc
    ldr x9, [x9]
    ldr x10, =xnu_console_write_unbuffered
    ccmp x9, x10, #0, eq
#endif
#endif
#ifndef SHENNONG_ARM_INIT_TEXT
    cset x15, eq
    b console_restore_tables
#endif
#else
    ldp x16, x17, [sp], #16
    ldp x12, x13, [sp], #16
    ldr x9, =xnu_avail_start
    ldr x10, [x9]
    cmp x10, x12
    b.ls vm_restore_failed_after_return
    cmp x10, x13
    b.hi vm_restore_failed_after_return
    ldr x9, =xnu_first_avail
    ldr x11, [x9]
    cmp x11, x10
    b.ne vm_restore_failed_after_return
    ldr x9, =xnu_low_glo
    ldp x11, x12, [x9, #0x68]
    add x11, x11, x12
    cmp x11, x10
    b.ne vm_restore_failed_after_return
    mrs x9, tpidr_el1
    ldr w9, [x9, #0x1d8]
    cmp w9, #0
    cset x15, eq
    b vm_restore_tables
#endif
#else
    ldr x30, =xnu_vm_return
    b xnu_native_vm_init
#endif

#if defined(SHENNONG_VM_TTBR)
.global vm_ttbr_allocation_witness, vm_ttbr_switch_witness, vm_ttbr_complete_witness
vm_ttbr_allocation_witness:
    // Bound the protection pages, low globals, dynamic L1 expansion and
    // physmap edge pages to the loader-owned RAM.
    ldr x8, =xnu_avail_start
    ldr x8, [x8]
    ldr x9, =xnu_avail_end
    ldr x9, [x9]
    adds x10, x8, #0x400, lsl #12
    b.cs vm_ttbr_failed
    cmp x10, x9
    b.hi vm_ttbr_failed
    ldr x30, =xnu_vm_prot_resume
    b xnu_arm_vm_prot_init

vm_ttbr_switch_witness:
    // The same executable block covers the native setters, continuation,
    // witness, and exception vector under the replacement table.
    ldp x8, x9, [sp, #0x158]
    sub x11, x9, x8
    ldr x12, =xnu_cpu_tte
    ldr x12, [x12]
    sub x13, x12, x11
    cmp x13, x0
    b.ne vm_ttbr_failed
    ldr x4, [sp, #0x58]
    ldr x4, [x4, #0x20]
    ldr x5, =xnu_avail_start
    ldr x5, [x5]
    cmp x13, x4
    ccmp x13, x5, #2, hs
    b.hs vm_ttbr_failed
    ldr x9, =xnu_ttbr_code_block
    ubfx x10, x9, #30, #8
    ldr x10, [x12, x10, lsl #3]
    and x13, x10, #3
    cmp x13, #3
    b.ne vm_ttbr_failed
    tbnz x10, #59, vm_ttbr_failed
#if defined(SHENNONG_VM_ACTIVE)
    tbnz x10, #62, vm_ttbr_failed
#endif
    and x10, x10, #0xfffffffff000
    cmp x10, x4
    ccmp x10, x5, #2, hs
    b.hs vm_ttbr_failed
    add x10, x10, x11
    ubfx x13, x9, #21, #9
#if defined(SHENNONG_VM_ACTIVE)
    ldr x7, [x10, x13, lsl #3]
#else
    ldr x10, [x10, x13, lsl #3]
#endif
    sub x14, x9, x11
    tst x14, #0x1fffff
    b.ne vm_ttbr_failed
    ldr x12, =0x0040000000000481
    orr x12, x14, x12
#if defined(SHENNONG_VM_ACTIVE)
    eor x7, x7, x12
    ldr x13, =0x0060ffffffe004c3
    tst x7, x13
#else
    eor x10, x10, x12
    ldr x13, =0x0060ffffffe004c3
    tst x10, x13
#endif
    b.ne vm_ttbr_failed
    // Read the empty root before the native setters. The active path also
    // keeps x19 pointing to the native variable used after invalidation.
    ldr x19, =xnu_invalid_ttep
#if defined(SHENNONG_VM_ACTIVE)
    // Both writable global pages share the already validated L2 table.
    ldr x6, =xnu_active_first_page
    ubfx x13, x6, #21, #9
    ldr x10, [x10, x13, lsl #3]
    and x13, x10, #3
    cmp x13, #3
    b.ne vm_ttbr_failed
    tbnz x10, #62, vm_ttbr_failed
    and x10, x10, #0xfffffffff000
    cmp x10, x4
    ccmp x10, x5, #2, hs
    b.hs vm_ttbr_failed
    add x10, x10, x11
    ldr x12, =0x0060fffffffff4c3
    ldr x13, =0x0060000000000403
    mov w15, #2
1:
    ubfx x8, x6, #12, #9
    ldr x7, [x10, x8, lsl #3]
    sub x8, x6, x11
    orr x8, x8, x13
    eor x7, x7, x8
    tst x7, x12
    b.ne vm_ttbr_failed
    add x6, x6, #2, lsl #12
    subs w15, w15, #1
    b.ne 1b
    ldr x6, [x19]
    cmp x6, x4
#else
    ldr x19, [x19]
    cmp x19, x4
#endif
    b.ne vm_ttbr_failed
#if !defined(SHENNONG_VM_ACTIVE)
    mov x15, x0
#endif
    mrs x16, ttbr0_el1
    mrs x17, ttbr1_el1
#ifdef SHENNONG_VM_RETURN
    stp x16, x17, [sp, #0x190]
#endif
    bl xnu_native_set_ttbr1
#if defined(SHENNONG_VM_ACTIVE)
    mov x0, x6
#else
    mov x0, x19
#endif
    bl xnu_native_set_ttbr0
    b xnu_ttbr_switch_resume

vm_ttbr_complete_witness:
#if defined(SHENNONG_VM_RETURN)
    // BOOTDATA maps the 16 KiB interrupt stack between its guard ranges.
    // Check every writable stack page under the replacement tables.
    ldp x10, x11, [sp, #0x158]
    sub x11, x11, x10
    ldr x9, =xnu_intstack_top
    sub x8, x9, #4, lsl #12
1:
    at s1e1w, x8
    isb
    mrs x10, par_el1
    tbnz x10, #0, vm_ttbr_restore_failed
    and x10, x10, #0xfffffffff000
    add x10, x10, x11
    cmp x10, x8
    b.ne vm_ttbr_restore_failed
    add x8, x8, #1, lsl #12
    cmp x8, x9
    b.lo 1b

    // The fixture has no AuxKC, UAT/SART or pmap I/O ranges. With 4 KiB
    // pages, at most 128 MiB RAM and 32 MiB of video, the guarded 2 MiB
    // covers pmap metadata, the ASID bitmap and both native L3 batches.
    ldr w9, [x27, #0x120]
    cmp w9, #12
    b.ne vm_ttbr_restore_failed
    ldr x9, =xnu_mem_size
    ldr x9, [x9]
    mov x8, #0x8000000
    cmp x9, x8
    b.hi vm_ttbr_restore_failed
    ldr x9, [sp, #0x58]
    ldr x10, [x9, #0x38]
    ldr x9, [x9, #0x48]
    umulh x11, x9, x10
    cbnz x11, vm_ttbr_restore_failed
    mul x11, x9, x10
    mov x8, #0x2000000
    cmp x11, x8
    b.hi vm_ttbr_restore_failed
    ldr x9, =xnu_avail_start
    ldr x13, [x9]
    ldr x9, =xnu_avail_end
    ldr x9, [x9]
    adds x14, x13, #0x200, lsl #12
    b.cs vm_ttbr_restore_failed
    cmp x14, x9
    b.hi vm_ttbr_restore_failed
    tst x13, #0xfff
    b.ne vm_ttbr_restore_failed
    stp x13, x14, [sp, #0x1a0]
    // Native pmap zeroes contiguous ranges. Check that the physical
    // aperture supplies contiguous writable aliases for the bounded range.
    mov x0, x13
    bl xnu_phystokv
    mov x12, x0
    b 3f
2:
    mov x0, x13
    bl xnu_phystokv
    cmp x0, x12
    b.ne vm_ttbr_restore_failed
3:
    at s1e1w, x0
    isb
    mrs x8, par_el1
    tbnz x8, #0, vm_ttbr_restore_failed
    and x8, x8, #0xfffffffff000
    cmp x8, x13
    b.ne vm_ttbr_restore_failed
    add x12, x12, #1, lsl #12
    add x13, x13, #1, lsl #12
    cmp x13, x14
    b.lo 2b
    ldr x8, [x24, #0x188]
    b xnu_active_resume
#elif defined(SHENNONG_VM_ACTIVE)
    ldr x9, =xnu_kva_active
    ldr w10, [x9]
    cmp w10, #1
    b.ne vm_ttbr_restore_failed
    ldr x9, =xnu_physmap_base
    ldp x12, x13, [x9]
    ldr x11, =xnu_invalid_tte
    mrs x7, ttbr0_el1
    mov w15, #2
1:
    ldp x9, x10, [x11], #16
    cmp x7, x10
    b.ne vm_ttbr_restore_failed
    mrs x7, ttbr1_el1
    cmp x9, x12
    ccmp x9, x13, #2, hs
    b.hs vm_ttbr_restore_failed
    at s1e1r, x9
    isb
    mrs x8, par_el1
    tbnz x8, #0, vm_ttbr_restore_failed
    and x8, x8, #0xfffffffff000
    cmp x8, x10
    b.ne vm_ttbr_restore_failed
    subs w15, w15, #1
    b.ne 1b
    mov x15, #1
#else
    mrs x8, ttbr0_el1
    cmp x8, x0
    b.ne vm_ttbr_restore_failed
    mrs x8, ttbr1_el1
    cmp x8, x15
    b.ne vm_ttbr_restore_failed
    mrs x8, sctlr_el1
    tbz x8, #0, vm_ttbr_restore_failed
    adr x9, vm_ttbr_complete_witness
    at s1e1r, x9
    isb
    mrs x8, par_el1
    tbnz x8, #0, vm_ttbr_restore_failed
    and x8, x8, #0xfffffffff000
    and x9, x9, #0x1ff000
    add x14, x14, x9
    cmp x8, x14
    cset x15, eq
#endif
    b vm_ttbr_restore
vm_ttbr_restore_failed:
    mov x15, #0
vm_ttbr_restore:
#ifdef SHENNONG_VM_RETURN
    ldp x23, x22, [sp, #0x158]
    b vm_restore_tables
#ifdef SHENNONG_ARM_INIT_CONSOLE
vm_restore_failed_after_return:
    mov x15, #0
console_restore_tables:
    ldp x16, x17, [sp]
    add sp, sp, #32
#else
vm_restore_failed_after_return:
    mov x15, #0
#endif
vm_restore_tables:
#endif
    dsb sy
    msr ttbr0_el1, x16
    msr ttbr1_el1, x17
    isb
    tlbi vmalle1is
    dsb ish
    isb
#ifndef SHENNONG_VM_RETURN
    ldp x23, x22, [sp, #0x158]
#endif
    mov x16, x15
    b arm_init_return
vm_ttbr_failed:
    ldp x23, x22, [sp, #0x158]
    b arm_init_failed
#elif defined(SHENNONG_VM_PROTECTION)
.global vm_protection_witness
vm_protection_witness:
    ldp x23, x22, [sp, #0x158]
    ldr x8, =xnu_avail_start
    ldr x8, [x8]
    ldr x9, =xnu_avail_end
    ldr x9, [x9]
    adds x10, x8, #0x100, lsl #12
    b.cs arm_init_failed
    cmp x10, x9
    b.hi arm_init_failed
    bl xnu_arm_vm_prot_init
    ldr x4, [x26, #0x20]
    ldr x5, =xnu_avail_start
    ldr x5, [x5]
    ldr x9, =xnu_avail_end
    ldr x9, [x9]
    cmp x5, x9
    b.hi arm_init_failed
    sub x14, x22, x23
    adr x8, vm_protection_rows
    mov w9, #4
    ldr x15, =xnu_cpu_tte
    ldr x15, [x15]
    // PXN, UXN, AF, AP[2:1] and the 4 KiB output address.
    ldr x17, =0x60fffffffff4c0
1:
    ldp x10, x11, [x8], #16
    ubfx x12, x10, #30, #8
    ldr x12, [x15, x12, lsl #3]
    and x13, x12, #3
    cmp x13, #3
    b.ne arm_init_failed
    and x12, x12, #0xfffffffff000
    cmp x12, x4
    ccmp x12, x5, #2, hs
    b.hs arm_init_failed
    add x12, x12, x14
    ubfx x13, x10, #21, #9
    ldr x12, [x12, x13, lsl #3]
    and x13, x12, #3
    cmp x13, #3
    b.ne arm_init_failed
    and x12, x12, #0xfffffffff000
    cmp x12, x4
    ccmp x12, x5, #2, hs
    b.hs arm_init_failed
    add x12, x12, x14
    ubfx x13, x10, #12, #9
    ldr x12, [x12, x13, lsl #3]
    and x13, x12, #3
    cmp x13, #3
    b.ne arm_init_failed
    sub x10, x10, x14
    orr x10, x10, x11
    eor x12, x12, x10
    tst x12, x17
    b.ne arm_init_failed
    subs w9, w9, #1
    b.ne 1b
#elif defined(SHENNONG_VM_SEGMENTS)
.global vm_segments_witness
vm_segments_witness:
    ldr x22, [sp, #0x160]
    ldr x23, [sp, #0x158]
    adr x8, vm_segment_rows
    mov w9, #4
1:
    ldp x10, x11, [x8], #16
    ldp x12, x13, [x8], #16
    ldr x10, [x10]
    ldr x11, [x11]
    cmp x10, x12
    ccmp x11, x13, #0, eq
    b.ne arm_init_failed
    subs w9, w9, #1
    b.ne 1b
#elif defined(SHENNONG_VM_MAPPINGS)
.global vm_mappings_witness
vm_mappings_witness:
    ldr x22, [sp, #0x160]
    ldr x23, [sp, #0x158]
    ldp x8, x9, [x26, #0x10]
    add x8, x8, x9
    ldr x9, =xnu_avail_end
    ldp x10, x11, [x9]
    cmp x10, x8
    b.ne arm_init_failed
    cmp x11, x8
    b.ne arm_init_failed

    // At this exit x19 is one stride beyond the last L1 slot the
    // original loop visited. The capped head, sub-1 GiB slide and
    // 16 MiB padding bound that loop to at most two 1 GiB strides.
    ldr x9, [x27, #0x118]
    sub x10, x19, x9
    tst x10, #0x3fffffff
    b.ne arm_init_failed
    lsr x10, x10, #30
    sub x8, x10, #1
    cmp x8, #1
    b.hi arm_init_failed
    ubfx x9, x9, #30, #8
    ldr x11, [x26, #0x20]
    add x11, x11, #2, lsl #12
    add x13, x11, x10, lsl #12
    ldr x14, =xnu_avail_start
    ldr x14, [x14]
    cmp x14, x13
    b.ne arm_init_failed
    ldr x12, =xnu_cpu_tte
    ldr x12, [x12]
    add x12, x12, x9, lsl #3
    orr x8, x11, #0x3
    orr x8, x8, #0x2000000000000000
1:
    ldr x9, [x12], #8
    cmp x9, x8
    b.ne arm_init_failed
    add x8, x8, #1, lsl #12
    subs x10, x10, #1
    b.ne 1b
    sub x9, x22, x23
    add x11, x11, x9
    add x13, x13, x9
2:
    ldp x8, x9, [x11], #16
    orr x8, x8, x9
    cbnz x8, arm_init_failed
    cmp x11, x13
    b.lo 2b
#else
.global vm_tables_witness
vm_tables_witness:
    // The original VM prologue saved the aliases used for the display exit.
    ldr x22, [sp, #0x160]
    ldr x23, [sp, #0x158]
    ldr x8, [x26, #0x20]
    ldr x9, =xnu_invalid_tte
    ldp x10, x11, [x9]
    cmp x11, x8
    b.ne arm_init_failed
    ldr x9, =xnu_cpu_tte
    ldp x12, x13, [x9]
    add x8, x8, #1, lsl #12
    cmp x13, x8
    b.ne arm_init_failed
    ldr x9, =xnu_avail_start
    ldr x11, [x9]
    add x8, x8, #1, lsl #12
    cmp x11, x8
    b.ne arm_init_failed
    add x13, x10, #1, lsl #12
    cmp x13, x12
    b.ne arm_init_failed
    add x12, x12, #1, lsl #12
1:
    ldp x8, x9, [x10], #16
    orr x8, x8, x9
    cbnz x8, arm_init_failed
    cmp x10, x12
    b.lo 1b
#endif
#elif defined(SHENNONG_STARTUP_INIT)
.global timer_return_witness
timer_return_witness:
    // The original startup walker must reach LOCKS and leave its cursor at
    // the first sorted entry beyond that phase.
    ldr x8, =xnu_startup_phase
    ldr w9, [x8]
    cmp w9, #3
    b.ne arm_init_failed
    ldr x8, =xnu_startup_entry_cur
    ldr x9, [x8]
    ldr x10, =xnu_first_unrun
    cmp x9, x10
    b.ne arm_init_failed
    ldr w9, [x9]
    cmp w9, #3
    b.ls arm_init_failed

#ifndef SHENNONG_VM_RETURN
    // The original timer call setup publishes the empty long-term queue
    // and converts both scan parameters with the measured timebase.
    ldr x8, =xnu_longterm
    ldr x9, =xnu_longterm_queue
    ldr x9, [x9]
    cmp x8, x9
    b.ne arm_init_failed
    ldp x9, x10, [x8]
    cmp x8, x9
    b.ne arm_init_failed
    cmp x8, x10
    b.ne arm_init_failed
    ldr x8, =xnu_scan_limit_us
    ldr x9, =xnu_scan_limit_abs
    bl startup_verify_scan
    cbz w0, arm_init_failed
    ldr x8, =xnu_scan_interval_us
    ldr x9, =xnu_scan_interval_abs
    bl startup_verify_scan
    cbz w0, arm_init_failed
#endif
#ifdef SHENNONG_PROCESSOR_INIT
    // Replay the displaced original cpu_init call, then read what it wrote.
    bl xnu_cpu_init
    ldr x8, =xnu_boot_cpu_data
    ldrb w9, [x8, #0x61]
    cmp w9, #1
    b.ne arm_init_failed
    ldr x9, [x8, #0x140]
    cmn x9, #1
    b.ne arm_init_failed
    b xnu_processor_resume

.global processor_return_witness
processor_return_witness:
    ldr x8, =xnu_boot_processor
    ldr x9, =xnu_processor_array
    ldr x9, [x9]
    cmp x9, x8
    b.ne arm_init_failed
    ldr x9, [x8, #0x28]
    ldr x10, =xnu_pset0
    cmp x9, x10
    b.ne arm_init_failed
#endif
    str xzr, [x25]
    b startup_passed

#ifndef SHENNONG_VM_RETURN
startup_verify_scan:
    ldr x8, [x8]
    ldr x9, [x9]
    cbz x8, startup_scan_bad
    cbz x9, startup_scan_bad
    mul x8, x8, x27
    ldr w10, =1000000
    udiv x8, x8, x10
    cmp x8, x9
    cset w0, eq
    ret
startup_scan_bad:
    mov w0, #0
    ret
#endif
startup_passed:
#endif
#endif
#endif
    mov x16, #1
#endif
    b arm_init_return
#endif
mmu_identity_return:
    bic x9, x9, #1
    bic x9, x9, #4
    bic x9, x9, #0x1000
    dsb sy
    msr sctlr_el1, x9
    isb
    tlbi vmalle1
    dsb sy
    isb
    mrs x9, sctlr_el1
    mov x10, #0x1005
    tst x9, x10
    b.ne halt
    cbz x16, mmu_failed
#if defined(SHENNONG_VM_MEM_RETURN)
    // Keep all checkpoints visible after successfully restoring the MMU.
    b halt
#elif defined(SHENNONG_VM_FAULT_INIT)
    // Bright yellow confirms native vm_fault_init published a bounded threshold.
    mov w15, #0xee68
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_KMEM_STARTUP)
    // Pale violet confirms the completed native KMEM callback dispatch.
    mov w15, #0xa9ff
    movk w15, #0xfff0, lsl #16
#elif defined(SHENNONG_KMEM_INIT)
    // Amber confirms kmem_init return and kernel-map publication.
    mov w15, #0xad3f
    movk w15, #0xffe6, lsl #16
#elif defined(SHENNONG_VM_MAP_INIT)
    // Turquoise marks the native VM map return and three populated zones.
    mov w15, #0xdcae
    movk w15, #0xff38, lsl #16
#elif defined(SHENNONG_VM_OBJECT_BOOTSTRAP)
    // Pink-purple confirms native VM object bootstrap and all readbacks.
    mov w15, #0x94d7
    movk w15, #0xffe9, lsl #16
#elif defined(SHENNONG_ZONE_BOOTSTRAP)
    // Pale yellow marks a completed zone bootstrap and both idle callouts.
    mov w15, #0xe6a3
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_VM_PAGE_RETURN)
    // Coral confirms the native VM page-bootstrap return and accounting.
    mov w15, #0x7f50
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_PMAP_RETURN)
    // Lime confirms the native return, virtual range and published counts.
    mov w15, #0xff30
    movk w15, #0xff84, lsl #16
#elif defined(SHENNONG_PMAP_BATCH)
    // Light cyan confirms the bounded native batch and its queue links.
    mov w15, #0xdfff
    movk w15, #0xff36, lsl #16
#elif defined(SHENNONG_PMAP_FIRST_FREE)
    // Violet-pink confirms native descriptor initialization and queue links.
    mov w15, #0x3df5
    movk w15, #0xfff1, lsl #16
#elif defined(SHENNONG_PMAP_FIRST_PAGE)
    // Peach confirms the native first page and Low Globals readbacks.
    mov w15, #0xb080
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_PMAP_PAGE_ARRAY)
    // Lavender confirms pmap_startup published a valid resident page array.
    mov w15, #0xa0ff
    movk w15, #0xffba, lsl #16
#elif defined(SHENNONG_VM_BUCKET_INIT)
    // Yellow-green confirms the native bucket, lock, and bitmap readbacks.
    mov w15, #0xff50
    movk w15, #0xffc0, lsl #16
#elif defined(SHENNONG_VM_PAGE_ALLOC)
    // Gold confirms the first native VM allocation mappings.
    mov w15, #0xae00
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_VM_PAGE_INIT)
    // Mint green confirms the native VM allocation-tag readback.
    mov w15, #0xe090
    movk w15, #0xff20, lsl #16
#elif defined(SHENNONG_MACHINE_STARTUP)
    // Pink confirms the native machine_conf readbacks.
    mov w15, #0x68b4
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_ARM_INIT_TIMEBASE)
    // Sky blue = RGB(64, 192, 255).
    mov w15, #0xc0ff
    movk w15, #0xff40, lsl #16
#elif defined(SHENNONG_ARM_INIT_TEXT)
    // White is the pass stripe for the native text and glyph readback.
    mov w15, #-1
#elif defined(SHENNONG_ARM_INIT_VIDEO)
    // 0xffffa000 = RGB(255, 160, 0).
    mov w15, #0xa000
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_ARM_INIT_KPRINTF)
    // 0xff00ff00 = RGB(0, 255, 0).
    mov w15, #0xff00
    movk w15, #0xff00, lsl #16
#elif defined(SHENNONG_ARM_INIT_CONSOLE)
    // 0xff8000ff = RGB(128, 0, 255).
    mov w15, #0xff
    movk w15, #0xff80, lsl #16
#elif defined(SHENNONG_VM_RETURN)
    // 0xff00ffff = RGB(0, 255, 255).
    mov w15, #0xffff
    movk w15, #0xff00, lsl #16
#elif defined(SHENNONG_VM_ACTIVE)
    // 0xff00ff00 = RGB(0, 255, 0).
    mov w15, #0xff00
    movk w15, #0xff00, lsl #16
#elif defined(SHENNONG_VM_TTBR)
    // 0xffff8000 = RGB(255, 128, 0).
    mov w15, #0x8000
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_VM_PROTECTION)
    mov w15, #0x80ff
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_VM_SEGMENTS)
    mov w15, #0xff00
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_VM_MAPPINGS)
    mov w15, #0xffff
    movk w15, #0xff00, lsl #16
#elif defined(SHENNONG_VM_BOOTSTRAP)
    mov w15, #0xff00
    movk w15, #0xff80, lsl #16
#elif defined(SHENNONG_PROCESSOR_INIT)
    mov w15, #0x00ff
    movk w15, #0xffc0, lsl #16
#elif defined(SHENNONG_STARTUP_INIT)
    mov w15, #0x8000
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_EARLY_RTCLOCK)
    mov w15, #0xffff
    movk w15, #0xff00, lsl #16
#elif defined(SHENNONG_BOOT_CPU_DATA)
    mov w15, #0xff00
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_CPU_TOPOLOGY)
    mov w15, #0x00ff
    movk w15, #0x0080, lsl #16
#elif defined(SHENNONG_BOOT_TIMER)
    mov w15, #0xffff
    movk w15, #0xffff, lsl #16
#elif defined(SHENNONG_PLATFORM_EXPERT)
    mov w15, #0x8000
    movk w15, #0xffff, lsl #16
#else
#ifdef SHENNONG_ARM_INIT
    mov w15, #0xffff
#else
    mov w15, #0xff00
#endif
    movk w15, #0xff00, lsl #16
#endif
    bl draw_mmu_result
#if defined(SHENNONG_BOOT_TIMER) && !defined(SHENNONG_STARTUP_INIT)
    // Print F (CNTFRQ_EL0) and A (raw MPIDR_EL1) after the success band.
    mov x0, x27
    mov w1, #8
    mov w2, #15
    mov w3, #745
    bl draw_timer_hex
    mov x0, x28
    mov w1, #16
    mov w2, #10
    mov w3, #825
    bl draw_timer_hex
    dsb sy
#endif
    b halt
mmu_failed:
    mov w15, #0
    movk w15, #0xffff, lsl #16
    bl draw_mmu_result
    b halt
draw_mmu_result:
    mov x17, #0xfc400000
    ldr x13, =(5760 * 600)
    add x13, x17, x13
    mov x14, #36000
5:
    stp w15, w15, [x13], #8
    subs x14, x14, #1
    b.ne 5b
    dsb sy
    ret
#if defined(SHENNONG_BOOT_TIMER) && !defined(SHENNONG_STARTUP_INIT)
draw_timer_hex:
    // x0=value, w1=digits, w2=label glyph, w3=first row.
    mov x4, #5760
    mul x3, x3, x4
    mov x5, #0xfc400000
    add x5, x5, x3
    add x5, x5, #400
    adr x6, timer_hex_glyphs
    mov w7, #7
    mov w16, w2
draw_timer_digit:
    madd x8, x16, x7, x6
    mov x9, x5
    mov w10, #0
draw_timer_row:
    lsr w11, w10, #3
    ldrb w12, [x8, w11, uxtw]
    mov w13, #0
draw_timer_pixel:
    lsr w14, w13, #3
    mov w15, #16
    lsr w15, w15, w14
    tst w12, w15
    mov w15, #0xff000000
    csinv w15, w15, wzr, eq
    str w15, [x9, w13, uxtw #2]
    add w13, w13, #1
    cmp w13, #40
    b.ne draw_timer_pixel
    add x9, x9, x4
    add w10, w10, #1
    cmp w10, #56
    b.ne draw_timer_row
    cbz w1, draw_timer_done
    sub w1, w1, #1
    lsl w16, w1, #2
    lsr x16, x0, x16
    and w16, w16, #15
    add x5, x5, #192
    b draw_timer_digit
draw_timer_done:
    ret
timer_hex_glyphs:
// TIMER_GLYPHS
.p2align 2
#endif
#endif
#endif
#endif
halt:
    wfe
    b halt
''')
if args.vm_segments is not None:
    with asm.open("a", encoding="utf-8") as stream:
        stream.write("\n.p2align 3\nvm_segment_rows:\n")
        for row in segment_rows:
            stream.write("    .quad " + ", ".join(hex(value) for value in row) + "\n")
if args.vm_protection is not None:
    with asm.open("a", encoding="utf-8") as stream:
        stream.write("\n.p2align 3\nvm_protection_rows:\n")
        for row in protection_rows:
            stream.write("    .quad " + ", ".join(hex(value) for value in row) + "\n")
if check_timer:
    # Reuse the tested SEC diagnostic font at build time.
    import re
    probe = Path(__file__).resolve().parents[1] / 'package/ShennongProbe/H1Sec.c'
    table = probe.read_text().split('HexGlyphs[16][MeasureHeight] = {', 1)[1].split('};', 1)[0]
    glyphs = [list(map(int, re.findall(r'\d+', row))) for row in re.findall(r'\{([^}]*)\}', table)]
    assert len(glyphs) == 16 and all(len(glyph) == 7 and max(glyph) < 32 for glyph in glyphs)
    asm.write_text(asm.read_text().replace('// TIMER_GLYPHS', '\n'.join(
        '    .byte ' + ', '.join(map(str, glyph)) for glyph in glyphs)))
cc = ['clang', '--target=aarch64-none-elf']
linked_symbols = [f'--defsym=xnu_first_cpu={first:#x}']
if check_boot_args:
    cc.append('-DSHENNONG_BOOT_ARGS')
    # The pinned LC_SEGMENT_64 __TEXT starts at file offset zero.
    mach_base = struct.unpack_from('<Q', binary, 56)[0]
    assert binary[40:56].rstrip(b'\0') == b'__TEXT'
    assert struct.unpack_from('<Q', binary, 72)[0] == 0
    linked_symbols += [f'--defsym=xnu_virtual_base={mach_base:#x}',
                       f'--defsym=xnu_entry_offset={aligned_start - mach_base:#x}']
if check_stack:
    cc.append('-DSHENNONG_BOOTSTRAP_STACK')
    linked_symbols += [f'--defsym=xnu_stack_resume={witness_hook + 4:#x}',
                       '--defsym=xnu_intstack_top=0xfffffff007b88000',
                       '--defsym=xnu_excepstack_top=0xfffffff007b90000']
if check_tables:
    cc.append('-DSHENNONG_BOOTSTRAP_TABLES')
    linked_symbols.append(f'--defsym=xnu_tables_resume={stack_hook + 4:#x}')
if check_mmu:
    cc.append('-DSHENNONG_BOOTSTRAP_MMU')
    linked_symbols += [f'--defsym=xnu_common_start={tables_hook + 4:#x}',
                       f'--defsym=xnu_mmu_resume={mmu_pre_hook + 4:#x}']
if check_arm_init:
    cc.append('-DSHENNONG_ARM_INIT')
    linked_symbols += [f'--defsym=xnu_arm_init={arm_init:#x}',
                       f'--defsym=xnu_arm_init_post={arm_init_post_hook:#x}',
                       f'--defsym=xnu_arm_init_guard={arm_init_guard:#x}',
                       '--defsym=xnu_exception_vectors=0xfffffff007414000']
if check_platform_expert:
    cc.extend(['-DSHENNONG_PLATFORM_EXPERT', f'-DSHENNONG_ADT_SIZE={adt_size}'])
    linked_symbols += [
        '--defsym=xnu_set_kernel_tbi=0xfffffff0074101b0',
        f'--defsym=xnu_arm_init_resume={arm_init_post_hook+4:#x}',
        '--defsym=xnu_copy_boot_args=0xfffffff0079e6f70',
        f'--defsym=xnu_copy_resume={boot_copy_hook+4:#x}',
        f'--defsym=xnu_const_boot_args={const_boot_args:#x}',
        f'--defsym=xnu_boot_args_pointer={boot_args_pointer:#x}',
        f'--defsym=xnu_pe_state={pe_state:#x}',
        f'--defsym=xnu_dt_root={dt_root:#x}',
    ]
if check_timer:
    cc.append('-DSHENNONG_BOOT_TIMER')
    linked_symbols += [
        '--defsym=xnu_pe_timebase_hz=0xfffffff007acf5f8',
        '--defsym=xnu_arm64_eventi=0xfffffff007182428',
        '--defsym=xnu_configure_apple_timer=0xfffffff00741efe0',
        '--defsym=xnu_configure_wfe=0xfffffff00741e3f8',
        '--defsym=xnu_init_wfe=0xfffffff00741e3a0',
    ]
if stock_cpu_fdt is not None:
    cc.extend(['-DSHENNONG_CPU_TOPOLOGY', f'-DSHENNONG_ADT_CHILDREN={adt_children}',
               f'-DSHENNONG_BOOT_AFFINITY={boot_affinity}'])
    linked_symbols.extend(f'--defsym=xnu_{key}={address:#x}'
                          for key, (address, _) in topology_symbols.items())
if check_boot_cpu_data:
    cc.append('-DSHENNONG_BOOT_CPU_DATA')
    linked_symbols.extend([
        f'--defsym=xnu_after_timer={pe_return_hook + 12:#x}',
        f'--defsym=xnu_after_topology={topology_call + 4:#x}',
        f'--defsym=xnu_boot_cpu_data={boot_cpu_data:#x}',
        '--defsym=xnu_master_cpu=0xfffffff007168994',
        '--defsym=xnu_cpu_data_entries=0xfffffff007a8b068',
        f'--defsym=xnu_bootstrap_thread={bootstrap_thread:#x}',
    ])
if check_rtclock:
    cc.append('-DSHENNONG_EARLY_RTCLOCK')
    linked_symbols.extend([
        '--defsym=xnu_cpu_bootstrap=0xfffffff00740b6a0',
        f'--defsym=xnu_resume_rtclock={cpu_bootstrap_call + 4:#x}',
        '--defsym=xnu_rtclock_values=0xfffffff0079fd6b0',
        '--defsym=xnu_abs_to_ns=0xfffffff0074228fc',
        '--defsym=xnu_ns_to_abs=0xfffffff007422938',
    ])
if continue_after_rtclock:
    cc.append('-DSHENNONG_STARTUP_INIT')
    linked_symbols.extend([
        '--defsym=xnu_startup_message_page=0xfffffff00707d000',
        f'--defsym=xnu_startup_resume={rtclock_return_hook + 4:#x}',
    ])
if startup_fdt is not None:
    linked_symbols.extend(f'--defsym=xnu_{key}={address:#x}'
                          for key, (address, _) in startup_symbols.items())
    linked_symbols.append(f'--defsym=xnu_first_unrun={first_unrun:#x}')
if vm_fdt is not None:
    cc.append('-DSHENNONG_VM_BOOTSTRAP')
    linked_symbols.extend(f'--defsym=xnu_{key}={address:#x}'
                          for key, (address, _) in vm_symbols.items())
    linked_symbols.append(f'--defsym=xnu_vm_return={vm_call + 4:#x}')
if vm_mappings is not None:
    cc.append('-DSHENNONG_VM_MAPPINGS')
    if vm_ttbr is not None:
        cc.append('-DSHENNONG_VM_TTBR')
        if vm_active is not None:
            cc.append('-DSHENNONG_VM_ACTIVE')
            linked_symbols.extend([f'--defsym=xnu_active_first_page={writable_pages[0]:#x}',
                                   '--defsym=xnu_kva_active=0xfffffff007171040',
                                   '--defsym=xnu_physmap_base=0xfffffff007171028'])
        if vm_return is not None:
            cc.append('-DSHENNONG_VM_RETURN')
            linked_symbols.extend(f'--defsym=xnu_{key}={address:#x}'
                                  for key, (address, _) in vm_return_symbols.items())
            linked_symbols.append(f'--defsym=xnu_active_resume={ttbr_complete_hook + 4:#x}')
            if arm_init_console is not None:
                cc.append('-DSHENNONG_ARM_INIT_CONSOLE')
                linked_symbols.append(f'--defsym=xnu_console_startup_phase={startup_phase_address:#x}')
                if args.arm_init_kprintf is not None:
                    cc.append('-DSHENNONG_ARM_INIT_KPRINTF')
                    linked_symbols.extend([f'--defsym=xnu_pe_kputc={pe_kputc:#x}',
                                           f'--defsym=xnu_console_write_unbuffered={console_write_unbuffered:#x}'])
                if arm_init_video is not None:
                    cc.append('-DSHENNONG_ARM_INIT_VIDEO')
                    if args.arm_init_text is not None:
                        cc.append('-DSHENNONG_ARM_INIT_TEXT')
                    if arm_init_timebase is not None:
                        cc.append('-DSHENNONG_ARM_INIT_TIMEBASE')
                        linked_symbols.append(f'--defsym=xnu_idle_resume={console_hook + 4:#x}')
                    if machine_startup_fdt is not None:
                        cc.append('-DSHENNONG_MACHINE_STARTUP')
                    if args.vm_page_init is not None:
                        cc.append('-DSHENNONG_VM_PAGE_INIT')
                    if vm_page_alloc_fdt is not None:
                        cc.append('-DSHENNONG_VM_PAGE_ALLOC')
                    if vm_bucket_init_fdt is not None:
                        cc.append('-DSHENNONG_VM_BUCKET_INIT')
                    if pmap_array_fdt is not None:
                        cc.append('-DSHENNONG_PMAP_PAGE_ARRAY')
                        if pmap_first_page_fdt is not None:
                            cc.append('-DSHENNONG_PMAP_FIRST_PAGE')
                            linked_symbols.append(f'--defsym=xnu_pmap_array_resume={pmap_array_resume:#x}')
                            if pmap_first_free_fdt is not None:
                                cc.append('-DSHENNONG_PMAP_FIRST_FREE')
                                linked_symbols.append(f'--defsym=xnu_pmap_first_page_resume={pmap_first_page_halt + 4:#x}')
                                if args.pmap_batch is not None:
                                    cc.append('-DSHENNONG_PMAP_BATCH')
                                    linked_symbols.extend([
                                        f'--defsym=xnu_pmap_first_free_resume={pmap_first_free_halt + 4:#x}',
                                        f'--defsym=xnu_pmap_batch_next_resume={pmap_batch_next + 4:#x}',
                                        f'--defsym=xnu_pmap_batch_loop={pmap_batch_next - 16:#x}',
                                    ])
                                if pmap_return_fdt is not None:
                                    cc.append('-DSHENNONG_PMAP_RETURN')
                                    linked_symbols.extend([
                                        f'--defsym=xnu_pmap_first_free_resume={pmap_first_free_halt + 4:#x}',
                                        f'--defsym=xnu_pmap_return_tail_resume={pmap_return_tail + 4:#x}',
                                    ])
                                    if vm_page_return_fdt is not None:
                                        cc.append('-DSHENNONG_VM_PAGE_RETURN')
                                        linked_symbols.append(f'--defsym=xnu_pmap_return_call_resume={pmap_return_call + 4:#x}')
                                        if zone_bootstrap_fdt is not None:
                                            cc.append('-DSHENNONG_ZONE_BOOTSTRAP')
                                            linked_symbols.extend([
                                                '--defsym=xnu_zone_startup_message=0xfffffff007067000',
                                                f'--defsym=xnu_vm_page_return_resume={vm_page_return_call + 4:#x}',
                                            ])
                                            if vm_object_bootstrap_fdt is not None:
                                                cc.append('-DSHENNONG_VM_OBJECT_BOOTSTRAP')
                                                linked_symbols.extend([
                                                    '--defsym=xnu_vm_object_zone_name=0xfffffff00706e108',
                                                    f'--defsym=xnu_zone_return_resume={zone_return_call + 4:#x}',
                                                ])
                                                if vm_map_init_fdt is not None:
                                                    cc.append('-DSHENNONG_VM_MAP_INIT')
                                                    linked_symbols.extend([
                                                        f'--defsym=xnu_vm_object_return_resume={vm_object_return_call + 4:#x}',
                                                        '--defsym=xnu_vm_map_retire_boot_pages=0xfffffff0073bd45c',
                                                        '--defsym=xnu_vm_map_first_zone=0xfffffff007a42cc0',
                                                    ])
                                                    if kmem_init_fdt is not None:
                                                        cc.append('-DSHENNONG_KMEM_INIT')
                                                        linked_symbols.append(
                                                            f'--defsym=xnu_vm_map_return_resume={vm_map_return_call + 4:#x}')
                                                        if kmem_startup_fdt is not None:
                                                            cc.append('-DSHENNONG_KMEM_STARTUP')
                                                            linked_symbols.append(
                                                                f'--defsym=xnu_kmem_return_resume={kmem_return_call + 4:#x}')
                                                            if vm_fault_fdt is not None:
                                                                cc.append('-DSHENNONG_VM_FAULT_INIT')
                                                                linked_symbols.append(
                                                                    f'--defsym=xnu_kmem_startup_return_resume={kmem_startup_return_call + 4:#x}')
                                                                if vm_mem_fdt is not None:
                                                                    cc.append('-DSHENNONG_VM_MEM_RETURN')
                                                                    if zalloc_fdt is not None:
                                                                        cc.append('-DSHENNONG_VM_ZALLOC_TRACE')
                                                                        linked_symbols.extend([
                                                                            f'--defsym=xnu_first_zalloc={first_zalloc:#x}',
                                                                            f'--defsym=xnu_zalloc_callback_enter_resume={callback_enter + 4:#x}',
                                                                            f'--defsym=xnu_zalloc_callback_return_resume={callback_return + 4:#x}',
                                                                        ])
                                                                    linked_symbols.append(
                                                                        f'--defsym=xnu_vm_fault_resume={vm_fault_return_call + 4:#x}')
                                                                    linked_symbols.append(
                                                                        f'--defsym=xnu_vm_zalloc_resume={vm_zalloc_return_call + 4:#x}')
                    if vm_bucket_init_fdt is not None:
                        linked_symbols.append(f'--defsym=xnu_vm_bucket_resume={vm_page_alloc_hook + 4:#x}')
                    linked_symbols.extend(f'--defsym=xnu_{key}={address:#x}'
                                          for key, (address, _) in video_symbols.items())
        linked_symbols.extend(['--defsym=xnu_avail_end=0xfffffff007182000',
                               '--defsym=xnu_arm_vm_prot_init=0xfffffff00740f870',
                               f'--defsym=xnu_vm_prot_resume={vm_segments_hook + 4:#x}',
                               f'--defsym=xnu_native_set_ttbr1={ttbr1_setter:#x}',
                               f'--defsym=xnu_native_set_ttbr0={ttbr0_setter:#x}',
                               '--defsym=xnu_invalid_ttep=0xfffffff00716fba0',
                               f'--defsym=xnu_ttbr_switch_resume={ttbr_switch_hook + 0x18:#x}',
                               f'--defsym=xnu_ttbr_code_block={ttbr_code_block:#x}'])
    elif args.vm_protection is not None:
        cc.append('-DSHENNONG_VM_PROTECTION')
        linked_symbols.extend(['--defsym=xnu_avail_end=0xfffffff007182000',
                               '--defsym=xnu_arm_vm_prot_init=0xfffffff00740f870'])
    elif args.vm_segments is not None:
        cc.append('-DSHENNONG_VM_SEGMENTS')
    else:
        linked_symbols.append('--defsym=xnu_avail_end=0xfffffff007182000')
if args.processor_init is not None:
    cc.append('-DSHENNONG_PROCESSOR_INIT')
    linked_symbols.extend(f'--defsym=xnu_{key}={address:#x}'
                          for key, (address, _) in processor_symbols.items())
    linked_symbols.append(f'--defsym=xnu_processor_resume={timer_return_hook + 4:#x}')
if zalloc_fdt is not None:
    grid_tiles = 771 + len(kalloc_stages)
    if boot_oslog_fdt is not None:
        grid_tiles += 8
        cc.append("-DSHENNONG_BOOT_OSLOG")
        linked_symbols.extend([
            f"--defsym=xnu_vm_mem_resume={vm_mem_return_call + 4:#x}",
            f"--defsym=xnu_boot_machine_info_resume={boot_oslog_hooks[0][0] + 4:#x}",
            f"--defsym=xnu_boot_atm_resume={boot_oslog_hooks[1][0] + 4:#x}",
        ])
    if boot_mach_ipc:
        grid_tiles = (max(tile for _, _, _, _, tile in continuous_sites + postmodload_sites) + 1
                      if continuous else 786 + len(mach_ipc_entries))
        cc.extend(("-DSHENNONG_BOOT_MACH_IPC",
                   f"-DSHENNONG_MACH_IPC_CALLBACKS={len(mach_ipc_entries)}"))
        if continuous:
            cc.append("-DSHENNONG_BOOT_BSD_ENTRY")
            if args.trace_postmodload_iterations:
                grid_tiles += scan_individual_iterations * scan_iteration_stride
                cc.extend(("-DSHENNONG_POSTMODLOAD_ITERATIONS",
                           f"-DSHENNONG_SCAN_TILE_BASE={scan_iteration_first_tile}",
                           f"-DSHENNONG_SCAN_INDIVIDUAL={scan_individual_iterations}",
                           f"-DSHENNONG_SCAN_STRIDE_SHIFT={scan_iteration_stride.bit_length() - 1}"))
            if args.trace_postmodload_values or args.trace_boot_failure:
                cc.extend(("-DSHENNONG_POSTMODLOAD_VALUES",
                           f"-DSHENNONG_SCAN_VALUE_BASE={scan_value_first_tile}"))
            if args.trace_boot_failure:
                grid_tiles = max(grid_tiles, max(failure_tiles.values()) + 1)
                cc.append("-DSHENNONG_TRACE_BOOT_FAILURE")
                cc.extend(f"-DSHENNONG_{name.upper()}={tile}" for name, tile in failure_tiles.items())
                linked_symbols.extend(f"--defsym=xnu_{name}_resume={at + 4:#x}"
                                      for at, _, name in failure_sites)
            if args.trace_panic_frame:
                grid_tiles = 832 + 32 * len(panic_frame_rows)
                cc.extend(("-DSHENNONG_TRACE_PANIC_FRAME", "-DSHENNONG_PANIC_FRAME_FIRST=832",
                           f"-DSHENNONG_PANIC_FRAME_END={grid_tiles}"))
                linked_symbols.extend(("--defsym=xnu_panic_frame_retry=0xfffffff0079e0f1c",
                                       "--defsym=xnu_panic_frame_resume=0xfffffff0079e0f2c"))
            linked_symbols.append("--defsym=xnu_boot_mach_ipc_done_resume=0xfffffff0072c7db0")
            for at, _, target, name, _ in continuous_sites + postmodload_sites:
                if name not in stop_sites and target != "x8":
                    linked_symbols.append(f"--defsym=xnu_{name}_{'target' if target else 'resume'}="
                                          f"{target if target else at + 4:#x}")
            for sites, section in ((continuous_sites, ".shennong_zalloc_trace"),
                                   (postmodload_sites, ".shennong_postmodload_trace")):
                if not sites:
                    continue
                hooks = [
                    f"continuous_hook {name}, {tile}, {original if target is None else 0:#x}, "
                    f"{int(name in stop_sites)}, {int(target == 'x8')}"
                    for _, original, target, name, tile in sites
                ]
                marker = "// SHENNONG_CONTINUOUS_SITES"
                asm.write_text(asm.read_text().replace(
                    marker, "\n".join([f'.pushsection {section}, "ax"', *hooks, ".popsection", marker])))
        linked_symbols.extend([
            f"--defsym=xnu_boot_oslog_resume={boot_oslog_hooks[2][0] + 4:#x}",
            f"--defsym=xnu_first_mach_ipc={first_mach_ipc:#x}",
        ])
        earlier_hooks = () if continuous else boot_mach_ipc_hooks[:-1]
        for at, _, _, name, _ in earlier_hooks:
            linked_symbols.append(f"--defsym=xnu_{name}_resume={at + 4:#x}")
        asm.write_text(asm.read_text().replace("// SHENNONG_BOOT_MACH_IPC_RETURNS", "\n".join(
            f"boot_observe_return {name}, {tile}, {original:#x}"
            for _, _, original, name, tile in earlier_hooks)))
    cc.append(f"-DZALLOC_GRID_TILES={grid_tiles}")
    if kalloc_stages:
        stage_lines = []
        for tile, (_, _, name, _, _, parents) in enumerate(kalloc_stages, 771):
            if parents:
                stage_lines.append(f"    zalloc_scoped_stage {name}, {tile}, " + ", ".join(parents))
            else:
                stack_pair = ", 1" if name == "kalloc_zone_distribute" else ""
                stage_lines.append(f"    zalloc_stage {name}, {tile}, {name}{stack_pair}")
        asm.write_text(asm.read_text().replace("    // SHENNONG_KALLOC_STAGES", "\n".join(stage_lines)))
subprocess.run([*cc, '-c', asm, '-o', out/'entry.o'], check=True)
entry_elf = out / 'entry.elf'
section_layout = []
main_section = []
if args.arm_init_text is not None:
    section_layout = [f'--section-start=.shennong_text={console_text_start:#x}']
    main_section = ['--only-section=.text']
elif arm_init_timebase is not None:
    section_layout = [f'--section-start=.shennong_platform={platform_tail:#x}']
    if args.vm_page_init is not None:
        section_layout.append(f'--section-start=.shennong_vm_page_init={vm_page_init_hook:#x}')
    if vm_page_alloc_fdt is not None:
        section_layout.append(f'--section-start=.shennong_vm_page_alloc={vm_page_alloc_patch_start:#x}')
    if vm_mem_fdt is not None:
        section_layout.append(f'--section-start=.shennong_vm_trace={vm_trace_start:#x}')
    if zalloc_fdt is not None:
        section_layout.append(f'--section-start=.shennong_zalloc_trace={zalloc_trace_start:#x}')
    if trace_postmodload:
        section_layout.append(f'--section-start=.shennong_postmodload_trace={postmodload_trace_start:#x}')
    main_section = ['--only-section=.text']
subprocess.run(['ld.lld', f'-Ttext={aligned_start:#x}', *linked_symbols, *section_layout,
                '-e', '_start', out/'entry.o', '-o', entry_elf], check=True)
subprocess.run(['llvm-objcopy', '-O', 'binary', *main_section, entry_elf, out/'entry.bin'],
               check=True)
patch=(out/'entry.bin').read_bytes()
assert 4<len(patch)<=vector-aligned_start
symbols = subprocess.check_output(['llvm-nm',out/'entry.elf'],text=True)
witness=next(int(line.split()[0],16) for line in symbols.splitlines() if line.endswith(' T first_cpu_witness'))
assert any(line == f'{aligned_start:016x} T _start' for line in symbols.splitlines())
assert aligned_start < witness < aligned_start+len(patch)
modified=bytearray(binary)
modified[mapped(entry):mapped(entry)+4] = branch(entry, aligned_start)
modified[mapped(aligned_start):mapped(aligned_start)+len(patch)] = patch
modified[mapped(witness_hook):mapped(witness_hook)+4]=branch(witness_hook,witness)
if check_stack:
    stack_witness = next(int(line.split()[0], 16) for line in symbols.splitlines()
                         if line.endswith(' T bootstrap_stack_witness'))
    assert aligned_start < stack_witness < aligned_start + len(patch)
    stack_offset = mapped(stack_hook)
    modified[stack_offset:stack_offset + 4] = branch(stack_hook, stack_witness)
if check_tables:
    tables_witness = next(int(line.split()[0],16) for line in symbols.splitlines()
                          if line.endswith(' T bootstrap_tables_witness'))
    assert aligned_start < tables_witness < aligned_start + len(patch)
    tables_offset = mapped(tables_hook)
    modified[tables_offset:tables_offset + 4] = branch(tables_hook, tables_witness)
if check_mmu:
    assert entry >> 21 == (aligned_start + len(patch) - 1) >> 21
    mmu_hooks = {}
    post = (arm_init_post_hook, 'arm_init_witness') if check_arm_init else (mmu_post_hook, 'mmu_post_witness')
    hooks = [(mmu_pre_hook, 'mmu_pre_witness'), post]
    if check_platform_expert:
        hooks += [(boot_copy_hook, 'boot_copy_witness'), (pe_return_hook, 'pe_return_witness')]
    if check_boot_cpu_data:
        hooks += [(topology_call, 'topology_call_witness'),
                  (cpu_bootstrap_call, 'boot_cpu_data_witness')]
    if check_rtclock:
        hooks.append((rtclock_return_hook, 'rtclock_return_witness'))
    if startup_fdt is not None:
        hooks.append((timer_return_hook, 'timer_return_witness'))
    if args.processor_init is not None:
        hooks.append((processor_return_hook, 'processor_return_witness'))
    if vm_fdt is not None:
        hooks.append((vm_call, 'vm_call_witness'))
        if arm_init_console is not None:
            hooks.append((console_hook, 'arm_init_console_witness'))
        if vm_ttbr is not None:
            hooks.extend([(vm_segments_hook, 'vm_ttbr_allocation_witness'),
                          (ttbr_switch_hook, 'vm_ttbr_switch_witness'),
                          (ttbr_complete_hook, 'vm_ttbr_complete_witness')])
        elif args.vm_protection is not None:
            hooks.append((vm_segments_hook, 'vm_protection_witness'))
        elif args.vm_segments is not None:
            hooks.append((vm_segments_hook, 'vm_segments_witness'))
        elif args.vm_mappings is not None:
            hooks.append((vm_mappings_hook, 'vm_mappings_witness'))
        else:
            hooks.append((vm_tables_hook, 'vm_tables_witness'))
    for at, label in hooks:
        target = next(int(line.split()[0], 16) for line in symbols.splitlines()
                      if line.endswith(f' T {label}'))
        assert aligned_start <= target < aligned_start + len(patch)
        offset = mapped(at)
        modified[offset:offset + 4] = branch(at, target)
        mmu_hooks[at] = target
if arm_init_video is not None:
    panic_log = 0xfffffff0079a6010
    offset = mapped(panic_log)
    modified[offset:offset + 4] = struct.pack("<I", 0x52800034)  # mov w20, #1
    modified[offset + 4:offset + 8] = branch(panic_log + 4, 0xfffffff0079a6094)
    if vm_mem_fdt is not None:
        trace_bin = out / 'vm-trace.bin'
        subprocess.run(['llvm-objcopy', '-O', 'binary', '--only-section=.shennong_vm_trace',
                        entry_elf, trace_bin], check=True)
        trace = trace_bin.read_bytes()
        trace_offset = mapped(vm_trace_start)
        assert 0 < len(trace) <= vm_trace_end - vm_trace_start
        assert mapped(vm_trace_start + len(trace) - 1) == trace_offset + len(trace) - 1
        assert f"{vm_trace_start:016x} t vm_trace_draw\n" in symbols
        modified[trace_offset:trace_offset + len(trace)] = trace

if zalloc_fdt is not None:
    zalloc_trace_bin = out / 'zalloc-trace.bin'
    subprocess.run(['llvm-objcopy', '-O', 'binary', '--only-section=.shennong_zalloc_trace',
                    entry_elf, zalloc_trace_bin], check=True)
    zalloc_trace = zalloc_trace_bin.read_bytes()
    assert 0 < len(zalloc_trace) <= zalloc_trace_end - zalloc_trace_start
    zalloc_trace_offset = mapped(zalloc_trace_start)
    modified[zalloc_trace_offset:zalloc_trace_offset + len(zalloc_trace)] = zalloc_trace
    zalloc_hooks = [(callback_enter, "zalloc_callback_enter", False),
                    (callback_return, "zalloc_callback_return", False)]
    zalloc_hooks.extend((at, f"{name}_witness", True) for at, _, name in zalloc_stage_calls)
    if boot_oslog_fdt is not None:
        zalloc_hooks.extend((at, name, False) for at, _, name in boot_oslog_hooks)
    if boot_mach_ipc:
        selected = boot_mach_ipc_hooks[-1:] if continuous else boot_mach_ipc_hooks
        zalloc_hooks.extend((at, name, False) for at, _, _, name, _ in selected)
    if continuous:
        zalloc_hooks.extend((at, name, target is not None) for at, _, target, name, _ in continuous_sites)
        struct.pack_into("<I", modified, mapped(early_clock_call), 0xd503201f)
    zalloc_hooks.extend((at, f"{name}_witness", link) for at, _, name, _, link, _ in kalloc_stages)
    hook_regions = [(zalloc_hooks, zalloc_trace_start, len(zalloc_trace))]
    if trace_postmodload:
        trace_bin = out / 'postmodload-trace.bin'
        subprocess.run(['llvm-objcopy', '-O', 'binary', '--only-section=.shennong_postmodload_trace',
                        entry_elf, trace_bin], check=True)
        postmodload_trace = trace_bin.read_bytes()
        assert 0 < len(postmodload_trace) <= postmodload_trace_end - postmodload_trace_start
        postmodload_offset = mapped(postmodload_trace_start)
        assert mapped(postmodload_trace_start + len(postmodload_trace) - 1) == (
            postmodload_offset + len(postmodload_trace) - 1)
        modified[postmodload_offset:postmodload_offset + len(postmodload_trace)] = postmodload_trace
        hooks = [(at, name, target is not None) for at, _, target, name, _ in postmodload_sites]
        if args.trace_boot_failure:
            hooks.extend((at, name, False) for at, _, name in failure_sites)
        if args.trace_panic_frame:
            at, _, name = panic_frame_site
            hooks.append((at, name, False))
        hook_regions.append((hooks, postmodload_trace_start, len(postmodload_trace)))
    for hooks, start, size in hook_regions:
        for at, name, link in hooks:
            target = next(int(line.split()[0], 16) for line in symbols.splitlines()
                          if line.endswith(f' t {name}'))
            assert start <= target < start + size
            offset = mapped(at)
            modified[offset:offset + 4] = branch(at, target, link=link)
            mmu_hooks[at] = target

if args.arm_init_text is not None:
    console_text_bin = out / 'console-text.bin'
    subprocess.run(['llvm-objcopy', '-O', 'binary', '--only-section=.shennong_text',
                    entry_elf, console_text_bin], check=True)
    console_text_patch = console_text_bin.read_bytes()
    console_text_offset = mapped(console_text_start)
    assert 0 < len(console_text_patch) <= console_text_end - console_text_start
    assert mapped(console_text_start + len(console_text_patch) - 1) == (
        console_text_offset + len(console_text_patch) - 1)
    assert f"{console_text_start:016x} t arm_init_text_witness\n" in symbols
    modified[console_text_offset:console_text_offset + len(console_text_patch)] = console_text_patch

if arm_init_timebase is not None:
    platform_bin = out / 'platform-tail.bin'
    subprocess.run(['llvm-objcopy', '-O', 'binary', '--only-section=.shennong_platform',
                    entry_elf, platform_bin], check=True)
    platform_patch = platform_bin.read_bytes()
    platform_offset = mapped(platform_tail)
    assert 0 < len(platform_patch) <= platform_end - platform_tail
    assert mapped(platform_tail + len(platform_patch) - 1) == (
        platform_offset + len(platform_patch) - 1)
    platform_symbols = dict((label, int(address, 16)) for address, _, label in
                            (line.split() for line in symbols.splitlines())
                            if label in {"platform_guard", "platform_witness", "platform_failed"})
    assert platform_symbols["platform_guard"] == platform_tail
    target = platform_symbols["platform_witness"]
    failed = platform_symbols["platform_failed"]
    assert platform_tail < target < failed < platform_tail + len(platform_patch)
    modified[platform_offset:platform_offset + len(platform_patch)] = platform_patch
    halt_offset = mapped(platform_halt)
    modified[halt_offset:halt_offset + 4] = branch(platform_halt, target)
    mmu_hooks[platform_halt] = target

    # Keep the native cpu_config_correct test, with a bounded failure
    # target. Its original panic block overlaps the diagnostic tail.
    config_offset = mapped(platform_config_branch)
    distance = failed - platform_config_branch
    assert distance % 4 == 0 and -(1 << 15) <= distance < (1 << 15)
    instruction = le_u32(binary, config_offset)
    assert instruction == 0x36000a48  # tbz w8, #0, original panic
    instruction = (instruction & ~(0x3fff << 5)) | (((distance // 4) & 0x3fff) << 5)
    struct.pack_into("<I", modified, config_offset, instruction)
    mmu_hooks[platform_config_branch] = failed

    if machine_startup_fdt is not None:
        machine_witness = next(int(line.split()[0], 16) for line in symbols.splitlines()
                               if line.endswith(' t machine_conf_witness'))
        assert target < machine_witness < failed
        offset = mapped(machine_bootstrap_branch)
        modified[offset:offset + 4] = branch(machine_bootstrap_branch, machine_witness)
        mmu_hooks[machine_bootstrap_branch] = machine_witness

if args.vm_page_init is not None:
    vm_page_init_bin = out / 'vm-page-init.bin'
    subprocess.run(['llvm-objcopy', '-O', 'binary', '--only-section=.shennong_vm_page_init',
                    entry_elf, vm_page_init_bin], check=True)
    vm_page_init_patch = vm_page_init_bin.read_bytes()
    vm_page_init_offset = mapped(vm_page_init_hook)
    # Keep the witness within the unreachable pre-allocation portion
    # of vm_page_bootstrap and assert the contiguous Mach-O mapping.
    assert 0 < len(vm_page_init_patch) <= 0xfffffff0079df8d0 - vm_page_init_hook
    assert mapped(vm_page_init_hook + len(vm_page_init_patch) - 1) == (
        vm_page_init_offset + len(vm_page_init_patch) - 1)
    assert f"{vm_page_init_hook:016x} t vm_page_init_witness\n" in symbols
    modified[vm_page_init_offset:vm_page_init_offset + len(vm_page_init_patch)] = vm_page_init_patch

if vm_page_alloc_fdt is not None:
    vm_page_alloc_bin = out / 'vm-page-alloc.bin'
    subprocess.run(['llvm-objcopy', '-O', 'binary', '--only-section=.shennong_vm_page_alloc',
                    entry_elf, vm_page_alloc_bin], check=True)
    vm_page_alloc_patch = vm_page_alloc_bin.read_bytes()
    vm_page_alloc_offset = mapped(vm_page_alloc_patch_start)
    assert 0 < len(vm_page_alloc_patch) <= vm_page_alloc_patch_end - vm_page_alloc_patch_start
    vm_page_alloc_last = vm_page_alloc_patch_start + len(vm_page_alloc_patch) - 1
    assert mapped(vm_page_alloc_last) == vm_page_alloc_offset + len(vm_page_alloc_patch) - 1
    assert f"{vm_page_alloc_patch_start:016x} t vm_page_alloc_witness\n" in symbols
    vm_page_alloc_guard = next(int(line.split()[0], 16) for line in symbols.splitlines()
                               if line.endswith(' t vm_page_alloc_guard'))
    assert vm_page_alloc_patch_start < vm_page_alloc_guard <= vm_page_alloc_last
    for at in vm_page_alloc_calls:
        offset = mapped(at)
        modified[offset:offset + 4] = branch(at, vm_page_alloc_guard, link=True)
        mmu_hooks[at] = vm_page_alloc_guard
    if vm_bucket_init_fdt is not None:
        vm_bucket_witness = next(int(line.split()[0], 16) for line in symbols.splitlines()
                                 if line.endswith(' t vm_bucket_witness'))
        assert vm_page_alloc_patch_start < vm_bucket_witness < vm_page_alloc_guard
        vm_bucket_hooks = ((vm_page_alloc_hook, vm_page_alloc_patch_start), (vm_bucket_halt, vm_bucket_witness))
        for at, destination in vm_bucket_hooks:
            offset = mapped(at)
            is_pmap_call = pmap_array_fdt is not None and at == vm_bucket_halt
            modified[offset:offset + 4] = branch(at, destination, link=is_pmap_call)
            mmu_hooks[at] = destination
    if pmap_array_fdt is not None:
        hooks = [(pmap_array_call, "vm_page_array_alloc_guard", True),
                 (pmap_array_halt, "vm_page_array_witness", False)]
        if pmap_first_page_fdt is not None:
            hooks.append((pmap_first_page_halt, "vm_first_page_witness", False))
            if pmap_first_free_fdt is not None:
                hooks.append((pmap_first_free_halt, "vm_first_free_witness", False))
                if args.pmap_batch is not None:
                    hooks.extend([
                        (pmap_batch_next, "vm_pmap_batch_next", False),
                        (pmap_batch_release, "vm_pmap_batch_release", False),
                        (pmap_batch_exit, "vm_page_array_fail", False),
                    ])
                if pmap_return_fdt is not None:
                    hooks.extend([
                        (pmap_return_tail, "vm_pmap_return_tail", False),
                        (pmap_return_call, "vm_pmap_return_witness", False),
                    ])
                    if vm_page_return_fdt is not None:
                        hooks.append((vm_page_return_call, "vm_page_return_witness", False))
                        if zone_bootstrap_fdt is not None:
                            hooks.append((zone_return_call, "vm_zone_return_witness", False))
                            if vm_object_bootstrap_fdt is not None:
                                hooks.append((vm_object_return_call, "vm_object_return_witness", False))
                                if vm_map_init_fdt is not None:
                                    hooks.append((vm_map_return_call, "vm_map_return_witness", False))
                                    if kmem_init_fdt is not None:
                                        hooks.append((kmem_return_call, "kmem_return_witness", False))
                                        if kmem_startup_fdt is not None:
                                            hooks.append((kmem_startup_return_call, "kmem_startup_return_witness", False))
                                            if vm_fault_fdt is not None:
                                                hooks.append((vm_fault_return_call, "vm_fault_return_witness", False))
                                                if vm_mem_fdt is not None:
                                                    hooks.extend([
                                                        (vm_zalloc_return_call, "vm_zalloc_return_witness", False),
                                                        (vm_mem_return_call, "vm_mem_return_witness", False),
                                                    ])
        for at, name, link in hooks:
            target = next(int(line.split()[0], 16) for line in symbols.splitlines()
                          if line.endswith(f' t {name}'))
            if vm_mem_fdt is not None and at == vm_zalloc_return_call:
                assert vm_trace_start <= target < vm_trace_start + len(trace)
            else:
                assert vm_page_alloc_patch_start <= target <= vm_page_alloc_last
            offset = mapped(at)
            modified[offset:offset + 4] = branch(at, target, link=link)
            mmu_hooks[at] = target
    modified[vm_page_alloc_offset:vm_page_alloc_offset + len(vm_page_alloc_patch)] = vm_page_alloc_patch

output=out / 'kernel.macho'

output.write_bytes(modified)
assert len(modified)==len(binary)
diff=[(mapped(entry),4),(mapped(aligned_start),len(patch)),(mapped(witness_hook),4)]
summary={'sha256':hashlib.sha256(modified).hexdigest(),'original_sha256':hashlib.sha256(binary).hexdigest(),
         'entry':hex(entry),'first_cpu':hex(first),'witness_hook':hex(witness_hook),'witness_target':hex(witness),
         'modified_file_ranges': diff,
         'halt': ('after original VBAR and boot_args loads, before TPIDRRO_EL0 and bootstrap stack setup'
                  if args.boot_args else 'before original LDR of boot parameters and before installing the XNU exception vectors')}
if check_stack:
    diff.append((stack_offset, 4))
    summary.update(stack_hook=hex(stack_hook), stack_witness=hex(stack_witness),
                   halt='after both original SP writes and register checks, before page table clearing')
if check_tables:
    diff.append((tables_offset, 4))
    summary.update(tables_hook=hex(tables_hook), tables_witness=hex(tables_witness),
                   halt='after original bootstrap table writes and descriptor checks, before programming the MMU')
if check_mmu:
    diff.extend((mapped(at), 4) for at in mmu_hooks)
    if arm_init_video is not None:
        diff.append((mapped(panic_log), 8))
    if zalloc_fdt is not None:
        diff.append((zalloc_trace_offset, len(zalloc_trace)))
        summary["zalloc_grid"] = {
            "address": hex(zalloc_trace_start), "size": len(zalloc_trace),
            "first_cursor": hex(first_zalloc), "callbacks": len(zalloc_entries),
            "origin": [80, 672], "pitch": [40, 12], "tile_size": [32, 8],
            "last_row": [name for _, _, name in zalloc_stage_calls]
                        + [name for _, _, name, _, _, _ in kalloc_stages],
        }
        if boot_oslog_fdt is not None:
            summary["zalloc_grid"]["last_row"].extend([
                "machine_info_stores", "atm_init_return", "oslog_dispatch_return_phase_12",
                "ktrace_callback", "percpu_callback", "event_callback",
                "codesigning_callback", "oslog_callback",
            ])
        if continuous:
            diff.append((mapped(early_clock_call), 4))
            summary["continuous_boot_grid"] = {
                "columns": 32, "mach_ipc_return_phase_13": 785,
                "tiles_zero_based": {
                    name: tile for _, _, _, name, tile in continuous_sites + postmodload_sites
                },
                "adt_pages": (adt_size + 4095) // 4096,
                "legacy_clock_call_skipped": hex(early_clock_call),
            }
            if args.trace_postmodload_iterations:
                grid = summary["continuous_boot_grid"]
                tiles = grid["tiles_zero_based"]
                grid["class_scan_iterations"] = {
                    "tiles_at_index_zero": {
                        name: tiles.pop(name) for _, _, _, name, tile in postmodload_sites
                        if tile >= scan_iteration_first_tile
                    },
                    "tile_stride": scan_iteration_stride,
                    "individual_indices": scan_individual_iterations,
                    "later_indices_share_last_group": True,
                }
            if args.trace_postmodload_values:
                grid = summary["continuous_boot_grid"]
                tiles = grid["tiles_zero_based"]
                grid["class_scan_values"] = {
                    "tiles_zero_based": {
                        name: tiles.pop(name) for _, _, _, name, tile in postmodload_sites
                        if tile >= scan_value_first_tile
                    },
                    "encoding": "32 bit MSB first, high 16 above low 16, green 0 and yellow 1",
                    "scan_count": "initial native count, displayed only if nonzero",
                    "scan_latest_entry": "last displayed index before the class pointer load",
                    "scan_latest_advance": "last displayed index before increment",
                }
            if args.trace_boot_failure:
                summary["continuous_boot_grid"]["boot_failure"] = {
                    "tiles_zero_based": failure_tiles,
                    "encoding": "32 bit MSB first, high 16 above low 16, cyan 0 and yellow 1",
                    "scope": "native synchronous exception and panic entries; native handlers resume",
                }
            if args.trace_panic_frame:
                summary["continuous_boot_grid"]["panic_frame"] = {
                    "first_row_one_based": 27,
                    "rows": panic_frame_rows,
                    "encoding": "32 full-size tiles per row, MSB first, cyan 0 and yellow 1",
                    "scope": "first native recorded fatal ARM64 exception, native panic resumes",
                }
            if trace_postmodload:
                diff.append((postmodload_offset, len(postmodload_trace)))
        elif boot_mach_ipc:
            summary["mach_ipc_grid"] = {
                "startup_phase": 13,
                "columns": 32,
                "return_tiles_zero_based": {name: tile for _, _, _, name, tile in boot_mach_ipc_hooks},
                "callback_first_tile_zero_based": 786,
                "callback_count": len(mach_ipc_entries),
                "sorted_cursor": hex(first_mach_ipc),
            }
    if args.arm_init_text is not None:
        diff.append((console_text_offset, len(console_text_patch)))
        summary["console_text_witness"] = hex(console_text_start)
    if arm_init_timebase is not None:
        diff.append((platform_offset, len(platform_patch)))
        summary["platform_witness"] = hex(target)
    if args.vm_page_init is not None:
        diff.append((vm_page_init_offset, len(vm_page_init_patch)))
        summary["vm_page_init_witness"] = hex(vm_page_init_hook)
    if vm_page_alloc_fdt is not None:
        diff.append((vm_page_alloc_offset, len(vm_page_alloc_patch)))
        summary["vm_page_alloc_witness"] = hex(vm_page_alloc_hook)
    if vm_bucket_init_fdt is not None:
        summary["vm_bucket_witness"] = hex(vm_bucket_halt)
    if pmap_array_fdt is not None:
        summary["pmap_page_array_witness"] = hex(pmap_array_halt)
    if pmap_first_page_fdt is not None:
        summary["pmap_first_page_witness"] = hex(pmap_first_page_halt)
        if pmap_first_free_fdt is not None:
            summary["pmap_first_free_witness"] = hex(pmap_first_free_halt)
            if args.pmap_batch is not None:
                summary["pmap_batch_release_witness"] = hex(pmap_batch_release)
            if pmap_return_fdt is not None:
                summary["pmap_return_witness"] = hex(pmap_return_call)
                if vm_page_return_fdt is not None:
                    summary["vm_page_return_witness"] = hex(vm_page_return_call)
                    if zone_bootstrap_fdt is not None:
                        summary["zone_return_witness"] = hex(zone_return_call)
                        if vm_object_bootstrap_fdt is not None:
                            summary["vm_object_return_witness"] = hex(vm_object_return_call)
                            if vm_map_init_fdt is not None:
                                summary["vm_map_return_witness"] = hex(vm_map_return_call)
                                if kmem_init_fdt is not None:
                                    summary["kmem_return_witness"] = hex(kmem_return_call)
                                    if kmem_startup_fdt is not None:
                                        summary["kmem_startup_return_witness"] = hex(kmem_startup_return_call)
                                        if vm_fault_fdt is not None:
                                            summary["vm_fault_return_witness"] = hex(vm_fault_return_call)
                                            if vm_mem_fdt is not None:
                                                summary["vm_mem_return_witness"] = hex(vm_mem_return_call)
                                                summary["vm_zalloc_return_witness"] = hex(vm_zalloc_return_call)
                                                summary["vm_trace_draw"] = {
                                                    "address": hex(vm_trace_start),
                                                    "size": len(trace),
                                                }
    summary.update(mmu_hooks={hex(at): hex(target) for at, target in mmu_hooks.items()},
                   halt=('after the native arm_init prologue and virtual boot_args access, before arm_set_kernel_tbi'
                         if args.arm_init else
                         'after native BSD initialization reaches root lookup, before root I/O'
                         if args.run_bsd else
                         'at the native bsd_init entry, before executing the BSD body'
                         if continuous else
                         'after native Mach IPC dispatch, before PMAP_ACTIVATE_KERNEL'
                         if boot_mach_ipc else
                         'after native kernel_bootstrap OSLOG dispatch, before later startup work'
                         if boot_oslog_fdt is not None else
                         'after native ZALLOC and vm_mem_bootstrap return to kernel_bootstrap'
                         if vm_mem_fdt is not None else
                         'after native vm_fault_init returns, before STARTUP_SUB_ZALLOC'
                         if vm_fault_fdt is not None else
                         'after native STARTUP_SUB_KMEM finishes, before vm_fault_init'
                         if kmem_startup_fdt is not None else
                         'after native kmem_init returns, before STARTUP_SUB_KMEM'
                         if kmem_init_fdt is not None else
                         'after native vm_map_init returns, before kmem_init'
                         if vm_map_init_fdt is not None else
                         'after native vm_object_bootstrap returns, before vm_retire_boot_pages'
                         if vm_object_bootstrap_fdt is not None else
                         'after native zone_bootstrap returns, before vm_object_bootstrap'
                         if zone_bootstrap_fdt is not None else
                         'after native vm_page_bootstrap returns, before zone_bootstrap'
                         if vm_page_return_fdt is not None else
                         'after native pmap_startup returns, before vm_page_bootstrap consumes its virtual range'
                         if pmap_return_fdt is not None else
                         'after 256 native startup releases and free-queue readbacks, before the 257th pmap_next_page'
                         if args.pmap_batch is not None else
                         'after native vm_page_init and first vm_page_release_startup, before the second pmap_next_page'
                         if pmap_first_free_fdt is not None else
                         'after the first pmap_next_page and native Low Globals publication, before vm_page_init'
                         if pmap_first_page_fdt is not None else
                         'after native pmap_startup publishes the resident array, before the first pmap_next_page'
                         if pmap_array_fdt is not None else
                         'after native bucket, spinlock and tag initialization, before pmap_startup'
                         if args.vm_bucket_init is not None else
                         'after PMAP_STEAL and native mappings for the VM bucket and lock storage'
                         if args.vm_page_alloc is not None else
                         'after native VM queues and allocation tags, before STARTUP_SUB_PMAP_STEAL'
                         if args.vm_page_init is not None else
                         'after native machine_conf returns and machine_info is checked, before kernel_bootstrap'
                         if args.machine_startup is not None else
                         'after native boot CPU idle, late platform setup and masked architectural timer controls'
                         if arm_init_timebase is not None else
                         'after native console writes XNU CONSOLE OK and the first glyph is read back'
                         if args.arm_init_text is not None else
                         'after native video console and PE_init_printf, before CPU idle setup'
                         if arm_init_video is not None else
                         'after native kprintf and serial selection, before PE_create_console'
                         if args.arm_init_kprintf is not None else
                         'after original arm_init reaches STARTUP_SUB_KPRINTF with no serial device'
                         if args.arm_init_console is not None else
                         'after native arm_vm_init returns with pmap and both L3 batches initialized'
                         if vm_return is not None else
                         'after kva_active and translation readback of both physical-aperture table pointers'
                         if vm_active is not None else
                         'after native TTBR0/1 switch, execution and translation readback'
                         if args.vm_ttbr is not None else
                         'after native segment protection readback, before TTBR changes'
                         if args.vm_protection is not None else
                         'after native Mach-O segment reads, before arm_vm_prot_init'
                         if args.vm_segments is not None else
                         'after the native VM memory-limit and initial L1 expansion checks'
                         if args.vm_mappings is not None else
                         'after native VM bootstrap zeroes its first two table pages'
                         if vm_fdt is not None else
                         'after native boot CPU and processor-set initialization'
                         if args.processor_init is not None else
                         'after native startup locks and timer call queue, before cpu_init'
                         if args.startup_init is not None else
                         'after native rtclock and one-second conversion roundtrip'
                         if args.early_rtclock is not None else
                         'after native current-thread setup, before cpu_bootstrap'
                         if args.boot_cpu_data is not None else
                         'after native single-core topology and boot CPU readback'
                         if args.cpu_topology is not None else
                         'after native WFE timer register verification, before topology parsing'
                         if args.boot_timer else
                         'after native PE_init_platform(FALSE, args) and SecureDT state readbacks'
                         if args.platform_expert else
                         'after native MMU enable and a high-alias execution check, with translation off'))
if adt is not None:
    summary.update(adt_sha256=hashlib.sha256(adt).hexdigest(),
                   adt_size=adt_size, boot_affinity=hex(boot_affinity))
(out/'entry.json').write_text(json.dumps(summary,indent=2)+'\n')
with (out/'entry.dis').open('w') as log:
    if check_mmu:
        last_hook = mmu_post_hook
    elif check_tables:
        last_hook = tables_hook
    elif check_stack:
        last_hook = stack_hook
    else:
        last_hook = witness_hook
    subprocess.run(['llvm-objdump', '-d', f'--start-address={entry:#x}',
                    f'--stop-address={last_hook + 4:#x}', output], stdout=log, check=True)
if check_arm_init:
    with (out/'arm-init.dis').open('w') as log:
        last = pe_return_hook if check_platform_expert else arm_init_post_hook
        ranges = [(mmu_post_hook, 0xfffffff00741a3a0), (arm_init, last + 4)]
        if arm_init_timebase is not None:
            ranges.append((console_hook, platform_tail + len(platform_patch)))
        if machine_startup_fdt is not None:
            ranges.append((machine_startup, machine_bootstrap_branch + 4))
        if args.vm_page_init is not None:
            ranges.append((vm_page_init_hook - 32, vm_page_init_hook + len(vm_page_init_patch)))
        if args.vm_page_alloc is not None:
            ranges.append((vm_page_init_hook - 32, vm_page_alloc_hook + len(vm_page_alloc_patch)))
        if vm_bucket_init_fdt is not None:
            ranges.append((vm_page_init_hook - 32, vm_bucket_halt + 4))
            if vm_mem_fdt is not None:
                subprocess.run(['llvm-objdump', '-d', '--section=.shennong_vm_trace', entry_elf],
                               stdout=log, check=True)
            if zalloc_fdt is not None:
                subprocess.run(['llvm-objdump', '-d', '--section=.shennong_zalloc_trace', entry_elf],
                               stdout=log, check=True)
                ranges.append((callback_enter, callback_return + 8))
                ranges.extend((at, at + 4) for at, _, _ in zalloc_stage_calls)
                ranges.extend((at, at + 4) for at, _, _, _, _, _ in kalloc_stages)
            subprocess.run(['llvm-objdump', '-d', '--section=.shennong_vm_page_alloc', entry_elf],
                           stdout=log, check=True)
        if pmap_array_fdt is not None:
            end = pmap_first_page_halt if pmap_first_page_fdt is not None else pmap_array_halt
            if pmap_first_free_fdt is not None:
                end = pmap_batch_exit if args.pmap_batch is not None else pmap_first_free_halt
                ranges.append((0xfffffff0073af298, 0xfffffff0073af61c))
                if pmap_return_fdt is not None:
                    end = 0xfffffff0073aed60  # Native epilogue RET.
                    if vm_page_return_fdt is None:
                        ranges.append((pmap_return_call, pmap_return_call + 4))
                    else:
                        ranges.append((pmap_return_call, 0xfffffff0079dfbe0))
                        stop = zone_return_call if zone_bootstrap_fdt is not None else vm_page_return_call
                        if vm_object_bootstrap_fdt is not None:
                            stop = vm_object_return_call
                        if vm_map_init_fdt is not None:
                            stop = vm_map_return_call
                        if kmem_init_fdt is not None:
                            stop = kmem_return_call
                        if kmem_startup_fdt is not None:
                            stop = kmem_startup_return_call
                        if vm_fault_fdt is not None:
                            stop = vm_fault_return_call
                        if vm_mem_fdt is not None:
                            stop = 0xfffffff0079dcd90
                            ranges.append((vm_mem_return_call, vm_mem_return_call + 4))
                        ranges.append((vm_page_return_call - 4, stop + 4))
            ranges.append((0xfffffff0073ae62c, end + 4))
        for start, end in ranges:
            subprocess.run(['llvm-objdump', '-d', f'--start-address={start:#x}',
                            f'--stop-address={end:#x}', output], stdout=log, check=True)
print(json.dumps(summary,indent=2))
