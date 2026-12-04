# 验证等级与产物

## 官方 Bring-up 阶段对应关系

依据 [UniXNU Bring-up](https://unixnu.com/zh/porting/bring-up) 和 `upstream.rev` 固定版本。H 与 L 分别表示本项目的候选编号与验证等级。

| 官方阶段 | 当前证据与验收缺口 |
| --- | --- |
| 1 UEFI | H1/L5 验证 SEC、DXE、GOP 与板级 BDS。块设备及正常负载卷可见待验收。 |
| 2 UniXNU | H2/H3 由 `FirmwareBds.c` 触发诊断交接。固定上游 Boot Manager 已从只读 RAM FAT 读配置，在真机显示菜单与唯一诊断条目。菜单输入、普通启动项及正常 Payload 待验收。 |
| 3 Payload | 主机回读诊断 FV 中的 ARM64 Mach-O 与精简 ADT。正常 `unixnu.toml`、`xnu` 菜单项、ADT sidecar 与适用信任缓存待验收。 |
| 4 DarwinBoot | H2/L6 验证 `ExitBootServices` 后交接真实 ARM64 XNU。正常 Payload、信任缓存及拒绝后返回菜单待核验。 |
| 5 Kernel Entry | H3 验证 `VBAR_EL1` 和四次原始 `boot_args` 读取。两组启动栈寄存器与初始页表描述符读回通过。原始 MMU 切换和高虚址执行已通过诊断检查点。`_arm_init` 原始序言与高虚址启动参数核验通过。早期 Platform Expert 已用诊断 ADT 在真机返回。原始 WFE 事件设置、单启动核拓扑、启动核数据与当前线程读回、早期时钟双向换算、启动锁与长期定时器队列、启动核与处理器集合通过。2026-12-02 在 Android 17 升级后的 A 槽诊断环境已跑到原始 `vm_fault_init` 返回。17:30 真机照片确认 MMU 开启后的控制台读回和 ZALLOC 调用前检查。23:36 真机确认固定类型分配至少返回过一次，随后到达固定大小类区数断言。2026-12-03 真机相继确认 ZALLOC 与 `vm_mem_bootstrap` 返回，随后通过 OSLOG 和 Mach IPC 调度，阶段读回值为 13。连续启动候选已通过主机回读，待真机验证到 BSD 入口。其他 CPU、GIC 中断投递和完整内核初始化待验收。 22:44 的 cb6821cc 真机照片确认进入 kernel_bootstrap_thread，最后可见 PE_init_iokit 调用前标记。23:45 的 61778f95 照片进一步确认进入 InitIOKit 并完成 IOLibInit。2026-12-04 16:36，`6b81ea7d` 真机确认进入原生元类扫描并至少一次到达索引递增前。扫描退出、OSlibkernInit 返回、I/O Kit 返回及 BSD 入口尚未观察到。 [本次实测](engineering-state.md#h3-连续内核-bsd-候选2026-12-04) |
| 6 Storage & Root Volume | UFS、OS/SystemOS、根卷与由此启动 `launchd` 待验收。现有 Android userdata 作为设备数据区管理。 |
| 7 Userland | iPhone iOS 27 `launchd`、Data 卷与可见用户态待验收。 |

菜单支线以已通过的 GOP/BDS 为基础，先集成固定上游的 UniXNU EFI 启动管理器及最小配置并检查菜单和配置计数，再接入正常 Payload。

| 等级 | 状态 |
| --- | --- |
| L0 源码/配置 | 主机测试通过：板树可由 DTC 编译；ADT 缺真实 RAM/counter 时拒绝；采集器只读及拒绝路径有单测。 |
| L1 依赖、配置、Porting Record | 固定上游 `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2` 上 `defconfig`、`fetch`、`status --json`、`tree` 皆为 0；主机 Porting Record 检查为 0。 |
| L2 单组件构建 | 通用 ARM64 EFI package 及独立 `ShennongProbe.efi` 构建为 0。仅构建/静态证据。 |
| L3 XNU、Package、Firmware | 已构建板级诊断 FD、DarwinBoot 与用于 H2 的源码 ARM64 XNU。iPhone 原生用户态所需的完整组件仍待验证。 |
| L4 Payload / 启动镜像 | 诊断 BootShim、FD 与 Android v0 通过离线回读，已核对内嵌的 ARM64 XNU 与诊断 ADT。完整系统镜像待验证。 |
| L5 实机 UEFI | H1 通过。覆盖 SEC → DXE、EFI 应用 GOP 输出与板级 BDS，已核验原厂 Android 恢复。见 [H1 证据](h1-fastboot.md)。 |
| L6 DarwinBoot → XNU | 真机交接通过。真实 ARM64 XNU 执行到前三条原始 CPU 入口指令。见 [实机证据](engineering-state.md#h2-真实-xnu-入口交接验收2026-11-29)。 |
| L7 实机内核初始化 | H3 首个检查点通过。已核验真实 XNU 的异常向量设置和启动参数读取，两组启动栈寄存器与初始页表描述符读回通过。已在真机验证原始 MMU 开启和高虚址执行。已验证保留 MMU 进入 `_arm_init` 并完成原始函数序言。早期 Platform Expert 与原始 WFE 定时器检查通过。原始单启动核拓扑、启动核数据、当前线程、早期时间基换算、启动锁与长期定时器队列、启动核与处理器集合通过。SMP、定时器中断投递及完整 L7 待验收。见 [实机证据](engineering-state.md#h3-启动核与处理器集合实机验收2026-11-30)。 |
| L8 UFS / 根卷 | 未测试。 |
| L9 BSD / iOS 用户态 | 未测试。 |
| L10 设备功能 | 未测试。 |

以下路径相对于构建文档中的 `OUTPUT_DIR`。本次实测（不是跨宿主二进制等价保证）：

| 相对产物目录路径 | SHA-256 |
| --- | --- |
| `unixnu/shennong/ipados-17.7.11-21H461/shennong/package/Build/Out/AARCH64-DEBUG/UniXNU.efi` | `5ff6b1c093f07ec555d488aded8acd747588399cf68199f9de0a68bf620f03ba` |
| `handoff/Build/ShennongProbe/DEBUG_CLANGPDB/AARCH64/ShennongProbe.efi` | `39e229f9250c1b7f77005ac1e6e4485bd01cbb66abc54764ecd73211b4ce82d0` |

当前阻塞与下一步见 [工程状态](engineering-state.md)。
