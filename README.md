# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。目标供体为 iPhone 16 Pro（iPhone17,1）的 iOS 27.0.1（24A446，ARM64e）原生用户态。当前启动链以 iPadOS 17.7.11（21H461，ARM64）为对照。

**2026-12-14 · iOS 27 L3（严格预链接阻塞）。** iPhone 16 Pro `24A446` ARM64e 源码已在 macOS 26.7.3 / Xcode 26.6 / iPhoneOS SDK 26.5 编译、链接并通过入口审核。Run `49145825755` 的严格预链接闭包为 22 个组件，未解析项 **146 → 4**；剩余四项均为 Image4_V2 监控器接口。门禁退出 1，`candidate_written=false`、`runtime_qualified=false`，没有正式 Fileset、Payload 或可上机的 iOS 27 内核。本路线 iOS 27 真机测试仍为 0 次。[构建与哈希](docs/engineering-state.md#最新-iOS-27-严格预链接) · [PR #102](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/102) 仍为草稿，未合入 `main`。

21H461 对照路线曾在真机验证 UEFI 菜单、DarwinBoot 交接和早期 XNU。历史根窗口的 IOMedia 发布及挂载后认证失败记录见[基线核对](docs/engineering-state.md#历史证据的范围)。本设备仍保留原厂 Android。上游设备目录本次核对仍指向旧提交 `acea8aa2`。

- [当前进度](docs/PROGRESS.md) · [官方阶段对应关系](docs/bringup.md#官方-bring-up-阶段对应关系)
- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
