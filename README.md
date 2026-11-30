# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。最终目标是在真机运行 iPhone iOS 27 原生用户态。默认构建沿用 iPadOS 17.7.11（21H461）对照配置。H2/H3 真机镜像使用源码构建的 ARM64 XNU 与诊断 ADT。iPhone 27.0.1（24A446）是独立 ARM64e 构建候选，真机条件待核验。

截至 2026-12-01（北京时间） 已在真机验证 SEC、DXE、GOP 和板级 BDS（H1/L5），DarwinBoot 到真实 XNU 入口的交接（H2/L6），以及异常向量设置、四次原始启动参数读取、两个启动栈指针、初始页表描述符读回、原始 MMU 开启、高虚址执行、`_arm_init` 原始序言、早期 Platform Expert、原始 WFE 定时器设置、单启动核拓扑、启动核数据、当前线程、早期时钟换算、启动锁与长期定时器队列、启动核与处理器集合，以及原始 `arm_vm_init` 的首批页表清零、物理内存上界、一级页表扩展、四个 Mach-O 段的地址与长度读回、首页保护映射、TTBR0/TTBR1 切换后的高虚址翻译、`kva_active` 置位后两张根页表的物理窗口地址翻译，原始 `arm_vm_init` 完整返回与分配状态读回，`arm_init` 在新页表下从 `STARTUP_SUB_KPRINTF` 返回，以及首条原始 `kprintf` 返回、原始视频控制台初始化返回、帧缓冲首页可写翻译和 `PE_putc` 指针读回（H3/L7 检查点）。实际文字输出和物理 UART 待验收。H2/H3 由板级 BDS 直接调用 DarwinBoot。UniXNU 菜单已在真机从只读 RAM 卷解析并显示唯一诊断条目。菜单输入、正常 Payload、完整内核初始化、UFS、根卷与用户态待验收。

- [当前进度](docs/PROGRESS.md) · [官方阶段对应关系](docs/bringup.md#官方-bring-up-阶段对应关系)
- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
