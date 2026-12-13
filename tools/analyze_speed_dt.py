# -*- coding: utf-8 -*-
"""按车速分组统计 type4 帧间隔 + dump(HUD FRAME) 帧间隔，看低速是否更新变慢导致冻结。"""
import io
import json
import re
import statistics
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
LOG = sys.argv[1] if len(sys.argv) > 1 else r"tmp\probe_1212_before.log"

t4 = []        # (ts, seg, speed)
dumpf = []     # (ts, dist)  from HUD FRAME dump
for lb in io.open(LOG, "rb").read().split(b"\n"):
    if not lb:
        continue
    m = re.match(rb"^(\d+)", lb)
    if not m:
        continue
    ts = int(m.group(1))
    text = lb.decode("utf-8", "replace")
    # dump HUD FRAME
    if "HUD FRAME" in text:
        mm = re.search(r"dist=(\d+)", text)
        if mm:
            dumpf.append((ts, int(mm.group(1))))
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
            t4.append((ts, seg, d.get("speed", -1)))

print("log:", LOG)
print("type4 frames=%d  dump(HUD FRAME)=%d" % (len(t4), len(dumpf)))


def analyze(name, rows, spd_idx):
    buckets = [("0-20", 0, 20), ("20-35", 20, 35), ("35-60", 35, 60), (">=60", 60, 999)]
    print("\n== %s 帧间隔(秒) 按车速分组 ==" % name)
    for label, lo, hi in buckets:
        dts = []
        for i in range(1, len(rows)):
            sp = rows[i - 1][spd_idx]
            if lo <= sp < hi:
                dt = (rows[i][0] - rows[i - 1][0]) / 1000.0
                if 0 < dt < 30:  # 排除停车大间隔
                    dts.append(dt)
        if dts:
            over15 = sum(1 for x in dts if x > 1.5) / len(dts) * 100
            print("  %-6s n=%-4d 中位=%.2fs 均值=%.2fs  >1.5s占比=%.0f%%  max=%.2f"
                  % (label, len(dts), statistics.median(dts), statistics.mean(dts), over15, max(dts)))
        else:
            print("  %-6s n=0" % label)


analyze("type4", t4, 2)


def analyze_dump():
    dts = [(dumpf[i][0] - dumpf[i - 1][0]) / 1000.0 for i in range(1, len(dumpf))]
    dts = [x for x in dts if 0 < x < 30]
    if dts:
        h = Counter()
        for x in dts:
            if x < 0.6:
                h["<0.6"] += 1
            elif x < 1.2:
                h["0.6-1.2"] += 1
            elif x < 2:
                h["1.2-2"] += 1
            else:
                h[">=2"] += 1
        print("\n== dump(HUD FRAME,实际发给HUD) 帧间隔分布 ==")
        print("  n=%d 中位=%.2fs 直方图=%s" % (len(dts), statistics.median(dts), dict(h)))


analyze_dump()

# 低速(20-35)且 dist<40 时，dump 帧间隔
print("\n== 低速段 dump dist 序列抽样(seg<60) ==")
cnt = 0
for i in range(1, len(dumpf)):
    ts, dist = dumpf[i]
    if dist < 60:
        dt = (ts - dumpf[i - 1][0]) / 1000.0
        if 0 < dt < 30:
            print("  dist=%3d  dt=%.2fs" % (dist, dt))
            cnt += 1
            if cnt > 40:
                break
