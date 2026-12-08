# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。目标供体为 iPhone 16 Pro（iPhone17,1）的 iOS 27.0.1（24A446，ARM64e）原生用户态。当前启动链以 iPadOS 17.7.11（21H461，ARM64）为对照。

2026-12-09，北京时间。**当前主线：构建目标 `24A446` ARM64e 内核。** macOS 已完成源码编译与链接；严格预链接在已审核修正后仍有 **18** 处未解析引用（连续时钟、挂载状态、IOStorageFamily、两批 AMFI/trust-cache 及后两批 14 个函数将 85 处依次降至 82、80、78、70、35、27、20、18），剩余 17 个函数入口和一个数据目标，未产出正式上机候选。累计 80 个原生绑定经 macOS 验证；另有 `IOService::startCandidate` 通过供体门禁，等待原生匹配。板级 UEFI FD 已完成构建和二进制回读（L3 固件构建），包含正常菜单、注册驱动、只读 RAM Disk、FAT 和 DarwinBoot。OS4 `xbl_config` 的 256 MiB `Kernel` 窗口与实机 `CNTFRQ_EL0` 已接入正式 ADT，生成和主机回读通过。目标内核仍待严格预链接，实际 initrd 运行位置仍为 UNKNOWN。

- [当前进度](docs/PROGRESS.md) · [官方阶段对应关系](docs/bringup.md#官方-bring-up-阶段对应关系)
- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
