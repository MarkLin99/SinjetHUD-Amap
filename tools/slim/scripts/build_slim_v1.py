# -*- coding: utf-8 -*-
"""2026-12-25 精简版 v1（无代码改动）：
  1) 删 2 张 BaiduNaviSDK 残块 PNG（assets/BaiduNaviSDK_Resource_3.3.1.png、BaiduNaviSDK_3.3.1.png）
  2) 剩余 STORED 条目（除 resources.arsc，targetSdk30 必须保持 STORED）zlib/deflate 9 重压
  3) 去掉原 META-INF 签名，zipalign -f 4，apksigner 重签（同 a35 的 debug keystore）
源：carassist-LinkSDK-a35.apk（sha C49B5A33…）——原包存档在 原包存档-2026-12-25/。
"""
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(WS, "carassist-LinkSDK-a35.apk")
OUTDIR = os.path.join(WS, "slim-build")
UNSIGNED = os.path.join(OUTDIR, "slim1-unsigned.apk")
ALIGNED = os.path.join(OUTDIR, "slim1-aligned.apk")
OUT = os.path.join(OUTDIR, "carassist-LinkSDK-slim1.apk")

JAVA = r"F:\3DMark\jre\bin\java.exe"
APKSIGNER = os.path.join(WS, r"sdk\build-tools\35.0.0\lib\apksigner.jar")
ZIPALIGN = os.path.join(WS, r"sdk\build-tools\35.0.0\zipalign.exe")
KS = r"E:\ApkToolAid\ApkToolAid\Tool\debug.keystore"

DROP = {
    "assets/BaiduNaviSDK_Resource_3.3.1.png",
    "assets/BaiduNaviSDK_3.3.1.png",
}


def run(cmd, tag=""):
    r = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    blob = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        print("FAILED", tag, " ".join(cmd))
        print(blob[-3000:])
        sys.exit(1)
    return r


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    with zipfile.ZipFile(SRC) as z:
        infos = z.infolist()
        print("src entries", len(infos), "src size", os.path.getsize(SRC))
        dropped = [i for i in infos if i.filename in DROP]
        print("drop", len(dropped), sum(i.compress_size for i in dropped))
        with zipfile.ZipFile(UNSIGNED, "w", zipfile.ZIP_DEFLATED) as zo:
            n_recomp = 0
            for info in infos:
                fn = info.filename
                if fn in DROP or fn.startswith("META-INF/"):
                    continue
                data = z.read(fn)
                zi = zipfile.ZipInfo(fn, info.date_time)
                zi.external_attr = info.external_attr
                zi.create_system = info.create_system
                if info.compress_type == 0 and fn != "resources.arsc":
                    # STORED -> deflate 9
                    zo.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
                    n_recomp += 1
                else:
                    zo.writestr(zi, data, compress_type=info.compress_type)
        print("recompressed entries", n_recomp)

    print("[zipalign]")
    run([ZIPALIGN, "-f", "4", UNSIGNED, ALIGNED], "zipalign")
    r = subprocess.run([ZIPALIGN, "-c", "4", ALIGNED], capture_output=True, text=True)
    if r.returncode != 0:
        print("zipalign -c FAILED", (r.stdout or "") + (r.stderr or ""))
        return 1

    print("[sign]")
    if os.path.exists(OUT):
        os.remove(OUT)
    run([JAVA, "-jar", APKSIGNER, "sign",
         "--ks", KS, "--ks-pass", "pass:android", "--key-pass", "pass:android",
         "--ks-key-alias", "androiddebugkey",
         "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
         "--v3-signing-enabled", "true",
         "--out", OUT, ALIGNED], "apksigner")

    print("[verify]")
    r = subprocess.run([JAVA, "-jar", APKSIGNER, "verify", "--verbose", "--print-certs", OUT],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    for ln in out.splitlines():
        if "Verified using" in ln or "Signer #1 certificate DN" in ln:
            print("   ", ln.strip())
    if r.returncode != 0:
        print("!!! verify failed"); print(out[-2000:]); return 1

    # 结构断言
    with zipfile.ZipFile(OUT) as z:
        ni = {i.filename: i for i in z.infolist()}
        assert "resources.arsc" in ni and ni["resources.arsc"].compress_type == 0, "arsc must stay STORED"
        assert all(x not in ni for x in DROP)
        assert "META-INF/CERT.RSA" in ni or any(x.startswith("META-INF/") for x in ni)
        print("final entries", len(ni))
        print("final size", os.path.getsize(OUT))
        print("sha256", hashlib.sha256(open(OUT, "rb").read()).hexdigest())
        print("arsc stored ok; dropped PNG absent; entries", len(ni))
    print("OK ->", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
