# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。目标是在实机运行 iPhone iOS 27 arm64e 原生用户态。默认主机基线为 iPadOS 17.7.11 21H461，iPhone 27.0.1 24A446 为独立候选。

截至 2026-11-29，板级 UEFI 候选经临时启动，在真机完成 **H1（L5，SEC → DXE 标记驱动分派）**。修正 PCD 依赖后，白带从两条增至三条，随后通过 ADB 确认恢复原厂 Android。当前工作是板级 BDS 和 H2 DarwinBoot 交接。

- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
