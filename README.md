# carassist-hud-bridge

> HUD × 高德导航 的**研究笔记 + 自研工具**集合。

## ⚠️ 免责声明（务必先读）

- 本项目**仅供学习与研究**。
- **不包含任何厂商二进制、素材或原始数据**：没有 APK、PAK、SO、DEX、图标、日志、密钥。
- **不提供、也不鼓励**对任何 App 的破解、改版或分发。
- 与高德（Amap）、carassist 及任何硬件厂商**无关**，未获其授权或背书。
- 使用者需自行确保行为符合当地法律与各厂商服务条款；作者不承担任何责任。

## 内容

### `docs/` 研究笔记
- **图标映射-重定义**：`curManeuverID` → HUD 固件图标的映射（依据高德 `IconType` 官方枚举）。
- **固件图标语义**：HUD `naviInfo` 图标逐个语义（含"环岛出口无数字"的结论）。
- **高德 IconType 定义**：`IconType` 0..54 完整枚举与中文语义。
- **脱离真机测试台·Dalvik 解释器说明**：如何用解释器在 PC 上跑编译产物。

### `tools/` 自研工具（纯 Python，无厂商依赖）
- `dvm.py`：Mini Dalvik 解释器——直接执行 `baksmali` 反编译出的 smali，做逻辑验证而不用真机。
- `analyze_t4.py` / `analyze_junction.py` / `analyze_speed_dt.py`：导航日志 / 距离 / 帧率分析。
- `gen_nav.py`：生成合成导航数据（`probe.log` 格式）用于边界测试。

## 用法（需自备输入；本仓库不附带任何数据）

```bash
# 分析一份 probe.log 的时间序列 / 距离
python tools/analyze_t4.py <your_probe.log>

# 生成合成导航数据
python tools/gen_nav.py out.log
```

`dvm.py` 需要一个 `baksmali` 反编译出的 `HudFrame.smali` 才能演示，输入请自备。

## 下载

- **最新 APK**：[`dist/carassist-hud-a33.apk`](dist/carassist-hud-a33.apk)（约 50MB，2026-12-13 构建）
- 也可到仓库右侧 **Releases** 页面下载（如已发布）。

## 安装与使用

> ⚠️ 仅供个人学习测试，**请勿商业分发**。改版 APK 内含第三方资源，风险自担。

### 安装
1. 从本仓库 `dist/`（或 GitHub Releases）下载 APK。
2. 传到 Android 手机，允许「未知来源」安装。

### 使用
1. 打开 carassist，按提示授予「通知使用权 / 前台服务」。
2. 打开高德地图开始导航（或"模拟导航"），carassist 会自动连接 HUD 并推送数据。
3. HUD 显示转向图标 / 距离 / 车道 / 限速 / 电子眼等。

### 依赖
- HUD 固件 201012；高德地图 App；HUD←蓝牙→手机。

## 许可

- **代码**（`tools/`）：MIT，见 [LICENSE](LICENSE)。
- **文档**（`docs/`）：CC BY 4.0。

## 致谢 / 说明

本项目由对 HUD 导航数据链路的个人逆向研究整理而成；所有字段/图标语义均为**观察与推断**，仅供参考，不保证与任何厂商的官方实现一致。
