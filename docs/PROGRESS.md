# UniXNU-shennong 进度

## 当前接力点（2026-12-14，北京时间）

<!-- porting:begin -->

Xiaomi 14 Pro 23116PN5BC &#124; iPhone17,1 iOS 27.0.1 (24A446, ARM64e) &#124; 2026-12-14: L3 strict prelink blocked. Main build c85e8b9: 5 unresolved sites. Draft PR #102 build 089bc2e: 4 Image4_V2 sites. No production Fileset, Payload or device boot. 21H461 boot results are controls only.

## 子系统进度

点领域查看配置、步骤、修复和原始证据。Host / Device 为历史记录条数，包含失败和对照，不能当作通过次数。

| 领域 | 记录等级 | Host / Device | 当前范围 | 下一步 |
| --- | --- | --- | --- | --- |
| [configuration](../porting.toml#L9) | `host-verified` | 51 / 0 | Default-profile CI checks 21H461 resolution. ARM64e production results require a separate macOS run. | Compare the published source revision and default profile with main after the next successful upstream catalog run. |
| [firmware](../porting.toml#L382) | `host-verified` | 66 / 81 | UEFI SEC, DXE, GOP, RAM menu and 21H461 DarwinBoot handoff were observed separately. No normal 24A446 payload boot. | After strict packaging, check the normal xnu menu entry, volume visibility and handoff on shennong. |
| [cpu](../porting.toml#L1425) | `host-verified` | 6 / 7 | Host IPI and draft sleep tests only. Timer IRQ, GIC delivery, PSCI, secondary resume and per-core PAC remain unverified for 24A446. | Validate timer delivery and PSCI on the qualified production image before enabling suspend. |
| [memory](../porting.toml#L1530) | `host-verified` | 52 / 44 | 21H461 diagnostic page tables are not proof of 24A446 DRAM, DMA or SMMU ownership. | Verify actual initrd placement against live DRAM banks and reservations before enabling wider mappings. |
| [storage](../porting.toml#L2216) | `planned` | 0 / 0 | No 24A446 UFS, APFS mount or authenticated root evidence | Confirm fresh read-only storage metadata and ownership before enabling any native storage path. |
| [display](../porting.toml#L2239) | `device-verified` | 7 / 11 | Device verification covers retained splash and diagnostic GOP on the control route only. Native panel, GPU and production console are unverified. | Compare framebuffer handoff and text output on the first qualified 24A446 image. |
| [input](../porting.toml#L2378) | `planned` | 0 / 0 | No touch or IOKit input verification | Match the applied stock overlay and confirm touch-controller variants |
| [gpu](../porting.toml#L2395) | `planned` | 0 / 0 | No GPU firmware load, command execution or rendering | Establish board-specific GPU, memory and firmware requirements |
| [network](../porting.toml#L2409) | `planned` | 0 / 0 | No network device test | Identify board connectivity variants from vendor sources |
| [audio](../porting.toml#L2423) | `planned` | 0 / 0 | No board audio test | Identify codec and audio DSP firmware requirements |
| [power](../porting.toml#L2437) | `planned` | 0 / 0 | No power or USB bring-up | Compare board DTBO regulators and platform clocks with vendor sources |
| [packaging](../porting.toml#L2451) | `host-verified` | 79 / 28 | Only host packaging fixtures and earlier diagnostic packages exist. No production 24A446 Fileset or Payload. | Require zero missing sites, an emitted Fileset and matching DarwinBoot readback before assembling the production image. |
| [diagnostics](../porting.toml#L3214) | `device-verified` | 39 / 45 | Control SEC/DXE screen markers and 21H461 console mapping only. No 24A446 serial log or kernel-entry result. | Capture the first visible failure with image digest, firmware and source revision during the next full boot. |
| [ios27-iphone-userland](../porting.toml#L3816) | `host-verified` | 43 / 0 | Host verification covers profile resolution, source compilation, link and entry audit only. No formal 24A446 device candidate, authenticated root or launchd. | Obtain authoritative Image4_V2 request and error contracts and evidence of a compatible SM8650 policy provider before another production build. |
| [cellular](../porting.toml#L4131) | `planned` | 0 / 0 | No modem, SIM or packet-path validation. P2 deferred. | After P0/P1, identify shennong-specific modem dependencies from public board sources. |

<!-- porting:end -->

## 修复与接力

- **主线。** [记录体系提交 `ee57f5d`](https://github.com/YX2748198202-lab/UniXNU-shennong/commit/ee57f5d65f46f01651eea1a3fd56f40ff42d6367) 已在远端 `main` 核验；主线源自 PR #101 合入 `e975ab4c9feffb0d5b0eed266cf0697e0cf2d7be`。watchdog、IPI、Image4 存储和平台 RPC 依次复验，未解析引用 8 → 7 → 6 → 5。[源码、环境和哈希](engineering-state.md#正式-arm64e-构建与验收)
- **独立实验。** [草稿 #102](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/102) 已核对远端 `37fad16328809f6ea2efd23325ac495514e3418b`。实际构建源码为 `089bc2e`，不是分支头。休眠引用消失后暴露复位时间依赖，修正后只余四个 Image4_V2 入口。未合入本交付，不等于硬件唤醒成功。
- **下一步。** 取得四项请求的接口、失败语义和可执行同等验证的后端依据。无新依据不重复构建。正式线无可启动镜像；最近的 [21H461 对照结果](engineering-state.md#历史证据的范围)不计入验收。
- **同步。** [记录维护与官网快照](engineering-state.md#记录维护与发布)分别跟踪主线、草稿和官网。下方为逐日历史，旧的下一步只适用于当时的提交。

## 2026-12-13 及此前的主机构建记录

- **预链接 roots 已配置化（`62b3c129`，L3 主机构建复验）。** `scripts/check-iphone-prelink.py` 不再维护独立的 roots 常量，四个 production roots 现在来自固定 `profiles/os/ios-27.0.1-24A446-iphone16pro/profile.toml` 的 `[kernel.prelink].roots`，预链接摘要也记录实际 roots。重复或空 roots 会被拒绝。该改动改善构建血缘和审计，不减少 unresolved，不生成候选，也没有进行真机测试。`scripts/check-host.sh` 在固定 UniXNU commit `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2` 上通过 14 个 Porting Record 领域和 50 项测试；本轮 roots 单测均通过，`git diff --check` 通过。

- **正式 production 预链接复验（Run `49090983778`，2026-12-13，北京时间）。** 提交 `62b3c129d2849789c90b6112f5fa3b744445b366` 的 macOS Runner 完成 ARM64e 源码构建和入口审核。预链接摘要确认四个 roots 来自 Profile，闭包 22 项，初始未解析 146 项，经过已有安全映射后仍为 9 项，`candidate_written=false`、`runtime_qualified=false`。源码输入 SHA-256 为 `7b8862d7d368c25196d29323b6e9d1263e0242a7b9c376ebe2cde273149e7596`，reference SHA-256 为 `311f032e973ec06908a45e37b38735afee6d233574be485d8258795584326e4c`。失败退出码为 1，正式 `kernel.macho`、Payload 和真机测试仍不存在。

- **严格预链接诊断工件已留存（Run `49093003902`，2026-12-13，北京时间）。** 提交 `2da65a23e19e07a0a9056be69dc320f97fb15d82` 的 macOS Runner 完成源码构建和入口审核，严格预链接退出 1，诊断工件 `16668031826` 已上传。Runner 日志中列出四个 Profile roots。下载回读确认 `kernel.json` 有 146 处未解析引用，`kernel.reviewed.json` 剩 9 处，两份报告的闭包均为 22 项且 `candidate_written=false`、`runtime_qualified=false`。审核后的目标为 AppleARMPlatform 3 个函数、AppleARMWatchdogTimer 1 个数据目标、Image4 4 个函数和 AppleImage4 1 个函数。已核对 ZIP 只有两份报告和两份映射表。后续公开 CI 仅上传指定报告和清单。两轮构建的最终未解析集合相同。下一次 production 构建须有经证据验证的新实现或输入变化。

- **Kernel Entry 工件可追溯性已补齐。** PR #100 源分支提交 `bb9cb803fe43fa8360d342a740f02a16a77b7551` 已由 macOS Runner `49079630773` 验证 `kernel-entry` 模式生成 `manifest.json` 并上传工件，记录 XNU、UniXNU、OS Profile、KernelCache 来源、候选 SHA-256、入口、初始 TCR、页表粒度及 `runtime_qualified=false`、`device_tested=false`。Python 标准库单元测试 11 项中 5 项通过、6 项因本机没有固定上游夹具而跳过，差异检查通过。工件中的源代码 Kernel Entry 为 25,724,808 字节，SHA-256 `45cb5f9112ae82048e280d7ce51b85aa7592876737a6f0ddc8f4f2dfd23318f7`。Runner 的封存清单和上传步骤均通过。该成果只改善构建追溯，不生成正式生产内核，不改变严格预链接阻塞，也没有新增真机验收。

- **PMGR 主机复验通过，严格预链接 11 → 9。** [macOS 48834869272](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48834869272) 完成源码编译、链接与入口审核，两个 XNU 供电请求原生入口均通过，剩余 8 个函数入口与 1 项数据引用。严格预链接退出 1，未输出正式候选；本路线真机仍为 0 次。预链接与 watchdog 证据已连续合入 `main`。PR #96 的远端合并提交为 `72d2641d1994ebad9eec371c7d9f1af87b8e1adb`，PR #98 的远端合并提交为 `f3e4e24e5b3d7fce1d4dc14d1a06b6ee51e3a5c0`，两次均已核对父提交和文件树。

- **12 月 13 日预链接快照。** AppleARMPlatform 3 处、watchdog 数据 1 处、Image4/AppleImage4 5 处。固定供体的直接分支及诊断字符串将 AppleARMPlatform RPC 范围缩小到用户态平台函数分派。公开 XNU 的普通平台函数采用不同参数和转发规则。Image4 的四个目标均到达供体监视器分派，原生后端等价性仍待核验。watchdog 数据目标回读为只读 `__const` 符号，两个链式引用落入 WatchdogTimer 与 ProcessorTrace 的 `__got`，没有可写等价对象。GIC/Apple IPI 回读确认 ArmCpu 使用 DT affinity 生成 GICv3 SGI1R，供体使用 Apple 专用 IPI 系统寄存器，未绑定同名入口。Image4 四个入口归并到供体监视器分派，AppleImage4 存储入口落入 TXM 不支持分支，仍无板级安全后端证据。macOS 48985132410 已完成 ARM64e 原生重编、链接与入口核验，严格预链接仍有 9 项。原生输入只链接普通 XNU 的 Image4 路径，没有 TXM/PPL 符号；普通 XNU trap 会 panic。生产保留四个根，另用独立 `kernel-entry` 构建验证完整源码内核的早期入口。阶段目标不导入供体 Kext，也不验证根卷或用户态。[清单与验证边界](engineering-state.md#24a446-严格预链接阻塞2026-12-12)

- **上一轮 AMFI 构建。** 12 月 9 日 23:51 北京时间，macOS 通过源码编译、链接和入口审核。严格预链接 12 → **11**（10 个函数入口、一项数据目标），依赖闭包仍为 22 项，退出 1。结果为 `candidate_written=false`、`runtime_qualified=false`。正式镜像尚未生成，本路线真机 0 次。 [macOS 48338113764](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48338113764)
- **AMFI 只读分配区。** 首次原生门禁拒绝了绑定。修正区间检查符号后，macOS 核验 `_zone_require_ro` 的只读范围、原生页大小对齐、zone ID 和 panic 路径，以及配套的原生 `_zone_create_ro`。AMFI 使用创建返回的 ID。经 [PR #94](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/94) 交付，验证提交为 `61af1e0c2af12dc4b680e49dcff05d97f2681812`。
- **设备连接。** Windows ADB 已重新识别小米 14 Pro，确认 Android 17 `OS4.0.2.0.XNBCNXM`、B 槽、已启动。普通 shell 读取内存表和 initrd 地址被拒绝。当前 ABL 内存交接及新引导包的 initrd 地址仍为 UNKNOWN。
- **历史真机范围。** 旧 `24A446` 混合内核做过启动尝试，未证明完整启动。`21H461` 是带停点的 iPadOS 源码对照，最后确认 `arm_vm_init` 与 `PE_create_console` 返回。
- **基线与交付。** [PR #80](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/80) 合入记录为 `b360502ca77e484563a5e7b404be056e1ef392f9`。本轮 [PR #82](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/82) 同时包含 [PR #81](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/81) 的已验证连续时钟提交。[构建及同步记录](engineering-state.md#iphone-24a446-正式内核接力)
- **板级 FD（L3 固件构建）。** 正常菜单、注册驱动、只读 RAM Disk、FAT 和 DarwinBoot 已集成。两次隔离复建字节一致，最终 FD 的 SEC 入口、内层模块、EFI 入口及 RAM 变量配置已回读。板级 FD 字节数为 8,388,608，SHA-256 `67dad08d72a6b6d05dea321e158244680bba0d9ff612db723d91866929c401d5`。[构建与回读](engineering-state.md#板级-fd-集成与回读2026-12-08)
- **正式封装入口（L4 主机子项）。** 板级 FD、匹配 OS4 DTB 和带 48 MiB FAT 的 Android v0 包两次回读一致。实际运行的正式入口要求严格 fileset 和固定 DarwinBoot 解析器通过。已加入独立板级 ADT 回读校验：即使 FAT 和构建报告同时用了错误 ADT，也会被拒绝。取证夹具只含测试字节。PR #99 的双重归属证据已补齐，按 PR 基线复验 14 个领域、46 项测试通过。PR #99 已合入 `main`，合入提交为 `7c5ac4660c2bf180706c77db6de15956e33b08f5`，远端父提交与文件树已核验。 [构建和回读](engineering-state.md#正式-android-v0-封装入口2026-12-08)
- **连续时钟链接。** 首次构建因供体摘要录入错误退出 2。修正后 macOS 验证 23 个原生函数绑定，闭合三处认证导入。连续计时和休眠行为仍待实机验证。
- **APFS/LIFS 挂载状态。** macOS 验证两个新增原生入口，审核函数总数为 25，闭合两处剩余引用。文件系统挂载待实机验证。
- **OS4 ADT 交接（L1/L4 主机子项）。** 板级 DTS 使用 `OS4.0.2.0.XNBCNXM` `xbl_config.img` `0x1367c` 中有来源的 256 MiB `Kernel` 窗口 `[0xa8000000, 0xb8000000)`，并采用实机 `CNTFRQ_EL0=19,200,000 Hz`。iPhone Profile 启用 64 个 DarwinBoot 排除区间槽与 loader-inputs 记录。`scripts/build-shennong-iphone-adt.py` 生成 13,948 字节 ADT，DTB SHA-256 `ebc5be56…`；41 项主机测试通过。该结果不证明实际 initrd 位置或真机启动。
- **第三批已验收。** 扩展研究模式状态、两个保留 PPL 页 KPI、IOService resource 发布、vnode 授权、OS version 缓存和 RW lock 初始化均通过原生入口和供体摘要核对。预链接输入 SHA-256 `ba79d445…`，封印 XNU SHA-256 `e31cbd0c…`。本轮实际为 35 → 27 处、25 个唯一目标；预期中的 28 处没有发生，以实测 27 处为准。
- **Runner 记录。** 旧批次的 Runner `48128095375` 在排队约 15 分钟后被取消，`runner_id=0`、无步骤，不计入验证。新分支的 `48131632470` 已完成真实构建并给出上述结果。
- **第四批已验收。** `405bc95` 加入的 `kdp_register_callout`、`ml_stack_remaining`、`throttle_lowpri_window`、`proc_pid` 和 `proc_name` 全部通过原生入口匹配。预链接输入 SHA-256 `0b78117c…`，封印 XNU SHA-256 `b48fbae0…`。实测从 27 处降至 20 处、20 个唯一目标；Apple IPI 的 `ml_cpu_signal` 保持不绑定。
- **ABI 复核纠正。** `98fca23` 的两个 `IOReporter` 绑定已从清单移除。供体把第三个参数当索引，公开实现把它当操作枚举。PR #87 的 `IOService::startCandidate` 同样驳回，供体读取六个参数寄存器并进行 RPC，公开接口只接收 `this` 和一个参数。18 和 17 处结果保留为实验记录。下一步按同一供体的消费方类型、参数与调用语义确认目标身份，再提交新绑定。[ABI 证据](engineering-state.md#iphone-24a446-正式内核接力)
- **同步。** ABI 纠错提交 `0720007b62f8398055e2bbce4f903ac746c02d42` 已经 PR #88 合入 `main`，远端 SHA 为 `aa3fa29c469b2f1e88c98d182080f74150073204`。已核对交付树一致，Porting Record、Ubuntu 和 macOS 主机 CI 通过。
- **中断控制器绑定。** `a63d579` 的两个目标经公开 XNU 实现、固定供体和原生认证虚表槽交叉核验。macOS 报告 80 个原生入口匹配，`unavailable_function_bindings={}`。下一项从剩余 APFS 引用入手核对调用方和被调函数语义。
- **APFS 四处引用已闭合（L3 主机子项）。** 供体门禁通过 84 个函数、15 个认证导入和 7 个认证方法槽；decmpfs 释放通过原生分配入口配对检查。下一项核验剩余 APFS 诊断调用与板级计时器上的原生 `ktriage_record`。 [PR #90](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/90)
- **APFS 引用已全部闭合（L3 主机子项）。** PR #90 已合入 `main` `62b7e6c`；[PR #91](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/91) 的 `_ktriage_record` 通过原生匹配，APFS 从未解析列表消失。下一项核验 AMFI 的原生 zone 释放入口；不改签名或认证策略。
- **APFS 交付与 AMFI 复验。** PR #91 已合入 `main` `9870a400178aaaf02d9e2101a5837b8dd940e016`，远端文件树与交付头 `3386d57` 一致。PR #92 的原生 `_zfree` 绑定通过 macOS 复验。下一项核对 `zone_require_ro` 的 AMFI zone ID 和原生 4 KiB 校验，以及 Apple IPI 与 GIC 路由的对应关系；不削弱校验。
- **AMFI 交付。** PR #92 已合入 `main` `7bdeb4b5157a6b3ccc98a1d4bfb5666f99a75bf0`，已核对交付提交 `d41254f` 和文件树。严格预链接余 12 项。
- **正式封装边界检查（L4 主机子项）。** 正式 shim 在进入板级 FD 前检查 ABL FDT 里的 initrd 起止；范围须处于已有映射窗口内，与 FDT 不重叠，且长度等于包内 FAT。旧无 Payload shim 字节不变。两次夹具封装与独立回读通过，不代表已经测得实际装载地址。
- **后续。** 核对剩余 AppleARMPlatform、watchdog 和 Image4 的板级依赖。严格 fileset 生成后，以同一内核摘要贯穿 DarwinBoot 回读、ADT、只读 FAT 和 Android v0。实际 initrd 运行范围仍为 UNKNOWN。
- **剩余封装边界。** 内存 ADT 阻塞已解除；仍缺严格预链接成品和实际断言的 initrd 区间。板级 FD 与 DarwinBoot 的 256 MiB excluded-ranges 路径尚未在真机组合验证。
- **验证边界。** 新增严格发射后的 DarwinBoot 回读已通过正反主机夹具，但本轮未发射成功，未触发目标内核回读，不视为装载验证。

## 21H461 对照记录（2026-12-06，北京时间）

- **当前实机边界（H3/L7）。** `8d39b1e6` 的整屏照片从左到右显示品红、青、白。对照成品确认 TTBR1 切换后旧 TTBR0 的 GOP 写入仍可用，且原生 `arm_vm_init` 与 `PE_create_console` 均已返回，新映射成功写入同一帧缓冲。照片可见区域未见 `SHENNONG XNU BSD ENTRY`，首个后续故障仍为 UNKNOWN。20:52:53 只读 ADB 确认恢复原厂 Android 17 `OS4.0.2.0.XNBCNXM`、B 槽，`sys.boot_completed=1`。 [构建、回读与实机证据](engineering-state.md#源码-xnu-页表与控制台交接候选2026-12-06北京时间)

- **对照构建。** 21H461 预链接已产出 51,396,608 字节的实验 Mach-O。报告标记 `loadable=false`、`abi_qualified=false`、`runtime_qualified=false`、`instruction_relocation_complete=false`。正式内核和正常 Payload 仍待验收。 该预链接产物未上机。

- **下一步。** 沿同一连续源码内核核对 `PE_init_printf(FALSE)`、视频文字启用和 `kPEAcquireScreen`。用已验证的映射区分文字通道未启用与执行停点，并保留 I/O Kit 返回、BSD 入口和根 I/O 前停点。正式预链接独立验证。

- **已同步。** [PR #68](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/68) 合入交付提交 `01bfdef62dd0ebb38854e7bbc291bec8c1bc82a7`。已核验远端 `main` 为 `f2cb71c397d5c4f9bf490b9d0458a84b1d962b27`，包含交付提交且文件树一致。14 个 Porting Record 领域、28 项主机回归和 Ubuntu/macOS CI 通过；官网快照未随本次 GitHub 合入更新。

- **源码 XNU 入口通过 `boot_args` 检查（H3/L7）。** 北京时间 2026-12-06 01:36:05，候选 `298e6cee` 的 Fastboot 下载和启动均返回 OKAY，退出 0。操作者看到黄带里有白色。成品在关闭加载器 MMU 并通过 `boot_args` 检查后绘制白色，下一条分支进入 `start_first_cpu`。尚未观察到该函数内的执行进度或 BSD 入口。01:40:27 只读 ADB 确认原厂 Android 17 `OS4.0.2.0.XNBCNXM`、B 槽与启动完成。下一步检查启动核初始页表及高虚址 `arm_init`。 [构建与实机记录](engineering-state.md#源码-xnu-入口定位2026-12-06北京时间)

- **`e5a45729` 在真机重复确认 XNU 入口（H3/L7）。** 北京时间 01:59:18，已授权的 Fastboot 下载与启动均 OKAY，退出 0。操作者确认白带，三条 8 KiB 色带无法判读。低异常向量、启动页表、内核 MMU 重启和 BSD 入口仍待确认。02:19:30 已通过只读 ADB 核验恢复原厂 Android 17、B 槽。 [构建与判读](engineering-state.md#源码-xnu-启动页表与-gop-交接候选2026-12-06北京时间)

- **源码内核已重建。** 21H461 ARM64 XNU 已从源码重编并重新链接（L3）。链接记录与符号表确认移除了造成真机异常的 SoftwareAES 原厂依赖。封印内核为 18,552,056 字节，SHA-256 `a24a890d679c4c428b1401ee6de08dd77f27c8009a1cc076ddf4d7a8301da113`。这份基础内核用于派生板级候选。 板级候选的实测见上。

- **真机已定位 `postModLoad` 父类链异常（H3/L7）。** 北京时间 2026-12-04 23:14，候选 `0d1c4b69` 的屏幕照片定位到 `OSMetaClass::postModLoad` 父类链读取异常。故障地址对应镜像未装载的 `IOAESAccelerator::gMetaClass + 0x10`。I/O Kit 返回、BSD 入口和根设备停点均待验收。 23:18:16 已确认恢复原厂 Android 17 / B 槽。证据对应候选提交 `e7cf9b3b5442bd4ac34d783fd6c20443158a6838` 和 PR #60，远端 `main` 已核验为 `bd7317534a8915cc1782a824e77db2a2cc6ff7e8`。源码 CoreCrypto 重建结果见上。 [寄存器和装载证据](engineering-state.md#h3-原生-fatal-异常帧候选2026-12-04)

- **同步异常与 panic 的实机证据已上 GitHub。** [PR #59](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/59) 合入交付提交 `20651d643d70f7319ba9b163e33e752363ed5c94`，远端 `main` 为 `f00c2a17e219fc5a3981346c06b1d83cd0dcfe63`，祖先关系及交付树一致。Porting Record、Ubuntu 和 macOS 的检查已通过。

- **连续 XNU 捕获同步异常和 panic（H3/L7 检查点）。** 2026-12-04 17:24:05，北京时间，候选 `790f393a8019dc92662a9771992d532b2065e0082b07414579aa74ee1f9ba70b` 临时启动退出 0。原图第 26 行第 25、26 格均为亮绿，第 27 行第 2–5 格有数值图案。I/O Kit 返回、BSD 入口及根 I/O 前停点均未观察到。近照最符合 `panic_with_thread_kernel_state` 调用 `panic` 的返回地址，串色和异常状态可能被覆盖，首故障 PC 仍为 UNKNOWN。17:36:35 只读 ADB 确认 Android 17 / B 槽已恢复。下一候选优先从原生异常保存帧捕获首故障，保留连续启动和根 I/O 停点。 [构建与判读](engineering-state.md#h3-连续内核异常取证候选2026-12-04)

- **连续内核实测记录已同步。** [PR #58](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/58) 合入交付提交 `0eebb50ac872ec279edac5e7cbfa88c6440c6881`。已核验 GitHub `main` 为 `5bad3a8d7c2ce617e60a949577ec19ac8e697320`，包含该提交且树一致。Porting Record、Ubuntu 和 macOS 的检查均有通过结果。

- **连续内核在真机执行到元类扫描（H3/L7 检查点）。** 2026-12-04 北京时间 16:36:53，候选 `6b81ea7d` 临时启动退出 0。原图第 27 行前三格均有数据，确认已读取非零类数，至少一次到达数组读取前和递增前。图像色串扰使精确计数及索引仍为 UNKNOWN。第 26 行全暗，第 25 行第 23、26 格暗。扫描退出、首次解锁、类注册、I/O Kit 返回及 BSD 入口均未观察到。16:42 只读 ADB 确认原厂 Android 17 / B 槽启动完成。官方 Bring-up 仍在第 5 阶段 Kernel Entry。下一项检查固定内核的类指针、字典查找和父类链边界。 [构建与真机证据](engineering-state.md#h3-连续内核-bsd-候选2026-12-04)

- **逐次扫描真机证据已同步。** [PR #57](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/57) 将交付提交 `26445db2cdfa3213f60994beb25a401fe89827a7` 合入 `main`。`git ls-remote` 复核远端为 `b3e4e886edd572764b1c7c48df1f1793d6747ec1`，交付提交为其祖先且两棵树一致。Porting Record、Ubuntu 和 macOS CI 各有成功结果。

- **真机确认元类重名扫描到达索引 8 或更高（H3/L7 检查点）。** 镜像 `1825b2378ec68836d65e8c09ba8ee853ddc3092ef93012dc020527e33d20b2f9`，北京时间 02:26:33 临时启动退出 0。照片确认进入索引 8 及以上的共用格，且至少一次到达索引递增前。最高索引和最后停止点为 UNKNOWN。扫描退出、首次解锁、类注册、I/O Kit 返回、BSD 入口和原厂 Android 恢复待确认。 [构建与实测](engineering-state.md#h3-postmodload-逐次扫描候选2026-12-04)

- **父类链实机证据已同步。** [PR #56](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/56) 已将交付提交 `a2c1c24e2d3fdf155e8d374539ae072b5b1ed48c` 合入默认分支 `main`。`git ls-remote` 复核远端为 `8dac6986e715dfb113d50ae3ef0ee653a6f6a5b3`，且该交付提交是其祖先、两棵交付树一致。

- **真机验证至少一次元类父类链遍历（H3/L7 检查点）。** 镜像 20441c5271d9031bbbe70b383635ff492272ff66b8af93907a9f9ee1ddca422c。在同一次启动中区分类名查找、重名分支、父类链、解锁和第二次取锁，保留类注册、I/O Kit 返回与 BSD 入口。北京时间 01:46:20 临时启动退出 0。原图第 26 行第 4–7、10–11 格亮绿，确认至少一次类名查找返回并完成父类链遍历。首次解锁、类注册、I/O Kit 返回与 BSD 入口未观察到。01:52:40 只读 ADB 确认恢复原厂 Android 17 / A 槽。下一项是区分最深层级写入和后续迭代，保留至 BSD 入口的原生路径。 [构建与判读](engineering-state.md#h3-postmodload-重名检查候选2026-12-04)

- **postModLoad 实机证据已同步。** [PR #55](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/55) 合入交付提交 536993f2e52386f6ff879fdf12a8deb34eb9908f。已核验远端 main 04e9c8489649696527e942bcd33447f365ecba67 包含该提交，且交付树一致。Porting Record、Ubuntu 与 macOS CI 各有成功结果。

- **真机到达 postModLoad 重名检查（H3/L7 检查点）。** 北京时间 01:02:45，候选 47a23697 的 Fastboot 下载和启动均返回 OKAY，退出 0。原图第 26 行第 4–13 格亮绿，确认原生元类字典初始化、内核 kext 查找和首次取锁返回。第 14–23 格暗，类注册返回、I/O Kit 返回与 BSD 入口待验证。01:11:09 只读 ADB 确认恢复原厂 Android 17 / A 槽。下一项是分辨首次重名查找、父类链遍历、首次解锁和第二次取锁，保留至 BSD 入口的原生路径。 [构建与判读](engineering-state.md#h3-postmodload-连续启动候选2026-12-04)

- **libkern 实机证据已同步。** [PR #54](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/54) 合入交付提交 86dbaef96a902a50fc1b6c09076f0a851c06e46d。远端 main 356bb0c5fe12b037d993fd8f1ad3c788b5fd7955 已核验包含交付提交且树一致。Porting Record、Ubuntu 和 macOS CI 各有成功结果。

- **libkern 连续启动候选通过 L3/L4。** SHA-256 `1d91bb6c714cdcc361075e46d1c0eb3195f064da5deaed1110f76dea03d216e5`。一次启动覆盖元类锁、构造器、注册、C++ runtime 成败，保留 I/O Kit 返回和 BSD 入口。北京时间 00:24 真机确认元类准备通过、至少一个原生构造器返回，并到达 OSMetaClass::postModLoad 调用点（H3/L7）。C++ runtime、I/O Kit 返回与 BSD 入口未观察到。00:28:58 只读 ADB 确认恢复原厂 Android 17 / A 槽。下一版区分注册调用内部与返回，保留至 BSD 入口。 [判读](engineering-state.md#h3-libkern-连续启动候选2026-12-04)

- **IOLibInit 实机证据已同步。** PR #53 合入交付提交 `116fe55e577896ef315216daa0e8970bf109777a`，远端 `main` 为 `1d9da9213be3af1581fe283b8ec10babd069ee25`，已核验包含交付提交且树一致。Porting Record、Ubuntu 与 macOS CI 各有成功结果。

- **I/O Kit 连续启动候选通过 L3/L4。** SHA-256 `61778f953ae8449a6eaef13abdfca818cc89833034b9d4c96edb2c6b7f722c7b`。在同一张镜像里增加 I/O Kit 九个内部标记，沿原生路径继续至 BSD 入口。回读确认 19/21 个 FV 文件字节一致，ADT 仅更新随机种子。候选及回读位于仓库外 `boot-iokit-os4-build.rnWqnGqc`，北京时间 23:45:29 已在 Xiaomi 14 Pro 临时启动，下载和启动均为 OKAY，退出 0。真机确认 PE_init_printf(TRUE) 和 IOLibInit 返回，已到达 OSlibkernInit 调用前。OSlibkernInit 返回、root nub、ConfigureIOKit 和 BSD 入口未观察到。23:52:01 只读 ADB 确认原厂 Android 17 / A 槽恢复。 下一镜像区分元类准备、构造器执行与注册，保留到 BSD 的原生路径。 [判读表](engineering-state.md#h3-i-o-kit-连续启动候选2026-12-03)

- **连续启动至 I/O Kit 调用点已同步。** PR #52 的交付提交为 `8d92a2f58c2ce8f1c76db5aa7ec3650224320067`。远端 `main` 为 `dc5de002d50330d366421128370b9bb42967a520`，已核验包含交付提交且树一致。合并时 Porting Record 与 Ubuntu CI 已通过。

- **连续启动候选通过 L3/L4 回读（2026-12-03 21:26，北京时间）。** 候选 `cb6821cc` 在阶段 13 验收后恢复原生内核路径，一次覆盖启动线程切换、I/O Kit 与 BSD 调用入口。22:44:38 临时启动退出 0。原图第 25 行第 18–22 格为绿、第 23–26 格为暗，确认 machine_init 返回、进入 kernel_bootstrap_thread 并到达 PE_init_iokit 调用点。I/O Kit 返回未观察到，帧缓冲绘制失败仍是可能原因。22:50 只读 ADB 确认原厂 Android 17 / A 槽已恢复。当前为官方 Bring-up 第 5 阶段（内核入口），项目 H3/L7。下一镜像细分 I/O Kit 并继续运行至 BSD 入口。 [候选证据与判读](engineering-state.md#h3-连续启动至-bsd-入口候选2026-12-03)

- **Mach IPC 已同步至 GitHub `main`。** PR #51 合入交付提交 `070676577851b6932f3e2fc0be1b06500c23b804`。已核验远端 `4df511c76cf1f6d9ebe72c6df826e0959453466e` 包含交付提交且树一致。Porting Record、Ubuntu 和 macOS CI 已通过。

- **原生 Mach IPC 调度真机通过（H3/L7 检查点）。** 2026-12-03 21:01（北京时间），候选 8213e363 的原图第 25 行 32 格全绿、第 26 行前 23 格全绿。第 25 行第 18 格确认 37 个 Mach IPC 回调执行完毕且 startup_phase == 13，控制台、stackshot、调度器和 MAC 策略初始化均已返回。21:05:05 只读 ADB 确认恢复原厂 Android 17。下一镜像合并验证启动线程切换、I/O Kit 与进入 BSD 前的内核初始化。 [构建与实机证据](engineering-state.md#h3-mach-ipc-合并候选2026-12-03)

- **原生 OSLOG 调度真机通过（H3/L7 检查点）。** 2026-12-03 20:34（北京时间），候选 `65504d43` 临时启动的下载与 Booting 均为 OKAY。原图底行第 4–11 格全绿；第 6 格确认 OSLOG 调度返回且 `startup_phase == 12`。20:39:31 只读 ADB 确认恢复原厂 Android 17。仍处于官方 Bring-up 第 5 阶段（内核入口）。下一项：保留阶段 12 作为对照，合并验证控制台、stackshot、调度器及 Mach IPC 启动调度；完整内核初始化、UFS 和根卷未验收。 [构建与实机证据](engineering-state.md#h3-kernel_bootstrap-至-oslog-候选2026-12-03)

- **OSLOG 节点已同步到 GitHub main。** PR #50 合入交付提交 4adad22981d98977c9b36c8602a3d661dc12e2b2。远端 6a663e8e23648ed2715f8cbb6045aab6ebf0d2dd 已核验包含交付提交且树一致。Porting Record、Ubuntu 与 macOS CI 均通过。

- **ZALLOC 与 `vm_mem_bootstrap` 均在真机返回（H3/L7 检查点）。** 12 月 3 日 20:00，预算候选 `5f167622` 的 Fastboot 下载及启动均为 OKAY。原图确认蓝带下方出现青、绿细带，阶段读回值为 7。旧的区数断言格未点亮。20:05 只读 ADB 确认恢复原厂 Android 17。 [实机记录](engineering-state.md#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **VM 返回节点已同步到 GitHub `main`。** PR #49 合入交付提交 `4ea330aae36fc763244636f29c5f132e1cfb5603`。已核验远端 `45ddee3769768db16c75ef7980f0a89aee35672b` 包含交付提交且树一致。Porting Record、Ubuntu 和 macOS CI 均通过。

- **栈参数修正在真机生效（H3/L7 检查点）。** 北京时间 23:36，修正版 `45c05151` 的 Fastboot 下载和启动均返回 OKAY，退出 0。原图确认底行第 16 格为绿、第 19 格为品红，说明类型分配至少返回过一次，随后进入原生区数断言。23:40 只读 ADB 确认恢复原厂 Android 17。 [构建与实机证据](engineering-state.md#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **预算候选主机验收（L3/L4）。** 官方 Bring-up 仍在第 5 阶段（内核入口），本项目 H3/L7。主机使用已实测 Mach-O 的固定类型表复算，默认预算 260 时 48 字节类需 34 个区，超过原生上限 32。将诊断候选的 `kt_fixed_zones` 设为 120 后，复算最大值为 13。封装并回读通过，镜像 SHA-256 为 `5f16762241e51c87416db7f26d9f91b303f8a5d75c4d37863decf4c90718f0a8`。本镜像的实机验收见上。 [构建与判读](engineering-state.md#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **栈参数修正已同步。** PR #48 的验证提交 `940fe2b` 已纳入 GitHub `main`，已用 `git ls-remote` 核验默认分支为 `cbdd032cdfa71ed0e5b07f43947630c75d48214e`。

- **固定类型解析真机证据已同步至 GitHub `main`。** PR #47 纳入交付头 `d0f7a484234e9b87be4ee39731c1111a48f1276c`，远端 `main` 已核验为 `370c4f2cc6babe30829dbe18c9bef1995a052b37`，提交树与交付树一致。Porting Record、Ubuntu 与 macOS CI 已通过。

- **固定类型 zone 创建已进入（H3/L7 检查点）。** 北京时间 2026-12-02 22:53，候选 `64cbb3f8` 的 Fastboot 下载和启动均退出 0。照片确认类型解析、排序和迭代器创建返回。底行第 15 格见进入标记，未见返回标记。22:57 只读 ADB 确认回到原厂 Android。下一项区分 zone 策略、创建和分配，并保留外层返回标记。 [实机与构建记录](engineering-state.md#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **kalloc heap 与临时区结果已同步至 GitHub `main`。** PR #46 的交付头为 `95230b235fd1538f36ca4069affd5da187dd6b43`。远端 `main` 已核验为 `13e9353bc1e9ee2e596b8dfc19e1a80dbcb7ff8c`，包含交付头且树一致。首次 CI 缺少 packaging 领域的回读证据，补录后 Porting Record 与 Ubuntu 通过。

- **真机定位到固定大小类型表初始化（H3/L7 检查点）。** 北京时间 2026-12-02 22:34，候选 `6fccb091` 的 Fastboot 下载及启动退出 0。照片确认两个 heap、256 KiB 临时区分配及其取页、分配策略、虚址查找和映射调用均返回。`kalloc_type_view_init_fixed` 已进入，返回标记未观察到。22:36 只读 ADB 确认恢复原厂 Android。 [构建与读图](engineering-state.md#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **ZALLOC 网格诊断已同步至 GitHub `main`。** PR #45 的交付提交为 `b2061bfebc7adeb34f574a2f7d5d2667726b329d`。已核验远端 `main` 为 `8921c3d4db0b13318acb1172c01a6d66407419a1`，包含交付提交且树一致。Porting Record 与 Ubuntu CI 已成功，macOS 检查仍排队。

- **ZALLOC 网格实机定位到 `kalloc_init`（H3/L7 检查点）。** 北京时间 2026-12-02 22:12，候选 `662bdf2d` 的 Fastboot 下载和启动均为 OKAY，退出 0。照片显示首行前六格绿、第七格品红，底行三格全绿。按固定启动表，首六个回调返回，`kalloc_init` 已进入但返回未观察到。三个 zone 元数据调用均返回。下一项定位 `kalloc_init` 内部调用。

- **ZALLOC 网格候选封装并回读通过（L3/L4）。** ZALLOC 回调网格版 SHA-256 `662bdf2d28fda22d57fee6fc6d9488f51ac4fa38216b19b86b3444e99d1bdf58`。一次全屏照片覆盖原生回调进入与返回、三个 zone 元数据调用，以及 ZALLOC 与 VM 调用者返回标记。主机已读回 Android v0、两层 FV、Mach-O、ADT 和五处插桩。本轮照片判读见上。 [镜像与看图方法](engineering-state.md#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **合并诊断已确认到达 ZALLOC 调用前（H3/L7 检查点）。** 北京时间 2026-12-02 17:30，照片显示蓝带下方依次为白色细带、品红细带和黄色。白色确认 MMU 开启后的原生帧缓冲控制台检查，品红确认 vm_fault_init 返回、阈值读回通过并到达 STARTUP_SUB_ZALLOC 调用前。青色调度返回和绿色 vm_mem_bootstrap 返回均未观察到。原厂 Android 17 已通过只读 ADB 确认恢复。 [实机与构建记录](engineering-state.md#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **ZALLOC 与 `vm_mem_bootstrap` 合并候选上机，早期 VM 仍待验收。** 北京时间 2026-12-02 01:58，`0ad8219f` 临时启动的 Fastboot 下载与 Booting 均为 OKAY，退出 0。操作者看到蓝带下方为黄色，与镜像的 MMU 切换前标记一致。未观察到表示阶段 7 已返回的亮青绿色。02:01 只读 ADB 确认原厂 Android 已恢复。17:30 的复测见上。 [构建与验收](engineering-state.md#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)
- **`vm_fault_init` 已同步到 GitHub `main`。** PR #44 的交付提交为 `cbf2bb23f5103542855ee21e17ba0d23d77b70be`。核验远端 `main` 为 `86f252eb2a4bf2ee4054d50ea21f8ebdb75ebf27`，交付提交为其祖先，且树一致。Porting Record、Ubuntu、macOS CI 各有成功结果。

- **`vm_fault_init` 已通过 H3/L7 实机检查。** 北京时间 2026-12-02 01:32，亮黄色带确认原始函数返回且阈值读回满足 `0 < threshold < sane_size`。01:33 只读 ADB 确认恢复原厂 Android。下一个候选合并 ZALLOC 调度和 `vm_mem_bootstrap` 返回验证。 [构建与验收](engineering-state.md#h3-vm_fault_init-返回候选2026-12-02)
- **`STARTUP_SUB_KMEM` 已同步到 GitHub `main`。** PR #43 的交付提交为 `7b5586be6fbffd9bfa934d90941cdecf125f2d10`，Git 核验其为 `main` 提交 `3668a49e76467f50ed5daf3c5b3f7bc02b810502` 的祖先，且交付树一致。Porting Record、Ubuntu 和 macOS CI 各有成功结果。

- **`STARTUP_SUB_KMEM` 已通过 H3/L7 实机检查。** 北京时间 2026-12-02 01:17，蓝带下方出现淡紫色带，确认原始调度器返回并读到 `startup_phase == 6`。01:18 已通过只读 ADB 确认恢复原厂 Android。下一项为 `vm_fault_init`。 [构建与验收](engineering-state.md#h3-startup_sub_kmem-返回候选2026-12-02)
- **`kmem_init` 已同步到 GitHub `main`。** PR #42 的交付提交为 `eac624d6ae126ab8289926d9e7c44dba7c8e40de`，Git 核验其为 `main` 当前提交 `4d4b53a3b0731fd5b4f00454a50e9f93345c1357` 的祖先，两棵交付树一致。Porting Record、Ubuntu CI 已通过，macOS 仍在排队。

- **`kmem_init` 返回已通过 H3/L7 实机检查。** 北京时间 01:01 看到蓝带下方出现琥珀金色带。`kernel_map` 指针落在预期的早期 VM map 分配区。12-02 01:03 只读 ADB 确认原厂 Android 恢复。下一项验证 `STARTUP_SUB_KMEM`。 [构建与验收条件](engineering-state.md#h3-kmem_init-返回候选2026-12-02)
- `vm_map_init` 交付提交 `bbb8e856c3401f6b319b26a0508ac22e56605824` 已经 [PR #41](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/41) 合入。核验默认分支 `main` 为 `464c5737bc6c8a11c009a8445446ab5a410bac50`。交付提交是其祖先且树一致。Porting Record 与 Ubuntu CI 已通过。

- **`vm_map_init` 返回已通过 H3/L7 实机检查。** 北京时间 00:51 看到蓝带下方出现绿松石色带。三个早期 zone 的自指针和非零可用元素计数均读回通过。12-02 00:53 只读 ADB 确认原厂 Android 恢复。下一项验证 `kmem_init`。 [构建与验收条件](engineering-state.md#h3-vm_map_init-返回候选2026-12-02)
- `vm_object_bootstrap` 交付提交 `a205eb114f8fa1a091b045e7fd99787f2b3d621e` 已经 [PR #40](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/40) 合入。核验默认分支 `main` 为 `0cd29e0f3121c5e263fe3377e37a9a1c4207f9d3`。交付提交是其祖先且树一致。Porting Record、Ubuntu 和 macOS 各有成功检查。

- **`vm_object_bootstrap` 返回已通过 H3/L7 实机检查。** 北京时间 00:40 看到蓝带下方出现粉紫色带。对象 zone、两个全局队列及四个静态对象均读回通过。12-02 00:42 只读 ADB 确认原厂 Android 恢复。下一项验证 `vm_map_init`。 [构建与验收条件](engineering-state.md#h3-vm_object_bootstrap-返回候选2026-12-02)
- `zone_bootstrap` 交付提交 `b99ebb29b35f5feff2713aabc40b21842a38f33a` 已经 [PR #39](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/39) 合入。核验默认分支 `main` 为 `76dc6d4af943bde3680eb2ae2e833028cda0a734`，交付提交是其祖先且树一致。Porting Record 与 Ubuntu CI 通过，macOS 检查在合入时排队。

- **`zone_bootstrap` 返回已通过 H3/L7 实机检查。** 北京时间 00:28，操作者看到蓝带下方的淡黄色带。单启动核计数、扩展和修剪两条异步回调记录均通过读回。12-02 00:31 只读 ADB 确认原厂 Android 恢复。下一项验证 `vm_object_bootstrap` 的对象 zone 与静态 VM 对象初始化。[构建与验收条件](engineering-state.md#h3-zone_bootstrap-返回候选2026-12-02)
- `vm_page_bootstrap` 交付提交 `248ef097a60e3c337e9cc8b77cf1cba61c62570d` 已经 [PR #38](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/38) 合入。核验默认分支 `main` 为 `fa1636e1684a8e588efef818212effa7d7e9305c`，提交树与交付一致。

- **`vm_page_bootstrap` 返回已通过 H3/L7 实机验收。** [实机验收条件](engineering-state.md#h3-vm_page_bootstrap-返回候选2026-12-02)。北京时间 00:17 真机显示蓝带下方珊瑚橙色带，确认原始函数返回、对齐的虚拟地址范围及初始 wired 页数。00:20 已核验原厂 Android 完成启动。下一项验证 `zone_bootstrap` 的每核早期分配器和异步回调设置。
- **`pmap_startup` 返回已同步。** [PR #37](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/37) 的交付提交为 `43f1ee029aa97dcefd03bb91379e8fbe757d007e`，已核验 GitHub 默认分支 `main` 为 `670ad08b032824e24f4c75a18306d2dc0f957369`，合并树与交付树一致。

- **H3/L7 的 `pmap_startup` 返回通过真机验收。** 北京时间 12 月 2 日 00:08，蓝带下方出现黄绿色带，确认加载器持有的 RAM 内原始枚举结束、原始函数返回、页计数和虚拟地址范围读回通过。00:09 只读 ADB 确认原厂 Android 恢复。下一项是验证 `vm_page_bootstrap` 消费范围及初始化 wired 计数。 [构建与验收条件](engineering-state.md#h3-pmap_startup-返回候选2026-12-02)
- GitHub PR #36 合入默认分支，交付提交 4809983dafaedcbd873083f1d311ccdb1fe24bf8，远端 main 为 da374fd680985a708d453bfe1b652b858b5cd81a。Git 已核验祖先关系和树一致。

- **H3/L7 的 256 页枚举和队列链接通过真机验收（2026-12-01 23:50，北京时间）。** 蓝带下方出现亮青带，确认原始 XNU 枚举和入队 256 个连续页，读回物理游标、描述符计数和队列双向链接。23:51 只读 ADB 核验恢复原厂 Android 17、A 槽。下一项是确认原始 `pmap_startup` 返回。[构建与真机证据](engineering-state.md#h3-256-页枚举与队列实机验收2026-12-01)

- **首个空闲页入队已同步。** [PR #35](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/35) 合入 GitHub `main`。远端核验为 `46abdeb7f4db847f2188e648bf04bfb6f05730c2`，与交付提交 `8e4849b08a8c6fc206dcb7abac1f0d6f24150260` 的树一致。

- **H3/L7 首个空闲页入队通过真机验收（2026-12-01 23:25，北京时间）。** 蓝带下方的亮紫红带确认原始首个页描述符初始化、主空闲队列计数由 0 增至 1，队列头和描述符双向链接读回通过。候选停在第二次 `pmap_next_page` 前。恢复状态见实机记录。下一项是验证有界连续页初始化和队列链接。[构建与验收](engineering-state.md#h3-首个空闲页入队实机验收2026-12-01)

- **首个物理页与 Low Globals 已同步。** [PR #34](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/34) 合入，交付提交为 `91fb4f9090bdef1e15ddebc19f85028857ebcf27`。远端 `main` 核验为 `509c15fae1028c5772ceb12429e9f04ebaa4fac1`，交付树与合并树一致，Porting Record、Ubuntu 和 macOS 均有成功检查。

- **H3/L7 首个物理页与 Low Globals 通过真机验收（2026-12-01 22:49，北京时间）。** Android 17 / A 槽显示蓝带下方桃色带，确认首个页号、物理游标、剩余页数及 Low Globals 读回通过。22:59 只读 ADB 确认原厂 Android 恢复。下一项是原始首个描述符初始化和空闲页入队。[构建与验收](engineering-state.md#h3-首个物理页与-low-globals-实机验收2026-12-01)

- **页描述符数组节点已同步。** [PR #33](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/33) 合入，GitHub `main` 核验为 `77ba0aad0dc92eeb225d04d4c8e0a01df57b3d08`，交付提交 `547c1c809425ac840369d70c9bff59061e6b213a` 和远端合并树一致。Porting Record、Ubuntu 与 macOS 检查均有成功结果。

- **H3/L7 页描述符数组通过真机检查（2026-12-01 21:15，北京时间）。** Android 17 / A 槽的临时启动在蓝带下方显示浅紫带，确认原始 `pmap_startup` 已发布页描述符数组，边界和逐页 EL1 可写物理翻译读回均通过。21:17 只读 ADB 确认原厂 Android 恢复。下一项是验证 Low Globals 发布与首次空闲物理页入队。[真机与构建证据](engineering-state.md#h3-pmap_startup-页描述符数组实机验收2026-12-01)

- **升级后 SEC 交接复核通过（2026-12-01 21:05，北京时间，L5 子项）。** 照片确认 EL1、Image `0xa8080000`、FDT `0xb7dfe000`、长度 `0x12f642`。21:09 只读 ADB 确认恢复原厂 Android 17 / A 槽。本次结果用于准备随后通过的页描述符数组检查。[PR #32](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/32) 已合入，`main` 核验为 `0a6c28ce71bbe08fe79f58bd2e03d7c87320492f`。

- **Android 17 升级后基线已核验（2026-12-01 20:19，北京时间）。** `OS4.0.2.0.XNBCNXM`、槽 A。Bootloader Fastboot 报 `unlocked=yes`，A 槽可启动且标记成功，返回原厂系统后 ADB 确认启动完成。同版 OTA 的 ABL 可执行段和静态 FDT 与旧版不同。新的 SEC 交接测量镜像已构建（L4）。旧版 L7 页桶证据仍有效，`pmap_startup` 页描述符数组待测。[版本、哈希与复现](engineering-state.md#android-17-升级后基线2026-12-01)

- **升级后基线已同步。** [PR #31](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/31) 合入，核验 `main` 为 `22839f2a1e167ae95929688001cd72ebb540f92b`，树与交付提交 `dee29d93e2112ddb8bb977564e07194fbf4e68ad` 一致。Porting Record、Ubuntu 和 macOS 检查均有成功结果。新版页数组候选完成 L4 回读，新版页数组的实机结果见上。

- **H3/L7 页桶、锁和标签位图真机通过（2026-12-01 10:49，北京时间）。** 操作者确认蓝带下方出现黄绿色带。原始初始化与三组读回通过，停点在 `pmap_startup` 前。10:52 只读 ADB 确认恢复原厂 Android、槽 B、启动完成。下一项是验证受限 RAM 内的原始 VM 页描述符数组分配。[镜像、验收与后续边界](engineering-state.md#h3-vm-页桶与标签位图候选2026-12-01)
- **首批 VM 页映射已同步。** 真机交付提交 `d7cdc6fa0f5e71f10bc17b29b27d91fbd055be0a` 经 [PR #29](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/29) 合入。GitHub `main` 核验为 `848b9ffb3b2a6cafba140ac7ac282a923c01f6e0`，树与交付一致。Porting Record、Ubuntu 和 macOS 检查均有成功结果。

- **H3/L7 首批 VM 页映射真机通过（2026-12-01 01:42，北京时间）。** 小米 14 Pro 上，蓝带下方金色带确认原始 `PMAP_STEAL` 后页桶和锁的两次分配返回，首尾 EL1 可写物理翻译通过读回。停点位于初始化循环前。01:43 只读 ADB 核验已恢复原厂 Android、槽 B，启动完成。下一项是在同一 RAM 范围内运行原始页桶、锁及标签位图初始化并核对结果。[构建与实机证据](engineering-state.md#h3-首次-vm-物理页映射候选2026-12-01)
- **VM 页标签节点已同步。** 交付提交 `0bd3070deddb6121e5c47ac7909c2cebfcac17a5` 经 [PR #28](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/28) 合入，`git ls-remote` 核验 GitHub `main` 为 `12edc5767e47b8f7807326d19e6a804aad8038fc`。

- **原始 `machine_startup` 节点已同步。** 交付提交 `445986d37556f0b16252bf3697cec1f84c9d9d0d` 经 [PR #27](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/27) 合入 GitHub `main`，远端核验为 `58645c65ef19196b752766b86ad18d8c71c9fae9`，树与交付提交一致。01:04:01 只读 ADB 确认原厂 Android 恢复。
- **H3/L7 的 VM 页初始化检查点通过（2026-12-01 01:22，北京时间）。** 操作者看到蓝带下方薄荷绿带，确认原始 `vm_page_bootstrap` 在 `PMAP_STEAL` 前写入的静态分配标签通过读回。01:24:54 只读 ADB 确认原厂 Android 恢复。下一项是在 loader 持有的 RAM 内验证 `PMAP_STEAL` 回调和首批物理页的映射。[实机证据](engineering-state.md#h3-vm_page_bootstrap-候选2026-12-01)

- **H3/L7 的 `machine_startup` 检查点通过（2026-12-01 01:01，北京时间）。** 小米 14 Pro 临时启动后，操作者看到蓝带下方粉带。原始 `machine_conf` 返回，`machine_info` 的内存和三个单核字段读回一致。停点在 `kernel_bootstrap` 之前。下一项沿原始 `kernel_bootstrap` 检查 `vm_mem_bootstrap` 的分配与映射依赖。[构建与真机证据](engineering-state.md#h3-machine_startup-候选2026-12-01)
- **ABL 实时内存取证已同步。** [PR #26](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/26) 合入默认分支。`git ls-remote` 核验 `main` 为 `a6701d9f69c6235a402e0a29d455f654bad89a53`，树与交付提交 `8c461a2d259bb4c7167666c2845d5273a1db7e13` 一致。

- **ABL 实时 FDT 内存取证通过（L5 子项，2026-12-01，北京时间）。** 00:36 的临时启动在板级 BDS 显示 15 个非零内存段、41 个已解析保留项和 17 个未解析项。00:41 只读 ADB 确认恢复原厂 Android，槽 B，启动完成。下一步核对 `machine_startup` 前的多段 DRAM 与空洞语义，保留已验证的连续装载区。整机 DRAM 归属及完整 H3/L7 待验收。[镜像、屏幕与恢复记录](engineering-state.md#abl-实时-fdt-内存候选2026-12-01)
- **启动核与定时器节点已同步。** [PR #25](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/25) 合入默认分支。远端 `main` 核验为 `8e01aaa283aac443839d8c6018c0dc6267c28290`。Porting Record、Ubuntu 和 macOS 检查均通过。

- **H3/L7 启动核与定时器检查点通过（2026-12-01 00:23，北京时间）。** 操作者确认蓝带下方有浅蓝带。启动核空闲配置、重置入口与时基字段读回吻合，架构定时器控制位通过，IRQ/FIQ 仍屏蔽。00:24:52 只读 ADB 确认恢复原厂 Android，槽 B，启动完成。下一步核对实机交接的 DRAM 范围，再推进 `machine_startup`。[构建与实机证据](engineering-state.md#h3-启动核与定时器候选2026-12-01)
- **帧缓冲文字节点已同步。** 交付提交 `6edde404584322117251f7e4d0b09f99161f4f3d` 经 [PR #24](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/24) 合入。远端 `main` 核验为 `9d7b50e3a25bdaa45accfe721300881de04a825f`，交付树一致。Porting Record、Ubuntu 与一轮 macOS 检查通过。

- **H3/L7 帧缓冲文字实机通过（2026-12-01 00:12，北京时间）。** RAM 临时启动后，操作者看到蓝带下方白带和完整的 `XNU CONSOLE OK`。原始 `PE_putc` 写入、光标和首字形读回通过。00:13:51 只读 ADB 确认恢复原厂 Android，槽 B，启动完成。下一项是 `arm_init` 的启动核 idle 初始化与晚期 Platform Expert，先核对 Qualcomm 路径所用的计数器和寄存器。[构建与实机证据](engineering-state.md#h3-xnu-帧缓冲文字候选2026-12-01)

- **帧缓冲控制台初始化已同步。** 交付提交 6ace1b7969c09892efa85a9f9701221a6171ce1a 经 [PR #23](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/23) 合入。远端 main 核验为 83a3d28767b9cf98cb6a9b6308ec04ef41e864cf，树与交付提交一致。Ubuntu 和 Porting Record CI 通过，合入时 macOS Runner 尚在排队。

- **H3/L7 帧缓冲控制台初始化检查点通过（2026-12-01 00:01，北京时间）。** Fastboot 下载与启动均为 OKAY，退出 0。操作者看到蓝带下方琥珀橙带。原始视频控制台初始化及 PE_init_printf(FALSE) 返回，首页 EL1 可写翻译和 PE_putc 函数指针读回通过。00:02:28 只读 ADB 确认已恢复原厂 Android。下一项是验证 XNU 在帧缓冲上实际输出文字。[构建与实机证据](engineering-state.md#h3-帧缓冲控制台实机验收2026-12-01)

- **首条原始 `kprintf` 已同步。** 交付提交 `9b14e0fdc75f697465280f6279a83fbbe628c167` 经 [PR #22](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/22) 合入。Ubuntu、macOS 和 Porting Record 检查通过。`git ls-remote` 核实 GitHub `main` 为 `a2ea385bc646c82ee5d3064fb396d1fa9f6b0120`，远端树与 PR 头一致。

- **H3/L7 首条原始 `kprintf` 检查点通过（2026-11-30 23:49，北京时间）。** Fastboot 下载和启动均为 OKAY，退出 0。操作者看到蓝带下方亮绿带，确认原始调用返回、启动阶段仍为 4、串口模式为 0，且 `PE_kputc` 指向 `console_write_unbuffered`。23:51:52 只读 ADB 确认已恢复原厂 Android。下一项是移除本诊断路径中未经确认的 BCM2837 panic-log 映射，验证小米帧缓冲控制台初始化。 [实机与构建证据](engineering-state.md#h3-首条原始-kprintf-候选2026-11-30)

- **早期调试节点已同步。** 交付提交 `5d859bfab772ad7722b3074993b907ad26907b81` 经 [PR #21](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/21) 合入。Ubuntu、macOS 和 Porting Record CI 均通过。`git ls-remote` 确认 GitHub `main` 为 `2f1bf6f72315a90fe58682890ea2e03e0dc4aea2`，交付树与远端一致。

- **H3/L7 的 `arm_init` 早期调试检查点通过（2026-11-30 23:39，北京时间）。** Fastboot 下载与启动均返回 OKAY，退出 0。操作者更正后确认蓝带下方是紫带。原始 `arm_init` 保持新页表，经过 `PE_consistent_debug_inherit`、`serial_init`，并从 `STARTUP_SUB_KPRINTF` 返回。读回启动阶段为 4，串口初始化返回 0。第一条 `kprintf`、物理 UART 和完整 H3 待验收。 [实机与构建证据](engineering-state.md#h3-arm_init-早期调试候选2026-11-30)

- **原厂恢复。** 23:44:05 只读 ADB 确认原厂 Android 16 已完成启动，槽 B。

- **`arm_vm_init` 返回节点已同步。** PR #20 的交付分支提交为 `285bf69a8be27bab1307b9ce33a16bf87f29c867`。`git ls-remote` 核验 GitHub `main` 为 `bfcaf58703efdc34c45ea19fea0332346f8e84a4`，交付树与远端一致。PR 上的 Ubuntu、macOS 和 Porting Record CI 均已通过。

- **原始 `arm_vm_init` 完整返回通过真机验收（2026-11-30 23:27，北京时间，H3/L7 检查点）。** Fastboot 下载与启动返回 OKAY，退出 0。操作者看到蓝带正下方青带，确认原始返回、分配游标、low globals 和抢占计数读回符合预期。镜像 SHA-256 `d4ae24970d6c308873ab35b024929b308c29c0e9d31faf0448fefff87f752c28`。23:29:46 只读 ADB 确认恢复原厂 Android OS3.0.310.0.WNBCNXM、槽 B，sys.boot_completed=1。下一项是让原始 `arm_init` 在替换页表上继续执行，检查早期调试输出和控制台初始化的依赖。[构建与实机证据](engineering-state.md#h3-arm_vm_init-返回候选2026-11-30)

- **`kva_active` 已交付。** PR #19 合入 GitHub `main`，远端 SHA 核验为 `e5f63c82b17add8d84a3c334786e7ca6f2acd986`。Porting Record 和 Ubuntu CI 通过。macOS 作业未分配 Runner 即被取消，已请求重跑。

- **H3/L7 的 `kva_active` 检查点通过真机验收（2026-11-30 23:05，北京时间）。** `fastboot boot` 的下载与启动均返回 OKAY，退出 0。操作者看到蓝带正下方亮绿带，确认 `kva_active` 置位，且 `cpu_tte` 和 `invalid_tte` 经 physmap 分别翻译回对应的 TTBR 根表。镜像 SHA-256 `c8b5756c167d05557e2a47065a823e7fdb57154f9785e6e71b7c6dfcd9eca94f`。23:11:54 只读 ADB 确认已恢复原厂 Android `OS3.0.310.0.WNBCNXM`、槽 B，`sys.boot_completed=1`。随后完成 `arm_vm_init` 返回的实机验证，见上。[实机与构建记录](engineering-state.md#h3-kva_active-候选2026-11-30)

- **TTBR 检查点已交付。** PR #18 的交付提交为 `c126a676a93fb8e556009f508caa3d1bb3dcc29e`，远端 `main` 经 `git ls-remote` 核验为 `f65fd42908875d70a2d475b496067aae24fc90dc`。Ubuntu/macOS 与 Porting Record CI 通过。

- **TTBR 切换通过真机验收（2026-11-30 18:22，中国时间，H3/L7 检查点）。** 5,632,000 字节镜像的 SHA-256 为 `31abbdf96b95f8c0f531e1826ce2960ef6f5375ff79b33ae25e44f5835034c3a`。蓝带下方橙带确认两个原始 TTBR setter 执行、TLB 失效后新映射仍可执行，且诊断代码的物理地址翻译正确。18:24 用只读 ADB 确认回到原厂 Android。下一项是验证 `kva_active` 和两张页表的 physmap 指针。段权限节点经 PR #17 合入，远端 `main` 核验为 `9f6c1bcdba56e0f9a3b9a47ed1bcc85567a1d14f`。[复现和验收条件](engineering-state.md#h3-ttbr-切换候选2026-11-30)

- **段权限检查通过真机验收（2026-11-30 13:03，中国时间，H3/L7 检查点）。** 镜像 SHA-256 `aa6dfdda907926a618ebaf56efce4929aff69826947c19d28199e89188b26f2b`。原始 `arm_vm_prot_init` 之后检查四个段首页的物理地址及权限，之后停在 TTBR 切换前。真机照片显示蓝带下方浅粉带，符合成功分支写入的像素值。13:05 用只读 ADB 确认恢复原厂 Android。下一项是验证 TTBR 切换后继续在高虚址执行。上一节点已合入 PR #16，远端 `main` 核验为 `3e29509a8fa8df78591e2f6572692c98b19ec681`。[候选证据](engineering-state.md#h3-段权限候选2026-11-30)

- **Mach-O 段读回通过真机验收（2026-11-30 12:43，中国时间，H3/L7 检查点）。** 蓝带下方黄带确认 `__TEXT`、`__TEXT_EXEC`、`__DATA_CONST`、`__DATA` 的虚址与长度均匹配 Mach-O 段表。12:45 已核验恢复原厂 Android。下一项是运行原始 `arm_vm_prot_init` 并检查新页表中的保护映射。[真机证据](engineering-state.md#h3-mach-o-段读回实机验收2026-11-30)
- **一级页表扩展已交付。** PR #15 合入 GitHub `main`，远端核验为 `e175b8b9c5920b757e0be47586d2196fdcb000b5`。发布树、Porting Record、Ubuntu 和 macOS 检查均通过。

- **启动核与处理器集合通过真机验收（2026-11-30 00:52，中国时间，H3/L7）。** 操作者看到蓝带下方紫带。原始 `cpu_init` 与 `processor_bootstrap` 返回，启动核运行标志、定时器截止值、处理器数组登记及集合链接读回吻合。00:54 已核验恢复原厂 Android。[实机证据](engineering-state.md#h3-启动核与处理器集合实机验收2026-11-30)
- **原始 VM 初始页表通过真机检查（2026-11-30 12:17，中国时间，H3/L7 检查点）。** Fastboot 下载和启动均返回 OKAY。操作者看到蓝带下方亮绿带，确认 `arm_vm_init` 分配并清零前两张 4 KiB 页表，物理分配游标前进 8 KiB。12:22 只读 ADB 确认恢复原厂 Android 16、槽 B，系统已完成启动。[真机证据](engineering-state.md#h3-原始-vm-初始页表实机验收2026-11-30)
- **初始 VM 页表已交付。** PR #14 合入 GitHub `main`，远端核验为 `d17888d4f73028443bea74987866e242e12108a8`。交付树一致，Porting Record 和 Ubuntu/macOS 检查均通过。
- **VM 可用范围与一级页表扩展通过真机验收（2026-11-30 12:35，中国时间，H3/L7 检查点）。** 蓝带下方青带确认 `avail_end`、`real_avail_end`、首批一级描述符与二级表清零、分配游标读回一致。12:36 已确认恢复原厂 Android。完整 VM 初始化、SMP 和定时器中断待验证。[真机证据](engineering-state.md#h3-vm-可用范围与一级页表扩展实机验收2026-11-30)
- **启动核与处理器集合已交付。** PR #13 合入 GitHub `main`，远端 SHA 为 `e7533493a7d8637ebd47bd0ad67d5f164825f81c`。七个交付文件、Porting Record 及 Ubuntu/macOS CI 均已核验。
- **启动锁与定时器队列已交付。** PR #12 合入 GitHub `main`，远端 SHA 为 `c0f63ce0455d8b6aa60ad43e2e750176a4c27ea5`。七个交付文件、Porting Record 及 Ubuntu/macOS CI 均已核验。

- **启动锁与长期定时器队列通过真机验收（2026-11-30 00:40，中国时间，H3/L7）。** 操作者看到蓝带下方橙带。启动表达到 `STARTUP_SUB_LOCKS`，游标和空队列读回一致，两项扫描参数换算通过。停点在 `cpu_init` 前。00:44 已核验恢复原厂 Android。[实机证据](engineering-state.md#h3-启动锁与定时器队列实机验收2026-11-30)
- **早期时钟已交付。** PR #11 合入 GitHub `main`，远端 SHA 为 `fd63ea65917fd22a0c7d9ae5a021b57e848c4e41`。七个交付文件、Porting Record 及 Ubuntu/macOS CI 均已核验。

- **XNU 早期时钟通过真机验收（2026-11-30 00:26，中国时间，H3/L7）。** 照片显示蓝带下方青带及 `F0124F800`、`A0000000081000000`。原始 timebase 回调、时钟比例与除数读回和一秒计数值的双向换算通过。00:29 只读 ADB 确认恢复原厂 Android。[实机证据](engineering-state.md#h3-早期时钟实机验收2026-11-30)
- **启动核数据节点已交付。** PR #10 合入 GitHub `main`，远端 SHA 为 `5df8b2ab43d851feffb385a9abcb685f0304811e`，七个交付文件以及 Porting Record、Ubuntu 和 macOS CI 均已核验。

- **启动核数据与当前线程通过真机验收（2026-11-30 00:20，中国时间，H3/L7）。** 蓝带下方出现黄带并显示 F/A。原始 `arm_init` 写入的 `BootCpuData`、`CpuDataEntries`、启动线程和 `TPIDR_EL1` 读回一致。00:22 只读 ADB 确认恢复原厂 Android。[实机证据](engineering-state.md#h3-启动核数据与当前线程实机验收2026-11-30)
- **拓扑节点已交付。** PR #9 合入 GitHub `main`，远端 SHA 为 `45ceb60f4f347cbdf25e42bf4e272e9970e207d1`，7 个交付文件及 Ubuntu/macOS 和 Porting Record CI 均通过核验。

- **XNU 单启动核拓扑通过真机验收（2026-11-30 00:14，中国时间，H3/L7）。** 蓝带下方出现紫带并显示 F/A。原始拓扑解析返回 1 核和 1 簇，启动核编号与 MPIDR 查找均为 0。00:16 只读 ADB 确认已恢复原厂 Android。[实机证据](engineering-state.md#h3-单启动核拓扑实机验收2026-11-30)
- **上一个节点已交付。** WFE 定时器通过 PR #8 合入 GitHub `main`，远端 SHA 为 `77717cf85224586f4989074d0a50cbc4f253c378`，7 个交付文件、14 个 Porting Record 领域及 Ubuntu/macOS CI 均通过核验。

- **原始 XNU WFE 定时器检查点通过（2026-11-29 23:50，中国时间，H3/L7）。** 白带下方读到频率 19,200,000 Hz 和启动核 `MPIDR_EL1=0x0000000081000000`。原始 WFE 事件配置、控制寄存器写入及恢复读回和虚拟计数器前进均通过。23:54 通过只读 ADB 确认恢复原厂 Android。[实机证据](engineering-state.md#h3-原始-wfe-定时器实机验收2026-11-29)

- **早期 Platform Expert 通过真机检查（2026-11-29 23:41，中国时间）。** 操作者看到蓝带下方出现橙带。原始 1152 字节启动参数复制、`PE_init_platform(FALSE, args)` 返回和 `SecureDT` 边界读回通过。停点位于计时器初始化前。 [实机记录](engineering-state.md#h3-早期-platform-expert-实机验收2026-11-29)

- **UniXNU 启动管理器的菜单显示与单条目枚举通过真机验证（23:32，中国时间）。** 操作者看到菜单和 Shennong RAM menu witness。范围为只读 RAM FAT 和诊断动作条目。菜单输入、正常 Payload 和磁盘启动仍待测。 [实机记录](engineering-state.md#unixnu-只读-ram-菜单实机验收2026-11-29)

- **H3/L7 的 `_arm_init` 序言检查点通过（2026-11-29 23:06，中国时间）。** 照片显示蓝带下方为青带。原始控制流保持 MMU 开启进入高虚址 `_arm_init`，完成栈帧和虚址启动参数读回。23:26 已通过只读 ADB 核验恢复原厂 Android。 [实机记录](engineering-state.md#h3-arm-初始化序言实机验收2026-11-29)

- **H3/L7 的 MMU 检查点通过（2026-11-29 22:25，中国时间）。** 蓝带下方的绿带确认原始转换寄存器读回、启用 MMU 及内核高虚址执行。镜像随后回到同址映射并关闭转换以显示结果。ADB 已确认原厂 Android 恢复。 [实机记录](engineering-state.md#h3-原始-mmu-切换实机验收2026-11-29)

- **H3 初始页表真机检查通过（2026-11-29 22:09，中国时间）。** 白带下方蓝带确认同址入口、内核虚址入口和中断栈地址的描述符读回匹配。候选停在配置 MMU 之前。只读 ADB 已确认原厂 Android `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。 [真机记录](engineering-state.md#h3-初始页表实机验收2026-11-29)
- **H3 启动栈已快进发布。** GitHub `main` 提交 `4119e2b8f5ce1ce911261a40ca8f2642779205d2` 的四份状态文件已核对。[Porting Record CI](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46270934345)、[Host CI](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46270934284) 和 [发布预检 CI](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46271398213) 均通过。

- **H3 启动栈真机检查通过（2026-11-29 21:59，中国时间）。** 青、品红、白色带确认 XNU 到达两个原始启动栈指针的读回检查。镜像在第一个页表写入之前停止。只读恢复核验 `adb get-state` 返回 `device`，属性为 `ro.product.device=shennong`、`ro.product.model=23116PN5BC`、`ro.build.version.release=16`、`ro.build.version.incremental=OS3.0.310.0.WNBCNXM`、`ro.boot.slot_suffix=_b`、`sys.boot_completed=1`。
- **H3 启动参数节点已发布。** `601efb91d36ea745cfadec4adf18301d12457367` 已同步至 GitHub `main`。27 项主机单测和 14 个移植记录领域通过。[Porting Record CI](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46269974026) 和 [Ubuntu/macOS 主机 CI](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46269974010) 均通过。`unixnu` Topic 已添加，`Porting record` 是 `main` 必需检查。官方页当前引用 `acea8aa2dd5d2d591128a572cfdc87802532728b`，[上游扫描](https://github.com/UniXNU/UniXNU/actions/runs/46235063496) 在发现及渲染阶段失败。

- **H3/L7 首个实机检查点通过（2026-11-29 17:58，中国时间）。** 青带下方的品红带确认原始 `VBAR_EL1` 设置及四次 `boot_args` 读取通过。候选在建立启动栈和初始页表前按设计停住。下一项为验证原始启动栈设置与初始页表构建。 [构建与实机证据](engineering-state.md#h3-原始启动参数实机验收2026-11-29)

- **H2 已交付。** GitHub `main` 经 `git ls-remote` 核验为 `e5f9fa655db77f4d0dd41158c12147878ad88268`。交付快照通过 27 项主机测试及 14 个 Porting Record 领域校验。ADB 已确认原厂 Android 恢复。

- **H2/L6 真实 ARM64 XNU 入口交接通过（17:41，中国时间）。** 现场照片显示青带和橙带。DarwinBoot 成功分配连续装载区并跳入源码构建的 XNU，前三条原始 CPU 入口指令已执行。候选在原始 `boot_args` 读取前停住。[镜像与实机证据](engineering-state.md#h2-真实-xnu-入口交接验收2026-11-29)

- **H2 复测（2026-11-29 17:23，中国时间）。** Fastboot 下载与 Booting 均为 OKAY，退出 0。现场显示 FIT 29EF000 AT A8A04000、TRY 0 LAST 8000000000000013。最大对齐连续区为 41.93 MiB，少于所需的 50.25 MiB。尚未调用 AllocatePages。只读 ADB 已确认恢复原厂 Android。
- **H2 真实 ARM64 XNU 首测（2026-11-29 16:59，中国时间）。** Fastboot 下载和 Booting 均返回 OKAY。现场显示 P 05、E 8000000000000009 和 NO WINDOW 10000000 HEAD 3240000。DarwinBoot 未取得 50.25 MiB 的连续装载区，未跳入 XNU。只读 ADB 确认恢复原厂 Android。 [证据](engineering-state.md#h2-真实-xnu-装载首测与复测候选2026-11-29)
- **下一项。** 保持已验证的映射固件卷与固件布局，推进 H3/L7，验证启动栈与初始页表构建。
- **H2 第七版合成载荷交接通过（2026-11-29，L6 合成子项）。** 现场照片从上到下显示青、品红、紫、白，品红与紫之间有预期的黑色间隙。紫带确认 DarwinBoot 在 EL1 且 SCTLR.M=1 时进入合成 Mach-O。白带确认切换代码的 Stage-1 翻译为同址。青带确认切换后 SCTLR.M/C/I 均已清零。品红确认 boot_args 的版本、内核基址与入口偏移、内存范围和帧缓冲几何通过夹具检查。真实 XNU 交接待验收。[构建与实机证据](engineering-state.md#h2-第七版实机2026-11-29)
- **H2 第七版已临时启动（2026-11-29 16:37，中国时间）。** 经授权执行 adb reboot bootloader，退出 0。Fastboot 确认 shennong、Bootloader 模式、已解锁、槽 B 可启动且标记成功、重试计数 6。fastboot boot 下载和 Booting 均返回 OKAY，耗时 0.139 秒，退出 0。主机在 16:38:31 至 16:39:20（中国时间）的观察窗口内未发现 ADB 或 Fastboot 传输，观察脚本退出 1。操作者随后提供屏幕照片。原厂 Android 恢复单独核验。
- **H2 第七版已构建（2026-11-29，e66f5fb 加候选源码，L3/L4）。** 镜像 SHA-256 2415e07b35aa367ebd84a4b6c3b3ec9a9721aede0b0a871f2ae46b1e5c5eabda。DarwinBoot 保持当前 MMU 映射，直接跳到锁定的合成 Mach-O。紫带确认载荷入口，白带确认切换代码的入口页为同址映射，橙带报告翻译失败或非同址映射。切换后的青带确认 SCTLR 门槛，随后品红验证 boot_args。见本节实机验收。
- **H2 第六版实机（2026-11-29，25dfc4a 加候选源码）。** Fastboot 下载及 Booting 均为 OKAY（退出 0）。现场只见绿带和黄带。恢复原 SCTLR 后的白带或红带均未观察到。最后确认的位置为 SCTLR 写入前。只读 ADB 随后确认恢复原厂 Android 16、槽 B、boot_completed=1。H2/L6 待验收。
- **H2 第六版已构建（L3/L4，2026-11-29，25dfc4a 加工作树）。** SHA-256 50f7ede4dbbf363840ccde6c838eea24729905899926935be65ff2ed943c9d86。仅 DarwinBoot 改变。使用只访问寄存器的 SCTLR 关闭、读回和恢复序列，恢复后再画白带，读回不符画红带。白带确认这段关 MMU 的代码执行过。仍只看到黄带时，故障指令及异常级别仍是 UNKNOWN。实机结果见本节。
- **H2 第五版真机（2026-11-29，6fa1c34 加候选源码）。** 用户再次看到绿带和黄带。橙带和蓝带未观察到，仍无法区分 MMU 关闭后的执行与显示故障。只读 ADB 核实恢复原厂 Android、槽 B、boot_completed=1。H2/L6 待验收。[实机命令与结果](engineering-state.md#h2-第五版实机2026-11-29)
- **H2 第五版主机验收（L3/L4，2026-11-29，6fa1c34 加候选源码）。** Android v0 镜像为 1,413,120 字节，SHA-256 9ee7706d516a48596b02eb8a58660a62b9ca4258c387e7842958ce6600d8c6db。解压后 ARM64 Image 仍为 45,416,448 字节，BootShim 与 FDT 逐字节不变。最终镜像解出两层固件卷，内层 23 个条目仅 DarwinBoot 不同。橙带在 SCTLR_EL1 写入及 ISB 后、TLBI VMALLE1 前。蓝带在 TLBI 和屏障后。到达橙带可确认切换后继续执行，未观察到橙带时还需区分执行中断与显示写入失败。候选已真机临时启动。
- 第四版证据已同步至 GitHub 功能分支 codex/shennong-h2-sctlr。远端核验 SHA 6fa1c34769c4bca665a47f460a7054b4bdff2587。主机 27 项单测和 14 个 Porting Record 领域通过。默认分支 main 核验为 c5a8916b8039d25e31c0c04979e2be5d09cf41af。
- **H2 第四版真机（2026-11-29，`c5a8916` 加候选源码）。** 用户看到绿带中间显示黄带。最后确认的位置是 DarwinBoot 完成缓存维护后、写入 `SCTLR_EL1` 前。蓝、青、品红均未获确认。只读 ADB 随后确认恢复原厂 Android 16、槽 B、boot_completed=1。H2/L6 待验收。[实机证据与 SHA-256](engineering-state.md#h2-第四版实机2026-11-29)
- **L5 真机验收。** H1 SEC → DXE 通过。随后独立 EFI 应用经固件卷 LoadImage/StartImage 启动，实机 GOP 显示 UNIXNU UEFI 与 EFI APP RUNNING。板级 BDS 首测三条，最终 DEPEX 显示 PcdDxe 自依赖，恢复 APRIORI 后实机四条。四条对应 BDS 入口、13 项架构协议及存储隔离检查。两轮成功候选均经 ADB 核验回到原厂 Android 16 OS3.0.310.0.WNBCNXM、槽 _b、boot_completed=1。[测试和 SHA-256](h1-fastboot.md#efi-应用与板级-bds-真机验收2026-11-29)
- **H1 已同步。** 交付时本地与 GitHub 默认分支均为 `3b19cb5e42f819db63d4a4a23993306dfdf99af8`。筛查并发布 11 项源码与必要文档，暂存快照主机通过 27 项单测和 14 个 Porting Record 领域，原始证据留在仓库外。
- **H2 真机首测已发起。** 2026-11-29，设备基线 `3b19cb5` 加 H2 工作树。1,417,216 字节候选的 SHA-256 为 `624761b0b109a2308ed7704de10ad349224687b61674879a5ef5445effe6614f`。核验原厂 Android 16、槽 B 与设备身份后，经授权进入 Bootloader Fastboot。槽 B 的 `unbootable=no`、`successful=yes`、重试计数 6。下载和启动均为 `OKAY`，退出 0。屏幕全黑，无可见标记。手机自动返回原厂 Android，ADB 确认版本、槽 B 和 boot_completed=1。故障位置 UNKNOWN，H2/L6 未验收。[实机证据](engineering-state.md)
- **H2 构建依据。** 固定 DarwinBoot `5243c68e` 的已验证 AArch64 构建可复用。由 BDS 使用同一固件卷内的只读载荷与已验证的 GOP 路径。完整 XNU 需要核实可用内存。H1 板级 Image 的 16 MiB DXE 堆小于稀疏窗口路径至少 32 MiB 的前段保留。H2 候选改用 48 MiB Image 内堆。若使用稀疏窗口，连续前段应来自目标加载器实际提供的 Image RAM，其他未验证范围必须排除。依据为固定 DarwinBoot 的 Driver/DarwinBoot.c:542–576,957–969 与 Driver/MemoryWindow.h:22,116–152。
- **H2 第二版已构建并回读（L3/L4）。** Image 内 DXE 堆由 48 MiB 缩至 40 MiB。保留首测的 DarwinBoot、合成载荷及 ADT，增加 BDS 阶段码和 EFI 状态。候选 SHA-256 为 `1db30ec8e277a1e88d55a4dcd2a2d5ce61c22b7a7d303c1c051d1e2759afa641`。[镜像和实机记录](engineering-state.md)
- **H2 第二版真机已到达 DarwinBoot 的跳转例程。** Fastboot 下载、Booting 均为 `OKAY`（退出 0），USB 观察器遇到身份未知的传输（退出 2）。用户看到一条绿带后黑屏。固定 loader 仅在 `ExitBootServices` 成功后画绿带。随后 ADB 复核原厂 Android 已完成启动，槽 B。合成载荷入口未确认，H2/L6 待验收。[实机证据](engineering-state.md)
- **第三版实机。** 仍只显示绿带。青带位于首次读取 `boot_args` 之前。具体故障指令仍未知，后续 ADB 确认回到原厂 Android、槽 B。H2/L6 待验收。[实机证据](engineering-state.md)

详细里程碑、命令及历史证据见 [工程状态](engineering-state.md) 和 [H1 真机记录](h1-fastboot.md)。
