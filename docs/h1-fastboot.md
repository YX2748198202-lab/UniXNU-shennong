# H1 真机临时启动

2026-11-29。设备 Xiaomi 14 Pro `23116PN5BC / shennong`，测试前为原厂 Android 16 `OS3.0.310.0.WNBCNXM`、活动槽 B。测试基线为 `984a034d788f7e2da9bcf590b26cc76bced501e4` 加本提交的 H1 源码。**本次最小探针验收通过，覆盖 L5 的 SEC 入口和可见输出。** 板级候选与 DXE 的进展见后续独立记录。

| 操作 | 结果 |
| --- | --- |
| `adb -s <target> reboot bootloader` | 退出 0，同一台设备进入 Bootloader Fastboot |
| `fastboot -s <target> getvar <key>` | 八项均退出 0。`product=shennong`、`is-userspace=no`、`unlocked=yes`、`current-slot=b`、`slot-unbootable:b=no`、`slot-successful:b=yes`、`slot-retry-count:b=6`、`max-download-size=805306368` |
| `fastboot -s <target> boot shennong-h1-sec.img` | 退出 0，`Sending 'boot.img' (1216 KB)` 在 0.032 秒返回 `OKAY`，`Booting` 在 0.083 秒返回 `OKAY` |
| 启动后观测 | Fastboot USB 随后消失，ADB 未枚举。用户现场确认照片中出现屏幕顶部的两条亮带和暗带，与探针标记的布局吻合 |

## 镜像和证据边界

- 镜像为 Android v0 容器，大小 **1,245,184 字节**，SHA-256 `35bf222bbf2f35e5f7f36be770534883fa1b9ba507bde374e54a60a9976adce1`。同一组输入两次独立构建逐字节一致。AOSP 解包后回读 gzip 和附加 FDT，ramdisk 为空。`VolInfo` 识别 8 KiB FFS2 卷和唯一的 ARM64 SEC 文件，解压后完整 `Image` 为 8,256 字节。
- Android Image 入口直接进入卷内位置无关的 SEC。`H1Sec.S` 将 1 KiB 栈放在加载镜像内，在建立栈前检查与预留的 2 MiB FDT 窗口的相交关系。该路径没有固定 FD 复制目的地和 DXE 堆。旧 3 MiB 镜像在 Recovery 快照中的 `ramoops` 交叠仍保留为历史证据。
- 标记的写入范围为物理地址 `[0xfc400000, 0xfc487000)`，共 552,960 字节。基址及长度上限取自槽 B 离线树 `/reserved-memory/splash_region/reg`、同版原厂 `xbl_config` 的 `Display_Reserved`，以及同机型参照 `874f830a22661d57e134ecc6ba97450194dcb925` 的 `MemoryMapLib.c:41`。`H1Sec.c` 仅在 ABL 传入树的 `reg` 匹配且范围检查通过后写标记。QEMU 正对照逐字节验证标记和前后各 4 KiB 防护区，错误基址对照的同一范围全部为零。
- 真机观察确认了 AArch64 SEC 执行，以及该次加载的 splash 校验和帧缓冲输出。入口的具体 EL、物理入口地址、FDT 实际区间和完整 DXE 内存布局仍为 `UNKNOWN`。探针只有栈 RAM 和显示 RAM 写入。未发送刷写、擦除、切槽或分区写入命令。原厂 ABL 的条件 GPT 路径见既有静态审计，当前槽状态符合已清除 unbootable 位的条件，测试后尚无 GPT 快照差分。

## 复现与下一项测量

运行 `python3 scripts/build-h1-sec.py --dtb <stock-slot-b-merged-fdt> --reference-v0 <reviewed-v0-image> --out <new-host-output-dir>`。构建脚本检查 FDT 摘要、PE 文件内执行约束及 gzip/FDT 回读。主机对照运行 `python3 scripts/test-h1-sec.py --qemu <qemu-system-aarch64> --image <output>/Image --virt-dtb <qemu-virt-fdt>`。原始证据与构建产物留在仓库外。

探针在输出标记后进入 `WFE` 循环。2026-11-29，后续 `adb devices` 发现同一台手机。只读属性查询确认 `shennong / 23116PN5BC`、`ro.boot.slot_suffix=_b`、`ro.build.version.incremental=OS3.0.310.0.WNBCNXM`、`sys.boot_completed=1`，原厂 Android 恢复通过。

## SEC 入口测量镜像的主机验收（2026-11-29）

设备基线 `69c64921423e5b9db50cd9b434134ca1b3c5721f` 加本次测量源码。为构建和测试脚本分别传入 `--measure`，得到 `shennong-h1-measure.img`。容器为 1,245,184 字节，解压后占 12,352 字节，SHA-256 为 `7fcb1cfbbff345f8883ba9a4ae2f8b92e1e94334e9f01088ff6e5e33babd9f6b`。默认条纹版镜像经回归与真机验过的原文件逐字节一致。

- `E` 是 `CurrentEL` 解码后的异常级别。`I` 是加载后的 Image 基址。`D` 是入口 `x0` 指向的 FDT 基址。`N` 是 FDT 头的 `totalsize`，单位为字节。屏幕以十六进制显示各值。
- QEMU 的 EL1 和 EL2 正对照均通过。预期加载地址取自模拟器的 `info roms`，FDT 长度取自模拟内存头部。两组对照的完整像素内容和前后各 4 KiB 防护区逐字节一致。错误 splash 基址对照保持全零。测量沿用 H1 的 552,960 字节显示写入边界和镜像内栈。
- 入口 `I` 所示的是解压后的 Image 基址。SEC 指令入口可另由封装分支偏移从它推得。固件挑选 DXE 分配区间仍需真机地址和内存边界。真机测量见下节。

## SEC 入口四项实机测量（2026-11-29）

设备仓库基线 `79532c54a3e0d59880aaf5624aab94b4b201240a`。镜像 `shennong-h1-measure.img` 为 1,245,184 字节，SHA-256 为 `7fcb1cfbbff345f8883ba9a4ae2f8b92e1e94334e9f01088ff6e5e33babd9f6b`。测试前核对 Xiaomi 14 Pro `23116PN5BC / shennong`、原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。

| 证据 | 结果 |
| --- | --- |
| `adb reboot bootloader` | 经本次授权执行，退出 0。Bootloader Fastboot 核对 `product=shennong`、`is-userspace=no`、`unlocked=yes`、槽 `b`、`slot-unbootable:b=no`、`slot-successful:b=yes`、重试计数 6。 |
| `fastboot boot shennong-h1-measure.img` | 经本次授权执行，退出 0。发送耗时 0.033 秒，Booting 耗时 0.083 秒，均为 `OKAY`，总计 0.118 秒。未发送刷写、擦除或切槽命令。 |
| 用户拍摄的设备屏幕 | `E 1`，`I 00000000A8080000`，`D 00000000B7DFE000`，`N 0012F964`。原图在仓库外。 |
| 启动后恢复 | 单台 ADB，`scripts/probe-device.py adb --tool adb.exe` 与 `adb shell getprop sys.boot_completed` 均退出 0，核对同机型、代号、原厂版本和槽 `_b`，`sys.boot_completed=1`。 |

**L5 的 SEC 入口与测量通过。** `E 1` 表示入口在 EL1。Image 解压长度 12,352 字节，由同摘要容器的 gzip 回读确认，占用 `[0xa8080000, 0xa8083040)`。ARM64 头第二条指令的分支偏移为 `0x1400`，对应 SEC 目标 `0xa8081400`。入口 FDT 大小为 1,243,492 字节，范围为 `[0xb7dfe000, 0xb7f2d964)`。它与 Image 不相交。附加于 gzip 后的输入 FDT 为 1,239,087 字节，不能用其长度代替实机读数。

### 按实测坐标复核较大固件

- 沿用已验收的 192 字节 BootShim、3 MiB FD 和 16 MiB DXE 堆。以本次测量镜像的 Image 基址和 FDT 范围作为对照输入，`audit-shim-layout.py` 退出 0。一次从 `[0xa80800c0, 0xa83800c0)` 到 `[0xa7c00000, 0xa7f00000)` 的假定复制不与 shim、FDT、SEC 栈或 DXE 堆相交。完整预检还核对栈与活跃 FD、FDT 以及堆与 FD、栈、FDT。用探针采用的 2 MiB FDT 窗口保守计算，其上界 `0xb7ffe000` 距夹具堆起点 `0xb8000000` 仅 8 KiB。
- 固定 shim、FD 和原仿真树摘要通过 3/3。QEMU 10.2.1 的 EL1 无屏对照按 `I/D` 加载，使用总长为 `N` 的合成 FDT。SEC 回读完整 FD 和 FDT 后交接 DXE，安装 13/13 个架构协议并进入诊断 BDS。无 GOP 返回预期的 `EFI_NOT_FOUND`，到达终止循环。FDT 的 1,243,492 字节及旧 FD 区间的 3,145,728 字节全部保留。
- 仓库外 `h1-observed-geometry-2026-11-29.j2rkYoqk/` 内的 `verify-geometry.py`、`verify-geometry-pass.txt` 可复核以上过程。首次 QEMU 启动缺解包目录的 `libpmem.so.1`，恢复既有 `LD_LIBRARY_PATH` 后到达 BDS。随后新增的 FDT 回读被夹具内同名变量遮蔽，改传明确的 FDT 基址并复跑完整检查，退出 0。
- 较大负载的实机 ABL 放置地址、交接时内存所有权及真实 SEC → DXE 仍待验证。上述 FD 与堆地址来自 QEMU 夹具。后续先用隔离诊断负载测量较大镜像的放置，并核对板级候选的内存访问，再决定真机 DXE 测试。DarwinBoot、XNU 与用户态仍待真机验证。

## 3 MiB 放置探针的主机复现（2026-11-29）

设备基线 `74d1dd1fd1c812d92a56986d57862551ee0ada4a` 加本次构建脚本。向上面的构建命令加 `--measure --match-payload <raw-BootShim-plus-FD>`。输入为已在 QEMU 通过的 192 字节 shim 接 3 MiB FD。脚本核对 ARM64 Image 头和声明长度，在原 SEC 卷之后填充数据，使解压长度和 Android v0 内核字段的页对齐长度与固件相同。生成 `shennong-sec-placement.img`，另存的 `H1.fv` 保持原样。

- 解压后的两份 Image 均为 3,145,920 字节。探针和参考固件的 v0 内核字段分别为 1,396,737 和 1,399,880 字节，按 4 KiB 对齐后均为 1,400,832 字节。探针的 SHA-256 为 `d0157e8e18a22d8f8e414d00f10f481208f533d50d089a1d4560af7ffcadb959`，与先前隔离构建的 `shennong-sec-placement-3m.img` 逐字节一致。两种原有小镜像也分别重建并通过逐字节比较。
- `test-h1-sec.py --measure` 的 QEMU EL1、EL2 与错误 splash 三项通过。正对照逐字节核对屏幕和边界，错误 splash 保持全零。真机测试将用四项屏幕读数核对较大负载的放置。现场内存所有权和板级 DXE 交接仍待验证。

## 正式 UEFI H1 候选首次临时启动（2026-11-29）

设备基线 `02271e5edcb12504f142b7b6559566e8945ebe8d` 加本地候选源码。基于已实测的 EL1 入口、Image 与 FDT 坐标改为原地执行。在解压 Image `[0xa8080000, 0xa93d0000)` 内放置 FD `[0xa8090000, 0xa8390000)`、SEC 栈 `[0xa8390000, 0xa83d0000)` 和 DXE 堆 `[0xa83d0000, 0xa93d0000)`。地址来源为上节实测 Image 基址、同版 `xbl_config` 的 Kernel 窗口和 `scripts/build-shennong-uefi-h1.py` 中的镜像内偏移。与输入 FDT 的静态保留区无重叠。入口在使用板级 FD 前核对 Image 基址、EL1、SCTLR 和 FDT 窗口。

- **L3 固件、L4 容器。** RELEASE 构建成功。实际固件卷含 SEC、DXE Core、固件标记驱动。原厂 XBL HOB 扫描与平台 SEC 初始化禁用。固件的写入路径为镜像内 RAM 与经 FDT 验证的 splash RAM，组件清单没有存储或持久变量驱动。Android v0 容器 1,331,200 字节，ramdisk 与 second 均为空，gzip Image 与附加 FDT 回读通过。SHA-256 为 `99c453a79e7356385d9a197b57bed16ca8bab9714e7ee1b6e3c98fe0d27f4c69`。
- **真机临时启动。** 单台 `shennong / 23116PN5BC` 从原厂 `OS3.0.310.0.WNBCNXM` 槽 B 进入 Bootloader Fastboot，`adb reboot bootloader` 退出 0。只读查询确认解锁、B 槽可启动且已标记成功。`fastboot boot shennong-unixnu-uefi-h1.img` 退出 0。下载用时 0.035 秒，Booting 用时 0.083 秒，均返回 `OKAY`。随后 ADB 与 Fastboot 均未枚举目标。
- **L5 子阶段实证。** 2026-11-29 用户照片显示两条白带。按该镜像源码，第一条由入口绘制，第二条在 SEC 的 `DecompressFirstFv` 成功后、`LoadDxeCoreFromFv` 前绘制，第三条由 DXE 标记驱动绘制。两条白带确认板级候选在真机执行到 SEC 解压成功点。DXE 执行仍待设备证据。后续只读 ADB 查询匹配 23116PN5BC / shennong，Android 16 OS3.0.310.0.WNBCNXM、槽 _b，`sys.boot_completed=1`。原始记录在仓库外 `uefi-h1-board-2026-11-29.XZojMdNX/candidate/` 中的 `hardware-fastboot.txt`、`layout-check.txt`、`volinfo.txt` 和 `build.log`。

## DXE 标记驱动的依赖修复（2026-11-29）

首版构建报告及实际 FFS 中的 DEPEX 都要求 `gEfiPcdProtocolGuid`，但该镜像只装入 SEC、DXE Core 和标记驱动。固定 Mu Basecore 的 `DxePcdLib` 将此依赖传给标记驱动。标记驱动只读取 FDT 的 GUID HOB 并绘制，修正版为该模块单独绑定 `BasePcdLibNull`。打包前核对 DEPEX 必须为 TRUE、END。两个候选保持相同的板级 Image、FD、SEC 栈和 DXE 堆布局。

- **L3/L4 主机验证。** 使用保留的实验 overlay 和从固定源码生成的 overlay 各构建一次，修正版镜像逐字节一致。SHA-256 为 **5123cfb37dd72a0de07edbad2e90a9f07a3c5404a1a3fcf80ff2f8a9dfc3d858**，1,331,200 字节。用 `--original-checkpoint` 重建首版，逐字节匹配已上机的 99c453a7… 镜像。生成的卷只包含原来的三个可执行模块，未引入存储或变量运行时驱动。
- **QEMU 对照。** 基于同一 EL1 装载坐标和合成 FDT，首版及修正版分别输出两条、三条白带。两次都逐字节匹配 552,960 字节的预期像素，并且帧缓冲前后各 4 KiB 保持原值。脚本与输出保存在仓库外 `uefi-h1-dxe-checkpoint.7YERNSxS/`。对应的三带照片与恢复结果见下一节。
- **复现。** 从已安装的固定 UniXNU、uefi-sheng 及其 Common 子模块和预建 Mu Basecore BaseTools 出发。下列命令只在新的输出目录写文件。DTB 必须匹配槽 B 合并树的固定 SHA-256。REFERENCE_V0 是此前通过检查的 Android v0 参考镜像，脚本只使用头部，并重算镜像 ID。DTB、镜像及原始照片保留在仓库外。

```bash
python3 scripts/build-shennong-uefi-h1.py \
  --firmware-source "$UEFI_SHENG" --unixnu-source "$UNIXNU_SOURCE" \
  --edk "$MU_BASECORE" --dtb "$STOCK_SLOT_B_DTB" \
  --reference-v0 "$REFERENCE_V0" --out "$OUTPUT_DIR"
```

## H1 真机验收（2026-11-29）

发布源码为 `0a404cfae80108af69556f98bb934b05c88499d1`。DXE 修正版为 1,331,200 字节，SHA-256 为 `5123cfb37dd72a0de07edbad2e90a9f07a3c5404a1a3fcf80ff2f8a9dfc3d858`，Windows 与 WSL 两侧复算一致。

| 证据 | 实测结果 |
| --- | --- |
| `adb reboot bootloader` | 退出 0。核对同一目标、`product=shennong`、`is-userspace=no`、`unlocked=yes`，槽 B 可启动且已标记成功。 |
| `fastboot boot shennong-unixnu-uefi-h1.img` | 下载与启动均为 `OKAY`，分别耗时 0.034 秒和 0.083 秒，退出 0。启动后四次查询均未发现目标的 ADB 或 Fastboot 接口。 |
| 用户拍摄的设备屏幕 | 三条白带。第三条由 `package/ShennongProbe/FirmwareCheckpoint.c` 的 DXE 驱动入口读取 FDT HOB 后绘制。**H1 通过，L5 真机证据覆盖 SEC → DXE 驱动分派。** 当前候选由该驱动在输出后进入 `WFE`，后续板级 BDS 和 H2 待验证。 |
| 原厂 Android 恢复 | 同一机型与代号重新通过 ADB 核验，Android 16 `OS3.0.310.0.WNBCNXM`，槽 `_b`，`sys.boot_completed=1`，五项属性和代号查询均退出 0。 |

两次测试均使用临时启动。原始照片、镜像和脱敏前运行材料均在仓库外，复验摘要与恢复记录保存在修正版的 `pinned-source/` 产物目录。

## SEC 到 DXE 的布局预检（2026-11-29）

设备基线 `a7444cd5b26edbc7ffbdf35c870d905507299af0` 加本次审核工具。BootShim 参照 `874f830a22661d57e134ecc6ba97450194dcb925` 的 `BootShim/BootShim.S:19–63` 及 `Resources/Configs/shennong.toml`，独立 shim 为 192 字节，ARM64 Image 头与固定 FD 配置一致。

| 命令 | 核验结果 |
| --- | --- |
| `python3 scripts/audit-fd-overlap.py --firmware-config <pinned-config> --dtb <stock-slot-b-merged-fdt>` | 退出 1。41 个静态区间，17 个节点范围未解析。固定 FD `[0xa7100000,0xa7400000)` 与 `/reserved-memory/ramoops_region` 相交 3 MiB。 |
| `python3 scripts/audit-shim-layout.py --firmware-config <pinned-config> --shim <standalone-shim>` | 退出 2，指出入口、FDT 基址和大小为 `UNKNOWN`。有实测输入后可检查顺向复制、执行中的 shim、FDT、清栈范围及 DXE 分配区间。 |

12 项单测覆盖重叠、相邻、原地执行、格式错误和缺失输入。退出 0 仅表示提供的区间通过对应检查。对于更大的 SEC/DXE 负载，须独立验证 ABL 是否保持相同放置规则，并以该负载的实际 FDT 范围做预检。Recovery 的静态重叠数据需与真实交接时的内存归属分开使用。

## EFI 应用与板级 BDS 真机验收（2026-11-29）

设备基线为 `179df495e67cf748508008d2850e8cc57de5d8cb` 加本节对应的候选源码。沿用上文的固定构建入口和槽 B FDT，分别加 `--uefi-app` 或 `--board-bds`。两种候选使用独立固件卷配置。

| 候选 | SHA-256 | 真机结果 |
| --- | --- | --- |
| EFI 应用，1,335,296 字节 | `7f608521e6ab593678ce231edf0ba9711168726b1e34181537242b3da2fb9c62` | 下载与启动均为 `OKAY`，退出 0。照片显示 `UNIXNU UEFI` 和 `EFI APP RUNNING`。 |
| 板级 BDS 首版，1,363,968 字节 | `414917077473c0dcc80e5f8dcfbbc9c03acdc6e362d94a3b0791708f21ab2f86` | 下载与启动均为 `OKAY`，退出 0。照片只有三条白带。 |
| 板级 BDS 修正版，1,363,968 字节 | `41d2acd5a31a58ace7d6ba38c039f9b838df85eb50ab327b00bc7f9441fd2f9e` | 下载与启动均为 `OKAY`，退出 0。照片显示四条白带，BDS 验收通过。 |

- EFI 应用候选由 DXE 检查点从同卷读取独立 AArch64 PE32，经 `LoadImage` 和 `StartImage` 启动。两行字符均由应用通过 GOP `Blt` 输出。主机帧缓冲回读核对两行像素和边界，现场照片确认了设备端执行。
- 板级 GICD、GICR 和 redistributor 步长来自匹配原厂 FDT 的 `/soc/interrupt-controller@17100000`，Timer PPI 来自 `/soc/timer`。首版最终构建报告显示 PcdDxe 的 DEPEX 要求它自身提供的 `gEfiPcdProtocolGuid`。修正版把 PcdDxe 放到 DXE APRIORI 列表，紧随检查点驱动。独立读回确认列表顺序，两个板级构建的内部卷中 17 个模块载荷逐字节相同。
- 第四条白带由 `BoardBdsEntry` 在 13 个必需架构协议齐全且 Block I/O、Simple File System 和 Fault Tolerant Write 协议均未出现时绘制。构建报告确认 RAM 模拟变量、零持久变量基址和禁止 Capsule 跨复位。下一里程碑为 DarwinBoot → XNU 真机交接。
- 每轮使用 `adb reboot bootloader` 和 `fastboot boot`，两次成功候选均用只读 ADB 查验恢复到 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。原始镜像、照片、构建报告与日志保存在仓库外的 `uefi-board-app.lCTT0R5C`、`uefi-board-bds.nZiyUtN7` 和 `uefi-board-bds-pcd.lud57gko`。
