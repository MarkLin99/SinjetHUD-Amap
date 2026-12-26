# -*- coding: utf-8 -*-
"""slim9 修复构建与离线校验。

默认 --mode verify：只构建并校验中间产物，不生成可安装 APK。
--mode unsigned：生成未签名中间 APK，便于结构检查。
--mode release：对齐并签名，生成正式 slim9 APK。
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SLIM_DIR = os.path.dirname(SCRIPT_DIR)
REPO = os.path.dirname(os.path.dirname(SLIM_DIR))
WORKSPACE = os.path.dirname(REPO)

BASE_APK = os.path.join(REPO, "dist", "carassist-LinkSDK-slim8.apk")
BASE_SHA256 = "b47136983c48b7d1a28b3090693449f4f6d8052ed8176435f9e3313e0821e492"
BUILD_DIR = os.path.join(REPO, "slim-build")
WORK_DIR = os.path.join(REPO, "build", "slim9")

JAVA = os.environ.get("JAVA_EXE", r"F:\3DMark\jre\bin\java.exe")
BAKSMALI = os.environ.get("BAKSMALI_JAR", r"E:\ApkToolAid\ApkToolAid\Tool\baksmali.jar")
SMALI = os.environ.get("SMALI_JAR", r"E:\ApkToolAid\ApkToolAid\Tool\smali.jar")
APKTOOL = os.environ.get("APKTOOL_JAR", r"E:\ApkToolAid\ApkToolAid\Tool\apktool.jar")
ECJ = os.environ.get("ECJ_JAR", os.path.join(WORKSPACE, "hudtest", "lib", "ecj.jar"))
ANDROID_JAR = os.environ.get(
    "ANDROID_JAR", os.path.join(WORKSPACE, "sdk", "platforms", "android-36", "android.jar")
)
BUILD_TOOLS = os.path.join(WORKSPACE, "sdk", "build-tools", "35.0.0")
D8 = os.path.join(BUILD_TOOLS, "lib", "d8.jar")
AAPT = os.path.join(BUILD_TOOLS, "aapt.exe")
APKSIGNER = os.path.join(BUILD_TOOLS, "lib", "apksigner.jar")
ZIPALIGN = os.path.join(BUILD_TOOLS, "zipalign.exe")
KEYSTORE = os.environ.get(
    "SLIM_KEYSTORE", r"E:\ApkToolAid\ApkToolAid\Tool\debug.keystore"
)

ANDROID_NS = "http://schemas.android.com/apk/res/android"
A = "{%s}" % ANDROID_NS
EXPECTED_MISSING_COMPONENTS = 25
EXPECTED_REMAINING_COMPONENTS = 28

CHANGED_SMALI = {
    "cn/sinjet/carassist/MainActivity.smali",
    "cn/sinjet/model/carassist/AppModel.smali",
    "cn/sinjet/model/carassist/Settings.smali",
    "cn/sinjet/model/voice/BDVoiceModel.smali",
    "com/baidu/speech/EventManager.smali",
    "com/baidu/speech/EventManagerFactory.smali",
}
RESTORE_TAIL = """    .line 134
    move-object v2, p1

    sget v0, Lcn/sinjet/model/carassist/Settings;->AUTO_LAUNCH_NONE:I

    const-string v1, "mAutoLaunchItem"

    invoke-interface {p1, v1, v0}, Landroid/content/SharedPreferences;->getInt(Ljava/lang/String;I)I

    move-result p1

    sget v0, Lcn/sinjet/model/carassist/Settings;->AUTO_LAUNCH_INNER:I

    if-ne p1, v0, :cond_auto_launch_ok

    sget p1, Lcn/sinjet/model/carassist/Settings;->AUTO_LAUNCH_NONE:I

    invoke-interface {v2}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;

    move-result-object v2

    const-string v0, "mAutoLaunchItem"

    invoke-interface {v2, v0, p1}, Landroid/content/SharedPreferences$Editor;->putInt(Ljava/lang/String;I)Landroid/content/SharedPreferences$Editor;

    move-result-object v2

    invoke-interface {v2}, Landroid/content/SharedPreferences$Editor;->apply()V

    :cond_auto_launch_ok
    iput p1, p0, Lcn/sinjet/model/carassist/Settings;->mAutoLaunchItem:I

    return-void
"""
AUTO_LAUNCH_PATCH = """    :pswitch_c
    move v1, v0

    sget p1, Lcn/sinjet/model/carassist/Settings;->AUTO_LAUNCH_INNER:I

    if-ne v1, p1, :goto_2d

    sget v1, Lcn/sinjet/model/carassist/Settings;->AUTO_LAUNCH_NONE:I

"""


def fail(message):
    raise RuntimeError(message)


def need_file(path, label):
    if not os.path.isfile(path):
        fail("%s 不存在：%s" % (label, path))


def run(cmd, tag, cwd=None):
    result = subprocess.run(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        fail("%s 失败（exit=%s）\n%s" % (tag, result.returncode, (result.stdout or "")[-6000:]))
    return result.stdout or ""


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_recreate(path):
    target = os.path.abspath(path)
    allowed = os.path.abspath(WORK_DIR)
    if os.path.commonpath([target, allowed]) != allowed:
        fail("拒绝清理工作目录之外的路径：" + target)
    if os.path.isdir(target):
        shutil.rmtree(target)
    os.makedirs(target)


def smali_tree(root):
    result = {}
    for current, _, files in os.walk(root):
        for name in files:
            if not name.endswith(".smali"):
                continue
            path = os.path.join(current, name)
            rel = os.path.relpath(path, root).replace("\\", "/")
            with open(path, "rb") as stream:
                result[rel] = sha256_bytes(stream.read())
    return result


def class_names(root):
    classes = set()
    for rel in smali_tree(root):
        classes.add(rel[:-6].replace("/", "."))
    return classes


def patch_method(text, header, patcher, label):
    start = text.find(header)
    if start < 0:
        fail("找不到方法：" + label)
    end = text.find("\n.end method", start)
    if end < 0:
        fail("找不到方法结尾：" + label)
    body = text[start:end]
    patched = patcher(body)
    if patched == body:
        fail("方法未被修改：" + label)
    return text[:start] + patched + text[end:]


def patch_main_handle(body):
    start = body.index("    :cond_28\n")
    end = body.index("    :cond_3b\n", start)
    return body[:start] + "    :cond_28\n    goto :goto_3b\n\n" + body[end:]


def patch_main_click(body):
    start = body.index("    :cond_60\n")
    end = body.index("    :goto_72\n", start)
    return body[:start] + "    :cond_60\n    goto :goto_72\n\n" + body[end:]


def patch_settings_restore(body):
    start = body.index("    .line 134\n")
    return body[:start] + RESTORE_TAIL


def patch_app_model(body):
    start = body.index("    :pswitch_c\n")
    end = body.index("    .line 621\n", start)
    return body[:start] + AUTO_LAUNCH_PATCH + body[end:]


def patch_smali(smali_dir):
    main_path = os.path.join(smali_dir, "cn", "sinjet", "carassist", "MainActivity.smali")
    with open(main_path, encoding="utf-8") as stream:
        text = stream.read()
    text = patch_method(
        text, ".method private handleFirstBootup()V", patch_main_handle, "handleFirstBootup"
    )
    text = patch_method(
        text,
        ".method public onClick(Landroid/view/View;)V",
        patch_main_click,
        "MainActivity.onClick(ViewMapActivity 分支)",
    )
    with open(main_path, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)

    settings_path = os.path.join(
        smali_dir, "cn", "sinjet", "model", "carassist", "Settings.smali"
    )
    with open(settings_path, encoding="utf-8") as stream:
        text = stream.read()
    text = patch_method(
        text,
        ".method public restoreSettings(Landroid/content/SharedPreferences;)V",
        patch_settings_restore,
        "Settings.restoreSettings",
    )
    with open(settings_path, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)

    app_path = os.path.join(smali_dir, "cn", "sinjet", "model", "carassist", "AppModel.smali")
    with open(app_path, encoding="utf-8") as stream:
        text = stream.read()
    text = patch_method(
        text,
        ".method private onClkAutoLaunchMap(I)V",
        patch_app_model,
        "AppModel.onClkAutoLaunchMap",
    )
    with open(app_path, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def compile_stub_overlay(stubs_root, target_smali):
    classes_dir = os.path.join(WORK_DIR, "stub_classes")
    dex_dir = os.path.join(WORK_DIR, "stub_dex")
    stub_smali = os.path.join(WORK_DIR, "stub_smali")
    os.makedirs(classes_dir)
    os.makedirs(dex_dir)

    sources = []
    for rel in ("cn/sinjet/model/voice", "com/baidu/speech"):
        source_dir = os.path.join(stubs_root, rel)
        for name in sorted(os.listdir(source_dir)):
            if name.endswith(".java"):
                sources.append(os.path.join(source_dir, name))
    if not sources:
        fail("没有找到语音桩源码")
    run(
        [
            JAVA,
            "-jar",
            ECJ,
            "-source",
            "1.8",
            "-target",
            "1.8",
            "-nowarn",
            "-bootclasspath",
            ANDROID_JAR,
            "-d",
            classes_dir,
        ]
        + sources,
        "ECJ 编译语音桩",
    )
    class_files = []
    for current, _, files in os.walk(classes_dir):
        for name in sorted(files):
            if name.endswith(".class"):
                class_files.append(os.path.join(current, name))
    run(
        [
            JAVA,
            "-cp",
            D8,
            "com.android.tools.r8.D8",
            "--min-api",
            "19",
            "--lib",
            ANDROID_JAR,
            "--output",
            dex_dir,
        ]
        + class_files,
        "D8 编译语音桩",
    )
    run([JAVA, "-jar", BAKSMALI, "d", os.path.join(dex_dir, "classes.dex"), "-o", stub_smali], "回读桩 DEX")

    specs = [
        ("cn/sinjet/model/voice", "BDVoiceModel"),
        ("com/baidu/speech", "EventManager"),
        ("com/baidu/speech", "EventManagerFactory"),
    ]
    for package_rel, stem in specs:
        source_package = os.path.join(stub_smali, package_rel)
        target_package = os.path.join(target_smali, package_rel)
        for name in os.listdir(target_package):
            if name == stem + ".smali" or name.startswith(stem + "$"):
                os.remove(os.path.join(target_package, name))
        copied = 0
        for name in os.listdir(source_package):
            if name == stem + ".smali" or name.startswith(stem + "$"):
                shutil.copy2(os.path.join(source_package, name), os.path.join(target_package, name))
                copied += 1
        if not copied:
            fail("编译后没有找到桩类：" + stem)


def register_namespaces(xml_path):
    for _, (prefix, uri) in ET.iterparse(xml_path, events=("start-ns",)):
        ET.register_namespace(prefix, uri)


def write_xml(tree, path):
    ET.indent(tree, space="    ")
    tree.write(path, encoding="utf-8", xml_declaration=True)


def resolve_component(package, name):
    if name.startswith("."):
        return package + name
    if "." not in name:
        return package + "." + name
    return name


def edit_manifest(xml_path, classes):
    register_namespaces(xml_path)
    tree = ET.parse(xml_path)
    root = tree.getroot()
    package = root.attrib["package"]
    application = root.find("application")
    if application is None:
        fail("Manifest 缺少 application")

    component_tags = ("activity", "activity-alias", "service", "receiver", "provider")
    components = []
    for tag in component_tags:
        components.extend(application.findall(tag))
    before = len(components)
    removed = []
    for element in components:
        tag = element.tag.rsplit("}", 1)[-1]
        name = element.attrib.get(A + "name", "")
        if tag == "activity-alias":
            name = element.attrib.get(A + "targetActivity", name)
        full_name = resolve_component(package, name) if name else ""
        if full_name and full_name not in classes:
            removed.append((tag, full_name))
            application.remove(element)
    if len(removed) != EXPECTED_MISSING_COMPONENTS:
        fail(
            "失效组件数量异常：期望 %d，实际 %d"
            % (EXPECTED_MISSING_COMPONENTS, len(removed))
        )
    if before - len(removed) != EXPECTED_REMAINING_COMPONENTS:
        fail("剩余组件数量异常")

    queries = root.find("queries")
    if queries is None:
        queries = ET.Element("queries")
        insertion = 0
        for index, child in enumerate(list(root)):
            if child.tag in ("uses-permission", "uses-permission-sdk-23", "application"):
                insertion = index
                break
        root.insert(insertion, queries)
    action_name = "android.intent.action.TTS_SERVICE"
    found = False
    for intent in queries.findall("intent"):
        for action in intent.findall("action"):
            if action.attrib.get(A + "name") == action_name:
                found = True
    if not found:
        intent = ET.SubElement(queries, "intent")
        ET.SubElement(intent, "action", {A + "name": action_name})
    write_xml(tree, xml_path)
    return removed, before


def edit_settings_layout(xml_path):
    register_namespaces(xml_path)
    tree = ET.parse(xml_path)
    root = tree.getroot()
    parents = {child: parent for parent in root.iter() for child in parent}
    row = None
    for element in root.iter():
        value = element.attrib.get(A + "id", "")
        if value.endswith("/auto_launch_inner_map"):
            row = parents.get(element)
            break
    if row is None:
        fail("设置布局中找不到定制地图开关")
    owner = parents.get(row)
    if owner is None:
        fail("设置布局中找不到定制地图行容器")
    children = list(owner)
    index = children.index(row)
    owner.remove(row)
    children = list(owner)
    if index < len(children):
        divider = children[index]
        if divider.tag.rsplit("}", 1)[-1] == "ImageView":
            owner.remove(divider)
    serialized = ET.tostring(root, encoding="unicode")
    if "auto_launch_inner_map" in serialized:
        fail("定制地图开关或文案仍留在设置布局中")
    write_xml(tree, xml_path)


def build_and_edit_xml():
    decoded = os.path.join(WORK_DIR, "apktool_decoded")
    rebuilt = os.path.join(WORK_DIR, "apktool_rebuilt.apk")
    run([JAVA, "-jar", APKTOOL, "d", "-s", "-f", BASE_APK, "-o", decoded], "apktool 解码")
    removed, before = edit_manifest(os.path.join(decoded, "AndroidManifest.xml"), CURRENT_CLASSES)
    layout = os.path.join(decoded, "res", "layout", "page_setting_general.xml")
    need_file(layout, "设置页布局")
    edit_settings_layout(layout)
    run([JAVA, "-jar", APKTOOL, "b", decoded, "-o", rebuilt], "apktool 重编译资源")
    with zipfile.ZipFile(BASE_APK) as base_zip, zipfile.ZipFile(rebuilt) as rebuilt_zip:
        if base_zip.read("resources.arsc") != rebuilt_zip.read("resources.arsc"):
            fail("重编译后 resources.arsc 发生变化，停止注入以避免资源 ID 错位")
        manifest = rebuilt_zip.read("AndroidManifest.xml")
        layout_bytes = rebuilt_zip.read("res/layout/page_setting_general.xml")
    manifest_tree = run([AAPT, "dump", "xmltree", rebuilt, "AndroidManifest.xml"], "回读 Manifest")
    if "android.intent.action.TTS_SERVICE" not in manifest_tree:
        fail("编译后的 Manifest 缺少 TTS_SERVICE 查询")
    if "com.autonavi.minimap" not in manifest_tree:
        fail("编译后的 Manifest 丢失高德包查询")
    for _, name in removed:
        if name in manifest_tree:
            fail("编译后的 Manifest 仍含失效组件：" + name)
    layout_tree = run(
        [AAPT, "dump", "xmltree", rebuilt, "res/layout/page_setting_general.xml"],
        "回读设置页布局",
    )
    if "7f070022" in layout_tree or "7f0c0017" in layout_tree:
        fail("编译后的设置页布局仍含定制地图开关")
    if "7f070021" not in layout_tree or "7f0c0016" not in layout_tree:
        fail("设置页布局误删了高德地图行")
    return manifest, layout_bytes, removed


def verify_tree(base_smali, new_smali, dex_tree):
    base_files = smali_tree(base_smali)
    new_files = smali_tree(new_smali)
    extra = sorted(set(new_files) - set(base_files))
    missing = sorted(set(base_files) - set(new_files))
    changed = sorted(
        rel
        for rel in set(base_files) & set(new_files)
        if base_files[rel] != new_files[rel]
    )
    unexpected = []
    for rel in changed + extra:
        if rel in CHANGED_SMALI:
            continue
        if rel.startswith("cn/sinjet/model/voice/BDVoiceModel$"):
            continue
        if rel.startswith("com/baidu/speech/EventManagerFactory$"):
            continue
        unexpected.append(rel)
    if missing or unexpected:
        fail(
            "出现未授权类变化：missing=%s unexpected=%s"
            % (missing[:10], unexpected[:10])
        )

    em = open(os.path.join(new_smali, "com/baidu/speech/EventManager.smali"), encoding="utf-8").read()
    if not em.startswith(".class public interface abstract Lcom/baidu/speech/EventManager;"):
        fail("EventManager 没有恢复为接口")
    for signature in (
        ".method public abstract registerListener(Lcom/baidu/speech/EventListener;)V",
        ".method public abstract unregisterListener(Lcom/baidu/speech/EventListener;)V",
        ".method public abstract send(Ljava/lang/String;Ljava/lang/String;[BII)V",
    ):
        if signature not in em:
            fail("EventManager 缺少方法：" + signature)
    factory_impl = os.path.join(
        new_smali, "com", "baidu", "speech", "EventManagerFactory$1.smali"
    )
    if not os.path.isfile(factory_impl):
        fail("EventManagerFactory 的 no-op 实现缺失")
    if ".implements Lcom/baidu/speech/EventManager;" not in open(
        factory_impl, encoding="utf-8"
    ).read():
        fail("EventManagerFactory 返回值不是 EventManager 实现")

    voice = open(
        os.path.join(new_smali, "cn/sinjet/model/voice/BDVoiceModel.smali"),
        encoding="utf-8",
    ).read()
    if ".method public static parseAsrResult(Lorg/json/JSONObject;)Lcn/sinjet/model/voice/AsrResult;" not in voice:
        fail("parseAsrResult 没有恢复为静态方法")
    speak_lines = [line.strip() for line in voice.splitlines() if "TextToSpeech;->speak" in line]
    if not speak_lines:
        fail("BDVoiceModel 没有调用系统 TTS")
    for line in speak_lines:
        if "(Ljava/lang/String;ILjava/util/HashMap;)I" not in line:
            fail("BDVoiceModel 仍在使用高版本单参重载：" + line)
    if "android/os/Bundle" in voice:
        fail("BDVoiceModel 仍引用 API 21 的 Bundle 重载")

    for current, _, files in os.walk(new_smali):
        for name in files:
            if not name.endswith(".smali"):
                continue
            path = os.path.join(current, name)
            for line in open(path, encoding="utf-8"):
                stripped = line.strip()
                if stripped.startswith("invoke-") and "Lcom/baidu/speech/EventManager;->" in stripped:
                    if not stripped.startswith("invoke-interface"):
                        fail("EventManager 调用类型不匹配：" + path + " " + stripped)
                if stripped.startswith("invoke-") and "BDVoiceModel;->parseAsrResult" in stripped:
                    if not stripped.startswith("invoke-static"):
                        fail("parseAsrResult 调用类型不匹配：" + path + " " + stripped)

    settings = open(
        os.path.join(new_smali, "cn/sinjet/model/carassist/Settings.smali"),
        encoding="utf-8",
    ).read()
    restore = settings[settings.index(".method public restoreSettings") :]
    if "SharedPreferences$Editor;->putInt" not in restore or "SharedPreferences$Editor;->apply" not in restore:
        fail("Settings 没有把旧的定制地图自动启动值写回为关闭")

    for current, _, files in os.walk(new_smali):
        for name in files:
            if not name.endswith(".smali"):
                continue
            if current.endswith(os.path.join("com", "amap", "navi")) and name == "ViewMapActivity.smali":
                continue
            text = open(os.path.join(current, name), encoding="utf-8").read()
            if "Lcom/amap/navi/ViewMapActivity;" in text:
                fail("仍存在启动空壳 ViewMapActivity 的代码：" + name)

    hud = "cn/sinjet/probe/HudFrame.smali"
    if base_files.get(hud) != new_files.get(hud):
        fail("HUD HudFrame 发生变化")
    return {
        "changed": changed,
        "extra": extra,
        "missing": missing,
    }


def assemble_unsigned(output):
    os.makedirs(os.path.dirname(output), exist_ok=True)
    with zipfile.ZipFile(BASE_APK) as source, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
        replaced = {
            "classes.dex": FINAL_DEX,
            "AndroidManifest.xml": FINAL_MANIFEST,
            "res/layout/page_setting_general.xml": FINAL_LAYOUT,
        }
        for info in source.infolist():
            name = info.filename
            if name.startswith("META-INF/"):
                continue
            data = replaced.get(name)
            if data is None:
                data = source.read(name)
            elif isinstance(data, str):
                data = open(data, "rb").read()
            entry = zipfile.ZipInfo(name, info.date_time)
            entry.external_attr = info.external_attr
            entry.create_system = info.create_system
            target.writestr(entry, data, compress_type=info.compress_type)
    with zipfile.ZipFile(output) as check:
        if check.testzip() is not None:
            fail("中间 APK CRC 校验失败")


def main():
    global CURRENT_CLASSES, FINAL_DEX, FINAL_MANIFEST, FINAL_LAYOUT
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("verify", "unsigned", "release"), default="verify")
    args = parser.parse_args()

    for path, label in (
        (BASE_APK, "slim8 基线"),
        (JAVA, "Java"),
        (ECJ, "ECJ"),
        (D8, "D8"),
        (ANDROID_JAR, "android.jar"),
        (BAKSMALI, "baksmali"),
        (SMALI, "smali"),
        (APKTOOL, "apktool"),
    ):
        need_file(path, label)
    if sha256_file(BASE_APK) != BASE_SHA256:
        fail("slim8 基线文件摘要不符，拒绝继续")

    safe_recreate(WORK_DIR)
    base_dex = os.path.join(WORK_DIR, "base.dex")
    with zipfile.ZipFile(BASE_APK) as archive:
        dex_names = sorted(name for name in archive.namelist() if name.endswith(".dex"))
        if dex_names != ["classes.dex"]:
            fail("slim8 基线 DEX 结构异常：" + ",".join(dex_names))
        data = archive.read("classes.dex")
    with open(base_dex, "wb") as stream:
        stream.write(data)

    base_smali = os.path.join(WORK_DIR, "base_smali")
    new_smali = os.path.join(WORK_DIR, "new_smali")
    run([JAVA, "-jar", BAKSMALI, "d", base_dex, "-o", base_smali], "回读 slim8 DEX")
    shutil.copytree(base_smali, new_smali)
    CURRENT_CLASSES = class_names(new_smali)
    compile_stub_overlay(
        os.path.join(REPO, "tools", "slim", "stubs"),
        new_smali,
    )
    # 编译并覆盖三组桩类后，重新计算类集合。
    CURRENT_CLASSES = class_names(new_smali)
    patch_smali(new_smali)

    manifest_bytes, layout_bytes, removed = build_and_edit_xml()
    FINAL_MANIFEST = os.path.join(WORK_DIR, "AndroidManifest.xml")
    FINAL_LAYOUT = os.path.join(WORK_DIR, "page_setting_general.xml")
    with open(FINAL_MANIFEST, "wb") as stream:
        stream.write(manifest_bytes)
    with open(FINAL_LAYOUT, "wb") as stream:
        stream.write(layout_bytes)

    FINAL_DEX = os.path.join(WORK_DIR, "classes.dex")
    run([JAVA, "-jar", SMALI, "a", "-o", FINAL_DEX, new_smali], "编译完整 classes.dex")
    verify_smali = os.path.join(WORK_DIR, "verify_smali")
    run([JAVA, "-jar", BAKSMALI, "d", FINAL_DEX, "-o", verify_smali], "回读新 DEX")
    changes = verify_tree(base_smali, verify_smali, FINAL_DEX)

    summary = {
        "mode": args.mode,
        "base_sha256": BASE_SHA256,
        "dex_sha256": sha256_file(FINAL_DEX),
        "dex_bytes": os.path.getsize(FINAL_DEX),
        "manifest_sha256": sha256_file(FINAL_MANIFEST),
        "layout_sha256": sha256_file(FINAL_LAYOUT),
        "removed_components": len(removed),
        "removed_component_names": [name for _, name in removed],
        "remaining_components": EXPECTED_REMAINING_COMPONENTS,
        "changed_smali": changes["changed"],
        "extra_smali": changes["extra"],
        "missing_smali": changes["missing"],
    }
    summary_path = os.path.join(WORK_DIR, "summary.json")
    with open(summary_path, "w", encoding="utf-8") as stream:
        json.dump(summary, stream, ensure_ascii=False, indent=2)
    print("PASS: 静态校验通过")
    print("  DEX: %d bytes, sha256=%s" % (summary["dex_bytes"], summary["dex_sha256"]))
    print("  Manifest: 删除失效组件 %d 个，保留 %d 个，TTS_SERVICE 查询已加入" % (
        len(removed),
        EXPECTED_REMAINING_COMPONENTS,
    ))
    print("  Settings: 设置项已从布局移除，旧 AUTO_LAUNCH_INNER 会迁移为 NONE")
    print("  changed smali: %d, new inner smali: %d" % (
        len(changes["changed"]),
        len(changes["extra"]),
    ))
    print("  summary:", summary_path)

    if args.mode == "verify":
        return 0
    if args.mode == "unsigned":
        output = os.path.join(BUILD_DIR, "slim9-unsigned.apk")
        assemble_unsigned(output)
        print("unsigned:", output)
        return 0

    need_file(APKSIGNER, "apksigner")
    need_file(ZIPALIGN, "zipalign")
    need_file(KEYSTORE, "签名证书")
    os.makedirs(BUILD_DIR, exist_ok=True)
    unsigned = os.path.join(WORK_DIR, "slim9-release-unsigned.apk")
    aligned = os.path.join(WORK_DIR, "slim9-release-aligned.apk")
    output = os.path.join(BUILD_DIR, "carassist-LinkSDK-slim9.apk")
    assemble_unsigned(unsigned)
    run([ZIPALIGN, "-f", "4", unsigned, aligned], "zipalign")
    run([ZIPALIGN, "-c", "4", aligned], "zipalign 校验")
    run(
        [
            JAVA,
            "-jar",
            APKSIGNER,
            "sign",
            "--ks",
            KEYSTORE,
            "--ks-pass",
            "pass:android",
            "--key-pass",
            "pass:android",
            "--ks-key-alias",
            "androiddebugkey",
            "--v1-signing-enabled",
            "true",
            "--v2-signing-enabled",
            "true",
            "--v3-signing-enabled",
            "true",
            "--out",
            output,
            aligned,
        ],
        "apksigner",
    )
    verification = run(
        [JAVA, "-jar", APKSIGNER, "verify", "--verbose", "--print-certs", output],
        "apksigner 校验",
    )
    for line in verification.splitlines():
        if "Verified using" in line or "certificate SHA-256 digest" in line:
            print(" ", line.strip())
    print("release:", output)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print("FAILED:", error)
        raise SystemExit(1)
