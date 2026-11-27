# 硬件与资源证据

## 实机只读 Android 基线

| 项 | 观察 |
| --- | --- |
| 设备与系统 | Xiaomi 14 Pro `23116PN5BC` / `shennong` / `pineapple`；原厂 Android 16、API 36、`OS3.0.310.0.WNBCNXM` |
| Fingerprint | `Xiaomi/shennong/shennong:16/BP2A.250605.031.A3/OS3.0.310.0.WNBCNXM:user/release-keys` |
| 启动与验证状态 | Android 报槽 `_b`、`flash_locked=0`、`vbmeta=unlocked`、AVB `orange`、verity `enforcing`。尚未在 Bootloader Fastboot 核验。 |
| SoC、CPU | SoC ID 557 / revision 2.0；在线 CPU 0–7，Android 拓扑簇 `0-1,2-4,5-6,7`；Android 使用 4 KiB 页、报告 `paca/pacg`。非 UEFI/XNU 实测。 |
| 存储 | by-name 映射 `userdata → sda33`、`super → sda32`，`/data` 为 F2FS `dm-54`。不是 GPT 几何信息，不能推断 Data 内容。 |

已验证单设备 ADB 采集器；Fastboot 尝试时无枚举。公开文档仅保留白名单字段，原始日志不入库。

## 固件和 DTS 交叉核对

- [MiCode shennong-u-oss 固定 DTSI](https://github.com/MiCode/kernel_devicetree/blob/d28b3972becd282c19d9d5b1bbd4ece3c6ad3989/qcom/pineapple.dtsi)，SHA-256 `1468c2f0bc25101e7ce1caefc2fdd766c04160ceb011538679e8f1cf1a734f2a`；[主线 Linux SM8650 DTSI](https://github.com/torvalds/linux/blob/038d61fd642278bab63ee8ef722c50d10ab01e8f/arch/arm64/boot/dts/qcom/sm8650.dtsi)。它们支持 GICD `0x17100000`、GICR `0x17180000`、stride `0x40000`、UFS SPI 265 和 SID `0x60`；不证明 UEFI 中的权限、时钟、映射或首次启动状态。
- 第四个 timer PPI 在厂商 DTSI 为 12、在主线 DTSI 为 10；当前树仅转录主线值。厂商 DTSI 的 19.2 MHz 不是 `CNTFRQ_EL0` 交接实测；厂商 RAM 为占位。板树不包含 RAM 和 `timebase-frequency`。UFS、PHY、SMMU 都 disabled。
- 小米 CDN 上标称 `OS3.0.310.0.WNBCNXM` 的全量 OTA 候选长 6,609,642,418 字节。仅取头尾 Range，核对 ZIP64 目录与 metadata CRC；得 `pre-device=shennong`、`post-sdk-level=36`、`ota-type=AB`。`post-build-incremental=16OS3.1.261010.094752843.QCPECN.S` 与实机公开字串不同。尚无厂商映射、完整签名或分区哈希，不能判定匹配或不匹配。Fastboot TGZ 同为未验证候选。
- 待收集：可信板级 DTB/DTBO 和 reserved-memory、运行时 UEFI 内存地图、PSCI/EL/counter/各核 PAC 能力、UFS 时钟/供电/PHY/DMA 所有权、GPT 容量以及显示/触控/USB/网络/音频器件身份。不要用 SM8550 或其他 SM8650 设备代填。
