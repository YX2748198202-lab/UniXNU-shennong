# 设备操作边界与恢复前置条件

同类、可恢复的 RAM 临时启动已有持续授权。临时启动前，以只读 ADB 检查 Android 上的设备身份和启动状态，以 Bootloader Fastboot 检查产品、模式、槽位及解锁状态。记录镜像来源、SHA-256、入口、装载范围和无持久分区写入的证据。

在 Android 状态下可执行已授权的 `adb reboot bootloader`。确认前述条件后，用 `fastboot boot <已核验镜像>` 启动，保留 Fastboot 退出码和屏幕证据。停点或卡死后可长按电源键返回原厂 Android，再以只读 ADB 核对构建、槽位和 `sys.boot_completed`。

设备只读核验使用 `python3 scripts/probe-device.py fastboot --tool /path/to/fastboot`（Windows 使用 `python` 与 Windows 可执行文件）。脚本仅在单设备、`is-userspace=no`、product 为 `shennong` 时查询锁状态、当前槽和白名单分区容量。不支持的变量报告为 `null`，不猜测。不调用 `getvar all`，不输出串号。

涉及持久写入、切槽、AVB、锁状态、GPT、userdata 或 EDL 时，先取得独立授权。写入前核验与 SKU、地区、构建号匹配的官方包、分区容量和回滚限制，备份双槽实际存在的相关分区，并在仓库外验证 SHA-256。恢复入口和回到原厂 Android 的步骤也须预先核验。现有 userdata 仍是设备数据区。
