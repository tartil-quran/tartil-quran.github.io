#!/usr/bin/env python3
"""يلوّن واجهة quran_android بألوان ترتيل. مش بيلمس أي واجهة أو شاشة، ألوان بس."""
import os
import re
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "qa"

MAP = {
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

changed = 0
for dirpath, _dirs, files in os.walk(ROOT):
    if os.sep + "build" + os.sep in dirpath:
        continue
    for fn in files:
        if fn != "colors.xml":
            continue
        p = os.path.join(dirpath, fn)
        with open(p, encoding="utf-8") as f:
            s = f.read()
        orig = s
        for name, val in MAP.items():
            s = re.sub(
                r'(<color name="%s">)[^<]*(</color>)' % re.escape(name),
                lambda m, v=val: m.group(1) + v + m.group(2),
                s,
            )
        if s != orig:
            with open(p, "w", encoding="utf-8") as f:
                f.write(s)
            changed += 1
            print("recolored:", p)
print("files changed:", changed)
