# 脱离真机测试台 · Dalvik 解释器说明

> 2026-12-12 建成。目标：改完 smali/编译 dex 后，**在 PC 上直接回放真实日志验证**，不用等车、不用连 HUD、不用连手机。

## 一、这是什么

一个 **Mini Dalvik 解释器**（`tmp/dvm.py`），直接读 baksmali 出来的 **smali**（= 编译产物的反汇编）并**逐条执行**。

**关键区别**：不是"人照着 smali 重写逻辑"（那种重写有 A36b 前科——重写时下意识把 if 写"对"了，测试是假象），而是**通用执行器直接跑字节码**，忠实于编译产物。

## 二、能做什么

- 加载 `tmp/a9_build2/verify_smali/cn/sinjet/probe/HudFrame.smali`
- 用真实 probe.log 驱动：逐条 type4/type8/type14… 调 `HudFrame.handleTypeXxx`
- 输出 **HudFrame 真正会调用的 NaviInfoManager 方法**（onStepInfo/onLimitSpeed/onCameraDistance/onLaneInfo…）和 Link 日志
- 这就是"App 最终会发给 HUD 的帧序列"

## 三、怎么用

```powershell
$py='~\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py tmp\drive.py tmp\probe_1212_before.log        # 跑并打印事件统计+关键日志
& $py tmp\verify_dvm.py tmp\probe_1211_realonly.log # 跑并对比关键判据
```

改完 smali 的流程变成：
1. 改 smali → `python tmp/build_a31_apk.py`（会重新生成 verify_smali）
2. `python tmp/drive.py <历史日志>` → 看帧序列/判据对不对
3. 对了再装机（真机只做最后确认）

## 四、验证结果（2026-12-12）

### 4.0 全面验证（`tmp/verify_all.py`，24/24 通过）

**单元测试**（逐个方法语义）：
| 项 | 结果 |
|---|---|
| A36c laneFresh 新鲜(29s)=true / 过期(31s)=false | ✅ 方向正确 |
| A39b tickPred(sNaviOn=false) 不发帧 | ✅ |
| A35 isWhitelist 8 个路名（交通西路/104国道/澳门东路=0；桥/隧道/高架/无名/空=1） | ✅ 全对 |
| A35 换路连续8帧→清限速1次 / 桥白名单20帧→不清 | ✅ |
| A40b 电子眼 '八十米拍照'→onCameraDistance(80,1,80) | ✅ |
| A40c '两百五十米'→250 / '一千五百米'→1500 | ✅ |
| A42b 'CAM dist=' 走 Link.logd | ✅ |
| parseNum('八十')=-1 | ✅ **忠实复现原代码 bug**（见 4.3） |

**端到端回放**（两份真实日志）：
| 指标 | 12-12(278min) | 12-11(4735帧) |
|---|---|---|
| A36 keep/clear | 3 / 2 | **11 / 14** |
| A35 换路清限速 | 2 | 8 |
| A33 心跳 | 39 | 567 |
| A39 拦终点帧 | 4 | 8 |
| A40b 电子眼 | 2 | 17 |
| 限速 播报/清0 | 3/4 | 18/12 |
| A32 导航off | 2 | 4 |

**12-11 的 keep=11/clear=14 与 Python 模拟完全一致；12-12 的 keep=3 对应真机实测 keep=0（修复效果）。**

### 4.3 新发现：parseNum 恒返回 -1（原代码 bug，H7 根源）

`parseNum` 的 smali：
```
if-nez p0, :cond_8     # p0 非 null → 跳 :cond_8
invoke String.length ...
:cond_8
const/4 v0, -0x1
return v0              # → 非 null 输入直接返回 -1
```
即**任何非 null 字符串都返回 -1**。这是原代码的真实 bug（比之前 H7 说的 parseDistance 的 if-gtz 更早一层）。
→ `parseDistance` 恒 -1 → handleType8 的 `if (parseDistance > 0)` 恒 false → **type8 永远不改 sDist**（符合 H7）。
→ 但 A40b/A40c 的电子眼距离**不用 parseDistance**（走 `contains("X米")` 地表匹配），所以不受影响。

**这也是解释器忠实性的又一证据**：它连原代码的 parseNum bug 都复现了。旧版 `is_zero` 误判反而"修好"了 parseNum（返回 80），那是假象。

## 五、支持哪些改动验证（15 项里）

| 能测（在 HudFrame） | 测不了（在 CarAssistService 等） |
|---|---|
| A32 A33 A35 A36 A36b A36c A39 A39b A40b A40c A42 A42b A44 | A9（进程拉起）A30（蓝牙退避）A31（startForeground）|

测不了的 3 项要么靠静态字节码核对，要么靠真机（A31 已从真机数据确认不再崩）。

### 4.1 用 12-12 日志（15:07 版真机跑的，含 A36b bug）

| 指标 | 真机 probe.log（15:07 版，A36b bug）| 解释器跑**修复版** dex | 结论 |
|---|---|---|---|
| A36 keep | **0** | **3** | 修复后保住 3 次 ✅ |
| A36 clear | 4 | 2 | — |
| A39 navi off | **4** | **4** | 完全一致 ✅ |
| 限速播报 | 3 条(50/40/60) | 3 次 onLimitSpeed(0,50/40/60) | 一致 ✅ |
| HUD FRAME(真机) vs onStepInfo(解释器) | 439 | 475 | 接近 |

### 4.2 用 12-11 大日志（4735 帧）—— 与 Python 模拟独立对拍

| 指标 | 解释器（读 smali 执行）| Python 模拟（人手写逻辑）| 结论 |
|---|---|---|---|
| **A36 keep** | **11** | **11** | **完全一致** ✅ |
| **A36 clear** | **14** | **14** | **完全一致** ✅ |
| 限速播报 | **18 次** | 18 条 | 一致 ✅ |

**两个完全独立的实现（一个通用执行器跑字节码，一个人手写逻辑），在 4735 帧大日志上结果分毫不差。**
这是解释器忠实性的最强证据——两条互不相关的路径得到同一结果。

**结论**：
- A36 keep 从真机实测 0 → 解释器跑修复版 11（12-11 数据）/ 3（12-12 数据），与 Python 模拟完全吻合 → A36c 修复确实生效
- A39 与真机完全一致 → 解释器忠实
- 从此可在 PC 上验证，不用等车

## 五、支持的指令/类（HudFrame 子集）

- **65 种 opcode**：const*/move*/if*/goto/invoke-{virtual,static,direct}/sget,sput 全系列/new-instance/new-array/aget,aput/算术(含 /2addr,/lit8,3操作数)/cmp-long/int-to-byte/instance-of/check-cast/packed-switch…
- **13 个外部类**：String、StringBuilder、JSONObject、JSONArray、Integer、Class、Throwable、Object（内置实现）+ Link、NaviInfoManager、ToDeviceCodec、SystemClock（桩）

## 六、局限（诚实标注）

1. **只覆盖 HudFrame 这一个类**。若要测别的类（CarAssistService 等）需另写桩/扩展。
2. **不是 ART**：不模拟真实 ART 的 verifier（VerifyError）、GC、线程调度、真实时序。但这些可以用静态检查 + 真机兜底。
3. **JSONObject 用 Python dict 简化**：行为等价于 org.json 的常用方法，但极端情况（NaN、超长数字）可能有差异。
4. **测不到 HUD 固件**：屏幕显示、蜂鸣——那是 HUD MCU 的事，任何 PC 方案都测不到。
5. **性能**：纯 Python 解释，跑 35MB/4735 帧日志约几分钟（可接受，可优化）。

## 七、数据从哪来 —— 能不能完全脱离手机

> 核心：解释器吃「任意 probe.log 格式数据」。所以关键是数据源。分三种数据：

### 7.1 数据池（真实日志，回归金标准）—— **完全 PC**

已有 4 份真实导航日志，共 **8300+ 帧**：

| 日志 | type4 | 限速 | 电子眼 | 车道 | 时长 |
|---|---|---|---|---|---|
| probe_1211_realonly.log | 4735 | 18 | **14** | 48 | 4180 分 |
| probe_realonly.log | 2650 | 10 | 8 | 28 | 3005 分 |
| probe_1212_before.log | 540 | 3 | 0 | 8 | 278 分 |
| probe_1208.log | 368 | 0 | 0 | 4 | 1317 分 |

覆盖：市区 / 高速 / 桥隧 / 换路 / 红绿灯 / 车道 / 限速 / 电子眼。

**用法**：`python tmp/regression.py --save baseline.json`（存基线）
→ 改完代码 `python tmp/regression.py --diff baseline.json`（看有无退化）。
改代码后行为不该变的地方变了，立刻发现。**全程不碰手机。**

### 7.2 合成数据（造边界/新场景）—— **完全 PC**

`tmp/gen_nav.py` 能造一条覆盖各种场景的 probe.log：起步/换路/限速/电子眼(250米)/车道/红绿灯/结束。
已验证：造「红绿灯停车 40 秒」→ 解释器跑出 **A33 心跳 20 次**（40÷2，精确对上）。

**用途**：测以前日志没覆盖的边界（特定距离档、特定换路时机、超长停车…）。**但合成数据只测逻辑，不代表真实高德行为**。

### 7.3 真实新场景（以前没录过的高德播报/路况）—— **PC 造不出**

type4/type8 是**高德 SDK 内部格式**，不是公开 API；当前环境无网，也调不了高德 Web API。
→ 想测"从没见过的真实播报措辞"，只能手机模拟导航录一次（不用车、不用 HUD）。

### 7.4 HUD 实际显示/蜂鸣 —— **必须真机**（任何 PC 方案都测不到）

那是 HUD MCU 固件的行为。

## 八、结论：以后还需要插手机吗

| 场景 | 需要手机吗 |
|---|---|
| 改完代码验证没破坏（回归） | ❌ 不用，数据池回放 |
| 测新功能的边界/极端情况 | ❌ 不用，合成数据 |
| 测从没录过的真实高德播报 | ✅ 需要，模拟导航录一次 |
| 确认 HUD 屏幕实际显示/蜂鸣 | ✅ 需要，接 HUD |
| 确认真实蓝牙传输 | ✅ 需要，接 HUD |

**约 90% 的日常验证可以在 PC 完成。** 只在"验证全新真实场景"或"确认 HUD 显示"时才碰手机，而且用模拟导航（不用车）。

## 九、脚本清单

| 脚本 | 用途 |
|---|---|
| `tmp/dvm.py` | Mini Dalvik 解释器核心 |
| `tmp/drive.py <log>` | 跑单份日志，打印事件+关键日志 |
| `tmp/verify_dvm.py <log>` | 跑单份日志，打印判据统计 |
| `tmp/verify_all.py` | 单元测试 + 两份日志端到端（24 项断言） |
| `tmp/regression.py` | 数据池一键回归（`--save`/`--diff` 对比基线） |
| `tmp/gen_nav.py` | 合成导航数据生成器 |

## 十、和另两条路的关系

| 方案 | 状态 | 适用 |
|---|---|---|
| **Dalvik 解释器（本文）** | ✅ 已建成，实测通过 | 日常验证：改完 smali 直接 PC 回放 |
| jadx+JVM（`tmp/jvmharness/`） | ⚠️ 半成品（handleType4 反编译失败） | 仅部分方法 |
| 高德模拟导航（真机） | ✅ 可用 | 最终确认 + 测 HUD 显示/蜂鸣 |

**推荐流程**：日常用解释器 + 数据池回归（快、无需设备）；发现要测没覆盖的真实场景时用合成数据补；只在最终确认 HUD 显示时用真机（模拟导航，不用车）。
