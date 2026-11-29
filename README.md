# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。目标是在实机运行 iPhone iOS 27 arm64e 原生用户态。默认主机基线为 iPadOS 17.7.11 21H461，iPhone 27.0.1 24A446 为独立候选。

截至 2026-11-29，小米 14 Pro 已通过 **H1（L5，SEC → DXE）**，并在后续临时启动中完成独立 EFI 应用的 GOP 显示和板级 BDS 验收。BDS 修复后在真机显示四条白带，通过 13 项架构协议检查。两次成功测试均验证恢复原厂 Android。H2 第二版在真机短暂显示 DarwinBoot 绿带，确认已退出 UEFI Boot Services 并进入跳转例程。第四、第五版真机均在绿带中显示黄带，最后确认的位置是缓存维护结束后、写入 `SCTLR_EL1` 前。第五版的橙带位于 TLB 操作前，未观察到橙带、蓝带或载荷入口标记。第六版验证 SCTLR 关闭和恢复路径时也只见绿带与黄带。ADB 确认恢复原厂 Android。H2/L6 待验收。

- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
