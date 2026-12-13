# -*- coding: utf-8 -*-
"""量化 type4(segmentRemainDist) 的更新频率与每帧步长，判断路口距离延迟性质。
用法：python tmp/analyze_t4.py [probe.log]
"""
import io
import json
import re
import statistics
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
LOG = sys.argv[1] if len(sys.argv) > 1 else r"tmp\probe_1212_before.log"
raw = io.open(LOG, "rb").read().split(b"\n")

rows = []  # (ts, seg, speed, mv, routeRemain)
for lb in raw:
    if not lb:
        continue
    m = re.match(rb"^(\d+)", lb)
    if not m:
        continue
    ts = int(m.group(1))
    text = lb.decode("utf-8", "replace")
    mi = text.find("[LINK] ")
    if mi < 0:
        continue
    try:
        env = json.loads(text[mi + 7:])
    except Exception:
        continue
    if not isinstance(env, dict):
        continue
    datas = env.get("datas")
    if not isinstance(datas, str):
        continue
    try:
        arr = json.loads(datas)
    except Exception:
        continue
    if not isinstance(arr, list):
        continue
    for it in arr:
        if isinstance(it, dict) and it.get("type") == 4:
            d = it.get("data")
            if isinstance(d, str):
                try:
                    d = json.loads(d)
                except Exception:
                    d = {}
            if not isinstance(d, dict):
                d = {}
            seg = d.get("segmentRemainDist", d.get("segment_remain_dist", d.get("segRemainDis")))
            if seg is None:
                continue
            rows.append((ts, seg, d.get("speed", -1), d.get("curManeuverID", -1), d.get("routeRemainDist", -1)))

print("log:", LOG)
print("type4 frames:", len(rows))
if not rows:
    sys.exit(0)
t0 = rows[0][0]
print("span: %.1f s" % ((rows[-1][0] - t0) / 1000.0))

dts = [(rows[i][0] - rows[i - 1][0]) / 1000.0 for i in range(1, len(rows))]
h = Counter()
for dt in dts:
    if dt < 0.6:
        h["<0.6s"] += 1
    elif dt < 1.2:
        h["0.6-1.2s"] += 1
    elif dt < 2:
        h["1.2-2s"] += 1
    elif dt < 3:
        h["2-3s"] += 1
    else:
        h[">=3s"] += 1
print("dt(帧间隔) 直方图:", dict(h))
print("dt median=%.3f mean=%.3f min=%.3f max=%.3f" % (
    statistics.median(dts), statistics.mean(dts), min(dts), max(dts)))

# 同段内递减样本：0<dd<200 且 0<speed<200
same = []
stalls = []  # (dt>1.5 或 dd==0 的段)
for i in range(1, len(rows)):
    dt = (rows[i][0] - rows[i - 1][0]) / 1000.0
    dd = rows[i - 1][1] - rows[i][1]
    sp = rows[i - 1][2]
    if dt > 0 and 0 < dd < 200 and 0 < sp < 200:
        same.append((dt, dd, sp))

if same:
    steps = [dd for dt, dd, sp in same]
    vmeas = [dd / dt * 3.6 for dt, dd, sp in same]
    spd = [sp for dt, dd, sp in same]
    abserr = [abs(vi - si) for vi, si in zip(vmeas, spd)]
    print("\n同段递减样本: %d" % len(same))
    print("  每帧距离步长 ddist: median=%.1f m  mean=%.1f m" % (statistics.median(steps), statistics.mean(steps)))
    print("  实测算速 vs 记录speed 绝对误差: median=%.1f km/h" % statistics.median(abserr))
    vmed = statistics.median(spd)
    dtmed = statistics.median(dts)
    print("  中位车速=%.0f km/h，中位帧间隔=%.2fs ⇒ 单帧最大滞后 ≈ %.1f m" % (vmed, dtmed, vmed / 3.6 * dtmed))

print("\n-- 前 40 帧序列 --")
for i in range(min(40, len(rows))):
    ts, seg, sp, mv, rd = rows[i]
    dt = (ts - rows[i - 1][0]) / 1000.0 if i > 0 else 0
    dd = rows[i - 1][1] - seg if i > 0 else 0
    print("  t=%6.1f  dt=%.2f  seg=%6d  d=%+5d  speed=%3d  mv=%2d  routeRemain=%d"
          % ((ts - t0) / 1000.0, dt, seg, dd, sp, mv, rd))
