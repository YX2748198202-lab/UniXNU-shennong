# UniXNU-shennong 工程状态

## 2026-12-14 可信基线（北京时间）

设备 `main` 为 PR #101 合并提交 `e975ab4c9feffb0d5b0eed266cf0697e0cf2d7be`；PR #102 仍为草稿，未合并。最后一次已验证的源码实现为 `089bc2e9d05f372fd488adb3a540eab4a87ee3e9`；记录与回归测试提交 `39b10b06b4f6a939f9e24a6da2717d3852c1b99b` 的 GitHub Porting/macOS/Ubuntu 检查通过。记录更正提交 `b7c731044b544883010c1abe2c2efeadac51723e` 已推送；其内容在固定 UniXNU 上通过本地 Porting Record 与 59 项 Host 测试，后续 GitHub 检查状态尚未核验。PR #101 合入后的 [Host verification](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/49142039033) 和 [Porting record](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/49142039027) 均通过。上游实查 `46e733132a52b16fb92f12802cfbe244814e6f2b`，继续使用 `upstream.rev` 固定的 `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2`。新版 XnuPrelink `cece654a` 的 FairPlayIOKit 内部偏移和闭包外 personality 清理、新版 DarwinBoot `59fcf5d4` 的内存回收均不提供本轮缺少的函数或数据对象，未更换依赖。

### 历史证据的范围

上游 `devices.toml` 和 `docs/zh/devices/shennong.md` 引用 [旧记录 acea8aa2](https://github.com/YX2748198202-lab/UniXNU-shennong/blob/acea8aa2dd5d2d591128a572cfdc87802532728b/porting.toml)。它不在本次主线的祖先链上。网页直连受限，本轮按上游 Git 中的生成页核对。`docs/zh/porting/device-repository.md` 说明目录工作流独立更新。旧组件列表和“MMU 前”摘要均不能描述当前分支。

| 记录 | 证据与限制 |
| --- | --- |
| 21H461 双窗口 | [UFS-E3 第 83–105 行](https://github.com/YX2748198202-lab/UniXNU-shennong/blob/acea8aa2dd5d2d591128a572cfdc87802532728b/docs/handoff/UFS-E3-2026-11-05.md#L83-L105) 记载 SHNGROOT 读回，OS 为 GPT 内 APFS 分区，SystemOS 为裸 APFS 容器。`disk3s1` OS `04769D26…`、`disk1s1` SystemOS `8846FE78…`，`published=2 reads=142 failures=0 media=7`。该次探针在报告后停止，证明范围到媒体发布及 APFS 识别。 |
| fd35、fd38 | [旧 bringup](https://github.com/YX2748198202-lab/UniXNU-shennong/blob/acea8aa2dd5d2d591128a572cfdc87802532728b/docs/bringup.md#L1437-L1458) 记录根设备选择失败。未找到文中所指的原始照片，保留为历史转录。 |
| fd40、fd41 | [后续记录与更正](https://github.com/YX2748198202-lab/UniXNU-shennong/blob/acea8aa2dd5d2d591128a572cfdc87802532728b/docs/bringup.md#L1502-L1563) 转录 `rootvp not authenticated after mounting @bsd_init.c:1100`，支持曾到挂载后认证路径的判断。旧文对策略版本有矛盾，后查二进制路径与策略指向 21H461。缺成套镜像、日志和逐卷挂载证据，不能独立复验两个窗口的挂载。根认证失败，BSD 初始化完成和用户态均未验证。 |
| 本分支 | 21H461 的 UEFI 菜单、DarwinBoot 交接和 `8d39b1e6` 控制台映射保留原有实机证据。24A446 的 CPU 拓扑、GIC 投递、PSCI、多核、MMU、DMA、SMMU 和 UFS 均未通过实机验证。`shennong_defconfig` 未启用原生 UFS 或 Adreno。当前设备存储、Data 和挂载状态未知。 |

### 本轮构建输入与中断实现

- 官方 `docs/guide/requirements.md`、`build-kernel.md`、`docs/zh/building.md` 支持 Linux 与 macOS。旧 Linux 尝试在 `build-firehose.sh` 因本地编译器拒绝四参数 `__ptrauth` 而失败。本轮 Linux 执行解析、DTC、供体及主机检查，生产任务走 `macos-26`。保持内核 → Package → 固件 → 满足卷条件后组装 Payload 的依赖关系。
- 默认 `board.toml` 与 `unixnu.lock` 仍为 21H461 对照。`576f7d1` 的 `scripts/build-iphone-kernel.sh` 对显式 `--os ios-27.0.1-24A446-iphone16pro` 重新解析本地 ArmCpu 补丁、来源为 `refer` 的 XNU `ac9718fb`、源码加密引导和四个 roots。`scripts/unixnu/kernel.py` 的 `archive_plan` 在无显式 `component:` 列表时加入所选组件。Job `150666738035` 记录 ArmDTPlatform、ArmCpu、两项 CoreCrypto 及 pthread 都执行了构建。仅 `--skip-prelink` 成功的产物属于源码构建。
- **watchdog 更正。** XNU `pexpert/arm/hwtrace/hwtrace.c` 第 475–504 行用 `DEVELOPMENT || DEBUG` 选择可写的 `PE_arm_debug_panic_hook`，Release 才是只读 NULL。24A446 的 `-panic_notify` 注册路径对旧回调执行原子比较交换，另一个消费者 ProcessorTrace 在同一对象上执行 `casa`。`panic-hook.toml` 固定 GOT、注册函数片段与供体摘要。`576f7d1` 仅接受原生可写 `__DATA,__data`、独立入口及 IA/`0x2abe` 初始化，拒绝只读对象。此前按 HWTRACE 判定的结论已撤销。
- **立即 IPI。** `b547fe1` 核对 AppleARMPlatform 的认证导入和 60 字节函数体，新增 `shennong_signal_cpu`。按 XNU `osfmk/arm64/machine_routines.c` 第 1415–1425、1669–1681 行解析物理 ID，再核对完整 ID 和注册状态。按 `osfmk/arm/cpu_common.c` 的发送顺序经 `PE_cpu_signal` 调用 ArmCpu `5f370269`。本地主机夹具覆盖中断原为开启或关闭、未知 ID、掩码别名、未初始化、未启动和源或目标缺失。硬件投递待验证。
- 复现使用 `bash scripts/check-host.sh "$U" "$OUT" 99202edd` 和 `python3 scripts/check-iphone-prelink.py "$U" --kernelcache "$KC" --verify-reviewed-donor-only`。`$U` 为固定上游，`$OUT` 为仓库外新目录，`$KC` 为本地已解压的固定供体。55 项测试与 14 个领域通过，供体侧确认 92 个函数、23 个认证导入、7 个方法槽及 watchdog。macOS 生产流水线在独立 checkout 依次运行 `bash scripts/build-iphone-kernel.sh "$U" "$OUT" fileset`、入口检查和 `python scripts/check-iphone-prelink.py "$U" "$OUT"`。

### 正式 ARM64e 构建与验收

`iphone-kernel.yml` 的 `workflow_dispatch` 选择 `production`。对应源码提交均已推送。下表列出 macOS 编译、链接与入口审核通过后，严格预链接返回 1 的结果。供体 SHA-256 为 `fa07057bf34f33af1ec26681ad0c87c13e5aaa548a300740eddb0e92876e5f95`。核对 Actions 工件 ZIP 摘要及两份 JSON，22 个依赖全部保留。`kernel/kernel.macho` 是独立源码构建的预链接输入。`strict-prelink/kernel.reviewed.json` 的 `candidate_written` 和 `runtime_qualified` 均为 `false`。

| 源码提交 | 生产运行及诊断工件 | macOS / Xcode / iPhoneOS SDK | 源码输入 SHA-256 | 初始 → 复核后 | 本次通过的绑定 |
| --- | --- | --- | --- | --- | --- |
| [`576f7d1`](https://github.com/YX2748198202-lab/UniXNU-shennong/commit/576f7d14bcc3d96ac5a1b6d245ac47c9c3f602c8) | [49136371152](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/49136371152) · `16685633998` | 26.7.3 / 26.6 / 26.5 | `1a99ed0ad1da4684c4e03de9b1c7e3494def0f83d2db3fea7c3985d38e563b1d` | 146 → 8 | watchdog |
| [`b547fe1`](https://github.com/YX2748198202-lab/UniXNU-shennong/commit/b547fe197cfc16108047a5ca585ad7b1fe46c1f8) | [49137833043](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/49137833043) · `16686698582` | 26.7.3 / 26.6 / 26.5 | `64750fb3fb3677c28a1af88643827426bf292990a3dda27dbf2578d9de65ab29` | 146 → 7 | 立即 IPI |
| [`c8ef5d6`](https://github.com/YX2748198202-lab/UniXNU-shennong/commit/c8ef5d6b73cafcd97d9bbf5c89ff4dab52f9141c) | [49138991277](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/49138991277) · `16687350969` | 26.7.3 / 26.6 / 26.5 | `ffc57affac1d2ed5cc85a745abb67d46f8e08af074076fadd2faaf7c5c1007b4` | 146 → 6 | AppleImage4 存储 |
| [`c85e8b9`](https://github.com/YX2748198202-lab/UniXNU-shennong/commit/c85e8b99e06e4a45f0641525ee49ffea1d5e6fba) | [49139843135](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/49139843135) · `16687718045` | 26.7.3 / 26.6 / 26.5 | `62d7fa00caac7c7b3a3ca74286c742aa6ea790e7f5815fb353faa41492f6ff20` | 146 → 5 | 平台字典 RPC |
| [`dcdbbcc`](https://github.com/YX2748198202-lab/UniXNU-shennong/commit/dcdbbcc0672d35c0994b8db4c5fe364b601e9781) | [49143146861](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/49143146861) · `16689441524` | 26.7.3 / 26.6 / 26.5 | `78000f6e6f89d776c7724a34b220a733bce658e1064a8298a93daed75564f261` | 146 → 5 | 休眠引用消失，新增 PMGR 复位时间 |
| [`089bc2e`](https://github.com/YX2748198202-lab/UniXNU-shennong/commit/089bc2e9d05f372fd488adb3a540eab4a87ee3e9) | [49145825755](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/49145825755) · `16690675684` | 26.7.3 / 26.6 / 26.5 | `85dd178dfffb52a995ddeb5cdac593bfd4ef136cb7c51c1bb55e1422f4c38f8e` | 146 → 4 | 休眠/复位 Host 路径；四个 Image4_V2 未解析 |


### 官网设备目录同步状态

设备仓库 `main=e975ab4c9feffb0d5b0eed266cf0697e0cf2d7be` 的 `porting.toml` 已用 UniXNU 当前 `46e733132a52b16fb92f12802cfbe244814e6f2b` 的正式 `porting-record.py` 验证通过，14 个领域均有证据字段；仓库 `unixnu` topic 存在。上游 `devices.toml` 与已生成 shennong 页面目前仍固定于旧设备提交 `acea8aa2dd5d2d591128a572cfdc87802532728b`，旧组件/profile 摘要不代表当前 `main`。

上游同步 Run `49065231013` 在 `Discover repositories and render records` 失败：`device catalog: 'evidence'`，发布阶段跳过。上游 validator 对未要求证据的状态允许 `evidence` 字段省略，但 `render()` 曾直接索引该键；最小有效记录已复现相同 KeyError。提交到 fork 的 [UniXNU PR #370](https://github.com/UniXNU/UniXNU/pull/370) 修正为空列表并加入英文/中文回归测试。PR branch commit `860e3641d70bc88fa558acae8c5eafa2eb084282`；检查工作流处于等待上游批准状态。因同步失败尚未被修复并运行，不能声称官网已更新。合并后需重跑/等待目录同步，并核对生成页引用的设备 commit、profile 与 components。

### 最新 iOS 27 严格预链接

Run `49145825755`（Artifact `16690675684`，源码提交 `089bc2e9d05f372fd488adb3a540eab4a87ee3e9`）在 macOS 26.7.3 / Xcode 26.6 / iPhoneOS SDK 26.5 完成源码编译、链接及入口审核。闭包 22 项，初始未解析 146 项，审核后剩 4 项；`kernel.json` 输入 SHA-256 `85dd178dfffb52a995ddeb5cdac593bfd4ef136cb7c51c1bb55e1422f4c38f8e`，reference SHA-256 `7d65de39c31ae4ad19b20f9f5ceb715757ba9b262e6e60998643c07bdc7da18c`，`kernel.reviewed.json` SHA-256 `cc6a7027c834813699aedbffc433a0fa3897d56a46cdc007293d73172e00d184`。剩余地址 `0xfffffff00b11beac`、`0xfffffff00b11bf24`、`0xfffffff00b11bf90`、`0xfffffff00b11bfb0` 均为 Image4_V2；门禁退出 1，`candidate_written=false`、`runtime_qualified=false`。因此没有正式 Fileset、Payload 或可用于 Xiaomi 14 Pro 的 iOS 27 镜像，未进行该路线真机测试。PR #102 在 `39b10b0` 的 Porting record 与 macOS/Ubuntu 配置自动检查通过。最近一次正式 production 构建是源码提交 `089bc2e` 的 Run `49145825755`，严格预链接因同一四项 Image4_V2 阻塞而失败；后续记录/测试更新不改变此结果。远端 `main` 未改变。

### 实现和未验证部分

- `c8ef5d6` 校验 AppleImage4 的唯一调用点 `0xfffffff008fd648c`。供体向函数传递长度指针，返回后检查长度至少为 912、地址按 8 字节对齐。XNU `bsd/sys/code_signing.h` 第 404–412 行定义跨后端接口，`bsd/kern/code_signing/xnu.c` 第 178–189 行和 `EXTERNAL_HEADERS/img4/object.h` 第 82 行提供 5,120 字节存储。只在原生 `_kernel_image4_storage_data` 直接调用唯一的 `_xnu_image4_storage_data` 时映射。没有改变认证、信任或监视器配置。
- `c85e8b9` 根据供体 `__LINKEDIT` 中 `SymbolsSets` 的 `com.apple.kpi.iokit` 导出名、`0xfffffff00b2ab224` 的指令和 `0xfffffff00700ffa0` 的消息常量识别 `IOService::CallPlatformFunction`。该接口传输字符串、等待标志、输入及输出字典，支持 `OSDispatchMethod`。按固定 XNU `iokit/IOKit/IORPC.h` 第 176–235 行及 IIG 的 `SetProperties`、`CopyProperties` 规则实现客户端，检查 140 字节请求、84 字节回复、描述符计数与对象类型。远端服务、标志 `0x100` 在目标接收端的语义、实际字典往返均未验证。
- **休眠与复位时间。** 24A446 `AppleARMPlatform` 通过 `0xfffffff007f0c188` 调入 `0xfffffff00ad3c5b8`，使用 `osfmk/arm/cpu_data_internal.h:233` 的同一休眠标记。`dcdbbcc` 保留 `osfmk/arm64/cpu.c:1022–1160` 中的同步和时钟处理，在非虚拟平台接入 ArmCpu `5f370269` 的定时等待和次核 PSCI CPU_OFF。启动核通过 `osfmk/arm/arm_init.c:710` 的 `arm_init_cpu` 恢复。iPhone 构建改用 `shennong-timed-sleep.patch`。默认不启用休眠，要求显式 `platform-sleep=1` 和非零 `platform-sleep-wake-after`，还需要 GIC、计数器和 PSCI。定时中断、次核 CPU_ON、复位向量与唤醒均未实测。
- **自动匹配变化。** `dcdbbcc` 的初始报告没有休眠目标，自定义绑定检查只处理了未解析项。ApplePMGR `0xfffffff0080e3a40` 新增一处未解析，数量仍为 5。`0xfffffff0092bf6ac–0xfffffff0092bf6b4` 读取连续时钟，减去经过时间再调用 setter。目标 `0xfffffff00ad44a38` 和休眠路径 `0xfffffff00ad3c630` 写同一时间戳。`osfmk/arm/machine_routines.h:763–771` 说明了这个契约。无法仅由两份报告判断上一次自动匹配的原生地址。
- `089bc2e` 让 `ml_set_reset_time` 在不声明硬件持续计时的配置下原子保存时间戳，读取端沿用 `kern/clock.c:1726–1745` 的 `mach_continuous_time()`。未知或未来时间返回 `UINT64_MAX`。初始值和休眠时失效分别由 `arm64/cpu.c:1008,1051` 设置。对存在未解析项的复核流程，即便自动匹配成功也要核对休眠和复位入口、原生调用及写入。只对 Host 链接负责，尚无实机计时证据。

### 24A446 Image4 依赖

`089bc2e` 的 `--verify-reviewed-donor-only` 在上述固定供体上检查 94 个函数、25 个认证导入、7 个方法槽、watchdog 和独立的 Image4 调用链。`com.apple.security.Image4` 的四个导入均经 `__auth_stubs` 和 `__auth_got` 指向供体内核，共用 `0xfffffff00b11bfe0`。下表为供体静态证据，运行时接口及认证结果仍未验证。

| 选择号 | 调用点 | 供体入口 | 参数和行为 |
| --- | --- | --- | --- |
| `0x34` | `0xfffffff00a869a44` | `0xfffffff00b11beac` | 域、摘要、长度 |
| `0x35` | `0xfffffff00a869f1c` | `0xfffffff00b11bf24` | 单个域，更新 nonce |
| `0x36` | `0xfffffff00a86a180` | `0xfffffff00b11bf90` | Diavlo Root CA，两个缓冲区，经 `0xfffffff00b11e068` |
| `0x37` | `0xfffffff00a86a1b0` | `0xfffffff00b11bfb0` | 本地策略，一个缓冲区，经 `0xfffffff00b11e1a0` |

- 供体注册点 `0xfffffff00a8697fc` 传入 `0xfffffff0083ac7f8` 的六个认证回调。第一个回调检查 1,168 字节缓冲区及监控器类型 1。两项 nonce 回调依赖 PPL 上下文和可变缓冲区，缺失时进入错误路径。`bsd/sys/code_signing.h:37–39` 区分 NONE、PPL 和 TXM。不能将注册表直接当作四项服务。
- 固定 UniXNU `patches/xnu-12377/darwin26-kpi.patch:438–458` 仅保留接口表。XNU `bsd/kern/code_signing/xnu.c:360–387` 的传输、回收和 trap 在没有监控器时会 panic。`EXTERNAL_HEADERS/image4/cs/traps.h:115–146` 描述的旧版设置操作使用 nonce 及其加密形式。旧接口与摘要请求的等价性未证实。上游 `46e73313` 的 macOS 27 Profile `macos-darwin26-kpi.patch:319–365` 对有效请求也返回失败码，未采用。
- 后续需要能执行真实策略验证的后端，确认受保护存储的初始化、缓冲区转交和回收、失败码传播。屏幕输出、正式 Fileset、根卷认证及用户态仍无本路线验收证据。
- **SM8650 secure-call 源码核对（2026-12-14）。** MiCode `Xiaomi_Kernel_OpenSource` 的 shennong 分支固定于 `317e609aa4fb956c3aff565b62215e5a8041ca0c`。`drivers/firmware/qcom_scm.c:241–260` 与 `qcom_scm-smc.c:210–282` 实现通用 Qualcomm SCM/SMC 命令与参数传递；`qtee_shmbridge.c:107–143` 控制 QTEE shared-memory bridge。对这些相关路径的定向检索未发现 `Image4_V2`、`txm_image4` 或 `SPTM` 合约。此证据说明该公开 Linux 源码没有提供可直接绑定的 Apple TXM 接口；不证明二进制安全固件中不存在未公开服务。保持四项 unresolved，不以 SMC 形状相似作为语义等价。 [固定源码](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/317e609aa4fb956c3aff565b62215e5a8041ca0c/)。
- 官网参考设备 houji 的 `58363cf3` 符号表对 AppleImage4 使用了诊断探针。当前分支只接受上述公开存储 API，未导入其他设备的探针、绑定或硬件参数。

### 空间回收

旧工作区未提交文件已归档并逐文件比对。仅移除产物目录中已逐字节哈希核实、无引用的 71 份历史 QEMU 变量盘、12 份 FAT 回读副本与 3 份主机启动夹具，保留 10 份原件。清理前后可读目录 `du` 为 91,935,985,664 → 86,411,710,464 字节。删除清单按分配块计 5,524,410,368 字节，约 5.15 GiB。8 个无权限的历史构建子目录均未统计或修改。明细与备份留在仓库外 `baseline-20261214.X5XrCNvE`。实机证据、供体和已知候选均保留。

## iPhone 24A446 正式内核接力

- **预链接输入配置化（`62b3c129`）。** 四个 production roots 已从脚本常量迁入固定 24A446 Profile 的 `[kernel.prelink].roots`，严格门禁保持不变。该改动不解除 unresolved，不生成 production kernel，也未进行真机测试。

- **正式 production 预链接复验（Run `49090983778`）。** 提交 `62b3c129d2849789c90b6112f5fa3b744445b366` 的 macOS Runner 在严格步骤确认 roots 配置已生效。闭包为 22 项，初始未解析 146 项，已有审核映射后剩余 9 项，报告为 `candidate_written=false`、`runtime_qualified=false`，退出码 1。源码输入 SHA-256 为 `7b8862d7d368c25196d29323b6e9d1263e0242a7b9c376ebe2cde273149e7596`，reference SHA-256 为 `311f032e973ec06908a45e37b38735afee6d233574be485d8258795584326e4c`。这次仍未生成正式内核、Payload 或真机候选。

- **严格预链接诊断工件（Run `49093003902`）。** 提交 `2da65a23e19e07a0a9056be69dc320f97fb15d82` 的 macOS Runner 完成源码构建和入口审核，预链接退出 1，工件 `16668031826` 已成功上传。`kernel.reviewed.json` 的 9 个最终目标是 AppleARMPlatform 的 `0xfffffff00ad3c5b8`、`0xfffffff00ad45084`、`0xfffffff00b2ab224`，AppleARMWatchdogTimer 的 `0xfffffff007044478`，Image4 的 `0xfffffff00b11beac`、`0xfffffff00b11bf24`、`0xfffffff00b11bf90`、`0xfffffff00b11bfb0`，以及 AppleImage4 的 `0xfffffff00b4182c8`。`candidate_written=false`、`runtime_qualified=false`，没有正式内核或真机候选。

- **历史构建（2026-12-13，北京时间）。** PR #100 源分支提交 `bb9cb803fe43fa8360d342a740f02a16a77b7551` 已由 macOS Runner `49079630773` 验证独立 `kernel-entry` 构建的血缘清单和 GitHub Actions 工件上传。工件中的源代码 Kernel Entry 为 25,724,808 字节，SHA-256 `45cb5f9112ae82048e280d7ce51b85aa7592876737a6f0ddc8f4f2dfd23318f7`。该候选仍标记为源代码入口、未严格预链接、未通过运行时资格检查、未做真机测试。正式生产路径仍有 9 个未解析目标，`candidate_written=false`、`runtime_qualified=false`。`main` 保持 `7c5ac4660c2bf180706c77db6de15956e33b08f5`，本提交尚未合入 `main`。
- **历史构建（2026-12-12，北京时间）。** Bring-up 第 5 阶段 Kernel Entry。PMGR 两处原生入口已由 macOS Runner 48834869272 复验，严格预链接从 11 降到 9，仍未生成正式镜像，当前路线真机测试次数为 0。预链接清单 `88c01ffe3014c0d7b694a290d1a47c768108d554` 与 watchdog 证据提交 `1137519b24aee2b070cbb879ea0a5c77000595c9` 已合入 `main`。PR #96 的远端合并提交为 `72d2641d1994ebad9eec371c7d9f1af87b8e1adb`，PR #98 的远端合并提交为 `f3e4e24e5b3d7fce1d4dc14d1a06b6ee51e3a5c0`，父提交和文件树均已核对。
- **验证级别。** L3 源码构建子项通过。首个正式候选仍等严格 fileset 发射，详情见 [预链接阻塞](#24a446-严格预链接阻塞2026-12-12)。

2026-12-07，北京时间；基线 `b1e8421edf3063fb89a4f4f5316bcc4d16d255cd`，上游由 `upstream.rev` 固定。

- **已验证（L3 的源码子项）。** [macOS Runner 46172507237](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46172507237) 完成 `iPhone17,1/d93ap`、iOS 27.0.1 `24A446` ARM64e 源码编译、链接及入口审核。`python scripts/check-iphone-prelink.py "$UNIXNU_SOURCE" "$SOURCE_OUTPUT"` 在 22 项依赖闭包中报 147 处未解析引用，六项元类槽加入审核映射后剩 129 处，退出 1，`candidate_written=false`、`runtime_qualified=false`。正式 Payload、真机启动和 iOS 用户态均未验证。
- **历史真机范围。** [旧移植记录 §27、§30](https://github.com/YX2748198202-lab/UniXNU-shennong/blob/acea8aa2dd5d2d591128a572cfdc87802532728b/docs/agent-progress.md#27-2026-11-11-凌晨ios-27-内核首次编译成功fd44-上机) 与 [macOS Runner 42904596191](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/42904596191) 记录了 94,552,064 字节的旧混合内核、192 MiB Payload 和派生诊断镜像的真机尝试。并非小型独立探针，但也不是当前严格预链接路线的候选；未证明完整 iOS 启动。下节 `21H461` 结果只属于 iPadOS 源码对照。
- **本轮 macOS 构建（L3 源码子项）。** `cd94aceacabbe95a7e513f6b61eb2f5cdd27acfc` 的 [Runner 47809904122](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/47809904122) 通过原生 ARM64e 编译、链接和入口审核。构建输入 Mach-O 为 24,372,680 字节，SHA-256 `c3eed23a719566be7bcaeb31fb1abe724c56e9d341cec6a5152525d245b71418`。入口审核读取 TG0/TG1 为 4 KiB，实机先决条件仍待确认。
- **严格预链接。** `_gIODTPHandleKey`、`_gIOParentMatchKey`、`_gIOAllCPUInitializedKey` 在 donor 与原生 XNU 中均验证了相同初始化，修复四处引用。预链接由 129 降至 125 处未解析引用，涉及 97 个函数入口和两个数据目标。退出 1，`candidate_written=false`，`runtime_qualified=false`。主机 29 项测试和 14 个 Porting Record 领域通过。
- **GitHub。** [PR #70](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/70) 的 Porting Record 与 Ubuntu/macOS 配置检查通过，已核对远端 `main` 的合入提交 `2a9770f5330a93eaea70a1c14eec94329c587d74` 和交付文件树。
- **日志函数预链接。** [macOS Runner 47828222539](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/47828222539) 对应提交 `dbb6db2af6d30fc84babc08d3ccd591481d7804d`。供体 `printf`、`vprintf` 的完整函数哈希与固定 XnuPrelink 的审核记录一致。源码编译、链接和入口审核通过，原生映射修复七处引用。Mach-O 为 24,372,680 字节，SHA-256 `fd42c03bcafc785de6a26f729fc713ba5f3bec7f8b4ce39775f7f5527b2919d3`。严格预链接退出 1，剩余 118 处引用（95 个函数、两个数据目标），`candidate_written=false`，`runtime_qualified=false`。主机 30 项测试通过。
- **本轮 GitHub 交付。** PR #71 的 Porting Record 与 Ubuntu/macOS 配置检查通过。已核验远端 `main` 合入 SHA `483c55c7a11371ac0602eb91cdb5714e0a33ffac`，交付提交为 `b9f5c5dc43b36d25cbc11ccede4dd48c01460d5c`，文件树一致。
- **VM/VFS/sysctl 绑定复验。** [macOS 47851262283](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/47851262283)（`941dea7472417a4cf983bb551459242346e64e25`）的原生文件通过入口审核，`vm_map_page_mask`、`vnode_lookup`、`sysctl_handle_opaque` 各闭合一处引用：118 → 115。固定 donor 的完整函数指纹、第五参数和 `sysctl_req` 的回调与 `newptr` 布局均已核对。
- **VFS SMR、日志、CRC 和 CPU 查询复验。** [macOS 47855898030](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/47855898030)（`ae28110a2585ec6d23a7a890bc7823b7f9d7bab2`）重新编译、链接并审核 24,372,680 字节的 ARM64e **预链接输入**，SHA-256 `68019d1165eb6b8b82dd8aa405aa3d0c53e89897d419492504377d096dc03a04`。确认 APFS 的两处数据导入指向带 TUNABLES/ZALLOC 注册的原生 `__vfs_smr` 对象，不是指针槽；另验证 `smr_leave`、`kprintf`、`crc32`、`cpu_number`、`ml_get_cpu_number` 和 `ml_get_max_cpu_number`。本批实际闭合 19 处：115 → **96**，余 86 个函数入口和一个数据目标，22 项依赖闭包不变。严格预链接退出 1、`candidate_written=false`、`runtime_qualified=false`；主机回归 31 项，Porting Record 14 个领域。未触碰手机。
- **边界及下一项。** 看门狗的 `function-panic_notify` 注册所需数据对象仍 UNKNOWN；`mach_continuous_time` 的原厂实现读取 Apple 专有计数器，不以同名函数冒充相同启动和睡眠语义。新一轮从这 96 处开始。固定 DarwinBoot `5243c68e` 的 README 称不支持 MH_FILESET，但该提交的 `DarwinBoot.c:133-284` 已有根段、成员和入口校验；须对严格发射的实际成品回读，不能据此认定已能引导。
- **交付核验（2026-12-07，北京时间）。** [PR #72](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/72) 的交付头 `7ec3d1213833f46df4ffeff3fc0afa82c5f6fc69` 已合入 `main` `64e566f4523fa424189312621680a402c6e9b87f`。GitHub API 核验祖先与交付文件树一致，Porting Record 与 Ubuntu 通过；代码头 `ae28110a` 的 macOS 配置亦通过，最终补录证据后的 macOS 配置检查仍排队。
- **CPU/cluster 与 VFS 复验（2026-12-08 北京时间）。** [macOS 47860072670](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/47860072670)（`1a09933e8d1eeb3f6e680e84b1cedc2ad8725d37`，[PR #73](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/73)）重新编译、链接和审核 ARM64e 入口；24,372,680 字节是预链接输入，SHA-256 `4f22c4a82ba1db007be8f1b348e915d832bd5f8c439b0f057fcca3d648427f6c`。确认 `ml_get_cluster_number`、`ml_get_cpu_number_local`、`ml_get_cluster_number_local`、`vnode_getfromfd` 四个原生绑定各消除一处。22 项依赖闭包不变，96 → **92**，余 82 个函数入口和一个数据目标；`Incomplete pairing: 92 unresolved references`，退出 1，`candidate_written=false`、`runtime_qualified=false`。其中 AMFI 37、APFS 15、AppleARMPlatform 13；签名监视器依赖不因同名或默认返回值而放行。
- **DarwinBoot 主机检查边界。** 严格发射后先核对输出字节数、SHA-256、无未解析/无桩函数，再调用固定 DarwinBoot 生产解析器。主机夹具确认有效 ARM64e fileset 通过、篡改成员地址（即使重新算 hash）拒绝；本轮无目标成品，实际成品的解析和设备装载均未执行。

- **交付核验。** PR #73 的交付头 `19c104589339d684b4919b6b3fb0f54ae0988880` 已纳入 GitHub `main` `8ee639b86ebac032c7e87acc8d42b6b5973c1a51`，API 核验合并父提交与文件树一致。首次 PR 检查因配置领域未同步证据而退出 1；修正后，PR 的 Porting Record、Ubuntu 与 macOS 配置检查均通过。
- **APFS 与 ARM 平台绑定复验（2026-12-08，北京时间）。** [PR #74](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/74) 的 `3ede3e6e88e622d3dfca098f1e9d4f7a40ab8af1` 由 [macOS 47868002691](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/47868002691) 复验。首次 Runner 未分配，无执行步骤；第二次源码编译、链接和入口审核通过。预链接输入 24,372,680 字节，SHA-256 `a62b3df4f1ba7cb59ee5ca656593d6812d2ddb7f4fae400fd6aa45a98cc2012d`，不是完整内核。原生 `cluster_max_io_size`、`ml_get_wake_timebase` 完成绑定，22 项依赖内未解析引用从 92 降至 90（80 个函数入口和一项数据目标）。退出 1，`candidate_written=false`、`runtime_qualified=false`。这不验证硬件 I/O 或挂起恢复。

- **正常 Payload 失败已复现（2026-12-08，北京时间）。** 基于设备版本 `cb9c58d` 与固定 UniXNU `e7bddb9a`，解析独立 iPhone profile，用不含机器码的测试输入调用上游 `payload.build`。板 DTS 经 `dtc` 编译后，`scripts/unixnu/devicetree.py:302–307` 拒绝生成 ADT：`ADT handoff requires one contiguous DRAM range`，退出 1，没有生成 FAT 或封装报告。这个测试不使用 24A446 内核成品。匹配所记录 OS4 OTA 的 `unpack/merged-base-00.dtb`（SHA-256 `6088a2918537d7d20f5d9f22b47c187b5f0800d4c98d2688977d74f1d2dc45f1`）经 `fdtget -t x FILE /memory reg` 返回 `0 0 0 0`。旧 OS3 ABL 屏幕报告 15 个非零段，只列四段；较早 Recovery 记录了 14 个 System RAM 区间，未保存原始 ABL FDT。不能拼连续区间，也不能拿旧 ADT 或 Recovery 内存图替代当前 ABL 所有权。固定 XNU `osfmk/arm/arm_init.c:558–582` 区分内核管理范围与整机 DRAM；需要确认两者及保留区，不能只放开生成器。
- **FAT 字节回读。** `python3 scripts/check-iphone-payload.py PAYLOAD_IMG PAYLOAD_JSON STRICT_FILESET_SHA256 BOARD_ADT` 从正常 FAT 的 `EFI/UniXNU/Payloads` 回读内核和 ADT；以严格 fileset 的 DarwinBoot 审核摘要为独立输入。Host 使用固定 `payload.write_volume` 的实 FAT 夹具通过原始二进制回读、拒绝替换内核、拒绝替换和缺失 ADT。此检查不验证 ADT 物理布局、BootShim/UEFI 行为、写入路径或真机启动。正式封装使用显式 `--kernel`，不可混入诊断改写、安装、Data 种子或 GPU 插件；镜像未生成。

- **同步核验（2026-12-08，北京时间）。** PR #74 交付头 `2f927bc4f5932535eff051cc4018e8aa2e44024e` 是远端 `main` 合入提交 `f9b7858626bb94c3ef31d3f94be900868890ffef` 的父提交，文件树一致。Porting Record、Ubuntu 和 macOS 配置通过。本地 `scripts/check-host.sh` 通过 35 项；不上传运行日志或内核产物。官网固定快照不随此次 GitHub 合入更新。

- **IOCPU 实现匹配（2026-12-08，北京时间，基线 `f9b7858`）。** 固定供体 `fa07057b` 的 AppleARMPlatform vtable 在偏移 `0x168` 处引用 `IOCPU::serializeProperties`。用 XnuPrelink `440589b0` 回读完整函数摘要及链式修复（IA key、地址多样化、discriminator 215），与该 kit 的 `fixtures/fileset-24A446-symbols.json` 和 XNU `ac9718fb` 的 `iokit/Kernel/IOCPU.cpp:468–480` 对照。严格预链接仅在原生方法入口唯一且 `__ZTV5IOCPU` 同槽认证元数据一致时接受。[macOS 48032395137](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48032395137) 对提交 `62ecdfba1cee884c4186844a83951dbd69843666` 完成源码编译、链接和入口审核。供预链接使用的 ARM64e Mach-O 为 24,372,680 字节，SHA-256 `ab030676b47ba860e2fd9e47d2ebb521ba710929c09a562d66b629b9bd5a7ee3`。日志确认原生认证槽通过，剩余引用 90 → **89**（79 个函数入口和一个数据目标），AppleARMPlatform 由 12 降到 11。22 项依赖闭包不变，退出 1，`candidate_written=false`、`runtime_qualified=false`。36 项主机单测及 14 个 Porting Record 领域通过。
- **内存交接复核。** DarwinBoot `5243c68e` 的 `DarwinBootPkg/Driver/DarwinBoot.c:960–969,1058–1068` 区分完整连续分配与带排除表的窗口。后一分支依赖 XNU 消费排除表。当前 iPhone profile 的补丁序列未引入该实现。扩大窗口或启用排除表均需重新核对 XNU 消费契约与本机实际保留区。本轮 Windows 平台工具的 ADB 与 Fastboot 各退出 0、均未枚举到手机。当前系统内存表仍待采集。

- **交付核验（2026-12-08，北京时间）。** `git ls-remote` 确认 GitHub `main` 为 `0fedbdc402f43d8fab0dab864366178660565fbb`，包含交付提交 `0f71e0732c78e70fa353b4895c34ce4a9db9a610`，且文件树一致。PR 的 Ubuntu、macOS 配置与 Porting Record 均通过。 [PR #75](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/75)
- **IOCPU 属性槽复验（2026-12-08，北京时间）。** `7c8c53aefce6909e3d025057433c317518b3f213` 通过源码编译、链接和入口审核。预链接输入 24,372,680 字节，SHA-256 `854250e20d2440d70fd7b7ee3ec473a902b31e925d4db2067260b3f9144c69cb`。`IOCPU::getProperty`（`0x118`，discriminator 33515）和 `IOCPU::setProperty`（`0xc8`，17784）的原生 `__ZTV5IOCPU` 认证槽均通过。AppleARMPlatform 11 → 9，未解析引用总数 89 → **87**（77 个函数入口及一项数据目标），22 项依赖闭包不变。严格预链接退出 1，`candidate_written=false`、`runtime_qualified=false`。还没有目标内核成品供 DarwinBoot 回读或实机验证。 [macOS 48038719306](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48038719306)

- **PR #76 交付核验（2026-12-08，北京时间）。** GitHub API 确认远端 `main` 为 `d1a330c93f15f8e948ea1b3fe9cbb04c8c0c6190`，同时核对交付父提交 `b35329485dc4bdb39e70b4327bafd269cbf4a250` 与合入后的文件树一致。36 项主机测试、Ubuntu 与 macOS 配置检查及 Porting Record 通过。 [PR #76](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/76)
- **IOStorageFamily 导入（2026-12-08，北京时间）。** 基线 `d1a330c9`。用固定 XnuPrelink `440589b0` 的 `kc_image` 与 `llvm-mc --disassemble --triple=aarch64 --mattr=+pauth` 核对两处 284 字节的 DriverKit 方法。供体写入的回复 ID 分别为 `0xab6f76dde6d693f2`、`0x98e715041c459fa5`，与固定 XNU 的生成物 `IOService.h:614–615`、`IOService.iig.cpp:5324–5396` 一致。两处 IOStorageFamily 认证导入均为 IA、地址多样化、discriminator 0。[macOS 48044264131](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48044264131) 对提交 `ee507de3823de29c19e1a0a3dfb84b8ad99d3423` 的源码编译、链接和入口审核均通过。24,372,680 字节的预链接输入 SHA-256 为 `0473a6c6df4fab0c153f3635e91605957d6385ed42565a3f4b7f0c4f13a8cfcb`。两个原生入口均列入 `verified_function_bindings`，`unavailable_function_bindings` 为空。IOStorageFamily 4 → 2，总计 87 → **85**（75 个函数入口与一项数据目标），22 项依赖闭包不变。严格预链接退出 1，`candidate_written=false`、`runtime_qualified=false`。正式候选与新实机结果均待验收。
- **OS4 内存交接（2026-12-08，北京时间）。** 固定 UniXNU `e7bddb9a` 的 `profiles/os/macos-27.3-26C5035r/patches/xnu-12377/window-memory-excluded-ranges.patch` 在 iPhone XNU 工作树运行 `patch --dry-run --fuzz=0 -p1` 通过。ADT 仍需有来源的 DRAM 范围。DarwinBoot 的 UEFI 排除表只描述内核分配窗口，整机内存与保留区归属仍待取证。

- **PR #77 交付核验（2026-12-08，北京时间）。** GitHub API 确认远端 `main` 为 `35e4529fb08dae8c8398a45c23251714b9f29ba8`，包含交付父提交 `fe1113408042cc1c40209073f314d926362e15f0`，文件树一致。Porting Record、Ubuntu 和 PR 的 macOS 配置检查通过。WSL 默认环境的 Git push 超时退出 124，随后通过 GitHub Git Data API 快进功能分支。清除该命令的代理环境后，Git fetch 成功且本地 `origin/main` 与 API 一致。 [PR #77](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/77)

### 正式固件组件与装载布局（2026-12-08）

基线 `35e4529fb08dae8c8398a45c23251714b9f29ba8`，UniXNU `e7bddb9a`，DarwinBoot `5243c68e`，Mu Basecore `cfb93724`。在 WSL 上用 Clang 21.1.8 和固定 BaseTools 源码运行 `JOBS=4 bash scripts/build-uefi-components.sh "$UNIXNU_SOURCE" "$MU_BASECORE" "$NEW_OUTPUT"`。从固定提交归档源码，输出写入仓库外新目录。DarwinBoot DSC 的隔离副本添加 `-ffile-prefix-map`，消除断言字符串中的构建路径。两次构建及 PE 回读均退出 0，四件逐字节一致，无本机源码路径。回读确认 ARM64、非零入口、预期的 EFI subsystem，且没有 PE 导入表条目。

| EFI 成品（L2） | 字节 | SHA-256 |
| --- | ---: | --- |
| UniXNU | 99,328 | `33ea3f5bb7a8707b00ad229c766c6bcd839633885d535574185a8bfd5c1db2ac` |
| UniXNUDxe | 10,240 | `f440254a9f57e7acc60b057eeabbd60eb84dacfbbea7a7b1f78a44bae28280b5` |
| UniXNURamDiskDxe | 8,192 | `63e1cdb67109e656982abb22f4c09231c3b4b03efaf89f5a052f54b67d6aae95` |
| DarwinBoot | 35,328 | `d300094c0ea8108de0203b447a1fab7d3ab9f8a44bf27771e1951a1004e86bf6` |

- **装载布局（静态核对）。** 对下文 OS4 同版 OTA 的 `unpack/merged-base-00.dtb` 执行 `python3 scripts/audit-fd-overlap.py --firmware-config "$UEFI/Resources/Configs/shennong.toml" --dtb "$OS4_MERGED_DTB"`，固定固件 `874f830a` 的旧 FD `[0xa7100000, 0xa7400000)` 与 `/reserved-memory/ramoops_region` 完全重叠，退出 1。用 `scripts/build-shennong-uefi-h1.py` 中已验证的 `source-kernel-bootstrap-vm-handoff` 布局计算，FD `[0xa8090000, 0xa8890000)` 与 Image `[0xa8080000, 0xafed0000)` 均与 38 个显式静态保留区无交叠。另有 17 个节点范围未知。该投影适用于旧镜像的装载窗口，形式、大小或 initrd 变化后须重新验证。
- **GitHub 核验。** [PR #78](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/78) 的交付提交 `0037ad2b000e4533c164c096210aafd6dc0e8d27` 已纳入 `main` `70753a417b4c09a027415672ecbf1216faa2038c`，交付文件树一致。

#### 板级 FD 集成与回读（2026-12-08）

基线 `70753a417b4c09a027415672ecbf1216faa2038c`。固定板级源码 `874f830a` 和 Mu Basecore `cfb93724`。使用 Clang 21.1.8 和独立归档的 BaseTools。首次 BaseTools 编译通过，板级构建在 DEC 解析时发现遗漏运行时 Brotli gitlink（EDK II 000E）。补齐固定 gitlink 后板级构建退出 0。

```sh
python3 scripts/build-shennong-uefi-fv.py \
  --firmware-source "$UEFI" --edk "$MU_BASECORE" --unixnu-source "$UNIXNU_SOURCE" \
  --dtb "$OS4_MERGED_DTB" --out "$NEW_OUTPUT"
```

- **L3 固件构建。** 两个隔离目录复建得到相同的 8,388,608 字节 FD，SHA-256 `67dad08d72a6b6d05dea321e158244680bba0d9ff612db723d91866929c401d5`。输出目录的 `fv.json` 记录依赖版本、摘要、内存投影和构建参数检查结果。
- **固件结构回读。** 从最终 FD 回读 SEC ARM64 TE 入口（FD 偏移 `0x9038`）、LZMA 内层 FV、APRIORI 的唯一 PcdDxe 条目、23 个 EFI 模块的入卷字节和入口。包含正常菜单、注册驱动、只读 RAM Disk、FAT 和 DarwinBoot。此 FD 不含 XNU、ADT 或 FAT Payload。
- **存储设置。** 使用固定 Mu 的 BdsDxe 和空平台钩子。构建报告确定变量区使用独立 RAM 分配（`PcdEmuVariableNvModeEnable=1`、`PcdEmuVariableNvStoreReserved=0`）。参见 Mu `VariableDxe.c:624–641`、`VariableNonVolatile.c:57–68`。Capsule 的 RAM、磁盘、FMP 和重置选项为 0，保留 DXE 要求的 Capsule 架构协议并链接空实现。仅 RAM Block I/O 发布存储，`UniXNURamDiskDxe.c:182–190,294–310` 中的写接口返回 `EFI_WRITE_PROTECTED`。FV 白名单无 UFS、FTW、分区或安装组件。最终 Android 引导包、运行时分派与整条链路写入行为待验收。
- **设备只读复核。** `adb devices` 枚举到一台已授权设备，通过 `adb shell getprop` 确认 `23116PN5BC/shennong`、Android 17 `OS4.0.2.0.XNBCNXM`、B 槽和 `sys.boot_completed=1`。普通 shell 读取 `/sys/firmware/fdt`、`/proc/iomem`、设备树的 `memory/reg` 和 `chosen/linux,initrd-*` 被系统拒绝。文件可见性不提供地址或范围。当前 ABL 内存归属和新引导包的 initrd 位置仍为 UNKNOWN。
- **下一步。** 补齐严格 fileset 预链接，取得当前固件的内存范围和保留区证据。完成 ADT、只读 FAT、Android 引导包的联动回读与逐核 ARM64e 核验后，临时启动带实际内核的候选。当前尚无新实机启动结果。

- **PR #79 同步核验。** `git fetch` 更新 `origin/main` 至 `31e303aa3bc445f0631097cd3ad4605c7042557d`。`git merge-base --is-ancestor d4685cf origin/main` 退出 0。合入前的交付树与远端树相同。

#### 正式 Android v0 封装入口（2026-12-08）

基线 `31e303aa`。运行 `python3 scripts/build-shennong-iphone-bootimg.py --help` 查看输入。入口要求预链接报告无未解析项或桩，并用固定 DarwinBoot 解析实际 fileset。板级 FD 报告必须匹配同一 DarwinBoot 版本。最终从 Android 包取出 FAT 后回读 `kernel.macho` 和 `kernel.macho.adt`，以内核解析报告以及 `--board-adt` 指定的独立板级 ADT 产物校验 FAT 和 Payload 报告。`--board-adt` 使用 `build-shennong-iphone-adt.py` 的输出，不从待验 FAT 提取。输出报告中 `initrd_runtime_layout_verified` 和 `hardware_tested` 均为 false。2026-12-12，基线 `da35a19`：实 FAT 负例中，替换 ADT 后再同步改写报告摘要，仍被独立板级 ADT 校验拒绝；验证为 L4 主机子项，不产生正式 Payload。

源码提交 `1af9f16379cc3e631aaa5443572a3d49340a71b8`。PR #99 首次 CI 失败可用 `python3 "$UNIXNU_SOURCE/scripts/porting-record.py" check --device . --base f3e4e24e5b3d7fce1d4dc14d1a06b6ee51e3a5c0` 复现，退出 1。`scripts/check-iphone-payload.py` 同时归属封装与 iOS 用户态，后者当时缺少本次变更的证据。两处均关联实际变更提交后，以同一基线执行 `scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT" f3e4e24e5b3d7fce1d4dc14d1a06b6ee51e3a5c0`，14 个领域与 46 项测试通过，退出 0。

[PR #99](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/99) 的 Porting Record、Ubuntu 和 macOS 检查均通过。远端 `main` 合入 `7c5ac4660c2bf180706c77db6de15956e33b08f5`，其第二父提交为 `3a2085332a7812a27b30b3710e0f838a2e457bf5`，文件树一致。WSL Git 默认代理连接超时（退出 128）。本次用 `git -c http.proxy= fetch --no-tags origin refs/heads/main:refs/remotes/origin/main` 拉取并快进。

- **L4 主机结果。** 使用 #79 的实际板级 FD 和匹配 OS4 的 DTB，将 48 MiB FAT 测试夹具装入 Android v0。两次独立封装逐字节一致，输出 51,888,128 字节，SHA-256 `0e5e43dff3ff8c5726ddcce0043a4a737c530022a012fcbc91323ffe62aa6d67`。AOSP `unpack_bootimg.py` 独立回读的 ramdisk 与输入一致。旧空 ramdisk H1 文件可逐字节重现。测试 FAT 的内核和 ADT 均为测试字节。正式 24A446 内核镜像仍未生成。
- **交付核验。** [PR #80](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/80) 已合入。GitHub API 核验 `main` 为 `b360502ca77e484563a5e7b404be056e1ef392f9`，包含交付提交 `fafd770fff6284f04905fe0077a22c85bf1c4811`，文件树一致。 首次 CI 指出共用封装器还需在 firmware 领域登记证据。修正后 14 个领域通过，Ubuntu 和 macOS 的配置检查成功。本地运行 `bash scripts/check-host.sh` 通过 40 项测试。清除单命令代理设置后 Git 推送成功。合入 API 的代理请求遇到 TLS 错误，直连完成合入及 SHA 核验。
- **取证边界。** 夹具的 ramdisk 头字段采用固定板级 `Resources/Scripts/mkbootimg.py:514–515` 的默认值，实际装载地址仍是 UNKNOWN。固定 UniXNU 的 `UniXNURamDiskDxe.c:230–250,319–345` 从实机 FDT 的 `/chosen/linux,initrd-*` 取得地址。本版板级 `MemoryMapLib.c:4–11` 仅建立 Image、FDT 窗口、GOP 和 GIC 的映射。`MemoryInitPei.c:120–151` 在启动 DXE 前按该表启用 MMU。SEC 传递的 HOB 目前只携带 x0。若实机 initrd 落在预映射窗口外，现有 RAM Disk 驱动会直接访问未映射区间。需要核实实际区间及其保留状态，再决定是否在 MMU 启用前添加有边界的只读载荷映射。
- **正式 shim 新增 initrd 检查（2026-12-09，基线 `7bdeb4b`）。** `FirmwareEntry.S` 在进入 FD 前已调用 `H1FirmwareMarker`。正式封装把 FAT 字节数交给该入口的 FDT 遍历，要求 `/chosen` 中 32/64 位起止唯一、范围在板级既有 FDT 映射窗口内、与 FDT 不相交、长度与包内 FAT 一致。旧无 Payload shim 与基线逐字节相同。仅拒绝不符合条件的交接，不修改地址，不新增映射，不证明 ABL 实际装载位置或保留区所有权。
- **L4 主机证据。** 45 项回归和 14 个 Porting Record 领域通过；新增合法区间及缺失、重复、错长度、越界和重叠反例。既有板级 FD 加 48 MiB 测试 FAT 的两次封装逐字节相同，AOSP 独立解包与 FAT 文件回读通过。夹具 51,892,224 字节，SHA-256 `200e04a2879f156fc11f259f612c7724f874704e453c7a6b41e7537f6429825d`；不含正式内核，未上机。
- **IOStorageFamily 定位。** 从同一个锁定供体的链式修复查得两处认证槽位 `0xfffffff008315ea0` 与 `0xfffffff008315e48`，discriminator 分别为 65334、40511。两个供体入口均在首个调用后读取对象字段 `+0x60`，分别经认证转发至虚表槽 `+0xf8` 和 `+0xa0`。仅凭转发行为尚无法确认原生类、槽与 ABI 对等。未添加绑定，上一份 macOS 预链接结果仍为 85 处未解析。

#### ARM64e 连续时钟链接（2026-12-08）

基线 `b360502c`，供体摘要 `fa07057b`，XnuPrelink `440589b0`。供体入口的完整摘要匹配固定夹具中的 `_mach_continuous_time`。AppleARMWatchdogTimer、ApplePMGR 和 APFS 的三个 `__auth_got` 槽均指向该入口，使用 IA、地址多样化和 discriminator 0。公开 XNU `ac9718fb` 的 `osfmk/kern/clock.c:1726–1745` 在没有 Apple 持续硬件时钟时使用原生绝对时钟和睡眠补偿。该板的 ARM 通用构建通过 `osfmk/arm64/machine_routines.c:2453–2466` 使用架构计数器。接入使用已编译的同名原生入口，主机回归覆盖所有认证槽及目标唯一性。
- [macOS 48074967927](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48074967927) 对 `9bc07a38c6209858ccae40a75740a8137a49fb91` 完成源码编译、链接和入口审核。预链接输入为 24,372,680 字节，SHA-256 `21db52e36263bd1faa9ba9e45ea1c23d6d6a9c807a01b127d22349edd1c04342`。预链接审核因 `_mach_continuous_time: reviewed donor function bytes differ` 退出 2。录入的摘要末段有误。
- 按固定供体和 XnuPrelink `fixtures/fileset-24A446-symbols.json` 核对后，12 字节函数摘要为 `d81a6809f44fa6dc4b5926986d74ff6c7aeec7cd278ab31bae93d2b5b4d2a2da`。用 `python3 scripts/check-iphone-prelink.py "$UNIXNU_SOURCE" --verify-reviewed-donor-only --kernelcache "$DONOR"` 在 WSL 对固定真实供体复核，退出 0，通过 23 个函数体、7 个认证 GOT 导入、3 个认证虚表槽。新增主机回归将配置中的连续时钟摘要与固定夹具比对。[macOS 48082551789](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48082551789) 对 `e989e5277fb7de41d3dbd36ed8eeede02ef4c796` 复建通过。24,372,680 字节的预链接输入 SHA-256 为 `10c6f7b6f186610c84ad3f763c0579e7842ee2281247825d2cac06d590edea0b`。23 个原生绑定通过，严格预链接 85 → 82（74 个函数入口及一个数据目标），退出 1。

- `ml_cpu_signal` 仍未绑定。供体写 Apple ACC 快速 IPI 寄存器，通用源码在未定义 `HAS_IPI` 时执行 panic，见 `osfmk/arm64/machine_routines.c:238–265`。需要先确认 ArmCpu GIC IPI 能满足其调用契约。

#### APFS/LIFS 挂载状态链接（2026-12-08）

基线 `9bc07a3`，供体摘要 `fa07057b`，XnuPrelink `440589b0`。两个入口均先获取 vnode 自旋锁，经认证读取 `vnode.vu_specinfo` 后更新 `si_flags`，最后解锁。两个入口分别设置和清除 `SI_MOUNTEDON`，对应 XNU `ac9718fb` 的 `bsd/vfs/kpi_vfs.c:2408–2422`、`bsd/sys/vnode_internal.h:179–185` 和 `bsd/miscfs/specfs/specdev.h:77–108`。Clang 计算得出字符串鉴别器 622，与两段供体指令一致。APFS 和 LIFS 的四个 `__auth_got` 槽均为 IA、地址多样化、discriminator 0。预链接检查供体摘要和四个槽后绑定同名原生函数。[macOS 48082908514](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48082908514) 对 `f5b6ae2386447cc06be04c7c13f69372fd49ee42` 复建通过。24,372,680 字节的预链接输入 SHA-256 为 `e5a89b33b4c63e07f9ccda794c74e3a4fd6613ff14e52eb187b327eeb9592112`。25 个原生绑定通过，严格预链接 82 → 80（72 个函数入口及一个数据目标），退出 1；两次均未生成候选，运行时未验收。

#### IOStorageFamily 虚表链接（2026-12-08，北京时间）

基线 `f9bd0bf`，供体摘要 `fa07057b`。固定 XnuPrelink `440589b0` 的 `fixtures/fileset-24A446-symbols.json:952–965` 确认原生 `IOSubMemoryDescriptor` 的两个槽。供体的 `redirect` 转发给父描述符，`getPreparationID` 在父描述符 ID 变化时更新预留状态。实现与 XNU `ac9718fb` 的 `iokit/Kernel/IOSubMemoryDescriptor.cpp:38–45,219–236` 一致。复用现有审核器核对供体方法体，再要求原生成品具有唯一入口且虚表偏移、PAC key、地址多样化和 discriminator 一致。供体只读审核通过 27 个函数、11 个导入槽和五个方法槽；后续 macOS 构建和严格预链接在下方记录。
- [macOS 48090554425](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48090554425) 对 `214c4015a66842b639045432c54c38100f2693e3` 完成源码编译、链接和入口审核。预链接输入 24,372,680 字节，SHA-256 `0f3c07a3e08c2a0788b34cf3babfda1e113d38b010173584631c6de2e5b68eed`，封印 XNU SHA-256 `517051ce8fbac6e31f504a9ebff260584b47835da0b46d321dee3463b64fa08d`。两个方法均列入 `verified_function_bindings`，`unavailable_function_bindings` 为空；严格预链接 80 → **78**，剩余 71 个唯一目标（70 个函数入口和一个数据目标），22 项依赖闭包不变，退出 1，`candidate_written=false`、`runtime_qualified=false`。

#### AMFI code-signing 绑定扩展（2026-12-09，北京时间）

基线 `3872d3bfe6ae88f0e7ee3aab4c348c6f1b847747`。首批加入 task、cs_blob 和 provisioning-profile 清理函数，固定供体与实际 XNU 原生入口均唯一。[macOS 48119419360](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48119419360) 完成源码编译、链接和入口审核；预链接输入 24,373,688 字节，SHA-256 `f7ac9d2b111085c29788fcff3daa3db6ccd14c49000c84826679549eec2c98ca`，封印 XNU SHA-256 `40eddb6b4e383c10476e3b6965edb54f599dd88ea7c3f86d9c9fab6dfddeae51`。8 个新增函数全部进入 `verified_function_bindings`，不可用绑定为空；严格预链接 78 → **70**，剩余 63 个唯一目标（62 个函数入口和一个数据目标），22 项依赖闭包不变，退出 1，候选未写出、运行时未验收。

- 同轮修正了 excluded-ranges 补丁引用。首次 Runner 因错误使用仓库根 `patches/xnu-12377` 在编译前退出 1；改为 `profiles/os/macos-27.3-26C5035r` 下的固定 Profile 相对路径后，`realpath`、补丁 dry-run 和后续 XNU 构建均通过。
- **第二批已验收。** [macOS 48122808509](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48122808509) 对 `c0077429ed88f531bf0d8558e29a06f179ec40ab` 完成编译、链接和入口审核。预链接输入 24,373,688 字节，SHA-256 `64f9b301a423184f606ba9ba15ac407de8e09de23b23d54b01ca05d3e8389609`，封印 XNU SHA-256 `4c996d5a0089b463e40ae27fe1639cfdf1d1367c164f82891005655b4d70900e`。31 个新增函数全部进入 `verified_function_bindings`，不可用绑定为空；严格预链接 70 → **35**，剩余 32 个唯一目标（31 个函数入口、一个数据目标），累计已核验 66 个函数。
- **第三批已验收。** [macOS 48131632470](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48131632470) 对 `c1ca43795bd9db16d18818fb1475626a7813109e` 完成编译、链接和入口审核。扩展研究模式状态、两个保留 PPL 页 KPI、`IOService::publishResource`、`vnode_authorize`、`cp_os_version` 和 `lck_rw_init` 全部进入 `verified_function_bindings`，不可用绑定为空。预链接输入 24,373,688 字节，SHA-256 `ba79d445c895dfffed737f471e45644d37721b9807e7adf3e640ee06fccabbd0`；封印 XNU SHA-256 `e31cbd0c533e1da86b9a066ccb3947c76965247a18ebbc346ee4b029d8277c24`。严格预链接 35 → **27** 处，25 个唯一目标（24 个函数入口、一个数据目标），22 项依赖闭包不变；退出 1，候选未写出、运行时未验收。累计 73 个函数通过原生匹配。
- **Runner 记录。** 仅含前 4 个函数的 Runner `48128095375` 在排队约 15 分钟后以 `cancelled` 结束，`runner_id=0` 且没有执行步骤；没有新增验证结论，也未计入候选验收。当前结果来自 `48131632470` 的真实执行。
- **第四批已验收。** [macOS 48142148330](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48142148330) 对 `43cb80576a945f8403f9bf7ebb24f38b10ab1adc` 完成编译、链接和入口审核。`_kdp_register_callout`、`_ml_stack_remaining`、`_throttle_lowpri_window`、`_proc_pid` 和 `_proc_name` 全部进入 `verified_function_bindings`，不可用绑定为空。预链接输入 24,373,688 字节，SHA-256 `0b78117ccd17b21149f42800ce343b27ec1e16341005c2e261947e2331946db9`；封印 XNU SHA-256 `b48fbae07bc5ccd4c51e9da5ff7c3338ba52fdcb92a50570d3b0ea34488393c4`。严格预链接 27 → **20** 处，20 个唯一目标（19 个函数入口、一个数据目标），22 项依赖闭包不变；退出 1，候选未写出、运行时未验收。累计 78 个函数通过原生匹配。
- **第五批机械匹配记录。** [macOS 48149450321](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48149450321) 对 `f17a5734` 完成编译、链接和入口审核。两个条目进入 `verified_function_bindings`，报告剩 18 处引用。预链接输入 24,373,688 字节，SHA-256 `a9c1068c7a292fae8789ab1b1f551952c16e52a83f9118745b6829f0902f509a`，封印 XNU SHA-256 `b0c0cd177317a15e4ffda3fec25349389fe01d9ce477563887ae486506036c2c`。退出 1，候选未写出。
- **第六批机械匹配记录。** [macOS 48154616333](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48154616333) 对 `687bdcd` 完成编译、链接和入口审核。第三个条目进入 `verified_function_bindings`，报告剩 17 处引用（16 个函数入口、一项数据目标），22 项依赖闭包不变。预链接输入 24,373,688 字节，SHA-256 `ee6c6249e5951fe0ced0e886951ef4eccf26b39fdbf862f76fbd3ad61a993e6d`，封印 XNU SHA-256 `6b516760ae719d32bee9fde3dd2b7dadeaf5ebb1ad3d728fd295c7233ac093cb`。退出 1，`candidate_written=false`、`runtime_qualified=false`。
- **2026-12-09 ABI 复核。** 针对供体摘要 `fa07057b…`，用 XnuPrelink 解析 `com.apple.kernel` 函数边界，并用 `llvm-mc --disassemble --triple=aarch64 --mattr=+pauth,+lse` 回读。PR #86 的 `0xfffffff00b351bd8` 和 `0xfffffff00b351d7c` 都以 `[x1,#128]` 为表基址、`w2` 为索引，再调用虚方法。公开 XNU `ac9718fb` 的 `IOReporter.cpp:606–744` 使用 `x1` 对应的频道列表逐项查询，并用 `w2` 对应的 action 分支。PR #87 的 `0xfffffff00b2ab224` 使用 `x0–x5` 组装 RPC 请求、检查回复并返回状态码。公开的 `IOService.cpp:4980–4982` 定义 `bool IOService::startCandidate(IOService *)`，该 RPC 的目标仍为 UNKNOWN。PR #88 移除了两个错误条目。后续绑定须用同一供体的调用方或类型证据确认参数、返回值及行为。

- **同一供体的中断控制器入口。** 固定供体 AppleARMPlatform 虚表 `0xfffffff007efcab0` 中，已有上游类型证据的 `enableInterrupt` 槽位于 `0x568`，认证多样值为 60910。相邻 `0x560` 和 `0x570` 的目标和顺序与 `IOInterruptController.h:79–104` 一致。`getInterruptType` 检查空输出指针、调用 `getVectorType`、写回类型及返回 `IOReturn`，与 `IOInterruptController.cpp:272–293` 一致。`disableInterrupt` 置软禁用标记，执行屏障并根据中断上下文等待活动标记清零，与同文件 336–360 行一致。两项都要求编译后的 `__ZTV21IOInterruptController` 在对应偏移有匹配的认证槽。供体门禁通过 80 个函数、11 个认证导入、7 个方法槽。
- **原生槽复验。** [macOS 48278150505](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48278150505) 对 `a63d57980b9d833a6efff9729e26c843a93a6f39` 完成源码编译、链接和入口审核。两条正确绑定均进入 `verified_function_bindings`，累计 80 个，`unavailable_function_bindings={}`。24,373,688 字节的预链接输入 SHA-256 为 `05d768b15ed3fe0ed6264b22444f342d0c5771c6d7c61ecfb7feb8d9af587cd5`，封印 XNU SHA-256 为 `27ba1a1d51bd42e463e0b2e99808dff1e40e31a47c2f34923726d8f02ce2ad8c`。严格预链接 20 → **18**，退出 1，`candidate_written=false`、`runtime_qualified=false`。本项未验证设备中断交付。

#### APFS 释放与 I/O policy 查询（2026-12-09）

- 以 `832cfcf` 为基线，同一 `fa07057b…` 供体上的两个 APFS `__auth_got` 槽均为 IA key、discriminator 0、地址多样化。释放入口读取 zone/view 的 `z_self`、`z_stats` 和元素大小，清零后将四参数交给释放内部函数。原生 `_zfree` 自己生成该内核的内部 size 编码，不复用供体内部 ABI。见 XNU `ac9718fb` 的 `zalloc.c:5509–5525,5699–5711`。
- VFS 入口通过 `vfs_context_proc` 同形路径取得进程并返回 16 位 policy 的 bit 15。保留固定上游的 KPI 名称和导出，但用 iPhone Profile 补丁实际读取原生字段，不用常量、不增加 setter。不对 bit 5 的邻近入口和其他未识别入口作近似绑定。
- **追加两个已识别入口。** `0xfffffff00adee60c` 与相邻分配入口通过同一 zone 全局指针操作；供体 `__BOOTDATA,__init` 记录把该指针与 `decmpfs_cnode` 名及 72 字节元素配对。见 `decmpfs.c:282–297`。只有既有分配映射指向唯一原生 `_decmpfs_cnode_alloc` 才接受释放入口。`0xfffffff00ac2534c` 接收 `current_thread()`；调用点 `0xfffffff00b41db10` 把返回值写入 firehose 记录的 `ft_thread`，同时计算时间差和长度字。对照 `log.c:965–975` 及 `chunk_private.h:163–177`，确认 `_thread_tid`，不是上下文切换计数。
- **macOS 原生复验。** [48298267187](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48298267187) 对 `964b0a3` 闭合两处引用，18 → 16。[48300285986](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48300285986) 对 `c746f3c032e1ff60a5b1dd09267a94e0edf26dc7` 完成源码编译、链接和入口审核，16 → **14**。审核清单匹配 83 个原生函数，包括 `_zfree`、`_decmpfs_cnode_free`、`_thread_tid`；VFS bit 15 不在剩余项中，也不计入这 83 个审核匹配。预链接输入为 24,373,688 字节，SHA-256 `5eda3787562f9f03dbb0ae4c5a626f3f249d3df56fdc5040e8ee3979ab936dd0`，封印 XNU SHA-256 `de3e1c7df22e13ccce4723300311b07aba14c6ac0b240178ef5b59f8aa7c8fc2`。严格预链接退出 1，未写出候选，未验证真机。
- **主机与交付。** 固定供体门禁通过 84 个函数、15 个认证导入、7 个认证方法槽。补丁应用、42 项回归和 14 个 Porting Record 领域通过。[PR #90](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/90) 已纳入远端 `main` `62b7e6c47fccbaaee9bf6858706470f94a8f9ab0`，与交付头 `7649ed7d5edfc8073e478c62532e6d4dabaf4e2f` 的文件树一致。官网目录刷新未确认。
- **APFS 最后一条导入。** 以 `62b7e6c` 为基线，`ktriage_record` 的供体在未指定线程时读取当前线程 ID，按固定三参数约定写入诊断记录。对照 `bsd/kern/kdebug_triage.c:140–189`；原生实现使用 `mach_continuous_time`，不复用供体的 Apple 专用计时寄存器。固定供体门禁为 85 个函数、16 个认证导入和 7 个认证方法槽。
- **APFS 原生复验。** [macOS 48304965455](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48304965455) 对提交 `faee17604b619358ad9b18598fa764d873a8dc55` 完成源码编译、链接及入口审核，`_ktriage_record` 在 84 个原生匹配中。APFS 从剩余列表移除，严格预链接 14 → **13**；22 项依赖闭包不变。严格预链接退出 1，`candidate_written=false`、`runtime_qualified=false`。24,373,688 字节仅为预链接输入，SHA-256 `8506ac83a6763b26befc89d56084350f7af12c90d5845b4e13849b8138b6cc41`。未测试真机，板级原生计时行为仍待验证。
- **交付。** PR #91 已合入 `main` `9870a400178aaaf02d9e2101a5837b8dd940e016`。核验远端包含交付头 `3386d570d11dbb4eeb9589c0e25582379a474cad` 且文件树一致；42 项主机测试、14 个 Porting Record 领域及 Ubuntu/macOS 配置 CI 通过。
- **AMFI 分配器释放。** 在固定 `fa07057b…` 供体中，AMFI 和 APFS 的 80 字节 `zfree` 各有 20 条指令，只有第 11、20 条的 PC 相对编码不同，两条分支的绝对目标均相同。AMFI 的 `__auth_got` 槽仍要求原 IA key（discriminator 0，地址多样化），改动仅绑定原生释放入口。不改变签名、信任检查或权限判定。固定供体门禁通过 86 个函数、17 个认证导入和 7 个方法槽；负例改 discriminator 后被拒绝。[macOS 48309277910](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48309277910) 对 `61e9316fa1e652e689b4d02704b8e103a841bb15` 通过源码和入口审核，85 个原生匹配中有两个 `_zfree`，严格预链接 13 → **12**，22 项依赖不变。严格步骤退出 1，`candidate_written=false`、`runtime_qualified=false`。24,373,688 字节的预链接输入 SHA-256 `fc7e62a6d1377493913bbf3683852be31857f5f97ffafe7d03629169acf247b2`，不是启动镜像。
- **剩余项。** 3 个 AppleARMPlatform、2 个 ApplePMGR、5 个 Image4/AppleImage4、1 个 AMFI、1 个 Watchdog 数据目标。AMFI 余项的供体实现检查只读 zone 范围、元素对齐和 zone ID，供体按 16 KiB 算页边界，原生必须保留对应 4 KiB 检查；不绑定空实现。AppleARMPlatform 的一处入口匹配公开 XNU 的 Apple `ml_cpu_signal`，标准 GIC 的 `ArmCpu::signalCPU` 已存在但参数和初始化依赖不同，不直接替换。
- **交付。** PR #92 已合入 GitHub `main` `7bdeb4b5157a6b3ccc98a1d4bfb5666f99a75bf0`。已核对包含交付提交 `d41254f9eb8a33e784feb39019d6e8fe0449ce96`，文件树一致；Porting Record 和 Ubuntu/macOS 配置检查通过。
- **接力。** watchdog 数据目标由 `-panic_notify` 分支读取并作为写入目标传给同供体的原子比较交换路径，与公开 `PE_arm_debug_panic_hook` 一致；可写性按 12 月 14 日的 DEVELOPMENT 输入复核。原厂 APFS 对 watchdog 有一处代码和一处数据引用，不能按只有元类引用而直接移除。

#### ApplePMGR 的调度器供电请求（2026-12-12，北京时间）

- **固定输入。** PR #94 已合入 `main`：`ff53f3c775732af6341a139e7695fc35cf7aa6a9` 的第二父提交为交付头 `bd4f3b7bdab597c3db3ee87591204ee4f4305b47`，两者文件树相同。Porting Record、Ubuntu 和 macOS 配置检查通过。官网设备页仍指向 `acea8aa2dd5d2d591128a572cfdc87802532728b`。
- **两处绑定如何区分。** 固定 24A446 供体（摘要见 reviewed-functions.toml）内核的拓扑解析函数 `0xfffffff00ad456cc` 读取 /cpus；在 `0xfffffff00ad45854` 将 die-cluster-id 写入记录 +32、在 `0xfffffff00ad45898` 将该核的位并入 +16，另在 `0xfffffff00ad460c8` 写 +24。两处 PMGR 入口均按 +24/+32 匹配 w0/w1 并提取 +16 的掩码；`0xfffffff00abff938` 将掩码并入请求字段，另一入口在 `0xfffffff00abffb60` 取反并于 `0xfffffff00abffbc4` 清位，随后可唤醒调度线程。完整函数摘要、所属认证槽、key 和 discriminator 固定在 Profile 中。
- **源侧交叉核验。** XNU `ac9718fb` 的 `osfmk/arm64/machine_routines.c:1262–1271,1292–1300` 初始化拓扑；`osfmk/kern/sched_prim.c:7885–7993` 用 die 与 die 内 cluster 查找 CPU 掩码，enable 同步持锁置位，disable 异步清位；两者均列于 `config/Private.arm64.exports:41–42`。不向原生函数传递供体结构体，不能把供体 88 字节步长当原生布局。
- **验收边界。** 仅绑定 XNU 调度器的这对真实入口，没有为 SM8650 注册 ApplePMGR 或启用供电。公开契约 `osfmk/kern/processor.h:843–869` 要求相应共享供电关系、调用上下文及正确 CPU 簇；板级未验证，不可据此调用。[macOS 48834869272](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48834869272)（构建提交 `7fe291c87cc917930749dd5ff028336c35551b4e`）完成源码编译、链接和入口审核，88 个显式原生绑定全部匹配。严格预链接从 11 降到 9，22 项依赖闭包不变，退出 1，`candidate_written=false`、`runtime_qualified=false`。24,373,688 字节为预链接输入，SHA-256 `12567a57a032dff37aedc77e61e60266e19d317e25faee74596a3bfac3bfbe88`。不是正式启动镜像。
- **下一项。** 余下 AppleARMPlatform 3、watchdog 数据 1、Image4/AppleImage4 5。先追 AppleARMPlatform 六参数 RPC 在固定 DriverKit 定义及板级构建中的真正入口。不给 Apple 专用睡眠或 IPI 路径绑定同名替代；不弱化 Image4 校验。

#### 24A446 严格预链接阻塞（2026-12-12）

基线 `130486bc37e7abb8d1d73e5f04f0ddc7ad74da52`，XNU `ac9718fb1af618d5ce8678d0dc6e8a58f252216f`，XnuPrelink `440589b0c31625f17edf363e24b3c82c51c70bb9`。macOS Job `150158796785` 第 7 步的 `reviewed_remaining_targets` 为下表来源。日志与供体文件在仓库外，供体 SHA-256 按 Profile 固定为 `fa07057bf34f33af1ec26681ad0c87c13e5aaa548a300740eddb0e92876e5f95`。

| 使用方 | 供体目标 | 当前证据 |
| --- | --- | --- |
| AppleARMPlatform | `0xfffffff00ad3c5b8` | 休眠入口读取 Apple 计数器。对照 XNU `osfmk/arm64/cpu.c:1022–1087` 的 `ml_arm_sleep`。板级休眠契约待验证。 |
| AppleARMPlatform | `0xfffffff00ad45084` | Apple 快速 IPI 专用寄存器写入。对照 `osfmk/arm64/machine_routines.c:253–263` 和 `iokit/Kernel/IOCPU.cpp:119–125`，原生 GIC 路径使用不同的目标和初始化契约。 |
| AppleARMPlatform | `0xfffffff00b2ab224` | 认证导入位于 `0xfffffff007f0c090`。供体中找到同一 RPC ID 的请求与回复，消息长度分别为 140 和 84。两个调用点处理包含 `AppleARMFunctionData` 键的对象。固定版本的 18 份现有 DriverKit `.iig.cpp` 未匹配该 ID。方法名与板级等价接口仍为 UNKNOWN。 |
| AppleARMWatchdogTimer | `0xfffffff007044478` | `-panic_notify` 路径尝试原子更新该目标。固定源 `pexpert/pexpert/pexpert.h:460–468` 与 `pexpert/arm/hwtrace/hwtrace.c:475–479` 表明Release 的声明为只读回调，DEVELOPMENT 的实际绑定见 12 月 14 日记录。 |
| Image4 | `0xfffffff00b11beac`、`0xfffffff00b11bf24`、`0xfffffff00b11bf90`、`0xfffffff00b11bfb0` | 两个入口调用同一分派例程，另两个检查指针参数后分别转发。固定 XNU `bsd/kern/kern_codesigning.c:1460–1540` 确认这些服务依赖监视器抽象。具体入口和本板 provider 待核验。 |
| AppleImage4 | `0xfffffff00b4182c8` | 已有供体分析指向 `bsd/kern/code_signing/txm.c:1628–1640` 的不支持分支。仍需要实证 AppleImage4 所选 provider 的接口与行为。 |

用固定 XnuPrelink 的 `prelink_info` 和 `dependency_closure` 复核原始 `OSBundleLibraries`。22 项闭包中，APFS 声明依赖 watchdog 与 Image4，AMFI 声明依赖 PMGR、AppleImage4 和 Image4，watchdog 与 PMGR 又依赖 AppleARMPlatform。此前 APFS 对 watchdog 的代码和数据引用已记录。下一轮按实际消费者区分板级替代接口和需要原生提供方的安全服务，保持严格发射条件。主机回归 `scripts/check-host.sh` 退出 0，45 项测试和 14 个 Porting Record 领域通过。真机证据为 0。

2026-12-12，北京时间，基线 `72d2641d`。使用固定供体、XnuPrelink `kc_image.Image` / `scan` 与 `llvm-mc` 回读。

- **AppleARMPlatform RPC。** 内核函数 `0xfffffff00b37ff40` 在 `0xfffffff00b37ff8c` 将第六参数置零后尾调用 `0xfffffff00b2ab224`，其另一分支记录用户态平台函数调用被拒绝。RPC 路径校验回复大小、消息 ID 与对象数，验证回复对象的元类链后经输出指针发布结果。固定 XNU `iokit/Kernel/IOService.cpp:1500–1562` 与 `iokit/IOKit/IOService.h:1268–1282` 的公开方法接收名称、等待标志和四个不透明参数，经 provider 转发。现有 `.iig.cpp` 搜索与调用链复核后，公开等价方法仍为 UNKNOWN。
- **watchdog 数据目标。** 供体 `0xfffffff007044478` 位于内核 `__const`，固定 XNU `pexpert/pexpert.h:460–468` 与 `pexpert/arm/hwtrace/hwtrace.c:475–479` 表明非 DEVELOPMENT 且非 DEBUG 构建中的 `PE_arm_debug_panic_hook` 是只读空指针。固定供体的两个链式引用落在 `0xfffffff007f0dec0` 的 WatchdogTimer `__got` 与 `0xfffffff008111b48` 的 ProcessorTrace `__got`。当前没有可写且语义一致的目标，不能绑定到普通回调。
- **Image4 后端。** 两个直接入口及两个检查参数后再转发的入口均到达 `0xfffffff00b11bfe0`。AppleImage4 的唯一余项落入供体不支持的存储接口路径。固定 XNU `bsd/kern/code_signing/txm.c:1628–1640` 描述 TXM 对存储所有权的要求。`bsd/kern/code_signing/xnu.c:179–189` 的另一后端返回内核存储。板级后端及供体兼容性待核验。
- **GIC/Apple IPI 回读。** 固定供体 `0xfffffff00ad45084` 读取 `MPIDR_EL1` 并写 Apple 专用 `S3_5_C15_C0_0/1`。UniXNU `drivers/ArmCpu/ArmCpu.cpp:888–915` 依据 DT affinity 生成 GICv3 `ICC_SGI1R_EL1`，并执行 `dsb ishst`/`isb`。公开 XNU `osfmk/arm64/machine_routines.c:221–263` 说明 Apple 快速 IPI 与普通 `PE_cpu_signal` 是不同路径。没有同 ABI 证据，保持 `_ml_cpu_signal` 未绑定。
- **Image4/AppleImage4 回读。** 固定供体 `0xfffffff00b11beac`、`0xfffffff00b11bf24`、`0xfffffff00b11bf90`、`0xfffffff00b11bfb0` 均归并到 `0xfffffff00b11bfe0`。AppleImage4 `0xfffffff00b4182c8` 落入供体 `txm_image4_storage_data` 不支持路径。固定 XNU `bsd/kern/code_signing/txm.c:1630–1640` 与 `bsd/kern/code_signing/xnu.c:179–189` 展示两种不同存储后端，当前没有 Shennong monitor/provider 证据。
- **下一项。** 继续核对 Image4 真实消费者和可用监视器依赖。严格预链接仍有九项，正式镜像与真机证据待取得。

#### AMFI 只读 zone 与平台余项（2026-12-09，北京时间）

- **供体 ABI。** 以 `cea4ad8` 为基线核对 `24A446` 固定 KernelCache（`fa07057b…`）。AMFI `0xfffffff00920b8d0` 用名称 `amfi.OSEntitlements`、240 字节、flags `0x02800000` 和创建 ID 4 调用 `zone_create_ro`，并把返回的 16 位 ID 写入 `0xfffffff0080c47c0`。检查调用 `0xfffffff009215c90` 从该全局取 ID。两条 IA 认证导入分别位于 `0xfffffff0080c85b8` 和 `0xfffffff0080c85c0`，均使用 discriminator 0 和地址多样化。供体的保留 ID 基数为 10，公开 XNU 的定义见 `ac9718fb` 的 `osfmk/kern/zalloc.h:242–249,1598–1621`。检查、分配和创建必须使用同一套原生 zone 元数据。
- **原生验收条件。** XNU `ac9718fb` 的 `osfmk/kern/zalloc.c:6782–6835,9444–9454` 要求检查只读区间、按当前页大小核对元素对齐并匹配元数据中的 zone ID，失败走 panic。固定 UniXNU `e7bddb9` 的 `native-4k-user-abi.patch:18–39` 为非 Apple 4 KiB 构建设定 `PAGE_SHIFT_CONST`。主机回读确认原生入口 `0xfffffff007390578` 使用 `PAGE_SHIFT_CONST`、只读区间、元素对齐和 zone ID，并在检查失败时调用 `zone_id_require_ro_panic`。创建导入解析到唯一 `_zone_create_ro`，原生保留 ID 基数为 9。该轮严格预链接仍余 12 项，退出 1。验证运行对应提交为 `4f75dc3c58d00af2874c2941e9ff0979a46f535a`。 [macOS 48329515491](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48329515491)
- **绑定复验。** 严格预链接校验 212 字节原生函数的指令形状、八个命名引用及同一原生 zone 创建映射。固定供体门禁核对 87 个函数、18 个认证导入和七个认证方法槽。主机负例更改分支目标或删除检查均被拒绝。区间检查的公开声明使用 Clang overloadable，主机 iOS ARM64e 符号测试确认其 Mach-O 拼写为 `__Z22mach_vm_range_containsPK13mach_vm_rangey`。2026-12-09 23:51 北京时间，对 `61af1e0c2af12dc4b680e49dcff05d97f2681812` 的 macOS 构建通过源码编译、链接与入口审核。86 个显式原生函数绑定全部通过，包含 `_zone_require_ro`。严格预链接 12 → **11**，退出 1，`candidate_written=false`、`runtime_qualified=false`。剩余为 AppleARMPlatform 3、PMGR 2、watchdog 数据 1、Image4/AppleImage4 5。预链接输入为 24,373,688 字节，SHA-256 `0db85644d74e3188fe4bf0dd38577a97296c540d3138274560c38b637e3348eb`。封印 XNU SHA-256 `deb870c0e3b836ce5f19dfcb86b047e64259f91c6087f9b7cdc25c734958c519`。 [macOS 48338113764](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/48338113764) [PR #94](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/94)
- **ApplePMGR 依赖。** 同一供体中，PMGR 的两个 IA 槽 `0xfffffff0080e3a58` 和 `0xfffffff0080e3a60` 分别指向 `0xfffffff00abffae8` 与 `0xfffffff00abff7fc`。两段代码根据 `w0/w1` 在同一组 88 字节记录中查找匹配项，然后操作共享同步状态。两条路径均涉及中断屏蔽和等待事件，其中一条还唤醒线程。首个待核验项是这组记录的初始化与调用方要求的同步语义。目标平台上的等价实现仍为 UNKNOWN。
- **Image4 依赖。** 固定供体 `com.apple.security.Image4` 的四个认证槽 `0xfffffff0083ae8b0–0xfffffff0083ae8c8` 分别指向两条参数检查入口和两个 TXM 请求入口。前两条的正常分支也经内部函数到达同一 TXM 请求分发器 `0xfffffff00b11bfe0`。`com.apple.security.AppleImage4` 槽 `0xfffffff008074e80` 到达 `txm.c` 的 unsupported AppleImage4 interface 失败路径。公开 XNU `ac9718fb` 的 `bsd/kern/code_signing/txm.c:1630–1668` 区分 monitor 所有的存储与 nonce 操作。继续核对可用的原生 monitor 后端，保留现有校验条件。

固定 UniXNU `e7bddb9` 的 `patches/xnu-12377/bcm2837-machine-config.patch:192` 对本次 macOS 日志中的 `DEVELOPMENT_ARM64_BCM2837` 定义 `NO_MONITOR`。固定 XNU `ac9718fb` 的 `bsd/sys/code_signing_internal.h:43–56` 按 SPTM、PMAP_CS 和普通 XNU 选择后端。`bsd/kern/code_signing/xnu.c:182–189` 使用普通内核静态存储，`369–387` 的普通 XNU 区域移交和 trap 路径会 panic。这两项行为无法为已确认的供体 TXM 请求提供等价实现。严格预链接在同一次原生 Mach-O 输入中输出 `native_image4_linked_symbols`，记录实际存在的存储和 trap 入口。macOS 48985132410（源码 `042ddf0e5f3d15299fcfa9afeb453bac9d2cea87`）确认实际原生只定义 `kernel` 和 `xnu` 的 `storage_data`、`monitor_trap`，无 TXM/PPL 的这两项定义。源码输入为 Runner 的 `iphone-kernel/shennong/ios-27.0.1-24A446-iphone16pro/shennong/kernel/kernel.macho`，24,373,688 字节，SHA-256 `89f3d1188139025143863d8e509fa8a45000b1f988a99a9b49ba37d04af31e65`。入口和 4 KiB TCR 核验通过；严格闭包为 22，仍余表中 9 项。

以本地相同 SHA 的供体核对 `OSBundleLibraries`：仅 APFS 就带入 20 项（含 AppleARMPlatform、watchdog 和两种 Image4）；仅 AMFI 带入 19 项。删除顶层安全根不能解除这些传递依赖，保留生产根和严格门禁。固定 `arm64e-threaded-starts.patch:8–17` 支持不依赖集合构建器的 standalone 链接；固定 DarwinBoot 的 `ParseKernel` 支持 `MH_EXECUTE`。`kernel_target=kernel-entry` 独立构建、检查已封印的 ARM64e Mach-O、未定义符号、threaded starts、初始 4 KiB TCR 和固定 DarwinBoot 解析器。该目标只覆盖 DarwinBoot 交接及早期 XNU，尚不允许派生生产 Payload，不声明 Mach/BSD、APFS、签名服务或 iOS 用户态成功。首次 Runner 输出待核验。

#### OS4 Kernel 窗口与 ADT（2026-12-09，北京时间）

基线 `214c4015a66842b639045432c54c38100f2693e3`，固定 UniXNU `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2`。README 中的 WSL 调用链已核验，未重复修改环境。

- **内存范围来源。** 当前手机经只读 ADB 复核为 `shennong / 23116PN5BC`、原厂 Android 17 `OS4.0.2.0.XNBCNXM`。同版 OTA 的 `xbl_config.img`（SHA-256 `302306cd0337a9ebc9216bc446291cf3488c8eb4f342a732c4b850f177531850`）在文件偏移 `0x1367c` 内嵌 DTB；`/memory@A8000000` 的 `MemLabel` 为 `Kernel`，`reg=<0 0xa8000000 0 0x10000000>`。板级 DTS 仅引用这一有来源窗口，没有把其他 DRAM 段或旧 Recovery 区间拼接进来。
- **时基来源。** 同一台设备此前在 EL1 交接测试中读得 `CNTFRQ_EL0=0x0124f800`（19,200,000 Hz），记录见本文的启动核与定时器实测。当前 OS4 身份已重新核验；本次没有再次启动探针。
- **ADT 配置。** `profiles/os/ios-27.0.1-24A446-iphone16pro/profile.toml` 选择 `owned_memory_size=0x10000000`、64 个 `owned_memory_excluded_ranges` 槽和 `loader_inputs=true`。iPhone patch series 追加固定上游 `profiles/os/macos-27.3-26C5035r/patches/xnu-12377/window-memory-excluded-ranges.patch`；该补丁在实际 XNU `ac9718fb` 工作树的 `patch --dry-run --fuzz=0 -p1` 通过。
- **生成与回读（L1/L4 主机子项）。** `python3 scripts/build-shennong-iphone-adt.py --unixnu-source "$UNIXNU_SOURCE" --out "$OUTPUT_DIR"` 退出 0。硬件 DTB 2,440 字节，SHA-256 `ebc5be562babb1d679f7cf174d493b404ab8b7f815eb86e2ff06f36d58fc782a`；ADT 13,948 字节，本次 SHA-256 `43108f405df7e93e83d4936086f04805dacca7198dbd1c2dbbcfd816238ec418`。测试回读 DRAM 基址/长度、19.2 MHz、64×16 字节排除表、64 字节 loader-inputs、八核拓扑及 GIC。
- **验证边界。** 运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"` 通过 14 个 Porting Record 领域、配置/依赖解析和 41 项主机测试。脚本报告 `hardware_tested=false`、`initrd_runtime_layout_verified=false`。ABL 实际 initrd 起止仍为 UNKNOWN，尚未生成或启动带严格内核的正式 Android v0。

## 21H461 对照记录（2026-12-06，北京时间）

- **Bring-up 第 5 阶段 Kernel Entry（H3/L7 检查点）。** `8d39b1e6` 的整屏照片从左到右显示品红、青、白。对照成品确认 TTBR1 切换后旧 TTBR0 的 GOP 写入仍可用，且原生 `arm_vm_init` 与 `PE_create_console` 均已返回，新映射成功写入同一帧缓冲。照片可见区域未见 `SHENNONG XNU BSD ENTRY`，首个后续故障仍为 UNKNOWN。20:52:53 只读 ADB 确认恢复原厂 Android 17 `OS4.0.2.0.XNBCNXM`、B 槽，`sys.boot_completed=1`。 [构建、回读与实机证据](#源码-xnu-页表与控制台交接候选2026-12-06北京时间)

- **下一步。** 沿同一连续源码内核核对 `PE_init_printf(FALSE)`、视频文字启用和 `kPEAcquireScreen`。用已验证的映射区分文字通道未启用与执行停点，并保留 I/O Kit 返回、BSD 入口和根 I/O 前停点。正式预链接独立验证。

- **对照构建。** 21H461 预链接已产出 51,396,608 字节的实验 Mach-O。报告标记 `loadable=false`、`abi_qualified=false`、`runtime_qualified=false`、`instruction_relocation_complete=false`；未上机。正式内核和正常 Payload 仍待验收，不把此前不同诊断候选的检查点并入当前路径。

- **本轮 GitHub 交付。** [PR #68](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/68) 合入交付提交 `01bfdef62dd0ebb38854e7bbc291bec8c1bc82a7`。已核验远端 `main` 为 `f2cb71c397d5c4f9bf490b9d0458a84b1d962b27`，包含交付提交且文件树一致。14 个 Porting Record 领域、28 项主机回归和 Ubuntu/macOS CI 通过。CI 是配置验证，不包含完整内核构建。

- **此前 GitHub 交付。** [PR #67](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/67) 保留交付提交 `b13496fe16d8d98706a88f35c75630f3049ae281` 并合入 `main`。以 `git ls-remote` 核对远端为 `2c4285edb99b3c9807ed9e90433de98cdabaf355`，包含交付提交且树一致。28 项本地主机回归及 CI Porting Record、Ubuntu、macOS 配置检查通过；CI 不代表完整内核构建。2026-12-06 复核官网仍引用 `acea8aa2dd5d2d591128a572cfdc87802532728b`，与 GitHub 主分支分开记录。

- **上轮 GitHub 交付。** PR #66 将真机证据提交 `6662b424a0d08f814a94900cfb5731e3f09a2e6e` 及配置覆盖修正 `65d083e83c29a69d9d65c09a740065e56a2e829a` 纳入 `main` 的 `946c94d17938577fe1359e8dff8cd997195854e7`。`git ls-remote`、祖先关系及文件树一致性均已核验。官网仍引用 `acea8aa2dd5d2d591128a572cfdc87802532728b`（旧供体存储记录）；手动触发上游 `sync-devices.yml` 返回 HTTP 403 `Must have admin rights to Repository`，官网同步待完成。

- **源码内核已重建。** 21H461 ARM64 XNU 已从源码重编并重新链接（L3）。链接记录与符号表确认移除了造成真机异常的 SoftwareAES 原厂依赖。封印内核为 18,552,056 字节，SHA-256 `a24a890d679c4c428b1401ee6de08dd77f27c8009a1cc076ddf4d7a8301da113`。这份基础内核用于派生板级候选。 板级候选的实测见上。

- **真机已定位 `postModLoad` 父类链异常（H3/L7）。** 北京时间 2026-12-04 23:14，候选 `0d1c4b69` 的屏幕照片定位到 `OSMetaClass::postModLoad` 父类链读取异常。故障地址对应镜像未装载的 `IOAESAccelerator::gMetaClass + 0x10`。I/O Kit 返回、BSD 入口和根设备停点均待验收。 23:18:16 已确认恢复原厂 Android 17 / B 槽。证据对应候选提交 `e7cf9b3b5442bd4ac34d783fd6c20443158a6838` 和 PR #60，远端 `main` 已核验为 `bd7317534a8915cc1782a824e77db2a2cc6ff7e8`。源码 CoreCrypto 重建结果见上。 [寄存器和装载证据](#h3-原生-fatal-异常帧候选2026-12-04)

- **同步异常与 panic 的实机证据已上 GitHub。** [PR #59](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/59) 合入交付提交 `20651d643d70f7319ba9b163e33e752363ed5c94`，远端 `main` 为 `f00c2a17e219fc5a3981346c06b1d83cd0dcfe63`，祖先关系及交付树一致。Porting Record、Ubuntu 和 macOS 的检查已通过。

- **连续 XNU 捕获同步异常和 panic（H3/L7 检查点）。** 2026-12-04 17:24:05，北京时间，候选 `790f393a8019dc92662a9771992d532b2065e0082b07414579aa74ee1f9ba70b` 临时启动退出 0。原图第 26 行第 25、26 格均为亮绿，第 27 行第 2–5 格有数值图案。I/O Kit 返回、BSD 入口及根 I/O 前停点均未观察到。近照最符合 `panic_with_thread_kernel_state` 调用 `panic` 的返回地址，串色和异常状态可能被覆盖，首故障 PC 仍为 UNKNOWN。17:36:35 只读 ADB 确认 Android 17 / B 槽已恢复。下一候选优先从原生异常保存帧捕获首故障，保留连续启动和根 I/O 停点。 [构建与判读](#h3-连续内核异常取证候选2026-12-04)

- **连续内核实测记录已同步。** [PR #58](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/58) 合入交付提交 `0eebb50ac872ec279edac5e7cbfa88c6440c6881`。已核验 GitHub `main` 为 `5bad3a8d7c2ce617e60a949577ec19ac8e697320`，包含该提交且树一致。Porting Record、Ubuntu 和 macOS 的检查均有通过结果。

- **连续内核在真机执行到元类扫描（H3/L7 检查点）。** 2026-12-04 北京时间 16:36:53，候选 `6b81ea7d` 临时启动退出 0。原图第 27 行前三格均有数据，确认已读取非零类数，至少一次到达数组读取前和递增前。图像色串扰使精确计数及索引仍为 UNKNOWN。第 26 行全暗，第 25 行第 23、26 格暗。扫描退出、首次解锁、类注册、I/O Kit 返回及 BSD 入口均未观察到。16:42 只读 ADB 确认原厂 Android 17 / B 槽启动完成。官方 Bring-up 仍在第 5 阶段 Kernel Entry。下一项检查固定内核的类指针、字典查找和父类链边界。 [构建与真机证据](#h3-连续内核-bsd-候选2026-12-04)

- **逐次扫描真机证据已同步。** [PR #57](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/57) 将交付提交 `26445db2cdfa3213f60994beb25a401fe89827a7` 合入 `main`。`git ls-remote` 复核远端为 `b3e4e886edd572764b1c7c48df1f1793d6747ec1`，交付提交为其祖先且两棵树一致。Porting Record、Ubuntu 和 macOS CI 各有成功结果。

- **真机确认元类重名扫描到达索引 8 或更高（H3/L7 检查点）。** 镜像 `1825b2378ec68836d65e8c09ba8ee853ddc3092ef93012dc020527e33d20b2f9`，北京时间 02:26:33 临时启动退出 0。照片确认进入索引 8 及以上的共用格，且至少一次到达索引递增前。最高索引和最后停止点为 UNKNOWN。扫描退出、首次解锁、类注册、I/O Kit 返回、BSD 入口和原厂 Android 恢复待确认。 [构建与实测](#h3-postmodload-逐次扫描候选2026-12-04)

- **父类链实机证据已同步。** [PR #56](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/56) 已将交付提交 `a2c1c24e2d3fdf155e8d374539ae072b5b1ed48c` 合入默认分支 `main`。`git ls-remote` 复核远端为 `8dac6986e715dfb113d50ae3ef0ee653a6f6a5b3`，且该交付提交是其祖先、两棵交付树一致。

- **真机验证至少一次元类父类链遍历（H3/L7 检查点）。** 镜像 20441c5271d9031bbbe70b383635ff492272ff66b8af93907a9f9ee1ddca422c。在同一次启动中区分类名查找、重名分支、父类链、解锁和第二次取锁，保留类注册、I/O Kit 返回与 BSD 入口。北京时间 01:46:20 临时启动退出 0。原图第 26 行第 4–7、10–11 格亮绿，确认至少一次类名查找返回并完成父类链遍历。首次解锁、类注册、I/O Kit 返回与 BSD 入口未观察到。01:52:40 只读 ADB 确认恢复原厂 Android 17 / A 槽。下一项是区分最深层级写入和后续迭代，保留至 BSD 入口的原生路径。 [构建与判读](#h3-postmodload-重名检查候选2026-12-04)

- **postModLoad 实机证据已同步。** [PR #55](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/55) 合入交付提交 536993f2e52386f6ff879fdf12a8deb34eb9908f。已核验远端 main 04e9c8489649696527e942bcd33447f365ecba67 包含该提交，且交付树一致。Porting Record、Ubuntu 与 macOS CI 各有成功结果。

- **真机到达 postModLoad 重名检查（H3/L7 检查点）。** 北京时间 01:02:45，候选 47a23697 的 Fastboot 下载和启动均返回 OKAY，退出 0。原图第 26 行第 4–13 格亮绿，确认原生元类字典初始化、内核 kext 查找和首次取锁返回。第 14–23 格暗，类注册返回、I/O Kit 返回与 BSD 入口待验证。01:11:09 只读 ADB 确认恢复原厂 Android 17 / A 槽。下一项是分辨首次重名查找、父类链遍历、首次解锁和第二次取锁，保留至 BSD 入口的原生路径。 [构建与判读](#h3-postmodload-连续启动候选2026-12-04)

- **libkern 实机证据已同步。** [PR #54](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/54) 合入交付提交 86dbaef96a902a50fc1b6c09076f0a851c06e46d。远端 main 356bb0c5fe12b037d993fd8f1ad3c788b5fd7955 已核验包含交付提交且树一致。Porting Record、Ubuntu 和 macOS CI 各有成功结果。

- **libkern 连续启动候选通过 L3/L4。** SHA-256 `1d91bb6c714cdcc361075e46d1c0eb3195f064da5deaed1110f76dea03d216e5`。一次启动覆盖元类锁、构造器、注册、C++ runtime 成败，保留 I/O Kit 返回和 BSD 入口。北京时间 00:24 真机确认元类准备通过、至少一个原生构造器返回，并到达 OSMetaClass::postModLoad 调用点（H3/L7）。C++ runtime、I/O Kit 返回与 BSD 入口未观察到。00:28:58 只读 ADB 确认恢复原厂 Android 17 / A 槽。下一版区分注册调用内部与返回，保留至 BSD 入口。 [判读](#h3-libkern-连续启动候选2026-12-04)

- **I/O Kit 实机（2026-12-03 23:45，北京时间）。** 真机确认 PE_init_printf(TRUE) 和 IOLibInit 返回，已到达 OSlibkernInit 调用前。OSlibkernInit 返回、root nub、ConfigureIOKit 和 BSD 入口未观察到。23:52:01 只读 ADB 确认原厂 Android 17 / A 槽恢复。 [实机证据](#h3-i-o-kit-连续启动候选2026-12-03)

- **连续启动候选通过 L3/L4 回读（2026-12-03 21:26，北京时间）。** 候选 `cb6821cc` 在阶段 13 验收后恢复原生内核路径，一次覆盖启动线程切换、I/O Kit 与 BSD 调用入口。22:44:38 临时启动退出 0。原图第 25 行第 18–22 格为绿、第 23–26 格为暗，确认 machine_init 返回、进入 kernel_bootstrap_thread 并到达 PE_init_iokit 调用点。I/O Kit 返回未观察到，帧缓冲绘制失败仍是可能原因。22:50 只读 ADB 确认原厂 Android 17 / A 槽已恢复。当前为官方 Bring-up 第 5 阶段（内核入口），项目 H3/L7。下一镜像细分 I/O Kit 并继续运行至 BSD 入口。 [候选证据与判读](#h3-连续启动至-bsd-入口候选2026-12-03)

- **Mach IPC 已同步至 GitHub `main`。** PR #51 合入交付提交 `070676577851b6932f3e2fc0be1b06500c23b804`。已核验远端 `4df511c76cf1f6d9ebe72c6df826e0959453466e` 包含交付提交且树一致。Porting Record、Ubuntu 和 macOS CI 已通过。

- **原生 Mach IPC 调度真机通过（H3/L7 检查点）。** 2026-12-03 21:01（北京时间），候选 8213e363 的原图第 25 行 32 格全绿、第 26 行前 23 格全绿。第 25 行第 18 格确认 37 个 Mach IPC 回调执行完毕且 startup_phase == 13，控制台、stackshot、调度器和 MAC 策略初始化均已返回。21:05:05 只读 ADB 确认恢复原厂 Android 17。下一镜像合并验证启动线程切换、I/O Kit 与进入 BSD 前的内核初始化。 [构建与实机证据](#h3-mach-ipc-合并候选2026-12-03)

- **原生 OSLOG 调度真机通过（H3/L7 检查点）。** 2026-12-03 20:34（北京时间），候选 `65504d43` 临时启动的下载与 Booting 均为 OKAY。原图底行第 4–11 格全绿；第 6 格确认 OSLOG 调度返回且 `startup_phase == 12`。20:39:31 只读 ADB 确认恢复原厂 Android 17。仍处于官方 Bring-up 第 5 阶段（内核入口）。下一项：保留阶段 12 作为对照，合并验证控制台、stackshot、调度器及 Mach IPC 启动调度；完整内核初始化、UFS 和根卷未验收。 [构建与实机证据](#h3-kernel_bootstrap-至-oslog-候选2026-12-03)

- **OSLOG 节点已同步到 GitHub main。** PR #50 合入交付提交 4adad22981d98977c9b36c8602a3d661dc12e2b2。远端 6a663e8e23648ed2715f8cbb6045aab6ebf0d2dd 已核验包含交付提交且树一致。Porting Record、Ubuntu 与 macOS CI 均通过。

- **ZALLOC 与 `vm_mem_bootstrap` 均在真机返回（H3/L7 检查点）。** 12 月 3 日 20:00，预算候选 `5f167622` 的 Fastboot 下载及启动均为 OKAY。原图确认蓝带下方出现青、绿细带，阶段读回值为 7。旧的区数断言格未点亮。20:05 只读 ADB 确认恢复原厂 Android 17。 [实机记录](#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **VM 返回节点已同步到 GitHub `main`。** PR #49 合入交付提交 `4ea330aae36fc763244636f29c5f132e1cfb5603`。已核验远端 `45ddee3769768db16c75ef7980f0a89aee35672b` 包含交付提交且树一致。Porting Record、Ubuntu 和 macOS CI 均通过。

- **栈参数修正在真机生效（H3/L7 检查点）。** 北京时间 23:36，修正版 `45c05151` 的 Fastboot 下载和启动均返回 OKAY，退出 0。原图确认底行第 16 格为绿、第 19 格为品红，说明类型分配至少返回过一次，随后进入原生区数断言。23:40 只读 ADB 确认恢复原厂 Android 17。 [构建与实机证据](#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **预算候选主机验收（L3/L4）。** 官方 Bring-up 仍在第 5 阶段（内核入口），本项目 H3/L7。主机使用已实测 Mach-O 的固定类型表复算，默认预算 260 时 48 字节类需 34 个区，超过原生上限 32。将诊断候选的 `kt_fixed_zones` 设为 120 后，复算最大值为 13。封装并回读通过，镜像 SHA-256 为 `5f16762241e51c87416db7f26d9f91b303f8a5d75c4d37863decf4c90718f0a8`。本镜像的实机验收见上。 [构建与判读](#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **栈参数修正已同步。** PR #48 的验证提交 `940fe2b` 已纳入 GitHub `main`，已用 `git ls-remote` 核验默认分支为 `cbdd032cdfa71ed0e5b07f43947630c75d48214e`。

- **固定类型解析真机证据已同步至 GitHub `main`。** PR #47 纳入交付头 `d0f7a484234e9b87be4ee39731c1111a48f1276c`，远端 `main` 已核验为 `370c4f2cc6babe30829dbe18c9bef1995a052b37`，提交树与交付树一致。Porting Record、Ubuntu 与 macOS CI 已通过。

- **固定类型 zone 创建已进入（H3/L7 检查点）。** 北京时间 2026-12-02 22:53，候选 `64cbb3f8` 的 Fastboot 下载和启动均退出 0。照片确认类型解析、排序和迭代器创建返回。底行第 15 格见进入标记，未见返回标记。22:57 只读 ADB 确认回到原厂 Android。下一项区分 zone 策略、创建和分配，并保留外层返回标记。 [实机与构建记录](#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **kalloc heap 与临时区结果已同步至 GitHub `main`。** PR #46 的交付头为 `95230b235fd1538f36ca4069affd5da187dd6b43`。远端 `main` 已核验为 `13e9353bc1e9ee2e596b8dfc19e1a80dbcb7ff8c`，包含交付头且树一致。首次 CI 缺少 packaging 领域的回读证据，补录后 Porting Record 与 Ubuntu 通过。

- **真机定位到固定大小类型表初始化（H3/L7 检查点）。** 北京时间 2026-12-02 22:34，候选 `6fccb091` 的 Fastboot 下载及启动退出 0。照片确认两个 heap、256 KiB 临时区分配及其取页、分配策略、虚址查找和映射调用均返回。`kalloc_type_view_init_fixed` 已进入，返回标记未观察到。22:36 只读 ADB 确认恢复原厂 Android。 [构建与读图](#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **ZALLOC 网格诊断已同步至 GitHub `main`。** PR #45 的交付提交为 `b2061bfebc7adeb34f574a2f7d5d2667726b329d`。已核验远端 `main` 为 `8921c3d4db0b13318acb1172c01a6d66407419a1`，包含交付提交且树一致。Porting Record 与 Ubuntu CI 已成功，macOS 检查仍排队。

- **ZALLOC 网格实机定位到 `kalloc_init`（H3/L7 检查点）。** 北京时间 2026-12-02 22:12，候选 `662bdf2d` 的 Fastboot 下载和启动均为 OKAY，退出 0。照片显示首行前六格绿、第七格品红，底行三格全绿。按固定启动表，首六个回调返回，`kalloc_init` 已进入但返回未观察到。三个 zone 元数据调用均返回。下一项定位 `kalloc_init` 内部调用。

- **合并诊断已确认到达 ZALLOC 调用前（H3/L7 检查点）。** 北京时间 2026-12-02 17:30，照片显示蓝带下方依次为白色细带、品红细带和黄色。白色确认 MMU 开启后的原生帧缓冲控制台检查，品红确认 vm_fault_init 返回、阈值读回通过并到达 STARTUP_SUB_ZALLOC 调用前。青色调度返回和绿色 vm_mem_bootstrap 返回均未观察到。原厂 Android 17 已通过只读 ADB 确认恢复。 [实机与构建记录](#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)

- **ZALLOC 与 `vm_mem_bootstrap` 合并候选上机，早期 VM 仍待验收。** 北京时间 2026-12-02 01:58，`0ad8219f` 临时启动的 Fastboot 下载与 Booting 均为 OKAY，退出 0。操作者看到蓝带下方为黄色。02:01 只读 ADB 确认原厂 Android 已恢复。 [构建与验收](#h3-zalloc-和-vm_mem_bootstrap-合并候选2026-12-02)
- **`vm_fault_init` 已同步到 GitHub `main`。** PR #44 的交付提交为 `cbf2bb23f5103542855ee21e17ba0d23d77b70be`。核验远端 `main` 为 `86f252eb2a4bf2ee4054d50ea21f8ebdb75ebf27`，交付提交为其祖先，且树一致。Porting Record、Ubuntu、macOS CI 各有成功结果。

- **`vm_fault_init` 已通过 H3/L7 实机检查。** 北京时间 2026-12-02 01:32，亮黄色带确认原始函数返回且阈值读回满足 `0 < threshold < sane_size`。01:33 只读 ADB 确认恢复原厂 Android。下一个候选合并 ZALLOC 调度和 `vm_mem_bootstrap` 返回验证。 [构建与验收](#h3-vm_fault_init-返回候选2026-12-02)
- **`STARTUP_SUB_KMEM` 已同步到 GitHub `main`。** PR #43 的交付提交为 `7b5586be6fbffd9bfa934d90941cdecf125f2d10`，Git 核验其为 `main` 提交 `3668a49e76467f50ed5daf3c5b3f7bc02b810502` 的祖先，且交付树一致。Porting Record、Ubuntu 和 macOS CI 各有成功结果。

- **`STARTUP_SUB_KMEM` 已通过 H3/L7 实机检查。** 北京时间 2026-12-02 01:17，蓝带下方出现淡紫色带，确认原始调度器返回并读到 `startup_phase == 6`。01:18 已通过只读 ADB 确认恢复原厂 Android。下一项为 `vm_fault_init`。 [构建与验收](#h3-startup_sub_kmem-返回候选2026-12-02)
- **`kmem_init` 已同步到 GitHub `main`。** PR #42 的交付提交为 `eac624d6ae126ab8289926d9e7c44dba7c8e40de`，Git 核验其为 `main` 当前提交 `4d4b53a3b0731fd5b4f00454a50e9f93345c1357` 的祖先，两棵交付树一致。Porting Record、Ubuntu CI 已通过，macOS 仍在排队。

- **`kmem_init` 返回已通过 H3/L7 实机检查。** 北京时间 01:01 看到蓝带下方出现琥珀金色带。`kernel_map` 指针落在预期的早期 VM map 分配区。12-02 01:03 只读 ADB 确认原厂 Android 恢复。下一项验证 `STARTUP_SUB_KMEM`。 [构建与验收条件](#h3-kmem_init-返回候选2026-12-02)
- `vm_map_init` 交付提交 `bbb8e856c3401f6b319b26a0508ac22e56605824` 已经 [PR #41](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/41) 合入。核验默认分支 `main` 为 `464c5737bc6c8a11c009a8445446ab5a410bac50`。交付提交是其祖先且树一致。Porting Record 与 Ubuntu CI 已通过。

- **`vm_map_init` 返回已通过 H3/L7 实机检查。** 北京时间 00:51 看到蓝带下方出现绿松石色带。三个早期 zone 的自指针和非零可用元素计数均读回通过。12-02 00:53 只读 ADB 确认原厂 Android 恢复。下一项验证 `kmem_init`。 [构建与验收条件](#h3-vm_map_init-返回候选2026-12-02)
- `vm_object_bootstrap` 交付提交 `a205eb114f8fa1a091b045e7fd99787f2b3d621e` 已经 [PR #40](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/40) 合入。核验默认分支 `main` 为 `0cd29e0f3121c5e263fe3377e37a9a1c4207f9d3`。交付提交是其祖先且树一致。Porting Record、Ubuntu 和 macOS 各有成功检查。

- **`vm_object_bootstrap` 返回已通过 H3/L7 实机检查。** 北京时间 00:40 看到蓝带下方出现粉紫色带。对象 zone、两个全局队列及四个静态对象均读回通过。12-02 00:42 只读 ADB 确认原厂 Android 恢复。下一项验证 `vm_map_init`。 [构建与验收条件](#h3-vm_object_bootstrap-返回候选2026-12-02)
- `zone_bootstrap` 交付提交 `b99ebb29b35f5feff2713aabc40b21842a38f33a` 已经 [PR #39](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/39) 合入。核验默认分支 `main` 为 `76dc6d4af943bde3680eb2ae2e833028cda0a734`，交付提交是其祖先且树一致。Porting Record 与 Ubuntu CI 通过，macOS 检查在合入时排队。

- **`zone_bootstrap` 返回已通过 H3/L7 实机检查。** 北京时间 00:28，操作者看到蓝带下方的淡黄色带。单启动核计数、扩展和修剪两条异步回调记录均通过读回。12-02 00:31 只读 ADB 确认原厂 Android 恢复。下一项验证 `vm_object_bootstrap` 的对象 zone 与静态 VM 对象初始化。[构建与验收条件](#h3-zone_bootstrap-返回候选2026-12-02)
- `vm_page_bootstrap` 交付提交 `248ef097a60e3c337e9cc8b77cf1cba61c62570d` 已经 [PR #38](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/38) 合入。核验默认分支 `main` 为 `fa1636e1684a8e588efef818212effa7d7e9305c`，提交树与交付一致。

- **`vm_page_bootstrap` 返回已通过 H3/L7 实机验收。** 蓝带下方珊瑚橙色带确认已发布对齐范围和初始 wired 页数。00:20 已核验原厂 Android 恢复。下一项原始 `zone_bootstrap`。[实机证据](#h3-vm_page_bootstrap-返回候选2026-12-02)
- **`pmap_startup` 返回已同步。** [PR #37](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/37) 的交付提交为 `43f1ee029aa97dcefd03bb91379e8fbe757d007e`，已核验 GitHub 默认分支 `main` 为 `670ad08b032824e24f4c75a18306d2dc0f957369`，合并树与交付树一致。

- **H3/L7 的 `pmap_startup` 返回通过真机验收。** 北京时间 12 月 2 日 00:08，蓝带下方出现黄绿色带，确认加载器持有的 RAM 内原始枚举结束、原始函数返回、页计数和虚拟地址范围读回通过。00:09 只读 ADB 确认原厂 Android 恢复。下一项是验证 `vm_page_bootstrap` 消费范围及初始化 wired 计数。 [构建与验收条件](#h3-pmap_startup-返回候选2026-12-02)
- **H3/L7 256 页实机检查通过。** 2026-12-01 23:50（北京时间）蓝带下方亮青带确认队列链接和计数读回。23:51 已核验原厂 Android 恢复。GitHub PR #36 合入默认分支，交付提交 4809983dafaedcbd873083f1d311ccdb1fe24bf8，远端 main 为 da374fd680985a708d453bfe1b652b858b5cd81a。Git 已核验祖先关系和树一致。 [实机证据](#h3-256-页枚举与队列实机验收2026-12-01)

- **H3/L7 页描述符数组通过真机检查（2026-12-01 21:15，北京时间）。** Android 17 / A 槽的临时启动在蓝带下方显示浅紫带，确认原始 `pmap_startup` 已发布页描述符数组，边界和逐页 EL1 可写物理翻译读回均通过。21:17 只读 ADB 确认原厂 Android 恢复。下一项是验证 Low Globals 发布与首次空闲物理页入队。[实机证据](#h3-pmap_startup-页描述符数组实机验收2026-12-01)

- **Android 17 升级后基线已核验。** A 槽、Bootloader 状态与新版 ABL 到最小 SEC 的交接有实测结果。该基线用于随后通过的页描述符数组验证。[同版固件、候选与复现](#android-17-升级后基线2026-12-01)

- **H3/L7 页桶、锁和标签位图真机通过。** 10:49（北京时间）操作者确认黄绿色带，10:52 核验原厂 Android 恢复。下一项是 `pmap_startup` 受限页数组分配。[候选和验收标准](#h3-vm-页桶与标签位图候选2026-12-01)

- **H3/L7 首批 VM 页映射通过。** 01:42 金色带确认页桶与锁在诊断 RAM 内分配成功，首尾 EL1 可写翻译通过。下一项为运行并读回原始初始化循环与标签位图。[构建与实机证据](#h3-首次-vm-物理页映射候选2026-12-01)

- **H3/L7 的 VM 页初始化检查点通过。** 01:22（北京时间）薄荷绿带确认 `VM_KERN_MEMORY_ANY` 读回，停点在 `PMAP_STEAL` 前。[候选证据](#h3-vm_page_bootstrap-候选2026-12-01)
- **H3/L7 的 `machine_startup` 检查点通过。** 01:01 粉带确认原始 `machine_conf` 返回及 `machine_info` 读回，停在 `kernel_bootstrap` 前。[构建与真机证据](#h3-machine_startup-候选2026-12-01)
- **H3/L7 当前已通过启动核与定时器检查点。** 00:23 实机浅蓝带与读回条件相符，00:24 核验原厂 Android 恢复。[定时器证据与交付](#h3-启动核与定时器候选2026-12-01)
- **ABL 实时 FDT 内存取证通过（L5 子项）。** 00:36 的 BDS 屏幕确认 15 个非零内存段，00:41 已核验原厂 Android 恢复。已核对 XNU 的单区间 DRAM 判定，见 machine_startup 候选。整机可分配范围、保留区归属及 DMA 待确认。[取证候选](#abl-实时-fdt-内存候选2026-12-01)
- **原始 XNU 帧缓冲文字已通过实机。** 00:12 屏幕显示完整的 `XNU CONSOLE OK`。[实机证据](#h3-xnu-帧缓冲文字候选2026-12-01)

- **帧缓冲控制台初始化已同步。** 交付提交 6ace1b7969c09892efa85a9f9701221a6171ce1a 经 [PR #23](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/23) 合入。远端 main 核验为 83a3d28767b9cf98cb6a9b6308ec04ef41e864cf，树与交付提交一致。Ubuntu 和 Porting Record CI 通过，合入时 macOS Runner 尚在排队。

- **H3/L7 帧缓冲控制台初始化检查点通过（2026-12-01 00:01，北京时间）。** Fastboot 下载与启动均为 OKAY，退出 0。操作者看到蓝带下方琥珀橙带。原始视频控制台初始化及 PE_init_printf(FALSE) 返回，首页 EL1 可写翻译和 PE_putc 函数指针读回通过。00:02:28 只读 ADB 确认已恢复原厂 Android。下一项是验证 XNU 在帧缓冲上实际输出文字。[构建与实机证据](#h3-帧缓冲控制台实机验收2026-12-01)

- **首条原始 `kprintf` 已同步。** 交付提交 `9b14e0fdc75f697465280f6279a83fbbe628c167` 经 [PR #22](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/22) 合入。Ubuntu、macOS 和 Porting Record 检查通过。`git ls-remote` 核实 GitHub `main` 为 `a2ea385bc646c82ee5d3064fb396d1fa9f6b0120`，远端树与 PR 头一致。

- **H3/L7 首条原始 `kprintf` 检查点通过（2026-11-30 23:49，北京时间）。** Fastboot 下载和启动均为 OKAY，退出 0。操作者看到蓝带下方亮绿带，确认原始调用返回、启动阶段仍为 4、串口模式为 0，且 `PE_kputc` 指向 `console_write_unbuffered`。下一项是移除本诊断路径中未经确认的 BCM2837 panic-log 映射，验证小米帧缓冲控制台初始化。 [实机与构建证据](#h3-首条原始-kprintf-候选2026-11-30)

- **早期调试节点已同步。** 交付提交 `5d859bfab772ad7722b3074993b907ad26907b81` 经 [PR #21](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/21) 合入。Ubuntu、macOS 和 Porting Record CI 均通过。`git ls-remote` 确认 GitHub `main` 为 `2f1bf6f72315a90fe58682890ea2e03e0dc4aea2`，交付树与远端一致。

- **H3/L7 的 `arm_init` 早期调试检查点通过（2026-11-30 23:39，北京时间）。** Fastboot 下载与启动均返回 OKAY，退出 0。操作者更正后确认蓝带下方是紫带。原始 `arm_init` 保持新页表，经过 `PE_consistent_debug_inherit`、`serial_init`，并从 `STARTUP_SUB_KPRINTF` 返回。读回启动阶段为 4，串口初始化返回 0。第一条 `kprintf`、物理 UART 和完整 H3 待验收。 [实机与构建证据](#h3-arm_init-早期调试候选2026-11-30)

- **原厂恢复。** 23:44:05 只读 ADB 确认原厂 Android 16 已完成启动，槽 B。

- **`arm_vm_init` 返回节点已同步。** PR #20 的交付分支提交为 `285bf69a8be27bab1307b9ce33a16bf87f29c867`。`git ls-remote` 核验 GitHub `main` 为 `bfcaf58703efdc34c45ea19fea0332346f8e84a4`，交付树与远端一致。PR 上的 Ubuntu、macOS 和 Porting Record CI 均已通过。

- **H3/L7 的 `arm_vm_init` 返回检查点已通过。** 2026-11-30 23:27（北京时间）操作者看到蓝带下方青带。原始函数返回并通过分配游标、low globals 和抢占计数读回。下一步是验证返回后 `arm_init` 的调用链。[构建与实机证据](#h3-arm_vm_init-返回候选2026-11-30)

- **`kva_active` 已交付。** PR #19 合入 GitHub `main`，远端 SHA 核验为 `e5f63c82b17add8d84a3c334786e7ca6f2acd986`。Porting Record 和 Ubuntu CI 通过。macOS 作业未分配 Runner 即被取消，已请求重跑。

- **TTBR 切换通过真机验收（2026-11-30 18:22，中国时间，H3/L7 检查点）。** 蓝带下方橙带确认两次切换及高虚址翻译。18:24 已核验恢复原厂 Android。段权限节点经 PR #17 合入，远端 `main` 核验为 `9f6c1bcdba56e0f9a3b9a47ed1bcc85567a1d14f`。[候选证据](#h3-ttbr-切换候选2026-11-30)

- **段权限检查通过真机验收（2026-11-30 13:03，中国时间，H3/L7 检查点）。** 浅粉带验证原始保护例程返回且四个段首页读回通过。13:05 已核验恢复原厂 Android。上一节点经 PR #16 合入远端 `main`，SHA 为 `3e29509a8fa8df78591e2f6572692c98b19ec681`。[候选与实机验收条件](#h3-段权限候选2026-11-30)

- **Mach-O 段读回通过真机验收（2026-11-30 12:43，中国时间，H3/L7 检查点）。** 蓝带下方黄带确认 `__TEXT`、`__TEXT_EXEC`、`__DATA_CONST`、`__DATA` 的虚址与长度均匹配 Mach-O 段表。12:45 已核验恢复原厂 Android。下一项是运行原始 `arm_vm_prot_init` 并检查新页表中的保护映射。[真机证据](#h3-mach-o-段读回实机验收2026-11-30)
- **一级页表扩展已交付。** PR #15 合入 GitHub `main`，远端核验为 `e175b8b9c5920b757e0be47586d2196fdcb000b5`。发布树、Porting Record、Ubuntu 和 macOS 检查均通过。

- **启动核与处理器集合通过真机验收（2026-11-30 00:52，中国时间，H3/L7）。** 操作者看到蓝带下方紫带。原始 `cpu_init` 与 `processor_bootstrap` 返回，启动核运行标志、定时器截止值、处理器数组登记及集合链接读回吻合。00:54 已核验恢复原厂 Android。[实机证据](#h3-启动核与处理器集合实机验收2026-11-30)
- **原始 VM 初始页表通过真机检查（2026-11-30 12:17，中国时间，H3/L7 检查点）。** Fastboot 下载和启动均返回 OKAY。操作者看到蓝带下方亮绿带，确认 `arm_vm_init` 分配并清零前两张 4 KiB 页表，物理分配游标前进 8 KiB。12:22 只读 ADB 确认恢复原厂 Android 16、槽 B，系统已完成启动。[真机证据](#h3-原始-vm-初始页表实机验收2026-11-30)
- **初始 VM 页表已交付。** PR #14 合入 GitHub `main`，远端核验为 `d17888d4f73028443bea74987866e242e12108a8`。交付树一致，Porting Record 和 Ubuntu/macOS 检查均通过。
- **VM 可用范围与一级页表扩展通过真机验收（2026-11-30 12:35，中国时间，H3/L7 检查点）。** 蓝带下方青带确认 `avail_end`、`real_avail_end`、首批一级描述符与二级表清零、分配游标读回一致。12:36 已确认恢复原厂 Android。完整 VM 初始化、SMP 和定时器中断待验证。[真机证据](#h3-vm-可用范围与一级页表扩展实机验收2026-11-30)
- **启动核与处理器集合已交付。** PR #13 合入 GitHub `main`，远端 SHA 为 `e7533493a7d8637ebd47bd0ad67d5f164825f81c`。七个交付文件、Porting Record 及 Ubuntu/macOS CI 均已核验。
- **启动锁与定时器队列已交付。** PR #12 合入 GitHub `main`，远端 SHA 为 `c0f63ce0455d8b6aa60ad43e2e750176a4c27ea5`。七个交付文件、Porting Record 及 Ubuntu/macOS CI 均已核验。

- **启动锁与长期定时器队列通过真机验收（2026-11-30 00:40，中国时间，H3/L7）。** 操作者看到蓝带下方橙带。启动表达到 `STARTUP_SUB_LOCKS`，游标和空队列读回一致，两项扫描参数换算通过。停点在 `cpu_init` 前。[实机证据](#h3-启动锁与定时器队列实机验收2026-11-30)
- **早期时钟已交付。** PR #11 合入 GitHub `main`，远端 SHA 为 `fd63ea65917fd22a0c7d9ae5a021b57e848c4e41`。七个交付文件、Porting Record 及 Ubuntu/macOS CI 均已核验。

- **XNU 早期时钟通过真机验收（2026-11-30 00:26，中国时间，H3/L7）。** 照片显示蓝带下方青带及 `F0124F800`、`A0000000081000000`。原始 timebase 回调、时钟比例与除数读回和一秒计数值的双向换算通过。00:29 只读 ADB 确认恢复原厂 Android。[实机证据](#h3-早期时钟实机验收2026-11-30)
- **启动核数据节点已交付。** PR #10 合入 GitHub `main`，远端 SHA 为 `5df8b2ab43d851feffb385a9abcb685f0304811e`，七个交付文件以及 Porting Record、Ubuntu 和 macOS CI 均已核验。

- **启动核数据与当前线程通过真机验收（2026-11-30 00:20，中国时间，H3/L7）。** 蓝带下方出现黄带并显示 F/A。原始 `arm_init` 写入的 `BootCpuData`、`CpuDataEntries`、启动线程和 `TPIDR_EL1` 读回一致。00:22 只读 ADB 确认恢复原厂 Android。[实机证据](#h3-启动核数据与当前线程实机验收2026-11-30)
- **拓扑节点已交付。** PR #9 合入 GitHub `main`，远端 SHA 为 `45ceb60f4f347cbdf25e42bf4e272e9970e207d1`，7 个交付文件及 Ubuntu/macOS 和 Porting Record CI 均通过核验。

- **XNU 单启动核拓扑通过真机验收（2026-11-30 00:14，中国时间，H3/L7）。** 蓝带下方出现紫带并显示 F/A。原始拓扑解析返回 1 核和 1 簇，启动核编号与 MPIDR 查找均为 0。[实机证据](#h3-单启动核拓扑实机验收2026-11-30)
- **上一个节点已交付。** WFE 定时器通过 PR #8 合入 GitHub `main`，远端 SHA 为 `77717cf85224586f4989074d0a50cbc4f253c378`，7 个交付文件、14 个 Porting Record 领域及 Ubuntu/macOS CI 均通过核验。

- **原始 XNU WFE 定时器检查点通过（2026-11-29 23:50，中国时间，H3/L7）。** 白带下方读到频率 19,200,000 Hz 和启动核 `MPIDR_EL1=0x0000000081000000`。原始 WFE 事件配置、控制寄存器写入及恢复读回和虚拟计数器前进均通过。23:54 通过只读 ADB 确认恢复原厂 Android。[实机证据](#h3-原始-wfe-定时器实机验收2026-11-29)

- **早期 Platform Expert 通过真机检查（2026-11-29 23:41，中国时间）。** 操作者看到蓝带下方出现橙带。原始 1152 字节启动参数复制、`PE_init_platform(FALSE, args)` 返回和 `SecureDT` 边界读回通过。停点位于计时器初始化前。 [实机记录](#h3-早期-platform-expert-实机验收2026-11-29)

- **UniXNU 启动管理器的菜单显示与单条目枚举通过真机验证（23:32，中国时间）。** 操作者看到菜单和 Shennong RAM menu witness。范围为只读 RAM FAT 和诊断动作条目。菜单输入、正常 Payload 和磁盘启动仍待测。 [实机记录](#unixnu-只读-ram-菜单实机验收2026-11-29)

- **H3/L7 的 `_arm_init` 序言检查点通过（2026-11-29 23:06，中国时间）。** 照片显示蓝带下方为青带。原始控制流保持 MMU 开启进入高虚址 `_arm_init`，完成栈帧和虚址启动参数读回。23:26 已通过只读 ADB 核验恢复原厂 Android。 [实机记录](#h3-arm-初始化序言实机验收2026-11-29)

- **H3/L7 的 MMU 检查点通过（2026-11-29 22:25，中国时间）。** 蓝带下方的绿带确认原始转换寄存器读回、启用 MMU 及内核高虚址执行。镜像随后回到同址映射并关闭转换以显示结果。ADB 已确认原厂 Android 恢复。 [实机记录](engineering-state.md#h3-原始-mmu-切换实机验收2026-11-29)

- **H3 初始页表真机检查通过（2026-11-29 22:09，中国时间）。** 白带下方蓝带确认同址入口、内核虚址入口和中断栈地址的描述符读回匹配。候选停在配置 MMU 之前。只读 ADB 已确认原厂 Android `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。 [真机记录](engineering-state.md#h3-初始页表实机验收2026-11-29)
- **H3 启动栈已快进发布。** GitHub `main` 提交 `4119e2b8f5ce1ce911261a40ca8f2642779205d2` 的四份状态文件已核对。[Porting Record CI](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46270934345)、[Host CI](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46270934284) 和 [发布预检 CI](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46271398213) 均通过。

- **H3 启动栈真机检查通过（2026-11-29 21:59，中国时间）。** 青、品红、白色带确认 XNU 到达两个原始启动栈指针的读回检查。镜像在第一个页表写入之前停止。只读恢复核验 `adb get-state` 返回 `device`，属性为 `ro.product.device=shennong`、`ro.product.model=23116PN5BC`、`ro.build.version.release=16`、`ro.build.version.incremental=OS3.0.310.0.WNBCNXM`、`ro.boot.slot_suffix=_b`、`sys.boot_completed=1`。
- **H3 启动参数节点已发布。** `601efb91d36ea745cfadec4adf18301d12457367` 已同步至 GitHub `main`。27 项主机单测和 14 个移植记录领域通过。[Porting Record CI](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46269974026) 和 [Ubuntu/macOS 主机 CI](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46269974010) 均通过。`unixnu` Topic 已添加，`Porting record` 是 `main` 必需检查。官方页当前引用 `acea8aa2dd5d2d591128a572cfdc87802532728b`，[上游扫描](https://github.com/UniXNU/UniXNU/actions/runs/46235063496) 在发现及渲染阶段失败。

- **H3/L7 首个实机检查点通过（2026-11-29 17:58，中国时间）。** 青带下方的品红带确认原始 `VBAR_EL1` 设置及四次 `boot_args` 读取通过。候选在建立启动栈和初始页表前按设计停住。下一项为验证原始启动栈设置与初始页表构建。 [构建与实机证据](#h3-原始启动参数实机验收2026-11-29)

- **H2 已交付。** GitHub `main` 经 `git ls-remote` 核验为 `e5f9fa655db77f4d0dd41158c12147878ad88268`。交付快照通过 27 项主机测试及 14 个 Porting Record 领域校验。ADB 已确认原厂 Android 恢复。

- **H2/L6 真实 ARM64 XNU 入口交接通过（17:41，中国时间）。** 小米 14 Pro 现场照片显示青带和橙带，已确认跨过 DarwinBoot 连续内存分配并执行真实 XNU 前三条原始 CPU 入口指令。[实机证据](#h2-真实-xnu-入口交接验收2026-11-29)

- **H2 复测（2026-11-29 17:23，中国时间）。** Fastboot 下载与 Booting 均为 OKAY，退出 0。现场显示 FIT 29EF000 AT A8A04000、TRY 0 LAST 8000000000000013。最大对齐连续区为 41.93 MiB，少于所需的 50.25 MiB。尚未调用 AllocatePages。只读 ADB 已确认恢复原厂 Android。
- **H2 真实 ARM64 XNU 首测（2026-11-29 16:59，中国时间）。** Fastboot 下载和 Booting 均返回 OKAY。现场显示 P 05、E 8000000000000009 和 NO WINDOW 10000000 HEAD 3240000。DarwinBoot 未取得 50.25 MiB 的连续装载区，未跳入 XNU。只读 ADB 确认恢复原厂 Android。 [证据](#h2-真实-xnu-装载首测与复测候选2026-11-29)
- **下一项。** 推进 H3/L7，沿用实测通过的固件卷读取路径与布局，验证启动栈与初始页表构建。
- **H2 第七版合成载荷交接通过（2026-11-29，L6 合成子项）。** 现场照片从上到下显示青、品红、紫、白，品红与紫之间有预期的黑色间隙。紫带确认 DarwinBoot 在 EL1 且 SCTLR.M=1 时进入合成 Mach-O。白带确认切换代码的 Stage-1 翻译为同址。青带确认切换后 SCTLR.M/C/I 均已清零。品红确认 boot_args 的版本、内核基址与入口偏移、内存范围和帧缓冲几何通过夹具检查。真实 XNU 交接待验收。[构建与实机证据](#h2-第七版实机2026-11-29)
- **H2 第七版已临时启动（2026-11-29 16:37，中国时间）。** 经授权执行 adb reboot bootloader，退出 0。Fastboot 确认 shennong、Bootloader 模式、已解锁、槽 B 可启动且标记成功、重试计数 6。fastboot boot 下载和 Booting 均返回 OKAY，耗时 0.139 秒，退出 0。主机在 16:38:31 至 16:39:20（中国时间）的观察窗口内未发现 ADB 或 Fastboot 传输，观察脚本退出 1。操作者随后提供屏幕照片。原厂 Android 恢复单独核验。
- **H2 第七版已构建（2026-11-29，e66f5fb 加候选源码，L3/L4）。** 镜像 SHA-256 2415e07b35aa367ebd84a4b6c3b3ec9a9721aede0b0a871f2ae46b1e5c5eabda。DarwinBoot 保持当前 MMU 映射，直接跳到锁定的合成 Mach-O。紫带确认载荷入口，白带确认切换代码的入口页为同址映射，橙带报告翻译失败或非同址映射。切换后的青带确认 SCTLR 门槛，随后品红验证 boot_args。见本节实机验收。
- **H2 第六版实机（2026-11-29，25dfc4a 加候选源码）。** Fastboot 下载及 Booting 均为 OKAY（退出 0）。现场只见绿带和黄带。恢复原 SCTLR 后的白带或红带均未观察到。最后确认的位置为 SCTLR 写入前。只读 ADB 随后确认恢复原厂 Android 16、槽 B、boot_completed=1。H2/L6 待验收。
- **H2 第六版已构建（L3/L4，2026-11-29，25dfc4a 加工作树）。** SHA-256 50f7ede4dbbf363840ccde6c838eea24729905899926935be65ff2ed943c9d86。仅 DarwinBoot 改变。使用只访问寄存器的 SCTLR 关闭、读回和恢复序列，恢复后再画白带，读回不符画红带。白带确认这段关 MMU 的代码执行过。仍只看到黄带时，故障指令及异常级别仍是 UNKNOWN。实机结果见本节。
- **H2 第五版真机（2026-11-29，6fa1c34 加候选源码）。** 用户再次看到绿带和黄带。橙带和蓝带未观察到，仍无法区分 MMU 关闭后的执行与显示故障。只读 ADB 核实恢复原厂 Android、槽 B、boot_completed=1。H2/L6 待验收。[实机命令与结果](#h2-第五版实机2026-11-29)
- **H2 第五版主机验收（L3/L4，2026-11-29，6fa1c34 加候选源码）。** Android v0 镜像为 1,413,120 字节，SHA-256 9ee7706d516a48596b02eb8a58660a62b9ca4258c387e7842958ce6600d8c6db。解压后 ARM64 Image 仍为 45,416,448 字节，BootShim 与 FDT 逐字节不变。最终镜像解出两层固件卷，内层 23 个条目仅 DarwinBoot 不同。橙带在 SCTLR_EL1 写入及 ISB 后、TLBI VMALLE1 前。蓝带在 TLBI 和屏障后。到达橙带可确认切换后继续执行，未观察到橙带时还需区分执行中断与显示写入失败。候选已真机临时启动。
- 第四版证据已同步至 GitHub 功能分支 codex/shennong-h2-sctlr。远端核验 SHA 6fa1c34769c4bca665a47f460a7054b4bdff2587。主机 27 项单测和 14 个 Porting Record 领域通过。默认分支 main 核验为 c5a8916b8039d25e31c0c04979e2be5d09cf41af。
- **H2 第四版实机。** 绿带中间出现黄带，最后确认的位置在写入 `SCTLR_EL1` 前。已核验恢复原厂 Android。下轮区分 MMU 切换与 TLB 操作。[命令、摘要与结果](#h2-第四版实机2026-11-29)
- **P0 / H1 已验收，L5 通过至 DXE 驱动分派。** 最小 SEC 标记和 E/I/D/N 测量均在真机通过。板级候选首版为两条白带，修正版为三条。只读 ADB 确认恢复原厂 Android 16 OS3.0.310.0.WNBCNXM、槽 B、boot_completed=1。
- **本轮构建与修复。** 首版 DXE 标记驱动的 DEPEX 依赖镜像未提供的 PCD 协议。修正版仅调整该驱动的 PcdLib。已从固定源码复现首版原始摘要，两个修正构建逐字节一致。合成 FDT 的 QEMU EL1 A/B 分别回读两条、三条白带，防护区完整。[候选摘要与复现](h1-fastboot.md)
- **H1 后续真机里程碑。** 独立 EFI 应用从固件卷经 LoadImage/StartImage 启动，使用 GOP 显示两行文字。板级 BDS 首版仅三条白带。将 PcdDxe 加入 APRIORI 后，修正版实机显示四条，确认 BDS 入口、13 项架构协议及诊断固件的存储隔离检查通过。两版均已核验回到原厂 Android。[实机结果与构建摘要](h1-fastboot.md#efi-应用与板级-bds-真机验收2026-11-29)
- **H2 合成载荷交接首测。** 基线 `3b19cb5e42f819db63d4a4a23993306dfdf99af8` 加本地候选源码。固定 DarwinBoot `5243c68ec332a227fe3680cd5da6d5a0e127035c`、8 KiB 合成 Mach-O 与 ADT 装入同一只读 FV。DXE 堆为 Image 内 48 MiB。L4 回读核对 3 份内容、空 ramdisk/second 及候选区间与 43 个已解析静态保留区的关系。候选为 1,417,216 字节，SHA-256 `624761b0b109a2308ed7704de10ad349224687b61674879a5ef5445effe6614f`。
- **H2 真机记录（2026-11-29）。** 只读核对 `shennong / 23116PN5BC`、Android 16 `OS3.0.310.0.WNBCNXM`、槽 B 及 `sys.boot_completed=1`。经授权执行 `adb reboot bootloader`，退出 0。Fastboot 确认 `product=shennong`、`is-userspace=no`、`unlocked=yes`、槽 B 可启动且标记成功。执行 `fastboot boot shennong-unixnu-uefi-h2.img`，下载和 Booting 均为 `OKAY`，退出 0，总计 0.121 秒。原始记录在仓库外 `board-darwin-handoff.7xo_i8m8/candidate/hardware-20261129-150555.txt`。
- **H2 首测结果。** 用户观察到全程黑屏，无可见标记，随后手机自动回系统。只读 ADB 复核为相同机型、原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。三个重启原因属性均为 `bootloader`，普通 ADB 查看 `/sys/fs/pstore` 返回 `Permission denied`。故障点 `UNKNOWN`，本轮无 SEC、BDS 或 DarwinBoot 到达证据。
- **H2 第二版主机结果（L3/L4，同一基线加工作树）。** 缩小 Image 内 DXE 堆到 40 MiB 并加入 BDS 阶段码与返回状态。48 MiB 堆是否参与首测故障仍待定位。构建首次卡在独立 UEFI 编译单元的回调类型，改用 `EFI_STATUS` 后成功。1,409,024 字节镜像 SHA-256 为 `1db30ec8e277a1e88d55a4dcd2a2d5ce61c22b7a7d303c1c051d1e2759afa641`。v0/gzip/FDT 回读通过，Image 投影 `[0xa8080000, 0xaabd0000)` 与参考 FDT 的 41 个静态保留区及 FDT 窗口不重叠，另有 17 个 FDT 节点无可解析范围。最终嵌套 FV 的 DarwinBoot、合成 Mach-O 和 ADT 逐字节匹配，变量存储使用 RAM，构建未纳入持久化存储驱动。构建和回读记录位于仓库外 `board-darwin-handoff.7xo_i8m8/retry-40m-status/`。
- **H2 第二版真机结果（2026-11-29，同一基线加工作树）。** `adb reboot bootloader` 退出 0。Fastboot 核对 shennong、Bootloader 模式、已解锁与槽 B 可启动和已标记成功，重试计数 6。`fastboot boot shennong-unixnu-uefi-h2.img` 下载和启动均为 `OKAY`，退出 0，总计 0.138 秒。其后的 USB 观察器因出现身份未知的传输而退出 2。用户目视报告一条绿带持续几秒，随后黑屏，未及时拍照。独立只读 ADB 核对 `shennong / 23116PN5BC`、原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。枚举结果为 ADB 1 台、Fastboot 0 台。重启原因属性返回 `bootloader`，故障原因仍为 `UNKNOWN`。原始 Fastboot 日志在仓库外 `retry-40m-status/hardware-retry-20261129T072056709364Z.log`。
- **绿带定位与下一项。** 固定 DarwinBoot `5243c68e` 的 `DarwinBootPkg/Driver/DarwinBoot.c:1127–1140` 在 `ExitBootServices` 成功后调用 `DarwinEnter`。同目录 `Entry.S:29–71` 先画绿带，随后维护缓存、关闭 EL1 MMU 并分支到载荷。实机证据到达此跳转例程。原合成载荷在地址、EL1、MMU 和 `boot_args` 等检查通过后才画品红带，尚无品红带证据。下一版在读取 `boot_args` 前显示入口标记，保持 40 MiB 固件布局及固定 DarwinBoot 不变。H2/L6 待验收，真实 XNU 入口另验。
- **H2 第三版真机（2026-11-29 15:51，上海时间，`9e36f10` 加工作树）。** 候选 1,409,024 字节，SHA-256 `e3aa7608104e04ad4258e6b9d5c6c47f76997245b2fa186db836c35f85653779`，只有合成 Mach-O 相对第二版改变。`adb reboot bootloader` 退出 0。已解锁的 Bootloader Fastboot 确认槽 B 成功且可启动，重试计数 6。`fastboot boot shennong-unixnu-uefi-h2.img` 下载和启动均为 `OKAY`，退出 0，总计 0.123 秒。用户仅看到绿带。青带位于 `boot_args` 首次读取之前，需先通过 EL1 与 SCTLR 检查并写入帧缓冲，因此故障或停滞位于绿带和青带间，具体指令未知。USB 观察到一个短暂且身份未知的 Fastboot 传输，60 秒观察窗口内没有核实原厂恢复。随后只读 ADB 复核原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 B，`sys.boot_completed=1`。原始日志在仓库外 `h2-entry.aotc_75x/hardware-entry-20261129-155103-CST.log`。H2/L6 待验收。
- **记录入口。** [porting.toml](../porting.toml) 维护子系统范围和 Host/Device 证据。UniXNU [设备页](https://unixnu.com/zh/devices/shennong) 此轮查看时引用官方目录的历史快照 acea8aa。官网目录独立更新，该快照的旧镜像和供体不能作为当前候选的实测结果。


**H2 复现。** 先运行 `python3 scripts/build-shennong-h2-fixture.py "$FIXTURE_DIR"`，再沿用 [H1 固件构建参数](h1-fastboot.md)，加上 `--board-bds --h2-inputs "$DARWINBOOT_EFI" "$FIXTURE_DIR/kernel.macho" "$FIXTURE_DIR/kernel.macho.adt"`。DarwinBoot EFI 摘要为 `b2ebe9ad966d0dc50b8522d8dfd0926cb6a1a4d4cce50d604b891d62615b37f8`，构建脚本核对该摘要、Mu Basecore、同机型固件源码和 UniXNU 的固定 revision。生成的 Android v0 镜像保存在仓库外。


### H2 第四版实机（2026-11-29）

- 16:02（上海时间），基线 `c5a8916b8039d25e31c0c04979e2be5d09cf41af` 加本节点源码。固定 DarwinBoot `5243c68ec332a227fe3680cd5da6d5a0e127035c` 应用 [交接标记补丁](../patches/uefi/shennong-h2-transition.patch)，以固定 Mu Basecore 构建 AArch64 RELEASE。用 `scripts/build-shennong-uefi-h1.py --board-bds --h2-inputs DARWINBOOT KERNEL ADT --h2-transition-trace` 加入既有板级和参考 FDT 参数重封装。
- **L3/L4。** 候选为 1,413,120 字节，SHA-256 `c372498b075fa40d976e64ea7b942c49ec7163fa81bc74d5ce0a495f70c5c7a2`。内层 FV 23 个条目只有 DarwinBoot 不同。40 MiB Image 内 DXE 堆、BootShim、FDT、合成 Mach-O 和 ADT 沿用第三版。反汇编确认黄带在缓存维护后、写入 `SCTLR_EL1` 前，蓝带在 SCTLR/TLB 同步后、`br x1` 前。
- **实机。** 经授权执行 `adb reboot bootloader`，退出 0。只读确认 Bootloader Fastboot、shennong、解锁、槽 B 可启动且标记成功、重试计数 6。执行 `fastboot boot shennong-unixnu-uefi-h2.img`，下载及启动均返回 `OKAY`，退出 0，总计 0.122 秒。用户目视报告「绿带中间显示了黄带」。蓝、青、品红未获确认。最后确认的位置在 SCTLR 写入前，具体中断指令、载荷入口和复位原因均待确认，H2/L6 尚未验收。
- **恢复。** 60 秒 USB 观察期间只出现一次身份未知的短暂 Fastboot 枚举。随后独立只读 ADB 核对 shennong / 23116PN5BC、Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b` 及 `sys.boot_completed=1`，Fastboot 枚举 0 台。重启原因属性为 `bootloader`。仓库外证据 `h2-entry.aotc_75x/hardware-transition-20261129-160229-CST.log`、`transition-readback.txt`、`transition-darwin-enter.dis`。



### H2 第五版构建（2026-11-29）

- 第四版使用的 Silicium MemoryInitPei.c:139–142 将启用区域的 VirtualBase 和 PhysicalBase 设为同一个描述符地址。生成工作区的 shennongPkg/Library/MemoryMapLib/MemoryMapLib.c:4–9 保留 Image 内堆及 Display_Reserved 映射。这是初始化映射的源码依据。DarwinEnter 切换瞬间的实际页表内容和 MMU 关闭后的显示可见性仍未知。
- 在固定 UniXNU 的 drivers/DarwinBoot（5243c68e）上依次应用 [第四版补丁](../patches/uefi/shennong-h2-transition.patch) 与 [第五版补丁](../patches/uefi/shennong-h2-sctlr-checkpoint.patch)。构建沿用 AARCH64 RELEASE CLANGPDB 和 Mu Basecore 的固定输入。板级构建使用原板级和参考 FDT 参数及 --board-bds --h2-inputs DARWINBOOT KERNEL ADT --h2-sctlr-checkpoint，可用第四版 Android v0 镜像提供头部模板。仓库外 post-sctlr-dm1qdhij/readback.txt 与 darwin-enter.dis 保存本次回读。


### H2 第五版实机（2026-11-29）

- 16:16（上海时间），基线 6fa1c34769c4bca665a47f460a7054b4bdff2587 加本节构建源码。经授权执行 adb reboot bootloader，退出 0。主机的 UNC 脚本执行受 PowerShell 签名策略限制，改在 Windows 本地运行。首次 Fastboot 文本解析把换行当作普通字符串，身份校验退出 1，未发送镜像。修正解析后从同一 Bootloader 会话继续。
- 只读核对 shennong、Bootloader Fastboot、已解锁、槽 B 可启动且标记成功、重试计数 6。fastboot boot 下载和 boot 均返回 OKAY，退出 0，耗时 0.137 秒。用户观察到「绿带中有黄带」。橙带、蓝带、青带和品红带未观察到。最后确认的位置仍在写入 SCTLR_EL1 前，本次未证明该写入失败，也未证实载荷入口。
- 约 64 秒后 ADB 和 Fastboot 均无枚举，约 82 秒后 ADB 重新枚举。随后只读核实 shennong / 23116PN5BC、原厂 Android 16 OS3.0.310.0.WNBCNXM、槽 _b 和 sys.boot_completed=1。ro.boot.bootreason 为 bootloader。具体复位原因 UNKNOWN。两段原始日志保存在仓库外 post-sctlr-dm1qdhij/hardware-sctlr-20261129T081613150Z.log 与 hardware-sctlr-20261129T081642424Z.log。

### H2 第六版候选（2026-11-29）

- 第五版的橙带需要在 MMU 关闭后写显示缓冲。黄带重复出现，仍不能判断切换指令是否完成。第六版把关闭、ISB、读回、恢复、ISB 放在 64 字节对齐的同一个代码块，期间无显式数据访问，恢复后才用原帧缓冲映射显示白带（读回匹配）或红带（不匹配）。白带后继续原有交接序列。
- 固定 DarwinBoot 5243c68e 依次应用 shennong-h2-transition.patch 和 shennong-h2-sctlr-roundtrip.patch。由 scripts/build-shennong-uefi-h1.py --h2-sctlr-roundtrip 使用第四版的板级输入封装。1,413,120 字节 Android v0 的 SHA-256 为 50f7ede4dbbf363840ccde6c838eea24729905899926935be65ff2ed943c9d86。回读核实 BootShim、FDT、ARM64 Image 长度及嵌套 FV 的其他 22 项与第四版相同。仓库外 sctlr-roundtrip-hqc2bvhg/readback.txt 和 darwin-enter.dis 保存证据。实机结果见下节。

### H2 第六版实机（2026-11-29）

- 08:23 UTC，经授权执行 adb reboot bootloader，退出 0。Fastboot 核验 shennong、Bootloader 模式、已解锁、活动槽 B 可启动且标记成功、重试计数 6。候选 SHA-256 为 50f7ede4dbbf363840ccde6c838eea24729905899926935be65ff2ed943c9d86。fastboot boot 下载及 Booting 均返回 OKAY，耗时 0.138 秒，退出 0。
- 现场只看到绿带和黄带。白、红、蓝和载荷标记均未确认。第六版恢复 SCTLR 前无显式数据访问。连续两轮无新可见检查点，结束这条试探。原始日志位于仓库外 sctlr-roundtrip-hqc2bvhg/hardware-roundtrip-20261129T082334538538Z.log。
- 恢复期间主机一度未枚举 ADB 和 Fastboot。随后 ADB 只读确认 shennong / 23116PN5BC、原厂 Android 16 OS3.0.310.0.WNBCNXM、槽 _b、sys.boot_completed=1。H2/L6 和确切复位原因仍待核验。

### H2 第七版候选（2026-11-29）

- 基线 e66f5fb03e1e203da3422b178b6b8fb82357cad5。对固定 DarwinBoot 5243c68e 依次应用 shennong-h2-transition.patch 与 shennong-h2-mmu-entry.patch。用 scripts/build-shennong-h2-fixture.py --mmu-entry-control 构建合成载荷，再用 scripts/build-shennong-uefi-h1.py --h2-mmu-entry-control 封装。此选项要求匹配 DarwinBoot、合成 Mach-O 与 ADT 三个摘要。普通夹具的重建与第三版逐字节相同，作为此选项输入时被拒绝。
- 候选为 1,413,120 字节，SHA-256 2415e07b35aa367ebd84a4b6c3b3ec9a9721aede0b0a871f2ae46b1e5c5eabda。Android v0 头标识、gzip、嵌套 FV 及三项载荷回读通过。BootShim、外附 FDT、45,416,448 字节解压 Image 长度与第四版相同。内层 23 个条目中只有 DarwinBoot 与合成 Mach-O 变化。第 300 行紫带确认在 MMU 开启时执行合成载荷。第 350 行白带表示 AT S1E1R 成功且切换代码同址，橙带表示翻译失败或非同址。青带表示关闭后的 SCTLR 检查通过，品红表示附加 boot_args 检查通过。真实 XNU 入口仍待验证。反汇编与回读在仓库外 mmu-entry-cmj9cibh 的 darwin-enter.dis、fixture.dis、readback.txt。

### H2 第七版实机（2026-11-29）

- **H2 第七版已临时启动（2026-11-29 16:37，中国时间）。** 经授权执行 adb reboot bootloader，退出 0。Fastboot 确认 shennong、Bootloader 模式、已解锁、槽 B 可启动且标记成功、重试计数 6。fastboot boot 下载和 Booting 均返回 OKAY，耗时 0.139 秒，退出 0。主机在 16:38:31 至 16:39:20（中国时间）的观察窗口内未发现 ADB 或 Fastboot 传输，观察脚本退出 1。操作者随后提供照片。原厂 Android 恢复单独核验。
- 原始日志保存在仓库外 mmu-entry-cmj9cibh/hardware-mmu-entry-20261129T083715190365Z.log。
- 照片由操作者在真机测试后提供，原件留在仓库外。现场照片从上到下显示青、品红、紫、白，品红与紫之间有预期的黑色间隙。紫带确认 DarwinBoot 在 EL1 且 SCTLR.M=1 时进入合成 Mach-O。白带确认切换代码的 Stage-1 翻译为同址。青带确认切换后 SCTLR.M/C/I 均已清零。品红确认 boot_args 的版本、内核基址与入口偏移、内存范围和帧缓冲几何通过夹具检查。后写入的青带和品红带覆盖绿带与黄带。下一验收点为真实 XNU 入口及其启动参数解析。

### H2 真实 XNU 装载首测与复测候选（2026-11-29）

- 设备基线 92f3a847683478b0e626132ffb3872f1fbb7959d 加候选源码。16:59（中国时间）在 shennong 上经授权执行 adb reboot bootloader 和 fastboot boot。重启与临时启动均退出 0，下载与 Booting 均为 OKAY，Fastboot 用时 0.268 秒。首测镜像 SHA-256 为 6741ab309118a48eead12ead621a264b00c94718c9c350273619952a295ec7f5（5,611,520 字节）。Android v0 回读确认 8 MiB FD、104 MiB DXE 堆及 117,768,192 字节解压 Image。
- 现场照片显示 P 05、E 8000000000000009 和 NO WINDOW 10000000 HEAD 3240000。FirmwareHandoff.c 的阶段 05 调用 DarwinBoot。固定 DarwinBoot 5243c68e 的 DarwinBoot.c 中 AllocateSpan 在分配连续 head 失败后画出 NO WINDOW，返回 EFI_OUT_OF_RESOURCES。名义稀疏窗口为 256 MiB，连续 head 要求为 0x3240000（52,690,944 字节）。故障发生在拷贝 XNU 段与 ExitBootServices 之前。首测的错误行不能区分对齐后无可用连续区或 AllocatePages 返回错误。原厂 Android 16 OS3.0.310.0.WNBCNXM、槽 B 和 sys.boot_completed=1 已由只读 ADB 独立确认。
- 复测镜像 SHA-256 为 a91ad0f0c67d7117f6badf730f0bb832c3e6792c3dd7633e9ec66b71d62119b4（5,623,808 字节）。DXE 堆为 118 MiB，解压 Image 为 132,448,256 字节，投影为 [0xa8080000, 0xafed0000)，位于已有 Kernel 窗口内，低于候选 FDT 窗口。参考 FDT 的 41 个显式静态区间无交叠，另有 17 个未解析。嵌套卷、Mach-O 和 ADT 回读通过。同一源码重建的首测和复测镜像均匹配上述摘要。对比 23 项内层 FV 条目，仅 DarwinBoot 和 SimpleFbDxe 中的 DXE 堆长度字段变化。发布快照的 27 项主机单测和 14 个 Porting Record 领域通过。新增的 FIT 行显示与分配算法使用同一对齐规则的最大连续区，TRY 行显示调用次数和最后一次 AllocatePages 状态。真实 XNU 入口待实机复验。
- 复现时用 scripts/build-shennong-xnu-entry.py 从固定源码 ARM64 Mach-O 生成入口夹具。按第七版的 DarwinBoot 构建方式应用 transition 和 mmu-entry 两项补丁。window 变体再应用 patches/uefi/shennong-h2-native-window.patch。沿用第七版的固定 ADT、板级输入与封装命令，将 --h2-mmu-entry-control 换成 --h2-native-entry initial 或 --h2-native-entry window。青带确认真实入口的 EL1、同址映射、MMU 关闭及帧缓冲检查，橙带确认原始 OSLAR_EL1、DAIFSet 和 x20 参数保存。停点位于原始启动参数读取之前。

### H2 对齐连续区实测与固件卷直接读取（2026-11-29）

- 基线 b394ea637e874b0b37cb1c0763a16c30fd489979。镜像 SHA-256 为 a91ad0f0c67d7117f6badf730f0bb832c3e6792c3dd7633e9ec66b71d62119b4。经授权执行 adb reboot bootloader，退出 0。Fastboot 核对 shennong、Bootloader 模式、已解锁及槽 B 可启动且标记成功。fastboot boot 下载与 Booting 均为 OKAY，用时 0.264 秒，退出 0。照片显示 NO WINDOW 10000000 HEAD 3240000、FIT 29EF000 AT A8A04000 和 TRY 0 LAST 8000000000000013。0x29ef000 字节比所需 head 少 8,720,384 字节。0x8000000000000013 是未执行分配时的 EFI_NOT_STARTED 初始值。原厂 Android 16 OS3.0.310.0.WNBCNXM、槽 B、sys.boot_completed=1 已独立核实。
- 固定 DarwinBoot 5243c68e 的 DarwinBoot.c 中 ReadFile 为整个 Mach-O 分配 18,263,320 字节，并保留到连续区分配和拷贝完成。固定 Mu Basecore cfb93724 的 FvSimpleFileSystem.c 中 FvSimpleFileSystemRead 还使用同尺寸临时缓冲，读完即释放。新构建的变体通过内存映射 FVB 及 FvLib 直接借用同一 FV 的 RAW 段，先校验地址和长度，再验证两段输入与装载目标互不重叠。板级 BDS 不挂载 FV 文件系统。该变体只支持本候选所需的 Mach-O/ADT 对。
- L3/L4 镜像 SHA-256 为 914e1137b70d801c1e7972ba813ff71ccf5072b1193cf3b99f0dea09054994bb，5,627,904 字节。仍为 118 MiB 堆，Image 投影为 [0xa8080000, 0xafed0000)。41 个显式静态保留区无交叠，17 个未解析。两层 FV 回读确认固定 DarwinBoot、18,263,320 字节 Mach-O、656 字节 ADT 和 21 项模块。实际最大连续区、真实 XNU 入口待实机验证。
- 复现时依次应用 transition、mmu-entry、native-window 与 native-mapped 四项 DarwinBoot 补丁。沿用固定 Mach-O、ADT 与板级输入，使用 --h2-native-entry mapped 封装。实机观察新青带和橙带，或采集保留的 FIT 与 TRY 行定位分配问题。

### H2 真实 XNU 入口交接验收（2026-11-29）

- 基线 `8f0065e004dcbb10a904c89c5801a537af246e88`。2026-11-29 17:41:22（中国时间）经授权临时启动 `mapped` 候选，5,627,904 字节，SHA-256 `914e1137b70d801c1e7972ba813ff71ccf5072b1193cf3b99f0dea09054994bb`。`adb reboot bootloader` 退出 0。Fastboot 确认 `shennong`、Bootloader 模式和槽 B 可启动。`fastboot boot` 下载与 `Booting` 均返回 `OKAY`，用时 0.269 秒，退出 0。
- 现场照片从上到下显示绿带（内嵌黄带）、黑色间隔、青带和橙带。依 `scripts/build-shennong-xnu-entry.py` 的已封装入口，青带确认 XNU 入口在 EL1 执行，切换页同址映射，`SCTLR_EL1.M/C/I` 清零，且启动参数中的显示基址和几何通过夹具检查。橙带确认原始 `MSR OSLAR_EL1`、`MSR DAIFSet` 与 `MOV x20, x0` 已执行。真实 ARM64 XNU 的 L6 交接子项通过，原始 `boot_args` 读取和 H3/L7 早期初始化待验证。
- 原始启动日志保留在仓库外的 `real-xnu-mapped-bn8kxz64/hardware-xnu-mapped-20261129T094111971583Z.log`。屏幕照片单独留存。测试后首轮 `adb get-state` 返回 `no devices/emulators found`（退出 1），随后只读 ADB 确认恢复原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。

### H3 原始启动参数实机验收（2026-11-29）

- 设备源码基线 `e5f9fa655db77f4d0dd41158c12147878ad88268`，UniXNU revision `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2`。额外构建源码的 Git blob 为插桩器 `2682f8dcef8847f8a31a93ff537b7bb66546236f`、封装器 `9bf4cf8335353abc55c79f96f5bb5932bd56e7fa`。用 `scripts/build-shennong-xnu-entry.py --boot-args` 生成插桩 Mach-O，再用 `scripts/build-shennong-uefi-h1.py --h2-native-entry mapped-boot-args` 沿用 H2 的 DarwinBoot、ADT 与板级输入。Android v0 为 5,632,000 字节，SHA-256 `f2f99bc0cc5e3cea3924bae896030069fcf0cfbd762e121ed220ec7968fafa34`。
- 解包确认 BootShim 逐字节匹配 H2，21 个内层 FFS 仅 Mach-O 改变。解压 Image 范围与 H2 相同，参考 FDT 的 41 个显式保留区无交叠，17 个范围未解析。默认模式逐字节复现 H2 Mach-O，两种打包模式均拒绝另一模式的内核。
- 17:58:10（中国时间）经授权执行 `adb reboot bootloader` 和 `fastboot boot`，均退出 0。Fastboot 下载与 Booting 均为 OKAY，总耗时 0.266 秒。只读查询确认设备 `shennong`、已解锁的 Bootloader Fastboot、槽 B 可启动并标记成功。原始日志在仓库外 `h3-boot-args-zyEdjb8M/hardware-h3-boot-args-20261129T095759930555Z.log`。
- 现场照片显示青带下方出现品红带。固定 Mach-O 反汇编与插桩对照确认，`_start_first_cpu` 在 `0xfffffff00741a074` 写入 `VBAR_EL1`，四次原始读取之后于 `0xfffffff00741a08c` 转到检查点。品红表示异常向量基址读回、参数版本、虚基址、物理基址与入口偏移关系、256 MiB 诊断窗口大小和零启动标志检查通过。此检查点位于启动栈设置和页表构建之前。诊断窗口大小不代表整段物理内存可分配。只读恢复核验命令为 `adb get-state` 和 `adb shell getprop <prop>`，返回 `device`、`ro.product.device=shennong`、`ro.product.model=23116PN5BC`、`ro.build.version.release=16`、`ro.build.version.incremental=OS3.0.310.0.WNBCNXM`、`ro.boot.slot_suffix=_b`、`sys.boot_completed=1`。

### H3 原始启动栈实机验收（2026-11-29）

- 设备源码基线 `601efb91d36ea745cfadec4adf18301d12457367`，UniXNU `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2`，XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。新增插桩器和封装器的 Git blob 为 `18256c0dbf1d60092ab9b4bf99ff57270a244575`、`f5ef2e6c43db764d85b6a3b9cd2eff92aa76fdf5`。以 `--bootstrap-stack` 生成 Mach-O，再用 `--h2-native-entry mapped-bootstrap-stack` 封装。Android v0 镜像 5,627,904 字节，SHA-256 `109f51bf8f85372e1a16d2e068518f1274249fa9dabda01d5a671b8332f27170`。
- 与先前镜像比较，两层 FV 回读确认 BootShim 相同，21 个内层 FFS 只有 Mach-O 改变。解压 Image `[0xa8080000, 0xafed0000)`，41 个显式静态保留范围无交叠，17 个范围仍待解析。现有 H2 和 H3 启动参数模式均逐字节复现。
- 北京时间 21:59:15 执行 `adb reboot bootloader` 和 `fastboot boot shennong-unixnu-uefi-h2.img`，均返回 0。下载和 Booting 均为 OKAY，耗时 0.266 秒。操作员照片在青、品红色带下方显示白带。结合镜像反汇编，白带确认 `SPSel=0`、`SP_EL0=0xfffffff007b88000`、`SP_EL1=0xfffffff007b90000`，对应链接符号 `_intstack_top` 和 `_excepstack_top`。候选在 `0xfffffff00741a0c4` 转入检查，于页表清零和开启 MMU 前停住。插桩不通过启动栈读取或写入内存。只读恢复核验 `adb get-state` 返回 `device`，属性为 `ro.product.device=shennong`、`ro.product.model=23116PN5BC`、`ro.build.version.release=16`、`ro.build.version.incremental=OS3.0.310.0.WNBCNXM`、`ro.boot.slot_suffix=_b`、`sys.boot_completed=1`。
- 下一步在原始清零前验证 `x25` 指向已装载的 Mach-O 页表保留池，再检查原始描述符写入路径。依据固定 `start.s` 与 Mach-O 反汇编核对边界。

### H3 初始页表实机验收（2026-11-29）

- SHA-256 `95ab7cd2c4f0535f6b6a2ed35ae018ea1b431a7641d714fac77a1644de2ccb1f`，Android v0 为 5,619,712 字节。设备基线 `4119e2b8f5ce1ce911261a40ca8f2642779205d2`，UniXNU `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2`，XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。两份增量构建脚本的 Git blob 为 `a3b8ec52c0be9a6eb42ef77054d50c61ddc37c04`、`9bbe2dd9f7b03327de0514db69509f9f4dadaea8`。以 `--bootstrap-tables` 插桩，再用 `--h2-native-entry mapped-bootstrap-tables` 封装。
- 启动脚本执行 `adb reboot bootloader`、只读 Fastboot 身份/槽位查询、`fastboot boot shennong-unixnu-uefi-h2.img`。北京时间 22:09:56，下载与 Booting 返回 OKAY，耗时 0.267 秒，两条状态改变命令退出 0。操作员报告白带下方蓝带。只读 ADB 已确认原厂 Android `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。
- 原始 `_start_first_cpu` 在已核对的 Mach-O 内部 64 KiB 池写入页表。候选在 `0xfffffff00741a28c` 截停，此前已执行原始 `DSB ISH`。蓝带对应页表描述符读回，涵盖入口同址映射、入口内核虚址和中断栈内最后一个字的映射。位置在 `common_start`、`TCR_EL1`、`TTBR0_EL1`、`TTBR1_EL1`、`MAIR_EL1` 配置及启用 MMU 之前。
- 镜像回读验证沿用 118 MiB 堆，BootShim 与已验证版逐字节一致，内层 21 个 FFS 只有 Mach-O 改变。41 个已解析静态区间无交叠，17 个区间仍未解析。前三种候选模式的 Mach-O 均逐字节复现。下一步验证原始 MMU 配置、切换指令及切换后执行。

### H3 原始 MMU 切换实机验收（2026-11-29）

- 设备基线 `f6a060993acbb3821cf1f39c40c4b939a7a152b2`，UniXNU `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2`，XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`，DarwinBoot `5243c68ec332a227fe3680cd5da6d5a0e127035c`。使用 `build-shennong-xnu-entry.py --bootstrap-mmu` 和 `build-shennong-uefi-h1.py --h2-native-entry mapped-bootstrap-mmu`，对应 Git blob 为 `a63b513dd1272e17cd2218f947cd77e237d480ab` 和 `ec606fa833973fe7eb6ff501330c13f044976a5e`。
- Android v0 为 5,627,904 字节，SHA-256 `8010fc36c2b9f8e035db78884fb3c1ff50126dd801f653bf6a64be0af209db7d`。解码镜像与内层固件卷，确认 BootShim 一致且 21 个 FFS 中仅 Mach-O 改变。沿用 118 MiB 堆。41 个可解析的 FDT 静态区间与 Image 无交叠，另有 17 个区间待解析。启动参数、启动栈和初始页表三个对照 Mach-O 均逐字节复现。
- 反汇编保留原始 `0xfffffff00741a350` 的 `MSR SCTLR_EL1, x0` 及紧接的 `ISB`。蓝带对应页表检查。第 600–649 行黄带对应 TCR、TTBR0、TTBR1 和 MAIR 读回通过。绿带对应 MMU 启用后在高虚址执行、返回同址映射并成功清除 SCTLR 的 M/C/I 位。红带对应可报告的寄存器或切换后检查失败。探针在翻译启用时仅使用寄存器，显示沿用物理帧缓冲。
- 2026-11-29 22:25:22（中国时间），`adb reboot bootloader` 退出 0。Fastboot 只读查询确认产品 `shennong`、已解锁且位于 Bootloader 模式、当前槽 B 已标记成功。执行 `fastboot boot shennong-unixnu-uefi-h2.img`，下载和 Booting 均返回 OKAY，耗时 0.263 秒，退出 0。屏幕标记与原厂 Android 恢复待确认。
- 现场操作者报告蓝带下方为绿色。按已核对的反汇编，此标记要求 TCR、TTBR0、TTBR1 和 MAIR 读回匹配，原始 `MSR SCTLR_EL1` 与 `ISB` 后继续执行，进入内核高虚址别名，再回到同址映射并通过清除 M/C/I 后的读回检查。该候选随后停在诊断代码中。`_arm_init` 及完整 Kernel Entry 仍待实测。
- 后续只读 ADB 返回 `shennong / 23116PN5BC`、原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。原始 Fastboot 日志、构建命令和反汇编保存在仓库外。

## 已归档的供体和验证记录

2026-11-28。设备基线 `eef46b6a0b19d3ae724f4223a9b78c34dbc1f2c5` 加本轮改动，上游 `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2`。最终目标为 Xiaomi 14 Pro 真机运行 iPhone iOS 27 arm64e 原生用户态。

| 路径 | 已验证 | 阻塞 |
| --- | --- | --- |
| iPhone 16 Pro `iPhone17,1/d93ap` | iOS 27.0.1 `24A446` 为首选。Format 2 在隔离上游通过 `defconfig`、`status --json`、`ipsw info`，解析为 arm64e、4 KiB、SM8650，得到 72 条补丁路径与独立供体摘要。已通过 L1 配置解析与 L3 原生 ARM64e XNU 构建子项。已核验 OS 和 SystemOS 的 APFS UUID 及镜像摘要。 | 严格 prelink 已读入 fileset 重定位，因 147 处未解析引用拒绝输出。源 XNU 已在 QEMU 到达 _machine_startup。BSD、挂载和认证待核验。 |
| iOS 27.2.1 `24B156` | Erase/Update 清单八项资源匹配。解压 KernelCache 同为 ARM64e，305 个 fileset 条目，摘要与 `24A446` 不同。 | 升级仍需独立核验组件与 ABI。 |
| iPadOS 17.7.11 `21H461` | 默认主机基线。QEMU 上原厂 APFS 按 UUID 挂载返回 0，阶段内 167 次读成功。 | `FSIOC_KERNEL_ROOTAUTH` 返回 `EAUTH (80)`，未到用户进程。 |
| Xiaomi 14 Pro `shennong` | H1 达到 L5 的 SEC 入口与屏幕输出。测量版在 EL1 执行，Image 基址 `0xa8080000`、FDT 范围 `[0xb7dfe000, 0xb7f2d964)`。已核验回到原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 B。 | 较大负载的真机放置和内存所有权、PEI/DXE/BDS、L6 与 ARM64e 条件待测。 |

## 供体证据

- 两版范围审计均退出 0，仓库外产物目录 `ios27-2026-11-28.qgSS4Tn8` 内的 `24A446/audit-trcs.json`、`24B156/audit-trcs.json` 记录 SHA-256 和组件路径。两版 `OS`、`Cryptex1,SystemOS` 均为 AEA1。小组件通过对应清单的 SHA-384 校验。
- 两次真实失败为区分 Erase 完整安装与 Recovery 时筛选过宽，以及误将 Cryptex Trust Cache 视为 `trst`。两版最小回读均证实主 OS 用 `trst`，Cryptex 用 `trcs`。修正后两份 KernelCache 的 SHA-256 分别为 `fa07057bf34f33af1ec26681ad0c87c13e5aaa548a300740eddb0e92876e5f95` 和 `d73e369103f6baba75d3d2d1dcf38d8d88133f4f447be3fc055d35a5dc37e7bf`。历史相反摘要 `38e6d9fa…` 属于上游 iPadOS 候选。
- `24A446` 原厂内核为 Darwin 27.0.0、`xnu-13432.2.10~2`。`24B156` 为 Darwin 27.2.0、`xnu-13432.42.3~28`。两版 APFS、AMFI、CoreTrust 和 AppleImage4 的 Mach-O UUID 各自不同，具体字段见仓库外各版 `kernel-abi/summary.json`。
- Profile 使用公开 `xnu-12377.121.6@ac9718fb1af618d5ce8678d0dc6e8a58f252216f` 配套固定 Darwin 26 补丁作为源码兼容起点。72 项按顺序应用到对应公开源码，退出 0。原厂与公开源码跨 Darwin 主版本，iPhone ABI 仍需实证。根卷 UUID、认证策略、userdata 和目标 ADT 身份待实测。
- 固定 `bundle-ipsw-trust.py` 封装两版的未改动原厂 v2 模块。主 OS 和 SystemOS 的条目为 `24A446` 的 3821/130 和 `24B156` 的 3879/132。两版偏移、模块字节和 SHA-256 比对通过。Profile 固定首选版合包的 SHA-256。
- 固定框架从自己的 `profiles/os` 读取目录，裸 `--os 27` 指向 iPadOS。复制本仓库 iPhone Profile 目录到隔离的固定上游副本后，用完整名称 `--os ios-27.0.1-24A446-iphone16pro`。两次 state 断言的首次额外失败来自同名的 `patch:xnu` 与 `refer:xnu`，按类型和名称定位后，实际 XNU pin 校验通过。原厂 iPhone 清单恰好先列完整 Erase 安装，固定 CLI 的 `ipsw info` 可读取三项主要资源。
- `24A446` 整包传输在 TLS 数据接收报错后退出 1，保留断点并以较少并发续传。已用 Apple CDN 范围读取验证的证据保留。整包结果以 SHA-256 复算为准。

### H3 ARM 初始化序言实机验收（2026-11-29）

- 隔离交付基线为 `0bc52b44044037f1683871836b1412af523a8f15`。继续采用 118 MiB 堆和映射 FV。固定 UniXNU `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2`、XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`、DarwinBoot `5243c68ec332a227fe3680cd5da6d5a0e127035c`。源码 ARM64 输入 SHA-256 为 `9a721bf61a69866fbebe163429f8c49c999f1603cc9d3f370553420f471c02d1`。
- 先用 `build-shennong-xnu-entry.py --arm-init` 生成 Mach-O，再沿用 MMU 候选的加载器、诊断 ADT 和板级输入，使用 `build-shennong-uefi-h1.py --h2-native-entry mapped-arm-init` 封装。构建脚本 blob 分别为 `7733a1fc7211e05117b015584705fca71419b5ce`、`a8f810c431c707abcac527fe7a89406fcf912588`。Android v0 大小为 5,627,904 字节，SHA-256 为 `71b999460794fff2f1fd07ec10d47301099d30c313aa984fd046663467554afd`。BootShim 与 MMU 实测版一致，21 个内层 FFS 中只有 Mach-O 改变。41 个已解析静态 FDT 区间无交叠，17 项未解析。主机检查通过 27 项测试及 14 个 Porting Record 领域。
- 北京时间 23:06:36，通过 `adb reboot bootloader` 和 `fastboot boot shennong-unixnu-uefi-h2.img` 执行临时启动。下载和 Booting 均为 `OKAY`，总耗时 0.265 秒，退出 0。实机照片中蓝带下方为青带。反汇编显示 `common_start` 保持转换开启，经原始 `RET` 进入高虚址 `_arm_init`，执行原始函数序言。`0xfffffff0079e02d4` 处进入检查。青带分支要求栈帧、保存的 `X30`、栈保护值、高虚址 `VBAR` 和 `boot_args` 字段读回匹配，随后回到同址别名并关闭转换以显示标记。诊断停点在 `_arm_set_kernel_tbi` 调用前。Platform Expert 与完整 L7 待验收。
- 北京时间 23:26:31，只读 `adb get-state` 和 `adb shell getprop` 查询退出 0，确认 shennong / 23116PN5BC、`OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。原始照片及详细主机日志保留在仓库外。
- 下一候选依据固定 XNU 的 `osfmk/arm/arm_init.c:346–371` 和 `pexpert/arm/pe_init.c:406–439` 检查启动参数复制及早期 Platform Expert。现用 656 字节诊断 ADT 只含根节点和 `/chosen`。后续 `/cpus` 依赖见 `osfmk/arm64/machine_routines.c:1017–1021`，拓扑和时钟需单独取得证据。

### UniXNU 只读 RAM 菜单实机验收（2026-11-29）

- 实测构建基线为 0bc52b44044037f1683871836b1412af523a8f15 加菜单实现。交付以 707412a5dc958a5b5aec55df56ba8c0f263e49a6 为基线，保留前一轮的 ARM 初始化模式。使用 build-shennong-uefi-h1.py --menu-witness UNIXNU_EFI 封装固定 UniXNU 应用，并从 menu-witness.toml 生成 FAT 内的 EFI/UniXNU/unixnu.toml。EFI SHA-256 为 5ff6b1c093f07ec555d488aded8acd747588399cf68199f9de0a68bf620f03ba。
- 镜像 1,536,000 字节，SHA-256 为 1facc565c98bff94552e73485f96b8d319ca1dbb2025ac10bbda60e5fdbbe8fa。双层固件卷、模块白名单、原 FDT、BootShim、EFI 和 1,474,560 字节只读 RAM FAT 回读通过。RAM Block I/O 拒绝写入。唯一配置项为 shennong-menu-witness，动作是退出。固件仅绑定这一个文件系统。
- 北京时间 23:32:31 执行 adb reboot bootloader 和 fastboot boot shennong-unixnu-uefi-menu.img，均退出 0。Fastboot 下载和 Booting 均为 OKAY，总耗时 0.141 秒。操作者现场确认看到 UniXNU 菜单和 Shennong RAM menu witness 条目。覆盖官方第 2 阶段的菜单显示、从 RAM 配置解析和单条目枚举子项。菜单按键、普通启动项、常规 Payload 和 UFS 待验收。23:34 只读 ADB 尚未枚举设备，原厂 Android 恢复待复核。

### H3 早期 Platform Expert 实机验收（2026-11-29）

- 交付基线为 `7889371c0204133570eabc73d7343862d905b700`。在已验收的 ARM 初始化序言上推进原始启动参数复制和 `PE_init_platform(FALSE, args)`。先以 `--platform-expert` 构建锁定 XNU Mach-O，再用 `--h2-native-entry mapped-platform-expert` 封装。构建脚本 blob 为 `a328fada6e4ca40485f05bf2656a2bd6342d3247` 与 `5beb045f9281c0fb1d66c2fdd79fb93bfa09a7d5`。新增 Mach-O 与上轮 `--arm-init` 控制一并复现，SHA-256 分别为 `0bc1e3722d8812b11277b66fae8e0eed0476f1aa5b8fcafb27d9276943a2c73c` 和 `8abcbccda52e275a1f36b3c6a291d59f0059447905d60f358939bed65429bbb0`。
- Android v0 镜像 5,619,712 字节，SHA-256 `8735ba4a219b238b73f9f331b1e46580384b4aa3c06bb1f6435531434121976d`。以 ARM 初始化镜像为对照，BootShim 与 21 个内层 FFS 中 20 个逐字节一致。41 个可解析静态 FDT 区间无交叠，17 个未解析。诊断 ADT 仅含根和 `/chosen`，无 `arm-io`。固定 XNU 的 `pexpert/arm/pe_identify_machine.c:45–47,163–182` 因此提前返回，无平台时钟或中断覆盖。
- 23:41:42，经 `adb reboot bootloader` 和 `fastboot boot` 临时启动，Fastboot 下载与 Booting 均为 `OKAY`，退出 0，耗时 0.262 秒。蓝下橙带要求原始 1152 字节复制逐字相符，早期 Platform Expert 返回，`BootArgs`、`PE_state` 与 `SecureDT` 的 ADT 边界读回相符。红带为检查门失败，停点在 `configure_timer_apple_regs` 之前。操作者确认蓝带正下方出现橙带，满足上述判据。23:44 的只读 ADB 查询返回 `no devices/emulators found`。23:45:54 的只读 ADB 复核确认原厂 Android `OS3.0.310.0.WNBCNXM`、槽 `_b` 和 `sys.boot_completed=1`。

### H3 原始 WFE 定时器实机验收（2026-11-29）

- XNU 固定在 `d8b80295118ef25ac3a784134bcf95cd8e88109f`。交付基线 `3e73a6a6e927143f52e97baa514b93d8bd4adb45`。用 `--boot-timer` 构建诊断 Mach-O，用 `--h2-native-entry mapped-boot-timer` 封装。实测 XNU 与封装脚本 blob 分别为 `7ab428c271537cfb01f24254b42d77c2398efae3` 和 `1d4c1850d7da6927bda1d0934a1a0535d3f17686`。定时器 Mach-O `1d14cd9a56521f42d954382518ac0e2914eecfc739df50dd0c1b5a58a465492e` 与上轮 Platform Expert 对照均逐字节复现。
- Android v0 镜像为 5,627,904 字节，SHA-256 `510fdf74359107bbeac6115e099d7801f761e8867fc0c371a790c9a4984a9ced`。两层固件卷及固定 DarwinBoot、Mach-O、诊断 ADT 均通过回读。交付工作树重新封装的完整镜像与实测镜像逐字节一致。BootShim 和 21 个内层 FFS 中的其余 20 个与平台对照一致。41 个可解析的 FDT 静态区间无交叠，另有 17 个区间未解析。
- 中国时间 23:50:50，`adb reboot bootloader` 后执行 `fastboot boot shennong-unixnu-uefi-h2.img`。下载与 Booting 均返回 `OKAY`，退出 0，总耗时 0.268 秒。照片显示蓝带下方白带及 `F0124F800`、`A0000000081000000`。EL1 读出 `CNTFRQ_EL0=19,200,000 Hz`，启动核原始 `MPIDR_EL1=0x0000000081000000`。白带要求原始 WFE 函数计算的事件位与预期一致，`CNTKCTL_EL1` 的写入与恢复均通过读回，且 `CNTVCT_EL0` 前进。诊断代码临时填入 XNU timebase，随后恢复 timebase 和控制寄存器，并在 CPU 拓扑解析前停住。
- 23:52:35 的只读 ADB 查询暂未发现设备。23:54 再查返回 `device`，产品 `shennong`、型号 `23116PN5BC`、原厂版本 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。原始照片、镜像和日志保存在仓库外。
- 本次覆盖启动核的计数器和 WFE 事件寄存器。定时器中断投递、其他 CPU 状态与 Android 逻辑编号待核验。原厂合并 FDT 的 `/cpus` 使用两个地址单元和零个尺寸单元。`cpu@0/reg` 为 `<0 0>`，可供下一候选和启动核 affinity 交叉核对。该 FDT 取自已核对 SHA-256 的 `reference.dtb`，不是 Apple 诊断 ADT。

### H3 单启动核拓扑实机验收（2026-11-30）

- 基线 `77717cf85224586f4989074d0a50cbc4f253c378`。锁定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/arm64/machine_routines.c:921–977,998–1203,1228–1263` 定义 CPU 属性和拓扑解析。原厂 `reference.dtb` 的 `/cpus/cpu@0/reg=<0 0>` 与 23:50 实测 MPIDR 的 affinity 匹配。诊断 ADT 仅加入这个 `running` CPU，未启用其他 CPU。
- 用 `build-shennong-xnu-entry.py --cpu-topology STOCK_FDT` 生成 884 字节 ADT 和 Mach-O，二者均逐字节复现。实测 XNU 与封装脚本 blob 分别为 `9291a786ce01dcaac3a92fdbd09e38813b03e126` 和 `fa8e2bdf91fa5681e3fc96a9578f08c75d53b94f`。用 `--h2-native-entry mapped-cpu-topology` 封装的 Android v0 镜像为 5,627,904 字节，SHA-256 `e7c7f4a33001df85c5241f978d7adbac7bcd8d0cb0bdc9f790043520dd6bbd4e`。两层固件卷回读通过。BootShim 与 21 个内层 FFS 中的其余 19 个和定时器版逐字节相同。41 个已解析的静态 FDT 区间与 Image 无交叠，17 个区间未解析。
- 中国时间 00:14:06，经 `adb reboot bootloader` 和 `fastboot boot shennong-unixnu-uefi-h2.img` 临时启动。下载与 Booting 均为 `OKAY`，退出 0，总耗时 0.263 秒。操作者确认蓝带下方出现紫带并显示 F/A。紫带要求实时 MPIDR affinity 匹配，原始 `ml_parse_cpu_topology` 返回，原始访问器返回 1 核、1 簇、启动核编号 0、MPIDR 查找编号 0。编号属于 XNU 的单核诊断拓扑。候选随后停机。
- 00:15:30 只读 ADB 暂未枚举 Android。00:16:38 只读复核返回 `device`，型号 `23116PN5BC`，原厂 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。镜像和日志归档在仓库外。

### H3 启动核数据与当前线程实机验收（2026-11-30）

- 基线 `45ceb60f4f347cbdf25e42bf4e272e9970e207d1`，XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。原始路径依据 `osfmk/arm/arm_init.c:432–463` 与固定 Mach-O 反汇编。计时器检查后从 `0xfffffff0079e085c` 恢复执行原始 `arm_init`。调用点 `0xfffffff0079e08e4` 执行原始拓扑解析和检查，随后恢复原始启动核发布。候选在原本调用 `cpu_bootstrap` 的 `0xfffffff0079e0964` 验证并停住。
- 用 `--boot-cpu-data STOCK_FDT` 生成 Mach-O，再用 `--h2-native-entry mapped-boot-cpu-data` 封装。实测脚本 blob 为 `890593b6384c5e982bf050b87c1a65e7cd19091c` 和 `0f3826222a0f396c6f6eaa476e6c2e9c6ef42466`。Mach-O 和 884 字节诊断 ADT 均逐字节复现。Android v0 镜像 5,627,904 字节，SHA-256 `b87c67d70eda9abc8e4c67b7ff7fa5dfa21a560c5d0683cb3e9e9b1d62db51aa`。两层固件卷及固定 DarwinBoot、Mach-O 和 ADT 均通过回读。BootShim 与 21 个内层 FFS 中的其余 20 个和拓扑版一致。41 个已解析 FDT 静态区间无交叠，17 个未解析。
- 中国时间 00:20:50，经 `adb reboot bootloader` 和 `fastboot boot shennong-unixnu-uefi-h2.img` 临时启动。下载和 Booting 返回 `OKAY`，退出 0，总耗时 0.268 秒。操作者确认蓝带下方出现黄带并显示 F/A。黄带要求启动核编号、两组栈地址、`CpuDataEntries` 的物理及虚拟指针、当前线程寄存器 `TPIDR_EL1`、CPU 与线程间的相互引用及抢占计数读回均吻合。00:22:16 只读 ADB 确认原厂 `OS3.0.310.0.WNBCNXM`、槽 `_b` 和 `sys.boot_completed=1`。镜像和日志保存在仓库外。
- 固定 Mach-O 的 `cpu_bootstrap` 为单条 `ret`。后续第一处有实际初始化作用的例程是 `rtclock_early_init`，其回调在 `pexpert/arm/pe_init.c` 获取 timebase，并在 `osfmk/arm/rtclock.c:85–142` 导出时钟比例和除数。当前诊断 ADT 路径需要显式提供对应的实测频率。

### H3 早期时钟实机验收（2026-11-30）

- 基线 `5df8b2ab43d851feffb385a9abcb685f0304811e`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。原始路径依据 `osfmk/arm/arm_init.c:449–471`、`pexpert/arm/pe_init.c:556–577` 和 `osfmk/arm/rtclock.c:85–142,475–499`。诊断 ADT 未提供 `arm-io` 的时钟属性，故在原始 `rtclock_early_init` 前以本次 EL1 的 `CNTFRQ_EL0` 填入 timebase。回调的秒和微秒除数及时间比例通过读回，19,200,000 个计数与 1,000,000,000 ns 双向精确转换。诊断在 `kernel_debug_string_early` 前停住。
- 用 `--early-rtclock STOCK_FDT` 生成 Mach-O，再用 `--h2-native-entry mapped-early-rtclock` 封装。实测 XNU 与封装脚本 blob 分别为 `17ef1068889011ce662fc4c928524b1b14673931` 和 `eafdbda55ece2b1327e09b2915811b7d73847895`。Mach-O 和 884 字节诊断 ADT 均逐字节复现。Android v0 镜像 5,627,904 字节，SHA-256 `6044487cc51c1f7d3344d26d8b4032ab927170c1799964c28501127225f11955`。两层固件卷回读通过，BootShim、ADT 和 21 个内层 FFS 中除 Mach-O 外的 20 项均与前轮一致。41 个静态 FDT 区间无交叠，17 个未解析。
- 中国时间 00:26:29，经 `adb reboot bootloader` 和 `fastboot boot shennong-unixnu-uefi-h2.img` 临时启动。下载与 Booting 返回 `OKAY`，退出 0，总耗时 0.266 秒。照片显示蓝带正下方青带及 `F0124F800`、`A0000000081000000`，分别对应计数器频率 19,200,000 Hz 和启动核原始 MPIDR。00:29:02 只读 ADB 确认原厂 `OS3.0.310.0.WNBCNXM`、槽 `_b` 和 `sys.boot_completed=1`。照片、镜像和原始日志存放在仓库外。
- 下一检查点使用 `osfmk/kern/startup.c:246–284,394–420` 的原始初始化表，并读取是否达到 `STARTUP_SUB_LOCKS`。定时器中断投递和完整 L7 仍待验证。

### H3 启动锁与定时器队列实机验收（2026-11-30）

- 设备基线 `fd63ea65917fd22a0c7d9ae5a021b57e848c4e41`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。依据为 `osfmk/arm/arm_init.c:463–475`、`osfmk/kern/startup.c:246–284,394–420`、`osfmk/kern/timer_call.c:258–268,1557` 和固定 Mach-O 反汇编。诊断从原始早期调试调用恢复执行，运行原始 `kernel_startup_bootstrap` 和 `timer_call_init`，在 `cpu_init` 调用点停住。
- 使用 `--startup-init STOCK_FDT` 生成 Mach-O，使用 `--h2-native-entry mapped-startup-init` 封装。两脚本 blob 为 `6bdc08bcb74d43b0a96bfdfd79b50756d3e82a2c` 和 `d8cf22fdfac6b7b21e0dead06ef4dd9ed6d18cef`。Mach-O SHA-256 为 `52e5024330bc17b7d7a214f285506729060369bf3bce786547d4430ff8350410`，与 884 字节诊断 ADT 均逐字节复现。Android v0 镜像 5,623,808 字节，SHA-256 为 `f4b7b15f0e16f11d91faea6ffb35b80b7633ae4336ddcd0222ed43af264f85e2`。两层固件卷读回匹配。BootShim 和其余 20 个内层 FFS 与早期时钟候选一致。解压 Image 为 132,448,256 字节。41 个已解析 FDT 区间与 Image 无交叠，17 个区间待解析。
- 中国时间 00:40:08，经 `adb reboot bootloader` 和 `fastboot boot shennong-unixnu-uefi-h2.img` 临时启动。下载和 Booting 返回 `OKAY`，退出 0，总耗时 0.268 秒。操作者确认蓝带下方出现橙带。橙带要求启动阶段为 `STARTUP_SUB_LOCKS`、启动表游标指向首条未执行记录、长期队列头为空且前后链均回指、两个扫描参数由实测时钟独立换算一致。00:44:01 只读 ADB 核验返回原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b` 和 `sys.boot_completed=1`。镜像和主机日志保存在仓库外。
- 定时器中断投递、启动核处理器初始化、SMP 与完整 L7 仍待验证。

### H3 启动核与处理器集合实机验收（2026-11-30）

- 设备基线 `c0f63ce0455d8b6aa60ad43e2e750176a4c27ea5`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。原始路径见 `osfmk/arm/arm_init.c:463–481`、`osfmk/arm64/cpu.c:689–747`、`osfmk/kern/processor.c:191–235,245–316` 和固定 Mach-O 反汇编。调用 `cpu_init` 后检查启动核运行标志与本地定时器截止值 `EndOfAllTime`。继续执行原始 `processor_bootstrap` 并确认 `processor_array[0]` 和处理器到 `pset0` 的链接。停点位于 `maxmem` 查询前。
- 初版诊断代码为 3,032 字节，超过原始向量前的 2,880 字节空区，构建器拒绝。缩小读回范围后为 2,872 字节，包含在同一空区内。脚本 blob 为 `e8f10b0a7606ea4e8f95ad29618193b98b0d4501` 和 `d0627521db6667036fd8a0c37cd69f22fae55e25`。
- 使用 `--processor-init STOCK_FDT` 生成 Mach-O，再用 `--h2-native-entry mapped-processor-init` 封装。Mach-O SHA-256 为 `25415a0c6085e89e2eef94eeda06f97fc6ea498b6d36d60eadb972a80e13710f`，与 884 字节 ADT 均逐字节复现。启动锁对照 Mach-O 与已测试版本逐字节一致。Android v0 镜像 5,627,904 字节，SHA-256 为 `df9950ecdae071d27ca895c2c08659452565bcb13ad1691f61664166c5537d97`。两层固件卷读回通过。BootShim 和其余 20 个内层 FFS 与启动锁候选一致。41 个已解析 FDT 区间与 Image 无交叠，17 个待解析。
- 中国时间 00:52:45，经 `adb reboot bootloader` 和 `fastboot boot shennong-unixnu-uefi-h2.img` 临时启动。下载及 Booting 返回 `OKAY`，退出 0，总耗时 0.263 秒。操作者确认蓝带下方出现紫带。00:54:30 只读 ADB 核验返回原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b` 和 `sys.boot_completed=1`。镜像和日志保存在仓库外。
- 下一检查点是 `arm_vm_init`。它从 `boot_args.topOfKernelData` 起分配原生页表，需先证明分配起点和上界均落在本次运行保留的 RAM 内。SMP、调度上线、定时器中断投递及完整 L7 待验收。

### H3 原始 VM 初始页表实机验收（2026-11-30）

- 设备基线 `e7533493a7d8637ebd47bd0ad67d5f164825f81c`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。原始路径见 `osfmk/arm/arm_init.c:475–511`、`osfmk/arm64/arm_vm_init.c:452–477,1947–1964`。固定 DarwinBoot 工作树的 `DarwinBootPkg/Driver/DarwinBoot.c:667–698,742–748,1045–1087` 提供已分配的连续 head 和 `TopOfKernelData`，`MemoryWindow.h:22` 规定额外保留空间。运行时核验前两张页的写入范围位于本候选的 Image RAM 区间内。
- 原始 `early_random` 要求启动器提供 64 字节熵，依据 `osfmk/prng/prng_random.c:54–66,186–210` 和 `pexpert/gen/pe_gen.c:175–210`。本轮使用构建主机为一次 RAM 诊断生成的 64 字节随机种子。独立构建所得 Mach-O 逐字节一致，两份 ADT 仅种子不同，封装器拒绝全零种子和其他形状变化。
- 使用 `--vm-bootstrap STOCK_FDT` 和 `--h2-native-entry mapped-vm-bootstrap`。测试脚本 blob 为 `1b3cde9bb422d862be7c6caf6d5b6dcddccd12cf` 和 `a5dc0857beb6261e9f6f508f467cb828809a4043`。当前本地 Android v0 镜像 5,627,904 字节，SHA-256 为 `e5e7f20c58328cd1d287ac0163b37881eb736b691de3f28ddd3faeaa5f498d94`。两层固件卷和三项内嵌载荷读回通过，BootShim 不变，内层 21 项仅 Mach-O 与 ADT 变化。41 个静态 FDT 范围与 Image 无交叠，17 个待解析。种子和含种子的产物保存在仓库外。
- 中国时间 12:17:53，`adb reboot bootloader` 退出 0。Fastboot 确认 shennong、Bootloader 模式、已解锁及槽 B 可启动、标记成功、重试计数 6。`fastboot boot shennong-unixnu-uefi-h2.img` 下载和启动均返回 OKAY，退出 0，总耗时 0.269 秒。操作者看到蓝带下方亮绿带。该标记确认两页依次位于 `TopOfKernelData` 和下一页，游标前进 8 KiB，两页读回均为零。候选在写入 `avail_end` 和扩展页表前停住。12:22 只读 ADB 确认恢复原厂 Android 16、槽 B，系统已完成启动。

### H3 VM 可用范围与一级页表扩展实机验收（2026-11-30）

- 设备基线 `d17888d4f73028443bea74987866e242e12108a8`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。固定 DarwinBoot 的 `Driver/DarwinBoot.c:26,667–699,726–748,1045–1087` 与 `Driver/MemoryWindow.h:22` 表明 256 MiB 是带排除项的名义窗口。加载器分配连续 head，已用区末端追加 32 MiB。诊断仅把 XNU 内的启动参数副本限制在该 head 与 Image RAM 交集内，保留上两轮的启动镜像布局和内存外设设置。
- 固定 XNU 路径见 `osfmk/arm/arm_init.c:475–511` 和 `osfmk/arm64/arm_vm_init.c:1792–1818,1833–1898,1947–1988`。镜像内的可用物理范围、不到 1 GiB 的随机偏移和 16 MiB 补充区使原始首轮一级页表循环至多分配两张 4 KiB 二级页表。合计四张页的写入预检位于保留区内。
- 使用 `--vm-mappings STOCK_FDT` 与 `--h2-native-entry mapped-vm-mappings`。候选 5,619,712 字节，SHA-256 `7cd7b43e64cdf1d1286b1ac0f8d82166cb299f56e97ff8af5ae0fe291174beaf`。独立 XNU 样件逐字节复现，两份 ADT 仅诊断随机种子不同。两层固件卷及三个固定输入回读通过。BootShim 不变，21 个内层 FFS 中仅 Mach-O 和 ADT 改变。41 个已解析 FDT 区间与 Image 无交叠，17 个待解析。主机 27 项测试和 14 个 Porting Record 领域通过。
- 蓝带下方青带要求原始 `avail_end` 和 `real_avail_end` 匹配限额，一级描述符指向依次分配的二级页表，二级表全部为零且物理游标与页数一致。红带表示至少一项检查失败。停点在初始 Mach-O 段处理和 TTBR 切换之前。脚本 blob 为 `4bf433917a99a8386d8617880ef48c5ca3276319` 与 `504709815c1274795493dfe8ff7b54def199829e`。
- 中国时间 12:35:13，已授权的 `adb reboot bootloader` 退出 0。Fastboot 确认 `shennong`、Bootloader 模式、已解锁、槽 B 可启动且标记成功，重试计数 6。`fastboot boot shennong-unixnu-uefi-h2.img` 下载与启动均返回 `OKAY`，退出 0，耗时 0.267 秒。操作者确认蓝带下方出现青带。12:36:52 只读 ADB 核验恢复原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。
- 主机预查了同一 Mach-O 中接下来的两个边界。下一项是在 `_arm_vm_prot_init` 的调用点 `0xfffffff007410b18`，用 `LC_SEGMENT_64` 核验 XNU 读取的段地址与长度。固定 XNU `osfmk/arm64/arm_vm_init.c:1997–2104` 在该位置已读完段信息，尚未生成段保护映射。其后 `:2148–2163` 会切换 TTBR1 并用空表替换 TTBR0，现有标记通过 TTBR0 的同址入口退出。测试切换本身前，需先在新页表中验证诊断出口的映射。

### H3 Mach-O 段读回实机验收（2026-11-30）

- 测试基线 `4ef94b054e58e028182aba2cbd846c5cf1b58b8a`，交付基线 `e175b8b9c5920b757e0be47586d2196fdcb000b5`。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/arm64/arm_vm_init.c:1997–2104` 和 `libkern/kernel_mach_header.c:179–201` 定义读回。停在 `0xfffffff007410b18`，原始 `arm_vm_prot_init` 调用之前。四个段的期望值从固定 Mach-O 的 `LC_SEGMENT_64` 生成。
- 使用 `--vm-segments STOCK_FDT` 和 `--h2-native-entry mapped-vm-segments`。两个脚本的 Git blob 为 `72484cd86963b102c572c968872db817af2cc888`、`4384f9ae388fb935d24e5be91a6681eec78ec3ea`。镜像为 5,627,904 字节，SHA-256 `63c78a1013894fb65894d09000d5be0dd9b0d73089b7a51e74e1dd860a18a1ff`。独立 Mach-O 逐字节复现。两份 ADT 仅诊断种子不同。Android v0、两层固件卷及内嵌三项输入读回通过。BootShim 不变，21 个内层 FFS 中仅 Mach-O 与 ADT 改动。41 个可解析的静态 FDT 区间无交叠，另有 17 个未解析。
- 中国时间 12:43:23，已授权的 `adb reboot bootloader` 退出 0。Fastboot 核对机型与槽 B 健康状态后，`fastboot boot shennong-unixnu-uefi-h2.img` 下载和启动均返回 `OKAY`，退出 0，耗时 0.266 秒。操作者确认蓝带下方有黄带。12:45:10 用只读 ADB 确认原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。

### H3 段权限候选（2026-11-30）

- 基线 `3e29509a8fa8df78591e2f6572692c98b19ec681`。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/arm64/arm_vm_init.c:976–1185,1242–1457,2104`。候选从该处调用原始 `arm_vm_prot_init`。使用空的 `chosen/memory-map` 诊断节点，核验四个 Mach-O 段首页的物理地址、AP、PXN、UXN 和 AF。首版诊断占 2,952 字节，超过保留的 2,880 字节。去掉重复的时钟结果读取后为 2,832 字节。原始时钟初始化仍执行。
- 用 `--vm-protection STOCK_FDT` 和 `--h2-native-entry mapped-vm-protection` 构建。脚本的 Git blob 为 `3588c5c39a884d9bd33687b04e17b383787f0897`、`c3054ff323b9a7f48cd349fd9e49656e0e2d814f`。Android v0 候选为 5,632,000 字节，SHA-256 `aa6dfdda907926a618ebaf56efce4929aff69826947c19d28199e89188b26f2b`。独立 Mach-O 逐字节匹配。ADT 仅 64 字节诊断种子变化。两层 FV 回读确认 BootShim 与其他 19 个 FFS 文件一致。41 个已解析的静态 FDT 区间无交叠，17 个仍未解析。27 项主机测试与 14 个 Porting Record 领域检查通过。三项反例均在开始封装前以退出码 2 拒绝：修改种子外字节、全零种子、套用上一候选的配置名。
- 成功分支在 `0xfffffff007418e38–0xfffffff007418e40` 向帧缓冲写入 `0xffff80ff` 浅粉色，失败分支写入红色 `0xffff0000`。上机前将成功颜色误写为橙色。中国时间 13:03:39，经授权执行 `adb reboot bootloader`（退出 0）及 `fastboot boot`。Fastboot 查询确认 shennong、Bootloader 模式、已解锁及槽 B 可启动且标记成功。下载与启动均返回 OKAY，耗时 0.270 秒，退出 0。照片中蓝带正下方的浅粉带符合成功分支，确认四个段首页的物理地址、AP、PXN、UXN 和 AF 匹配。13:05:34 用只读 ADB 确认恢复原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`。该候选的停点在低位全局页表构造、physmap 和 TTBR 切换之前。
- 下一项先核验替代页表覆盖切换例程和诊断出口的高虚址，原始流程见 `osfmk/arm64/arm_vm_init.c:2106–2163`。固定 Mach-O 的两个原始切换点为 `0xfffffff007410d00` 与 `0xfffffff007410d14`，TLBI/DSB/ISB 后首条指令在 `0xfffffff007410d24`。两个原始 setter 为无栈叶函数。下一候选可在高虚址保存并读回原始和替代 TTBR，回到现有同址显示出口前恢复原表。

### H3 TTBR 切换候选（2026-11-30）

- 基线 `9f6c1bcdba56e0f9a3b9a47ed1bcc85567a1d14f`。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/arm64/arm_vm_init.c:2104–2163`。候选从新页表读取并核验两次切换所需的 2 MiB 代码块。在旧映射下预读空表地址，调用原始的 TTBR1 和 TTBR0 setter，通过原始 TLBI/DSB/ISB，再用 `AT S1E1R` 和 `PAR_EL1` 核验诊断代码的物理地址。读回后恢复两个旧 TTBR，再走同址显示出口。停在 `kva_active` 更新之前。
- 用 `--vm-ttbr STOCK_FDT` 和 `--h2-native-entry mapped-vm-ttbr` 构建。两个脚本的 Git blob 为 `8fd6431df67f2b23b8f4ce3b21280bd723419e5e`、`74a179c5556b57afc1b195540093a3380da4ac91`。首版诊断 2,912 字节，超过 2,880 字节保留区。省去已经真机验证的 WFE 重复读回，保留原始初始化及寄存器恢复。最终为 2,792 字节。
- 5,632,000 字节镜像 SHA-256 `31abbdf96b95f8c0f531e1826ce2960ef6f5375ff79b33ae25e44f5835034c3a`。独立 Mach-O 逐字节匹配，ADT 归零诊断种子后匹配。段权限对照 Mach-O 与已验收版本逐字节匹配。两层 FV 回读通过，BootShim 和其余 19 个内层 FFS 未变。41 个已解析的静态 FDT 区间无交叠，17 个仍未解析。27 项主机测试和 14 个 Porting Record 领域检查通过。
- 中国时间 18:22:22，经 `adb reboot bootloader`（退出 0）和单设备校验后执行 `fastboot boot`。Fastboot 确认 shennong、Bootloader 模式、已解锁、槽 B 可启动且标记成功。下载及启动均返回 OKAY，退出 0，耗时 0.260 秒。操作者报告蓝带下方橙带，与成功分支 `0xffff8000` 一致。18:24:19 只读 ADB 确认已恢复原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 B、`sys.boot_completed=1`。
- 下一项验证 `kva_active` 生效后 `cpu_tte` 和 `invalid_tte` 的物理窗口映射，边界见同一源码的 2158–2169 行。

### H3 kva_active 候选（2026-11-30）

- 基线 `f65fd42908875d70a2d475b496067aae24fc90dc`。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/arm64/arm_vm_init.c:375–387,2150–2163`，以及相同 Mach-O 的符号与反汇编。候选运行原始 `kva_active` 和两次 `phystokv` 更新，在 `0xfffffff007410d5c` 检查两指针均落在 physmap 且经 `AT S1E1R` 翻译回对应 TTBR 根表。在切换前核验代码块和两张全局变量页的描述符。读回结束后恢复引导页表，走同址帧缓冲出口。
- 用 `--vm-active STOCK_FDT` 构建 XNU 见证载荷，用 `--h2-native-entry mapped-vm-active` 封装。构建脚本 `build-shennong-xnu-entry.py` 和 `build-shennong-uefi-h1.py` 的 Git blob 分别为 `bde34fd320c33aa48dabf25ea7c8ac9acb01dffc`、`b020fdd2f609baccefa6b4f63410e0b6f2141588`。初版诊断为 2,976 字节，超出 2,880 字节保留区。省去已验收的部分拓扑与栈读回后缩至 2,824 字节。独立构建的 Mach-O 逐字节匹配，ADT 将两份独立生成的 64 字节种子归零后匹配。`--vm-ttbr` 对照 Mach-O 与 18:22 实机镜像所用载荷逐字节匹配。
- Android v0 镜像为 5,627,904 字节，SHA-256 `c8b5756c167d05557e2a47065a823e7fdb57154f9785e6e71b7c6dfcd9eca94f`。封装回读核验 Android 校验字段、压缩 ARM64 Image、两层 FV、Mach-O 与 ADT。BootShim 和 21 个内层 FFS 中的 19 个条目逐字节一致，包含固定 DarwinBoot。诊断变更范围为设备 RAM 中的 XNU 指令、页表、全局变量和帧缓冲。回读的 Image 区间为 `[0xa8080000, 0xafed0000)`。配套 FDT 的 41 个已解析静态区间无交叠，17 个区间的解析状态仍为 UNKNOWN。27 项主机测试、配置与固定版本解析、14 个 Porting Record 领域检查通过。
- 18:43:54（中国时间），候选哈希和只读上机预检通过。单机 ADB 确认 `shennong / 23116PN5BC`、原厂版本 `OS3.0.310.0.WNBCNXM`、槽 B、`sys.boot_completed=1`。

- 23:05:40（北京时间），经授权执行 `adb reboot bootloader`，退出 0。Fastboot 确认 shennong 处于 Bootloader 模式且已解锁，槽 B 可启动并标记成功。对上述镜像执行 `fastboot boot`，下载及启动均返回 OKAY，耗时 0.270 秒，退出 0。操作者报告蓝带正下方亮绿带，符合成功分支 `0xff00ff00`。H3/L7 验证范围为 `kva_active` 置位和两张根表的物理窗口指针。23:11:54（北京时间），只读 ADB 确认已恢复原厂 Android `OS3.0.310.0.WNBCNXM`、槽 B，`sys.boot_completed=1`。
- 下一项是推进 `arm_vm_init` 返回。固定 Mach-O 的 `0xfffffff0074110d4` 调用 `pmap_bootstrap`，随后走实际分配并清零 L3 表的路径，见固定源码 `osfmk/arm64/arm_vm_init.c:2258–2306,2327–2350`。推进到完整返回前须核验新页表下的启动栈和全局变量映射，并核算这两段分配是否在原有 RAM 上界内。

### H3 arm_vm_init 返回候选（2026-11-30）

- 候选基线 `49ecbdfa2cf4d728db29e4ba7cc0042feb927522`。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/arm/pmap/pmap.c:2051–2067,2258–2292` 要求 ADT 含 `/defaults`。诊断 ADT 补空节点，使用固定内核的 2,048 ASID 默认值。两批 L3 页表和结尾见 `osfmk/arm64/arm_vm_init.c:2254–2381`。包装器从原始 `ret` 接回控制，读取 `avail_start`、`first_avail`、low globals 中的分配区间和抢占计数。
- 通过 `--vm-return STOCK_FDT` 和 `--h2-native-entry mapped-vm-return` 构建。诊断在替换页表中以 `AT S1E1W` 核验启动栈四页和分配游标起 2 MiB 的物理地址回译，并要求后者连续可写。该 2 MiB 预算基于 4 KiB 页、至多 128 MiB 诊断 RAM、32 MiB 帧缓冲跨度及无 I/O 区间或 AuxKC 的固定 ADT。固定源码 `osfmk/arm/pmap/pmap_data.c:618–699` 的页元数据和 ASID 位图以及两批 L3 页的空间已计入。该检查针对加载器已分配的 RAM。
- 诊断汇编在 2,880 字节保留区内占 2,864 字节。省去之前测试过的部分序言、Platform Expert 与定时器队列读回，保留原始初始化调用。两次独立 Mach-O 逐字节匹配，ADT 仅本次 64 字节种子不同。`--vm-active` 对照 Mach-O 与 23:05 真机版一致。
- Android v0 镜像为 5,619,712 字节，SHA-256 `d4ae24970d6c308873ab35b024929b308c29c0e9d31faf0448fefff87f752c28`。两层固件卷和嵌入输入回读通过。BootShim、DarwinBoot 和其余 18 个固件条目保持一致，21 个内层条目只改变 Mach-O 和 ADT 两项。41 个已解析 FDT 静态区间与 Image 无交叠，17 个区间待解析。封装及诊断变更限于 RAM。只读预检确认 `shennong / 23116PN5BC` 运行原厂 Android `OS3.0.310.0.WNBCNXM`，槽 B，`sys.boot_completed=1`。
- 23:27:48（北京时间），经授权执行 `adb reboot bootloader`，退出 0。Fastboot 确认 `shennong`、Bootloader 模式、已解锁及槽 B 可启动并标记成功。对上述 SHA-256 镜像执行 `fastboot boot`，下载与启动均返回 OKAY，耗时 0.269 秒，退出 0。操作者看到蓝带下方青带，对应成功值 `0xff00ffff`。原始 `arm_vm_init` 完整返回，且 `avail_start` 位于本次预检的分配区间内，等于 `first_avail` 和 low globals 记录的分配终点，启动线程抢占计数为 0。23:29:46 只读 ADB 确认恢复原厂 Android OS3.0.310.0.WNBCNXM、槽 B，sys.boot_completed=1。诊断结束后恢复引导 TTBR 并显示标记。

- 该实测只覆盖启动核和 loader 持有的诊断 RAM。完整 L7、整机 DRAM 和 DMA 归属、SMP 与 IRQ 投递待验收。接下来从固定 Mach-O 的 `0xfffffff0079e0a14` 继续原始 `arm_init`，依次核验低全局条件分支、`PE_consistent_debug_inherit`、`serial_init` 和 `STARTUP_SUB_KPRINTF` 路径。真机 UART 可用性为 UNKNOWN。

### H3 arm_init 早期调试候选（2026-11-30）

- 设备构建基线 `285bf69a8be27bab1307b9ce33a16bf87f29c867`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。以 `--arm-init-console STOCK_FDT` 生成 Mach-O 和 ADT，再用 `--h2-native-entry mapped-arm-init-console` 封装。包装器在原始 VM 函数返回后保持新页表，返回到 `0xfffffff0079e0a14`，在 `0xfffffff0079e0a3c` 读取启动阶段和串口初始化结果。两个地址及中间指令由固定 Mach-O 反汇编和构建断言给出。见 `osfmk/arm/arm_init.c:535–552`。
- 诊断 ADT 沿用实测 VM 返回版的结构，无 `consistent-debug-root` 和 `arm-io`。固定源码 `pexpert/arm/pe_consistent_debug.c:74–89`、`pe_identify_machine.c:163–181` 和 `pe_serial.c:792–826` 给出空配置分支，不会映射 UART 或调试注册表。原生启动表到 `STARTUP_SUB_KPRINTF`，见 `pexpert/arm/pe_kprintf.c:58–74`。停点在第一条原始 `kprintf` 前，物理 UART 和正常内核控制台仍待验收。
- 5,623,808 字节 Android v0 镜像，SHA-256 `f6270f7d45e2afc618390e036281f6935db07e0d705332c1cc99d73c58a7e9fe`。两次载荷构建的 Mach-O 一致，ADT 归零种子后与已实测版一致。旧 `--vm-return` 对照 Mach-O 与实测版逐字节一致。BootShim 和 DarwinBoot 保持一致。两层固件卷和 FDT 回读通过，41 个解析区间与 Image 无交叠，17 个区间待解析。真机成功标记为蓝带正下方紫带 `0xff8000ff`，红带报告检查失败。临时启动后可长按电源键恢复原厂 Android。

- 23:38:10（北京时间），只读预检核验同一镜像 SHA-256、设备 `shennong / 23116PN5BC`、原厂 Android、槽 B 与 `sys.boot_completed=1`。本候选随后获授权临时启动。
- 23:39:54（北京时间），执行 `adb reboot bootloader`，退出 0。Fastboot 确认 `shennong`、Bootloader 模式、已解锁且槽 B 可启动并标记成功。对上述 SHA-256 镜像执行 `fastboot boot`，下载和启动均为 OKAY，退出 0，总耗时 0.267 秒。操作者将最初报告的颜色更正为蓝带下方紫带，与成功分支 `0xff8000ff` 对应。成功标记在启动阶段 4、原始 `serial_init` 返回 0、旧页表恢复和关闭转换检查之后写入。
- 实测覆盖单启动核和诊断 ADT，停在原始 `kprintf` 调用前。物理 UART、正常控制台输出和完整 H3 仍待验证。23:44:05（北京时间），只读 ADB 核对 `shennong / 23116PN5BC`、原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 `_b`、`sys.boot_completed=1`，Fastboot 枚举 0 台。
- 交付前 `bash scripts/check-host.sh UNIXNU_SOURCE OUTPUT_DIR origin/main` 通过 27 项主机测试及 14 个 Porting Record 领域检查。

### H3 首条原始 kprintf 候选（2026-11-30）

- 基线 GitHub `main` `2f1bf6f72315a90fe58682890ea2e03e0dc4aea2`，使用固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。原始调用链见 `osfmk/arm/arm_init.c:532–580`。新模式保留位于 `0xfffffff0079e0a44` 的 `kprintf` 调用，在 `0xfffffff0079e0b58` 替换 `PE_create_console` 调用。固定 Mach-O 的符号与指令断言确认停点和回读地址。`pexpert/arm/pe_kprintf.c:58–72` 定义串口不可用时的 `console_write_unbuffered` 回退。
- 固定 Mach-O 的 `PE_create_console` 在 `0xfffffff0079a6014–0xfffffff0079a6020` 对 Apple panic-log 物理地址 `0x3c0fc000` 请求映射 16 KiB。它随后读取映射地址并可能在 `0xfffffff0079a6090` 调用 `bzero`。源码见 `pexpert/arm/pe_init.c:103–108,520–533`。此区域在 shennong 上的归属为 UNKNOWN。此次候选在调用前拦截，后续需在设备配置移除固定 Apple panic-log 地址，并验证原机帧缓冲映射后再运行平台视频初始化。
- 使用 `--arm-init-kprintf STOCK_FDT` 与 `--h2-native-entry mapped-arm-init-kprintf`。5,619,712 字节镜像 SHA-256 `1af9a6677059e85c311124216470b50de68d0c92fc9cb26270639f1692dc07f0`。两层 FV 与 Android v0 回读通过。21 个 FFS 中仅 Mach-O 和 ADT 改变，固定 BootShim 与 DarwinBoot 一致，41 个已解析 FDT 区间无交叠，17 个仍未解析。`--arm-init-console` 对照 Mach-O 与 23:39 实机载荷一致。
- 亮绿带表示原始 `kprintf` 已返回、阶段值仍为 4、串口初始化返回 0、串口模式为 0，且 `PE_kputc` 指向 `console_write_unbuffered`。红带表示读回失败。真机物理 UART、实际文本输出和完整控制台仍待验收。此镜像沿用 RAM 临时启动路径。
- 23:49:31（北京时间），经授权执行 `adb reboot bootloader`，退出 0。Fastboot 核对 shennong、Bootloader 模式、解锁与槽 B 可启动且标记成功。上述 SHA-256 镜像使用 `fastboot boot` 临时启动，下载及启动均为 OKAY，退出 0，耗时 0.268 秒。操作者确认蓝带下方是亮绿带，与通过分支 `0xff00ff00` 对应。23:51:52（北京时间），只读 ADB 确认设备回到原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 B、`sys.boot_completed=1`。本节点通过 27 项主机测试与 14 个 Porting Record 领域检查。
- 固定 XNU 的 `pexpert/pexpert/arm64/BCM2837.h:63–64` 定义了该旧 panic-log 地址及长度。下一版需要只隔离诊断路径的旧映射，并核对 native framebuffer 映射实际覆盖范围。

### H3 帧缓冲控制台实机验收（2026-12-01）

- 设备基线 `a2ea385bc646c82ee5d3064fb396d1fa9f6b0120` 加本候选源码。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `pexpert/pexpert/arm64/BCM2837.h:63–64` 与 `pexpert/arm/pe_init.c:103–108,520–533` 定义了旧 panic-log 映射及可能的区域清零，shennong 上该物理范围归属为 UNKNOWN。固定 Mach-O 上保留 `PE_create_console` 栈序言和 `initialize_screen` 尾调用，在 `0xfffffff0079a6010` 保留尾部所需的模式值，在 `0xfffffff0079a6014` 跳至 `0xfffffff0079a6094`，绕过旧映射、读取和清零。
- 以 `--arm-init-video STOCK_FDT` 生成 Mach-O 和诊断 ADT，以 `--h2-native-entry mapped-arm-init-video` 组装 Android v0。5,623,808 字节，SHA-256 `357809311bf272a207995b78242b6142a31563b27d7885baa78154ee0a29adde`。两层固件卷与启动封装回读通过。与 kprintf 版相比，BootShim、DarwinBoot 和其余 19 个内层文件一致，仅诊断 Mach-O 和 ADT 改变。Image 占用 `[0xa8080000, 0xafed0000)`，与 41 个已解析 FDT 区间无交叠，17 个区间仍未解析。重新构建的 `--arm-init-kprintf` 对照 Mach-O 与 23:49 实机版逐字节一致。
- 非零 EFI GOP 帧缓冲输入沿用已验证的 `0xfc400000`、1440×3200、步幅 5760、32 bpp，候选先核对四项。原始 `PE_init_printf(FALSE)` 返回后、`cpu_machine_idle_init` 前执行读回。蓝带正下方琥珀橙带（`0xffffa000`）表示 `vinfo` 首页通过 EL1 可写地址翻译、物理页与帧缓冲吻合，且 `PE_putc` 指向 `console_write_char`。红带表示读回失败。实际文本输出、完整帧缓冲映射、面板初始化和物理 UART 待验证。
- Windows 只读预检核实镜像大小和哈希，以及 `shennong / 23116PN5BC` 原厂 Android 已完成启动、槽 B。北京时间 00:01:22 经授权使用 adb reboot bootloader（退出 0）与 fastboot boot。Fastboot 确认 shennong、Bootloader 模式、已解锁、槽 B 可启动且标记成功，重试计数为 6。下载与启动均为 OKAY，总耗时 0.268 秒，退出 0。操作者确认蓝带下方有琥珀橙带，与通过分支一致。00:02:28 只读 ADB 核验原厂 Android 16 OS3.0.310.0.WNBCNXM、槽 B、sys.boot_completed=1，Fastboot 枚举 0 台。

### H3 XNU 帧缓冲文字候选（2026-12-01）

- 设备基线 83a3d28767b9cf98cb6a9b6308ec04ef41e864cf 加本候选源码。固定 XNU d8b80295118ef25ac3a784134bcf95cd8e88109f 的 osfmk/console/serial_console.c:534–557,626–629 在早期无 ring buffer 时走原始控制台输出。osfmk/console/video_console.c:1232–1245 在图形终端未启用时不画字符。该 RAM 诊断只在已初始化的单核路径临时开启终端，通过 PE_putc 写一行，随后恢复启用标志。避免 gc_enable 在 video_console.c:342–446 中的全屏清除。
- 文字使用原始 8×16 字形，位置为第 42 行、第 82 列（从 0 开始）。固定 Mach-O 路径测量写入范围，逐条扫描线确认 15 个字符单元的首尾地址均落入正确的物理帧缓冲页，覆盖文字和末尾光标。读回光标以及首个字形的 128 个像素，按固定 XNU 原始 ISO 字体掩码比对。见 video_console.h:87–106、video_console.c:1546–1582,1701–1725、iso_font.c:309–310。
- 入口补丁区放不下完整助手。编译器确认 CCMP 即数约束后改用比较与分支。链接将 480 字节的助手放入诊断停点后未执行的 arm_init 尾部 [0xfffffff0079e0b68, 0xfffffff0079e0d48)，短于下一个符号 io_map_init 的 0xfffffff0079e0d68。入口区 2,864 字节，始终在向量前。固定 Mach-O 摘要、指令检查和改写范围均通过。
- 使用 --arm-init-text STOCK_FDT 和 --h2-native-entry mapped-arm-init-text。Android v0 镜像 5,632,000 字节，SHA-256 bf400364ea7ea8c7edaad7719ee9d502c3dd0df7cf76b4791cb2047e5a15e100。与已实测视频版相比，BootShim 不变，内层 21 个 FFS 仅 Mach-O 与诊断 ADT 改变。两层固件卷与启动封装回读通过，Image [0xa8080000, 0xafed0000) 与 41 个已解析 FDT 区间无交叠，另有 17 个待解析。视频模式对照 Mach-O 与 00:01 实机载荷逐字节相同。
- 白带表示原始写入调用返回、光标前进及首字形像素读回一致。屏幕可见的 XNU CONSOLE OK 才确认整行文字显示。红带表示读回或预条件失败。完整 H3、持续控制台输出和面板驱动仍待验证。
- 北京时间 00:12:34，经授权执行 `adb reboot bootloader`（退出 0）及 `fastboot boot shennong-unixnu-uefi-h2.img`。身份、Bootloader 模式、解锁以及槽 B 可启动且标记成功均通过只读核验。下载和 Booting 均为 OKAY，总耗时 0.269 秒，退出 0。操作者看到蓝带下方白带与完整的 `XNU CONSOLE OK`，首行实机验收通过。00:13:51 只读 ADB 确认原厂 `OS3.0.310.0.WNBCNXM`、槽 B、`sys.boot_completed=1`。
- 主机回归通过 27 项测试与 14 个 Porting Record 领域。下一项沿 `osfmk/arm/arm_init.c:591–609` 核查并执行启动核 idle 初始化与晚期 Platform Expert，记录时基回调等实际依赖。

### H3 启动核与定时器候选（2026-12-01）

- 文字节点交付提交 `6edde404584322117251f7e4d0b09f99161f4f3d` 经 PR #24 合入。以 `git ls-remote`、祖先检查和树对象核验远端 `main` 为 `9d7b50e3a25bdaa45accfe721300881de04a825f`。新候选基于该版本及本地源码。
- 固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/arm/arm_init.c:602–656` 在控制台之后初始化启动核空闲状态、晚期 Platform Expert、CPU PIO、时基和定时器控制。诊断 ADT 未提供物理控制器和 CPU PIO 区间。入口检查 `gSocPhys=0`、IRQ/FIQ 屏蔽与非活跃的分析计时器、调试时钟路径。见 `pexpert/arm/pe_identify_machine.c:199–244`、`pexpert/arm/hwtrace/hwtrace.c:479–488,508–524`、`osfmk/arm64/machine_routines.c:1201–1224,2401–2406`。
- 最终补丁保留固定 Mach-O 中的原始调用 `0xfffffff0079e0b68–0xfffffff0079e0ba4`，在读取 /chosen 的 DRAM 属性前停下。首版回读发现链接段地址与 Mach-O 写入地址相差 4 字节，未上机。最终段从 `0xfffffff0079e0bb0` 起对齐并核对链接符号。CPU 配置失败分支保留原条件，改为返回可识别红带，避免跳入已改写的旧 panic 块。
- `--arm-init-timebase STOCK_FDT` 与 `--h2-native-entry mapped-arm-init-timebase`。5,627,904 字节，SHA-256 `bb4a5104059682f9c9e230def6fc546b3605e80ea043428b6af0003ead83c0f6`。Mach-O SHA-256 `471c0b16142ef9e218132a71834e9d4422570e734f9164333fde5adc4929a016`。相较实测文字版，BootShim 相同，21 个内层 FFS 中仅 Mach-O 与 ADT 改变。两层 FV 和 Android v0 回读通过。Image 范围不变，与 41 个已解析的 FDT 范围无交叠，17 个待解析。对照模式的文字 Mach-O 与真机版逐字节一致。27 项主机测试、14 个 Porting Record 领域通过。
- 浅蓝带 `0xff40c0ff` 确认启动核 idle 标志、重置入口、时基字段、`CNTV_CTL_EL0[1:0]=1`、`CNTP_CTL_EL0[1:0]=2` 及 `DAIF.I/F` 屏蔽状态。红带表示保护条件或读回失败。此候选覆盖架构定时器控制位。GIC IRQ 投递、实际低功耗、DRAM 归属、完整 XNU 启动待验收。

- 北京时间 00:23:30，经授权执行 `adb reboot bootloader`（退出 0）和 `fastboot boot shennong-unixnu-uefi-h2.img`。Fastboot 验证 shennong、Bootloader 模式、解锁、槽 B 可启动且标记成功。下载和启动均为 OKAY，总耗时 0.284 秒，退出 0。操作者确认蓝带下方为浅蓝带，本节列出的各项读回通过。00:24:52 只读 ADB 确认恢复原厂 Android `OS3.0.310.0.WNBCNXM`、槽 B，`sys.boot_completed=1`。
- 下一项需要实机 DRAM 证据。固定 XNU `osfmk/arm/arm_init.c:635–670` 区分了内核管理的内存与整机 DRAM，并要求 `/chosen/dram-base` 和 `dram-size`。候选附加的参考 FDT 的 `/memory/reg` 四个单元均为零，只能用该 FDT 的已解析保留区做静态交叠检查。整机 DRAM 基址、大小与交接归属仍为 UNKNOWN。

- 定时器节点经 [PR #25](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/25) 合入。交付提交 `a47802cb5cb9e2f56b47a2766f95d7f9237de827` 的树与远端 `main` 的 `8e01aaa283aac443839d8c6018c0dc6267c28290` 一致，并已用 `git ls-remote` 与祖先检查核验。初次 Porting Record 检查指出构建脚本还涉及内存和镜像组装，补齐两项后通过。Porting Record、Ubuntu 和 macOS 检查均通过。

### ABL 实时 FDT 内存候选（2026-12-01）

- 基线 `8e01aaa283aac443839d8c6018c0dc6267c28290` 加候选源码。沿用定时器候选构建参数，加 `--report-live-memory`。板级 BDS 从 `gFdtHobGuid` 取得 ABL 实际传入的 FDT，复查 FDT 映射窗和 splash 保留区，读取根节点内存项、保留表和静态保留区。BDS 显示摘要后停在 `wfe`，无 DarwinBoot 调用。固件仍使用 RAM 变量，BDS 要求 Block I/O、文件系统与 Fault Tolerant Write 协议均未安装。
- 主机 ASan/UBSan 覆盖两种单元宽度、多段和显示截断、保留项交叠以及 FDT 字节保持不变。附加参考 FDT 返回 0 个非零段、1 个零长度段、41 个已解析的保留项、17 个未解析项、0 个 Image 交叠。该统计来自静态参考输入。
- L3/L4 镜像 5,636,096 字节，SHA-256 `5e10aec4b2e989ca5ca336ebc61474091b891b9e2299e883336697dd9b1c8337`。Android v0、gzip 和两层固件卷回读通过。Image 范围 `[0xa8080000, 0xafed0000)`，与参考 FDT 的 41 个可解析区间无交叠。与定时器镜像相比 BootShim 和 Image 前缀字节一致，21 个内层 FFS 只有 BDS 变化，DEPEX 一致。
- 北京时间 00:36:37，经授权执行 `adb reboot bootloader`（退出 0）及 `fastboot boot shennong-unixnu-uefi-live-memory.img`。只读预检确认 `shennong / 23116PN5BC`、原厂 Android 已启动、槽 B。Bootloader Fastboot 确认机型、解锁、槽 B 可启动且标记成功。下载与 Booting 均返回 OKAY，退出 0，总耗时 0.267 秒。00:41 的独立只读 ADB 检查确认原厂 Android `OS3.0.310.0.WNBCNXM`、槽 B、`sys.boot_completed=1`。
- 屏幕十六进制字段 `A` 为标志位，`B` 为非零内存段数，`C` 的两个数字为地址、大小各自的单元数，`D` 为 FDT 字节数，`E` 为零长度段数，`F/G` 为已解析、未解析保留项数，`H` 为 Image 交叠项数。下方最多四行 `B` 和 `S`，分别为段基址与长度。`A` 位 `1/2/4/8` 依次代表头部错误、内存项不全、保留区不全、显示截断。
- **真机屏幕验收（L5 子项）。** 操作者照片显示 `B=00000F`、`C=22`、`D=12F964`（1,243,492 字节）、`E=000001`、`F=000029` 和 `G=000011`，分别确认 15 个非零段、一个零长度段、41 个已解析保留项和 17 个未解析保留项。屏幕可列出四段，完整段列表未采集。圆角处的 `A` 和 `H` 精确值记为 UNKNOWN。保留项是条目数，可能描述同一物理区间。
- 照片可读的四个基址为 `0x816e0800`、`0x81a40000`、`0x81cf5000`、`0x81f20000`，第一段长度为 `0x31f800`。后三段长度被摄像头部分遮挡。2026-11-29 原厂 Recovery 只读 `/proc/iomem` 独立记录了下列 `System RAM` 区间。Recovery 的起止地址为闭区间，表中转换为半开区间。

| BDS 照片中的基址 | 原厂 Recovery 的对应区间 |
| --- | --- |
| `0x816e0800` | `[0x816e1000, 0x81a00000)` |
| `0x81a40000` | `[0x81a40000, 0x81bff000)` |
| `0x81cf5000` | `[0x81cf5000, 0x81d00000)` |
| `0x81f20000` | `[0x81f20000, 0x824a0000)` |

- **适用范围。** 实时 FDT 证实 ABL 交接时提供多段内存，附加静态参考只报告零长度段。Recovery 的内存登记也含 4 GiB 以上区间，其来源为 Recovery 内核。完整 ABL 段表、未解析保留区、整机内存归属和 DMA 仍待核验。下一步核对 XNU 的 `/chosen/dram-base`、`dram-size` 和 `is_dram_addr` 如何处理空洞，保留已验证的连续 Image 装载区。原图和日志留在仓库外。

### H3 machine_startup 候选（2026-12-01）

- 基线 `a6701d9f69c6235a402e0a29d455f654bad89a53` 加本候选源码。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/arm/arm_init.c:635–670` 分别使用内核管理的内存和 `/chosen/dram-base`、`dram-size`。同一版本的 `osfmk/mach/arm/vm_param.h:302–303` 将 DRAM 判定写成单一区间，`osfmk/arm/pmap/pmap.c:5834–5864` 根据该判定处理映射。ABL 照片只覆盖 15 段中的 4 段，整机 DRAM 属性与保留区归属仍为 UNKNOWN。
- `--machine-startup STOCK_FDT` 保持已实测的装载区及页表。诊断分支检查整机 DRAM 全局值仍为零，调用原始 `early_random` 并按源码掩码初始化栈保护值，再进入原始 `machine_startup`。该例程保留原始 `machine_conf` 调用，只将进入 `kernel_bootstrap` 的最终分支改接检查点。依据为 `osfmk/arm64/machine_routines.c:500–515` 和固定 Mach-O 的 `_machine_conf`、`_machine_startup` 反汇编。
- 用 `--h2-native-entry mapped-machine-startup` 封装。Android v0 镜像 5,632,000 字节，SHA-256 `a080d0233e613a78904d5a3a3808b2e9b695ceb4739dfcf812b23acd822de00d`。诊断 Mach-O SHA-256 `9c8cc660589edf4c7135d06f2e06f4567d90eb6a39ba3be7be212908ea0cae38`。Android v0、gzip 和两层 FV 回读通过。BootShim 与已实测定时器候选相同，21 个内层 FFS 仅 Mach-O 与诊断 ADT 改变。Image 仍为 `[0xa8080000, 0xafed0000)`。参考 FDT 的 41 个可解析区间均无交叠，17 项归属待核验。构建、回读和设备日志保存在仓库外。
- 北京时间 01:01:14，经专项授权执行 `adb reboot bootloader`（退出 0）和 `fastboot boot shennong-unixnu-uefi-h2.img`。只读预检确认机型、Bootloader 模式、解锁、槽 B 可启动且标记成功。下载与启动均为 OKAY，总耗时 0.266 秒，退出 0。操作者确认蓝带下方有粉带，验证 `machine_info.memory_size` 与诊断范围的 `mem_size` 一致，三个启动核计数字段均为 1。 01:04:01 只读 ADB 确认恢复原厂 Android `OS3.0.310.0.WNBCNXM`、槽 B、`sys.boot_completed=1`。
- 下一项是从 `osfmk/kern/startup.c:426–455` 的原始 `kernel_bootstrap` 起点核对 `vm_mem_bootstrap` 的写入与映射范围。完整 H3、GIC IRQ、SMP 和整机 DRAM 管理待验收。

### H3 vm_page_bootstrap 候选（2026-12-01）

- 已验收的 `machine_startup` 节点经 PR #27 合入 GitHub `main`。核验远端 `58645c65ef19196b752766b86ad18d8c71c9fae9` 与交付提交 `445986d37556f0b16252bf3697cec1f84c9d9d0d` 的树一致。本候选基于该合入提交。
- 固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/kern/startup.c:426–439` 和 `osfmk/vm/vm_init.c:100–120` 给出 `kernel_bootstrap` → `vm_mem_bootstrap` → `vm_page_bootstrap` 调用链。`osfmk/vm/vm_resident.c:922–1082` 初始化队列、锁、页颜色与静态分配标签，然后执行 `STARTUP_SUB_PMAP_STEAL`。启动子阶段先执行注册的回调。单核路径下，`osfmk/arm/cpu_common.c:738–764` 记录 per-CPU 元数据后返回。`osfmk/vm/vm_map.c:1293–1320` 通过 `osfmk/kern/zalloc.c:10595–10628` 使用静态早期 zone 缓冲区。之后 `osfmk/vm/vm_resident.c:1140–1182` 为桶和锁调用 `pmap_steal_memory`。映射循环见同文件 1231–1337，ARM 物理游标在 `osfmk/arm/pmap/pmap.c:2686–2753` 推进。扩展候选时，先确认链接后的启动回调及其写入范围，再核对物理游标、可用页数、首尾虚址翻译和页表占用。
- 跨过 `PMAP_STEAL` 时保留诊断 ADT 不包含 `socd-trace-ram` 的条件。当前 ADT 回读无此节点。固定源码 `osfmk/kern/socd_client.c:55–81` 和 `pexpert/arm/pe_init.c:845–884` 表明缺少该节点时回调直接返回，节点存在时则会映射并写入板级日志 RAM。
- `--vm-page-init STOCK_FDT` 保留已有的 `machine_conf` 读回，并将通过分支接回原始 `kernel_bootstrap`。检查点替换固定 Mach-O 的 PMAP_STEAL 调用，读取 `VM_KERN_MEMORY_ANY` 的条目指针和打包后的引用计数及标签。主机回读核对三个原生栈帧、链接地址和进入检查点前的分支目标。原先 `--machine-startup` 对照 Mach-O 与真机签名摘要逐字节一致。
- 用 `--h2-native-entry mapped-vm-page-init` 封装。Android v0 镜像 5,632,000 字节，SHA-256 `cadca10727bd52a6eecf363b86168ee7e2bb1bd19565c683c79ef39b112e6318`。Android v0、gzip 和两层 FV 回读通过。相较 PR #27 的实机候选，BootShim 不变，21 个内层 FFS 仅 Mach-O 与诊断 ADT 变化。Image 仍为 `[0xa8080000, 0xafed0000)`。参考 FDT 的 41 个已解析区间无交叠，17 项归属待核验。
- 01:11（北京时间），主机重新计算镜像 SHA-256，并通过只读 ADB 确认 shennong 已回到原厂 Android、槽 B，启动完成。
- 01:22:17（北京时间），经专项授权执行 `adb reboot bootloader` 和 `fastboot boot shennong-unixnu-uefi-h2.img`，均退出 0。只读 Fastboot 预检确认 shennong、Bootloader 模式、已解锁、槽 B 可启动且标记成功。下载和启动均为 OKAY，总耗时 0.266 秒。操作者确认蓝带下方有薄荷绿带。01:24:54 只读 ADB 确认原厂 Android `OS3.0.310.0.WNBCNXM`、槽 B、`sys.boot_completed=1`。
- **验收范围。** 薄荷绿带 `0xff20e090` 确认原始代码写入的 `VM_KERN_MEMORY_ANY` 指针与预期静态条目相同，引用计数为 2、标签为 255。停点在 `PMAP_STEAL` 之前。整机 DRAM、VM 页分配及完整 H3 等待后续验收。

### H3 首次 VM 物理页映射候选（2026-12-01）

- 构建基线为 GitHub `main` 的 `12edc5767e47b8f7807326d19e6a804aad8038fc` 加本候选源码。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/vm/vm_resident.c:1082,1156–1165,1231–1351` 进入 `STARTUP_SUB_PMAP_STEAL` 并分配页桶和锁。ARM pmap 的虚址窗与物理页游标见 `osfmk/arm/pmap/pmap.c:2306–2307,2686–2753`。
- `--vm-page-alloc STOCK_FDT` 保留原始阶段回调，在两处原始分配调用前检查 loader RAM 预算、4 KiB 页对齐和空闲叶描述符。分配后读回两处地址、虚拟游标和首尾的 EL1 可写物理翻译。金色带（`0xffffae00`）确认这些检查通过，红带表示诊断检查失败。候选在页桶和锁初始化循环前停止。板级完整 DRAM 归属、正常 VM 页队列和完整 H3 待验证。
- `--h2-native-entry mapped-vm-page-alloc` 构建 Android v0 镜像，5,627,904 字节，SHA-256 `7394ed6e6d536cb9f2475b8279d52f2876f9fb6468d057645746333ff11a8655`。Android v0、gzip 和两层固件卷回读通过。相较薄荷绿带候选，BootShim 不变，21 个内层 FFS 中仅 Mach-O 与诊断 ADT 变化。解压 Image 仍为 `[0xa8080000, 0xafed0000)`，参考 FDT 的 41 个已解析区间无交叠，17 项待核验。构建、回读与原始实机证据保存在仓库外。
- 固定 UniXNU 的 14 个 Porting Record 领域和 27 项主机测试通过。
- 北京时间 01:42:08，经专项授权执行 `adb reboot bootloader` 和 `fastboot boot shennong-unixnu-uefi-h2.img`，两条命令均退出 0。Fastboot 确认 shennong、Bootloader 模式、已解锁、槽 B 可启动且已标记成功。下载和启动均为 OKAY，总耗时 0.269 秒。操作者确认蓝带下方为金色带，达到本节 H3/L7 检查点。01:43:25–34 只读 ADB 核验回到原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 B，`sys.boot_completed=1`。
- 下一次候选沿固定 XNU `osfmk/vm/vm_resident.c:1165–1179` 执行并读回页桶、锁及标签位图。单独核算 `pmap_startup` 对 resident page 数组和自由页队列的依赖。

### H3 VM 页桶与标签位图候选（2026-12-01）

- 基线 `848b9ffb3b2a6cafba140ac7ac282a923c01f6e0` 加候选源码，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。沿用上一轮的分配检查，验证每页的可写物理翻译后回到原始页桶初始化。页桶为空，锁为未持有且类型为 `0x11`，全部 24 个标签位图字应与原始初始化循环一致。来源为固定 XNU 的 `osfmk/vm/vm_resident.c:1156–1179,9248` 与候选反汇编的 `_vm_page_bootstrap`、`_lck_spin_init`。
- 使用 `--vm-bucket-init STOCK_FDT` 构建 Mach-O，并以 `--h2-native-entry mapped-vm-bucket-init` 封装。Android v0 为 5,623,808 字节，SHA-256 `d9341c2a994fac2b19e8f173c40c3bf1d3d9ebcd76e43376fa2cb67fbd248a4d`。Android v0、gzip 和两层固件卷回读通过。与金色带候选相比，BootShim 不变，21 个内层 FFS 只变更 Mach-O 和诊断 ADT。Image 为 `[0xa8080000, 0xafed0000)`，参考 FDT 的 41 个可解析区间无交叠，17 项仍待核验。固定 UniXNU 的 14 个 Porting Record 领域、配置及依赖固定版本检查、27 项主机测试均通过。
- 北京时间 2026-12-01 10:49:17 执行 `adb reboot bootloader` 后用 `fastboot boot shennong-unixnu-uefi-h2.img` 临时启动。两条命令退出 0。Bootloader Fastboot 核验 shennong、解锁、槽 B 可启动且已标记成功。下载和启动均为 OKAY，总耗时 0.262 秒。操作者确认蓝带下方出现黄绿色带（`0xffc0ff50`），原始页桶、锁和标签位图三组读回通过。候选停在 `pmap_startup` 调用前。10:52:49 起只读 ADB 核验已恢复原厂 Android `OS3.0.310.0.WNBCNXM`、槽 B、`sys.boot_completed=1`。
- 后续边界。固定 XNU `osfmk/vm/vm_resident.c:1375–1379,1414–1457,1554–1600` 和 `osfmk/arm/pmap/pmap.c:2680–2740` 表明，ARM64 按剩余物理区间估算数组容量，再从同一范围逐页取页。候选反汇编 `_pmap_startup+0xf4–0x110` 确认页描述符为 48 字节，首次分配传入 `might_free=1`。现有页桶守卫只接受 `might_free=0`。下一步应为该调用单独检查页数组映射和预算，保证分配后至少留有一页，再验证 Low Globals 发布与首个自由页入队。范围保持在 loader 持有的连续 RAM 内。

## 交付分支（2026-11-29）

GitHub 默认分支 `main` 是已验收里程碑的交付目标。此次交付包含 H1 真机标记 `5c686f3`、原厂 Android 恢复 `69c6492`、SEC 测量镜像主机验收 `a7444cd` 和交接布局预检 `5309631`。测量候选的真机结果见下文。

## P0 实机路径

### H1 最小 SEC 真机标记（2026-11-29）

设备基线 `984a034d788f7e2da9bcf590b26cc76bced501e4` 加本提交中的 H1 源码。Bootloader Fastboot 的 `boot` 返回 0，用户在 Xiaomi 14 Pro 上拍到探针的两条亮带和暗带。最小探针验收通过，证实 L5 的 SEC 入口和屏幕显示。该镜像在 ABL 装载区原地执行，解压占用 8,256 字节。原始照片和镜像保存在仓库外。复现、摘要、退出码及测试范围见 [H1 实测](h1-fastboot.md)。

### SEC 入口测量镜像（2026-11-29）

设备基线 `69c64921423e5b9db50cd9b434134ca1b3c5721f` 加本次提交源码。测量版构建与 QEMU 验收通过。EL1 和 EL2 均显示正确的异常级别、加载后 Image 基址、FDT 基址及长度。默认 H1 镜像逐字节不变。[构建与证据](h1-fastboot.md#sec-入口测量镜像的主机验收2026-11-29)

### SEC 测量镜像真机验收（2026-11-29）

基线 `79532c54a3e0d59880aaf5624aab94b4b201240a`。Fastboot 下载和启动均成功，照片确认 EL1、Image 基址 `0xa8080000`、FDT 基址 `0xb7dfe000`、大小 `0x0012f964`。之后 ADB 核验恢复槽 B 原厂 Android。以实测坐标和合成 FDT 在 QEMU EL1 复测较大固件，布局预检退出 0，SEC 交接 DXE，诊断 BDS 的 13 个架构协议齐备，FDT 与旧 FD 保护区逐字节保留。较大负载实机放置及内存所有权仍待测。[H1 实测与内存区间](h1-fastboot.md#sec-入口四项实机测量2026-11-29)

### 交接布局预检（2026-11-29）

实物参考输入复核通过既定判定：静态 FD 和 ramoops 相交 3 MiB，缺真实入口和 FDT 范围时报告 `UNKNOWN`。两套审核工具及 12 项单测已纳入同一交付。[布局预检](h1-fastboot.md#sec-到-dxe-的布局预检2026-11-29)

### 原厂 ABL 装载地址静态证据

活动槽匹配的 LinuxLoader PE `025894c9f45fd100319da9c48df34be38f833272e8fc98d810c38cdeecd21ede`。`0xa47c–0xa480` 清标志，`0xa4ac–0xa4c4` 在识别 gzip 后设标志，`0xa710–0xa754` 由此走固定偏移 `0x80000` 而非 Image 头 `text_offset`。`0xa688–0xa6cc` 的选基址分支先取运行时输入，`0x1153c–0x11590` 读取 Runtime Services 变量 `KernelBaseAddr` 和 `KernelSize`。两处原名分别在 PE RVA `0xc9d90` 和 `0xca276`。原厂 UEFI、XBL 和 XBL 配置的明文扫描未定位变量提供者。仅确认了常见路径中的偏移，实际基址、入口及 DTB 区间仍为 UNKNOWN。继续从固定固件追踪变量与路径来源。该分析早于 H1，绝对地址仍待测。见 [ABL 预检](p0-abl-handoff.md)。

### 诊断固件的 DXE 堆（2026-11-29）

设备基线 `a72f7b396443c9fddd7aa403de4ef9517df80468`。从现有 QEMU 板级夹具复制两套源目录，固定候选 `uefi-sheng@874f830a22661d57e134ecc6ba97450194dcb925` 和 Mu Basecore `cfb93724a06ff86ff5ba971413368a7809ee42a5`。只修改隔离副本 `Platforms/Xiaomi/shennongPkg/Library/MemoryMapLib/MemoryMapLib.c:45` 的 `DXE_Heap` 长度，从 `0x1ba00000`（442 MiB）减到 `0x01000000`（16 MiB）。基址沿用夹具中的 `0xb8000000`。SEC 从该描述符建 HOB 和内存布局（`Silicon/Silicium/SiliciumPkg/Sec/Sec.c:100–118`）。

- **固件构建及 QEMU。** 两份 RELEASE CLANGPDB 构建退出 0。用 `run-shim-gop.sh` 验证三组，全部退出 0，输入摘要通过 5/5。SEC 交接时从 HOB 回读堆为 `[0xb8000000,0xb9000000)`，空闲区为 `[0xb8001c38,0xb8ee8000)`。三组都安装 13/13 个 DXE 架构协议，正对照显示 887 个非黑像素，截图和 442 MiB 基线逐字节相同。缺目标和缺 GOP 各在对应步骤返回 `EFI_NOT_FOUND`。
- **4 MiB 对照。** 仅将正向夹具的堆缩为 `0x00400000`。构建退出 0，完整跟踪在进入 BDS 前退出 1。QEMU 首个异常为数据中止，FAR `0x10`。根据 DxeCore 链接映射，故障指令 RVA `0xe7bc` 经 `mDebugTable` 空指针写 CRC。对同一构建加两个返回断点，两次 1025 页的申请均返回 `EFI_OUT_OF_RESOURCES`，16 MiB 对照首次申请返回 0。源码对应固定 Mu `MdeModulePkg/Core/Dxe/Misc/DebugImageInfo.c:43–87,142–148`。
- **与真机快照比较。** 在既有 Recovery 的 `/proc/iomem` 记录中，16 MiB 范围与已采集的保留区相交 0 字节，442 MiB 候选相交 130 MiB。FD 仍完全落入 3 MiB 的原重叠范围。ABL 交接时的内存所有权、板级可见输出、独立恢复入口及 H1/L5 均待验证。
- **备用入口核验。** 活动槽原机备份的 `boot_b` 和 `recovery_b` 摘要均匹配。对 v4 `boot_b` 的内嵌 IKCONFIG 核验 gzip 和结束标记后，`CONFIG_KEXEC`、`CONFIG_KEXEC_FILE` 均未启用，`recovery_b` 头中的内核长度为 0。现有原机内核未提供可直接用于交接的 kexec 路径。

复现时从仓库外 `p0-shim-gop-2026-11-28.pJt0sxn9` 复制 `framebuffer` 和 `missing-target` 的构建源码，按上述长度更改后分别执行同目录 `build-board-fv.sh <device-checkout> <pinned-mu>`，随后用 `run-shim-gop.sh` 执行三组。实验目录 `p0-compact-dxe-2026-11-29.lXIceiEC` 保留 `*-arena.diff`、`trace-phit.diff`、`result.log`、`debug-table-{16m,4m}.log` 和快照对照。未接触手机。

### 固件卷迁移与 SEC → DXE（2026-11-29）

设备基线 `c699d8be69e1de07c1a0f33a31df87ed013c08d6`。沿用上一节已验收的 16 MiB 堆夹具以及固定 `uefi-sheng@874f830a22661d57e134ecc6ba97450194dcb925`、Mu Basecore `cfb93724a06ff86ff5ba971413368a7809ee42a5`。在隔离 QEMU 夹具内，把 3 MiB FD 的构建 `FD_BASE`、`shennong.toml`、`MemoryMapLib.c` 的 `UEFI_FD` 行和 BootShim 一起改到模拟地址 `0xa7c00000`。

- 首次构建退出 0。QEMU 完整回读新 FD 和 FDT，随后 SEC 在 EL2 发生 Data Abort。`ELR=0xa7c0167c`，`FAR=0xa7100000`。对应 `Sec.efi` RVA `0x167c` 的加载指令和夹具 `PlatformPei.c:135–142`、`XblProtocols.c:112–125` 中的 XBL 扫描。报告把 SEC 的 `PcdBuildXblHobs` 列为 `0`，实际编译 `PlatformPeiLib` 使用的生成头文件仍为 `1`。
- 在同一布局的构建命令加入 `--pcd gQcomPkgTokenSpaceGuid.PcdBuildXblHobs=FALSE`。重建退出 0，库的生成头文件值变为 `0`。从生成的 `Sec.efi` 反汇编重新定位 `BLR X22`（RVA `0x2698`），再由 QEMU 回读指令、HOB 和 DXE 入口字节，确认 `SEC → DXE` 交接。
- QEMU EL2 有屏、EL1 有屏、EL2 无屏三组均退出 0，安装 13/13 个 DXE 架构协议并进入诊断 BDS。有屏两组屏幕输出与原 16 MiB 堆基线逐字节一致，共 887 个非黑像素。无屏对照返回预期的 `EFI_NOT_FOUND`。三组开始和结束的旧 FD 区 `[0xa7100000,0xa7400000)` 保护图样全部 3,145,728 字节一致。

复现用既有 16 MiB 夹具的 `build-board-fv.sh` 和 `trace-shim-gop.py`。模拟机器为 `virt-10.2,gic-version=3`，分别设 `virtualization=on/off`，无屏组移除 `ramfb`。仓库外实验目录 `p0-dxe-rebase-2026-11-29.sBBZPfCP` 保留构建命令、首错、QEMU 输入摘要与运行记录。此阶段验收范围为主机构建与 QEMU 诊断 BDS。实机 FD 地址、SEC 栈和 DXE 堆所有权及对应负载的 ABL 交接仍待测。实机小镜像测量已完成，较大负载的交接条件见上节。

### 原厂 UEFI 的外部 EFI 探针（2026-11-29，H1 前）

设备基线 `33ac56cf844f91320c1e325dc556240a60a476f6`。同版签名 OTA `OS3.0.310.0.WNBCNXM` 的 `uefi.img/0x1000@0x50f60/guided-sections/fv@0x351580` 提取 QcomBds，SHA-256 `210891848619d5f5e96bb2aac3da8a1a95eee66b5ff9eea8d7caa73957601db9`。下列地址为 PE 内 RVA。

- **L0 原厂入口。** `0x1f7c–0x1ff0` 读取 `AttemptUSBFirst`。变量非零或初始化结果为 1 时先尝试 USB。`0xe37c` 经 `0x3e48` 从控制台读取 `EFI_SIMPLE_TEXT_INPUT_EX_PROTOCOL`，将扫描码 `0x0002` 映射为初始化结果 1。固定 Mu `cfb93724:MdePkg/Include/Protocol/SimpleTextIn.h:52` 对应 `SCAN_DOWN`。小米实体按键映射和 USB 键盘可用时点待测。`0x2128` 在前面的启动尝试均返回后另有一次 USB 调用。
- **L0 介质与交接。** `0x2168 → 0x1c98 → 0x19c8` 按 Block I/O 的 `RemovableMedia` 字段筛选此分支，随后检查设备路径。`0x1620` 检查 USB、USB Class、USB WWID 节点（固定 Mu `DevicePath.h:417,433,466`）。加载链经 `0x189c → 0x24c4 → 0xdf00`。存在尝试 `\EFI\BOOT\BOOTAA64.EFI` 的分支，复核 ARM64 与 EFI Application 类型后调用 `LoadImage`，随后可到 `StartImage`。`0x24c4` 写入并清除属性为 `0x6` 的 `BootCurrent`，该属性不请求非易失存储。`0x93ec` 和 `0x9430` 通过 Shim Library HOB 查询 `SerialPort Lib`，分别调用表偏移 `0x20` 和 `0x30`。同机型参照 `874f830:Silicon/Qualcomm/QcomPkg/Library/PlatformPeiLib/ShimLoader.c:28–37,49–54` 对应 Drain 和 Control。原厂实际提供者的副作用仍为 `UNKNOWN`。真机介质枚举、外部 PE 验签与可见控制台均待验证。
- **通用 QEMU。** AAVMF 与 xHCI 上的只读 USB FAT32 镜像在默认路径输出 `ShennongProbe/1: console only`。同盘两文件对照把该探针留在 `PROBE.EFI`，把另一个探针放在 `BOOTAA64.EFI`，则仅输出 `ShennongProbe/1: current UEFI core only`。`mtype` 回读确认两镜像的文件摘要。单放 `PROBE.EFI` 的对照只有固件横幅，无法判定固件到达了哪个分支。复现参数、日志和四项已复验摘要保存在仓库外 `p0-usb-efi-2026-11-29.Npos15Y4/`。
- **当前真机。** `python scripts/probe-device.py adb --tool adb.exe` 退出 0，确认目标机在线、原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 B。`fastboot.exe devices` 退出 0，枚举 0 台。镜像 `HOST-ONLY-shennong-legacy-v0.img` 重算 SHA-256 匹配。旧镜像的 3 MiB FD 与 Recovery 记录完整交叠。ADB/Fastboot 只读检查后设备留在 Android。H1/L5 待测。

USB 探针只验证原厂 UEFI 能否执行外部 EFI。确认无需修改非易失变量的触发方式、外部镜像策略和退出路径后，才可安排该实机验证。H1 已通过另一路 Fastboot 入口，USB 探针保留为原厂外部 EFI 路径的研究记录。

## 下一项

1. 按目标聚合严格未解析引用，定位匹配遗漏、地址推导缺口及可能的 ABI 差异。独立核验源构建入口和早期运行。
2. 用已核验的 iPhone 镜像和对应 UUID 分别检查挂载、文件系统返回值和根卷认证。
3. 先验证与较大负载等规模的隔离测量镜像，并核对板级内存访问。取得本次专项授权后，再测该负载的 ABL 放置。

## 2026-11-29

- 真机 Recovery 基线 `5f892ae`。授权后执行 `adb reboot recovery` 和 `adb reboot`，两次均返回 0。Recovery 核对机型和槽位后以 UID 0 采集，`/sys/firmware/fdt` 的头部报告长度 1,198,353 字节，物理地址仍为 UNKNOWN。`ramoops_region/reg` 与 `/proc/iomem` 一致，覆盖 `[0xa7000000,0xa7400000)`。候选 FD `[0xa7100000,0xa7400000)` 的 3 MiB 全部重叠。候选 DXE 堆另外与本次 Recovery 的 `reserved` 范围相交 130 MiB。白名单日志无装载地址。数据只适用于本次 Recovery，ABL 交接时的地址和内存所有权待测。复核同一台手机返回原厂 Android 16 `OS3.0.310.0.WNBCNXM`、槽 B，`sys.boot_completed=1`。H1/L5 待测。
- QEMU CI `46173029701` 两组使用同一封印内核 `685ddf44…`，均在 BSD 前通过 `_panic` 停止。是否设 `_machine_startup` 断点不影响结果。`atos` 将调用点定位到 `timer_call_enqueue_deadline_unlocked.cold.1` 的 `timer_call.c:524`。下一项是测量 timer 队列切换时的耗时与阈值。
- 标准 Git HTTPS 已完成真实推送，`git ls-remote` 核验远端 `5f892ae434dff00f3faf92801dcdf14f7ea6f16a`。

- BSD 断点对照代码已核验同步至 `950b3f115cabd6d08d537cb593f9e1a5c7a67990`。Ubuntu/macOS 主机 CI `46173029763` 通过。iPhone ARM64e 对照运行 `46173029701` 进行中。
- Git HTTPS 超时发生在 TCP 连接阶段。旧 Git 代理规则将 GitHub 请求发送到一个无法连通的非 loopback 代理，覆盖本机当前的 loopback 代理。仅在本仓库为 `origin` 配置已实测的代理。标准 `git ls-remote` 返回正确 SHA，`git push --dry-run` 返回 0。

- 功能分支已核验同步至 `014d236a0d927faa840d564c60aedc3d81b3e555`。WSL 的 Git HTTPS 推送在 18 秒内无响应，超时退出 124。改用 GitHub Git API 快进更新，按远端引用复核 SHA。同阶段已确认 Ubuntu/macOS 主机 CI `46172507243` 通过。
- BSD 探针新增同一内核的断点对照。历史 `21H461` 控制组两次均退出 1。输入摘要、panic 调用者 `0xfffffff0079e108c` 和九个保存的返回地址均相同。iPhone 控制组用同一封印内核和相同 ESP 配置，只去掉中途的 `_machine_startup` 断点。两组均保留 BSD 和 panic 断点。下一步读取 iPhone 两组实测及调用栈。

- 功能分支已核验同步至 `13b7a162b0bf97a53d8b70637de1e3400b9431a6`。本地 27 项单测及 13 个 Porting Record 领域通过。macOS 严格发射运行 `46172507237` 将检查六项绑定能否减少未解析引用。
- BSD 追踪运行 `46171481775` 到达 `_panic`（`0xfffffff007ba7020`）后退出 1。输入 SHA-256 为 `79c6c4bf0ae9a992854393dca5f5fc749852d1709178aa403ccd514daf399f13`，`ESR_EL1=0`、`FAR_EL1=0`。panic 格式串匹配固定公开 XNU `ac9718fb:osfmk/kern/timeout.c:308` 的 `kern_timeout_try_panic`。现有日志缺调用栈及耗时参数，具体触发点待核验。

- `8701add` 基线上的本地核验覆盖六个 `24A446` 原厂元类指针槽，对应旧严格报告的 18 处引用。每项通过构造调用、类名和 chained fixup 检查。严格重跑前还须确认原生符号、指向和 PAC 元数据一致。缺少类名参数、缺少槽所在段、原生符号歧义、错误目标和 PAC 元数据不同的对照均按预期拒绝绑定。严格发射以 macOS 实测为准。

- macOS 运行 46169819402（26316dc）的两个 ARM64e 输入都通过入口审计。两份 Mach-O 编码的初始 TCR 均为 0x80022a51a251a，两个 granule 均为 4096 字节。严格发射仍返回 1，147 处关联到 108 个原厂目标。97 个函数入口占 122 处，11 个非执行区目标占 25 处，待证的 ADRP 页引用为零。原厂链式 fixup 索引在相同组件下覆盖所有 108 个地址。后续按导入目标核查 ABI。
- 提交 b55c5e2 将独立源内核的 QEMU _machine_startup 探测集成到 macOS 运行 46170316960。历史 21H461 对照退出 0，记录 TCR_EL1=0x22a51a251a。iPhone 同版 POST 封印产物 dd14ebf7… 到达 _machine_startup，读取 TCR_EL1=0x80022a51a251a，运行退出 0。Ubuntu 与 macOS 主机 CI 46170316775 通过。本地通过 26 项单测和 13 个 Porting Record 领域。

- CI `46165753086`（`2f37fe1`）完成。原生 arm64e 构建成功，LTO RELEASE 比对内核在去掉 67 个不可用的强制导出后成功。匹配器为 3052 个原厂 Kext 目标中的 2620 个给出名称。随后 `fileset_layout.py:20` 拒绝缺少 `LC_SEGMENT_SPLIT_INFO` 的原生输入，退出 1。未生成 fileset，也未得到严格发射的未解析站点统计。原脚本使用默认独立链接模式。固定 `arm64e-threaded-starts.patch` 明确以 `XNU_KERNEL_CHAINED_FIXUPS=1` 选择 `-add_split_seg_info -kernel`。将 fileset 构建显式入参化，并在下载和比对前使用固定解析器预检 split-segment v2 与 chained fixups。
- macOS 运行 46167860653（5f113eb）通过 425785 个 split-segment v2 项和 103261 个 chained fixup 项的输入预检。LTO RELEASE 参考内核运行退出 0。匹配器识别 3052 个目标中的 2672 个。严格发射器在 22 个依赖组件的闭包内报告 147 处未解析引用，涉及 14 个组件，退出 1，未生成候选。AMFI 40 处、AppleARMPlatform 26 处、APFS 25 处。入口审计的首错经日志确认为找不到 `_sysreg_restore`。诊断现按原始目标地址聚合，标明所在 Mach-O 节、函数入口、已记录配对和匹配冲突样本。保持严格拒绝。
- 固定 QEMU 的旧预检硬编码 ARM64 和 iOS 17。新预检从 Mach-O 核对 ARM64e、iOS 部署版本、可执行入口和初始 TCR 两个 4 KiB granule。仓库外用合成 ARM64e Mach-O 复现旧预检退出 1，新预检退出 0。相同夹具经 AAVMF、UniXNU、DarwinBoot 到达 EL1 并分别输出 `PAC PASS` 和 `PAC ABSENT`。对照只改变 QEMU Cortex-A710 的 `pauth` 设置。证据见 `qemu-iphone-entry-dir.txt` 指向的 `audit.json`、`boot.log` 和 UART 日志。本用例测量的是合成内核入口与模拟 PAC，iPhone XNU 和真机 PAC 尚未测量。
- `5f113eb` 的 macOS 运行 `46167860653` 完成 fileset 模式的原生 arm64e 编译。其审计步骤失败。固定 XNU `osfmk/arm64/start.s:657–667` 通过 `MOV64/MSR` 设置 TCR，审计现从 `_start_first_cpu` 之后的可执行区读取指令，夹具覆盖指令不完整和 granule 错误。单独的早期 QEMU 运行入口从 Mach-O 符号表选断点，历史 `21H461` XNU 对照在 `_machine_startup` 退出 0，实测 `TCR_EL1=0x22a51a251a`。证据在 `early-xnu-entry-dir.txt` 指向的 `legacy-control-symbols`。iPhone XNU 的同一断点待实测。
- 已确认公开功能分支同步至 `38c6bb99abfac76c33ecc7129f73830cb0d2fb00`。提交 `ae81a69` 的 CI 漏填 `configuration` 证据。补齐后 macOS 和 Ubuntu 主机验证均通过，运行号 `46162711641`。本地同基线通过 20 项单测、13 个 Porting Record 领域。
- 已解析 6 个公开源码依赖和 3 个源码归档步骤。新增 macOS 源码构建入口，检查 ARM64e Mach-O 头与 SHA-256。此阶段状态以实际编译结果为准。
- `24A446` 在两次 TLS 中断后续传完成，整包 SHA-256 复算成功。SystemOS 检查 `46162290445` 在解密前退出 1。对完整包流式复算证实两项加密 AEA 的 SHA-384 均与清单字段不同。已固定来自校验整包的两个成员 SHA-256，复验会对比解密后的摘要及 APFS 卷信息。
- 源码构建 `46163365518` 已进入运行阶段。相同提交的 Ubuntu 和 macOS 主机验证已通过。
- 两版 `__PRELINK_INFO` 均可解析。针对 APFS、AMFI、AppleImage4、CoreTrust 的依赖闭包各为 22 项，内核符号表均为 0。后续使用分别匹配的代码映射。
- 源码运行 `46163365518` 最终链接失败。固定 `build-xnu-4k-baseline.sh:192–198` 在 `prelinked` 模式仅为 `prng_random.o` 去掉 provider 宏，`OSKext.cpp` 仍引用两个函数。源码构建脚本调整隔离生成的 `.config` 到 `source` 模式，后续核对 CoreCrypto POST 封印报告。

- `24A446` SystemOS runner `46163739221` 成功。解密镜像为 6023020544 字节，SHA-256 `00a9955249a452ac1dd4b7f47f8a00f828f711b2dee4e8bc74e5183b29082f9b`，SHA-384 与原厂清单一致。只读 APFS 识别卷 UUID `ECFE851C-29F1-40D4-86BD-13597F9A1EE8`，角色列表为空。
- 相同工具入口增加主 OS 选择。加密成员为 8858370048 字节，临时空间预检下限 17.5 GiB。解密后 SHA-384 不符时保留 JSON 并使任务失败。
- 修正 CoreCrypto 的提交 `3c979a4878b6c29cd9a4c2177c79fa6c0048f1d0` 在 Ubuntu/macOS 的两项主机 CI 均通过（`46163995427`）。源码构建 `46163995523` 通过 L3 的 XNU 构建子项。产物为 25717080 字节的 ARM64e Mach-O，SHA-256 为 `cfde525080655604dd3a9e38f10fd10e7bf4e539c1b0a9a98dbaf489c3ff7efe`。CoreCrypto POST 封印文件复算为 `b4f490fe985a52d65436dee44ee6a35a0c5831edc70594e51dbe804cbb029351`，与报告一致。

- 固定 XnuPrelink 的 `ChainReader` 对两版原厂 fileset 各识别 22 项依赖。闭包内 Kext 链式 fixup 分别为 33998 和 34011 个，各有 21466 个指向原厂内核。`24A446` 的 APFS 有 2556 个这类站点，涵盖 858 个不同目标。链表页为 16 KiB，这个字段用于 fileset 编码。实际 Stage-1 页大小需另行核验。
- 严格 prelink 使用同次构建的 LTO RELEASE 比对内核、固定 `24A446` 原厂 KernelCache 和四个根模块。APFS、AMFI、AppleImage4、CoreTrust 均参与检查。夹具验证 `24B156` 错版输入在构建前被拒绝，未解析引用将使步骤退出失败。运行结果待收取。
- Android 只读查询中，8 核的 `midr_el1` sysfs 节点可读，两个 `id_aa64isar*_el1` 节点均无法通过该路径取得。该路径未提供逐核 PAC 字段或 EL1/EL2 的实测值。

- 主 OS runner `46164426864` 通过。解密镜像为 10236198912 字节，SHA-384 与清单一致，SHA-256 为 `79179f6ebb37ff664415af13b2c3b9e900fe2f02460f8a7d14c72957c3eca095`，APFS UUID 为 `C3A4D926-411E-4365-9855-1B66A5CE0263`，角色为 `System`。两卷的 UUID 和 SHA-256 已写入 iPhone Profile。隔离配置解析及主机 ADT 夹具通过，`/chosen/root-matching` 选择主 OS 的 UUID。
- 首选版原厂 `.root_hash` 两项均为 229 字节 IM4P，类型为 `isys` 和 `cssy`。Erase、Update 清单的 SHA-384 均通过，两项均标记 `Personalize=true`，包内两项未含 IM4M。根卷启动认证结果仍为 `UNKNOWN`。

- 严格 prelink 首次 CI `46164939654` 通过 arm64e 构建，后续在读取 KernelCache 时退出 1。上游 CLI 将诊断文本和输出路径都写到标准输出，封装脚本拼成了无效路径。已按真实日志回放修复，随后校验路径和精确供体 SHA-256。

## Android 17 升级后基线（2026-12-01）

设备仓库基线 `d2358f4b97afd11726b59f19e4dff0a718a45001`。2026-12-01 20:19（北京时间）ADB 确认 `shennong / 23116PN5BC`、Android 17（SDK 37）、`OS4.0.2.0.XNBCNXM`、启动镜像内部版本 `17OS4.0.261124.170344994.QCPECN.S`、安全补丁 `2026-11-01`、槽 `_a`、`sys.boot_completed=1`。Android 属性报告 `flash.locked=1`、`vbmeta.device_state=locked` 和 `verifiedbootstate=green`。 USB 重连后，Windows ADB 重新枚举到一台已授权设备，重读了设备身份、同版系统、A 槽和启动完成状态。

- **Bootloader 实测。** `adb reboot bootloader` 退出 0。针对单台设备的 `fastboot getvar` 查询均退出 0，得到 `product=shennong`、`is-userspace=no`、`unlocked=yes`、`secure=yes`、`current-slot=a`、`slot-count=2`、`slot-unbootable:a=no`、`slot-successful:a=yes`、`slot-retry-count:a=6`、`max-download-size=805306368`。Bootloader lock 状态以此实测为准，Android 属性差异原因待确认。`fastboot reboot` 退出 0，ADB 再次读取同版 Android、A 槽、`sys.boot_completed=1`。本轮到此仅重启和取证，未加载候选。
- **同版 OTA。** 包内 `META-INF/com/android/metadata` 的 `post-build-incremental` 与手机启动镜像属性一致，`pre-device=shennong`。使用设备系统公共 `/system/etc/security/otacerts.zip` 验证 `payload.bin` 元数据签名，OpenSSL 退出 0。重建的 `abl`、`xbl`、`xbl_config`、`uefi`、`vendor_boot`、`dtbo` 六幅镜像的操作数据和完整 SHA-256 均匹配签名 manifest。仅下载所需的分段。当前运行槽上的固件字节未直接读回。[小米 OTA 包](https://bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com/OS4.0.2.0.XNBCNXM/shennong-ota_full-OS4.0.2.0.XNBCNXM-user-17.0-5f60e1d828.zip)
- **ABL 变化。** OTA `abl.img` 的 SHA-256 为 `300b29333417fab7acccd696ba80dc283a0f12c2eaa8c9cde309cf3ed7624581`。从 ABL 的嵌套 FV 提取 `LinuxLoader`，SHA-256 从 `025894c9f45fd100319da9c48df34be38f833272e8fc98d810c38cdeecd21ede` 变为 `0a5b1a26f6ee6ea84fa2ccbc12588e986c1742da199876968de38b66c1e15734`，PE `.text` 有变化。
- **静态 FDT。** Android 报 `ro.boot.dtb_idx=0`、`ro.boot.dtbo_idx=0`。取 `vendor_boot` 的首个 DTB 和 `dtbo` 表项 0，`fdtoverlay` 退出 0，合并树 SHA-256 为 `6088a2918537d7d20f5d9f22b47c187b5f0800d4c98d2688977d74f1d2dc45f1`。`/memory/reg` 仍为 `0 0 0 0`，`/reserved-memory/splash_region/reg` 仍为 `0 fc400000 0 2b00000`。相对旧静态树，可解析保留区从 41 个减至 38 个，仍有 17 项无法从静态树解析。按更新前页数组候选的区间 `[0xa8080000, 0xafed0000)` 核对 38 个新区间，交叠为 0。最小镜像的实际装载区见下文。较大镜像的运行时放置和未解析项归属仍为 UNKNOWN。
- **最小交接复核候选（L4）。** 以批准的旧 v0 镜像为头部参考运行 `python3 scripts/build-h1-sec.py --measure --dtb "$OS4_MERGED_DTB" --reference-v0 "$REVIEWED_V0" --out "$OUT"`，退出 0。12,352 字节 ARM64 Image 和 SEC 固件卷均与历史实机测量镜像逐字节一致。合并树替换为同版 OTA 参考。重建镜像为 1,245,184 字节，SHA-256 `a62e6c218efda0f8b8987e6214c7fcb55f0bfcd66579313a76ddad6562afcc24`。常规 SEC 模式拒绝新版树，较大固件和页数组候选维持旧版本门槛。运行代码只读交接 FDT，经原有帧缓冲守卫后显示 E/I/D/N 并停住。
- **实机命令结果（2026-12-01 21:05:46，北京时间）。** 基线 `22839f2a1e167ae95929688001cd72ebb540f92b`。核对上列镜像 SHA-256 后，`adb reboot bootloader` 退出 0。Bootloader Fastboot 确认产品 `shennong`、`is-userspace=no`、`unlocked=yes`、活动槽 A 可启动且已标记成功。`fastboot boot shennong-h1-measure.img` 下载和启动均返回 OKAY（0.032 秒、0.081 秒，合计 0.134 秒），退出 0。现场照片显示 `E 1`、`I 00000000A8080000`、`D 00000000B7DFE000`、`N 0012F642`。EL1 与两处基址和升级前相同，FDT 减少 802 字节。最小 Image 占 `[0xa8080000, 0xa8083040)`，实测 FDT 占 `[0xb7dfe000, 0xb7f2d642)`。21:09:36 只读 ADB 复核 `shennong / 23116PN5BC`、原厂 `OS4.0.2.0.XNBCNXM`、槽 `_a`、`sys.boot_completed=1`。照片与原始记录留存于仓库外。
- **主机回归。** 固定 UniXNU 上运行 `scripts/check-host.sh` 退出 0，覆盖 14 个 Porting Record 领域、配置及依赖固定、27 项单元测试。
- **页数组候选主机对照（L4）。** 基线 `22839f2a1e167ae95929688001cd72ebb540f92b`。以 `fdtget -t x` 比较固件构建用的 CPU、GIC、定时器和 splash 16 项属性，全部一致。仓库外 `repack-pmap-os4-host-only.py` 使用本仓库的 v0 封装函数替换此前页数组候选的附加 DTB。Android v0 与 gzip 回读通过，整个压缩 Image 与此前页数组候选逐字节相同。暂存主机样件为 5,619,712 字节，SHA-256 `33fd8abdd316acb73436e34239752a582680c218db12a8228875302dd5f186a1`。38 个静态显式保留区无重叠，17 项未解析。按本次最小镜像的基址投影，页数组候选的 Image 与实测 FDT 无重叠。FDT 基址 8 字节对齐且整个 2 MiB 守卫窗口落在 `[0xb0000000, 0xb8000000)` 内，见 `package/ShennongProbe/FirmwareEntry.S` 和 `scripts/build-shennong-uefi-h1.py`。同版 OTA 的 `xbl_config.img` 在文件偏移 `0x1367c` 的 DTB 中，以 `memory@A8000000/reg` 标出 `Kernel` 窗口 `[0xa8000000, 0xb8000000)`。使用 `dtc -I dtb -O dts` 解析，Image 投影完整落在窗口内。后续页数组真机结果见下节。
原始 OTA 切片、镜像及日志保存在仓库外 `firmware-inputs/os4-post-ota-2026-12-01/`。

### H3 pmap_startup 页描述符数组实机验收（2026-12-01）

- 基线 `d2358f4b97afd11726b59f19e4dff0a718a45001` 加候选源码，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。`--pmap-page-array STOCK_FDT` 保留前一节点的原始初始化和读回，随后进入 `pmap_startup`。按固定源码 `osfmk/vm/vm_resident.c:1375–1379,1414–1457,1554–1564` 及 `osfmk/arm/pmap/pmap.c:2703–2740`，允许原始数组调用用 `might_free=1`，分配前检查物理预算、虚址范围、对齐和空闲叶描述符，并要求至少剩余一个物理页。候选反汇编 `_pmap_startup+0xf4–0x110` 确认描述符大小 48 字节。
- 以 `--h2-native-entry mapped-pmap-page-array` 封装 Android v0，5,619,712 字节，SHA-256 `3c1aecefbc865ac855f1056b1262b0f4619d904f0c730d3991532be4d65f74a5`。回读 Android v0、gzip 和两层固件卷。与页桶候选相比，21 个内层 FFS 仅 Mach-O 与诊断 ADT 不同，BootShim 逐字节相同。Image 为 `[0xa8080000, 0xafed0000)`，参考 FDT 的 41 个显式保留区无交叠，17 项归属待核验。前一 `--vm-bucket-init` 模式重建的 Mach-O 与真机版本逐字节相同。固定 UniXNU 的 14 个 Porting Record 领域和 27 项主机测试通过。
- **Android 17 真机候选。** 基线 `0a6c28ce71bbe08fe79f58bd2e03d7c87320492f` 加本次代码。以 `--h2-native-entry mapped-pmap-page-array --dtb OS4_MERGED_FDT` 构建。Android v0 为 5,619,712 字节，SHA-256 `33fd8abdd316acb73436e34239752a582680c218db12a8228875302dd5f186a1`。源码构建从仓库外的原始装载器、Mach-O 与诊断 ADT 重新封装，产物与实测镜像逐字节一致。新版 FDT 哈希只在此 H3 模式放行。相对旧版页数组候选，压缩 Image 字节一致。
- **设备结果。** 2026-12-01 21:15:51（北京时间），在原厂 Android 17 `OS4.0.2.0.XNBCNXM` / A 槽执行已授权的 `adb reboot bootloader`、`fastboot boot`。下载 0.141 秒、启动 0.080 秒均为 OKAY，总计 0.263 秒，退出 0。操作者看到蓝带下方浅紫带（`0xffbaa0ff`），对应数组边界、分配游标与逐页 EL1 可写映射读回通过。候选停在首次 `pmap_next_page` 前。21:17:20 只读 ADB 核对 `shennong / 23116PN5BC`、原厂版本、A 槽、`sys.boot_completed=1`。
- **下一项。** 检查 Low Globals 写入与首个 `pmap_next_page` 返回值，再验证首个空闲页入队。整机内存归属仍待验收。

### H3 首个物理页与 Low Globals 实机验收（2026-12-01）

- 基线 `77ba0aad0dc92eeb225d04d4c8e0a01df57b3d08` 加候选源码。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/arm/pmap/pmap.c:2723–2739` 递增空闲物理地址并递减页数，`osfmk/vm/vm_resident.c:1554–1588` 与 `osfmk/arm64/lowmem_vectors.c:142–147` 发布首个物理页号和数组元数据。扩展候选已完成页数组边界检查后继续走原始控制流，读回原始物理页号、分配游标、剩余页数与 Low Globals。按固定 Mach-O 反汇编验证两处原始调用与 Low Globals 字段偏移。
- `--pmap-first-page OS4_MERGED_FDT` 和 `--h2-native-entry mapped-pmap-first-page` 构建成功。Android v0 产物为 5,627,904 字节，SHA-256 `f48590e1c4b3c19228c539393824dc8ee20059fbe35f14662a4d9882059b3e86`。Android v0、gzip、FDT 和两层固件卷回读通过。和 Android 17 实机页数组版本相比，BootShim、Image 占用以及其余 19 个内层固件条目一致，变化限于 Mach-O 和诊断 ADT。既有页数组模式重建的 Mach-O 与实测版本相同。27 项主机测试及 14 个 Porting Record 领域通过。
- **实机传输（2026-12-01 22:49:48，北京时间）。** 经授权执行 `adb reboot bootloader`，退出 0。Bootloader Fastboot 核对设备、已解锁及 A 槽可启动、已标记成功、重试计数 6。`fastboot boot` 下载 0.143 秒、启动 0.080 秒均返回 OKAY，总耗时 0.268 秒，退出 0。
- **屏幕与恢复。** 操作者确认蓝带下方出现桃色（`0xffffb080`），对应原始 `pmap_next_page` 页号、物理游标、剩余页数与 Low Globals 的数组边界、首个页号和页大小字段读回通过。停点位于首个 `vm_page_init` 之前。22:59:23 只读 ADB 核验 `shennong / 23116PN5BC`、原厂 `OS4.0.2.0.XNBCNXM`、A 槽和 `sys.boot_completed=1`。
- **首个空闲页入队接力点（源码与 Mach-O 检查）。** 固定 XNU 的 `osfmk/vm/vm_resident.c:1584–1600,3038,3890–3925` 说明 `vm_himemory_mode` 为真时在循环内释放，反向释放路径则在循环后执行。反汇编确认此候选把 `vm_page_init` 内联，在 `_pmap_startup` 中读取原始 `vm_himemory_mode` 后调用 `_vm_page_release_startup`。在该调用前确认高内存模式及队列初始状态，在原始调用返回且第二次 `pmap_next_page` 前读回首个描述符、计数增量和队列双向链接。

- **GitHub 交付。** `91fb4f9090bdef1e15ddebc19f85028857ebcf27` 经 [PR #34](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/34) 合入。核验 GitHub `main` 为 `509c15fae1028c5772ceb12429e9f04ebaa4fac1`，提交已纳入且树一致。Porting Record 与 Ubuntu/macOS 检查均有成功结果。

### H3 首个空闲页入队实机验收（2026-12-01）

- 以 `509c15fae1028c5772ceb12429e9f04ebaa4fac1` 为基线。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/vm/vm_resident.c:1584–1600,2630–2641,3890–3925` 与固定 Mach-O 反汇编给出原始内联描述符初始化和入队调用。候选先检查高内存模式、禁用填页及低页和隔离队列目标，验证主空闲队列为空。随后执行原始初始化和一次 `vm_page_release_startup`，核对描述符状态、计数由 0 增至 1、队列头和描述符双向链接。
- 用 `--pmap-first-free OS4_MERGED_FDT` 和 `--h2-native-entry mapped-pmap-first-free` 构建。首编失败原因是 AArch64 `cmp` 无法编码索引零的打包立即数，换成寄存器比较后通过，失败产物保留于仓库外。原首物理页模式重建的 Mach-O 与实测版本一致。
- Android v0 为 5,619,712 字节，SHA-256 `a6df279273614429dde3490b785c52d8ae413df8c09bfb22b711b54170ca5552`。回读核对 gzip、FDT、双层固件卷和嵌入载荷。BootShim、解压区间 `[0xa8080000, 0xafed0000)` 和 19/21 个内层条目与刚通过的候选一致。新版 FDT 38 个已解析保留区间均不重叠，17 项仍未知。变更的诊断分支仅访问 XNU 内存，禁止填页并在第二次页枚举前停住。
- **实机（2026-12-01 23:25:14，北京时间）。** 在原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽经授权执行 `adb reboot bootloader`，退出 0。Bootloader Fastboot 核验 shennong、已解锁、A 槽可启动且已标记成功、重试计数 6。`fastboot boot` 下载和启动均返回 OKAY，分别耗时 0.141 秒和 0.080 秒，总计 0.264 秒，退出 0。操作者看到蓝带下方亮紫红色（`0xfff13df5`），确认原始描述符、主空闲页计数和队列互链检查通过。停点在第二次 `pmap_next_page` 前。
- **恢复核验。** 23:28:46 只读 ADB 核验 shennong / 23116PN5BC、原厂 Android 17 OS4.0.2.0.XNBCNXM、A 槽及 sys.boot_completed=1。
- **下一项。** 有界执行原始连续页枚举，检查多个页入同一队列后的描述符状态、计数与双向链接。
- **GitHub 交付。** `8e4849b08a8c6fc206dcb7abac1f0d6f24150260` 经 [PR #35](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/35) 合入。远端 `main` 为 `46abdeb7f4db847f2188e648bf04bfb6f05730c2`，确认提交已纳入且树一致。Porting Record、Ubuntu 和 macOS 均有成功检查。

### H3 256 页枚举与队列实机验收（2026-12-01）

- 基线 `46abdeb7f4db847f2188e648bf04bfb6f05730c2`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。依据 `osfmk/vm/vm_resident.c:1554–1600,3890–3925` 的原始枚举与释放、`osfmk/arm/pmap/pmap.c:2723–2739` 的游标递增、`osfmk/vm/vm_page.h:427–443,495–509,612–628` 的页号、颜色、指针打包和队尾插入规则。
- 选择 256 页，使最多 128 个颜色队列各至少有两项，覆盖非空队列插入。候选复用首个空闲页检查，验证剩余预算，再运行原始循环。第 257 次枚举之前核对物理游标、两个页计数、256 个描述符及其双向链接。循环提前退出或越过上限时进入原错误显示路径。主机逻辑核对覆盖 1–128 个颜色队列的所有合法起始颜色。
- `--pmap-batch OS4_MERGED_FDT` 与 `--h2-native-entry mapped-pmap-batch` 构建完成。首次链接失败是条件分支超过指令寻址范围。改用局部条件分支接普通跳转后通过。旧首个空闲页模式重建的 Mach-O 逐字节一致。
- Android v0 5,619,712 字节，SHA-256 `66b7bb6dc831f94171dd5ce4b03f3e7b2a5682321fa3ed4137313f5a109c4380`。gzip、FDT 及两层固件卷回读通过。与刚通过真机的镜像相比，BootShim、装载区间 `[0xa8080000, 0xafed0000)` 和 19/21 个内层条目一致。38 个已解析 FDT 保留区间无交叠，17 项仍未知。受限路径只操作内存。
- **实机（2026-12-01 23:50:49，北京时间）。** 在原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽经授权执行 `adb reboot bootloader`，退出 0。Bootloader Fastboot 核验 shennong、已解锁及 A 槽可启动且已标记成功。`fastboot boot` 下载和启动均返回 OKAY，耗时分别为 0.143 和 0.080 秒，总计 0.264 秒，退出 0。操作者看到蓝带下方亮青色（`0xff36dfff`），确认 256 个连续页的游标、两个计数、描述符和队列双向链接读回通过。停点在第 257 次枚举前。23:51:58 只读 ADB 确认 `shennong / 23116PN5BC`、原厂系统、A 槽及 `sys.boot_completed=1`。
- **下一项。** 在加载器持有的 RAM 内运行完整原始 `pmap_startup`，检查其返回的地址范围、原始最后页指针校验和空闲页计数。

- **GitHub 交付。** GitHub PR #36 合入默认分支，交付提交 4809983dafaedcbd873083f1d311ccdb1fe24bf8，远端 main 为 da374fd680985a708d453bfe1b652b858b5cd81a。Git 已核验祖先关系和树一致。 Porting Record、Ubuntu 和 macOS 均有成功检查。

### H3 pmap_startup 返回候选（2026-12-02）

- 基线 `da374fd680985a708d453bfe1b652b858b5cd81a`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。沿 `osfmk/vm/vm_resident.c:1540–1626` 和 `osfmk/arm/pmap/pmap.c:2723–2739` 的原始路径，确认加载器 RAM 物理页预算不超过已分配且可写的描述符数组后，运行原始循环、指针打包检查及返回。原始压力响应在事件未启用时直接返回，候选进入尾部前检查该标志和唤醒阈值。依据 `osfmk/vm/vm_pageout.c:4620,4651–4653` 与 `bsd/kern/kern_memorystatus.c:5135–5153`。
- 在 `_vm_page_bootstrap` 消费返回范围前，核对页计数、内存状态计数、向上对齐的虚拟起始地址和原始上界。调用者随后自行截断上界。依据 `osfmk/vm/vm_resident.c:1193–1199,1617–1626` 与 `osfmk/arm/pmap/pmap.c:2306–2307`。
- `--pmap-return OS4_MERGED_FDT` 和 `--h2-native-entry mapped-pmap-return` 产出 Android v0，5,619,712 字节，SHA-256 `6562e37ca6df4b9a1ef4f0e84f5c9f9ff773d0d03b2012c95de33cf6e72b0c8e`。gzip、FDT 及两层固件卷回读通过，BootShim、装载区间 `[0xa8080000, 0xafed0000)` 及 19/21 个内层条目与 256 页候选一致。38 个已解析 FDT 保留区间无交叠，17 项仍未知。源 Mach-O 差异在声明区间内，原始枚举、入队、内存状态调用和返回指令均保留。旧 256 页模式的 Mach-O 重建逐字节一致。 主机验证通过 27 项测试和 14 个 Porting Record 领域。
- **当前验收。** 只读 ADB 核验 shennong / 23116PN5BC、原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽和已完成启动。候选限于加载器 RAM 和已验证的诊断显示路径。实机画面已出现蓝带下方的黄绿色标记 `0xff84ff30`。完整板级 DRAM 和 DMA 仍待验证。
- **下一项。** 返回验收通过后，验证调用者的虚拟范围发布与初始 wired 计数，之后再推进 VM 包初始化。依据 `osfmk/vm/vm_resident.c:1193–1223` 和 `osfmk/vm/vm_init.c:107–118`。
- **实机（2026-12-02 00:08:18，北京时间）。** 经授权，`adb reboot bootloader` 退出 0。Fastboot 核验 shennong、已解锁、A 槽可启动且已标记成功。`fastboot boot` 下载用时 0.137 秒，启动用时 0.080 秒，总计 0.263 秒，退出 0。操作者确认蓝带下方黄绿色带。00:09:28 只读 ADB 核验 shennong / 23116PN5BC、Android 17 OS4.0.2.0.XNBCNXM、A 槽及 `sys.boot_completed=1`。取得该结果后由操作者长按电源键恢复原厂系统。
- **GitHub 交付。** **`pmap_startup` 返回已同步。** [PR #37](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/37) 的交付提交为 `43f1ee029aa97dcefd03bb91379e8fbe757d007e`，已核验 GitHub 默认分支 `main` 为 `670ad08b032824e24f4c75a18306d2dc0f957369`，合并树与交付树一致。 Porting Record、Ubuntu 和 macOS 均有成功检查。

### H3 vm_page_bootstrap 返回候选（2026-12-02）

- 基线 `670ad08b032824e24f4c75a18306d2dc0f957369`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。原始 `vm_page_bootstrap` 对齐虚拟地址范围、发布起止地址、初始化 wired 页数并记录 booter 大小。返回后在 `vm_mem_bootstrap` 检查调用栈中实际收到的范围和两处 wired 页计数，在 `zone_bootstrap` 之前停止。依据 `osfmk/vm/vm_resident.c:1193–1223`、`osfmk/vm/vm_init.c:107–131` 及固定 Mach-O 的两处返回点。
- `--vm-page-return OS4_MERGED_FDT` 和 `--h2-native-entry mapped-vm-page-return` 构建 5,636,096 字节的 Android v0 镜像，SHA-256 `428a526f7644ea6a500112e10053577253ec42443dbf4bee0e24d742c242e1ab`。回读匹配外层镜像和双层固件卷，BootShim、解压范围及 19/21 个内层条目与上一个实机候选相同。原 `pmap_startup` 模式的 Mach-O 重建逐字节一致。
- **实机验收条件。** 只读预检通过。镜像在观察到蓝带下方的珊瑚橙色带（`0xffff7f50`）时确认检查点。仅临时启动，镜像在加载器 RAM 和诊断帧缓冲内执行。
- **实机传输（2026-12-02 00:17:54，北京时间）。** 经授权，`adb reboot bootloader` 退出 0。Bootloader Fastboot 确认 shennong、已解锁、A 槽可启动并已标记成功。`fastboot boot` 下载用时 0.141 秒，启动用时 0.080 秒，总计 0.265 秒，退出 0。操作者确认蓝带下方珊瑚橙色带。00:20:14 通过只读 ADB 核验 shennong / 23116PN5BC、原厂 Android 17 OS4.0.2.0.XNBCNXM、A 槽及 `sys.boot_completed=1`。
- **下一项。** 运行原始 `zone_bootstrap`，核验早期每核状态和两个初始化回调，在 `vm_object_bootstrap` 前检查结果。依据 `osfmk/kern/zalloc.c:9907–9984` 和 `osfmk/vm/vm_init.c:119–125`。
- `vm_page_bootstrap` 交付提交 `248ef097a60e3c337e9cc8b77cf1cba61c62570d` 已经 [PR #38](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/38) 合入。核验默认分支 `main` 为 `fa1636e1684a8e588efef818212effa7d7e9305c`，提交树与交付一致。 Ubuntu 和 Porting Record 已通过，macOS 检查在合入时仍在排队。

### H3 zone_bootstrap 返回候选（2026-12-02）

- 基线 `fa1636e1684a8e588efef818212effa7d7e9305c`。依据固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/kern/zalloc.c:9907–9985`、`osfmk/kern/thread_call.c:553–598` 与 `osfmk/vm/vm_init.c:113–125`。沿已验证的 `vm_page_bootstrap` 路径，在单启动核约束下运行原始 `zone_bootstrap`。返回后核对早期 CPU 数以及扩展和修剪记录的函数、标志、参数和提交/完成计数。
- 构建使用 `--zone-bootstrap OS4_MERGED_FDT` 与 `--h2-native-entry mapped-zone-bootstrap`。Android v0 为 5,632,000 字节，SHA-256 `73987b18952bcc97fc3e6b97511d489732758d4342bec78ac75f43065d5c4dd1`。镜像和两层固件卷回读通过，19/21 个内层条目及 BootShim 与上一版一致。装载区间与 38 个已解析 FDT 保留区无交叠，17 项仍未知。首次构建因符号作用域断言失败，按固定 Mach-O 的本地符号修正后通过，上一模式的 Mach-O 重建逐字节一致。
- **实机验收条件。** 手机身份、A 槽和原厂 Android 启动状态已通过只读核对。预期在蓝带下方显示淡黄色（`0xffffe6a3`）。北京时间 2026-12-02 00:28:20 执行经授权的 `fastboot boot`，下载及 Booting 均为 OKAY，退出 0。操作者看到蓝带下方淡黄色带，确认原始函数返回、早期 CPU 数为 1，扩展和修剪两个空闲回调记录通过读回。2026-12-02 00:31:54 只读 ADB 确认原厂 Android 17 OS4.0.2.0.XNBCNXM、A 槽及 `sys.boot_completed=1`。候选在 `vm_object_bootstrap` 前停止。下一项依据固定 XNU `osfmk/vm/vm_object.c:535–577`，验证对象 zone 和四个静态对象。


### H3 vm_object_bootstrap 返回候选（2026-12-02）

- 设备基线 `76dc6d4af943bde3680eb2ae2e833028cda0a734`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。保留 `zone_bootstrap` 检查和 `vm_object_bootstrap` 原始调用。按 `osfmk/vm/vm_init.c:119–131`、`osfmk/vm/vm_object.c:493–513,535–577`、`osfmk/kern/zalloc.c:9434–9511,9801–9807` 和固定 Mach-O 读回结果检查已注册的对象 zone、两个全局队列及四个静态对象。检查项含 zone 自指针、名称、256 字节元素、对象指针、大小、copy strategy 和对象内 uplq。停点位于 `vm_retire_boot_pages` 前。
- 构建选项为 `--vm-object-bootstrap OS4_MERGED_FDT` 和 `--h2-native-entry mapped-vm-object-bootstrap`。Android v0 为 5,632,000 字节，SHA-256 `7af47a5861ea43490c5cce964bee2a5b48bb018239e66c730ec04fe67ecfa9dd`。回读确认两个嵌套固件卷、原始函数调用和返回检查点。相对已实测版本，BootShim、ARM64 Image 装载范围和 19/21 内层文件一致，变化限于诊断 Mach-O 与 ADT。与已解析的 38 个 FDT 保留区无交叠，17 项未解析。上一模式重建的 Mach-O 逐字节一致。27 项主机测试和 14 个 Porting Record 领域通过。
- 首次构建在对象 zone 名称断言处被拒绝，原因是名称位于 `__TEXT`，映射函数只处理 `__TEXT_EXEC`。按 Mach-O 段表修正读回后构建通过。
- **实机验收条件。** 蓝带下方粉紫色 `0xffe994d7` 确认对象 zone 和静态对象读回通过。通过核验的设备执行经授权的 `adb reboot bootloader` 和 `fastboot boot`，北京时间 2026-12-02 00:40:46 下载及 Booting 均为 OKAY，退出 0。操作者看到蓝带下方粉紫色带，确认原始函数返回及读回均通过。2026-12-02 00:42:43 只读 ADB 确认原厂 Android 17 OS4.0.2.0.XNBCNXM、A 槽及 `sys.boot_completed=1`。
- 后续边界为 `vm_map_init`。固定源码 `osfmk/vm/vm_resident.c:10214–10216` 与 Mach-O 读回确认 `vm_retire_boot_pages` 仅返回。进入 `vm_map_init` 前须检查 PMAP_STEAL 阶段分给 map、entry、holes 的三个区间仍被加载器持有且互不重叠。依据 `osfmk/vm/vm_map.c:1173–1210,1274–1320`。


### H3 vm_map_init 返回候选（2026-12-02）

- 设备基线 `0cd29e0f3121c5e263fe3377e37a9a1c4207f9d3`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。按 `osfmk/vm/vm_init.c:122–131`、`osfmk/vm/vm_map.c:1163–1210,1274–1320`、`osfmk/kern/zalloc.c:4076–4095,10508–10544` 和固定 Mach-O 检查。原始对象初始化通过后，检查 PMAP_STEAL 划出的 map、entry、holes 三段均非空且 4 KiB 对齐，连续落在固定内核启动缓冲区。随后执行仅含 RET 的 `vm_retire_boot_pages` 和原始 `vm_map_init`。返回后核对三个 zone 的自指针及可用元素计数，在 `kmem_init` 前停止。
- 构建选项为 `--vm-map-init OS4_MERGED_FDT` 和 `--h2-native-entry mapped-vm-map-init`。Android v0 为 5,636,096 字节，SHA-256 `29c866da1e4f0c0e491057892206714e38aafef3802732bce68ec15e09a6daad`。主机回读确认 ARM64 Image 装载范围、BootShim 和 19/21 内层文件与已实测版本一致，变化限于诊断 Mach-O 与 ADT。固定缓冲区完整位于 Mach-O 可写段。与已解析的 38 个 FDT 保留区无交叠，17 项未解析。上一模式重建的 Mach-O 逐字节一致。27 项主机测试和 14 个 Porting Record 领域通过。
- 实机验收以蓝带下方的绿松石色带 `0xff38dcae` 为准。通过核验的设备执行经授权的 `adb reboot bootloader` 和 `fastboot boot`，北京时间 2026-12-02 00:51:00 下载及 Booting 均为 OKAY，退出 0。操作者看到蓝带下方绿松石色带，确认原始函数返回、三个 zone 的自指针和非零可用元素计数。2026-12-02 00:53:00 只读 ADB 确认原厂 Android 17 OS4.0.2.0.XNBCNXM、A 槽及 `sys.boot_completed=1`。


### H3 kmem_init 返回候选（2026-12-02）

- 设备基线 `464c5737bc6c8a11c009a8445446ab5a410bac50`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。按 `osfmk/vm/vm_init.c:125–135`、`osfmk/vm/vm_kern.c:3900–3983`、`osfmk/vm/vm_map.c:1504–1542` 和固定 Mach-O 检查。原始 `kmem_init` 消费在调用者栈中传入的范围，创建并发布 `kernel_map`，遍历原始 pmap 虚址保留，并计算用户 wired 限制。返回后读回 `kernel_map` 指针，检查它位于已读取的首段 VM map 分配区，随后在 `STARTUP_SUB_KMEM` 前停止。
- 构建选项为 `--kmem-init OS4_MERGED_FDT` 和 `--h2-native-entry mapped-kmem-init`。Android v0 为 5,627,904 字节，SHA-256 `b8630aef641b67592c268f8b389a10bb73689bb51b7fc74e424eeefa0a2e0ca7`。BootShim、ARM64 Image 装载范围及 19/21 内层文件保持一致，变化限于诊断 Mach-O 与 ADT。与已解析的 38 个 FDT 保留区无交叠，17 项未解析。上一模式重建的 Mach-O 逐字节一致。27 项主机测试和 14 个 Porting Record 领域通过。
- 实机验收以蓝带下方的琥珀金色带 `0xffe6ad3f` 为准。北京时间 2026-12-02 01:01:34 经授权执行 `adb reboot bootloader` 和 `fastboot boot`，下载及 Booting 均为 OKAY，退出 0。操作者看到蓝带下方琥珀金色带，确认原始函数返回和指针读回通过。2026-12-02 01:03:52 只读 ADB 确认原厂 Android 17 OS4.0.2.0.XNBCNXM、A 槽及 `sys.boot_completed=1`。接下来的 `STARTUP_SUB_KMEM` 会访问 zone 尺寸、压缩器尺寸、内核地址范围以及 I/O 虚址子映射。函数顺序以固定 Mach-O 和启动表为准。


### H3 STARTUP_SUB_KMEM 返回候选（2026-12-02）

- 设备基线 `4d4b53a3b0731fd5b4f00454a50e9f93345c1357`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。按 `osfmk/kern/startup.c:396–420`、`osfmk/vm/vm_init.c:127–138` 和固定 Mach-O，保持原始启动表调度。已回读固定 Mach-O 的 17 条入口及参数，包含 13 项 `kmem_range_startup_init` 注册，另有 `zone_set_map_sizes`、`vm_compressor_set_size`、`kmem_range_init` 和 `io_map_init`。回读 `startup_phase == 6` 后绘制淡紫色 `0xfff0a9ff` 并停在 `vm_fault_init` 前。
- `pmap_init` 使用内核映射和早期 zone，见 `osfmk/arm/pmap/pmap.c:2749–2786`。KMEM 元数据映射用先前有界枚举建立的空闲页队列，见 `osfmk/vm/vm_kern.c:1403–1425,2503–2542,3788–3821`、`osfmk/vm/vm_resident.c:6902–6925`。ARM `io_map_init` 仅预留 I/O 虚址子映射，见 `osfmk/arm/io_map.c:65–81`。
- 用 `--kmem-startup OS4_MERGED_FDT` 产生 Mach-O，SHA-256 `14a43c6794da5201b6bc835b32ce7f04ea5b1ef1bd5f969f3ab85583da1b001d`。用 `--h2-native-entry mapped-kmem-startup` 封装 Android v0，5,632,000 字节，SHA-256 `ed7e2bd727e43d657ccd61d7a51208bc37ed54cd36c7b1edba14ea8a1180fe07`。解压 Image 区间 `[0xa8080000, 0xafed0000)` 与 38 个已解析 FDT 保留区无交叠，另有 17 项未解析。回读确认 BootShim 和内层 19/21 个条目逐字节一致，仅诊断 Mach-O 和 ADT 改变。前一 `--kmem-init` 模式重建的 Mach-O 与真机版一致。27 项主机测试和 14 个 Porting Record 领域通过。
- **实机（北京时间 2026-12-02 01:17:07）。** 经授权执行 `adb reboot bootloader`，退出 0。Bootloader Fastboot 只读查询确认 shennong、已解锁、A 槽可启动且标记成功。`fastboot boot` 下载和启动均为 OKAY，分别耗时 0.143 和 0.080 秒，总计 0.269 秒，退出 0。操作者看到蓝带下方淡紫色带。01:18:36 只读 ADB 核验恢复 shennong / 23116PN5BC、原厂 `OS4.0.2.0.XNBCNXM`、A 槽及 `sys.boot_completed=1`。下一步核对 `vm_fault_init` 的阈值与压缩器配置。


### H3 vm_fault_init 返回候选（2026-12-02）

- 设备基线 `3668a49e76467f50ed5daf3c5b3f7bc02b810502`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。依照 `osfmk/vm/vm_init.c:133–138`、`osfmk/vm/vm_fault.c:264–313` 和固定 Mach-O，读回阶段值 6 后继续执行原始 `vm_fault_init`。该函数计算 VM 节流阈值并通过 `vm_config_init` 设置压缩器标志，见 `osfmk/vm/vm_pageout.c:5024–5069`。候选返回后检查阈值大于零且小于 `sane_size`，停在 `STARTUP_SUB_ZALLOC` 前。
- 用 `--vm-fault-init OS4_MERGED_FDT` 产生 Mach-O，SHA-256 `5ccc8edf40d2719d4eedf20302cb27d7157d25d5ba154f2239311dec6ac65f70`。用 `--h2-native-entry mapped-vm-fault-init` 封装 Android v0，5,623,808 字节，SHA-256 `41b987e6a2a4b7879410b98c36ecbc009b5b0f36142430a5120aa7ce1fe8ed09`。Android v0、gzip 和两层固件卷均通过回读。Image 窗口 `[0xa8080000, 0xafed0000)` 与 38 个已解析 FDT 保留区无交叠，另有 17 项未解析。相较 KMEM 实机候选，BootShim 和内层 19/21 个条目逐字节一致，仅诊断 Mach-O 和 ADT 改变。前一 `--kmem-startup` 模式重建的 Mach-O 与真机版一致。 27 项主机测试和 14 个 Porting Record 领域通过。
- **实机（北京时间 2026-12-02 01:32:15）。** 获授权后执行 `adb reboot bootloader`，退出 0。Bootloader Fastboot 只读确认 shennong、已解锁、A 槽可启动且标记成功。`fastboot boot` 下载和启动分别用时 0.142 和 0.081 秒，均返回 OKAY，合计 0.265 秒，退出 0。操作者看到蓝带下方亮黄色 `0xffffee68`。01:33:16 只读 ADB 核验恢复原厂 `OS4.0.2.0.XNBCNXM`、A 槽、`sys.boot_completed=1`。
- **下一项。** 固定 Mach-O 的 `STARTUP_SUB_ZALLOC` 含 129 条记录，首级包括 `zone_init`、`kmem_log_init`、`vm_btlog_init`。`osfmk/kern/startup.c:245–266` 的比较器不区分同级回调。实机验收本候选后，先核验 `zone_init` 的子映射与元数据页分配是否仍限于已有 RAM 窗口，再测试 ZALLOC 边界。


### H3 ZALLOC 和 vm_mem_bootstrap 合并候选（2026-12-02）

- 设备基线 `86f252eb2a4bf2ee4054d50ea21f8ebdb75ebf27`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。依照 `osfmk/vm/vm_init.c:133–145` 与 `osfmk/kern/startup.c:433–452`，保留原始 `STARTUP_SUB_ZALLOC` 调度、`vm_mem_bootstrap` 后续原生指令和函数返回。在 `kernel_bootstrap` 内读回 `startup_phase == 7`，回到显示探针。范围截至 `machine_info` 后续写入前。
- 使用 `--vm-mem-return OS4_MERGED_FDT` 与 `--h2-native-entry mapped-vm-mem-return`。Mach-O SHA-256 `5f55ec31e259f6f60f713e78b72c334828010678cfbcfde084340caa28dcce24`。首次构建超出插桩区 12 字节，改用范围内的 PC 相对读取后与既有 2,480 字节边界吻合。对照重建的 `--vm-fault-init` 保留逐字节一致。Android v0 为 5,627,904 字节，SHA-256 `0ad8219f5191091aaa2696323323121045a32a43e8ce188515e9d1f00bd048aa`。
- 封装回读通过。BootShim、装载范围 `[0xa8080000, 0xafed0000)` 和内层 19/21 个条目与 `vm_fault_init` 真机候选一致。仅诊断 Mach-O 与 ADT 变化。38 个已解析的 FDT 保留区无交叠，17 项未知。27 项主机测试和 14 个 Porting Record 领域通过。
- **上机前核验。** 固定 XNU 的 `osfmk/kern/zalloc.c:10059–10087,10132–10223` 区分虚址子映射和实际元数据页迁移。后者经 `osfmk/vm/vm_kern.c:1403–1425` 与 `osfmk/vm/vm_resident.c:6902–6942` 从 VM 空闲页队列取页。当前队列由已实测的 loader RAM 枚举建立，容量是否足够由本次实机验证。诊断 FV 沿用 RAM 模拟 EFI 变量，未加入 UFS 或持久化存储驱动。Windows 只读预检核对了镜像哈希、shennong / 23116PN5BC、原厂系统版本、A 槽和启动完成。
- **真机传输。** 北京时间 2026-12-02 01:58:31，获授权执行 `adb reboot bootloader`（退出 0）及一次 `fastboot boot shennong-unixnu-uefi-h2.img`。只读 Fastboot 核验为 shennong、Bootloader Fastboot、已解锁、A 槽可启动。下载和 Booting 均为 OKAY，Fastboot 退出 0，总耗时 0.257 秒。原始日志留在仓库外。
- **真机判读。** 操作者看到蓝带下方黄色。候选 Mach-O 反汇编 `0xfffffff0074188d0–0xfffffff0074188d8` 在开启 MMU 前向第 600 行写入黄色 `0xffffff00`。成功分支在同一位置写入 `0xff29f4c2`，失败分支写入 `0xffff0000`，见 `0xfffffff007418e84–0xfffffff007418e9c` 与 `scripts/build-shennong-xnu-entry.py` 中的 `mmu_pre_witness` 和 `draw_mmu_result`。屏幕结果与前置黄色标记一致。首次停止位置、ZALLOC 是否执行或返回、以及最终显示路径均待区分。北京时间 02:01:34，ADB 核验 shennong / 23116PN5BC、`OS4.0.2.0.XNBCNXM`、A 槽和 `sys.boot_completed=1`。
- **17:30 复测构建（L3/L4）。** Android v0 SHA-256 `a040489bd62e4d89d46cca3caf946ccd91c329addc7b0f091ff458c8da57be23`，5,623,808 字节。分别画白色控制台确认、品红调度前、青色调度返回和绿色调用者返回。BootShim 与 Image 范围不变，内层 19/21 个条目未变，仅诊断 Mach-O 与 ADT 变化，38 个可解析的 FDT 保留区无交叠，17 项未知。
- **17:30 真机传输。** 17:30:37 获授权执行一次 `fastboot boot shennong-unixnu-uefi-h2.img`。前置 ADB 重启退出 0。Fastboot 核验产品 shennong、Bootloader Fastboot、已解锁、A 槽可启动并标记成功。下载及 Booting 均返回 OKAY，退出 0，总耗时 0.270 秒。
- **17:30 真机判读。** 北京时间 2026-12-02 17:30，照片显示蓝带下方依次为白色细带、品红细带和黄色。白色确认 MMU 开启后的原生帧缓冲控制台检查，品红确认 vm_fault_init 返回、阈值读回通过并到达 STARTUP_SUB_ZALLOC 调用前。青色调度返回和绿色 vm_mem_bootstrap 返回均未观察到。旧绘制路径在 EL1 写翻译检查失败时跳过输出，因此首个未返回的函数仍未知。原始照片、日志和镜像留在仓库外。
- **17:30 测后恢复。** 只读 ADB 确认 shennong / 23116PN5BC 返回原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽，`sys.boot_completed=1`。该次单次授权已使用。
- **ZALLOC 网格候选（L3/L4，设备基线 `86f252eb2a4bf2ee4054d50ea21f8ebdb75ebf27`）。** 使用 `--vm-zalloc-trace OS4_MERGED_FDT` 生成 Mach-O `eef494f5a2316e9ff487983f5e45611e968d80449cfc0ae6bf65cd88ff96745e`，再以 `--h2-native-entry mapped-vm-zalloc-trace` 封装 Android v0。镜像 SHA-256 `662bdf2d28fda22d57fee6fc6d9488f51ac4fa38216b19b86b3444e99d1bdf58`，5,632,000 字节。沿用通过实机测试的 BootShim、DarwinBoot 和 RAM 变量实现。两层 FV 回读显示仅诊断 Mach-O 与 ADT 两项变化。Image 范围 [0xa8080000, 0xafed0000)，38 个可解析的 FDT 保留区无交叠，17 项未知。
- **回调顺序与绘制边界。** 原生 `BLR`、游标写回及三个内部原始调用都已反汇编核验，两个对照模式的 Mach-O 重建逐字节一致。使用固定 XNU `bsd/kern/qsort.c` 与 `osfmk/kern/startup.c:246–283` 的比较顺序排序 Mach-O 的 4,006 条启动记录。首行前三格按顺序是 `vm_btlog_init`、`kmem_log_init`、`zone_init`。完整映射见仓库外构建目录的 `zalloc-grid-map.tsv`。网格上方 24 行各 32 格，黑色未进入，品红已进入，绿色已返回。底行前三格对应 `zone_metadata_init`、`zone_meta_populate` ，以及 `zone_metadata_init` 中的直接 `kernel_memory_populate` 调用（固定 XNU `osfmk/kern/zalloc.c:10195,10220,10442`）。每格绘制前核对 EL1 可写翻译和物理范围。网格映射检查失败时尝试把原品红带改红后停住。若该色带也失去映射，仍可能没有新增屏幕输出。
- **22:12 网格实机传输。** 2026-12-02 22:12:18（北京时间），经授权执行 `adb reboot bootloader`，退出 0。只读 Fastboot 核对 shennong、Bootloader Fastboot、已解锁及 A 槽可启动和已标记成功。22:12:29 对 `662bdf2d28fda22d57fee6fc6d9488f51ac4fa38216b19b86b3444e99d1bdf58` 执行一次 `fastboot boot shennong-unixnu-uefi-h2.img`，下载及 Booting 均为 OKAY，退出 0，总耗时 0.266 秒。
- **22:12 网格照片。** 首行第 1–6 格为绿色，第 7 格为品红。按构建记录的 `zalloc-grid-map.tsv`，`vm_btlog_init`、`kmem_log_init`、`zone_init`、`vm_kernel_boostraped`、`zleak_init` 和 `vm_page_module_init` 的返回标记均可见。第 7 格是 `kalloc_init` 的进入标记。底行三格均绿，确认 `zone_metadata_init`、`zone_meta_populate` 及嵌套的 `kernel_memory_populate` 均已返回。仍未见 ZALLOC 调度或 `vm_mem_bootstrap` 返回色带。照片 SHA-256 `19ebd563a2428964222b4ae90e39fbb2d29b7712c47de2dc50d1a69b82f2b4e3`，原件与传输日志留在仓库外。北京时间 22:18:37，只读 ADB 验证 shennong / 23116PN5BC 回到原厂 Android 17、OS4.0.2.0.XNBCNXM、A 槽，sys.boot_completed=1。
- **`kalloc_init` 候选（L3/L4）。** 以已交付的 `main` 树 `8921c3d4db0b13318acb1172c01a6d66407419a1` 为基线。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `osfmk/kern/kalloc.c:2018–2058` 给出原始调用顺序。固定 Mach-O 和新构建的 `native/arm-init.dis` 核对 13 个插桩点、原始目标、引数／返回寄存器、栈对齐，以及按父 LR 限定的 6 个内部调用。保留最后的释放尾调用语义。使用 `build-shennong-xnu-entry.py --vm-kalloc-trace STOCK_FDT` 和封装模式 `mapped-vm-kalloc-trace`。Mach-O SHA-256 `21007a8a65700f4bc39e47e855c357357eb47158ccac747d117bf156aaee2460`。Android v0 SHA-256 `6fccb0918393163de9aee5448023f5d2627c28236d5d1eff8d0931e7fdc0f086`，5,623,808 字节。在上一轮实测网格的同一帧缓冲范围内扩展最后一行。两层 FV 回读确认 19/21 项不变，Image 装载范围与 BootShim 不变，38 项已解析保留区无交叠，17 项未知。旧网格模式复现逐字节一致。新镜像及校验日志留在仓库外。
- **看图方式。** 底行第 1–3 格仍为 zone 元数据调用。第 4–10 格依次为 data heap、shared heap、临时区分配、固定长度类型表、清零、可变长度类型表和临时区释放。第 11–16 格为 heap 名称分配、创建 zone、取页、分配策略、寻找虚址空间和映射页。黑色未进入，品红已进入，绿色已返回。13 个新标记只写入经过翻译检查的帧缓冲。复测时拍下首行、底行及上方色带。
- **22:34 实机传输与恢复。** 2026-12-02 22:34:14（北京时间）经授权执行 `adb reboot bootloader`，退出 0。只读 Fastboot 确认 shennong、Bootloader Fastboot、已解锁、A 槽可启动且成功。22:34:25 一次 `fastboot boot shennong-unixnu-uefi-h2.img` 的下载及 Booting 均为 OKAY，退出 0，总耗时 0.261 秒。22:36:56 只读 ADB 验证 shennong / 23116PN5BC 回到原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽，`sys.boot_completed=1`。
- **22:34 网格照片。** 首行前六格绿而第七格品红。底行第 1–6 格和第 11–16 格为绿，第 7 格品红，第 8–10 格黑。照片 SHA-256 `d57739e6085ec4fe82d853bee615fddef9d4acdcae16bdf593a1675559ed7f3`，原件与传输日志留在仓库外。证实两个 heap 与 256 KiB scratch 原始分配及嵌套调用返回。第一个未观察到返回的内部调用是 `kalloc_type_view_init_fixed`。未观察到 ZALLOC 调度与 VM 调用者返回。
- **固定大小类型表诊断候选（L3/L4）。** 以 `main` 树 `13e9353bc1e9ee2e596b8dfc19e1a80dbcb7ff8c` 为基线。依据固定 XNU `osfmk/kern/kalloc.c:957–1039,1831–1866` 与对应 Mach-O 调用点，保留外层检查，将已验收的深层 heap 和 scratch 格位改用于固定大小类型表。底行第 11–19 格依次为随机数、类型解析、排序、迭代器、zone 建立、KC 格式查询、Static 类型表复制、KCGEN 类型表复制与 prelink 查询。保留现有黑、品红、绿三种状态。独立 MH_EXECUTE 中 `__PRELINK_TEXT,__text` 大小为 0，22:53 实机结果见下文。
- **构建与回读。** `--vm-kalloc-fixed-trace STOCK_FDT` 与镜像模式 `mapped-vm-kalloc-fixed-trace`。Mach-O SHA-256 `758747eca4f4cde5c2d957e3faa84b564fa54368be5c253470f36c107a38f203`。Android v0 SHA-256 `64cbb3f80ac7d9168d04909bff4776b237c32c5ebbcba35564077c6ccb4946cf`，5,627,904 字节。上轮实测 Mach-O 重建逐字节一致。16 个调用点、四处解析器调用范围保护和两处尾调用通过回读。两层 FV 回读核对 19/21 项及原 BootShim 内容相同。Image 范围仍为 [0xa8080000, 0xafed0000)，38 项已解析保留区无交叠，17 项未知。
- **22:53 真机传输与恢复。** 2026-12-02 22:53:36（北京时间）经授权执行一次 `adb reboot bootloader`，退出 0。只读 Fastboot 核验 shennong、Bootloader Fastboot、已解锁、A 槽可启动且标记成功。22:53:47 执行一次 `fastboot boot shennong-unixnu-uefi-h2.img`，下载及 Booting 均为 OKAY，退出 0，总耗时 0.263 秒。22:57:43 只读 ADB 确认 shennong / 23116PN5BC 恢复原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽，`sys.boot_completed=1`。
- **22:53 真机照片。** 首行第 1–6 格绿、第 7 格品红。底行第 1–6、11–14、16、18、19 格绿，第 7、15 格品红，第 8–10、17 格未点亮。随机数、类型解析、排序、迭代器、KC 格式查询、KCGEN 类型表复制和 prelink 查询均见返回标记。第 15 格对应 `kalloc_type_create_zones_fixed`。构建产物 `native/arm-init.dis` 中该包装器调用原函数，并在返回后绘制绿色。照片只见进入标记。ZALLOC 调度和 VM 返回仍待验证。照片 SHA-256 `2ffd7384e78466800b27196435d5b12d0261ee660c3a47951a7e064989e5247e`，原件与传输日志留在仓库外。
- **下一项。** 核对固定 XNU 的 zone 策略、按大小建 zone 和类型分配路径，并保留外层检查。调度和 VM 调用者均返回后，将 `machine_info` 写入、原始 `atm_init` 和截至 `STARTUP_SUB_OSLOG`（阶段值 12）的调度作为同一个候选边界。固定 Mach-O 的 `_kernel_bootstrap` 在 `0xfffffff0072c7bd0` 调用 `_atm_init`，在 `0xfffffff0072c7bd8` 调用启动调度器，来源为构建产物反汇编与 `osfmk/kern/startup.c:436–452`。当前官网设备记录仍引用历史快照 `acea8aa` 的 E 阶段 IOMedia 发布依据来自 iPadOS 17.7.11 供体，根卷挂载仍是独立验收项。

- **固定类型 zone 合并诊断构建（L3/L4）。** 设备基线 `370c4f2cc6babe30829dbe18c9bef1995a052b37`。源依据为固定 XNU `osfmk/kern/kalloc.c:1747–1828` 与该 Mach-O 的原生调用。使用 `--vm-kalloc-zone-trace STOCK_FDT` 和封装模式 `mapped-vm-kalloc-zone-trace`。Mach-O SHA-256 `5491d3af52e7960adeb075dc3a4357b5005e4da451d8196752b32e3e779e674b`。Android v0 SHA-256 `8c3640446f059acddd4b7c0c90e47205c9a5cd4537f4f373d5f16921247be2ba`，5,636,096 字节。控制版与 22:53 实测 Mach-O 逐字节一致。回读通过 19 个调用点、两处尾调用和 22 个底行格位。两层 FV 仅变更诊断 Mach-O 与 ADT。BootShim 与 Image 装载范围不变，38 项已知保留区无交叠，17 项未知。
- **合并诊断读图。** 底行第 11 格是固定类型建区的外层调用，第 12–18 格依次为预算策略、按大小建区、shuffle、签名等价类初始化、类型分配、常规建区、共享建区。第 19–22 格依次标记区数断言、shuffle 容量断言、已用区数断言与栈保护失败。品红表示进入，绿色表示观察到返回，黑色表示无可见标记。循环中的格位会覆盖上一次状态，先检查四个故障入口再解释循环格位。23:21 临时启动见下。
- **23:21 真机传输。** 北京时间 2026-12-02 23:20:59 经授权执行一次 `adb reboot bootloader`，退出 0。只读 Fastboot 确认 shennong、Bootloader Fastboot、解锁、A 槽可启动且标记成功。23:21:10 执行一次 `fastboot boot shennong-unixnu-uefi-h2.img`，下载与 Booting 均返回 OKAY，退出 0，总耗时 0.266 秒。23:23:54 只读 ADB 核验 shennong / 23116PN5BC 已回到原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽、`sys.boot_completed=1`。原始日志留在仓库外。
- **23:21 屏幕复核。** 3072×4096 原图取样确认首行第 1–6 格绿、第 7 格品红。底行第 1–6、12–15、17 格绿，第 7、11、16 格品红。第 16 格中心 `(1578,2470)` 附近 7×7 RGB 中位数为 `(255,105,255)`，第 17 格中心附近为 `(7,252,10)`。照片 SHA-256 `94443e9b59e52f684e13836b0f430f0e497357c9718ec70d859ad0fd21ff81a1`。第 16 格仅记录分配调用入口。
- **旧插桩的实测局限。** 固定 Mach-O 在 `0xfffffff0079d7288` 以 `stp x11,x9,[sp]` 传两个 zone 指针，原函数在 `0xfffffff0079d6f7c` 读取。旧包装器压入返回地址后未转发这两个参数。因此 23:21 照片只能确认调用进入和先前已出现的返回标记，不能定位正确传参时的故障点。
- **修正版（L3/L4）。** 仍使用 `--vm-kalloc-zone-trace` 和 `mapped-vm-kalloc-zone-trace`。包装器保留 32 字节对齐栈帧，将原两个参数复制至被调函数的 SP 后执行原调用。控制镜像与 22:53 实测 Mach-O 逐字节一致。回读验证实参读写、原生指令、19 个调用点、2 个尾调用、Android v0 和两层 FV。BootShim、装载范围和 19/21 个内层文件一致，38 项已知保留区无交叠。Mach-O SHA-256 `091aa5ea78e90a90ec6e9228d9255df08d3de2c6d0ca67372175dc21705eac91`。Android v0 SHA-256 `45c05151765e68e66e2ecdc011a027b88838ab23ebeca2b0cb9461f1e7d5d07d`，5,627,904 字节。
- **修正版读图。** 第 11 格是固定类型建区外层，第 12–13 格对应策略与按大小建区。第 14–15 格是分配内的 skip list 和类型区数决策。第 16 格仍是分配外围，第 17–18 格变为直接和循环写入 zone 的路径。第 19–22 格仍对应断言和栈检查。队列外层与 VM 调用者返回色带仍可同次确认。
- **23:36 修正版真机传输。** 北京时间 2026-12-02 23:36:38 经授权执行 `adb reboot bootloader`，退出 0。只读 Fastboot 核对 shennong、Bootloader 模式、解锁及 A 槽可启动和已标记成功。23:36:49 执行一次 `fastboot boot shennong-unixnu-uefi-h2.img`，下载与 Booting 均返回 OKAY，退出 0。23:40:17 只读 ADB 核验 shennong / 23116PN5BC 已恢复原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽、`sys.boot_completed=1`。
- **23:36 修正版照片。** 原图为 3072×4096，SHA-256 `0c90f2b5b58e368ac907fa97c835531bde2311a7b88f2cac95c224f0ddb9f803`。首行第 1–6 格绿、第 7 格品红。底行第 1–6、12–18 格绿，第 7、11、19 格品红，其余未见点亮。第 16 格中心 `(1561,2310)` 的 7×7 RGB 中位数为 `(7,252,1)`，第 19 格中心 `(1847,2306)` 为 `(255,113,255)`。循环格可被覆盖，绿格表明至少一次原生调用返回。原图和原始日志留在仓库外。
- **断言对照。** 原始 Mach-O 在 `0xfffffff0079d7190–0xfffffff0079d7198` 对两类区数求和并在和达到 32 时跳转。第 19 格对应 `0xfffffff0079d7338` 调用 `_Assert`，本次构建传入 `kalloc.c:1779`。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的同一条件在 `osfmk/kern/kalloc.c:1726`，为 `n_zones_sig + n_zones_type + 1 <= 32`。触发时的设备实值仍未直接读取。

- **固定类型区数预算复算（L0，基线 `cbdd032cdfa71ed0e5b07f43947630c75d48214e`）。** 从修正版 Mach-O 读取 `_kt_fixed_zones`、29 个 `_kt_zone_cfg` 项及 1,271 条 `__kalloc_type` 记录，筛选后复算 1,124 条。按固定 XNU `d8b80295` 的 `osfmk/kern/kalloc.c:450–451,1308–1495,1707–1726` 复算签名和类型分配。默认预算 260 时，48 字节类为 16 个签名区、17 个类型区和 1 个共享区，共 34 个，是唯一超过 32 的类。预算 120 时，全表最大为 13。该数值是主机诊断候选参数，实机读取或应用结果待确认。
- **预算候选（L3/L4）。** 用 `mapped-vm-kalloc-zone-budget` 及既有修正版 Mach-O 和 ADT 重新封装。Android v0 SHA-256 `5f16762241e51c87416db7f26d9f91b303f8a5d75c4d37863decf4c90718f0a8`，5,632,000 字节。两层 FV 回读确认 20/21 个内层条目一致，唯一变动是板级 FirmwareBds 向 DarwinBoot 的内存请求传入 `kt_fixed_zones=120`。BootShim、装载区间 `[0xa8080000, 0xafed0000)` 和原生区数断言保持原样，38 个已解析保留区无交叠，17 项仍未解析。正式候选和原始证据在仓库外的 `vm-kalloc-zone-budget-os4-build.ox7qi3c1`。
- **实机判读。** 拍下完整网格和上方所有色带。底行第 19 格是区数断言。第 11 格绿色表示固定类型建区返回，首行第 7 格绿色表示 `kalloc_init` 返回。外层青带表示 ZALLOC 调度返回，外层绿色表示 `vm_mem_bootstrap` 已回到原调用者且读取到阶段值 7。单个内层绿格可记录循环中至少一次返回，完整验收需要相应的外层标记。
- **2026-12-03 20:00 真机传输（北京时间）。** 基于 `cbdd032cdfa71ed0e5b07f43947630c75d48214e` 和上述预算候选。重启前只读 ADB 确认 shennong / 23116PN5BC、原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽及 `sys.boot_completed=1`。19:58 经授权执行一次 `adb reboot bootloader`，退出 0。首次主机检查把查询输出连成一行导致产品名校验误拒；查询本身退出 0。改为逐行校验后在同一次重启中继续，确认 Bootloader Fastboot、解锁、A 槽可启动且标记成功。20:00 仅执行一次 `fastboot boot shennong-unixnu-uefi-h2.img`，下载和 Booting 均返回 OKAY，工具总耗时 0.260 秒，退出 0。未发出刷写命令。屏幕结果和 Android 恢复见下。原始日志留在仓库外。
- **2026-12-03 20:00 屏幕证据（H3/L7 检查点）。** 原图 4096×3072，SHA-256 `5b8947129376f462fef3df5d97f1c0655b815beff0813b22365014579faa6097`。对照同一 Mach-O 的 `native/entry.json`、`arm-init.dis` 及返回 hook，蓝带下方依次为白、品红、青、绿。青、绿带中心附近 7×7 像素 RGB 中位数分别为 `(2,248,242)` 与 `(2,245,1)`。它们分别确认原始 ZALLOC 调度返回，及 `vm_mem_bootstrap` 已回到 `kernel_bootstrap` 且 `startup_phase == 7`。诊断底行第 1–18 格为绿，第 19–22 格未点亮。镜像原样保留断言，此运行未命中原先观测到的区数断言；不能将主机复算的区数表当作真机读回。本镜像有意在后续 `machine_info` 更新前停止。
- **20:05 原厂恢复。** 只读 ADB 确认 shennong / 23116PN5BC、Android 17 `OS4.0.2.0.XNBCNXM`、A 槽及 `sys.boot_completed=1`。照片原件留在仓库外。

## H3 kernel_bootstrap 至 OSLOG 候选（2026-12-03）

- **基线与范围。** 设备基线 `45ddee3769768db16c75ef7980f0a89aee35672b`。依据 XNU `d8b80295` 的 `osfmk/kern/startup.c:405–420,431–452` 和 `osfmk/kern/startup.h:68–75`，用 `--boot-oslog STOCK_FDT` 保留已实测的 VM 返回标记并继续运行原生 `kernel_bootstrap`。读回固定 Mach-O `native/entry.elf` 和原生指令，验证 `machine_info` 写入后、`atm_init` 返回及 OSLOG 调度返回三个插桩边界。原生调用保留。默认代码签名路径未修改，候选在后续 Mach IPC、BSD、UFS 或分区路径之前有意停止。
- **封装（L3/L4）。** `mapped-boot-oslog`，Android v0 SHA-256 `65504d4317a2d3df4c4e3a313b41aa0a8862193a468e056422c0bdd108faa34a`，5,623,808 字节。BootShim 保持原样，两层 FV 回读，19/21 个条目一致；仅 Mach-O 与 ADT 条目变动。沿用已实测的只读 FV、FirmwareBds 参数 `kt_fixed_zones=120`、DarwinBoot 与装载区间。38 个已解析保留区无交叠，17 项未解析。原已实测 Mach-O 重建逐字节一致。元数据及命令在仓库外 `boot-oslog-os4-build.wE4QG9kj`。
- **实机验收和判读。** 底行第 4 格：原生 `machine_info` 存储组结束；第 5 格：`atm_init` 返回；第 6 格绿：调度返回且阶段值 12（红为读回不符）。第 7–11 格分别为 KTRACE、PERCPU、EVENT、CODESIGNING 和 OSLOG。品红为调用进入，绿为返回，同阶段的格会被后续回调覆盖。固定启动表的记录数依次为 1、55、1、1、6（共 64）；第 6 格才是这批回调全部走完的外层证据。
- **2026-12-03 20:34 真机传输（北京时间）。** 重启前只读 ADB 确认 shennong / 23116PN5BC、原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽及 `sys.boot_completed=1`。20:34:37 经授权执行一次 `adb reboot bootloader`，退出 0。只读 Fastboot 确认 shennong、Bootloader 模式、解锁、A 槽可启动且标记成功。20:34:48 对核对哈希后的 `65504d43` 只执行一次 `fastboot boot`；下载和 Booting 均为 OKAY，总耗时 0.260 秒，退出 0。未发出刷写命令；原始日志留在仓库外。
- **2026-12-03 20:34 屏幕证据（H3/L7 检查点，北京时间）。** 原图 1280×1706，SHA-256 `795d7a730b3a2b308ba53896ab1f91b54de624c4212c6ae862d1f6349b26325d`。蓝带下青、绿细带确认 ZALLOC 与 `vm_mem_bootstrap` 返回。底行第 4–11 格全绿，第 12 格未点亮；第 6 格原图中心 (267,1017) 的 3×3 RGB 中位数为 (12,238,5)。第 4、5 格分别确认原生 `machine_info` 存储组结束和 `atm_init` 返回。第 7–11 格是有覆盖的回调标记；第 6 格才确认原生调度器在执行完 64 条记录后返回，且阶段读回值为 12。此候选有意在后续启动逻辑前停止，不代表常规内核、Mach IPC、UFS、根卷或用户态通过。照片原件留在仓库外。
- **20:39:31 原厂恢复。** 只读 ADB 确认 shennong / 23116PN5BC、Android 17 `OS4.0.2.0.XNBCNXM`、槽 `_a`、`sys.boot_completed=1`，查询均退出 0。

## H3 Mach IPC 合并候选（2026-12-03）

- **基线与边界。** 设备基线 6a663e8e23648ed2715f8cbb6045aab6ebf0d2dd。XNU d8b80295 的 osfmk/kern/startup.c:245–278、452–506 和 startup.h:74–78；固定 Mach-O 的 _kernel_bootstrap 和 _kernel_startup_initialize_upto。新候选重放阶段 12 停点处的原生加载指令后恢复原路径，保留六处原生初始化和 Mach IPC 调度调用。原生 qsort 先按子阶段再按 rank 排序，回调格按实际游标而非文件顺序索引。阶段 13 返回后先读回阶段值，再有意停在 PMAP_ACTIVATE_KERNEL 和 machine_init 之前。代码签名行为不变；未运行 IPC 消息或测试调度线程切换。
- **构建与回读（L3/L4）。** 用 --boot-mach-ipc STOCK_FDT 和 mapped-boot-mach-ipc，Android v0 5,632,000 字节，SHA-256 8213e363ab34e062bc8da3f066ad150a68004472e801c2e43ec9c6aa0a6b8a5c。与已通过的 65504d43 对比，两层 FV 可解，19/21 内层文件一致；仅 Mach-O 与 ADT 条目变动。BootShim、FirmwareBds、DarwinBoot 与装载区间不变。38 个已解析 FDT 保留项无重叠，17 项未解析。回读确认 6 个返回钩子正确重放被替换指令，原始回调 BLR 保留，阶段 13 钩子直接进入停点。另重建阶段 12 的旧版 Mach-O，逐字节一致。元数据、构建命令和回读日志保存在仓库外 boot-mach-ipc-os4-build.WENg0MnD。
- **实机判读。** 网格从上到下、从左到右均由 1 开始。第 25 行第 6 格仍是阶段 12 对照；第 12–17 格分别为 UBSan、telemetry、控制台、stackshot、调度器、MAC 策略返回。**第 25 行第 18 格绿才确认 Mach IPC 调度返回并读到阶段 13**，红为阶段值不符。37 个回调占第 25 行第 19–32 格与第 26 行第 1–23 格；品红为进入，绿为返回。不要把第 26 行当成旧的判读行，也不要用回调格代替外层阶段读回。
- **临时启动范围。** 只读 FV、RAM 变量与既有装载路径不变。此次新增启动路径检查覆盖内核内存、队列及注册初始化，停点之前未进入 UFS、分区、挂载或用户态路径。本轮没有发出刷写、擦除或切槽命令。
- **2026-12-03 21:01 真机传输（北京时间）。** 重启前只读 ADB 确认 shennong / 23116PN5BC、原厂 Android 17 OS4.0.2.0.XNBCNXM、槽 A 及启动完成。21:01:28 经授权仅执行一次 adb reboot bootloader，退出 0。只读 Fastboot 确认 shennong、非 userspace Fastboot、Bootloader 解锁、槽 A 可启动且已标记成功。重新核对镜像哈希，21:01:39 仅执行一次 fastboot boot，下载和 Booting 均 OKAY，耗时 0.263 秒，退出 0。本次授权已用。原始日志保存在候选目录，未纳入 Git。
- **21:01 真机照片（H3/L7，北京时间）。** 原图 3072×4096，SHA-256 a8df2111e0817321fd9a9d75452fd8b198026b046083d9de53b3d6db07801229。按列中心扫描绿格并独立定位两行，第 25 行 32 格均绿，第 26 行前 23 格均绿。第 25 行第 18 格中心 (1600,2352) 的 5×5 RGB 中位数为 (107,255,1)，第 6 格对照为 (6,250,0)。外层验收格确认调度返回且阶段值为 13。37 个回调均显示返回标记。测试在 PMAP_ACTIVATE_KERNEL 和 machine_init 之前按设计停止。
- **21:05:05 原厂恢复。** 只读 ADB 确认型号和设备代号、Android 17 OS4.0.2.0.XNBCNXM、槽 A 及 sys.boot_completed=1，六项查询均退出 0。


## H3 连续启动至 BSD 入口候选（2026-12-03）

- **基线与行为。** 设备基线 `4df511c76cf1f6d9ebe72c6df826e0959453466e`。固定 XNU `d8b80295` 的 `osfmk/kern/startup.c:493–585,599–814`。保留阶段 13 读回，重放 `ldr w8, [x20, #0x284]`，从 `0xfffffff0072c7db0` 恢复原生路径。保持原生中断开启和 `bsd_init` 调用。候选在 `bsd_init` 第一条指令处留下最终标记并停住，当前范围到 BSD 入口。
- **平台依赖。** UniXNU `e7bddb9a` 的 `ArmDTPlatform.cpp:214–244`、`ArmCpu.cpp:388–451` 与 `scripts/unixnu/devicetree.py:24–43,142–204`。ADT 使用一核和易失 CHRP NVRAM bank。Android 17 OTA 的 `unpack/merged-base-00.dtb:/soc/interrupt-controller@17100000` 给出 GICD `0x17100000/0x10000`、GICR `0x17180000/0x200000` 和 stride `0x40000`。按 stock 总线 cell 翻译为 `/arm-io/intc`。因 legacy `pe_identify_machine` 对该树会套用未证实的时钟默认值并可能使用零总线频率，候选跳过这一处调用，沿用实机 CNTFRQ 路径。见 `pexpert/arm/pe_identify_machine.c:45–55,84–98,149–159`。总线时钟、GIC MMIO 可访问性和真实 IRQ 投递待验证。
- **构建与回读（L3/L4）。** 用 `scripts/build-shennong-xnu-entry.py SOURCE_MACHO --boot-bsd-entry OS4_MERGED_FDT --unixnu-source UNIXNU_SOURCE OUT`，封装 profile 为 `mapped-boot-bsd-entry`。2026-12-03 21:26，Android v0 为 5,632,000 字节，SHA-256 `cb6821cc9e3a7d62205b61094537b72b8d25dab87c15d18624a9dba3b46350c6`。两层 FV 可解，和 `8213e363` 对比只有 Mach-O 和 ADT 改变。9,944 字节 ADT 跨 3 页，逐页翻译检查已写入入口。新旧 ADT 与 boot_args 都在 `PlaceImage` 同一 16 KiB 对齐区间，头部占用一致。装载区间 `[0xa8080000, 0xafed0000)` 与 38 个已解析 FDT 保留项无重叠，17 项未解析。旧 Mach IPC 对照 Mach-O 逐字节复现。封装器拒绝随机种子以外的 ADT 单字节变更（退出 2）与上版 OS3 FDT（退出 1）。固定同一批封装输入重建镜像，逐字节一致。27 项主机测试与 Porting Record 检查通过。构建命令、回读脚本和日志在仓库外 `boot-bsd-entry-os4-build.TwWIbe7G`。
- **真机判读。** 优先拍整个屏幕。网格从 1 起算，第 25 行第 18 至 26 格依次表示阶段 13、`machine_init` 返回、`load_context` 调用、实际进入 `kernel_bootstrap_thread`、调用 I/O Kit、I/O Kit 返回、屏幕接管返回、`machine_lockdown` 返回、到达原生 `bsd_init` 入口。绿色表示经过，只有第 18 格使用红色报告读回不符。屏幕接管可能覆盖之前的格，下一步以最后可识别的标记为准。
- **临时启动边界。** 固件沿用只读 FV 与 RAM 变量，ADT 只发布 GIC，无存储或物理 NVRAM 控制器节点。授权后一次 `adb reboot bootloader` 和一次 `fastboot boot`。目标 GIC 初始化涉及易失 MMIO 写入。候选无设备分区写入路径，长按电源键可回原厂系统。屏幕结果见下。
- **2026-12-03 22:44 真机传输（北京时间）。** 重启前只读 ADB 核验 Xiaomi 14 Pro `23116PN5BC` / `shennong`、原厂 Android 17 `OS4.0.2.0.XNBCNXM`、A 槽和 `sys.boot_completed=1`。授权后执行一次 `adb reboot bootloader`，退出 0。只读 Fastboot 确认产品、Bootloader 模式、解锁状态及 A 槽可启动并已标记成功。重新核对 SHA-256 后执行一次 `fastboot boot shennong-unixnu-uefi-h2.img`，下载和 Booting 均为 OKAY，退出 0，总耗时 0.266 秒。原始传输日志存于候选目录。

- **真机结果（H3/L7）。** 操作者原图 3072 × 4096，SHA-256 `1db4f947000514760d16b87dcc2f899f31a6aabeaeeb1114ade851f6d8631024`，原图留在仓库外。按该镜像的 `entry.json:continuous_boot_grid` 从 1 起算，第 25 行第 18–22 格为绿、第 23–26 格为暗。原图坐标 (1956, 2078) 和 (2034, 2080) 的 5 × 5 RGB 中位数分别为 (7, 244, 2) 和 (7, 9, 8)。最后可见标记确认 XNU 已进入原生 `kernel_bootstrap_thread` 并到达 `PE_init_iokit` 调用点。返回、后续屏幕接管标记、`machine_lockdown` 返回及 BSD 入口均未观察到。若帧缓冲映射校验失效，`continuous_draw` 会跳过绘制，因此 I/O Kit 内具体停止位置为 UNKNOWN。
- **22:50:40 原厂恢复（北京时间）。** Windows ADB 只读查询确认 `shennong / 23116PN5BC`、Android 17 `OS4.0.2.0.XNBCNXM`、A 槽、`sys.boot_completed=1`。
- **下一项。** 在同一路径区分 `PE_init_iokit` 前半、`InitIOKit` 与 `ConfigureIOKit`，对照固定 XNU `d8b80295` 的 `pexpert/arm/pe_init.c:245–376` 和 `iokit/Kernel/IOStartIOKit.cpp:134–178`。保留向 BSD 入口继续执行的路径。

## H3 I/O Kit 连续启动候选（2026-12-03）

- **基线与范围。** 设备提交 `dc5de002d50330d366421128370b9bb42967a520`，固定 XNU `d8b80295` 的 `pexpert/arm/pe_init.c:245–376`、`iokit/Kernel/IOStartIOKit.cpp:134–178`，以及原生 Mach-O 反汇编。本候选增加调用边界标记，校验原始指令、保留参数和返回值，回到原生路径。若到达 `bsd_init`，在执行其函数体前停住。平台专家匹配、BSD 初始化、GIC IRQ 投递和存储待核验。
- **构建与回读（L3/L4）。** 沿用现有构建命令并加 `--trace-iokit`，封装 profile 为 `mapped-boot-iokit`。Android v0 为 5,636,096 字节，SHA-256 `61778f953ae8449a6eaef13abdfca818cc89833034b9d4c96edb2c6b7f722c7b`。两层 FV 回读通过，19/21 个文件与实测 `cb6821cc` 字节一致。仅 Mach-O 和 ADT 有变化。ADT 仅更换 64 字节随机种子，布局和功能一致。Mach-O 新增九个标记指令点，三个旧跳转因插桩地址变化而重定位，已回读确认三个原生被调用者不变。首版插桩为 1232 字节，超过 1228 字节既有空间。最终去掉 root nub 分配前的冗余标记，插桩为 1208 字节。关闭 `--trace-iokit` 字节级复现上版 Mach-O。固定本次输入重新封装，成品逐字节一致。Windows 读取路径重新计算的 SHA-256 一致。Porting Record 14 个领域和 27 项主机测试通过。构建命令、镜像和回读日志位于仓库外 `boot-iokit-os4-build.rnWqnGqc`。
- **真机判读。** 从 1 起算。第 25 行第 18–26 格沿用上版定义。第 25 行第 27–32 格依次对应 `PE_init_printf(TRUE)` 返回、调用 `InitIOKit`、`IOLibInit` 返回、`OSlibkernInit` 返回、准备调用 root nub 初始化、该初始化成功。第 26 行第 1–3 格依次对应 root nub 初始化失败的 panic 调用点、调用 `ConfigureIOKit`、`ConfigureIOKit` 返回。若第 26 行第 1 格为绿，说明已到达该失败分支。全屏照片可同时记录内部和后续标记。帧缓冲译址失败会跳过绘制，暗格仍不是故障点定论。
- **临时启动边界。** 沿用同一 BootShim、固件和存储禁用布局，运行前校验镜像、设备身份和原厂恢复状态。从 Android 运行一次 `adb reboot bootloader`，在确认设备身份后运行一次 `fastboot boot shennong-unixnu-uefi-h2.img`。Linux 源镜像和 Windows 读取路径的 SHA-256 必须一致。以原厂 Android 恢复后的只读 ADB 核验收尾。本次授权已用于 23:45 的临时启动。

- **2026-12-03 23:45:29 真机传输（北京时间）。** Windows 侧暂存镜像 SHA-256 与构建记录一致。只读 ADB 确认 shennong、型号 23116PN5BC、Android 17 OS4.0.2.0.XNBCNXM、A 槽和 sys.boot_completed=1。adb reboot bootloader 退出 0。只读 Fastboot 确认产品、Bootloader 模式、解锁状态及 A 槽可启动且已标记成功。fastboot boot 下载和启动均返回 OKAY，退出 0，总用时 0.230 秒。日志存于本候选目录的 fastboot-authorized-attempt.log。23:47:26 只读 ADB 查询为 0 个设备，原厂恢复尚待核验。实机进度待屏幕照片判读。

- **真机结果（H3/L7）。** 原图 6144 × 8192，SHA-256 `4a1268fe19ca5cc2a1f101fc7497babe5e591ef4b471f907690230706dcaeb35`，存于仓库外。先从 1–24 行定位每一列及底部行距，再逐格取原图 11 × 11 RGB 中位数。第 25 行第 18–22、27–29 格绿，第 23–26、30–32 格暗。第 29 格中心 (5088, 5468) 的中位数为 (6, 249, 1)，第 30 格 (5250, 5468) 为 (1, 17, 3)。第 26 行第 1–3 格均暗。按镜像自己的 `entry.json`，`PE_init_printf(TRUE)` 和 `IOLibInit` 返回，最后可见标记在 `OSlibkernInit` 调用前。该函数是否返回、内部故障位置均未知，后续标记可能因帧缓冲翻译失效而不可见。root nub、配置返回与 BSD 入口均待核验。
- **23:52:01 原厂恢复（北京时间）。** 只读 ADB 确认 `shennong / 23116PN5BC`、Android 17 `OS4.0.2.0.XNBCNXM`、A 槽及 `sys.boot_completed=1`。
- **下一项。** 固定 XNU `d8b80295` 的 `libkern/c++/OSRuntime.cpp:137–155,480–526` 指向元类准备、构造器遍历与注册三个边界。在单次连续启动中区分这些边界，并记录 C++ runtime 的显式失败分支，保留 I/O Kit 返回至 BSD 入口的观察点。

## H3 libkern 连续启动候选（2026-12-04）

- **基线与构建（L3/L4）。** 设备提交 `1d9da9213be3af1581fe283b8ec10babd069ee25`，固定 XNU `d8b80295` 的 `libkern/c++/OSRuntime.cpp:137–155,182–245,480–526`。原候选 `61778f95` 真机到达 `OSlibkernInit` 调用前。以同一固定 Mach-O、OS4 FDT 和 UniXNU 源码运行 `build-shennong-xnu-entry.py SOURCE_MACHO --boot-bsd-entry OS4_MERGED_FDT --unixnu-source UNIXNU_SOURCE --trace-libkern OUT`，封装 profile 为 `mapped-boot-libkern`。Android v0 为 5,632,000 字节，SHA-256 `1d91bb6c714cdcc361075e46d1c0eb3195f064da5deaed1110f76dea03d216e5`。构建目录 `boot-libkern-os4-build.XFIF8Kj4` 保留命令、原始日志和回读脚本。
- **成品回读。** 两层 FV 可解，19/21 项与实测 I/O Kit 镜像一致。ADT 仅随机种子变化，装载区间与已解析的 38 个保留区无重叠，另有 17 项仍未解析。旧 I/O Kit 对照 Mach-O 逐字节复现。17 个后期标记均检查分支或被替换指令的重放。构造器的间接调用保留原始 x8 目标和返回地址。在到达 BSD 时停在函数体前。I/O Kit、平台专家匹配、BSD、UFS 和根卷待真机验收。
- **真机判读。** 第 25 行第 18–26 格沿用连续启动定义。第 25 行第 27–32 格依次是 `IOLibInit` 返回、元类锁初始化返回、`preModLoad` 返回非空、到达原生构造器调用、至少一个构造器返回、开始 `postModLoad` 注册。第 26 行第 1–3 格依次是 C++ runtime 返回成功、其显式失败的 panic 调用点、`OSlibkernInit` 返回。循环格表示至少一次，不代表全部构造器返回。帧缓冲若无法绘制，暗格不能独立定位故障。
- **临时启动边界。** 同一 BootShim、加载器、RAM 变量与存储禁用布局。仅在明确获得本镜像授权后执行一次 `adb reboot bootloader` 和一次 `fastboot boot`，保留只读 ADB 恢复核验。BSD 函数体、分区写入、切槽、刷写均不在此测试范围。

- **2026-12-04 00:24:54 真机传输（北京时间）。** Windows 暂存镜像的 SHA-256 和大小与构建记录一致。只读 ADB 确认 shennong、型号 23116PN5BC、Android 17 OS4.0.2.0.XNBCNXM、A 槽及 sys.boot_completed=1。经授权执行一次 adb reboot bootloader，退出 0。只读 Fastboot 确认 Bootloader 模式、产品、已解锁及 A 槽可启动、已标记成功。一次 fastboot boot 的下载和启动均返回 OKAY，退出 0，总耗时 0.229 秒。原始日志保存在候选目录的 fastboot-authorized-attempt.log。原图判读与恢复见下。

- **真机结果（H3/L7）。** 原图 6144 × 8192，SHA-256 EEA3F3902CD597DAAE542DCD518F84E9C092CC6D0ED2E730FE7F2B1DCDE8132B。按原图第 15–24 行逐列拟合中心，取 11 × 11 像素 RGB 中位数。第 25 行第 18–22、27–32 格绿，第 23–26 格暗；第 26 行第 1–3 格均暗。第 25 行第 32 格中心 (5535, 4925) 的中位数为 (5, 248, 2)，第 26 行前三格绿通道为 11、8、11。按镜像自己的 entry.json，IOLibInit 返回、元类锁初始化返回、preModLoad 返回非空、至少一个原生构造器返回，且到达 postModLoad 调用点。最后一格在分支之前绘制，函数体入口尚未验证。C++ runtime 成功标记、显式 panic 调用点、OSlibkernInit 返回、I/O Kit 返回和 BSD 入口均未见。帧缓冲后续可能无法绘制，内部停止点未知。
- **00:28:58 原厂恢复（北京时间）。** 只读 ADB 确认 shennong / 23116PN5BC、原厂 OS4.0.2.0.XNBCNXM、A 槽及 sys.boot_completed=1。
- **下一项。** 固定 XNU d8b80295 的 libkern/c++/OSMetaClass.cpp:818–978 包含初始化字典、查找内核 kext、两轮注册及清理。在保持原生后续路径的候选中记录这些边界和 postModLoad 返回，判断首个缺失环节。

## H3 postModLoad 连续启动候选（2026-12-04）

- **主机验证（L3/L4）。** 基线 356bb0c5fe12b037d993fd8f1ad3c788b5fd7955，固定 XNU d8b80295 的 libkern/c++/OSMetaClass.cpp:818–978 和对应 Mach-O。用 build-shennong-xnu-entry.py 的 --boot-bsd-entry OS4_MERGED_FDT --unixnu-source UNIXNU_SOURCE --trace-postmodload 构建，使用 mapped-boot-postmodload 封装。Android v0 为 5,632,000 字节，SHA-256 47a23697ac191b69e8e29d66a85c539750472d41b9c6a1bfafeaec6a5ef394fe。原始命令、标记表和验证脚本位于仓库外 boot-postmodload-os4-build.0o8kqYG5/。
- **成品回读。** 两层 FV 解包通过，19/21 项与真机 libkern 对照一致，仅替换 Mach-O 和 ADT。Mach-O 增量为 20 个插桩点、464 字节零填充区和网格清零上限。37 个连续标记的分支、恢复指令、参数和返回状态保持；ADT 仅随机种子变化，无存储或 NVRAM 控制器节点。装载区间与 38 个已解析保留区无交叠，另有 17 项未解析。
- **真机判读。** 第 26 行第 4–12 格分别覆盖函数体、句柄及成功状态、字典创建和内核 kext 查找。第 13–19 格覆盖重名扫描、注册和清理，第 20 格是调用者的错误分支。第 21–23 格覆盖 root nub 初始化成功及 ConfigureIOKit 调用与返回。第 26 行第 1–3 格仍分别表示 C++ runtime 成功、panic 调用点和 OSlibkernInit 返回。第 25 行第 23、26 格分别表示 PE_init_iokit 返回和 BSD 入口。候选在 BSD 函数体之前停住，暗格也可能因帧缓冲映射失效。先以整屏照片核对顺序，再用只读 ADB 确认原厂系统恢复。
- **实机传输（2026-12-04 01:02:45，北京时间）。** 启动前只读 ADB 确认 shennong / 23116PN5BC、原厂 Android 17 OS4.0.2.0.XNBCNXM、A 槽及 sys.boot_completed=1。Windows 端重算镜像 SHA-256 匹配。adb reboot bootloader 退出 0，Fastboot 只读确认 product=shennong、is-userspace=no、unlocked=yes。一次 fastboot boot 下载和启动均为 OKAY，退出 0，总耗时 0.266 秒。
- **实机结果（H3/L7）。** 原图 6144 × 8192，SHA-256 523b2f105270880b2d957312587d35299826b7e32d20e26a6e09f17605834130，归档在候选目录，仓库仅保存摘要。通过第 24 行各列中心定位下两行，取原图每格 11 × 11 像素 RGB 中位数。第 25 行第 18–22、27–32 格亮绿，第 23–26 格暗；第 26 行第 4–13 格亮绿，第 1–3、14–23 格暗。临界两格中心分别为 (2623, 4661) 和 (2775, 4662)，RGB 中位数分别为 (49, 253, 87) 和 (3, 16, 11)。第 13 格在 Mach-O 0xfffffff0078897bc 取锁调用返回后绘制，确认已进入重名检查路径。第二次取锁返回标记（第 14 格）、原生清理、C++ runtime 成败、I/O Kit 返回和 BSD 入口未观察到。暗格同时可能受帧缓冲影响。
- **01:11:09 原厂恢复（北京时间）。** 只读 ADB 确认 shennong / 23116PN5BC、原厂 Android 17 OS4.0.2.0.XNBCNXM、A 槽和 sys.boot_completed=1。
- **下一项。** 固定 XNU d8b80295 的 libkern/c++/OSMetaClass.cpp:871–918 与源 Mach-O 0xfffffff0078897c0–0xfffffff007889948 将两格之间划分为类名查找、重名路径、父类链、解锁和后续取锁。先核对构造器登记的元类指针和父类链是否与映像及运行地址一致，再决定候选修复。

## H3 postModLoad 重名检查候选（2026-12-04）

- **主机验证（L3/L4）。** 基线 04e9c8489649696527e942bcd33447f365ecba67，固定 XNU d8b80295 的 libkern/c++/OSMetaClass.cpp:871–918、OSDictionary.cpp:577–580 与原始 Mach-O。build-shennong-xnu-entry.py 使用 --boot-bsd-entry OS4_MERGED_FDT --unixnu-source UNIXNU_SOURCE --trace-postmodload-scan，封装 profile 为 mapped-boot-postmodload-scan。Android v0 为 5,619,712 字节，SHA-256 20441c5271d9031bbbe70b383635ff492272ff66b8af93907a9f9ee1ddca422c。命令、标记表与回读在仓库外 boot-postmodload-scan-os4-build.Lz5fO0mG/。
- **成品回读。** 两层 FV 可解，19/21 项和实测 47a23697 字节一致，BootShim、FirmwareBds 和 DarwinBoot 保持原样。八处已验证初始化指令恢复原样，新增八处标记并移动重名检查入口的标记，沿用同一 464 字节代码区。逐条核验 37 处标记的分支、重放和原生返回路径。ADT 仅随机种子变化，无存储或 NVRAM 控制器节点。装载地址范围与 38 个已解析保留区无交叠，另有 17 项未解析。到达 BSD 入口时停在函数体执行前。
- **真机判读。** 本版第 26 行第 4–7 格依次表示 postModLoad 入口、首次取锁返回、装入类指针、调用字典查找。第 8、9 格只在字典有非空匹配值或进入重名分支时点亮。第 10–13 格依次为父类链遍历前、遍历完成、第一次解锁调用与返回。第 14–23 格延续上一版注册、清理、错误返回和 I/O Kit 标记。第 25 行第 23、26 格分别为 I/O Kit 返回与 BSD 入口。第 8、9 格在无重名路径上预期为暗。
- **实机命令（2026-12-04 01:46，北京时间）。** 核对镜像 SHA-256。只读 ADB 确认单台 shennong / 23116PN5BC，原厂 Android 17 / A 槽。经授权执行 `adb reboot bootloader`，退出 0。只读 Fastboot 确认 `product=shennong`、`is-userspace=no` 与 `unlocked=yes`。01:46:20 执行 `fastboot boot shennong-unixnu-uefi-h2.img`，下载与 Booting 均为 OKAY，总耗时 0.263 秒，退出 0。命令日志保存在候选目录。
- **屏幕证据（H3/L7）。** 6144 × 8192 原图 SHA-256 `e9516e4a10c417530f7b4a220e9b4b693e684e5bb26dc436d323be84c50a0542`，存于仓库外。以第 24 行的 32 个格中心和各列行距定位后，取原图每格 11 × 11 像素 RGB 中位数。第 25 行第 1–11、18–22、27–32 格亮绿。第 26 行第 4–7、10–11 格亮绿，第 1–3、8–9、12–23 格暗。第 11 格中心 (2138, 4942) 中位数为 (10, 253, 108)，第 12 格中心 (2286, 4936) 为 (9, 23, 10)。第 10–11 格证明至少一次无匹配字典查找返回且父类链遍历完成。循环重复使用标记，不能据此推定所有类均已遍历。第 12 格为解锁调用点，未观察到。后继类注册、I/O Kit 返回和 BSD 入口未观察到。帧缓冲后续可能无法绘制，具体停点 UNKNOWN。
- **原厂恢复。** 01:52:40 只读 ADB 确认 shennong / 23116PN5BC、原厂 Android 17 OS4.0.2.0.XNBCNXM、A 槽和 sys.boot_completed=1。
- **下一项。** 固定 XNU 的 OSMetaClass.cpp:879–908 及实测 Mach-O 区分最深层级写入、循环回边、后继类指针读取与首次解锁。按累计迭代数区分最后一次完成的操作，并继续保留到 BSD 入口的原生路径。

## H3 postModLoad 逐次扫描候选（2026-12-04）

- **构建（L3/L4）。** 基线 `8dac6986e715dfb113d50ae3ef0ee653a6f6a5b3`。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `libkern/c++/OSMetaClass.cpp:879–918` 和原始 Mach-O 反汇编提供循环索引、读写及分支依据。`scripts/build-shennong-xnu-entry.py` 使用 `--boot-bsd-entry OS4_MERGED_FDT --unixnu-source UNIXNU_SOURCE --trace-postmodload-iterations`，由 `scripts/build-shennong-uefi-h1.py --board-bds --h2-native-entry mapped-boot-postmodload-iterations` 封装。Mach-O SHA-256 `7e9a89886d63552cc0661133d08fbd1842dc798a1455311c0e5c070c9f533553`，Android v0 为 5,632,000 字节，SHA-256 `1825b2378ec68836d65e8c09ba8ee853ddc3092ef93012dc020527e33d20b2f9`。仓库外 `boot-postmodload-iterations-os4-build.gHsGTHWF/` 保存封装参数、回读脚本和日志。首轮链接产物的 ZALLOC 插桩区超限，索引计算移至元类插桩区后构建通过。
- **成品回读。** 两层 FV 解码通过。与实测 `20441c52` 对比，BootShim、FirmwareBds、DarwinBoot 与内层 19/21 项字节一致。ADT 仅随机种子变化，沿用 RAM NVRAM 且无存储控制器节点。逐条验证 36 个连续启动标记的分支与原生指令重放。三个移位后的 ZALLOC 调用仍到达原目标。1,216 和 464 字节两段插桩均在原分配区间内，剩余 Mach-O 字节变化仅限已审查的挂点。装载范围 `[0xa8080000, 0xafed0000)` 与 38 个已解析保留区无交叠，17 项未解析。新增路径的写入目标为 RAM 中的栈、经过翻译校验的帧缓冲和原生深度字段。候选在 BSD 函数体执行前停止。
- **照片判读。** 第 27、28 行各有四组，对应索引 0–3、4–7。每行四组首格为第 1、9、17、25 格。第 29 行第 1–5 格归并索引 8 及以上。每组前五格依次为数组读取前、类指针已读出、父类链已结束、可选最大深度写入前、索引递增前。第四格可因无需提高最大值而保持暗色。第五格证明已通过本次更新判断，下一组首格证明下一次迭代开始。第 26 行第 8 格会在扫描结束路径上点亮（也包括零元素情形），第 12、13 格为第一次解锁调用与返回，第 14–19 格覆盖注册与清理。第 25 行第 23、26 格为 I/O Kit 返回和 BSD 入口。暗格只记录未观察到。
- **实机传输（2026-12-04 02:26:33，北京时间）。** Windows 复算镜像 SHA-256 匹配。启动前只读 ADB 确认 shennong / 23116PN5BC、原厂 Android 17 OS4.0.2.0.XNBCNXM、A 槽及 sys.boot_completed=1。经本次授权执行 adb reboot bootloader，退出 0。只读 Fastboot 确认 product=shennong、is-userspace=no、unlocked=yes 与 current-slot=a。fastboot boot 下载与 Booting 均为 OKAY，退出 0，总耗时 0.266 秒。原始命令日志保存在候选目录。
- **真机结果（H3/L7）。** 原图 6144 × 8192，SHA-256 `9ad5df4888e8f692cec543972435fbd94ba175f12676dd21263d45313521a185`，原件保存在仓库外候选目录。以第 24 行绿色格逐列校正位置，取每格中心 11 × 11 像素的 RGB 中位数，与本镜像的 `native/entry.json` 对照。第 25 行第 1–11、18–22、27–32 格亮绿，第 23、26 格暗；第 26 行全暗。

  | 行 | 实测（G 为亮绿，点为暗格） |
  | --- | --- |
  | 27 | `GGGGG...GGG.G...GGGGG...GGG.G...` |
  | 28 | `GGG.G...GGG.G...GGG.G...GG......` |
  | 29 | 第 1–5 格亮绿，其余暗 |

  索引 0–6 均显示递增前标记。索引 7 仅显示前两格，但第 29 行证明扫描随后进入索引 8 或更高，且至少一次到达递增前。第 29 行的五格可能由不同迭代绘制。最高索引及最后一次迭代的停止点为 UNKNOWN。
- **待验证。** 扫描退出、首次解锁、类注册、I/O Kit 返回与 BSD 入口均未见标记。本次启动后的只读查询未枚举到就绪的 ADB 设备，原厂恢复待确认。下一轮主机工作评估用同一候选显示原生索引与元素总数，并保留 I/O Kit 返回及 BSD 入口标记。

## H3 postModLoad 数值候选（2026-12-04）

- **构建（L3/L4）。** 设备基线 `b3e4e886edd572764b1c7c48df1f1793d6747ec1`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `libkern/c++/OSMetaClass.cpp:879–918` 和原始 Mach-O 反汇编。对同一原版 Mach-O 和 Android 17 合并 FDT 使用 `--boot-bsd-entry OS4_MERGED_FDT --unixnu-source UNIXNU_SOURCE --trace-postmodload-values`，以 `mapped-boot-postmodload-values` 封装。Mach-O SHA-256 `25c2e96987d69c3624dc10feb48005887ced45c65b8dd60590722b34db856aa5`。Android v0 为 5,632,000 字节，SHA-256 `dd220d399eb8deaeb5d3080a18ab17c99ea44f58277c8abce2634007dc603916`。仓库外 `boot-postmodload-values-os4-build.Ku0feUxW/` 保存构建参数、回读脚本和日志。
- **成品回读。** 相比实测 `1825b237`，两层 FV 可解码，BootShim、FirmwareBds、DarwinBoot 与内层 19/21 项字节一致。其余为 Mach-O 和 ADT，后者仅随机种子变化，沿用 RAM NVRAM 且无存储控制器节点。32 个分支挂点、原生指令重放和 1,220 / 448 字节插桩区均通过回读。数据绘制复用原有帧缓冲逐页写权限和物理地址检查。装载范围不变，38 个已解析保留区无交叠，17 项未解析。首次验证脚本误要求三条翻译失败分支的指令字保持不变，随后核对了重定位后的实际目标。镜像未改动。
- **取证。** 第 27 行第 1–3 格依次是初始非零计数（原生 `w9`）、最近显示的数组读取前索引和最近显示的递增前索引（原生 `x25`）。每格上半部为高 16 位、下半部为低 16 位，从左到右最高位在前，绿为 0、黄为 1，暗格代表未观察到。每半部有四条重复像素行，可用于发现绘制不完整。若颜色无法解码或重复行不一致，数值记 UNKNOWN。数值表示最后一次成功绘制时所见的寄存器值。第 26 行第 8、12、13 格保留扫描退出、首次解锁调用与返回，第 25 行第 23、26 格保留 I/O Kit 返回和 BSD 入口。候选在 BSD 函数体前停止。
- **测试范围。** 此哈希仅有主机回读。后续含相同数值格、可执行 BSD 函数体的候选见下。

## H3 连续内核 BSD 候选（2026-12-04）

- **构建（L3/L4）。** 设备基线 `b3e4e886edd572764b1c7c48df1f1793d6747ec1`，固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。对同一源码构建 ARM64 Mach-O 使用 `--boot-bsd-entry OS4_MERGED_FDT --unixnu-source UNIXNU_SOURCE --trace-postmodload-values --run-bsd`，以 `mapped-boot-bsd-init` 封装。Mach-O SHA-256 `da16ac78660054a285322390597ffb59f1cbe66f5cfa9f7ee22f41ec89dd98fb`。Android v0 为 5,632,000 字节，SHA-256 `6b81ea7d2d4bbfcce797640b0e85d7f30984e135f885ebd17e941a19e99dcdef`。仓库外 `boot-bsd-init-os4-build.1Nfgd6Ua/` 留存参数、回读脚本、产物和证据。
- **成品回读。** 两层 FV 及 32 个晚期挂点通过。BootShim、FirmwareBds、DarwinBoot 与内层 19/21 项和对照字节相同。ADT 仅随机种子变化，沿用 RAM NVRAM，存储控制器未启用。装载范围不变，38 个已解析保留区无交叠，17 项未解析。重放原生 `bsd_init` 序言并允许函数体继续，保留 `vfsinit` 返回标记，在 `IOFindBSDRoot` 及 `vfs_mountroot` 调用点设停点。数值对照 Mach-O 可按原哈希重建，主机配置与 27 项单测通过。
- **真机（H3/L7 检查点）。** 北京时间 16:36:53，授权的 `fastboot boot` 下载及启动均 OKAY，退出 0。试前 `shennong / 23116PN5BC`，Android 17 `OS4.0.2.0.XNBCNXM`，B 槽。Bootloader Fastboot 确认 `unlocked=yes`，B 槽可启动且标为成功。主机前置检查首次误解析带槽后缀的变量名，未发送启动命令。修正后在同一 Bootloader 会话中发送一次。16:42 只读 ADB 验证同版本、B 槽、`sys.boot_completed=1`。
- **屏幕证据。** 归档 6144 × 8192 原图，SHA-256 `83d360fed69d14a319af37cfc179ee179fc896d358b8a6fa45ce02558a22d0b4`。每列按前 24 行中心与末段行距定位后取 9 × 9 像素 RGB 中位数。第 25 行第 1–11、18–22、27–32 格亮绿（绿通道 240–255），第 23、26 格暗（15、20）。第 26 行全部暗（13–22）。第 27 行第 1–3 格有数值图案。按该镜像 `native/entry.json` 与 `verification.log`，确认原生计数非零、进入类指针读取前，并至少一次到达递增前。三个格子的低位有色串扰，精确值记 UNKNOWN。扫描退出、首次解锁、类注册、I/O Kit 返回、BSD 入口和 `vfsinit` 返回都未观察到。暗格本身无法区分执行未到达与绘制失败。
- **下一项。** 依据固定 XNU 的 `libkern/c++/OSMetaClass.cpp:879–918` 和同版 Mach-O，定位扫描中数组读取、字典查找、父类链的故障候选。在同一连续内核中保留 BSD 与存储停点，UFS、根卷及 iOS 27 用户态待实机验收。

## H3 连续内核异常取证候选（2026-12-04）

- **依据。** `6b81ea7d` 的第 27 行证明元类扫描推进过，暗格无法区分异常、无进展循环与帧缓冲丢失。固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 的 `libkern/c++/OSMetaClass.cpp:878–918` 及同版 Mach-O 把扫描范围缩到类指针读取、字典查找、父类遍历和解锁前。主机没有证据支持跳过类或替换查找逻辑。
- **构建和回读（L3/L4）。** 基于 `5bad3a8d7c2ce617e60a949577ec19ac8e697320`，以 `--boot-bsd-entry OS4_MERGED_FDT --unixnu-source UNIXNU_SOURCE --trace-boot-failure --run-bsd` 构建并以 `mapped-boot-failure` 封装。Android v0 为 5,627,904 字节，SHA-256 `790f393a8019dc92662a9771992d532b2065e0082b07414579aa74ee1f9ba70b`。Mach-O SHA-256 `90966019c68aee57108b8f29c4b1d45b8170abc2e5d885515b87c8df0bcc97d0`。仓库外 `boot-failure-os4-build.2idryq5F/` 保存命令和回读结果。回读确认两层 FV 可解，BootShim、FirmwareBds、DarwinBoot 与内层 19/21 项沿用对照。ADT 仅随机种子变化，沿用 RAM NVRAM，存储控制器未启用。装载范围与 38 个已解析保留区无交叠，17 项未解析。旧版 Mach-O 通过字节级重建比对。
- **改动范围。** 恢复五处原生指令，其中三处取消计数与逐次循环绘制。固定 Mach-O 的 `_fleh_synchronous` 与 `_panic` 首条指令由短挂点重放，随后回到原生处理路径。保留原生 BSD 序言、`vfsinit` 返回标记与两处根 I/O 停点。首次插桩超出 472 字节预留区，移除冗余标记及无效寄存器复制后，实际为 452 字节。所有新格都由现有路径初始化为黑色。
- **判读。** 第 26 行第 25、26 格分别为同步异常入口与 panic 入口。第 27 行第 2–5 格依次为 `ESR_EL1`、`ELR_EL1` 低 32 位、`FAR_EL1` 低 32 位和 panic 入口 LR 低 32 位。数值格上半部为高 16 位，从左到右最高位在前，青为 0、黄为 1。对应入口可以多次执行，画面只提供成功绘出的值。暗格不排除故障。旧第 25 行第 23、26 格仍为 I/O Kit 返回与 BSD 入口。第 26 行第 22–24 格仍为 `vfsinit` 返回、根设备查找前及挂载前。
- **真机（H3/L7 检查点）。** 北京时间 2026-12-04 17:24:05，一次获批的 `adb reboot bootloader` 和 `fastboot boot`。Bootloader Fastboot 确认 `product=shennong`、`is-userspace=no`、`unlocked=yes`、`current-slot=b`、`slot-unbootable:b=no`。校验后的 5496 KiB 镜像下载和启动分别为 OKAY，退出 0。17:36:35 只读 ADB 确认恢复 Android 17 `OS4.0.2.0.XNBCNXM`、B 槽，`sys.boot_completed=1`。
- **两张原图。** 全景 SHA-256 `29157b213e62aacf19335de0d9c61ff1a3fb3e161f27f18ab315bf9ecda75666`，近照 SHA-256 `41c4c2af495b025cbd5b45fe95eee43869efe7fe9f20ef2cd7fd9c509f019b36`，均为 6144 × 8192，存于仓库外构建目录。用前 24 行定位，按 9 × 9 像素 RGB 中位数检查中心。第 26 行第 25、26 格的绿通道分别为 253、254，确认同步异常和 panic 入口均执行。第 25 行第 23、26 格与第 26 行第 22–24 格的绿通道为 8–26，I/O Kit 返回、BSD 入口、`vfsinit` 返回及根 I/O 停点均未观察到。
- **数值判读。** 第 27 行第 2 格在两张照片的上下半部均解为全青，屏显值为 `0x00000000`，首故障 ESR 仍为 UNKNOWN。第 3–5 格有色串扰，精确值为 UNKNOWN。近照第 5 格按原版 Mach-O 直接调用点做加权位匹配，首选为 `0x079e108c`。同版 `llvm-objdump` 在 `0xfffffff0079e1088` 显示 `panic_with_thread_kernel_state` 调用 `_panic`，该匹配记为线索。现有挂点在绘制后读活跃异常寄存器，并允许后续异常覆盖，因此无法用屏显断定第一次异常类型或 PC。
- **下一项。** 从 XNU 初始保存帧读取一次性的首故障 ESR、PC、LR 与 FAR，用较大字号输出。保留 I/O Kit 到 BSD 的连续路径和根 I/O 停点，依据原生故障指令修复。

## H3 原生 fatal 异常帧候选（2026-12-04）

- **XNU 输入来源。** 2026-11-28 在本地 WSL 按 iPadOS 17.7.11（21H461）对照 Profile，从固定 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f` 构建。历史目录 `l3-xnu-2026-11-28.T1xcA3sN/installer.5qAd8RCW/` 的 `build-kernel-with-armcpu.sh:41` 执行 `unixnu build kernel -D DEVICE_REPO --out OUT --config EMPTY_LOCAL --local-module driver:ArmCpu=ARMCPU_SOURCE --skip-prelink -j 7`。`unixnu/build-kernel-armcpu.log:26–29` 与退出码 0 对应。工具链记录为 Clang 24.0.0git（`58c46bae21181fb4240cf964461bea738d96d50e`）与 ld64 956.6。构建树原始 Mach-O、发布目录的 `kernel.macho` 和本轮使用的 QEMU 暂存副本均复算为 `9a721bf61a69866fbebe163429f8c49c999f1603cc9d3f370553420f471c02d1`，18,263,320 字节。构建清单标明 `native-only`、`prelink_skipped=true`、`kernelcache_kexts_added=false`。上一轮 `790f393a` 与本轮 `0d1c4b69` 的 `native/entry.json` 都记录这个原始输入哈希。两轮在 WSL 复用该输入插桩并重新封装，仍以单启动核和根 I/O 前停点进行诊断。
- **Fastboot 包体积。** 从 5,632,000 字节 Android v0 文件回读出 4,385,541 字节 gzip 流和 1,238,281 字节 FDT，无 ramdisk 或 second 项。gzip 展开后与 132,448,256 字节 `Image` 逐字节一致（SHA-256 `5d6c1838a1a0726ec9af8398dd0b67ebbf5a065bc8ea710ecb11cf0725a48763`）。展开布局含 65,536 字节前导区、8,388,608 字节固件区以及 123,994,112 字节尾部零填充。固件内层 LZMA 解压后取出的插桩 Mach-O 为 18,263,320 字节。
- **GitHub macOS 构建。** 独立的 iPhone ARM64e 源码构建 [Actions 46163995523](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46163995523) 已通过，GitHub API 返回无上传 artifacts。运行对应 `3c979a4878b6c29cd9a4c2177c79fa6c0048f1d0`。它与本轮加载的 WSL ARM64 输入哈希不同。macOS 主机检查与 [Actions 46271398213](https://github.com/YX2748198202-lab/UniXNU-shennong/actions/runs/46271398213) 的 `package.sh --no-deps --check` 预检分别通过。正式 iPhone iOS 27 可启动交付及原生用户态仍未验收。

- **依据。** 790f393a 的照片确认异常与 panic 入口；窄色格与活跃寄存器不能可靠提供首故障。同版 Mach-O 的 panic_with_thread_kernel_state 使用原生原子交换记录首个 fatal 保存帧。已核对 0xfffffff0079e0f0c–0xfffffff0079e0f28 的 flavor 和交换指令，以及 0xfffffff0079e0f40、0xfffffff0079e101c–0xfffffff0079e1028 的 PC、LR、FAR、ESR 读取。补丁作用点仅在原生交换成功后；重试、非 ARM64 保存帧和已登记过的路径走原生处理，不写入保存帧。
- **主机构建（L3/L4）。** 基于 f00c2a17e219fc5a3981346c06b1d83cd0dcfe63。使用 build-shennong-xnu-entry.py SOURCE_MACHO --boot-bsd-entry OS4_MERGED_FDT --unixnu-source UNIXNU_SOURCE --trace-panic-frame --run-bsd OUT，再以 mapped-panic-frame 封装。Android v0 为 5,632,000 字节，SHA-256 0d1c4b691ebcdf2249472d5d68a96426bd48d86623d215f525ea901890c460c1；Mach-O SHA-256 15c19a2bf92c796ff36363c8dd745fc0e15d4a5959bef4710bb0dd824c24e535。仓库外 boot-panic-frame-os4-build.HRdEUonM/ 保存封装参数、反汇编和回读日志。初版条件分支超出 ARM64 范围，已改为局部条件分支加远跳；不保留失败方式。两层 FV 可解，BootShim、BDS、DarwinBoot 与内层 19/21 项沿用对照，ADT 仅随机种子变化。38 项已解析保留区与装载范围不交叠，17 项未解析。回读确认原生重试与恢复目标、八个 32 位字的快照、帧缓冲逐页检查、27 处连续挂点与根设备查找及挂载停点。RAM NVRAM 保持不变、存储控制器未启用；已实测 790f393a 的 Mach-O 可逐字节复建。
- **真机命令。** 北京时间 2026-12-04 23:14:42，`adb reboot bootloader` 退出 0。只读 Fastboot 核对 `product=shennong`、`is-userspace=no`、`unlocked=yes`、`current-slot=b`。23:14:51，`fastboot boot shennong-unixnu-uefi-h2.img` 的下载及启动均返回 OKAY，退出 0。23:18:16 通过只读 ADB 核对同一机型、原厂 Android 17 `OS4.0.2.0.XNBCNXM`、B 槽及 `sys.boot_completed=1`。
- **原图读回（H3/L7）。** 6144 × 8192 原图与 RGB 采样结果留在仓库外。以第 27–34 行的 8 个色格带逐列定位中心，每格取 25 点交叉确认。每行 32 位，青=0、黄=1，最高位在左。八个 32 位字依次为 `96000006 fffffff0 0788983c fffffff0 07889814 fffffff0 06ae52e0 0707f201`。第 25 行第 18–22、27–32 格绿，第 23–26 格暗，第 26 行全暗。照片确认进入 I/O Kit 和 `postModLoad`。I/O Kit 返回、BSD 入口、根设备查找前与挂载前标记均未观察到。
- **故障定位。** `ESR=0x96000006`，按固定 XNU `osfmk/arm64/proc_reg.h:1771,1816,1922–1923` 解为当前 EL 的第 2 级读转换故障。`PC=0xfffffff00788983c` 对应实测 Mach-O 的 `ldr x24, [x24, #0x10]`，即 `libkern/c++/OSMetaClass.cpp:900–903` 的父类链遍历。`LR=0xfffffff007889814` 是此前字典虚函数调用的返回点。`FAR=0xfffffff006ae52e0` 减去指令偏移 `0x10` 等于同版 Mach-O 的绝对符号 `IOAESAccelerator::gMetaClass=0xfffffff006ae52d0`。`llvm-nm -A` 在 `libSoftwareAES.a` 中确认 `NativeAES.o` 引用该符号，由 `original-bindings.o` 提供原厂固定地址。该地址不在本次 Mach-O 的任何非空 segment 内。`--skip-prelink` 留下空的 prelink segments，故本轮镜像缺少 SoftwareAES 所依赖的原厂父类对象。原因指针只采到低 32 位，保留原始值，未推定完整地址。
- **下一次构建的验收。** 使用 `CONFIG_XNU_NATIVE_AES=n` 取消 SoftwareAES 的强制链接，`CONFIG_XNU_CRYPTO_BOOTSTRAP="source"` 走源码 CoreCrypto 初始化，保留原有检查。回读确认链接结果没有该外部父类引用，按新 Mach-O 重新定位诊断挂点，并检查原生启动与根 I/O 前停止点。正式 iPhone iOS 27 配置另行持有其目标版本与证据。

### 21H461 ARM64 源码内核与 CoreCrypto 封印（2026-12-05）

固定上游 `e7bddb9a7eecdcf81f36da9fa38bd9d4d3f155c2` 与 XNU `d8b80295118ef25ac3a784134bcf95cd8e88109f`。隔离 WSL 工具链来自 11 月 28 日的 L3 构建，复用既有对象与 ArmCpu 本地模块。以 `unixnu build kernel -D DEVICE --out OUT --config LOCAL --local-module driver:ArmCpu=ARMCPU --skip-prelink -j 7` 重编并链接，退出 0。专用的 OS 日志补丁与原成功清单的 SHA-256 一致，保留两项 XnuPrelink 补丁。隔离挂载须包含已固定的离线公共头文件。仓库中的 `unixnu defconfig shennong_source_defconfig` 解析出的键值与实际构建配置逐项一致。

导出的 native-only Mach-O 为 `75a065da1fb0ce1b4fa0f57905e0cc9451923d84e8e8ba671f222ae4bab03643`。上游对同目录的 `mach.development.bcm2837.unstripped` 执行封印，成品为 `a24a890d679c4c428b1401ee6de08dd77f27c8009a1cc076ddf4d7a8301da113`。运行 `python3 scripts/check-shennong-source-xnu.py SEALED LINKARCHIVES`，独立核对源码 POST HMAC、源码提供者符号和链接归档。用未封印的导出副本运行相同检查会按预期失败。实机 POST、I/O Kit 返回和 BSD 入口仍待验证。

### 板级源码内核首次 RAM 启动（2026-12-05）

源码 CoreCrypto 节点经 PR #61 合入，已核验远端 main 为 `c4a4b40b648a8f5b83cc4cfe8be74b47ebcdea49`。板级变体的复现步骤是在隔离设备副本中选择 `shennong_source_defconfig`，在设备层 `patches/xnu/series` 末尾追加 `source-boot-21H461.patch`，再按上一节命令编译。补丁将 DarwinBoot 的 EL1 交接和实际分配边界写入 XNU 源码，并在 `bsd_init` 函数入口通过 `vcputc` 输出后停在 WFE。上游 POST 封印成品为 18,551,896 字节，SHA-256 `6f81c0440bc8c5a20bc555135338f93428aaf10d8808602fef011d1ee0efcadb`。反汇编回读确认 LC_UNIXTHREAD 入口经新适配分支到 `_start_first_cpu`，BSD 入口打印 26 字节后自循环。

以 `build-shennong-uefi-h1.py --board-bds --h2-inputs DARWINBOOT SEALED ADT --h2-native-entry source-kernel-21h461` 封装。Android v0 长 5,705,728 字节，SHA-256 `8332c28f0827cc9f3902adbc58b45bb2fe2b94a7da268079d9f5e3f28b095a58`。回读两层 FV，内核和 ADT 与输入字节相同，其余 19 个内层文件及 BootShim 与 `0d1c4b69` 相同。镜像范围避开 38 项已解析保留区，另有 17 项未解析。

12 月 5 日 00:40:43，已核对 shennong、OS4.0.2.0.XNBCNXM、槽 B，执行授权的 `adb reboot bootloader` 和 `fastboot boot`，传输与启动返回 OKAY，退出 0。照片 SHA-256 `16853e232780614a6c693df4e5c2d3ff23e05e1a07ca86ca16af0e5d44bb1b31`。黄色来自 DarwinBoot 缓存维护后、向内核分支前的绘制。画面可见绿底黄带，BSD 文字未观察到。当前板级候选的最深可见位置为 DarwinBoot。进一步执行的范围未知。首要源码差异为原先的架构计数器时基适配和视频控制台启用条件，分别见 XNU `pexpert/arm/pe_identify_machine.c` 和 `osfmk/console/video_console.c:1228–1248`。

2026-12-05 已核验 PR #62 的 `089d089cfab4b6709cd4574229b2382583d5ba5c` 已纳入 GitHub main `1118c79b0207fea37536433231d2c146a5cfc7f5`。设备恢复后 ADB 读取 `OS4.0.2.0.XNBCNXM`、`_b`、`sys.boot_completed=1`。

下一候选在相同隔离设备副本的设备层 series 中，紧随上版板级补丁追加 `source-clock-console-21H461.patch`，选择 `source-kernel-clock-console` 封装。原加载器 `BootVideo.h:31` 提供图形模式，XNU `video_console.c:1235` 要求控制台已初始化并已启用才显示文字。新代码在 `PE_create_console` 前选择文字模式，并使用本启动核实际 CNTFRQ 作为时基。18,551,896 字节的封印内核 SHA-256 `1687e2f9f5cf3c769a11eba0b182ef8efaf1d0433d97c262b5e91f43a4972d47`。Android v0 SHA-256 `5726e3d48022d262f92bea8eca33331c6e5cf93eba76ec9918c9ed54f28e29a2`，5,709,824 字节。内核及 ADT 回读一致，BSD 入口文字输出和 WFE 停点反汇编通过。

### 关闭非本机 panic 日志地址（2026-12-05，北京时间）

- **实机（基线 1118c79b）。** 00:53:42，核对单台 shennong 后执行已授权的 `adb reboot bootloader`、`fastboot boot`；`5726e3d4` 下载和启动各返回 OKAY，退出 0。操作者称与上版相同，无本次照片或 BSD 文字证据。后续只读 ADB 确认 OS4.0.2.0.XNBCNXM、槽 B、启动完成。不把上一版的照片计为本次证据；最深内核位置仍未知。
- **代码问题，与实机故障归因分开。** 已封印 Mach-O `1687e2f9` 的 `_PE_create_console` 在视频初始化前映射固定区域，读取并可能清零。地址与长度来自构建树的 `pexpert/pexpert/arm64/BCM2837.h:68–69`，不是 shennong 的硬件数据。历史插桩内核绕开了它，源码重编版没有继承那个改动。未确认本次真机是否执行了该访问。两个旧源码内核封装模式均已拒用。
- **单变量修复（L3/L4）。** 在前述板级源码 series 与时钟/文字补丁不变时开启 `CONFIG_XNU_DT_PANIC_REGION=y`，由固定上游 `scripts/build-xnu-4k-baseline.sh:551–556` 传给 pe_init.o；用同一 WSL 构建命令重新链接。POST 验证通过：18,551,896 字节的封印内核 `02c9e6479f98a675bdb91ba903932e39a70c86e2fa342870dff89f55ec7e94de`。以 `--h2-native-entry source-kernel-dt-panic` 封装，Android v0 为 5,705,728 字节，SHA-256 `781989ae50100e70d1c8be57d551fca5c38cac689627f8530dea82ac86e37c65`。
- **回读。** `llvm-objdump -d --disassemble-symbols=_PE_create_console` 与 Mach-O 字符串交叉核对，首个调用查找 `pram`，查找失败的分支越过映射与清零、进入视频路径；当前封装 ADT 不含该节点。旧二进制作为反例未通过同一检查。原始 BSD 入口打印及 WFE 停点保持。由成品解出两层 FV，和实测候选比对只有内核改变，ADT、其余 19 个内层文件与 BootShim 不变。38 个已解析 FDT 保留项无交叠，17 个仍未解析。
- **验收信号。** 屏幕文字 `SHENNONG XNU BSD ENTRY`。实机结果见下一节。
- **交付核验。** PR #63 的 9dfbd20d4362d5ebaa9573df0002100b7f611ee3 已纳入远端 main 29514af5027ee72f054bb20cad6931fbcb579c6f；核对祖先关系与交付文件无差异。Porting Record、Ubuntu/macOS 主机配置 CI 通过。板级内核本身由 WSL 固定工具链构建。

### 源码 XNU 入口定位（2026-12-06，北京时间）

- **实机结果（基线 `29514af5027ee72f054bb20cad6931fbcb579c6f`）。** 01:24:33 授权的 `adb reboot bootloader` 退出 0。01:24:42 对 `781989ae` 执行 `fastboot boot`，下载和启动均返回 OKAY，退出 0，总耗时 0.234 秒。操作者只看到绿底黄带，最深可见位置是 DarwinBoot 跳入内核前。BSD 入口和静默停机的具体位置未知。01:27:21 只读 ADB 确认 shennong、OS4.0.2.0.XNBCNXM、槽 B、`sys.boot_completed=1`。
- **新候选（L3/L4）。** 在 `shennong_source_defconfig` 和已有板级与时钟控制台补丁后追加 `source-entry-markers-21H461.patch`，按前述命令重编，检查链接归档与 POST 封印，再以 `--h2-native-entry source-kernel-entry-markers` 封装。18,551,896 字节 Mach-O SHA-256 为 `10692f65c817407badb9d050f68f78ca03fe52c31ffe074deae6fc650974e928`。Android v0 为 5,713,920 字节，SHA-256 为 `298e6cee8989513e9966c8606ea45febee7f2830777b1b29901c2367c9b56ca6`。两层 FV 回读与 `781989ae` 比对只有内核改变，ADT、DarwinBoot、其余固件模块和 BootShim 匹配。38 个已解析 FDT 保留项无交叠，17 项仍未解析。
- **标记约定。** 固定 DarwinBoot 成品的 `Entry.S` 对 GOP 基址和跨度验证后才传递 x12。其黄色写入为帧缓冲偏移 288000 至 576000（右端不含），数据来自 `DarwinBoot.efi` 的 0x1050–0x1068 与 0x10d8–0x10f8 反汇编。内核在其中取偏移 0x50000–0x60000（右端不含）的 64 KiB，逐页核对可写同址翻译。**青色**表示进入源码内核，**品红**表示通过交接范围与同址检查、即将切换 SCTLR，**白色**表示切换完成且 boot_args 通过，下一条分支进入 `start_first_cpu`。GOP 预检失败也会使色带保持黄色。BSD 入口继续使用 `SHENNONG XNU BSD ENTRY` 和 WFE 停点。
- **实机结果（H3/L7，基线 `fa715568ad9e1b2f7ac19bcd625fdd49c857ddf2`）。** 01:35:56 授权的 `adb reboot bootloader` 退出 0。只读核对 Fastboot product 为 `shennong`、`is-userspace=no`、`unlocked=yes`、槽 B。01:36:05 对 `298e6cee` 执行 `fastboot boot shennong-unixnu-uefi-h2.img`，下载和启动均返回 OKAY，退出 0，总耗时 0.232 秒。操作者报告“黄带里有白色”。成品的白色绘制位于关闭加载器 MMU 和 `boot_args` 检查之后，回跳后的下一条分支指向 `start_first_cpu`。记录来源为操作者目视反馈。该函数内的执行进度、BSD 文字及首故障指令仍未核验。01:40:27 只读 ADB 确认 `shennong / 23116PN5BC`、Android 17 `OS4.0.2.0.XNBCNXM`、B 槽、`sys.boot_completed=1`。
- **下一步。** 在同一源码内核路径上核对启动核的初始页表、MMU 开启与高虚址 `arm_init` 入口。BSD 入口仍待验收。
- **交付核验。** PR #64 的提交 `0a54583daa6a0d936d762346c932906777c8c573` 已纳入远端 `main` 的 `fa715568ad9e1b2f7ac19bcd625fdd49c857ddf2`。交付文件逐字节一致，Porting Record 与 Ubuntu、macOS 主机检查通过。

- **交付核验** [PR #65](https://github.com/YX2748198202-lab/UniXNU-shennong/pull/65) 已将 `90a5b43559615b5def61e28be3bef45d92bc6f81` 合入远端 `main` `09df8318966f20739fd1e1edc56aef6bc35984aa`。Porting Record、Ubuntu 与 macOS 主机检查通过。

### 源码 XNU 启动页表与 GOP 交接候选（2026-12-06，北京时间）

- **代码依据。** DarwinBoot 的 `DarwinBootPkg/Driver/BootVideo.h:30` 将 GOP 物理基址交给 XNU。固定 XNU 的 `osfmk/console/video_console.c:2840–2881` 在 VM 已初始化时要求地址低位为 1 才创建 I/O 映射，映射前清除标志位。本次在 `PE_create_console` 前给非零 GOP 基址设置此标志。此前实机画面无法确定是否已执行到控制台初始化，首故障位置仍未知。
- **构建与回读（L3/L4，基线 `09df8318966f20739fd1e1edc56aef6bc35984aa`）。** 在隔离设备副本的 21H461 源码构建中，按上一节已有顺序载入三个设备补丁，再在 series 尾部追加 `source-bootstrap-console-21H461.patch`。沿用 WSL 构建命令和 Android 17 的固定 FDT、ADT、DarwinBoot 输入。用 `scripts/check-shennong-source-xnu.py SEALED LINKARCHIVES` 核验最终链接与 POST HMAC，再选 `--h2-native-entry source-kernel-bootstrap-console` 封装。封印 Mach-O 为 18,551,896 字节，SHA-256 `4a630a5cf87906b5e2056d7654671d67132d9327f6a32a881cbfbeff5d58d867`。Android v0 为 5,709,824 字节，SHA-256 `e5a45729e3dfd74eba3b261fa5c18fe37fa977940e86b593763782c2a6d134ee`。两层 FV 回读确认内核字节匹配，与 `298e6cee` 比对其余 20 个 FFS 条目、BootShim 和 Image 范围不变。38 个已解析 FDT 保留项无交叠，17 项未解析。28 项主机测试通过。构建器 `--skip-prelink` 的 native-only 导出件独立校验时报 POST HMAC 不匹配。已改用链接目录中通过校验的 `mach.development.bcm2837.unstripped` 封装。
- **实机判读。** 仅在交接时逐页核验后的 64 KiB GOP 范围内写入三个 8 KiB 小色带。白色与上版含义一致。其上方依次为橙、青、绿，分别表示低异常向量设置后、原生启动页表建好后、写入启用内核 MMU 的 SCTLR 前。色带在 MMU 开启前写入。之后继续走原生启动。若到达 BSD 入口，目标文字为 `SHENNONG XNU BSD ENTRY`，随后执行 WFE 停点。

- **实机传输。** 01:59:10，授权的 `adb reboot bootloader` 退出 0。01:59:18 只读核对 `product=shennong`、`is-userspace=no`、`unlocked=yes` 和 B 槽。随后 `fastboot boot shennong-unixnu-uefi-h2.img` 的下载和启动均返回 OKAY，退出 0，总耗时 0.273 秒。操作者确认白带可见，其余细色带无法判读。白带对应加载器 MMU 关闭后的 `boot_args` 检查通过。低 VBAR、页表完成、内核 MMU 与 BSD 入口仍待确认。后续 ADB `get-state` 退出 1，原厂恢复未核验。8 KiB 在 5760 字节步幅下约 1.42 行，下一次改为每个标记占连续十个完整扫描行。

### 源码 XNU 全宽色带候选（2026-12-06，北京时间）

- **范围（L3/L4）。** 在 `e5a45729` 的四个隔离设备补丁后追加 `source-bootstrap-wide-21H461.patch`。保持 21H461 ARM64 源码内核、原生启动路径及 `bsd_init` 入口的 `SHENNONG XNU BSD ENTRY` 文字与 WFE 停点。只读 FV、RAM 变量和禁用存储的 ADT 继承自上版。新增写入限于保留的 GOP 帧缓冲。
- **构建与回读。** 设备基线 `09df8318966f20739fd1e1edc56aef6bc35984aa`。使用同一隔离 WSL 构建、`shennong_source_defconfig`、`--skip-prelink` 和链接后 POST HMAC 核验。以 `--h2-native-entry source-kernel-bootstrap-wide` 封装。封印内核 18,551,896 字节，SHA-256 `596289c377e5b521caa038d05f0af658fba8abba64a18eb343cee4ca2d9642d4`。Android v0 5,705,728 字节，SHA-256 `2e1896f5e7ae0c3a40e08f31933015c9c7e9f782d50493321d7f7159c18565e9`。解码确认 BootShim 和另 20 个内层文件一致，Image 范围仍为 `[0xa8080000, 0xafed0000)`。与 38 个可解析的 FDT 保留项无交叠，17 项尚未解析。
- **显示边界。** 已测 5760 字节步幅取自本文件帧缓冲交接记录，黄色范围取自固定 DarwinBoot 成品反汇编 0x10d8–0x10f8。新增补丁把四条各十行高的标记放在 `[288000, 570240)`，相隔三行。成品反汇编确认在加载器 MMU 仍开启时逐页检查全部 70 个 4 KiB 页的 EL1 可写同址翻译。任一页失败会跳过整组显示。写入在内核 MMU 开启前完成。
- **读图。** 从上往下记录白、橙、青、绿是否可见。白色表示关闭加载器 MMU 后通过 `boot_args` 检查。橙色表示低 VBAR 已设置。青色表示启动页表已建成。绿色表示到达内核 MMU 启用指令前。BSD 入口以实际可见文字为证。
- **实机传输。** 北京时间 02:19:30，只读 ADB 核验 `shennong / 23116PN5BC`、原厂 Android 17 `OS4.0.2.0.XNBCNXM`、B 槽和 `sys.boot_completed=1`，确认上一轮已恢复。02:19:33 授权的 `adb reboot bootloader` 退出 0。02:19:41 在身份一致的 Bootloader Fastboot 复核 `product=shennong`、`is-userspace=no`、`unlocked=yes` 和 B 槽后，对 `2e1896f5` 执行 `fastboot boot shennong-unixnu-uefi-h2.img`。发送与启动均返回 OKAY，退出 0，总耗时 0.273 秒。

- **实机屏幕。** 原始 3072×4096 JPEG 在避开挖孔的多个位置均可见白、橙、青和黄色细线之间的绿带，带宽、间距和顺序与本版反汇编吻合。`bootstrap-wide-common.dis` 的绿色绘制返回先于 `0xfffffff00742a3a8` 的 `msr SCTLR_EL1, x0`。照片可见区域没有 `SHENNONG XNU BSD ENTRY`。没有直接证据确定首故障指令或证明 `start_first_cpu` 完成。
- **恢复。** 02:22:57 只读 ADB 确认恢复原厂 Android 17 `OS4.0.2.0.XNBCNXM`、B 槽及 `sys.boot_completed=1`。

### 源码 XNU 开启 MMU 并进入 arm_init（2026-12-06，北京时间）

- **构建（L3/L4，基线 `946c94d17938577fe1359e8dff8cd997195854e7`）。** 延续隔离 WSL `shennong_source_defconfig` 源码路径，把 `patches/xnu/source-bootstrap-post-mmu-21H461.patch` 追加到设备 patch series。使用 `unixnu build kernel --skip-prelink -j 7` 重链 21H461 ARM64 XNU，用 `scripts/check-shennong-source-xnu.py` 核对链接归档和 POST HMAC。封印 Mach-O 18,551,896 字节，SHA-256 `bea08a537e775fb91c51f61c43ff38d0187f6b167c80bb6f7ae0d58594a30ca4`。选择 `scripts/build-shennong-uefi-h1.py --h2-native-entry source-kernel-bootstrap-post-mmu`；Android v0 启动镜像 5,718,016 字节，SHA-256 `6079727ca11a58308fc0fe482aca86fa18f132e7518e12313f2f4ffb69181996`。双层 FV 回读相对 `2e1896f5` 仅 21 项中的 Mach-O 改变，BootShim、ADT、DarwinBoot 均未变；Image `[0xa8080000, 0xafed0000)` 与 38 个已解析 FDT 保留项无重叠，另有 17 项未解析。脚本与编译日志留在仓库外。
- **诊断范围。** 在不覆盖原生页表项的前提下，为第四条的 15 个 4 KiB GOP 页添加不可执行同址映射。保留原生启动与 `bsd_init` 入口的文字和 WFE 停点；继承只读 FV、RAM 变量和禁用存储的 ADT。反汇编 `post-mmu.dis` 显示品红绘制前执行 `MSR SCTLR_EL1`、`ISB`，并检查新表的 EL1 可写同址翻译；随后只有高虚址 `_arm_init`（入口 `0xfffffff007a19fdc`）在其原生栈序言、栈保护值读取和存栈之后才把同一条带重绘为蓝色。
- **真机（H3/L7 检查点）。** 03:04:35 上机前 ADB 核对 `shennong / 23116PN5BC`、Android 17 `OS4.0.2.0.XNBCNXM`、B 槽及启动完成。03:04:37 授权的 `adb reboot bootloader` 退出 0；只读确认 Bootloader Fastboot 的 `product=shennong`、`is-userspace=no`、`unlocked=yes`、`current-slot=b`。03:04:45 执行 `fastboot boot shennong-unixnu-uefi-h2.img`，下载及启动均 OKAY、退出 0（0.268 秒）；无分区刷写。原图可见白、橙、青后第四条为蓝色，不是品红；照片 SHA-256 `811f74cfed99206eff2fc78a4b06a212138470a2db86dae4f179eb2319639f82`（原图不入库）。可见范围无 `SHENNONG XNU BSD ENTRY`，不能从缺少文字判断首故障指令或证明其未执行。03:07:17 只读 ADB 重新枚举到原厂 Android 17 `OS4.0.2.0.XNBCNXM`、B 槽；当时 `sys.boot_completed` 为空，完整启动未核验。
- **下一步。** 在主机侧追踪蓝带后的 TBI 设置、Mach-O 重定位、`boot_args` 复制和首次 Platform Expert 初始化；保留连续启动与 BSD 入口停点。 此镜像并非已合格预链接内核或正常 Payload，BSD、UFS、根卷和 iOS 用户态均未验收。

- **同版主机追踪（L0/L4）。** `llvm-objdump -d` 确认该成品的 `_arm_set_kernel_tbi`（`0xfffffff007420270`）只执行 `ret`，不改 TCR；`--macho --private-headers` 确认 `MH_EXECUTE` 未设 `MH_DYLIB_IN_CACHE`，`__thread_starts` 大小为 0。按该版 `osfmk/arm/arm_init.c:220–295,366–381`，不走 fileset/线程链重定位，仍会读头部、写 slide，随后 `memmove` 复制 0x480 字节，再调 `cpu_data_init` 和 `PE_init_platform(FALSE)`。用 `tests/test_devicetree.py` 中现有解析器读回 9944 字节 ADT，确认有 `/chosen`，未覆盖默认装载窗口。按固定 DarwinBoot `DarwinBoot.c:655–661,983–1000` 与 `BootArgs.h:27–31` 离线复算，`boot_args` 与 ADT 均落在按 `osfmk/arm64/start.s:588–647,924–943` 建立的预期高虚址范围内；未读取真机页表或推断实际物理位置。该 Mach-O `_cpu_data_init+0x28` 首条 SIMD 指令前，`common_start` 已写 `CPACR_EL1`；两处之间的实际异常仍无证据。下一候选应记录首个异常的 ESR/ELR/FAR，并区分参数复制、启动核数据和首次 Platform Expert 是否返回，不再重复绘制 MMU 检查点。

### 源码 XNU 首次 Platform Expert 返回（2026-12-06，北京时间）

- **构建（L3/L4，设备基线 `2c4285edb99b3c9807ed9e90433de98cdabaf355`）。** 延续隔离 WSL `shennong_source_defconfig`，在既有 MMU 补丁后追加 `patches/xnu/source-bootstrap-early-c-21H461.patch`，以 `unixnu build kernel --skip-prelink -j 7` 重链 21H461 ARM64 源码内核（不是预链接内核）。封印后的 Mach-O 为 18,551,936 字节，SHA-256 `f96ac7a7e98ada015957e9fb7110ef5c70ab6c3cf271def7876199ab6b436269`，独立回读核对 POST HMAC。以 `scripts/build-shennong-uefi-h1.py --h2-native-entry source-kernel-bootstrap-early-c` 封装 Android v0，5,705,728 字节，SHA-256 `59b38f7c211133f0b077934b8e94d30fdaba6c36b71437ef2d49ee0177c6ac5e`。双层 FV 回读相对 `6079727c` 只改变 Mach-O，BootShim、DarwinBoot、ADT 及其余 FV 文件未变。Image `[0xa8080000, 0xafed0000)` 与 38 项已解析 FDT 保留项无交叠，另有 17 项未解析。
- **成品核验。** `early-c.dis`、`vectors.dis` 核验 15 页 GOP 写入边界、16 个向量槽、ESR/ELR/FAR 采集，以及带 ISB 的临时 VBAR 安装和恢复；保留原生 BSD 文字及根 I/O 前 WFE。首版仅产生 VBAR 读指令，未上机；拆分内联汇编后才通过回读。反汇编在 `0xfffffff007a1b188` 调用首个 `PE_init_platform(FALSE)`；随后按需恢复 VBAR，再从 `0xfffffff007a1b1a4` 开始绘制最右段。取证、工具日志和成品保存在仓库外。
- **真机（H3/L7 检查点）。** 17:44:46 只读 ADB 核对 `shennong / 23116PN5BC`、Android 17 `OS4.0.2.0.XNBCNXM`、B 槽及启动完成，补齐上一轮原厂恢复。17:44:48 授权重启到 Bootloader Fastboot，核对产品、非 userspace、已解锁、B 槽；17:44:56 对 `59b38f7c` 执行 `fastboot boot shennong-unixnu-uefi-h2.img`，下载与启动 OKAY、退出 0、总耗时 0.234 秒。仅 RAM 临时启动，无刷写、擦除或切槽。6144×8192 原图 SHA-256 `9d9c7c52bc181659c002d1d2e2cc54b4cf0dfc911064e1eb04d017801e26b37e`；黄线之间的第四条在开孔之外多个位置抽样均呈绿色，和参数复制、`cpu_data_init` 及首个 `PE_init_platform(FALSE)` 返回后依次覆盖蓝带的逻辑吻合。未见红白取证条码或 BSD 文字，不能推断之后无异常或证明 BSD 未执行。17:48:42 ADB 只读确认原厂系统和 B 槽、`sys.boot_completed=1`。
- **同版主机核验（L0/L4）。** 成品 `early-c.dis` 中从绿色绘制到首个 `arm_vm_init` 调用（`0xfffffff007a1b47c`）没有 `boot_progress` 调用；固定 XNU `osfmk/kern/boot_progress.h:5–25` 说明未启用时这些调用为空。成品反汇编中的 Apple 专用 timer/misc 三入口均只执行 `ret`；打包 ADT 的 `/chosen` 存在且无 `xnu_platform_stall`，`/cpus/cpu@0` 为单个 `running` 节点。不能据此确认真机通过 WFE 或拓扑初始化。
- **下一步。** `osfmk/arm64/arm_vm_init.c:2147–2164` 更换内核表并以空 TTBR0 替代启动表，同版成品在 `0xfffffff007420dc0` 和 `0xfffffff007420dd4` 调用对应入口；此前低址 GOP 观察手段不能假定跨过该边界。正常 `PE_create_console` 调用位于 `0xfffffff007a1b5e0`，晚于 VM 返回。下一候选优先保留页表交接前的可读结果，并通过正常控制台区分交接后进度与显示失效；保留连续内核和 BSD 入口停点，首故障仍为 UNKNOWN。


### 源码 XNU 页表与控制台交接候选（2026-12-06，北京时间）

- **构建（L3/L4，设备基线 f2cb71c397d5c4f9bf490b9d0458a84b1d962b27）。** 在隔离的 21H461 ARM64 源码档追加 source-bootstrap-vm-handoff-21H461.patch。执行 unixnu build kernel --skip-prelink -j 7，封印并回读 POST HMAC。Mach-O 为 18,552,152 字节，SHA-256 757c30dccdbf4a59b0c5bb04cd134fc484f8e0d4b3c4edf9f18c9876e44c3dd7。用 source-kernel-bootstrap-vm-handoff 档构建 Android v0，5,709,824 字节，SHA-256 8d39b1e6d8c681bb8c03c8bd288d86bec37a1a19375ecb61345e430abe1c09e8。双层 FV 回读确认仅 Mach-O 变化。BootShim、DarwinBoot、ADT 和其余 FV 文件匹配 59b38f7c。Image 在 [0xa8080000, 0xafed0000)，与 38 项已解析 FDT 保留项无交叠。另有 17 项未解析。
- **图像判读。** 第四条左段品红对应原生 arm_vm_init 调用前。中段青色对应 TTBR1 setter 返回且旧 TTBR0 的 GOP 写翻译读回通过。成品的对应调用为 0xfffffff007420f54 和 0xfffffff007420f58，随后在 0xfffffff007420f6c 才调用 TTBR0 setter。右段白色在 0xfffffff007a1b778 的 PE_create_console 返回后绘制，要求新控制台映射和几何校验通过，且页级 EL1 写翻译指向同一 GOP。段缺失时仍需区分执行中断、守卫分支和显示覆盖。保留 BSD 入口文字和根 I/O 前 WFE。
- **实机传输。** 20:48:56 ADB 只读确认 shennong / 23116PN5BC、原厂 Android 17 OS4.0.2.0.XNBCNXM、槽 B、启动完成。20:48:58 adb reboot bootloader 退出 0。Bootloader Fastboot 复核产品、非 userspace、解锁、槽 B 与设备身份。20:49:06 fastboot boot shennong-unixnu-uefi-h2.img 下载和启动均 OKAY，总耗时 0.234 秒，退出 0。操作限 RAM 临时启动。

- **照片和恢复（H3/L7 检查点）。** 3072×4096 原图 SHA-256 `2f0c648a8b802254b6dc2688fc8ce6271b907f72545bceb39edbcc598871cbb6`。在避开开孔的原图区域判读，白、橙、青三条之后的第四条从左到右呈品红、青、白，对应上述三个标记。右段白的成品写入从 `0xfffffff007a1b850` 开始，证明新映射通过逐页 EL1 可写翻译并向同一 GOP 写入。照片可见区域未见 BSD 入口文字。20:52:53 ADB 只读核对 `shennong / 23116PN5BC` 启动回原厂 Android 17 `OS4.0.2.0.XNBCNXM`、B 槽及 `sys.boot_completed=1`。照片和原始日志保留在仓库外。
- **下一项实机验收。** 沿同一连续源码内核核对 `PE_init_printf(FALSE)`、视频文字启用和 `kPEAcquireScreen`。用已验证的映射区分文字通道未启用与执行停点，并保留 I/O Kit 返回、BSD 入口和根 I/O 前停点。正式预链接独立验证。

### 21H461 独立预链接实验（2026-12-06，北京时间）

- 在隔离 WSL 输出树复用固定 feeds 和源码构建的 `.unstripped.noctf`，运行 `unixnu build prelink --kernelcache "$DONOR" -D "$DEVICE" --out "$PRELINK_OUT"`，退出 0。输入为 iPad7,1 的 21H461 Profile 固定原始 KernelCache，SHA-256 `f18b4df865405f2a287b84977d7aca745e056d656d9fc9df1662970ce2969de7`。
- `kernel.macho` 为 51,396,608 字节，SHA-256 `fc443cd1a9fe1df4944a88d886e31b104d3e9dfa6310693b4c89a2604bda463b`。报告记录 slide `-0x1000000`、30 个含代码组件、1 个无代码组件及 69,294 个绑定。固定上游 `kits/XnuPrelink/native_prelink.py:246` 和 `kits/XnuPrelink/emit_prelink.py:305` 记录资格标志，报告为 `loadable=false`、`abi_qualified=false`、`runtime_qualified=false`、`instruction_relocation_complete=false`。产物留在受控主机输出树，未封装进真机候选。
