# 架构与选型

Format 2：板级设置在 `board.toml`，`feeds.toml` 将本地 `soc/sm8650/` 解析为 SoC profile；外部源码入口 `upstream.rev` 固定 UniXNU，`unixnu.lock` 固定构建时 Git 源。补丁按架构、SoC、OS、设备分层，保留原 arm64 archives 与组件 patch 规则。当前仅选 `ArmDTPlatform`、`ArmCpu`、`SoftwareAES`、`XnuPrelink` 和 `DarwinBoot`；未引入其他手机专属组件。

| 阶段 | 当前策略 / 必要证据 |
| --- | --- |
| SM8650 → UEFI | [H1 实机记录](h1-fastboot.md)覆盖板级 SEC、DXE、GOP 和 BDS；不能据此认定正式负载卷可用。 |
| UEFI → Payload / DarwinBoot | 独立 `ShennongProbe.efi` 不交接内核。[对照启动链](bringup.md)已分别验证 RAM 菜单与 21H461 DarwinBoot 交接；24A446 正常 Payload 尚未生成。 |
| FDT → ADT | 主线 DTSI 数值是静态输入；没有可信 DRAM 和 counter 时必须拒绝生成。需要保留内存、UEFI memory map、PSCI conduit 和真实交接证据。 |
| 正式路线 | iPhone17,1 iOS 27.0.1 / 24A446。显式选择 [ARM64e Profile](../profiles/os/ios-27.0.1-24A446-iphone16pro/profile.toml)，源码兼容基线 XNU `12377.121.6` / `ac9718fb1af618d5ce8678d0dc6e8a58f252216f`。源码 Mach-O 只是[严格预链接输入](engineering-state.md#正式-arm64e-构建与验收)。 |
| 默认对照 | `board.toml` 与 `unixnu.lock` 保留 iPadOS `17.7.11` / `21H461`（`iPad7,1` / `j120ap`），ARM64 XNU `10063.141.1` / `d8b80295118ef25ac3a784134bcf95cd8e88109f`。历史启动证据不外推至正式线。 |
| ARM64e 与运行时 | Android 概报 `paca/pacg` 不证明所有核、固件 trap/key 配置、XNU 16 KiB 页表或 Apple 用户态 ABI 正常；不修改 Android 以测试。 |
| XNU → UFS / 根卷 / iOS | 时钟、DMA、SMMU、根卷策略和 APFS 都未验收。Android 仍是当前系统，userdata 不预留给本工程。 |
