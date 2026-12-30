# HUD × 高德导航桥接（carassist-hud-bridge）

把高德地图的导航数据解析并转发到汽车抬头显示（HUD）的研究笔记与自研工具集。
本仓库同时包含改版安装包（APK，Android 安装包）、图标与数据协议研究文档、脱离真机的 Dalvik 解释器（`dvm.py`，用来在电脑上直接执行安卓字节码）与精简版构建脚本。

> **适用对象**：马自达 · 信界（Sinjet）HUD，固件 `HUDBABF0`，版本 **20201012**。其他版本不在本项目范围。华为Hicar导航链路映射HUD已经完全跑通，正常使用。
> **本仓库不包含**任何厂商二进制原包、图标资源、真实导航日志与密钥。

---

## 一、最新版本（2026-12-30）

| 版本 | 文件 | 大小 | SHA-256（文件校验值） | 说明 |
|---|---|---|---|---|
| 完整版 a40 | [`dist/carassist-LinkSDK-a40.apk`](dist/carassist-LinkSDK-a40.apk) | 52,694,743 字节 | `d81c1f49a011a6e3b81b42ae81400be8bbff03ef93cddd6dac2ab6e486eb7742` | 保留原功能全部，含 `flush err` 修复（与 slim12 同一处 `SppBluetooth` 改法） |
| 精简版 slim12 | [`dist/carassist-LinkSDK-slim12.apk`](dist/carassist-LinkSDK-slim12.apk) | 5,151,381 字节 | `842b09ff88d2831d3bb10944977254aab1be60c6809ccf0e5de04fec9122cb75` | 去内置语音与未使用的 `lib/armeabi/*.so`，含 `flush err` 修复（推荐） |
| 完整版 a39（历史） | [`dist/carassist-LinkSDK-a39.apk`](dist/carassist-LinkSDK-a39.apk) | 52,691,650 字节 | `c9daeba54eabc092c3499d53ac634dc1ea59c4b9238900d99cc3a59c2d89d5c8` | v1.6 版，未含 2026-12-30 的 `flush err` 修复 |

- **完整版 a40**：以 a39 为底，只替换重新编译的 `classes.dex`（`SppBluetooth` 两处无参 `Handler()` 改为主线程 Looper，与 slim12 相同）；除 `classes.dex` 与签名文件外，其余 1,033 个条目（含 19 个 `lib/armeabi/*.so` 与 `resources.arsc`）与 a39 逐字节一致；`zipalign -c 4` 与 `apksigner` v1/v2/v3 通过，证书与 a39 相同。
- **精简版 slim12**：在 slim10 的 `classes.dex`（v1.6）基础上，只修 `SppBluetooth` 两处无参 `Handler()`（改为主线程 Looper）并重新签名；另删除了 8 个 dex 中从未被加载的 `lib/armeabi/*.so`（死重）。除 `classes.dex` 与签名文件外，其余条目与 slim10 逐字节一致；`apksigner` v1/v2/v3 校验通过，证书与 slim10 相同。
**状态**：slim12 已在 Android 17（API 37.2）x86_64 官方模拟器通过全量 18 份真实日志回放（回调 11774/11774、`flush err`=0、FATAL=0），**尚未在手机上安装验证**；完整版 a40 与 a39 的差异仅为同一处 `SppBluetooth` 修复，已做包体/签名静态校验，**未做模拟器回放与手机实装验证**。

> GitHub 发布页（Release，含两个附件可直接下载）：<https://github.com/MarkLin99/SinjetHUD-Amap/releases/tag/v1.7>

### 两个版本怎么选

- **精简版 slim12（推荐）**：约 5.15 MB（原包约 52.7 MB 的 10%）。去掉内置高德/百度语音助手等与 HUD 无关的模块与 8 个未使用的 `.so`，保留导航 HUD 主链路、车况、车门浮层、车速与胎压等界面，含 `flush err` 修复。
- **完整版 a40**：保留原包全部功能（含内置高德/百度语音等与 19 个 `.so`），在 v1.6 修复基础上补上 2026-12-30 的 `Handler` 修复。
- 两版同包名、同签名、同 `versionCode`，可直接覆盖安装（以本仓库安装包为准）。

---

## 二、安装与使用

1. 从上面的「最新版本」获取安装包，传到安卓手机，允许「未知来源」安装。
2. 首次打开后按提示授予 **通知使用权**（设置 → 通知 → 通知使用权 → 勾选车载助手），并允许蓝牙与后台运行。
3. 之后无需每次手动启动：高德开始导航时，通知监听会自动拉起车载助手，连接 HUD 并开始发送导航数据。
4. 导航结束自动清屏，约 30 秒后退回待命状态。

> 华为等系统建议把车载助手加入「自启动 / 后台运行」白名单。

---

## 三、工作原理

```
高德地图 App（导航引擎）
   │  下发 JSON 数据包 datas = [ {type, data}, ... ]
   ▼
carassist（手机端服务）  HudFrame 解析各 type → 生成 HUD 帧
   │  蓝牙
   ▼
201012 HUD 固件 → 按图号显示转向 / 距离 / 车道 / 限速 / 摄像头 / 服务区
```

常见 `type`（本项目观察结果，非官方文档）：

| type | 内容 | HUD 用途 |
|---|---|---|
| 4 | 导航快照（距离 / 动作 / 全程 / 路名 / 道路形态） | 转向图标 + 距离 |
| 5 | 转向事件 | 转向图标 |
| 8 | 语音播报文本 | 电子眼 / 限速兜底识别 |
| 14 | 车道信息 | 车道高亮与前置箭头 |
| 21 | 结构化导航（摄像头、服务区等） | 摄像头 / 服务区 / 特殊图标 |
| 27 / 28 / 29 | 路段限速 / 电子眼 / 区间测速 | 限速帧、摄像头帧 |

---

## 四、当前图标映射（v1.6）

高德 `curManeuverID`（动作编号）→ 201012 HUD 图号：

| 高德动作 | HUD 图号 | 含义 |
|---|---|
| 2～16 | 原样 | 转向 / 事件（直通） |
| 17 / 18 | 11 / 12 | 进左环岛 / 出左环岛 |
| 20 | 9 | 特殊直行 |
| 21～28 | 11 | 进环岛各方向 |
| 29 / 30 / 31 | 17 / 18 / 19 | 人行横道 / 天桥 / 地下通道 |
| 65 / 66 | 4 / 5 | 向左变道 / 向右变道（第一套图标） |
| 0 / 1 | 9 | 直行 |
| 其他未确认值（19、32、45、54、255 等） | 沿用上一个有效图标；首次无历史则隐藏 | 不再清空箭头 |

要点：

- **201012 固件实测**：图号 2～19 可点亮；31～38 不亮，且会把已有箭头清空。因此已**删除**旧方案里的 `19→33`、`45→31`、`65→38`、`66→37`。
- `handleType4` 读取 `curLinkFormway`（道路形态，1 = 主路）后经 `bendAdjust` 处理 65/66：进入主路持续约 3 秒后切为 9（直行）；非主路连续超过 60 秒兜底切 9；高德动作变化立即生效；导航结束清零。
- 车道前置箭头 `frontLane`（前车道箭头）越界（>15）统一归一到 15。

---

## 五、v1.6 本轮修复（2026-12-27）

1. **图标映射整理**：删除第二套图标特判（19→33、45→31）；65→4、66→5；0/1→9；未知值沿用上一有效图标（`sLastGoodMap`），结束时清零。
2. **道路形态状态机**：`bendAdjust` 处理 65/66 长时间保持的问题；修正 60 秒兜底常量写法（原 `const-wide/16 0xea60` 在 16 位有符号数下会变成负数，已改为 `const-wide/32`）。
3. **车道箭头**：前车道箭头越界归一为 15。
4. **摄像头与限速通道**（承接 a38 / slim9）：
   - `type28` 改为 `onCameraDistance(距离, 1, 样式)`，限速单独走 `onLimitSpeed(距离, 限速值)`；
   - `type8` 文本兜底改为通用电子眼样式 1；
   - `type21` 读取 `cameraExtData[].subCameraExt[]`，按优先级选样式：红绿灯 2 ＞ 公交 4 ＞ 应急 5 ＞ 通用电子眼 1；
5. **服务区**：
   - `type21` 首次进入 2000 米内发图标 13；
   - `NaviInfoManager.onStepInfo` 对 13～16（服务区、收费站、终点、隧道）跳过 500 / 800 米降级阈值。

---

## 六、v1.7 修复（2026-12-30）

1. **`flush err` 根因**：假高德注册后立即从 Binder 线程推首帧：`Link$2.onTransact → HudFrame.parse → HudFrame.flush → ToDeviceCodec → BluetoothModel.getInstance → new SppBluetooth`。`SppBluetooth` 里两处无参 `new Handler()` 要求当前线程有 Looper，Binder 线程没有 → `RuntimeException: Can't create handler inside thread that has not called Looper.prepare()`，被 `HudFrame.flush` 的 `catch Throwable` 吞成 `flush err`。首帧后 `BluetoothModel` 单例已建好，所以每个进程最多出现 1 次。
2. **修法**：两处改为 `Handler(Looper.getMainLooper())`——`SppBluetooth.<init>` 的 `m_appInitOkHandler` 与 `startConnectTimeoutHandler()` 的 `mHandler`（构造函数 `.registers 4 → 5`）。不改帧解析、图标映射、导航状态逻辑。
3. **精简版死重 `.so`**：精简版 dex 中没有任何代码加载 8 个 `lib/armeabi/*.so`（`loadLibrary` 0 次），slim11 删除它们并重签（6,257,883 → 5,261,973 字节）；完整版仍依赖这些第三方 32 位库，予以保留。
4. **验证**（API 37.2 x86_64 模拟器，全量 18 份日志）：18/18 完成、回调 11774/11774、`flush err`=0、FATAL=0、crash 缓冲空；`onStepInfo`/HUD 帧 4835/4835；17/18 份帧序列与旧版逐条一致，r18 少 2 帧是 `ensureNaviOn` 5 秒保护线的边界（约 4.98s 被抑制、5.01s 恢复），非解析错误；T4 映射完全一致。完整版 a40 与 a39 的字节码差异仅在 `SppBluetooth`（判读自 baksmali：5,454 个类仅此 1 个不同），未单独在模拟器跑回放。

---

## 七、验证情况（v1.6）

- 针对性验证脚本全部通过：
  - `verify_camera_fix.py`：11 项通过 / 0 失败（摄像头、限速、服务区、13～16 不降级）
  - `verify_icon_hold.py`：图标映射与「沿用上一有效图标」通过
  - `verify_frontlane_fix.py`：前车道箭头越界归一通过
  - `verify_bend_adjust.py`：道路形态状态机通过
- 4 份真实导航日志离线回放（两版源码 + 两个新包内字节码回读）：调用 **13,878** 次，应用异常 **0**，固件异常 **0**，生成帧 **9,951**。
- 包内字节码与源码行为逐调用一致（`probe_1217` 共 7,612 次调用无分歧）。
- 安装包：`zipalign` 通过，`apksigner` v1/v2/v3 校验通过，包内 `classes.dex` 与编译产物逐字节一致，其余资源与底包逐字节一致。

> 说明：本轮只做离线验证，未连接手机实装。

---

## 八、仓库结构

```
carassist-hud-bridge/
├── README.md                     本文件
├── LICENSE                       代码 MIT，文档 CC BY 4.0
├── dist/                         自编译测试安装包（个人研究用）
│   ├── carassist-LinkSDK-a39.apk      完整版（v1.6）
│   ├── carassist-LinkSDK-a40.apk      完整版（最新）
│   ├── carassist-LinkSDK-slim12.apk   精简版（最新）
│   └── a36 / a37 / slim6 / slim8 / slim9 / slim10（历史版本）
├── docs/                         研究文档
│   ├── 固件图标语义-2026-12-13.md
│   ├── 图标映射-重定义-2026-12-13.md
│   ├── 高德IconType定义-2026-12-13.md
│   ├── 脱离真机测试台-Dalvik解释器说明.md
│   └── slim/                     精简版修复与复检报告
└── tools/                        纯 Python 工具
    ├── dvm.py                    Mini Dalvik 解释器（离线执行 smali/字节码）
    ├── analyze_t4.py             导航日志 type4 分析
    ├── analyze_junction.py       路口换段分析
    ├── analyze_speed_dt.py       帧间隔统计
    ├── gen_nav.py                合成导航日志
    ├── build_a37.py              完整版构建脚本
    └── slim/                     精简版构建脚本与 Java 替身源码
```

> `build/`、`slim-build/`、签名密钥与真实日志均为本地构建/验证用，不入库。

---

## 九、文档索引

| 想看什么 | 看这份 |
|---|---|
| 201012 固件每个图标是什么 | [`docs/固件图标语义-2026-12-13.md`](docs/固件图标语义-2026-12-13.md)（2026-12-27 已更正：33 个图标、cameraType3 = 应急车道） |
| 高德 `IconType` 0..54 枚举定义 | [`docs/高德IconType定义-2026-12-13.md`](docs/高德IconType定义-2026-12-13.md) |
| 如何在电脑上不接真机跑验证 | [`docs/脱离真机测试台-Dalvik解释器说明.md`](docs/脱离真机测试台-Dalvik解释器说明.md) |
| 图标映射旧方案（历史记录，已过期） | [`docs/图标映射-重定义-2026-12-13.md`](docs/图标映射-重定义-2026-12-13.md) —— **当前映射以本 README 为准** |
| 精简版必修项与修复说明 | [`docs/slim/精简版-必修与应该修-修复说明-2026-12-26.md`](docs/slim/精简版-必修与应该修-修复说明-2026-12-26.md) |
| slim12 `flush err` 修复记录（2026-12-30） | [`docs/slim/slim12-flush修复-2026-12-30.md`](docs/slim/slim12-flush修复-2026-12-30.md) |

---

## 十、常用命令

```bash
python tools/analyze_t4.py probe.log        # type4 帧率 / 距离步长分析
python tools/analyze_speed_dt.py probe.log  # 按车速统计帧间隔
python tools/analyze_junction.py probe.log  # 路口换段时距离残留
python tools/gen_nav.py out.log             # 生成 probe.log 格式的合成数据
```

`dvm.py` 直接读取 `smali`（反编译出的汇编文本）逐条执行，用于在电脑上验证逻辑。输入日志与 `smali` 文件请自备。

---

## 十一、版本历史

| 版本 | 日期 | 内容 |
|---|---|---|
| **v1.7** | 2026-12-30 | 完整版 **a40** / 精简版 **slim12**：修 `SppBluetooth` 两处无参 `Handler()`（改主线程 Looper），消除 Binder 线程首帧 `flush err`；精简版删掉 8 个未使用的 `lib/armeabi/*.so`（slim11 阶段，体积 6.26 MB → 5.15 MB） |
| **v1.6** | 2026-12-27 | 完整版 **a39** / 精简版 **slim10**：图标映射整理、未知值沿用上一有效图标、道路形态状态机与 60 秒兜底常量修正、车道箭头越界归一；补齐服务区图标 13 与 13～16 跳过距离降级；承接摄像头/限速通道修复 |
| v1.5 | 2026-12-26 | 精简版 slim9：补齐 `BDVoiceModel.parseAsrResult`（语音识别结果解析）静态方法与 `EventManager`、`EventManagerFactory`（事件管理器/工厂）替身签名 |
| v1.4 | 2026-12-25 | 完整版 a37：修 `HandlerThread.quit()` 返回类型（`quit()Z`） |
| v1.3 | 2026-12-25 | 精简版 slim8：修 `quit()` 签名 + `initAmapWidget` 空指针 |
| v1.2 | 2026-12-25 | 完整版 a36：修 `onDestroy` 的 `quitSafely()/quit()` 崩溃（该版 `quit()` 签名有误，已被 a37 取代） |
| v1.1 | 2026-12-25 | 精简版 slim6：从 a35 精简至约 6.25 MB，去内置高德/百度语音，保留 HUD 主链路与车况界面 |
| v1.0 | 2026-12-13 | 初始版本 a33：限速只随电子眼播报下发、路口距离修正、图标映射重定义 |

---

## 十二、常见问题

**问：为什么不开源原包或高德包？**
答：涉及第三方版权与隐私（含 GPS 坐标与路线），故不入库。仓库只放自研代码、去敏文档与个人改版测试包。

**问：没有真机怎么验证？**
答：用 `tools/dvm.py` 直接执行反编译产物，配合真实日志回放与合成数据，覆盖大部分逻辑边界；再结合 201012 固件的离线渲染验证显示效果。

**问：支持 201013 吗？**
答：不支持。本项目只针对固件 `HUDBABF0`、版本 `20201012`。

---

## 许可

- 代码（`tools/`）：MIT，见 [LICENSE](LICENSE)。
- 文档（`docs/`）：CC BY 4.0。

## 致谢

由对 HUD 导航数据链路的个人逆向研究整理；字段与图标语义均为观察与推断，仅供参考。如涉及侵权请告知删除。
