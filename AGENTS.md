# UniXNU-shennong 工程约束

- 针对 Xiaomi 14 Pro `23116PN5BC` / `shennong`；禁止复用其他设备的 RAM、分区、供电、SMMU 或启动布局。
- 先读 `upstream.rev`、`board.toml`、`feeds.toml`、`porting.toml` 及上游 `AGENTS.md`。保留 arch → SoC → OS → device 补丁顺序及继承的 archive 列表。用 `unixnu fetch` 维护 `unixnu.lock`，不手填。
- `soc/sm8650/` 是当前随设备版本管理的共享层候选；只有证据充分后才把平台能力移到独立共享仓库。不得填入合成 RAM 或定时器值。UFS、PHY、SMMU 节点目前禁用。
- `package/ShennongProbe/` 是独立 EFI 诊断应用，不是 FD、BootShim 或 Android 启动镜像。主机验证入口 `scripts/check-host.sh`；每个实现变更同步更新 `porting.toml` 的对应 findings/evidence。
- Windows 从 WSL UNC 工作区调用时使用 Windows Python 启动 `scripts/invoke-wsl.py`，或直接进入已核验的 Bash 环境。不要跨 PowerShell 文本管道传 Bash 源码，不要用 Windows Git 读此 Linux checkout。
- 实机只读，身份不匹配即停止。不主动重启、临时引导、刷写、擦除、切槽、锁/解锁、进入 EDL 或修改 GPT/userdata。不得提交固件/镜像、原始私人日志、设备序列号和凭据。实际验证按 L0–L10 分级。
