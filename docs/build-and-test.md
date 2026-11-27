# 构建与验证

## Windows / WSL 调用链

本机 `wsl.exe --list --verbose` 和 `HKCU\Software\Microsoft\Windows\CurrentVersion\Lxss` 均显示注册名 `Ubuntu-24.04`（WSL 2），而 `/etc/os-release` 报 Ubuntu **26.04.1 LTS**；原地升级后这两个值在这台机上不同。PowerShell 7.6.9，Bash 5.3.9。不要从版本号推算注册名。

| 现象 | 取证结果 |
| --- | --- |
| PowerShell 文本经 stdin 进 Bash | `$'true\r': command not found`，127；历史失败的路径也带有尾部 CR |
| Windows Git 直接读 Linux UNC checkout | `detected dubious ownership`，128；WSL Git 正常，未放宽 `safe.directory` |
| 未打开 `pipefail` 的 Bash | `false \| true` 错报 0；修复后为 1 |
| PowerShell here-string 意外提前结束 | PowerShell `ParserError`，1；Bash 未启动，不归因于 WSL |

仓库的启动器从脚本绝对 UNC 路径取发行版和工作目录、核对实际注册名单，并通过 `wsl.exe --cd … --exec` 传参。Bash 模式归一化 CRLF，不经 stdin 文本管道、保留引号，启用 `-e` 与 `pipefail`；原样返回进程退出码。未改名、未修改全局安全策略。

```powershell
python ./scripts/invoke-wsl.py -- /usr/bin/pwd       # 0，Linux 项目目录
python ./scripts/invoke-wsl.py -- git status -sb    # 0，使用 Linux Git
python ./scripts/invoke-wsl.py --bash 'false | true' # 1
python ./scripts/invoke-wsl.py --bash 'exit 37'      # 37
```

## Bash 主机检查

设置 `UNIXNU_SOURCE` 指向独立 checkout；`git -C "$UNIXNU_SOURCE" rev-parse HEAD` 须等于 `upstream.rev`，其递归 submodule 须与 gitlink 一致。设置 `OUTPUT_DIR` 为独立的输出目录。需要 Python ≥3.11、Bash、Git、`dtc`。

```bash
bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"
# 需要校验 git 文件归属时，额外传入基准提交：
bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR" "$BASE"
```

检查 Format 2、已解析组件、配置、Porting Record 和单元测试。DTC 能编译真实 DTS，但 ADT 生成必须拒绝缺少可信 RAM 的输入；只添加合成 RAM 的测试仍要求 counter 频率。合成数据只在临时测试夹具中使用。此检查不接触手机、不访问 Apple/Android 私有资产。

## 主机 EFI 与 XNU

```bash
repo=$PWD
"$UNIXNU_SOURCE/unixnu" fetch -D "$repo" --out "$OUTPUT_DIR/unixnu"
"$UNIXNU_SOURCE/unixnu" tree -D "$repo" --out "$OUTPUT_DIR/unixnu"
"$UNIXNU_SOURCE/unixnu" build package -D "$repo" --out "$OUTPUT_DIR/unixnu"
bash scripts/build-handoff.sh "$MU_BASECORE" "$OUTPUT_DIR/handoff"
"$UNIXNU_SOURCE/unixnu" build kernel -D "$repo" --out "$OUTPUT_DIR/unixnu"
```

`build package`（0）产出六个通用 AArch64 EFI。`build-handoff.sh`（0）用 `unixnu.lock` 固定的 Mu Basecore `cfb93724a06ff86ff5ba971413368a7809ee42a5` 和三个 gitlink 模块构建独立应用，核对 PE machine、subsystem、导入表。WSL 上使用 Clang/LLD/LLVM、EDK II BaseTools（用 `make` 和主机 C/C++ 编译器构建）；不是 XNU 交叉工具链。

`build kernel` 在五个组件的 archive-input 预检通过后因 `/opt/unixnu-linux/llvm/bin/clang` 缺失返回 1。`scripts/linux/setup-toolchain.py --check` 为 0 仅说明检查到的主机依赖，并不表示交叉工具链已安装；当前上游还要求 `/usr/bin/xcrun`。不伪造工具链接口或绕过此检查。

DarwinBoot `5243c68ec332a227fe3680cd5da6d5a0e127035c` 上游原样测试在 Linux x86_64 预载 Clang UBSan runtime 后为 3/6，另三个失败于测试桩的已对齐类型指针接收故意未对齐的内存。Mu Basecore 的 `ReadUnaligned*`/`WriteUnaligned*` 实际接口接收 `VOID *`/`CONST VOID *` 并使用 packed 成员。`scripts/test-darwinboot-host.sh` 在固定版本的独立归档拷贝中改正三处测试文件中的桩签名，不改产品源码，不关闭 UBSan；此变体在本机 6/6 通过（Linux x86_64、Clang 21.1.8）。既不是上游原样 6/6，也不是实机结果。

GitHub 工作流使用 Linux/macOS 主机检查，Linux 额外尝试构建独立探针。不测试板级固件、Apple 镜像或手机。实际本地结果与远程 Runner 结果分别记录。

可在 Linux x86_64 使用 `bash scripts/test-darwinboot-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"` 复现该试验；依赖 Clang 的共享 UBSan runtime，固定源码不会被修改。
