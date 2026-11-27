# 设备操作边界与恢复前置条件

目前只允许原厂 Android 或 Bootloader Fastboot 下的只读查询。不要由工具触发重启、`fastboot boot`、刷写、擦除、切槽、锁/解锁或 EDL。不要修改 GPT、userdata 或安全状态；历史上通过 TWRP 格式化过 Data 不构成批准，也不说明现在的数据状态。

用户手动进入 Bootloader Fastboot 后，才可运行 `python3 scripts/probe-device.py fastboot --tool /path/to/fastboot`（Windows 使用 `python` 与 Windows 可执行文件）。脚本仅在单设备、`is-userspace=no`、product 为 `shennong` 时查询锁状态、当前槽和白名单分区容量。不支持的变量报告为 `null`，不猜测。不调用 `getvar all`，不输出串号。

讨论首启或回退之前，必须取得并校验与实机 SKU/地区、构建号匹配的官方包和所涉及分区的 stock 文件，实测 Bootloader 状态、槽位和容量，记录 AVB/回滚限制及触发条件。准备好可行的恢复入口与数据保护方案；任何会改变设备状态的动作必须获得独立确认。本阶段未产生或部署可修改设备的镜像，未验证可用回退包。
