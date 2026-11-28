# H1 真机临时启动

2026-11-29。设备 Xiaomi 14 Pro `23116PN5BC / shennong`，测试前为原厂 Android 16 `OS3.0.310.0.WNBCNXM`、活动槽 B。测试基线为 `984a034d788f7e2da9bcf590b26cc76bced501e4` 加本提交的 H1 源码。**H1 通过，验证范围为 L5 的 SEC 入口和可见输出。** PEI、DXE、BDS 与 L6 DarwinBoot 交接待测。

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
- 入口 `I` 所示的是解压后的 Image 基址。SEC 指令入口可另由封装分支偏移从它推得。固件挑选 DXE 分配区间仍需真机地址和内存边界。测量镜像待独立授权临时启动，真机数值为 `UNKNOWN`。

## SEC 到 DXE 的布局预检（2026-11-29）

设备基线 `a7444cd5b26edbc7ffbdf35c870d905507299af0` 加本次审核工具。BootShim 参照 `874f830a22661d57e134ecc6ba97450194dcb925` 的 `BootShim/BootShim.S:19–63` 及 `Resources/Configs/shennong.toml`，独立 shim 为 192 字节，ARM64 Image 头与固定 FD 配置一致。

| 命令 | 核验结果 |
| --- | --- |
| `python3 scripts/audit-fd-overlap.py --firmware-config <pinned-config> --dtb <stock-slot-b-merged-fdt>` | 退出 1。41 个静态区间，17 个节点范围未解析。固定 FD `[0xa7100000,0xa7400000)` 与 `/reserved-memory/ramoops_region` 相交 3 MiB。 |
| `python3 scripts/audit-shim-layout.py --firmware-config <pinned-config> --shim <standalone-shim>` | 退出 2，指出入口、FDT 基址和大小为 `UNKNOWN`。有实测输入后可检查顺向复制、执行中的 shim、FDT、清栈范围及 DXE 分配区间。 |

12 项单测覆盖重叠、相邻、原地执行、格式错误和缺失输入。退出 0 仅表示提供的区间通过对应检查。对于更大的 SEC/DXE 负载，须独立验证 ABL 是否保持相同放置规则，并以该负载的实际 FDT 范围做预检。Recovery 的静态重叠数据需与真实交接时的内存归属分开使用。
