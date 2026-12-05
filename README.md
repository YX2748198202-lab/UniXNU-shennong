# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。目标供体为 iPhone 16 Pro（iPhone17,1）的 iOS 27.0.1（24A446，ARM64e）原生用户态。当前启动链以 iPadOS 17.7.11（21H461，ARM64）为对照。

2026-12-06，北京时间。**Bring-up 第 5 阶段 Kernel Entry（H3/L7 检查点）**。`2e1896f5` 的真机照片确认关闭加载器 MMU 后通过 `boot_args` 检查、设置低异常向量、建成启动页表，并到达写入内核 `SCTLR_EL1` 前。MMU 开启后的取指、高虚址 `arm_init` 和 BSD 入口尚未确认。
UFS、根卷和 iOS 用户态仍待验证。

21H461 预链接已产出 51,396,608 字节的实验 Mach-O。报告标记 `loadable=false`、`abi_qualified=false`、`runtime_qualified=false`、`instruction_relocation_complete=false`。正式内核和正常 Payload 仍待验收。

- [当前进度](docs/PROGRESS.md) · [官方阶段对应关系](docs/bringup.md#官方-bring-up-阶段对应关系)
- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
