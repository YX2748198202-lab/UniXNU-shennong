# 验证等级与产物

| 等级 | 状态 |
| --- | --- |
| L0 源码/配置 | 主机测试通过：板树可由 DTC 编译；ADT 缺真实 RAM/counter 时拒绝；采集器只读及拒绝路径有单测。 |
| L1 依赖、配置、Porting Record | 固定上游 `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2` 上 `defconfig`、`fetch`、`status --json`、`tree` 皆为 0；主机 Porting Record 检查为 0。 |
| L2 单组件构建 | 通用 ARM64 EFI package 及独立 `ShennongProbe.efi` 构建为 0。仅构建/静态证据。 |
| L3 XNU、Package、Firmware | 板级诊断 FD 已构建。完整 XNU/Package 构建的交叉工具链待验证。 |
| L4 Payload / 启动镜像 | 诊断 BootShim + FD 和 Android v0 容器通过离线结构核验。完整 XNU Payload 和板级 ADT 待验证。 |
| L5 实机 UEFI | H1 通过。板级固件从 SEC 执行到 DXE 标记驱动，三条白带已真机确认，原厂 Android 恢复通过。板级 BDS 待验。见 [H1 证据](h1-fastboot.md)。 |
| L6 DarwinBoot → XNU | 未测试。 |
| L7 实机内核初始化 | 未测试。 |
| L8 UFS / 根卷 | 未测试。 |
| L9 BSD / iOS 用户态 | 未测试。 |
| L10 设备功能 | 未测试。 |

以下路径相对于构建文档中的 `OUTPUT_DIR`。本次实测（不是跨宿主二进制等价保证）：

| 相对产物目录路径 | SHA-256 |
| --- | --- |
| `unixnu/shennong/ipados-17.7.11-21H461/shennong/package/Build/Out/AARCH64-DEBUG/UniXNU.efi` | `5ff6b1c093f07ec555d488aded8acd747588399cf68199f9de0a68bf620f03ba` |
| `handoff/Build/ShennongProbe/DEBUG_CLANGPDB/AARCH64/ShennongProbe.efi` | `39e229f9250c1b7f77005ac1e6e4485bd01cbb66abc54764ecd73211b4ce82d0` |

当前阻塞与下一步见 [工程状态](engineering-state.md)。
