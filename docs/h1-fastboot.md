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

下一次经授权的诊断可利用已证实的显示通道读取入口 EL、FDT 区间和加载范围，再判断怎样实测 SEC 到 DXE 的交接。
