# UniXNU-shennong

Xiaomi 14 Pro（23116PN5BC / shennong，SM8650）设备移植。最终目标是在真机运行 iPhone iOS 27 原生用户态。默认构建沿用 iPadOS 17.7.11（21H461）对照配置。H2/H3 真机使用连续启动诊断候选，装入本地 WSL 源码构建的 ARM64 XNU 和诊断 ADT，构建时跳过原厂 Kext 预链接。原生用户态供体候选为 iPhone 16 Pro 的 iOS 27.0.1（24A446，ARM64e），真机条件待核验。

截至 2026-12-01（北京时间），小米 14 Pro 已通过 UEFI 真机启动（H1/L5）和 DarwinBoot 到源码构建 ARM64 XNU 的交接（H2/L6）。H3/L7 已验证原始 `arm_vm_init` 返回、替换页表下的早期 `arm_init` 初始化以及 XNU 原始控制台在屏幕显示完整的 `XNU CONSOLE OK`。 已进一步在真机确认启动核空闲配置、时基、架构定时器控制位，以及原始 `machine_startup` 内的 `machine_conf` 返回和字段读回。原始 `vm_page_bootstrap` 已在真机越过 `PMAP_STEAL`，并通过页桶与锁分配的首尾物理映射读回。原始页桶、锁及标签位图初始化已真机验证。板级 BDS 已在真机读到 ABL 交接 FDT 的 15 个非零内存段。GIC 中断投递、完整 DRAM 归属及内核的多段内存交接待验证。板级 BDS 直接调用 DarwinBoot。独立的 UniXNU 菜单已从只读 RAM 卷显示一个诊断条目。菜单输入、正常 Payload、完整内核初始化、UFS、根卷与用户态待验收。

2026-12-01，设备升级至原厂 Android 17 `OS4.0.2.0.XNBCNXM` 并切换至 A 槽。此前里程碑最初在 Android 16 / B 槽验证。Bootloader Fastboot 实测仍为 `unlocked=yes`。新版 ABL 已在真机以 EL1 交接独立 SEC 镜像，Image 与 FDT 基址和升级前一致。H3 已在 Android 17 / A 槽的临时启动中验证原始 `pmap_startup` 页描述符数组、首个物理页枚举、Low Globals 发布及首个空闲物理页入队。随后在真机验证了 256 个连续页的原始初始化和空闲队列双向链接。北京时间 2026-12-02 00:08，真机确认原始 `pmap_startup` 从加载器持有的 RAM 检查范围内返回，页计数及虚拟地址范围读回通过。北京时间 00:17，真机确认 `vm_page_bootstrap` 返回，对齐范围和初始 wired 页数读回通过。北京时间 00:28，真机确认原始 `zone_bootstrap` 返回，单启动核计数与两条异步回调记录均通过读回。北京时间 00:40，真机确认原始 `vm_object_bootstrap` 返回，对象 zone、全局队列及四个静态对象读回通过。北京时间 00:51，真机确认原始 `vm_map_init` 返回，三个早期 zone 的自指针和非零可用元素计数读回通过。北京时间 01:01，真机确认原始 `kmem_init` 返回，`kernel_map` 指针位于预期的早期分配区。北京时间 01:17，真机确认原始 `STARTUP_SUB_KMEM` 调度器返回并读到阶段值 6。北京时间 01:32，真机确认原始 `vm_fault_init` 返回，节流阈值读回通过。北京时间 17:30，复测的白色和品红标记确认原生帧缓冲控制台检查通过，并到达 `STARTUP_SUB_ZALLOC` 调用前。北京时间 22:12，网格照片确认前六个 ZALLOC 回调及三个 zone 元数据调用返回，第七个回调 `kalloc_init` 已进入且未见返回标记。北京时间 22:34，深层网格确认两个 kalloc heap 及临时缓冲区分配返回，固定大小类型表初始化已进入。北京时间 22:53，照片确认固定类型表解析、排序和迭代器创建返回，已进入固定类型 zone 创建。北京时间 23:36，修正两个栈参数后，原生类型分配出现返回标记。随后命中固定大小类区数断言。2026-12-03 20:00，诊断预算候选在真机通过该边界，青、绿细带分别确认 `STARTUP_SUB_ZALLOC` 调度和 `vm_mem_bootstrap` 返回，读到阶段值 7。2026-12-03 20:34，后续候选在真机验证 `machine_info` 更新、`atm_init` 返回及至 OSLOG 的启动调度（阶段值 12）。仍处于内核入口（H3/L7 检查点），完整内核初始化、UFS、根卷、BSD 和 iOS 用户态未验收。2026-12-03 21:01，合并候选在真机确认原生控制台、stackshot、调度器、MAC 策略初始化返回及 Mach IPC 37 项启动记录调度完成（阶段值 13）。22:44，连续启动候选 cb6821cc 在真机确认 machine_init 返回、进入 kernel_bootstrap_thread 并到达 PE_init_iokit 调用点。23:45，后续候选 61778f95 确认进入 InitIOKit 并完成 IOLibInit。2026-12-04 00:24，候选 1d91bb6c 确认元类准备通过，至少一个原生构造器返回，并到达 OSMetaClass::postModLoad 调用点。01:02，候选 47a23697 在真机执行原生 postModLoad，确认字典初始化、内核 kext 查找及首次取锁返回，并进入重名检查。01:46，后续候选 20441c52 在真机确认至少一次类名查找返回并完成父类链遍历。

北京时间 2026-12-06 01:36，源码重编的 21H461 ARM64 XNU 候选 `298e6cee` 在 shennong 上临时启动。操作者看到黄带里有白色，成品反汇编确认白色在关闭加载器 MMU、通过 `boot_args` 检查后绘制，随后分支至 `start_first_cpu`。该函数进展与 BSD 入口待核验。工程处于官方 Bring-up 第 5 阶段 Kernel Entry（H3/L7）。01:40 只读 ADB 确认恢复原厂 Android 17、B 槽且启动完成。详见 [构建与实机记录](docs/engineering-state.md#源码-xnu-入口定位2026-12-06北京时间)。

21H461 ARM64 XNU 已从源码重编并重新链接（L3）。链接记录与符号表确认移除了造成真机异常的 SoftwareAES 原厂依赖。封印内核为 18,552,056 字节，SHA-256 `a24a890d679c4c428b1401ee6de08dd77f27c8009a1cc076ddf4d7a8301da113`。这份基础内核用于派生板级候选。

北京时间 2026-12-04 23:14，候选 `0d1c4b69` 的屏幕照片定位到 `OSMetaClass::postModLoad` 父类链读取异常。故障地址对应镜像未装载的 `IOAESAccelerator::gMetaClass + 0x10`。I/O Kit 返回、BSD 入口和根设备停点均待验收。 [镜像来源、体积与实机记录](docs/engineering-state.md#h3-原生-fatal-异常帧候选2026-12-04)

北京时间 2026-12-04 17:24，源码构建的连续 XNU 候选 `790f393a` 在 Xiaomi 14 Pro 上复现同步异常和 panic。I/O Kit 返回与 BSD 入口仍待验收，首故障 PC 仍待定位。17:36 已通过只读 ADB 确认原厂 Android 17 / B 槽恢复。当前为 Bring-up 第 5 阶段 Kernel Entry（H3/L7 检查点）。 [实机证据](docs/engineering-state.md#h3-连续内核异常取证候选2026-12-04)

北京时间 2026-12-04 16:36，连续启动候选 `6b81ea7d` 在 Android 17 / B 槽真机试跑。镜像内含可继续执行至根设备查找前的源码构建 XNU。照片确认执行到原生元类扫描及至少一次索引递增前，尚未观察到扫描退出、I/O Kit 返回或 BSD 入口。原厂 Android 已恢复。当前为官方 Bring-up 第 5 阶段（H3/L7 检查点）。 [本次记录](docs/engineering-state.md#h3-连续内核-bsd-候选2026-12-04)

2026-12-04 02:26，北京时间，候选 `1825b237` 的真机照片确认元类重名扫描进入索引 8 或更高，且至少一次到达索引递增前。扫描退出、首次解锁、类注册、I/O Kit 返回、平台专家匹配和 BSD 入口仍待验证。详见 [最新真机证据](docs/engineering-state.md#h3-postmodload-逐次扫描候选2026-12-04)。详见 [连续启动实机记录](docs/engineering-state.md#h3-连续启动至-bsd-入口候选2026-12-03)。详见 [OSLOG 实机证据](docs/engineering-state.md#h3-kernel_bootstrap-至-oslog-候选2026-12-03)。详见 [升级后基线](docs/engineering-state.md#android-17-升级后基线2026-12-01)。

- [当前进度](docs/PROGRESS.md) · [官方阶段对应关系](docs/bringup.md#官方-bring-up-阶段对应关系)
- [子系统状态与 Host/Device 证据](porting.toml)
- [工程进度、发布与接手入口](docs/engineering-state.md)
- [H1 实机结果、候选 SHA-256 与复现](docs/h1-fastboot.md)
- [验证等级](docs/bringup.md) · [主机构建](docs/build-and-test.md) · [恢复说明](docs/recovery.md)

主机回归在设备仓库根目录运行 `bash scripts/check-host.sh "$UNIXNU_SOURCE" "$OUTPUT_DIR"`。
固定的上游版本见 `upstream.rev`。设备操作遵循 `AGENTS.md` 与恢复说明。
