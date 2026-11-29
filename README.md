# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。目标是在实机运行 iPhone iOS 27 arm64e 原生用户态。默认主机基线为 iPadOS 17.7.11 21H461，iPhone 27.0.1 24A446 为独立候选。

截至 2026-11-29，小米 14 Pro 已通过 **H1/L5** 真机验收，覆盖 SEC → DXE、EFI 应用的 GOP 输出和板级 BDS。第七版通过 **H2/L6 的合成载荷交接子项**。实机照片确认 DarwinBoot 进入 EL1 合成 Mach-O、切换代码同址映射、关闭 MMU 后继续执行并通过夹具的 boot_args 检查。真实 ARM64 XNU 首测在 DarwinBoot 的连续内存分配失败处停止。实机复测量出最大连续区约 41.93 MiB。固件卷直接读取候选已在小米 14 Pro 完成 **H2/L6 的真实 ARM64 XNU 入口交接**。现场青带和橙带分别确认入口检查通过及前三条原始 CPU 入口指令实际执行。候选在读取原始 `boot_args` 前按设计停住，H3/L7 早期初始化待验证。

- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
