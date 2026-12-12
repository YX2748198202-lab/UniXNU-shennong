# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。目标供体为 iPhone 16 Pro（iPhone17,1）的 iOS 27.0.1（24A446，ARM64e）原生用户态。当前启动链以 iPadOS 17.7.11（21H461，ARM64）为对照。

2026-12-12，北京时间。**当前主线为目标 `24A446` ARM64e 内核，处于 Bring-up 第 5 阶段 Kernel Entry。** macOS 已完成 L3 源码编译、链接和入口检查。APFS 已从未解析列表移除，AMFI 的原生 `zfree` 与 `zone_require_ro` 绑定均已验证，macOS 也验证了两处 ApplePMGR 调度器入口，严格预链接剩 **9** 处（8 个函数入口和一个数据目标）。正式候选尚未生成，本路线真机 0 次。板级 UEFI FD 已完成 L3 构建和二进制回读，包含正常菜单、注册驱动、只读 RAM Disk、FAT 和 DarwinBoot。OS4 `xbl_config` 的 256 MiB `Kernel` 窗口与实机 `CNTFRQ_EL0` 已接入 ADT 并通过主机回读。实际 initrd 运行位置仍为 UNKNOWN。 [macOS 48834869272](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48834869272)

- [当前进度](docs/PROGRESS.md) · [官方阶段对应关系](docs/bringup.md#官方-bring-up-阶段对应关系)
- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
