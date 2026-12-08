# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。目标供体为 iPhone 16 Pro（iPhone17,1）的 iOS 27.0.1（24A446，ARM64e）原生用户态。当前启动链以 iPadOS 17.7.11（21H461，ARM64）为对照。

2026-12-08，北京时间。**当前主线：构建目标 `24A446` ARM64e 内核。** macOS 已完成源码编译与链接；严格预链接在已审核修正后仍有 80 处未解析引用（连续时钟及挂载状态绑定将 85 处降至 82、再降至 80），未产出正式上机候选。板级 UEFI FD 已完成构建和二进制回读（L3 固件构建），包含正常菜单、注册驱动、只读 RAM Disk、FAT 和 DarwinBoot。Android v0 的 FAT 跨层回读已通过主机验证。目标内核与正常 Payload 仍待严格预链接、ADT 和当前固件内存交接验证。旧 `24A446` 混合内核做过真机启动尝试；近期 `21H461` 的 H3/L7 真机进展是对照成果。两者都不代表本路线已进入 BSD、挂载根卷或启动 iOS 用户态。

- [当前进度](docs/PROGRESS.md) · [官方阶段对应关系](docs/bringup.md#官方-bring-up-阶段对应关系)
- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
