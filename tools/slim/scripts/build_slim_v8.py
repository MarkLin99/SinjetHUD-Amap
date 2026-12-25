# -*- coding: utf-8 -*-
"""2026-12-25 精简版 v8 = v7 + 修复 v4 空布局引起的 MainActivity.initAmapWidget NPE。

真机证据（slim7 装机后 12:19:10）：
  java.lang.NullPointerException: Attempt to invoke virtual method
  'void android.view.View.setOnClickListener(android.view.View$OnClickListener)' on a null object reference
      at cn.sinjet.carassist.MainActivity.initAmapWidget(MainActivity.java:436)
v4 把 layout_home_amap 换成空 FrameLayout 后，initAmapWidget 里 findViewById 的 5 个控件都是 null。
该函数只给已删掉的高德卡片控件挂 listener → 整个方法体改 return-void。
"""
import hashlib
import os
import subprocess
import sys
import zipfile

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(WS, "slim-build", "carassist-LinkSDK-slim7.apk")
DEX = os.path.join(WS, "tmp", "slim6_diag", "classes_slim8.dex")
OUTDIR = os.path.join(WS, "slim-build")
UNSIGNED = os.path.join(OUTDIR, "slim8-unsigned.apk")
ALIGNED = os.path.join(OUTDIR, "slim8-aligned.apk")
OUT = os.path.join(OUTDIR, "carassist-LinkSDK-slim8.apk")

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
    dex = open(DEX, "rb").read()
    with zipfile.ZipFile(SRC) as z:
        with zipfile.ZipFile(UNSIGNED, "w", zipfile.ZIP_DEFLATED) as zo:
            for info in z.infolist():
                fn = info.filename
                if fn.startswith("META-INF/") or fn == "classes.dex":
                    continue
                zi = zipfile.ZipInfo(fn, info.date_time)
                zi.external_attr = info.external_attr
                zi.create_system = info.create_system
                zo.writestr(zi, z.read(fn), compress_type=info.compress_type)
            zo.writestr("classes.dex", dex, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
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
        assert z.read("classes.dex") == dex
        assert z.read("resources.arsc") == zipfile.ZipFile(SRC).read("resources.arsc")
        assert z.testzip() is None
        print("final entries", len(z.infolist()), "size", os.path.getsize(OUT))
        print("sha256", hashlib.sha256(open(OUT, "rb").read()).hexdigest())
    print("OK ->", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
