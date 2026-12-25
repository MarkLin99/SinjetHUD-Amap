# -*- coding: utf-8 -*-
"""2026-12-25 精简版 v3 = v2 + 删高德 SDK + 讯飞/alibaba/neonui 孤岛。

相对 a35 的改动：
  - classes.dex = tmp/a9_slim/classes.dex
      · voice 包 → 系统 TTS 桩（BDVoiceModel.playWarningText）
      · 删 com/baidu（除 lbsapi/a/navisdk 等仍用的少量）、com/iflytek、com/alibaba
      · 删 com/amap + com/autonavi，换成 12 个空壳桩 + 保留 ProtocolUtil
  - 删 zip 条目：百度语音 21 项、BaiduNaviSDK 2 png、amap 99 项、libmsc.so、libneonuijni.so
  - 剩余 STORED 重压（除 resources.arsc）
"""
import hashlib
import os
import subprocess
import sys
import zipfile

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(WS, "carassist-LinkSDK-a35.apk")
DEX = os.path.join(WS, r"tmp\a9_slim\classes.dex")
OUTDIR = os.path.join(WS, "slim-build")
UNSIGNED = os.path.join(OUTDIR, "slim3-unsigned.apk")
ALIGNED = os.path.join(OUTDIR, "slim3-aligned.apk")
OUT = os.path.join(OUTDIR, "carassist-LinkSDK-slim3.apk")

JAVA = r"F:\3DMark\jre\bin\java.exe"
APKSIGNER = os.path.join(WS, r"sdk\build-tools\35.0.0\lib\apksigner.jar")
ZIPALIGN = os.path.join(WS, r"sdk\build-tools\35.0.0\zipalign.exe")
KS = r"E:\ApkToolAid\ApkToolAid\Tool\debug.keystore"

DROP_PNG = {
    "assets/BaiduNaviSDK_Resource_3.3.1.png",
    "assets/BaiduNaviSDK_3.3.1.png",
}
DROP_LIB = {"lib/armeabi/libmsc.so", "lib/armeabi/libneonuijni.so"}


def is_baidu_voice(n):
    nl = n.lower()
    if n in DROP_LIB:
        return True
    return (nl.startswith("assets/tts/") or nl.startswith("assets/english/")
            or "bd_etts" in nl
            or any(x in nl for x in ["libbd", "libbaiduspeech", "libbdspeech",
                                     "libbdspil", "libbdeasr", "libetts"]))


def is_amap(n):
    nl = n.lower()
    if nl.startswith("res/"):
        return False  # res 下的 amap 图/布局仍被 page_main 等引用，保留（只删 assets/lib）
    return (nl.startswith("lib/armeabi/libamapsdk")
            or nl.startswith("assets/autonavi_resource1")
            or nl.startswith("assets/map_assets/")
            or nl.startswith("assets/map_custom/")
            or nl.startswith("assets/ae/")
            or "offlinemapv4" in nl
            or "amap" in nl.split("/")[-1])


def should_drop(n):
    return n in DROP_PNG or is_baidu_voice(n) or is_amap(n)


def run(cmd, tag=""):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    blob = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        print("FAILED", tag); print(blob[-3000:]); sys.exit(1)
    return r


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    with zipfile.ZipFile(SRC) as z:
        infos = z.infolist()
        dropped = [i for i in infos if should_drop(i.filename)]
        print("drop entries", len(dropped), "compressed", sum(i.compress_size for i in dropped))
        with zipfile.ZipFile(UNSIGNED, "w", zipfile.ZIP_DEFLATED) as zo:
            n_recomp = 0
            for info in infos:
                fn = info.filename
                if fn == "classes.dex":
                    continue
                if fn.startswith("META-INF/") or should_drop(fn):
                    continue
                data = z.read(fn)
                zi = zipfile.ZipInfo(fn, info.date_time)
                zi.external_attr = info.external_attr
                zi.create_system = info.create_system
                if info.compress_type == 0 and fn != "resources.arsc":
                    zo.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
                    n_recomp += 1
                else:
                    zo.writestr(zi, data, compress_type=info.compress_type)
            with open(DEX, "rb") as f:
                zo.writestr("classes.dex", f.read(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        print("recompressed", n_recomp, "dex", os.path.getsize(DEX))

    run([ZIPALIGN, "-f", "4", UNSIGNED, ALIGNED], "zipalign")
    r = subprocess.run([ZIPALIGN, "-c", "4", ALIGNED], capture_output=True, text=True)
    if r.returncode != 0:
        print("zipalign -c FAILED"); return 1

    if os.path.exists(OUT):
        os.remove(OUT)
    run([JAVA, "-jar", APKSIGNER, "sign", "--ks", KS,
         "--ks-pass", "pass:android", "--key-pass", "pass:android",
         "--ks-key-alias", "androiddebugkey",
         "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
         "--v3-signing-enabled", "true", "--out", OUT, ALIGNED], "apksigner")

    r = subprocess.run([JAVA, "-jar", APKSIGNER, "verify", "--verbose", "--print-certs", OUT],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    for ln in out.splitlines():
        if "Verified using" in ln or "Signer #1 certificate DN" in ln:
            print("   ", ln.strip())
    if r.returncode != 0:
        print("!!! verify failed"); print(out[-2000:]); return 1

    with zipfile.ZipFile(OUT) as z:
        ni = {i.filename: i for i in z.infolist()}
        assert ni["resources.arsc"].compress_type == 0
        assert not any(should_drop(x) for x in ni)
        print("final entries", len(ni), "size", os.path.getsize(OUT))
        print("sha256", hashlib.sha256(open(OUT, "rb").read()).hexdigest())
        print("dex sha", hashlib.sha256(z.read("classes.dex")).hexdigest())
    print("OK ->", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
