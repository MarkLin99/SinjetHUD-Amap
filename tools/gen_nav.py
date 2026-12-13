# -*- coding: utf-8 -*-
"""合成导航数据生成器：造一条覆盖各种场景的 probe.log 格式数据。

覆盖：起步/市区导航/换路(A35)/限速播报/电子眼(A40b,A40c 250米)/车道(A36)/
      红绿灯停车(A33心跳)/结束导航(A32,A39)

生成的文件可直接喂 tmp/drive.py 或 tmp/verify_all.py 验证。
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

OUT = sys.argv[1] if len(sys.argv) > 1 else r"tmp\synthetic.log"


def emit(events, out):
    """events: list of (ts_ms, item_dict)"""
    lines = []
    for ts, item in events:
        datas = json.dumps([item], ensure_ascii=False)
        env = json.dumps({"datas": datas, "bizType": 113}, ensure_ascii=False)
        lines.append("%d [LINK] %s" % (ts, env))
    io.open(out, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("生成 %d 行 -> %s" % (len(lines), out))


def t4(seg, mv, cur, nxt, speed=30, rdist=5000):
    return {"type": 4, "data": {
        "eventType": 1, "pathID": 1, "routeTotalDist": rdist, "routeRemainDist": seg + 500,
        "drivenDist": 100, "routeRemainTime": 600, "segmentRemainDist": seg,
        "curManeuverID": mv, "curRouteName": cur, "nextRouteName": nxt, "speed": speed}}


def t8(text):
    return {"type": 8, "data": json.dumps({"text": text}, ensure_ascii=False)}


def t14(back, front):
    return {"type": 14, "data": {"backLane": back, "frontLane": front}}


def t5(mv):
    return {"type": 5, "data": {"maneuverID": mv}}


ev = []
base = 1000000
# 1) 起步
ev.append((base, t5(2)))
# 2) 市区：交通西路，seg 2000->1600，每秒一帧
t = base + 1000
seg = 2000
for i in range(40):
    ev.append((t, t4(seg, 2, "交通西路", "交通西路")))
    seg -= 10
    t += 1000
#    车道 + 限速播报
ev.append((base + 10000, t14([1, 0, 0, 3], [1, 255, 255, 255])))
ev.append((base + 15000, t8("前方路段限速六十")))
# 3) 换路 -> 104国道
seg = 800
for i in range(45):
    ev.append((t, t4(seg, 3, "104国道", "104国道")))
    seg -= 12
    t += 1000
#    电子眼（250米，测 A40c）
ev.append((base + 60000, t8("两百五十米处,有限速八十拍照")))
ev.append((base + 62000, t14([2, 4], [0, 0])))
# 4) 红绿灯停车：seg 不变 40 秒（测 A33 心跳）
for i in range(40):
    ev.append((t, t4(300, 4, "104国道", "104国道", speed=0)))
    t += 1000
# 5) 起步继续
seg = 300
for i in range(30):
    ev.append((t, t4(seg, 4, "104国道", "火车站路", speed=25)))
    seg -= 10
    t += 1000
# 6) 换路 -> 火车站路
seg = 400
for i in range(30):
    ev.append((t, t4(seg, 5, "火车站路", "火车站路")))
    seg -= 12
    t += 1000
# 7) 结束导航
ev.append((t, t8("本次导航结束")))
ev.append((t + 500, t4(30, 15, "火车站路", "目的地", speed=0)))

emit(ev, OUT)
