# HUD × 高德 导航桥接（carassist-hud-bridge）

> 把高德地图的导航数据，解析并转发到汽车 **HUD（抬头显示）** 的研究笔记 + 自研工具集。
> 在 PC 上用自研 **Dalvik 解释器**直接跑 Android 编译产物做验证，**无需真机**。

> **🎯 适用范围：仅适用于「马自达 · 信界（Sinjet）」HUD（固件 201012）；其它车型 / HUD 不保证兼容。**
> **✅ 实测状态：已在马自达信界 HUD 上实测通过；HiCar 推送正常。**

`平台: Android` · `车型/HUD: 马自达信界` · `HUD 固件: 201012` · `语言: Python / Smali` · `许可: MIT + CC-BY`

---

## 目录

- [⚠️ 免责声明](#️-免责声明)
- [项目简介](#项目简介)
- [功能特性](#功能特性)
- [工作原理（数据链路）](#工作原理数据链路)
- [仓库结构](#仓库结构)
- [下载](#下载)
- [安装与使用](#安装与使用)
- [文档索引](#文档索引)
- [工具说明](#工具说明)
- [HUD 图标映射摘要](#hud-图标映射摘要)
- [版本历史](#版本历史)
- [常见问题](#常见问题)
- [许可](#许可)

---

## ⚠️ 免责声明

- 本项目**仅供个人学习与研究**。
- **代码库不含任何厂商二进制/素材**（PAK、SO、DEX、图标、日志、密钥均不入库）；`dist/` 内 APK 为**基于原包改版的个人自测包**，仅供个人学习与研究，请勿商业分发或二次传播。
- **不提供、也不鼓励**对任何 App 的破解、改版、传播；请遵守当地法律与各厂商服务条款。
- 与高德（Amap）、carassist 及任何硬件厂商**无关**，未获授权或背书；风险自负。
- 文中所有字段/图标语义均为**观察与推断**，可能与官方实现不一致，仅供参考。

---

## 项目简介

汽车 HUD 通过蓝牙/广播从手机端获取导航提示（转向箭头、到路口距离、车道、限速、电子眼等）。
本项目围绕 **「高德地图 App → carassist → HUD」** 这条链路：

1. 分析高德 App 下发的导航数据（`datas` 里的各种 `type`）；
2. 把这些数据映射成 HUD 能显示的图标/距离/帧；
3. 提供一个 **PC 端 Dalvik 解释器**，直接执行反编译产物（`smali`）来验证逻辑，**不依赖真机**；
4. 记录完整的图标语义、`IconType` 定义、字段清单，作为公开的参考资料。

> 目标固件：HUD `201012`（`naviInfo.pak` 34 个图标，`turnArrow 2..19 / 31..38` 等）。

---

## 功能特性

本版本（v1.0）包含三项核心改动：

- **限速只随「电子眼播报」下发** — 普通路段的限速不再显示/蜂鸣，仅当导航播报「XX 米处有测速拍照/电子眼」时才发限速与电子眼帧。
- **路口距离修正** — 修复距离外推的方向错误 + 加入可调偏移，使 HUD 在到达路口时距离≈0、并平滑刷新（250ms 级）。
- **图标映射重定义** — 按高德官方 `IconType` 修正环岛进/出、右掉头、特殊直行、桥等映射（详见映射表）。

---

## 工作原理（数据链路）

```
高德地图 App（导航引擎）
   │  下发 JSON 数据包  datas = [ {type, data}, ... ]
   ▼
carassist（手机端服务，解析 type）
   │  把需要的字段映射成 HUD 帧
   ▼
HUD（MCU 固件）
   │  按图号加载 turnArrow_N.png / speedLimit.png 等显示
   ▼
挡风玻璃（转向图标 · 距离 · 车道 · 限速 · 电子眼）
```

常见 `type`（本项目的观察结果，非官方文档）：

| type | 内容 | HUD 用途 |
|---|---|---|
| 4 | 导航快照（距离/转向/全程/路名） | 转向图标 + 距离 |
| 5 | 转向事件 | 图标 |
| 8 | 语音播报文本 | 限速/电子眼/服务区提示 |
| 14 | 车道 | 车道高亮 |
| 21 | 结构化导航（服务区/红绿灯/下一动作） | 服务区/ETC 提示 |
| 27 / 28 / 29 | 路段限速 / 电子眼 / 限速+距离 | 限速帧、电子眼帧 |

---

## 仓库结构

```
carassist-hud-bridge/
├── README.md                 # 本文件
├── LICENSE                   # 代码 MIT / 文档 CC-BY-4.0
├── .gitignore                # 挡住 apk/pak/so/dex/log/keystore
├── docs/                     # 研究笔记（去敏）
│   ├── 图标映射-重定义-2026-12-13.md
│   ├── 固件图标语义-2026-12-13.md
│   ├── 高德IconType定义-2026-12-13.md
│   └── 脱离真机测试台-Dalvik解释器说明.md
├── tools/                    # 纯 Python 自研工具
│   ├── dvm.py                # Mini Dalvik 解释器（核心）
│   ├── analyze_t4.py         # 导航日志 type4/距离时间序列分析
│   ├── analyze_junction.py   # 路口换段/距离残留分析
│   ├── analyze_speed_dt.py   # 按车速分组统计帧间隔
│   ├── gen_nav.py            # 合成导航数据（probe.log 格式）
│   └── slim/                 # 2026-12-25 精简版构建脚本与 Java 桩源码
├── docs/slim/                # 精简版复检 / 真机崩溃 / 模拟报告
└── dist/                     # 自编译测试 APK（见 Releases）
    ├── carassist-LinkSDK-a37.apk
    ├── carassist-LinkSDK-slim8.apk
    └── carassist-LinkSDK-slim9.apk
```

---

## 下载

- **精简版 APK（推荐）**：[`dist/carassist-LinkSDK-slim9.apk`](dist/carassist-LinkSDK-slim9.apk)（6,257,883 B，2026-12-26 构建；SHA-256 `21cf0437…827bf32`）
  - 在 slim8 基础上补齐 `BDVoiceModel.parseAsrResult()`（语音识别结果解析）、`EventManager`（语音事件管理器）、`EventManagerFactory`（事件管理器工厂）的替身接口签名
  - HUD 主链路 `HudFrame`（HUD 主帧处理类）未改；4 份真实日志仿真结果前后逐字节一致；v1/v2/v3 签名校验通过；**尚未真机验证**
  - 与 slim8 同包名、同签名、同 versionCode，可直接覆盖安装；**仅个人研究，勿分发**
- **完整版 APK**：[`dist/carassist-LinkSDK-a37.apk`](dist/carassist-LinkSDK-a37.apk)（52,691,650 B，2026-12-25 构建；SHA-256 `0269ce06…242c9d48`）
  - 在 a36 基础上仅修 `HandlerThread.quit()V` → `quit()Z` + `move-result v0`（同 slim8 的签名修复），其余功能/资源/图标与原包完全一致
- 或到仓库 **Releases** 页面下载：[`v1.5`](https://github.com/MarkLin99/SinjetHUD-Amap/releases/tag/v1.5)（含 slim9 精简版；a37 完整版见 v1.4）。

> APK 为个人自测包，仅供个人测试。

---

## 安装与使用

### 安装
1. 从 [下载](#下载) 获取 APK。
2. 传到 Android 手机，允许「未知来源」安装。

### 使用（授权一次，之后自动拉起）
1. 首次安装后打开一次车载助手（carassist / HUD helper），按提示授予**通知使用权**（设置 → 通知 → 通知使用权 → 勾选车载助手），并允许蓝牙 / 前台服务权限。
2. 之后**无需每次手动打开**：平时进程只保留一个系统绑定的 `NotificationListener`（无通知栏图标）。
3. 打开高德地图开始导航时，高德通知（`com.autonavi.minimap`）会触发 `NotificationListener` **自动拉起**车载助手服务 → 自动 bind 高德 LinkSDK、连接 HUD，HUD 显示转向图标 / 距离 / 车道 / 限速 / 电子眼等。
4. 导航结束会自动清屏、服务约 30 秒后自停，回到只剩 `NotificationListener` 的待命状态；即使划掉任务或进程被系统回收，系统重绑 `NotificationListener` 后，下一次导航仍会自动拉起。

> 华为等 ROM 建议把车载助手加入「自启动 / 后台运行」白名单，避免后台被限制。

### 依赖
- **马自达 · 信界（Sinjet）HUD**（固件 201012）；
- 高德地图 App；
- HUD ←蓝牙→ 手机。

---

## 文档索引

| 想看什么 | 看这份 |
|---|---|
| 图标怎么映射（含渲染图） | [图标映射-重定义](docs/图标映射-重定义-2026-12-13.md) |
| 固件每个图标是什么 | [固件图标语义](docs/固件图标语义-2026-12-13.md) |
| 高德 IconType 0..54 定义 | [高德IconType定义](docs/高德IconType定义-2026-12-13.md) |
| PC 上怎么不接真机跑验证 | [脱离真机测试台](docs/脱离真机测试台-Dalvik解释器说明.md) |
| 精简版本次修复与验证 | [必修与应该修修复说明](docs/slim/精简版-必修与应该修-修复说明-2026-12-26.md) |

---

## 工具说明

全部为**纯 Python**（无第三方二进制依赖，`dvm.py` 仅用标准库）。

### `dvm.py` — Mini Dalvik 解释器
直接读取 `baksmali` 反编译出的 `smali`（= 编译产物）并**逐条执行**，用于在 PC 上验证逻辑（无需真机）。
> 需要一个 `HudFrame.smali` 之类的目标类作为输入（请自备，仓库不含）。

### 日志分析
```bash
python tools/analyze_t4.py <probe.log>          # type4 帧率/距离步长
python tools/analyze_speed_dt.py <probe.log>    # 按车速分组统计帧间隔
python tools/analyze_junction.py <probe.log>    # 路口换段时距离残留
```

### 合成数据
```bash
python tools/gen_nav.py out.log                 # 生成 probe.log 格式的合成导航数据
```

> 说明：这些工具是"方法论示例"，输入日志/类文件请自备；仓库不含任何真实日志（隐私）。

---

## HUD 图标映射摘要

`curManeuverID`（高德 IconType）→ HUD 固件图号，核心几条：

| 输入 | 图号 | 含义 |
|---|---|---|
| 2..16 | 原样 | 转向/事件（左转/右转/…/隧道），与官方 1:1 |
| 17 / 18 / 19 | 11 / 12 / 33 | 进左环岛 / 出左环岛 / 右掉头 |
| 20 | 9 | 特殊直行 |
| 21..28 | 11 | 进环岛各方向 |
| 29 / 30 / 31 | 17 / 18 / 19 | 人行横道 / 天桥 / 地下通道 |
| 45 | 31 | 桥（高架桥近似） |
| 65 / 66 | 38 / 37 | 向左/右变道 |

完整表见 [图标映射-重定义](docs/图标映射-重定义-2026-12-13.md)。

---

## 版本历史

### v1.5（2026-12-26）· 精简版 slim9：补齐替身接口签名
- 恢复 `BDVoiceModel.parseAsrResult()` 为静态方法（语音识别结果解析），并补齐 `EventManager`（语音事件管理器）/ `EventManagerFactory`（事件管理器工厂）的接口签名
- HUD 主链路 `HudFrame` 未改；4 份真实日志仿真、8 个结果文件与修复前逐字节一致
- `--mode release` 构建及 v1/v2/v3 签名校验通过；尚未真机验证
- 附 `dist/carassist-LinkSDK-slim9.apk`（sha256 `21cf0437…827bf32`）

### v1.4（2026-12-25）· 完整版 a37：修 quit() 签名
- a36 同病（`quit()V` 应为 `quit()Z`）→ 同一处改 `quit()Z` + `move-result v0`
- a36_verify_misc 6/0、a36_golden 4/4 0 diff；与 a36 只差 CarAssistService.smali 1 个文件
- 附 `dist/carassist-LinkSDK-a37.apk`（sha256 `0269ce06…242c9d48`）

### v1.3（2026-12-25）· 精简版 slim8：修 quit 签名 + initAmapWidget NPE
- 真机根因 1：`HandlerThread.quit()V` 签名错（`quit()` 真实签名 `()Z`）→ `NoSuchMethodError` at `CarAssistService.onDestroy:206`（slim3–slim7 都有）→ 改 `quit()Z` + `move-result v0`
- 真机根因 2：v4 空布局导致 `MainActivity.initAmapWidget` 的 findViewById 返回 null → NPE → `finish()` → 卡启动页 → 整个方法改 `return-void`
- golden 4/4 0 diff、verify 147/0、replay exceptions=0；真机安装启动进 MainActivity 正常
- 附 `dist/carassist-LinkSDK-slim8.apk`（sha256 `b4713698…821e492`）

### v1.2（2026-12-25）· 完整版 a36 崩溃修复
- 仅改 `CarAssistService.onDestroy`：`quitSafely()` → `quit()`（a35 在华为 Android12 上必崩）
- ⚠️ 此版修复无效：`quit()V` 返回类型写错（应为 `()Z`），仍崩（见 v1.3 / v1.4）
- 5453/5454 个类与原 a35 逐字节一致；golden 4/4 0 diff；verify 6/0
- 附 `dist/carassist-LinkSDK-a36.apk`

### v1.1（2026-12-25）· 精简版
- 从 a35 精简：52.7 MB → 6.25 MB（−88.1%），保留导航 HUD 主链路 / OBD / 车况 6 类 / 车门浮层 / 车速仪表页 / 胎压页与配对
- 语音：百度语音 → Android 系统 `TextToSpeech`（车况 6 类：门/手刹/安全带/水温/电压/胎压）
- 删内置高德导航、百度语音助手、百度导航、讯飞、neonui；首页「高德导航 / 百度导航」卡片隐藏；关闭 `probe.log` 全量落盘
- 真机崩溃修复：`HandlerThread.quitSafely()` → `quit()`（华为 Android 12 上 `NoSuchMethodError`）
- golden 4/4 0 diff、verify 147/0、真机固件 201012 上 HUD 主链路可用
- 附 `dist/carassist-LinkSDK-slim6.apk`、`tools/slim/`、`docs/slim/`

### v1.0（2026-12-13）
- 限速只随「电子眼播报」下发（普通限速不再显示/蜂鸣）
- 路口距离：修正外推 bug + 20m 偏移，到路口 ≈ 0、250ms 平滑
- 图标映射重定义：环岛进/出、右掉头、特殊直行、桥
- 附 `dist/carassist-hud-a33.apk`（已被 a36 替代）

---

## 常见问题

**Q：为什么不直接开源原始 APK / 高德包？**
A：涉及第三方版权与隐私（含 GPS/路线），故不入库。仓库只放自研代码与去敏文档。

**Q：没有真机怎么验证？**
A：用 `tools/dvm.py` 直接跑反编译产物 + `gen_nav.py` 合成数据，覆盖大多数逻辑边界。

---

## 许可

- **代码**（`tools/`）：MIT，见 [LICENSE](LICENSE)。
- **文档**（`docs/`）：CC BY 4.0。

## 致谢

由对 HUD 导航数据链路的个人逆向研究整理；字段与图标语义均为观察/推断，仅供参考。如涉及侵权请告知删除。
