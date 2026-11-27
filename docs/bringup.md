# 验证等级与产物

| 等级 | 状态 |
| --- | --- |
| L0 源码/配置 | 主机测试通过：板树可由 DTC 编译；ADT 缺真实 RAM/counter 时拒绝；采集器只读及拒绝路径有单测。 |
| L1 依赖、配置、Porting Record | 固定上游 `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2` 上 `defconfig`、`fetch`、`status --json`、`tree` 皆为 0；主机 Porting Record 检查为 0。 |
| L2 单组件构建 | 通用 ARM64 EFI package 及独立 `ShennongProbe.efi` 构建为 0。仅构建/静态证据。 |
| L3 XNU、Package、Firmware | 未达到；XNU 缺交叉工具链，未构建板级 FD。 |
| L4 Payload / 启动镜像 | 未达到；没有可用的可信板级 ADT、Payload 或 Android 启动镜像。 |
| L5 实机 UEFI | 未测试；独立探针没有在手机或 QEMU 上执行。 |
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

原始日志与私有输入仅在本机产物目录。下一步是匹配原厂板级 DTB/DTBO 与 reserved-memory，建立可重复的 XNU 交叉工具链构建，然后才评估板级 UEFI。当前 Android 实测见硬件清单，不计作 UniXNU 实机启动证据。
