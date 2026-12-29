#!/usr/bin/env python3
"""يحوّل شجرة quran_android إلى مكتبة :mushaf ويدمج غلاف ترتيل معها.

يُشغَّل داخل مجلد quran_android بعد فك الضغط:
    python3 patches/apply.py <quran_dir> <shell_dir>
حيث <shell_dir> هو android/app من مستودعنا (غلاف الويب).
"""
import os
import re
import shutil
import sys

QURAN = sys.argv[1] if len(sys.argv) > 1 else "."
SHELL = sys.argv[2] if len(sys.argv) > 2 else None


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def sub1(s, old, new, label):
    if old not in s:
        raise SystemExit("MISSING anchor: " + label)
    return s.replace(old, new, 1)


# ---------- 1) settings.gradle.kts : :app -> :mushaf + :tartil ----------
p = os.path.join(QURAN, "settings.gradle.kts")
s = read(p)
extra = '\ninclude(":tartil")' if SHELL else ''
s = sub1(s, 'include(":app")', 'include(":mushaf")\nproject(":mushaf").projectDir = file("app")' + extra, "settings include app")
write(p, s)

# ---------- 2) app/build.gradle.kts : application -> library ----------
p = os.path.join(QURAN, "app", "build.gradle.kts")
s = read(p)
s = sub1(
    s,
    'id("quran.android.application")',
    'id("quran.android.library.compose")',
    "app plugin",
)
s = sub1(s, '    versionCode = 3650\n', '', "versionCode")
s = sub1(s, '    versionName = "3.6.5"\n', '', "versionName")

# dependenciesInfo (application only)
s = re.sub(r"\n  dependenciesInfo \{.*?\n  \}\n", "\n", s, count=1, flags=re.S)

# signingConfigs (needs STORE_FILE property)
s = re.sub(r"\n  signingConfigs \{.*?\n  \}\n", "\n", s, count=1, flags=re.S)

# مكتبة: AGP مش بيولّد APPLICATION_ID وVERSION_NAME وVERSION_CODE، وكود quran_android بيستخدمهم
s = sub1(
    s,
    '  defaultConfig {\n    testInstrumentationRunner',
    '  defaultConfig {\n'
    '    buildConfigField("String", "APPLICATION_ID", "\\"com.tartilquran.app\\"")\n'
    '    buildConfigField("String", "VERSION_NAME", "\\"1.3.5\\"")\n'
    '    buildConfigField("int", "VERSION_CODE", "12")\n'
    '    testInstrumentationRunner',
    "defaultConfig buildConfigFields",
)

# androidResources.localeFilters is application-only
s = re.sub(r"\n  androidResources \{.*?\n  \}\n", "\n", s, count=1, flags=re.S)

# productFlavors: drop applicationId
s = sub1(s, '      applicationId = "com.quran.labs.androidquran"\n', '', "flavor applicationId")

# buildTypes: keep only a debug type without applicationIdSuffix/signing
s = re.sub(r"\n  buildTypes \{.*?\n  \}\n", "\n  buildTypes {\n    getByName(\"debug\") {}\n    getByName(\"release\") {}\n  }\n", s, count=1, flags=re.S)

# androidComponents block uses applicationId / signing-only helpers -> replace with fixed resValues
start = s.find("androidComponents {")
if start >= 0:
    depth = 0
    j = s.find("{", start)
    while j < len(s):
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    if depth != 0:
        raise SystemExit("MISSING end of androidComponents block")
    end = j + 1
    while end < len(s) and s[end] == "\n":
        end += 1
    fixed = '''androidComponents {
  onVariants { variant ->
    val appId = "com.tartilquran.app"
    variant.resValues.put(variant.makeResValueKey("string", "authority"),
      ResValue("$appId.data.QuranDataProvider")
    )
    variant.resValues.put(variant.makeResValueKey("string", "file_authority"),
      ResValue("$appId.fileprovider")
    )
    variant.resValues.put(variant.makeResValueKey("string", "quran_sync_oauth_redirect_scheme"),
      ResValue(appId)
    )
    variant.resValues.put(variant.makeResValueKey("string", "quran_sync_oauth_client_id"), ResValue(""))
    variant.resValues.put(variant.makeResValueKey("string", "quran_sync_oauth_issuer_url"), ResValue(""))
    variant.resValues.put(variant.makeResValueKey("string", "quran_sync_environment"), ResValue(""))
    mapOf(
      "oidcRedirectScheme" to appId,
      "oidcRedirectHost" to "callback",
      "oidcPostLogoutRedirectScheme" to appId,
      "oidcPostLogoutRedirectHost" to "callback"
    ).forEach { (name, value) -> variant.manifestPlaceholders.put(name, value) }
  }
}
'''
    s = s[:start] + fixed + s[end:]

# beta build type removed above -> drop its dependency wiring
s = re.sub(r'\n *add\("betaImplementation"[^\n]*', '', s)

write(p, s)

# ---------- 2b) ثوابت BuildConfig اللي AGP مش بيولّدها في موديول مكتبة ----------
# كود quran_android بيستخدم BuildConfig.APPLICATION_ID وVERSION_NAME وVERSION_CODE
# في 3 ملفات. بنستبدلهم بقيم ثابتة بدل ما نعتمد على توليد AGP.
LITERALS = {
    "BuildConfig.APPLICATION_ID": '"com.tartilquran.app"',
    "BuildConfig.VERSION_NAME": '"1.3.5"',
    "BuildConfig.VERSION_CODE": "12",
}
replaced = 0
for root, _dirs, files in os.walk(os.path.join(QURAN, "app", "src")):
    for fn in files:
        if not fn.endswith((".kt", ".java")):
            continue
        fp = os.path.join(root, fn)
        t = read(fp)
        o = t
        for k, v in LITERALS.items():
            t = t.replace(k, v)
        if t != o:
            write(fp, t)
            replaced += 1
print("buildconfig literals replaced in", replaced, "files")

# ---------- 2c) شيل أيقونات quran_android عشان أيقونة ترتيل هي اللي تظهر ----------
for _sub in ("mipmap-anydpi-v26", "mipmap-anydpi-v33"):
    _d = os.path.join(QURAN, "app", "src", "main", "res", _sub)
    if os.path.isdir(_d):
        shutil.rmtree(_d)
        print("removed", _sub)

_res = os.path.join(QURAN, "app", "src", "main", "res")
for _root, _dirs, _files in os.walk(_res):
    if "mipmap" not in os.path.basename(_root):
        continue
    for _f in _files:
        if _f.startswith("ic_launcher"):
            os.remove(os.path.join(_root, _f))
            print("removed icon", os.path.join(_root, _f))

# ---------- 2d) صفحة «عنّا» بتاعتنا + حفظ آخر صفحة ----------
_about = os.path.join(QURAN, "app", "src", "main", "res", "xml", "about.xml")
if os.path.exists(_about):
    write(_about, """<?xml version="1.0" encoding="utf-8"?>
<PreferenceScreen xmlns:android="http://schemas.android.com/apk/res/android">
  <Preference android:title="ترتيل" android:summary="مكتبة تلاوات قرآنية" android:selectable="false" />
  <Preference android:title="الموقع" android:summary="tartil-quran.github.io">
    <intent android:action="android.intent.action.VIEW" android:data="https://tartil-quran.github.io/" />
  </Preference>
  <Preference android:title="المصادر والحقوق" android:selectable="false" />
  <Preference android:title="quran_android" android:summary="كود المصحف — رخصة GPLv3">
    <intent android:action="android.intent.action.VIEW" android:data="https://github.com/quran/quran_android" />
  </Preference>
  <Preference android:title="بيانات صفحات المصحف" android:summary="من مشروع quran" android:selectable="false" />
  <Preference android:title="الصوت" android:summary="من QuranicAudio" android:selectable="false" />
</PreferenceScreen>
""")
    print("about.xml replaced")

# حفظ آخر صفحة في إعدادات خاصة بترتيل عشان الكارت يعرضها
_pager = os.path.join(QURAN, "app", "src", "main", "java", "com", "quran", "labs", "androidquran", "ui", "PagerActivity.kt")
if os.path.exists(_pager):
    _s = read(_pager)
    _pause_old = "  public override fun onPause() {"
    _pause_new = ("  public override fun onPause() {\n"
                  "    try {\n"
                  "      val p = quranInfo.getPageFromPosition(viewPager.currentItem, isDualPageVisible)\n"
                  "      getSharedPreferences(\"tartil\", MODE_PRIVATE).edit().putInt(\"lastPage\", p).apply()\n"
                  "    } catch (t: Throwable) {\n"
                  "    }\n")
    if _pause_old in _s:
        _s = _s.replace(_pause_old, _pause_new, 1)
        print("lastPage saved on pause")

    _old = "    state.putInt(LAST_READ_PAGE, lastPage)"
    _new = ("    state.putInt(LAST_READ_PAGE, lastPage)\n"
            "    getSharedPreferences(\"tartil\", MODE_PRIVATE).edit()\n"
            "      .putInt(\"lastPage\", lastPage).apply()")
    if _old in _s:
        _s = _s.replace(_old, _new, 1)
        write(_pager, _s)
        print("lastPage persistence added")

# ---------- 3) app manifest : library manifest ----------
p = os.path.join(QURAN, "app", "src", "main", "AndroidManifest.xml")
s = read(p)
s = sub1(s, '    android:name=".QuranApplication"\n', '', "application name")
s = sub1(s, '    android:label="@string/app_name"\n', '', "application label")
s = sub1(s, '    android:icon="@mipmap/ic_launcher"\n', '', "application icon")
s = sub1(s, '    android:roundIcon="@mipmap/ic_launcher_round"\n', '', "application roundIcon")
s = sub1(s, '    android:banner="@mipmap/tv_banner"\n', '', "application banner")
# لا لانشر من المكتبة
s = re.sub(r"\n      <intent-filter>\s*<action android:name=\"android.intent.action.MAIN\"/>.*?</intent-filter>", "", s, count=1, flags=re.S)
write(p, s)

# ---------- 4) غلاف ترتيل ----------
if SHELL:
    dst = os.path.join(QURAN, "tartil")
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    os.makedirs(dst, exist_ok=True)
    shutil.copytree(os.path.join(SHELL, "src"), os.path.join(dst, "src"))

    build = '''plugins {
  alias(libs.plugins.android.application)
}

android {
  namespace = "com.tartilquran.app"
  compileSdk = 37

  defaultConfig {
    applicationId = "com.tartilquran.app"
    minSdk = 24
    targetSdk = 34
    versionCode = 12
    versionName = "1.3.5"
    missingDimensionStrategy("pageType", "madani")
  }

  signingConfigs {
    create("release") {
      storeFile = file(System.getenv("KS_PATH") ?: "../../tartil.keystore")
      storePassword = System.getenv("KS_PASS") ?: "tartil-build"
      keyAlias = System.getenv("KS_ALIAS") ?: "tartil"
      keyPassword = System.getenv("KS_PASS") ?: "tartil-build"
    }
  }

  buildTypes {
    getByName("release") {
      isMinifyEnabled = true
      isShrinkResources = true
      proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
      signingConfig = signingConfigs.getByName("release")
    }
  }

  compileOptions {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
  }
}

dependencies {
  implementation(project(":mushaf"))
  implementation("androidx.webkit:webkit:1.11.0")
  implementation(platform(libs.compose.bom))
  implementation("androidx.compose.runtime:runtime")
  implementation("androidx.compose.ui:ui")
  implementation("androidx.compose.foundation:foundation")
  implementation("androidx.compose.material3:material3")
  implementation(project(":common:di"))
  implementation(libs.androidx.work.runtime.ktx)
}
'''
    write(os.path.join(dst, "build.gradle.kts"), build)

    app = '''package com.tartilquran.app;

import com.quran.labs.androidquran.QuranApplication;

/** تطبيق ترتيل: يورث كلاس تطبيق quran_android عشان حقن التبعيات وشاشات المصحف تشتغل. */
public class TartilApplication extends QuranApplication {
}
'''
    write(os.path.join(dst, "src", "main", "java", "com", "tartilquran", "app", "TartilApplication.java"), app)

    man = read(os.path.join(dst, "src", "main", "AndroidManifest.xml"))
    man = man.replace(
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android">',
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android"\n    xmlns:tools="http://schemas.android.com/tools">',
    )
    man = man.replace(
        '    <application\n        android:label="ترتيل"',
        '    <application\n        android:name=".TartilApplication"\n        tools:replace="android:name"\n        android:label="ترتيل"',
    )
    # التطبيق بياخد ثيم quran_android على مستوى التطبيق، وشاشة الويب بتحتفظ بثيم ترتيل
    man = man.replace('tools:replace="android:name"', 'tools:replace="android:name,android:theme"')
    man = man.replace(
        '        <activity\n            android:name=".MainActivity"\n            android:exported="true"',
        '        <activity\n            android:name=".MainActivity"\n            android:theme="@style/TartilTheme"\n            android:exported="true"',
    )
    man = man.replace('        android:theme="@style/TartilTheme"\n        android:usesCleartextTraffic',
                      '        android:theme="@style/Quran"\n        android:usesCleartextTraffic')

    # WorkManager: التطبيق بيعمل تهيئة بنفسه (Configuration.Provider)، فلازم نشيل
    # الـinitializer الافتراضي الجاي من المكتبة وإلا التطبيق يقع عند الفتح.
    wm = (
        '        <provider\n'
        '            android:name="androidx.startup.InitializationProvider"\n'
        '            android:authorities="${applicationId}.androidx-startup"\n'
        '            android:exported="false"\n'
        '            tools:node="merge">\n'
        '            <meta-data\n'
        '                android:name="androidx.work.WorkManagerInitializer"\n'
        '                android:value="androidx.startup"\n'
        '                tools:node="remove"/>\n'
        '        </provider>\n'
    )
    man = man.replace(
        '        android:hardwareAccelerated="true">\n',
        '        android:hardwareAccelerated="true">\n' + wm,
        1,
    )
    write(os.path.join(dst, "src", "main", "AndroidManifest.xml"), man)

print("patched:", QURAN)
