# -*- coding: utf-8 -*-
"""分析路口处 segmentRemainDist 的残留：看 maneuver 切换前最后的距离值。
用法：python tmp/analyze_junction.py [probe.log]
"""
import io
import json
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
LOG = sys.argv[1] if len(sys.argv) > 1 else r"tmp\probe_1212_before.log"
rows = []
for lb in io.open(LOG, "rb").read().split(b"\n"):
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
            rows.append((ts, seg, d.get("speed", -1), d.get("curManeuverID", -1)))

print("log:", LOG, " type4 frames:", len(rows))
if not rows:
    sys.exit(0)

changes = []
for i in range(1, len(rows)):
    if rows[i][3] != rows[i - 1][3] or (rows[i][1] - rows[i - 1][1] > 40):
        changes.append(i)
print("maneuver/换段 次数:", len(changes))

trail = [rows[i - 1][1] for i in changes]
if trail:
    trail.sort()
    n = len(trail)
    def pct(p):
        return trail[min(n - 1, int(n * p))]
    print("换段前最后 seg: min=%d p10=%d 中位=%d p90=%d max=%d"
          % (trail[0], pct(0.1), trail[n // 2], pct(0.9), trail[-1]))
    c = Counter()
    for x in trail:
        if x < 15:
            c["<15m"] += 1
        elif x < 30:
            c["15-30m"] += 1
        elif x < 50:
            c["30-50m"] += 1
        elif x < 100:
            c["50-100m"] += 1
        else:
            c[">=100m"] += 1
    print("换段前最后 seg 分布:", dict(c))

print("\n== 低速(<35km/h)且 seg<60 的帧（临近路口）==")
cnt = 0
for ts, seg, sp, mv in rows:
    if 0 <= sp < 35 and 0 < seg < 60:
        print("  seg=%3d speed=%2d mv=%d" % (seg, sp, mv))
        cnt += 1
        if cnt > 40:
            break
print("  (共 %d 条，仅列前 40)" % cnt)

print("\n== 前 15 个换段点上下文（前5帧 + 换段帧）==")
for i in changes[:15]:
    print("--- change @frame %d ---" % i)
    for k in range(max(0, i - 5), min(len(rows), i + 2)):
        ts, seg, sp, mv = rows[k]
        mark = "  << 换段" if k == i else ""
        print("   t=%7.1f seg=%4d speed=%2d mv=%d%s" % ((ts - rows[0][0]) / 1000.0, seg, sp, mv, mark))
