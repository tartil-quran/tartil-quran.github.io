#!/usr/bin/env python3
"""ثيم ترتيل لواجهة quran_android: ألوان + الوضع الغامق افتراضي. مفيش أي تغيير في الشاشات."""
import os
import re
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "qa"

DAY = {
    "surface": "#fffaf6ec",
    "page_background": "#fffaf6ec",
    "accent_navy_gold": "#ff0b6b52",
    "accent_color": "#ff0b6b52",
    "toolbar_text": "#ff04241d",
    "toolbar_icon_tint": "#ff04241d",
    "toolbar_secondary_text": "#ff5d6f68",
    "title_color": "#ff04241d",
    "sura_number_color": "#ff04241d",
    "sura_details_color": "#ff5d6f68",
    "audio_highlight": "#40c9a54c",
    "selection_highlight": "#400b6b52",
    "bookmark_highlight": "#40c9a54c",
    "header_background": "#ffe7dfcf",
}

NIGHT = {
    "surface": "#ff04241d",
    "panel_background_color": "#ff073028",
    "secondary_dark_background": "#ff073028",
    "accent_navy_gold": "#ffc9a54c",
    "accent_color": "#ffc9a54c",
    "toolbar_text": "#fffaf6ec",
    "toolbar_icon_tint": "#ffe6cf95",
    "toolbar_secondary_text": "#cffaf6ec",
    "title_color": "#fffaf6ec",
    "sura_number_color": "#ffe6cf95",
    "sura_details_color": "#b3faf6ec",
    "header_background": "#ff0b6b52",
    "icon_tint": "#ffe6cf95",
    "download_button_background": "#ff0b6b52",
    "default_text": "#fffaf6ec",
    "text_primary": "#fffaf6ec",
    "text_hint_color": "#80faf6ec",
    "ripple_dark": "#33e6cf95",
    "page_background": "#ff04241d",
    "audio_highlight": "#40c9a54c",
    "selection_highlight": "#400b6b52",
    "bookmark_highlight": "#40c9a54c",
}

changed = []
for dirpath, _dirs, files in os.walk(ROOT):
    if os.sep + "build" + os.sep in dirpath:
        continue
    for fn in files:
        if fn != "colors.xml":
            continue
        p = os.path.join(dirpath, fn)
        night = "values-night" in dirpath
        mapping = NIGHT if night else DAY
        with open(p, encoding="utf-8") as f:
            s = f.read()
        orig = s
        for name, val in mapping.items():
            s = re.sub(
                r'(<color name="%s">)[^<]*(</color>)' % re.escape(name),
                lambda m, v=val: m.group(1) + v + m.group(2),
                s,
            )
        if s != orig:
            with open(p, "w", encoding="utf-8") as f:
                f.write(s)
            changed.append(p)

# الوضع الغامق يبقى الافتراضي بدل ما يتبع إعداد الموبايل
app_kt = os.path.join(
    ROOT, "app", "src", "main", "java", "com", "quran", "labs", "androidquran", "QuranApplication.kt"
)
if os.path.exists(app_kt):
    with open(app_kt, encoding="utf-8") as f:
        s = f.read()
    old = "    val theme = quranSettings.currentTheme()"
    new = "    val theme = com.quran.labs.androidquran.data.Constants.THEME_DARK"
    if old in s:
        s = s.replace(old, new, 1)
        with open(app_kt, "w", encoding="utf-8") as f:
            f.write(s)
        changed.append(app_kt)
    else:
        print("WARN: dark-theme anchor not found in QuranApplication.kt")

# صفحات المصحف كمان تبقى على الوضع الغامق افتراضيًا
for dirpath, _dirs, files in os.walk(ROOT):
    if os.sep + "build" + os.sep in dirpath:
        continue
    for fn in files:
        if not fn.endswith((".kt", ".java")):
            continue
        p = os.path.join(dirpath, fn)
        with open(p, encoding="utf-8") as f:
            s2 = f.read()
        if "PREF_NIGHT_MODE, false" not in s2:
            continue
        s2 = s2.replace("PREF_NIGHT_MODE, false", "PREF_NIGHT_MODE, true")
        with open(p, "w", encoding="utf-8") as f:
            f.write(s2)
        changed.append(p)

print("files changed:", len(changed))
for c in changed:
    print(" -", c)
