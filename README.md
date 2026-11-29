# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。目标是在实机运行 iPhone iOS 27 arm64e 原生用户态。默认主机基线为 iPadOS 17.7.11 21H461，iPhone 27.0.1 24A446 为独立候选。

截至 2026-11-29，板级 UEFI 候选经临时启动，在真机完成 **SEC 固件卷解压（L5 子阶段）**。已只读确认手机回到原厂 Android。DXE 标记依赖修复已重建并通过主机对照，待真机复验。BDS、DarwinBoot 交接、UFS 根卷与 iOS 用户态均待本候选实测。

- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
