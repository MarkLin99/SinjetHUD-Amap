# -*- coding: utf-8 -*-
"""2026-12-25 精简版 v4 = v3 + 首页「高德导航」卡片 UI 清掉。

把 res/layout-port/layout_home_amap.xml 与 res/layout-land/layout_home_amap.xml
替换为 aapt2 编译出的 GONE / 0dp 空 FrameLayout（不动 resources.arsc / Manifest / dex）。
"""
import hashlib
import os
import subprocess
import sys
import zipfile

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(WS, "slim-build", "carassist-LinkSDK-slim3.apk")
EMPTY = os.path.join(WS, "tmp", "slim_ui", "empty_v1.axml")
OUTDIR = os.path.join(WS, "slim-build")
UNSIGNED = os.path.join(OUTDIR, "slim4-unsigned.apk")
ALIGNED = os.path.join(OUTDIR, "slim4-aligned.apk")
OUT = os.path.join(OUTDIR, "carassist-LinkSDK-slim4.apk")
REPLACE = {
    "res/layout-port/layout_home_amap.xml", "res/layout-land/layout_home_amap.xml",
    "res/layout-port/layout_home_baidu.xml", "res/layout-land/layout_home_baidu.xml",
}

JAVA = r"F:\3DMark\jre\bin\java.exe"
APKSIGNER = os.path.join(WS, r"sdk\build-tools\35.0.0\lib\apksigner.jar")
ZIPALIGN = os.path.join(WS, r"sdk\build-tools\35.0.0\zipalign.exe")
KS = r"E:\ApkToolAid\ApkToolAid\Tool\debug.keystore"


def run(cmd, tag=""):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    blob = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        print("FAILED", tag); print(blob[-3000:]); sys.exit(1)
    return r


def main():
    empty = open(EMPTY, "rb").read()
    assert empty[:4] == b"\x03\x00\x08\x00", "must be binary AXML"
    with zipfile.ZipFile(SRC) as z:
        with zipfile.ZipFile(UNSIGNED, "w", zipfile.ZIP_DEFLATED) as zo:
            for info in z.infolist():
                fn = info.filename
                if fn.startswith("META-INF/"):
                    continue
                data = empty if fn in REPLACE else z.read(fn)
                zi = zipfile.ZipInfo(fn, info.date_time)
                zi.external_attr = info.external_attr
                zi.create_system = info.create_system
                zo.writestr(zi, data, compress_type=info.compress_type)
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
        if "Verified using" in ln or "certificate SHA-256 digest" in ln:
            print("   ", ln.strip())
    if r.returncode != 0:
        print("!!! verify failed"); print(out[-2000:]); return 1
    with zipfile.ZipFile(OUT) as z:
        for fn in REPLACE:
            assert z.read(fn) == empty, fn
        assert z.read("classes.dex") == zipfile.ZipFile(SRC).read("classes.dex")
        assert z.read("resources.arsc") == zipfile.ZipFile(SRC).read("resources.arsc")
        assert z.testzip() is None
        print("final entries", len(z.infolist()), "size", os.path.getsize(OUT))
        print("sha256", hashlib.sha256(open(OUT, "rb").read()).hexdigest())
    print("OK ->", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
