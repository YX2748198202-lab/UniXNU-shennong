# UniXNU-shennong

Xiaomi 14 Pro (`23116PN5BC` / `shennong`) 的 UniXNU 设备移植；平台为 SM8650 / `pineapple`。
当前只有主机配置、静态检查和单项 EFI 构建（L2），**没有可启动的板级固件或 Android 启动镜像**。
手机已观察到运行原厂 Android；不要将任何本仓库构建产物用于手机启动或刷写。

- [构建、环境与测试](docs/build-and-test.md)
- [实测硬件与固件来源](docs/hardware-inventory.md)
- [启动架构与 ABI 选型](docs/architecture.md)
- [L0–L10 验证记录](docs/bringup.md)
- [设备操作和恢复边界](docs/recovery.md)

主机检查使用 Git、Bash、Python 3.11+、`dtc`，和 `upstream.rev` 固定的递归 UniXNU 源码。
在设备仓库根目录执行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`；参数应为上游 checkout 和独立构建目录。XNU 与通用 EFI 所需工具不同，见构建文档。
