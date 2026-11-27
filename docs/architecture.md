# 架构与选型

Format 2：板级设置在 `board.toml`，`feeds.toml` 将本地 `soc/sm8650/` 解析为 SoC profile；外部源码入口 `upstream.rev` 固定 UniXNU，`unixnu.lock` 固定构建时 Git 源。补丁按架构、SoC、OS、设备分层，保留原 arm64 archives 与组件 patch 规则。当前仅选 `ArmDTPlatform`、`ArmCpu`、`SoftwareAES`、`XnuPrelink` 和 `DarwinBoot`；未引入其他手机专属组件。

| 阶段 | 当前策略 / 必要证据 |
| --- | --- |
| SM8650 → UEFI | 暂无经核验的板级 Mu-Silicium / BootShim 实现。先核对匹配原厂固件及交接协议；不能从通用 EFI 输出推出板级可启动性。 |
| UEFI → Payload / DarwinBoot | `ShennongProbe.efi` 仅输出当前核运行级别、寄存器和 counter 实测字段。依赖 UEFI ConOut，部分 `MRS` 可能 trap；只在 EL2 读 HCR_EL2。没有内核交接。 |
| FDT → ADT | 主线 DTSI 数值是静态输入；没有可信 DRAM 和 counter 时必须拒绝生成。需要保留内存、UEFI memory map、PSCI conduit 和真实交接证据。 |
| 目标 XNU | iPadOS `17.7.11` / `21H461`（`iPad7,1` / `j120ap`）；XNU `10063.141.1`，源码 `d8b80295118ef25ac3a784134bcf95cd8e88109f`。目前只供 ARM64 主机工作，未验证 KernelCache 与 ABI 的实机兼容性。 |
| ARM64e 与运行时 | Android 概报 `paca/pacg` 不证明所有核、固件 trap/key 配置、XNU 16 KiB 页表或 Apple 用户态 ABI 正常；不修改 Android 以测试。 |
| XNU → UFS / 根卷 / iOS | 时钟、DMA、SMMU、根卷策略和 APFS 都未验收。Android 仍是当前系统，userdata 不预留给本工程。 |
