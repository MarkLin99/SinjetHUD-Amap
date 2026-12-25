# -*- coding: utf-8 -*-
"""2026-12-25 a37 完整版 = a36 + 修 HandlerThread.quit()V 签名 → quit()Z。

真机证据同 slim：NoSuchMethodError: No virtual method quit()V in class Landroid/os/HandlerThread
at cn.sinjet.model.carassist.CarAssistService.onDestroy(CarAssistService.java:206)
只换 classes.dex（a36 的 smali 改一行后 smali.jar 编译的 classes_a37.dex）。
"""
import hashlib
import os
import subprocess
import sys
import zipfile

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(WS, "carassist-hud-bridge", "dist", "carassist-LinkSDK-a36.apk")
DEX = os.path.join(WS, "tmp", "slim6_diag", "classes_a37.dex")
OUTDIR = os.path.join(WS, "tmp", "slim6_diag")
UNSIGNED = os.path.join(OUTDIR, "a37-unsigned.apk")
ALIGNED = os.path.join(OUTDIR, "a37-aligned.apk")
OUT = os.path.join(WS, "carassist-hud-bridge", "dist", "carassist-LinkSDK-a37.apk")
OUTROOT = os.path.join(WS, "carassist-LinkSDK-a37.apk")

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
    # 根目录也放一份（与 a36 的根目录副本一致的做法）
    import shutil
    shutil.copyfile(OUT, OUTROOT)
    print("OK ->", OUT, "| also", OUTROOT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
