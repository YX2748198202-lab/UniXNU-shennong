# UniXNU-shennong 工程约束

## A. 设备状态与安全

- 目标为 Xiaomi 14 Pro `23116PN5BC` / `shennong`。手机仍运行原厂 Android，未运行 iOS/UniXNU。曾通过 TWRP 格式化 Data，不能据此判断其为空、已恢复或已被占用。未经本阶段实测，当前 Android 版本、Bootloader/AVB 状态、槽位、分区布局均记为 `UNKNOWN`；历史结果须单列。实机身份不匹配即停止设备操作。
- 默认只允许 ADB/Fastboot 只读查询、原厂固件包分析、DTS/DTBO 解析、源码研究、本地编译、QEMU、校验、文档和 Git。已授权的临时启动遵循实机闭环条款。刷写、擦除、切槽、锁/解锁、进入 EDL 与修改 GPT/userdata 须独立授权。
- `fastboot flash/erase`、格式化 Data、改 GPT/重分区、写 userdata 或 boot/vendor_boot/init_boot/vbmeta/dtbo 等分区、刷写或锁/解锁 Bootloader、EDL 及任何破坏性恢复，均须事先取得用户针对该操作的明确授权。遇到这类操作时停止该操作，说明目标、命令、影响和恢复方式，同时继续当前阶段范围内不依赖设备的工作；不得绕过授权。
- 任何写入操作获批后，先备份当前槽位及另一槽位实际存在的 boot、vendor_boot、init_boot、dtbo、vbmeta、recovery 等小分区，记录 SHA-256，存于仓库外的受保护路径，并在 `docs/recovery.md` 写明回到原厂 Android 的流程。不存在或无法确认的分区不得假定；没有完整备份和明确恢复方案，不进入写入。
- Data/userdata 是现有设备数据区：不作为 iOS 根卷，不假定为空，不做整盘转储，不采集个人文件，只读必要元数据。

## B. 证据与配置

- 所有地址、IRQ、时钟、分区参数、寄存器和固件接口均须给出来源（命令输出、固定源码文件和行号、或官方固件内路径）。无来源记 `UNKNOWN`；不得推测、补全或复用其他设备／相近 SoC 的 RAM、分区、供电、SMMU 或启动布局。
- 先读 `upstream.rev`、`board.toml`、`feeds.toml`、`porting.toml` 及上游 `AGENTS.md`。先执行 `./unixnu --help` 确认命令。文档与源码、Schema 或工具行为不符时，以固定源码和实测为准并记录差异。
- 保留 arch → SoC → OS → device 补丁顺序及继承的 archive 列表。用 `unixnu fetch` 维护 `unixnu.lock`，不手填。主机验证入口为 `scripts/check-host.sh`；每次实现变更同步更新 `porting.toml` 对应的 findings/evidence。
- `soc/sm8650/` 是目前随设备版本管理的共享层候选；证据充分后才考虑独立共享仓库。不得填入合成 RAM 或定时器值。UFS、PHY、SMMU 目前禁用。`package/ShennongProbe/` 是独立 EFI 诊断应用，不是 FD、BootShim 或 Android 启动镜像。
- 分开记录已验证事实、待验证假设、阻塞和下一项测量。每条核验标注日期和对应 commit；上游或设备状态变化后必须重新核验，不沿用旧结论。

## C. 环境

- 先只读核验，再决定是否安装依赖；能复用就复用。需要 macOS 的步骤走 GitHub macOS Runner，不用未验证的替代工具冒充成功。记录实际工具链和使用的隔离环境。
- 实际检查工作目录、上级目录及规划路径 `/home/yoox/android/sources/UniXNU/`、`/home/yoox/android/artifacts/UniXNU-shennong/`、`/home/yoox/android/cache/UniXNU-shennong/` 的存在与关系，再决定存放位置及 `-D` 等参数。不创建冗余目录。
- 从 Windows 访问 WSL UNC 工作区时，用 Windows Python 调用 `scripts/invoke-wsl.py`，或直接进入已核验的 Bash。不要跨 PowerShell 文本管道传 Bash 源码，不要用 Windows Git 操作 Linux checkout。

## D. 阶段与优先级

- 缺少上游或硬件证据时，不铺写 DTS、defconfig、驱动或占位代码，不预填地址。
- 关键尝试后记录新增证据、首个错误和重试所需的新条件。同一路径连续两次无实质进展即切换故障层级、验证方法或独立任务。保留有效成果。最终目标为 iPhone 16 Pro / iPhone17,1 的 iOS 27.0.1（24A446，ARM64e）原生用户态。21H461 ARM64 对照独立验收。
- 按 P0 → P1 → P2：P0 为 UEFI/BootShim/启动链、日志通道、存储与内存映射；P1 为基础输入、电源、必要总线；P2 为外设、无线、多媒体。P0 无进展前不碰 P2。先查上游是否已有 SM8650 共享支持；近似平台仅供研究，不代表兼容。
- 不假设小米设备提供可用 UART。先调查帧缓冲、USB 串口/CDC、pstore/ramoops、UEFI 日志落盘等的依赖与可行性，不能把候选通道写成已具备。
- 仅当以下条件全部具备证据时才可选 arm64e：逐核核验所有启用 CPU 的 FEAT_PAuth 与 `ID_AA64ISAR1/2` 字段、EL1 可访问五组 PAC 密钥、EL1/EL0 PAC 指令可执行、`HCR_EL2.APK/API` 不屏蔽、原生 4 KiB Stage-1、满足上游 Profile 依赖。不能只读 CPU0，也不能从 SoC 型号推定。

### 实机阶段闭环

- 每个具备实机测试条件的阶段按顺序执行：完成所需实现 → 构建真实候选并记录 SHA-256 → Xiaomi 14 Pro 临时验证 → 收集输出和首个故障点 → 按证据修复与重建 → 实机复验。验收后更新状态、提交、推送并核对远端 SHA，然后进入下一阶段。
- QEMU 用于适合仿真的辅助验证。候选的格式、装载入口、内存交叠与写入行为核验通过后，尽早实机测试。不得用重复仿真、无关外设检查或独立测量推迟可运行的正式候选。已有测量直接用于正式固件，发现需要新证据的具体问题时才追加测量。
- 按用户持续授权执行同类可恢复测试。先核对身份、Bootloader Fastboot 状态、解锁状态、槽位、候选 SHA-256、入口与范围、无持久写入路径，以及停点和恢复方式。操作性质或风险有实质变化时按 A 节处理。分别记录传输确认、屏幕或日志证据、各启动阶段验收和原厂恢复结果。

## E. 验证等级

| 等级 | 验证对象 |
| --- | --- |
| L0 | 源码和配置检查 |
| L1 | 依赖解析、设备配置、Porting Record |
| L2 | 单组件编译 |
| L3 | XNU、Package、Firmware 构建 |
| L4 | Payload、启动镜像结构检查 |
| L5 | UEFI 真机启动 |
| L6 | DarwinBoot 交接 XNU |
| L7 | XNU 真机关键初始化 |
| L8 | UFS 与根卷挂载 |
| L9 | BSD 与 iOS 用户态 |
| L10 | 硬件功能实测 |

等级不可互相替代；QEMU 不替代真机，编译通过不等于启动成功。

## F. Git 与文档

- 每次有价值的实现、失败定位、修复或复验都随代码维护同一份 `porting.toml`，不等阶段结束。按 [官方记录规范](https://unixnu.com/zh/porting/records) 用简洁英文记录受影响领域的输入、配置、操作、现象、原因或 UNKNOWN、修复及前后结果、验收标准、边界、下一步。命令、日期、完整源码 SHA、Run/工件或可复核日志放在 evidence；未复验的方案不是修复成功。
- 默认 Profile 与 `board.toml` 一致。21H461 对照、早期混合镜像、24A446 正式线分开记。新增设备证据在 result 写明供体、shennong、firmware=版本、image_sha256=完整摘要、verdict=pass/fail/unknown；只对通过的具体范围升级。正式线须写 24A446 production，不复用历史对照。
- 更新记录后 `python3 scripts/porting_progress.py --write` 刷新 README 和接力页的自动片段；保留手写的原因、修复、复验和历史。按 `docs/engineering-state.md` 复核，提交前及提交后均比较交付基线。持续同步有独立证据的节点，不把失败记录当作阶段验收，不把分支、远端 main、官网版本混为一谈。

- 首次完整审查前将仓库视为私有；发现为公开仓库时先告知用户。推送前检查 `git status`、`git diff`、`git diff --cached` 并扫描敏感内容。禁止 force push、重写历史、删除远程分支。
- 实际完成且有证据的里程碑或独立功能节点才交付。先核对测试或构建结果、工作树、暂存差异和敏感内容，再仅暂存该节点的可发布源码、配置、脚本及必要文档。提交信息说明实际变更。分离尚待验证的改动和不相关的工作。
- 每个通过验证的里程碑在结束本阶段时主动提交、推送并核对远端 SHA。常规交付直接执行，完成后更新工程状态并继续下一项可执行工作。
- 已验收的里程碑同步到 `YX2748198202-lab/UniXNU-shennong` 的 GitHub 默认分支 `main`。以远端 `main` 为基线，快进推送。若分支保护要求 PR，使用保留提交历史的方式合入 `main`。读取远端 `main` 核验提交已纳入，随后在 `docs/engineering-state.md` 记录交付 SHA、证据和下一项工作。若同步失败，记录错误及退出码，保留本地提交，并排查身份、权限、连接或分支分歧。
- 不得提交 Apple IPSW 或其他不可公开分发的 Apple 文件、专有固件、固件/镜像（包括完整分区镜像）、用户数据、原始私人日志、TEE/Keybox/RPMB、私钥、序列号和其他设备唯一标识、令牌/凭据，以及无必要的产物和缓存。
- 上游和第三方依赖固定到明确 commit，不依赖 `latest` 或 `main` 的浮动指针。
- 新会话先读 `docs/PROGRESS.md`；每个阶段结束及会话结束前更新，区分已验证（注明等级和证据）、未验证、下一步和阻塞。文档精简、准确，由实际核验驱动。

- 公开接力入口为 [docs/engineering-state.md](docs/engineering-state.md)，首页只概括同一阶段。porting.toml 是官网适配记录来源，沿用固定上游的领域、状态和证据字段。每轮在相应领域同步说明已验证范围、验收条件和实际下一步。附带构建与实机命令、结果、候选摘要和对应版本，原始设备证据与受限产物存于仓库外。官网刷新以独立目录工作流的固定快照为准。
