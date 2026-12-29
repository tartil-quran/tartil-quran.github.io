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

# أيقونة إشعار التشغيل بتيجي من drawable/icon في الفليفر.
# بنستبدل محتوى الملفات دي بأيقونة ترتيل (مش بنشيلها، عشان الكود بيعمل R.drawable.icon)
TARTIL_ICON_PNG = "iVBORw0KGgoAAAANSUhEUgAAAMAAAADACAYAAABS3GwHAAAZ3ElEQVR4nO2deZydVX3/3+c8z7137jYzmUz2fV9IJBg2RZAqQUj8ofVnRG0irwJKEexCSypqU8FSqrbWVvmxi5ZG5AcWN8BSpZTF2hYFCWSBDAlZCMkkmcyduz/L6R/n3kkMmZnnTiZzZ+5z3n9AAve59znL55zv93u+5xyRTCUVBkNIkfV+AYOhnhgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEUAdkUIghKj3a4QaI4A6IADXVbS3xhjXGsX1FEYG9cEIoA5IKSiVXE5f1MryRWMoFV2kNBKoB0YAdUApEFJw4dkTed/ZExFSoFS93yqcGAEMM5YU5IouZ5zSxmnzWzltfiunn9JGruhimVlg2DECGEaEAM9XxCKSa1fPxbIEliX4zOq5xCISz1cYn3h4MQIYRqQQ5PIun149l+WLxlAoeRRKHssXjeHa1XPJ5R2kUcCwYgQwTNiWINNT5iMrpnHZyhn05BwsKbCkoCfnsnblDD6yYjqZnjK2ZUQwXBgBDAOWJejOlLn4XZP4808soFjy4JjAZ6Hk8dnLFrLy3Ml0ZxwsI4JhwQjgJCLQTm8mU+b9503mS1ctwfcVvuK3bH0hdGTI83xuuuoU3v/uyWQyZSwpjE9wkhHJVNIE4E4CUoBCkM05fPR901m3dgGup/B9v8/VX6UUUgoiluRvN2xlw2M7SSVtBOCbVjopGAGcBCwpKLs+jutzzYfn8skPzqJQ9N4y8ldj/8f+Nykg3mRx9w+3c+tDHdiWIGrrKJFhaDECGGIsS5AruKTiNl+4fDGrzplId85BcMScUUo7xQczZQDGNkdx/SPpEEqBQtGSjPLT/9zLTfdsoifvkYxbeJ5prqHE+ABDhBAVe7/HYe7UFHfcsJxV50zkcNapJL0d+axSiqaoZMuODFt39NAUlaijloKF0CHTwz1l3nf2RO743OnMm5Yi0+MYv2CIMQIYAqQUKB8yWYeV75rEXZ9bzqJZzRyudNhjUUAkInnq+QP8x/OdRGx53FQIyxJ0Zx0Wzkhz5w1vZ9W5k8jkHHwfkzs0RNj1foHRjiUFhZJHxJZc/4kFrL1oOmVXkSu4xw1lKgVRW7Kns8CzvzkAAt44UCCdiOis0GMesSxBvuCSaLK55dNLWTqnhX/8/9soljziMcv4BSeImQEGSa/Jk3WYPiHBretO4/ffP5N8ycP1VJ95PZ6vSMZtHvzZbvYdKrHvYIkHfrabZNzuszNLKXA9Ra7o8omVM7ht3WlMn5ggkzUm0YlinOBBIKXA8xT5gsvF50xi3doFtLdG6ckdf9SvUu38m7ZnuOqvf9Xr+EopuPNzy1k8q5l8of/UaM9TpBM2B7vLfPm+rTz2i70kmmwsS+Cb2aBmjABqxJKCfNEjGhV8ZvU8fu+i6TiuT8nx+83m9JXCtiSO63PVLb9i0/YMiSZtgeaLLotnNXPnDcuJ2BLHVch+5uZqQl3Eltz/+E7+8YFtFMuenkVMlKgmjAkUkKNNntlTktz+2eVctmoG+aKL4/Zt8kAl/x9BLCK55d4tbHy1m2STrVeFfUWyyWbjtm5u/vYWohHZuzLcF5YUOK4iX3RZe/EMbv/scuZNS5PpcZDGJKoJMwMEoNfkKbp84Lwp/Oma+bSmImTz/Zs8cCSm35yM8HcbXuFbP9xOcyryFnu/Kq7fv2Qmf7ZmAZlj1g76wvMUqYRNd87haxte4eEn9xiTqAaMAAbAsrTJE4tI/uij8/jYhdMolX3Kbv8mDxy9oBXh1oc6uPXBbaQTdp9pDVIIevIO13x4LtesnvOWBbS+8HxF1JbEopLvPb6Lf3jgVYoln4RZOBsQI4A+qDqnmazDnGkp1l+5mDMWjQncKbUJo0gnInzzwW3c9i8dpOIRUIq+KlwAoiKCP/jQHK79yFyyeQcC/p5SipZ0hF9v7uLGezbz6us9NKci+EqZLZd9YARwHKQQKKXI5l3e946JfPayhYGiPFX8Sj5PIm7x9ftf5Z4fbiediKD66fxVjhbB5ZfM4rqPzSdXdLUfEcC2r5pEXZkyt3xnCz/9xZskEzZSCHyjgrdgBHAMlhSUHB/fV1z94TlcccksHNenPECUp4rvKyxLEItYfOW+rWx47HXSqQjKH7jzVxHoTfM9WYePXzyddWsW4Hg+rqsCrQBXTaJIRHLvj3fw/x7qQAh6t10ajmAEcBSWJcjmXdpaoqy/YjEXnDGeTM5FoUf0gdDhSb06e9Pdm/jJU2+QTtfW+av0iqDHYdW5k/jLKxdjWZKS4wUTotLf0ZKM8PPn9nHj3Zs41F0mmTCh0qMxAqhgWdreXzizmZuvXsLCGWm6s8F3Znm+IhGzyeQcPnfbRp55/sBxoz01v1fFD3nnqe3ccs0SWpJR8qXgJ0h4nqIlFeGVnT18/vaX2PRaRr+XEQFgBPBb5sbvnDGeGz91Ci3JCNmCG3hvruspmhM2u/cXuP4bL/JSRzctKZ3bMxTYlaS4JXNa+Mq1b2PaxDiZXPD38zxFMm7RnXP54p0v88T/7K/ZLGtUQi0A7VQKsnmHS1dM48/XLkDBgKu6R+N5OvKycVs3677xIrv2FUgnh97MsCy9eX7q+DhfvnYpp85vpbunthkqGpFIIfjqfVu5//GdpBIRINwRotAKoLrami96XLN6Dn/wodnkih6+F8zRBN2pWlMRnvx1J1+4/SUyOZfESczQrGaephI2N1+9hPPfPo7D2eOnXB8P39dlS8Zt7viXDr75YAeJJmvAledGJpQCkAI8H8qOz/VrF7B25Qy6s04lBDnw8wpQvqIlFeWHT+3hxrs3odTwRFmqUSop4AtXLOZ33z1Zv7sIlgJx9OLcP/90J1+9bysRW2LJcO47Dp0ApBC9m9PXX7mYD50/ha7j7Nrqi+oCV3MywnceeZ2/27CVaERiWXLYUg90aoZOwPvTj8/nslUz6cm7QEABK52cNyYd5eEn93DjXS8jpcS2wrdWECoBiMrI73mKmz51Ch949yS6ajiDp7oYlWiyuPWhDm7/fgepuI0Qwz96CgEoyBZcPvXB2Xzm0rnki17gBTPQ9dDaHOXHT7/B+jteRkqBHbKZIDQCqNq5juvzpauW8H/Om8zhTLnmzh+PWXz5n7ay4dEdpFKR3v9X67sIIY5sgkenMQz2e3p6yvzeyhmsW7uQYnkwIojwo6e0CGxb6iNdQtErQrIlstoXiiWPL1yxiEvOm8yhTPAjCKvn9UQjkpvv3cwD/7qTdDpac6etbnbX+we0ww0gLdGb319L3o7SyqE5HWXDo69Tdnw+f/kiypWV7CC3z1iW4HDG4QPnTaFQ8vmrezYRj1lUJpiGJxwCkIKenMOffHw+l14wja4azt/0lXY8I7bkxrs28fC/76E5Ha3Z2ZVSd/xiyaV9TIxl01KMH9MEwP6uIq/uynKgq0RTzNJCCPj9Ch2Nak5HefBnu3E8xforFuPi4/nBVrAtS9DVU+bSFdPoyTl87buvkE7qdYJGp+EFUF1J/fhF07nykll6dTdg2FApsCRELMn6O17mx//xBs3Nta+iSinIF13amqN8+sNzWHHmBMaPidEUswA9M+3vKvFv/72Pf370dQ5myiQqG2aCokUQ4QdP7MF1FTdddQrg4/vBzCFLCrp7ylx+ySz2HSqy4dGdNKdPfCV7pNPQPoAlBZmcw/nLx/G1P16G6/pvOZ2tL6p2dCxaGfmf2DOoDiGlPihryewW/urqJcybniRf8HBc1RtxkUIQsQWJuMW2nTk+f/tLvNTRTaqfjfJ9YVc68gffM5UvfnIxpbIf2Ceofi5iS677+gs8+atOmpONLYKG3RIpK4tGMyclWX/FYoDAF1Coyj8TTTZfuW8rDz+xe3CdX+jRffaUJF+/bhkzJyU4dNjBcVXvFsvqqQ6Oqzh02GHGpAT/8CfLmDM1RaHkBTJhjsatmEM/eGI3X/6nrZV9x8FSHoTQi2UKxforFzNrclK/QwOfQdSQAhDohozYgvVXLmbcmBjFcvCG9H1FOhnhtu938N3Hdg7K5gd6s0jXrVnAhLYYPTkH2z7+eoMQYNvaVxnfFuP6NQv0voSaf/WIT3D/Yzu57fsdpBORwOaUlIJS2Wdca4y/uHIxEVtvrWxUCTSkAKTUN7F88gOzecfSsWRywbMnXV/Rmo7w0BO7ue37HaSSwTvPW96h4PKOt7Vz1tKxZHIOtj1wddu2pDvncPaSNt556lhyAxyT0he+r0intIgf/PluWmtIztOmo8s7lozlkx+cTS7fuLdYNpwALCnIFlzOWtrG2pUzdMerIWGsOWHz7AsH+ZvvbCEeswhqPhyLAFBw3mnt2LL2kdyyBOctawd17FUawVDoN9frFlt45jcHarLnbUv7T2tXzuCspWPJFhrzEr+GEoBAj+DJJpvrPja/pnCirxTxqMXu/QX+8q6X8Ty9s2uwC0Ker4hFLWZPSR33yMN+yyH0RdqzpqSIRQefXKeUFpLnK7545yZ27csRj1qB0x18XxGxJNd9bB7JJvu3TrBuFBpKAFIK8nmX1RdMZenclsDmg7bVBa6vuPHuTew9UKApap1wbo+UglTc/q2Tn4OilCIVt0/Y9PB9RVPUYu/BAjfdvRnXV5U9zwM/WzXjls5r4SMXTCXfgKZQwwhACCiVPWZOTrL24hnkijU6vQmbu37wGr/8zcEhDf1VR35Rw9hZ/exQHXDl+Tp575cvHuSuh1+rHM0S3CnOFTzWXDyDGZOTlMpeQx281TACkEJHLy69cBoTx8ZwHD/YKQqVzv/0Cwf49k92kEoO3U6ukYTrKVLJCN95ZAdP/+YA6USwNQYdovWZ2BbjoxdOpVT2G+oq14YQgBRQLHvMnpZi1Tsn6hPbgpg+Sjt7PTmXv7//Vb1q2hA1cnyE1Nmwf//dV8jkXCIBfZxqYGHVOZOYPS1FsYFmgYZobiEE5bLPh86fQntrDMcLFjrxlT6t+d5HdrBle4ZE/MTt/pGM7ysScYst23v49iM7SMSDm0KOp2hvifG7755MuYFmgVEvACH0Ht6J7U2sOGtCZfU0yLEhikTMYvP2Hh54fBeJkJys7HmKRNzmgcd3sXl7hkQsWFRICkGx7PHeMyYwri1G2Q1mYo50Rr0ApBCUSh7vOrWdKePilALa/ijt4H3rR9trWitoBKox/nt+tCNwoEAIKJZ9pk9I8K5l4ygWgw00I51RLwBf6dXT95w+vnIMeZBntOnz3JYufv7cPlIBHcJGwfP18YlP/M9+ntvcpY9qDzALVPcIrDhjPHZENsTOsVEtACGg7HhMn5hgydwWiqWgcWoBCr73+K7KjDH6R7JaEUJQcj2+92+7Ko7wwHUgpaBYclkyt4XpExKUndHvDI9qAUghKDs+y+a30paOaud3AHwFiZjFxte6eeaFzt6LKsJG9WKOZ17o5KXXuiu+wMDPOZ6iLR3l1HktlJ3R7wyPagEo9Cxw6ryWwOFLpRS2JXj02TfJF4Kds9moWFKQL3g8+uyb2JYIvGItJZw6v7Uhtk2OagH4vs7ZXzgzjRNgNFIKohHJ3oNFnvz1fmIBIyCNiq8UsZjFk7/uZO/BAtHI8e8rPhptdvosnJEmHh/9s+eoFUB1hXJCW4wJY5oCmj864e25zYfY2xmswRuZ3gGhs8Bzm7sCJcoJBI6nmNDWxIQxMZxRHg4dxQLQDTG+rYmWtN6nO1BDCLQP8NTzBwJHjBodgTYLn3r+QO+R6v1+Xhw5D3VCW1Ml03X01uToFQD6eMJJY5uI2HJA+1Upvde1s6vIxm3dRGtIC25kfKWIRi02buum83CpUpf9P6OUImpJJo6NjfrdYqNWAAAoaG+NBXLGlFLEopJtu7K8ebBIxB58rn8joQcGwb5DRbbt6iEWDTCYoGeC9jGxUe8Fj24BAC2pSCBbRqGjHi92dAdymMOErORSbdyWwQq6e03o22dGO6NbAEqf0xlw6QvPV3Tszhnj/3gI6Nid1SdnBPu4PnHCzAD1pHJD+wAtVh39s3mXnfvy2JUjCA0aXylsW/L6m/neVPIgtaPzp0Z3PY5yARAsAlHZG9uTd+k8VApV4ltQbEvQ2VWip1C5Cnagfi0C1v0IZ9QLIAiqMlN0Zcr6fCARoIHDhDqS7tyVcSozQDgqKBQCqM4AXRmnIgDT/4+meoBXsezTVT0yPiQVFAoB6LCdIF9yR/3CzclCCH3rTL7oIQZ5It1oJBQCgEoOi6vPzTdRoOMgdJSsUXZ6BSVUAnBcBaN85fJkIQB8Nepze2olNAKA8Fz7cyKErY5CJQCD4ViMAAyhxgjAEGqMAAyhxgjAEGoa/pbIWqgeqaJ8nQgg0FesAqNu72sjleVkYgQAlbu4FNm8W9k4Y2FJfV9AqeAihCAZtxCIEZ9F2khlGQ5CLwB92JOHlHD+28dx7rJ2Zk9NkU7Y9ORdXtud5ekXDvCLF/We2abYyD1At5HKMlyEWgDVG1BmT0ly/ZqFnL20DdsSuK5CKZ0zdMbiMfzf907lv146xFfv20rH7uyIPEqxkcoynITWCZZC396+ZHYLd96wnHNOHUu+4NKddciXXIpln3yp8veCyzlvG8udNyxnydwWckV3RG2pbKSyDDehFIAQ4Hg+Y5uj3Hz1EtpbY3RnHWTl4mop9F2+UlT+LgWHsw5jW6P89dVLGNsycs7DaaSy1INQCqBqK6+5eAZzp6XI5Ac+Ht22BJm8w5xpKdZcPF3b2iOg10gxRGUJ6RGR4ROAEDiuvgl9xZkTyBddbBmsGmwpyRdcVpw5Mi6JqKZ4D0VZHNcfulv5RhEhFACUyj7zpqcZPzaG4wa/w7eaUj2+Lca8aWnKdT5avXo11FCUpVT2Q7lPInwCQN+Y2N4a1XcB1xgL95WiKWLR3hrF9+q7t0CgF7WGoiyNeDNmEMIngEqPtS0xaBteSqHt7JHQZ9QQlQXMDGAwhA0jAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBq73i9QRUqBIPjl61IK/UwNt5sLUf2d2p7r77ukFH2+sxqCm+T7K+Ng6uB4VMuiKn+u9bn+6uAtz6Db2PeHoHKGgLoLoFrh2byLUgopg7WAJQW+5+K4KlCjCQGOq/DLLiAolf1BdxwhoFT28T2XXEHg9dGYSp2YCJSCXMHt8z2rdTAUZfHKLqBqr0/PJVeQfdbBsfi+QghBMm4BQzNInAgimUrW7RWEANdVeL7i3GXtnHvaOCaNjSECtIAAXE8xa0qScWNiuP00nFJg24LOrhLb38gBMK41xuwpycANfvR3RWzBa3tydHaVsK3+R79FM5uJxyz8GltaCkGh5LF5R6bPz1TrYNyYISjL4RIAsybXWJ97cgPWwZHnFHsPlnjq+U6eeeEAliX0s3UUQd0EUO38iSaLz1++iAvPmoiUtU2NQghKZS9Qw1cbOxbVI4/r+hQHOXIqBU1RiW1L1ACtVyx5DHa2lwKaYla/nxFCDFlZgEHV50B1cDRSCnxf8a+/3MfN926mUPSw7fqJoK4zgOspvvqHb+OisydyoFuPQLW2oRDBbWBtkqianxvou/ojqEnXF0EGhKEsy2DrM/BvVf7d3hLjsf/cy7pvbMS2TtCJOQHq4gNIKejJOVxy3mQuOHM8nYeL2NbJD0gJQSDzari/qz9OVEBBGGxZTqQOOg8XWXHmBFactZ+fPP0G6WSkLo5xfcKgSmFZkvecPh7PU8PSkQwjCyF08OC9p4/HskTdvOG6CMBXEItIJo+L43kKaQQQOoQQeJ5iyrg4sYg1aD/pRKnbQphSCs9TIEAFjiIbGgfd9q7n1+xHDCV1EYCUgmLZZ9vuLBFb1j0WbBh+dBRJsm13lmLZGxZf53jUyQfQDtQjz+zFcXykoOY4uWH04iuFFOA4Po88u1ebwHVq/rpEgXylSMZt/uvlQ3zrxzu4dvUcunMujuvXrSJ6EZXoBgKF0rPTSXgnITgS8z3BFeO+f2R4ylLrO0VsSXPC5psPdvDfL3eRSth1S42o30IYui1Kjs+ai6Zz2aqZtLdGsS15wrktJ4Lv63QApXR0KmKLIZ+eldK2bzV9wJLipJR7OMpSC9VyHzhc5tuP7GDDT3cSi8iacsCGmrouhIEWQrbgMnVCgtMXjWHS2Ka6CcBX0N4SZd60NKmETTbv8uquHg50lxmqfqMA25LMmZJk8rg4AG90FujYk8P1/JoXAvtiOMpSK0rB3oNFntvUxe79eVJxu/4TUr0FAHoELDk+pbIHXp1fx9LL+5bUceqT8k4C7KhFxNY90XEVbtkb+mFwOMoyyHeKRuSIyAgdEQKASmqtNljrilKgfB2YFYAYgnTj4+H7qtfur6YVDzXDVZbaXkr7gCMl5lH3dOgqSoE3UmqlgkJ3oJP+Owq9JnIyf4PhKctow+wIM4QaIwBDqDECMIQaIwBDqDECMIQaIwBDqDECMIQaIwBDqDECMIQaIwBDqPlfm/33o8AAuvoAAAAASUVORK5CYII="
for _flav in ("madani", "naskh", "qaloon", "warsh"):
    _fd = os.path.join(QURAN, "app", "src", _flav, "res")
    if not os.path.isdir(_fd):
        continue
    for _root, _dirs, _files in os.walk(_fd):
        for _f in _files:
            if _f == "icon.png":
                with open(os.path.join(_root, _f), "wb") as _ih:
                    _ih.write(__import__("base64").b64decode(TARTIL_ICON_PNG))
                print("tartil notification icon ->", os.path.join(_root, _f))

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

# إشعار التشغيل: الضغط عليه يرجّع لترتيل (شاشة الويب) بدل شاشة القراءة
_audio = os.path.join(QURAN, "app", "src", "main", "java", "com", "quran", "labs", "androidquran", "service", "AudioService.kt")
if os.path.exists(_audio):
    _a = read(_audio)
    _a_old = "Intent(appContext, PagerActivity::class.java)"
    _a_new = ("Intent().setClassName(appContext, \"com.tartilquran.app.HomeActivity\").apply {\n"
              "          addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)\n"
              "          try {\n"
              "            val q = audioQueue\n"
              "            if (q != null) {\n"
              "              val sa = q.getCurrentPlaybackAyah()\n"
              "              putExtra(\"mushafPage\", quranInfo.getPageFromSuraAyah(sa.sura, sa.ayah))\n"
              "            }\n"
              "          } catch (t: Throwable) {\n"
              "          }\n"
              "        }")
    if _a_old in _a:
        _a = _a.replace(_a_old, _a_new, 1)
        print("notification opens playing page")

    # حالة التشغيل بتتكتب في إعدادات ترتيل عشان الغلاف يعرف يفتح نفس الموضع
    _u_old = "  private fun updateAudioPlaybackStatus() {\n"
    _u_new = ("  private fun updateAudioPlaybackStatus() {\n"
              "    try {\n"
              "      val playing = state == State.Playing || state == State.Preparing || state == State.Paused\n"
              "      var page = 0\n"
              "      if (playing) {\n"
              "        val q = audioQueue\n"
              "        if (q != null) {\n"
              "          val sa = q.getCurrentPlaybackAyah()\n"
              "          page = quranInfo.getPageFromSuraAyah(sa.sura, sa.ayah)\n"
              "        }\n"
              "      }\n"
              "      getSharedPreferences(\"tartil\", MODE_PRIVATE).edit()\n"
              "        .putBoolean(\"playing\", playing).putInt(\"playingPage\", page).apply()\n"
              "    } catch (t: Throwable) {\n"
              "    }\n")
    if _u_old in _a:
        _a = _a.replace(_u_old, _u_new, 1)
        print("playing state persisted")
    write(_audio, _a)

# ---------- شعار ترتيل في صفحة القراءة ----------
_mark = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="28dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#D6B36C" android:pathData="M32,34 L50,34 L50,74 L32,74 Z" />
    <path android:fillColor="#D6B36C" android:pathData="M58,34 L76,34 L76,74 L58,74 Z" />
    <path android:fillColor="#D6B36C" android:pathData="M52,32 L56,32 L56,76 L52,76 Z" />
</vector>
"""
write(os.path.join(QURAN, "app", "src", "main", "res", "drawable", "tartil_mark.xml"), _mark)

# شريط «Tartil» على صفحة القراءة اتشال (المستخدم مش عايزه)
print("brand pill removed")

# ---------- قايمة القراء الكاملة (٢٩ قارئ) ----------
_provider = os.path.join(QURAN, "pages", "madani", "src", "main", "java", "com", "quran",
                         "data", "page", "provider", "madani", "MadaniPageProvider.kt")
if os.path.exists(_provider):
    _p = read(_provider)
    _start = _p.find("  override fun getQaris(): List<Qari> {")
    _end = _p.find("\n  }\n", _start) if _start >= 0 else -1
    if _start >= 0 and _end > _start:
        _body = """    return listOf(
      Qari(
        0,
        audioR.string.qari_minshawi_murattal_gapless,
        url = "https://download.quranicaudio.com/quran/muhammad_siddeeq_al-minshaawee/",
        path = "minshawi_murattal",
        hasGaplessAlternative = false,
        db = "minshawi_murattal"
      ),
      Qari(
        1,
        audioR.string.qari_husary_gapless,
        url = "https://download.quranicaudio.com/quran/mahmood_khaleel_al-husaree/",
        path = "husary",
        hasGaplessAlternative = false,
        db = "husary"
      ),
      Qari(
        2,
        audioR.string.qari_abdulmuhsin_qasim_gapless,
        url = "https://download.quranicaudio.com/quran/abdul_muhsin_alqasim/",
        path = "abdul_muhsin_alqasim",
        hasGaplessAlternative = false,
        db = "abdul_muhsin_alqasim"
      ),
      Qari(
        3,
        audioR.string.qari_alzain_ahmad_gapless,
        url = "https://mirrors.quranicaudio.com/ourquraan/alzain_mohammad_ahmad/",
        path = "alzain_mohammad_ahmad",
        hasGaplessAlternative = false,
        db = "alzain_mohammad_ahmad"
      ),
      Qari(
        4,
        audioR.string.qari_ayman_suwaid_gapless,
        url = "https://mirrors.quranicaudio.com/tvquran/ayman_suwaid/",
        path = "ayman_suwaid",
        hasGaplessAlternative = false,
        db = "ayman_suwaid"
      ),
      Qari(
        5,
        audioR.string.qari_aziz_alili_gapless,
        url = "https://download.quranicaudio.com/quran/aziz_alili/",
        path = "aziz_alili",
        hasGaplessAlternative = false,
        db = "aziz_alili"
      ),
      Qari(
        6,
        audioR.string.qari_badr_al_turki_gapless,
        url = "https://download.quranicaudio.com/quran/badr_al_turki/mp3/",
        path = "badr_al_turki",
        hasGaplessAlternative = false,
        db = "badr_al_turki"
      ),
      Qari(
        7,
        audioR.string.qari_bandar_baleela_gapless,
        url = "https://download.quranicaudio.com/quran/bandar_baleela/complete/",
        path = "bandar_baleela",
        hasGaplessAlternative = false,
        db = "bandar_baleela"
      ),
      Qari(
        8,
        audioR.string.qari_hady_toure_gapless,
        url = "https://mirrors.quranicaudio.com/tvquran/hady_toure/",
        path = "hady_toure",
        hasGaplessAlternative = false,
        db = "hady_toure"
      ),
      Qari(
        9,
        audioR.string.qari_husary_muallim_gapless,
        url = "https://download.quranicaudio.com/quran/generated/husary_muallim/",
        path = "husary_muallim",
        hasGaplessAlternative = false,
        db = "husary_muallim"
      ),
      Qari(
        10,
        audioR.string.qari_husary_mujawwad_gapless,
        url = "https://download.quranicaudio.com/quran/generated/husary_mujawwad/",
        path = "husary_mujawwad",
        hasGaplessAlternative = false,
        db = "husary_mujawwad"
      ),
      Qari(
        11,
        audioR.string.qari_walk_gapless,
        url = "https://download.quranicaudio.com/quran/ibrahim_walk/",
        path = "ibrahim_walk",
        hasGaplessAlternative = false,
        db = "ibrahim_walk"
      ),
      Qari(
        12,
        audioR.string.qari_idrees_abkar_gapless,
        url = "https://download.quranicaudio.com/quran/idrees_abkar/mp3/",
        path = "idrees_abkar",
        hasGaplessAlternative = false,
        db = "idrees_abkar"
      ),
      Qari(
        13,
        audioR.string.qari_khalid_jalil_gapless,
        url = "https://mirrors.quranicaudio.com/tvquran/khalid_jalil/",
        path = "khalid_jalil",
        hasGaplessAlternative = false,
        db = "khalid_jalil"
      ),
      Qari(
        14,
        audioR.string.qari_minshawi_mujawwad_gapless,
        url = "https://download.quranicaudio.com/quran/minshawi_mujawwad/",
        path = "minshawi_mujawwad",
        hasGaplessAlternative = false,
        db = "minshawi_mujawwad"
      ),
      Qari(
        15,
        audioR.string.qari_mohammad_altablawi_gapless,
        url = "https://download.quranicaudio.com/quran/mohammad_altablawi/",
        path = "mohammad_altablawi",
        hasGaplessAlternative = false,
        db = "mohammad_altablawi"
      ),
      Qari(
        16,
        audioR.string.qari_luhaidan_gapless,
        url = "https://mirrors.quranicaudio.com/qurancentral/muhammad_al_luhaidan/mp3/",
        path = "muhammad_al_luhaidan",
        hasGaplessAlternative = false,
        db = "muhammad_al_luhaidan"
      ),
      Qari(
        17,
        audioR.string.qari_nabil_rifa3i_gapless,
        url = "https://download.quranicaudio.com/quran/nabil_rifa3i/reencode/",
        path = "nabil_rifa3i",
        hasGaplessAlternative = false,
        db = "nabil_rifa3i"
      ),
      Qari(
        18,
        audioR.string.qari_noreen_siddiq_gapless,
        url = "https://download.quranicaudio.com/quran/noreen_siddiq/reencode/",
        path = "noreen_siddiq",
        hasGaplessAlternative = false,
        db = "noreen_siddiq"
      ),
      Qari(
        19,
        audioR.string.qari_afasy,
        url = "https://mirrors.quranicaudio.com/everyayah/Alafasy_128kbps/",
        path = "afasy",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        20,
        audioR.string.qari_saad_al_ghamdi,
        url = "https://mirrors.quranicaudio.com/everyayah/Ghamadi_40kbps/",
        path = "ghamdi",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        21,
        audioR.string.qari_shatri,
        url = "https://mirrors.quranicaudio.com/everyayah/Abu_Bakr_Ash-Shaatree_128kbps/",
        path = "shatri",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        22,
        audioR.string.qari_muaiqly,
        url = "https://mirrors.quranicaudio.com/everyayah/Maher_AlMuaiqly_64kbps/",
        path = "muaiqly",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        23,
        audioR.string.qari_shuraym,
        url = "https://mirrors.quranicaudio.com/everyayah/Saood_ash-Shuraym_128kbps/",
        path = "shuraym",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        24,
        audioR.string.qari_hani_rifai,
        url = "https://mirrors.quranicaudio.com/everyayah/Hani_Rifai_192kbps/",
        path = "hani_rifai",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        25,
        audioR.string.qari_jibreel,
        url = "https://mirrors.quranicaudio.com/everyayah/Muhammad_Jibreel_128kbps/",
        path = "jibreel",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        26,
        audioR.string.qari_basfar,
        url = "https://mirrors.quranicaudio.com/everyayah/Abdullah_Basfar_192kbps/",
        path = "2",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        27,
        audioR.string.qari_sudais_gapless,
        url = "https://download.quranicaudio.com/quran/abdurrahmaan_as-sudays/",
        path = "abdurrahmaan_as-sudays",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        28,
        audioR.string.qari_abdulbaset_gapless,
        url = "https://download.quranicaudio.com/quran/abdul_basit_murattal/",
        path = "abdul_basit_murattal",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        29,
        audioR.string.qari_ajamy_gapless,
        url = "https://download.quranicaudio.com/quran/ahmed_ibn_3ali_al-3ajamy/",
        path = "ahmed_ibn_3ali_al-3ajamy",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        30,
        audioR.string.qari_ayyoub_gapless,
        url = "https://download.quranicaudio.com/quran/muhammad_ayyoob/",
        path = "muhammad_ayyoob",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        31,
        audioR.string.qari_fares_abbad_gapless,
        url = "https://download.quranicaudio.com/quran/fares/",
        path = "fares",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        32,
        audioR.string.qari_sahl_yaseen_gapless,
        url = "https://download.quranicaudio.com/quran/sahl_yaaseen/",
        path = "sahl_yaaseen",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        33,
        audioR.string.qari_juhany_gapless,
        url = "https://download.quranicaudio.com/quran/abdullaah_3awwaad_al-juhaynee/",
        path = "abdullaah_3awwaad_al-juhaynee",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        34,
        audioR.string.qari_ibrahim_alakhdar_gapless,
        url = "https://download.quranicaudio.com/quran/ibrahim_al_akhdar/",
        path = "ibrahim_al_akhdar",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        35,
        audioR.string.qari_salah_bukhatir_gapless,
        url = "https://download.quranicaudio.com/quran/salaah_bukhaatir/",
        path = "salaah_bukhaatir",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        36,
        audioR.string.qari_abdullah_matroud_gapless,
        url = "https://download.quranicaudio.com/quran/abdullah_matroud/",
        path = "abdullah_matroud",
        hasGaplessAlternative = false,
        db = null
      ),
      Qari(
        37,
        audioR.string.qari_ali_jaber_gapless,
        url = "https://download.quranicaudio.com/quran/ali_jaber/",
        path = "ali_jaber",
        hasGaplessAlternative = false,
        db = null
      )
    )"""
        _p = _p[:_start] + "  override fun getQaris(): List<Qari> {\n" + _body + "\n  }\n" + _p[_end + 4:]
        write(_provider, _p)
        print("full qari list installed")
    else:
        print("WARN: getQaris not found")

# ---------- قراء مكتبة ترتيل (اختياري — معطّل افتراضيًا) ----------
# لتفعيله: متغير البيئة TARTIL_QARIS=1 وقت البناء.
TARTIL_WANTED = [
    "جابر الشغيل", "محمود علي البنا", "ياسر الدوسري", "أحمد النفيس",
    "أحمد نعينع", "أكرم العلاقمي", "خليفة الطنيجي", "خالد الطبلاوي",
    "رعد الكردي", "عبد الرحمن الشحات", "عبد العزيز الزهراني",
    "عبدالرحمن الموسى", "عبدالله الأسمري", "عبدالهادي كناكري",
    "عمر القزابري", "محمد الهادي نوري", "محمد رشاد الشريف",
    "ناصر القطامي", "وديع اليمني", "ياسر سلامة", "مصطفى إسماعيل",
    "عبد الرشيد صوفي", "توفيق الصائغ",
]


def _norm_name(t):
    import re as _re
    t = _re.sub(r"[\u064B-\u0652\u0670\u06D6-\u06ED]", "", t or "")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه"),
                 ("ؤ", "و"), ("ئ", "ي")):
        t = t.replace(a, b)
    t = _re.sub(r"[^\w\s]", " ", t)
    t = _re.sub(r"\s+", " ", t).strip()
    return t.replace("عبد ", "عبد").replace("ابو ", "ابو")


def _tartil_qaris():
    import json as _json
    data = os.path.join(SHELL, "src", "main", "assets", "data")
    if not os.path.isdir(data):
        print("WARN tartil qaris: no assets/data")
        return []
    recs = {}
    for i in range(1, 9):
        f = os.path.join(data, "records-%d.json" % i)
        if os.path.exists(f):
            try:
                recs.update(_json.load(open(f, encoding="utf-8")))
            except Exception as e:
                print("WARN tartil qaris:", e)
    norm_map = {}
    for name, rows in recs.items():
        norm_map.setdefault(_norm_name(name), (name, rows))
    out = []
    for want in TARTIL_WANTED:
        nw = _norm_name(want)
        hit = norm_map.get(nw)
        if not hit:
            for k, v in norm_map.items():
                if nw and (nw in k or k in nw):
                    hit = v
                    break
        if not hit:
            toks = [t for t in nw.split() if len(t) >= 3]
            for k, v in norm_map.items():
                kt = set(k.split())
                if toks and all(t in kt for t in toks):
                    hit = v
                    break
        if not hit:
            print("tartil qaris: no library match for", want)
            continue
        name, rows = hit
        base = None
        for row in rows:
            try:
                url = row[4]
                surahs = row[3]
            except Exception:
                continue
            if url and url.endswith("001.mp3") and 1 in surahs:
                base = url[: -len("001.mp3")]
                break
        if not base:
            print("tartil qaris: no surah-1 url for", name)
            continue
        out.append((name, base))
    return out


def _apply_tartil_qaris():
    qaris = _tartil_qaris()
    if not qaris:
        print("tartil qaris: nothing to add")
        return
    res_dir = os.path.join(QURAN, "pages", "madani", "src", "main", "res", "values")
    xml = ['<?xml version="1.0" encoding="utf-8"?>', "<resources>"]
    for i, (name, _base) in enumerate(qaris, start=1):
        xml.append('  <string name="tartil_qari_%d">%s</string>' % (i, name))
    xml.append("</resources>")
    write(os.path.join(res_dir, "tartil_qaris.xml"), "\n".join(xml) + "\n")

    prov = os.path.join(QURAN, "pages", "madani", "src", "main", "java", "com", "quran",
                        "data", "page", "provider", "madani", "MadaniPageProvider.kt")
    src = read(prov)
    marker = "    )\n  }"
    idx = src.rfind(marker)
    if idx < 0:
        print("WARN tartil qaris: listOf end not found")
        return
    entries = []
    for i, (name, base) in enumerate(qaris, start=100):
        entries.append(
            '      Qari(\n        %d,\n        R.string.tartil_qari_%d,\n'
            '        url = "%s",\n        path = "tartil_%d",\n'
            '        hasGaplessAlternative = false,\n        db = null\n      )'
            % (i, i - 99, base, i))
    src = src[:idx] + ",\n" + ",\n".join(entries) + src[idx:]
    write(prov, src)
    print("tartil qaris added:", len(qaris))


if os.environ.get("TARTIL_QARIS", "") == "1":
    _apply_tartil_qaris()
else:
    print("tartil qaris: disabled (set TARTIL_QARIS=1 to enable)")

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
# ثيمات شاشات المصحف: نفس ثيم quran_android + انتقال ناعم (fade) بدل القفزة
s = s.replace('android:theme="@style/QuranToolBarDayNight"', 'android:theme="@style/TartilMushafTheme"')
s = s.replace('android:theme="@style/QuranToolBar.Overlay"', 'android:theme="@style/TartilPagerTheme"')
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
    versionCode = __TARTIL_VERSION_CODE__
    versionName = "__TARTIL_VERSION_NAME__"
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
    # أرقام الإصدار مصدرها الوحيد android/app/build.gradle
    _shell_gradle = read(os.path.join(SHELL, "build.gradle"))
    _vc = re.search(r"versionCode\s+(\d+)", _shell_gradle)
    _vn = re.search(r'versionName\s+"([^"]+)"', _shell_gradle)
    if not _vc or not _vn:
        raise SystemExit("MISSING versionCode/versionName in android/app/build.gradle")
    build = build.replace("__TARTIL_VERSION_CODE__", _vc.group(1))
    build = build.replace("__TARTIL_VERSION_NAME__", _vn.group(1))
    print("tartil version:", _vc.group(1), _vn.group(1))
    write(os.path.join(dst, "build.gradle.kts"), build)

    app = '''package com.tartilquran.app;

import com.quran.labs.androidquran.QuranApplication;

/** تطبيق ترتيل: يورث كلاس تطبيق quran_android عشان حقن التبعيات وشاشات المصحف تشتغل. */
public class TartilApplication extends QuranApplication {
}
'''
    write(os.path.join(dst, "src", "main", "java", "com", "tartilquran", "app", "TartilApplication.java"), app)

    # ---------- موارد غلاف ترتيل: الثيمات + أيقونة إشعار التشغيل ----------
    import base64 as _b64
    _res = os.path.join(dst, "src", "main", "res")
    write(os.path.join(_res, "anim", "tartil_in.xml"), """<?xml version="1.0" encoding="utf-8"?>
<set xmlns:android="http://schemas.android.com/apk/res/android"
     android:interpolator="@android:interpolator/accelerate_decelerate"
     android:shareInterpolator="true">
    <alpha android:fromAlpha="0.0" android:toAlpha="1.0" android:duration="220" />
    <translate android:fromYDelta="6dp" android:toYDelta="0" android:duration="220" />
</set>
""")
    write(os.path.join(_res, "anim", "tartil_none.xml"), """<?xml version="1.0" encoding="utf-8"?>
<alpha xmlns:android="http://schemas.android.com/apk/res/android"
    android:fromAlpha="1.0" android:toAlpha="1.0" android:duration="1" />
""")
    write(os.path.join(_res, "values", "styles.xml"), """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="TartilTheme" parent="@android:style/Theme.Material.NoActionBar">
        <item name="android:statusBarColor">#0C0C0C</item>
        <item name="android:navigationBarColor">#0C0C0C</item>
        <item name="android:windowBackground">#0C0C0C</item>
        <item name="android:windowLightStatusBar">false</item>
        <item name="android:windowAnimationStyle">@style/TartilAnim</item>
    </style>

    <!-- انتقال ناعم بين شاشة ترتيل وشاشات المصحف (فتح/قفل) -->
    <style name="TartilAnim" parent="@android:style/Animation.Activity">
        <item name="android:activityOpenEnterAnimation">@anim/tartil_in</item>
        <item name="android:activityOpenExitAnimation">@anim/tartil_none</item>
        <item name="android:activityCloseEnterAnimation">@anim/tartil_in</item>
        <item name="android:activityCloseExitAnimation">@anim/tartil_none</item>
    </style>

    <!-- ثيم شاشات المصحف: ثيم quran_android زي ما هو + الانتقال الناعم -->
    <style name="TartilMushafTheme" parent="@style/QuranToolBarDayNight">
        <item name="android:windowAnimationStyle">@style/TartilAnim</item>
    </style>

    <!-- شاشة القراءة (PagerActivity): ثيم quran_android الأصلي + الانتقال الناعم -->
    <style name="TartilPagerTheme" parent="@style/QuranToolBar.Overlay">
        <item name="android:windowAnimationStyle">@style/TartilAnim</item>
    </style>
</resources>
""")
    write(os.path.join(_res, "values", "colors.xml"), """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="tartil_icon_bg">#0B0C0B</color>
    <color name="tartil_gold">#D6B36C</color>
    <!-- خلفية أيقونة إشعار التشغيل: كانت كحلي quran_android، بقت أخضر ترتيل -->
    <color name="audio_notification_background_color">#04241D</color>
    <color name="audio_notification_color">#D6B36C</color>
</resources>
""")
    write(os.path.join(_res, "drawable", "ic_notification.xml"), """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#FFFFFF" android:pathData="M32,34 L50,34 L50,74 L32,74 Z" />
    <path android:fillColor="#FFFFFF" android:pathData="M58,34 L76,34 L76,74 L58,74 Z" />
    <path android:fillColor="#FFFFFF" android:pathData="M52,32 L56,32 L56,76 L52,76 Z" />
</vector>
""")
    _icon_png = _b64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAMAAAADACAYAAABS3GwHAAAZ3ElEQVR4nO2deZydVX3/3+c8z7137jYzmUz2fV9IJBg2RZAqQUj8ofVnRG0irwJKEexCSypqU8FSqrbWVvmxi5ZG5AcWN8BSpZTF2hYFCWSBDAlZCMkkmcyduz/L6R/n3kkMmZnnTiZzZ+5z3n9AAve59znL55zv93u+5xyRTCUVBkNIkfV+AYOhnhgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEYAh1BgBGEKNEUAdkUIghKj3a4QaI4A6IADXVbS3xhjXGsX1FEYG9cEIoA5IKSiVXE5f1MryRWMoFV2kNBKoB0YAdUApEFJw4dkTed/ZExFSoFS93yqcGAEMM5YU5IouZ5zSxmnzWzltfiunn9JGruhimVlg2DECGEaEAM9XxCKSa1fPxbIEliX4zOq5xCISz1cYn3h4MQIYRqQQ5PIun149l+WLxlAoeRRKHssXjeHa1XPJ5R2kUcCwYgQwTNiWINNT5iMrpnHZyhn05BwsKbCkoCfnsnblDD6yYjqZnjK2ZUQwXBgBDAOWJejOlLn4XZP4808soFjy4JjAZ6Hk8dnLFrLy3Ml0ZxwsI4JhwQjgJCLQTm8mU+b9503mS1ctwfcVvuK3bH0hdGTI83xuuuoU3v/uyWQyZSwpjE9wkhHJVNIE4E4CUoBCkM05fPR901m3dgGup/B9v8/VX6UUUgoiluRvN2xlw2M7SSVtBOCbVjopGAGcBCwpKLs+jutzzYfn8skPzqJQ9N4y8ldj/8f+Nykg3mRx9w+3c+tDHdiWIGrrKJFhaDECGGIsS5AruKTiNl+4fDGrzplId85BcMScUUo7xQczZQDGNkdx/SPpEEqBQtGSjPLT/9zLTfdsoifvkYxbeJ5prqHE+ABDhBAVe7/HYe7UFHfcsJxV50zkcNapJL0d+axSiqaoZMuODFt39NAUlaijloKF0CHTwz1l3nf2RO743OnMm5Yi0+MYv2CIMQIYAqQUKB8yWYeV75rEXZ9bzqJZzRyudNhjUUAkInnq+QP8x/OdRGx53FQIyxJ0Zx0Wzkhz5w1vZ9W5k8jkHHwfkzs0RNj1foHRjiUFhZJHxJZc/4kFrL1oOmVXkSu4xw1lKgVRW7Kns8CzvzkAAt44UCCdiOis0GMesSxBvuCSaLK55dNLWTqnhX/8/9soljziMcv4BSeImQEGSa/Jk3WYPiHBretO4/ffP5N8ycP1VJ95PZ6vSMZtHvzZbvYdKrHvYIkHfrabZNzuszNLKXA9Ra7o8omVM7ht3WlMn5ggkzUm0YlinOBBIKXA8xT5gsvF50xi3doFtLdG6ckdf9SvUu38m7ZnuOqvf9Xr+EopuPNzy1k8q5l8of/UaM9TpBM2B7vLfPm+rTz2i70kmmwsS+Cb2aBmjABqxJKCfNEjGhV8ZvU8fu+i6TiuT8nx+83m9JXCtiSO63PVLb9i0/YMiSZtgeaLLotnNXPnDcuJ2BLHVch+5uZqQl3Eltz/+E7+8YFtFMuenkVMlKgmjAkUkKNNntlTktz+2eVctmoG+aKL4/Zt8kAl/x9BLCK55d4tbHy1m2STrVeFfUWyyWbjtm5u/vYWohHZuzLcF5YUOK4iX3RZe/EMbv/scuZNS5PpcZDGJKoJMwMEoNfkKbp84Lwp/Oma+bSmImTz/Zs8cCSm35yM8HcbXuFbP9xOcyryFnu/Kq7fv2Qmf7ZmAZlj1g76wvMUqYRNd87haxte4eEn9xiTqAaMAAbAsrTJE4tI/uij8/jYhdMolX3Kbv8mDxy9oBXh1oc6uPXBbaQTdp9pDVIIevIO13x4LtesnvOWBbS+8HxF1JbEopLvPb6Lf3jgVYoln4RZOBsQI4A+qDqnmazDnGkp1l+5mDMWjQncKbUJo0gnInzzwW3c9i8dpOIRUIq+KlwAoiKCP/jQHK79yFyyeQcC/p5SipZ0hF9v7uLGezbz6us9NKci+EqZLZd9YARwHKQQKKXI5l3e946JfPayhYGiPFX8Sj5PIm7x9ftf5Z4fbiediKD66fxVjhbB5ZfM4rqPzSdXdLUfEcC2r5pEXZkyt3xnCz/9xZskEzZSCHyjgrdgBHAMlhSUHB/fV1z94TlcccksHNenPECUp4rvKyxLEItYfOW+rWx47HXSqQjKH7jzVxHoTfM9WYePXzyddWsW4Hg+rqsCrQBXTaJIRHLvj3fw/x7qQAh6t10ajmAEcBSWJcjmXdpaoqy/YjEXnDGeTM5FoUf0gdDhSb06e9Pdm/jJU2+QTtfW+av0iqDHYdW5k/jLKxdjWZKS4wUTotLf0ZKM8PPn9nHj3Zs41F0mmTCh0qMxAqhgWdreXzizmZuvXsLCGWm6s8F3Znm+IhGzyeQcPnfbRp55/sBxoz01v1fFD3nnqe3ccs0SWpJR8qXgJ0h4nqIlFeGVnT18/vaX2PRaRr+XEQFgBPBb5sbvnDGeGz91Ci3JCNmCG3hvruspmhM2u/cXuP4bL/JSRzctKZ3bMxTYlaS4JXNa+Mq1b2PaxDiZXPD38zxFMm7RnXP54p0v88T/7K/ZLGtUQi0A7VQKsnmHS1dM48/XLkDBgKu6R+N5OvKycVs3677xIrv2FUgnh97MsCy9eX7q+DhfvnYpp85vpbunthkqGpFIIfjqfVu5//GdpBIRINwRotAKoLrami96XLN6Dn/wodnkih6+F8zRBN2pWlMRnvx1J1+4/SUyOZfESczQrGaephI2N1+9hPPfPo7D2eOnXB8P39dlS8Zt7viXDr75YAeJJmvAledGJpQCkAI8H8qOz/VrF7B25Qy6s04lBDnw8wpQvqIlFeWHT+3hxrs3odTwRFmqUSop4AtXLOZ33z1Zv7sIlgJx9OLcP/90J1+9bysRW2LJcO47Dp0ApBC9m9PXX7mYD50/ha7j7Nrqi+oCV3MywnceeZ2/27CVaERiWXLYUg90aoZOwPvTj8/nslUz6cm7QEABK52cNyYd5eEn93DjXS8jpcS2wrdWECoBiMrI73mKmz51Ch949yS6ajiDp7oYlWiyuPWhDm7/fgepuI0Qwz96CgEoyBZcPvXB2Xzm0rnki17gBTPQ9dDaHOXHT7/B+jteRkqBHbKZIDQCqNq5juvzpauW8H/Om8zhTLnmzh+PWXz5n7ay4dEdpFKR3v9X67sIIY5sgkenMQz2e3p6yvzeyhmsW7uQYnkwIojwo6e0CGxb6iNdQtErQrIlstoXiiWPL1yxiEvOm8yhTPAjCKvn9UQjkpvv3cwD/7qTdDpac6etbnbX+we0ww0gLdGb319L3o7SyqE5HWXDo69Tdnw+f/kiypWV7CC3z1iW4HDG4QPnTaFQ8vmrezYRj1lUJpiGJxwCkIKenMOffHw+l14wja4azt/0lXY8I7bkxrs28fC/76E5Ha3Z2ZVSd/xiyaV9TIxl01KMH9MEwP6uIq/uynKgq0RTzNJCCPj9Ch2Nak5HefBnu3E8xforFuPi4/nBVrAtS9DVU+bSFdPoyTl87buvkE7qdYJGp+EFUF1J/fhF07nykll6dTdg2FApsCRELMn6O17mx//xBs3Nta+iSinIF13amqN8+sNzWHHmBMaPidEUswA9M+3vKvFv/72Pf370dQ5myiQqG2aCokUQ4QdP7MF1FTdddQrg4/vBzCFLCrp7ylx+ySz2HSqy4dGdNKdPfCV7pNPQPoAlBZmcw/nLx/G1P16G6/pvOZ2tL6p2dCxaGfmf2DOoDiGlPihryewW/urqJcybniRf8HBc1RtxkUIQsQWJuMW2nTk+f/tLvNTRTaqfjfJ9YVc68gffM5UvfnIxpbIf2Ceofi5iS677+gs8+atOmpONLYKG3RIpK4tGMyclWX/FYoDAF1Coyj8TTTZfuW8rDz+xe3CdX+jRffaUJF+/bhkzJyU4dNjBcVXvFsvqqQ6Oqzh02GHGpAT/8CfLmDM1RaHkBTJhjsatmEM/eGI3X/6nrZV9x8FSHoTQi2UKxforFzNrclK/QwOfQdSQAhDohozYgvVXLmbcmBjFcvCG9H1FOhnhtu938N3Hdg7K5gd6s0jXrVnAhLYYPTkH2z7+eoMQYNvaVxnfFuP6NQv0voSaf/WIT3D/Yzu57fsdpBORwOaUlIJS2Wdca4y/uHIxEVtvrWxUCTSkAKTUN7F88gOzecfSsWRywbMnXV/Rmo7w0BO7ue37HaSSwTvPW96h4PKOt7Vz1tKxZHIOtj1wddu2pDvncPaSNt556lhyAxyT0he+r0intIgf/PluWmtIztOmo8s7lozlkx+cTS7fuLdYNpwALCnIFlzOWtrG2pUzdMerIWGsOWHz7AsH+ZvvbCEeswhqPhyLAFBw3mnt2LL2kdyyBOctawd17FUawVDoN9frFlt45jcHarLnbUv7T2tXzuCspWPJFhrzEr+GEoBAj+DJJpvrPja/pnCirxTxqMXu/QX+8q6X8Ty9s2uwC0Ker4hFLWZPSR33yMN+yyH0RdqzpqSIRQefXKeUFpLnK7545yZ27csRj1qB0x18XxGxJNd9bB7JJvu3TrBuFBpKAFIK8nmX1RdMZenclsDmg7bVBa6vuPHuTew9UKApap1wbo+UglTc/q2Tn4OilCIVt0/Y9PB9RVPUYu/BAjfdvRnXV5U9zwM/WzXjls5r4SMXTCXfgKZQwwhACCiVPWZOTrL24hnkijU6vQmbu37wGr/8zcEhDf1VR35Rw9hZ/exQHXDl+Tp575cvHuSuh1+rHM0S3CnOFTzWXDyDGZOTlMpeQx281TACkEJHLy69cBoTx8ZwHD/YKQqVzv/0Cwf49k92kEoO3U6ukYTrKVLJCN95ZAdP/+YA6USwNQYdovWZ2BbjoxdOpVT2G+oq14YQgBRQLHvMnpZi1Tsn6hPbgpg+Sjt7PTmXv7//Vb1q2hA1cnyE1Nmwf//dV8jkXCIBfZxqYGHVOZOYPS1FsYFmgYZobiEE5bLPh86fQntrDMcLFjrxlT6t+d5HdrBle4ZE/MTt/pGM7ysScYst23v49iM7SMSDm0KOp2hvifG7755MuYFmgVEvACH0Ht6J7U2sOGtCZfU0yLEhikTMYvP2Hh54fBeJkJys7HmKRNzmgcd3sXl7hkQsWFRICkGx7PHeMyYwri1G2Q1mYo50Rr0ApBCUSh7vOrWdKePilALa/ijt4H3rR9trWitoBKox/nt+tCNwoEAIKJZ9pk9I8K5l4ygWgw00I51RLwBf6dXT95w+vnIMeZBntOnz3JYufv7cPlIBHcJGwfP18YlP/M9+ntvcpY9qDzALVPcIrDhjPHZENsTOsVEtACGg7HhMn5hgydwWiqWgcWoBCr73+K7KjDH6R7JaEUJQcj2+92+7Ko7wwHUgpaBYclkyt4XpExKUndHvDI9qAUghKDs+y+a30paOaud3AHwFiZjFxte6eeaFzt6LKsJG9WKOZ17o5KXXuiu+wMDPOZ6iLR3l1HktlJ3R7wyPagEo9Cxw6ryWwOFLpRS2JXj02TfJF4Kds9moWFKQL3g8+uyb2JYIvGItJZw6v7Uhtk2OagH4vs7ZXzgzjRNgNFIKohHJ3oNFnvz1fmIBIyCNiq8UsZjFk7/uZO/BAtHI8e8rPhptdvosnJEmHh/9s+eoFUB1hXJCW4wJY5oCmj864e25zYfY2xmswRuZ3gGhs8Bzm7sCJcoJBI6nmNDWxIQxMZxRHg4dxQLQDTG+rYmWtN6nO1BDCLQP8NTzBwJHjBodgTYLn3r+QO+R6v1+Xhw5D3VCW1Ml03X01uToFQD6eMJJY5uI2HJA+1Upvde1s6vIxm3dRGtIC25kfKWIRi02buum83CpUpf9P6OUImpJJo6NjfrdYqNWAAAoaG+NBXLGlFLEopJtu7K8ebBIxB58rn8joQcGwb5DRbbt6iEWDTCYoGeC9jGxUe8Fj24BAC2pSCBbRqGjHi92dAdymMOErORSbdyWwQq6e03o22dGO6NbAEqf0xlw6QvPV3Tszhnj/3gI6Nid1SdnBPu4PnHCzAD1pHJD+wAtVh39s3mXnfvy2JUjCA0aXylsW/L6m/neVPIgtaPzp0Z3PY5yARAsAlHZG9uTd+k8VApV4ltQbEvQ2VWip1C5Cnagfi0C1v0IZ9QLIAiqMlN0Zcr6fCARoIHDhDqS7tyVcSozQDgqKBQCqM4AXRmnIgDT/4+meoBXsezTVT0yPiQVFAoB6LCdIF9yR/3CzclCCH3rTL7oIQZ5It1oJBQCgEoOi6vPzTdRoOMgdJSsUXZ6BSVUAnBcBaN85fJkIQB8Nepze2olNAKA8Fz7cyKErY5CJQCD4ViMAAyhxgjAEGqMAAyhxgjAEGoa/pbIWqgeqaJ8nQgg0FesAqNu72sjleVkYgQAlbu4FNm8W9k4Y2FJfV9AqeAihCAZtxCIEZ9F2khlGQ5CLwB92JOHlHD+28dx7rJ2Zk9NkU7Y9ORdXtud5ekXDvCLF/We2abYyD1At5HKMlyEWgDVG1BmT0ly/ZqFnL20DdsSuK5CKZ0zdMbiMfzf907lv146xFfv20rH7uyIPEqxkcoynITWCZZC396+ZHYLd96wnHNOHUu+4NKddciXXIpln3yp8veCyzlvG8udNyxnydwWckV3RG2pbKSyDDehFIAQ4Hg+Y5uj3Hz1EtpbY3RnHWTl4mop9F2+UlT+LgWHsw5jW6P89dVLGNsycs7DaaSy1INQCqBqK6+5eAZzp6XI5Ac+Ht22BJm8w5xpKdZcPF3b2iOg10gxRGUJ6RGR4ROAEDiuvgl9xZkTyBddbBmsGmwpyRdcVpw5Mi6JqKZ4D0VZHNcfulv5RhEhFACUyj7zpqcZPzaG4wa/w7eaUj2+Lca8aWnKdT5avXo11FCUpVT2Q7lPInwCQN+Y2N4a1XcB1xgL95WiKWLR3hrF9+q7t0CgF7WGoiyNeDNmEMIngEqPtS0xaBteSqHt7JHQZ9QQlQXMDGAwhA0jAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBojAEOoMQIwhBq73i9QRUqBIPjl61IK/UwNt5sLUf2d2p7r77ukFH2+sxqCm+T7K+Ng6uB4VMuiKn+u9bn+6uAtz6Db2PeHoHKGgLoLoFrh2byLUgopg7WAJQW+5+K4KlCjCQGOq/DLLiAolf1BdxwhoFT28T2XXEHg9dGYSp2YCJSCXMHt8z2rdTAUZfHKLqBqr0/PJVeQfdbBsfi+QghBMm4BQzNInAgimUrW7RWEANdVeL7i3GXtnHvaOCaNjSECtIAAXE8xa0qScWNiuP00nFJg24LOrhLb38gBMK41xuwpycANfvR3RWzBa3tydHaVsK3+R79FM5uJxyz8GltaCkGh5LF5R6bPz1TrYNyYISjL4RIAsybXWJ97cgPWwZHnFHsPlnjq+U6eeeEAliX0s3UUQd0EUO38iSaLz1++iAvPmoiUtU2NQghKZS9Qw1cbOxbVI4/r+hQHOXIqBU1RiW1L1ACtVyx5DHa2lwKaYla/nxFCDFlZgEHV50B1cDRSCnxf8a+/3MfN926mUPSw7fqJoK4zgOspvvqHb+OisydyoFuPQLW2oRDBbWBtkqianxvou/ojqEnXF0EGhKEsy2DrM/BvVf7d3hLjsf/cy7pvbMS2TtCJOQHq4gNIKejJOVxy3mQuOHM8nYeL2NbJD0gJQSDzari/qz9OVEBBGGxZTqQOOg8XWXHmBFactZ+fPP0G6WSkLo5xfcKgSmFZkvecPh7PU8PSkQwjCyF08OC9p4/HskTdvOG6CMBXEItIJo+L43kKaQQQOoQQeJ5iyrg4sYg1aD/pRKnbQphSCs9TIEAFjiIbGgfd9q7n1+xHDCV1EYCUgmLZZ9vuLBFb1j0WbBh+dBRJsm13lmLZGxZf53jUyQfQDtQjz+zFcXykoOY4uWH04iuFFOA4Po88u1ebwHVq/rpEgXylSMZt/uvlQ3zrxzu4dvUcunMujuvXrSJ6EZXoBgKF0rPTSXgnITgS8z3BFeO+f2R4ylLrO0VsSXPC5psPdvDfL3eRSth1S42o30IYui1Kjs+ai6Zz2aqZtLdGsS15wrktJ4Lv63QApXR0KmKLIZ+eldK2bzV9wJLipJR7OMpSC9VyHzhc5tuP7GDDT3cSi8iacsCGmrouhIEWQrbgMnVCgtMXjWHS2Ka6CcBX0N4SZd60NKmETTbv8uquHg50lxmqfqMA25LMmZJk8rg4AG90FujYk8P1/JoXAvtiOMpSK0rB3oNFntvUxe79eVJxu/4TUr0FAHoELDk+pbIHXp1fx9LL+5bUceqT8k4C7KhFxNY90XEVbtkb+mFwOMoyyHeKRuSIyAgdEQKASmqtNljrilKgfB2YFYAYgnTj4+H7qtfur6YVDzXDVZbaXkr7gCMl5lH3dOgqSoE3UmqlgkJ3oJP+Owq9JnIyf4PhKctow+wIM4QaIwBDqDECMIQaIwBDqDECMIQaIwBDqDECMIQaIwBDqDECMIQaIwBDqPlfm/33o8AAuvoAAAAASUVORK5CYII=")
    _icon_path = os.path.join(_res, "drawable-xxhdpi", "icon.png")
    os.makedirs(os.path.dirname(_icon_path), exist_ok=True)
    with open(_icon_path, "wb") as _f:
        _f.write(_icon_png)
    print("tartil notification icon + themes written")

    # ---------- الشاشة الأولى (اختيار المصحف / التطبيق القديم) ----------
    import json as _json
    _repo = os.path.dirname(os.path.dirname(SHELL)) if SHELL else ""
    _stat_total = "171,209"
    _stat_reciters = "1,377"
    _stat_riwayat = "29"
    try:
        _data = os.path.join(_repo, "data")
        _idx = os.path.join(_data, "index.json")
        if os.path.exists(_idx):
            _reciters = _json.load(open(_idx, encoding="utf-8"))
            _stat_reciters = format(len(_reciters), ",")
        _total = 0
        _riwayat = set()
        for _i in range(1, 9):
            _f = os.path.join(_data, "records-%d.json" % _i)
            if not os.path.exists(_f):
                continue
            _recs = _json.load(open(_f, encoding="utf-8"))
            for _name, _rows in _recs.items():
                _total += len(_rows)
                for _row in _rows:
                    try:
                        _riwayat.add(_row[1])
                    except Exception:
                        pass
        if _total:
            _stat_total = format(_total, ",")
        if _riwayat:
            _stat_riwayat = str(len(_riwayat))
        print("stats:", _stat_total, _stat_reciters, _stat_riwayat)
    except Exception as _e:
        print("WARN stats:", _e)

    _home_src = """package com.tartilquran.app;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

/** الشاشة الأولى: المصحف أو مكتبة التلاوات + أرقام المكتبة. */
public class HomeActivity extends Activity {

    private static final String STAT_TOTAL = "__STAT_TOTAL__";
    private static final String STAT_RECITERS = "__STAT_RECITERS__";
    private static final String STAT_RIWAYAT = "__STAT_RIWAYAT__";

    private static final int BG = Color.parseColor("#0C0C0C");
    private static final int CARD = Color.parseColor("#13221D");
    private static final int GOLD = Color.parseColor("#D6B36C");
    private static final int TEXT = Color.parseColor("#F3EFE3");
    private static final int MUTED = Color.parseColor("#8B9C93");
    private LinearLayout homeRoot;
    private boolean updateBusy = false;
    private boolean updateShown = false;
    private int updateTries = 0;

    private static final int STROKE = Color.parseColor("#2A4335");

    private int dp(float v) {
        return Math.round(getResources().getDisplayMetrics().density * v);
    }

    private GradientDrawable round(int color, int radiusDp, int strokeColor) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(radiusDp));
        if (strokeColor != 0) {
            g.setStroke(dp(1), strokeColor);
        }
        return g;
    }

    private View spacer(float weight) {
        View v = new View(this);
        v.setLayoutParams(new LinearLayout.LayoutParams(1, 0, weight));
        return v;
    }

    private View iconCircle(int resId) {
        LinearLayout circle = new LinearLayout(this);
        circle.setGravity(Gravity.CENTER);
        circle.setBackground(round(Color.parseColor("#1F4033"), 20, Color.parseColor("#3F6350")));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(72), dp(72));
        lp.setMarginEnd(dp(18));
        circle.setLayoutParams(lp);

        ImageView icon = new ImageView(this);
        icon.setImageResource(resId);
        circle.addView(icon, new LinearLayout.LayoutParams(dp(40), dp(40)));
        return circle;
    }

    private View card(String title, String subtitle, int iconRes, final Runnable action) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.HORIZONTAL);
        box.setGravity(Gravity.CENTER_VERTICAL);
        GradientDrawable bg = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                new int[]{Color.parseColor("#18342C"), Color.parseColor("#101E19")});
        bg.setCornerRadius(dp(30));
        bg.setStroke(dp(1), Color.parseColor("#375441"));
        box.setBackground(bg);
        box.setElevation(dp(4));
        box.setPadding(dp(24), dp(24), dp(24), dp(24));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.bottomMargin = dp(16);
        box.setLayoutParams(lp);

        box.addView(iconCircle(iconRes));

        LinearLayout texts = new LinearLayout(this);
        texts.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        texts.setLayoutParams(tlp);

        TextView t = new TextView(this);
        t.setText(title);
        t.setTextColor(TEXT);
        t.setTextSize(23f);
        t.setTypeface(t.getTypeface(), Typeface.BOLD);
        texts.addView(t);

        TextView s = new TextView(this);
        s.setText(subtitle);
        s.setTextColor(MUTED);
        s.setTextSize(13.5f);
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        slp.topMargin = dp(3);
        s.setLayoutParams(slp);
        texts.addView(s);

        box.addView(texts);

        TextView chev = new TextView(this);
        chev.setText("\u2039");
        chev.setTextColor(GOLD);
        chev.setTextSize(30f);
        box.addView(chev);

        box.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                try {
                    action.run();
                } catch (Throwable ignored) {
                }
            }
        });
        return box;
    }

    private View statCell(String value, String label) {
        LinearLayout cell = new LinearLayout(this);
        cell.setOrientation(LinearLayout.VERTICAL);
        cell.setGravity(Gravity.CENTER);
        cell.setLayoutParams(new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        TextView v = new TextView(this);
        v.setText(value);
        v.setTextColor(GOLD);
        v.setTextSize(14.5f);
        v.setTypeface(v.getTypeface(), Typeface.BOLD);
        v.setGravity(Gravity.CENTER);
        cell.addView(v);

        TextView l = new TextView(this);
        l.setText(label);
        l.setTextColor(MUTED);
        l.setTextSize(9.5f);
        l.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams llp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        llp.topMargin = dp(3);
        l.setLayoutParams(llp);
        cell.addView(l);
        return cell;
    }

    private View statsRow() {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setBackground(round(Color.parseColor("#101E19"), 20, STROKE));
        row.setPadding(dp(6), dp(14), dp(6), dp(14));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(14);
        row.setLayoutParams(lp);

        row.addView(statCell(STAT_TOTAL, "تلاوة"));
        row.addView(statCell(STAT_RECITERS, "قارئ"));
        row.addView(statCell("114", "سورة"));
        row.addView(statCell("30", "جزء"));
        row.addView(statCell(STAT_RIWAYAT, "رواية"));
        return row;
    }

    private void openMushafAt(int page) {
        try {
            startActivity(new Intent(this, com.quran.labs.androidquran.ui.QuranActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NO_ANIMATION));
        } catch (Throwable ignored) {
        }
        try {
            Intent i = new Intent(this, com.quran.labs.androidquran.ui.PagerActivity.class);
            i.putExtra("page", page);
            startActivity(i);
        } catch (Throwable ignored) {
        }
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);
        root.setPadding(dp(22), dp(34), dp(22), dp(30));

        // الشعار الرسمي زي ما هو (نفس الصورة الأصلية، من غير أي إعادة رسم)
        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.tartil_logo);
        logo.setAdjustViewBounds(true);
        logo.setScaleType(ImageView.ScaleType.FIT_CENTER);
        LinearLayout.LayoutParams llp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        llp.bottomMargin = dp(10);
        logo.setLayoutParams(llp);
        root.addView(logo);

        root.addView(statsRow());

        LinearLayout cards = new LinearLayout(this);
        cards.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        clp.topMargin = dp(18);
        cards.setLayoutParams(clp);

        View c1 = card("المصحف", "قراءة المصحف مع الفهرس والتلاوات",
                R.drawable.tartil_ic_book, new Runnable() {
                    @Override
                    public void run() {
                        startActivity(new Intent(HomeActivity.this,
                                com.quran.labs.androidquran.ui.QuranActivity.class));
                    }
                });
        c1.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        cards.addView(c1);

        View c2 = card("مكتبة التلاوات", "القراء والسور والروايات الصوتية",
                R.drawable.tartil_ic_audio, new Runnable() {
                    @Override
                    public void run() {
                        startActivity(new Intent(HomeActivity.this, MainActivity.class));
                    }
                });
        LinearLayout.LayoutParams c2lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        c2lp.topMargin = dp(16);
        c2.setLayoutParams(c2lp);
        cards.addView(c2);

        root.addView(cards);

        setContentView(root);
        homeRoot = root;

        checkForUpdate(root);

        // تابلت؟ نشغّل وضع الصفحتين (يظهر فعليًا في الوضع الأفقي زي المصحف الورقي)
        try {
            int sw = getResources().getConfiguration().smallestScreenWidthDp;
            if (sw >= 600) {
                android.preference.PreferenceManager.getDefaultSharedPreferences(this)
                        .edit().putBoolean("useDualPageMode", true).apply();
            }
        } catch (Throwable ignored) {
        }

        // جاي من إشعار التلاوة؟ نفتح الفهرس ثم صفحة الشيخ
        try {
            int pg = getIntent().getIntExtra("mushafPage", -1);
            if (pg > 0) {
                getIntent().removeExtra("mushafPage");
                openMushafAt(pg);
            }
        } catch (Throwable ignored) {
        }
    }

    /** فحص التحديث: يقرا version.json من الموقع ويقارن بالنسخة المثبتة. */
    private void checkForUpdate(final LinearLayout root) {
        if (updateBusy || updateShown) {
            return;
        }
        updateBusy = true;
        new Thread(new Runnable() {
            @Override
            public void run() {
                String json = null;
                try {
                    java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(
                            "https://tartil-quran.github.io/app/version.json").openConnection();
                    c.setConnectTimeout(8000);
                    c.setReadTimeout(8000);
                    c.setUseCaches(false);
                    c.setRequestProperty("Cache-Control", "no-cache");
                    java.io.InputStream in = c.getInputStream();
                    java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
                    byte[] buf = new byte[4096];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        bo.write(buf, 0, n);
                    }
                    in.close();
                    json = bo.toString("UTF-8");
                } catch (Throwable ignored) {
                }
                if (json == null) {
                    retryUpdateCheck();
                    return;
                }
                final int code = intField(json, "versionCode");
                final String name = strField(json, "versionName");
                final String apk = strField(json, "apk");
                if (code <= 0) {
                    retryUpdateCheck();
                    return;
                }
                int installed = 0;
                try {
                    installed = getPackageManager().getPackageInfo(getPackageName(), 0).versionCode;
                } catch (Throwable ignored) {
                }
                if (code <= installed) {
                    updateBusy = false;
                    updateShown = true;
                    return;
                }
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        updateBusy = false;
                        updateShown = true;
                        showUpdateDialog(name, apk);
                    }
                });
            }
        }).start();
    }

    /** فشل الشبكة: نعيد المحاولة ٣ مرات بفاصل، وكمان مع كل رجوع للتطبيق. */
    private void retryUpdateCheck() {
        updateBusy = false;
        updateTries++;
        if (updateTries > 3) {
            return;
        }
        try {
            new android.os.Handler(getMainLooper()).postDelayed(new Runnable() {
                @Override
                public void run() {
                    if (!updateShown && !isFinishing()) {
                        checkForUpdate(homeRoot);
                    }
                }
            }, 4000L * updateTries);
        } catch (Throwable ignored) {
        }
    }

    private static int intField(String json, String key) {
        try {
            int i = json.indexOf(key);
            if (i < 0) {
                return 0;
            }
            int c = json.indexOf(':', i + key.length());
            if (c < 0) {
                return 0;
            }
            int s = c + 1;
            while (s < json.length() && !Character.isDigit(json.charAt(s))) {
                s++;
            }
            int e = s;
            while (e < json.length() && Character.isDigit(json.charAt(e))) {
                e++;
            }
            return e > s ? Integer.parseInt(json.substring(s, e)) : 0;
        } catch (Throwable t) {
            return 0;
        }
    }

    private static String strField(String json, String key) {
        try {
            int i = json.indexOf(key);
            if (i < 0) {
                return "";
            }
            int c = json.indexOf(':', i + key.length());
            if (c < 0) {
                return "";
            }
            int q1 = json.indexOf('"', c + 1);
            if (q1 < 0) {
                return "";
            }
            int q2 = json.indexOf('"', q1 + 1);
            if (q2 < 0) {
                return "";
            }
            return json.substring(q1 + 1, q2);
        } catch (Throwable t) {
            return "";
        }
    }

    private void showUpdateDialog(String name, String apk) {
        String url = (apk == null || apk.length() == 0)
                ? "https://tartil-quran.github.io/tartil.apk" : apk;
        if (url.startsWith("/")) {
            url = "https://tartil-quran.github.io" + url;
        }
        final android.app.Dialog d = new android.app.Dialog(this);
        d.requestWindowFeature(android.view.Window.FEATURE_NO_TITLE);

        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setGravity(Gravity.CENTER_HORIZONTAL);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.parseColor("#13221D"));
        bg.setCornerRadius(dp(28));
        bg.setStroke(dp(1), GOLD);
        card.setBackground(bg);
        card.setPadding(dp(26), dp(26), dp(26), dp(16));

        TextView title = new TextView(this);
        title.setText("فيه نسخة جديدة " + name);
        title.setTextColor(TEXT);
        title.setTextSize(19f);
        title.setTypeface(title.getTypeface(), Typeface.BOLD);
        title.setGravity(Gravity.CENTER);
        card.addView(title);

        TextView body = new TextView(this);
        body.setText("نزّل التحديث عشان يوصلك آخر تعديلات ترتيل.");
        body.setTextColor(MUTED);
        body.setTextSize(13.5f);
        body.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        blp.topMargin = dp(10);
        card.addView(body, blp);

        final LinearLayout whats = new LinearLayout(this);
        whats.setOrientation(LinearLayout.VERTICAL);
        whats.setVisibility(View.GONE);
        LinearLayout.LayoutParams wlp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        wlp.topMargin = dp(10);
        card.addView(whats, wlp);
        String[] news = new String[]{
                "المصحف جوه التطبيق: مصحف المدينة، تقرأ وتتنقل من غير ما تسيب ترتيل",
                "38 قارئ للتلاوات الصوتية",
                "شاشة أولى جديدة باللوجو الرسمي، والأرقام تحت اللوجو",
                "الرجوع مضمون: قراءة ← فهرس ← الشاشة الأولى ← خروج",
                "وضع صفحتين تلقائي على التابلت",
                "إشعار التحديث جوه التطبيق"
        };
        for (int i = 0; i < news.length; i++) {
            TextView line = new TextView(this);
            line.setText("• " + news[i]);
            line.setTextColor(TEXT);
            line.setTextSize(12.5f);
            line.setPadding(0, dp(5), 0, dp(5));
            whats.addView(line);
        }

        TextView toggle = new TextView(this);
        toggle.setText("إيه الجديد؟");
        toggle.setTextColor(GOLD);
        toggle.setTextSize(13.5f);
        toggle.setTypeface(toggle.getTypeface(), Typeface.BOLD);
        toggle.setGravity(Gravity.CENTER);
        toggle.setPadding(0, dp(12), 0, dp(12));
        LinearLayout.LayoutParams tglp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        tglp.topMargin = dp(6);
        card.addView(toggle, tglp);
        toggle.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                whats.setVisibility(whats.getVisibility() == View.GONE ? View.VISIBLE : View.GONE);
            }
        });

        TextView go = new TextView(this);
        go.setText("تحديث");
        go.setTextColor(Color.parseColor("#0B0C0B"));
        go.setTextSize(16f);
        go.setTypeface(go.getTypeface(), Typeface.BOLD);
        go.setGravity(Gravity.CENTER);
        GradientDrawable gbg = new GradientDrawable();
        gbg.setColor(GOLD);
        gbg.setCornerRadius(dp(18));
        go.setBackground(gbg);
        go.setPadding(0, dp(14), 0, dp(14));
        LinearLayout.LayoutParams glp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        glp.topMargin = dp(22);
        card.addView(go, glp);
        final String fUrl = url;
        go.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(fUrl)));
                } catch (Throwable ignored) {
                }
                d.dismiss();
            }
        });

        TextView later = new TextView(this);
        later.setText("بعدين");
        later.setTextColor(MUTED);
        later.setTextSize(15f);
        later.setGravity(Gravity.CENTER);
        later.setPadding(0, dp(16), 0, dp(6));
        card.addView(later, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        later.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                d.dismiss();
            }
        });

        d.setContentView(card);
        android.view.Window w = d.getWindow();
        if (w != null) {
            w.setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(Color.TRANSPARENT));
            android.view.WindowManager.LayoutParams lp = w.getAttributes();
            lp.width = (int) (getResources().getDisplayMetrics().widthPixels * 0.86f);
            lp.height = ViewGroup.LayoutParams.WRAP_CONTENT;
            w.setAttributes(lp);
        }
        d.setCanceledOnTouchOutside(true);
        d.show();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (!updateShown) {
            checkForUpdate(homeRoot);
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        try {
            int pg = intent.getIntExtra("mushafPage", -1);
            if (pg > 0) {
                intent.removeExtra("mushafPage");
                openMushafAt(pg);
            }
        } catch (Throwable ignored) {
        }
    }
}
"""
    _home_src = _home_src.replace("__STAT_TOTAL__", _stat_total)
    _home_src = _home_src.replace("__STAT_RECITERS__", _stat_reciters)
    _home_src = _home_src.replace("__STAT_RIWAYAT__", _stat_riwayat)
    # شعار ترتيل: صور أصلية بالبكسل (مش رسم) — مستودعنا: android/brand/
    _repo = os.path.abspath(os.path.join(SHELL, "..", ".."))
    _brand = os.path.join(_repo, "android", "brand")
    _logo_png = os.path.join(_brand, "logo_wordmark.png")
    _icon_png = os.path.join(_brand, "icon_512.png")
    _fg_png = os.path.join(_brand, "icon_fg_512.png")
    for _p in (_logo_png, _icon_png, _fg_png):
        if not os.path.exists(_p):
            raise SystemExit("MISSING brand asset: " + _p)
    _dst_res = os.path.join(dst, "src", "main", "res")

    def _copy_asset(src, folder, name):
        d = os.path.join(_dst_res, folder)
        os.makedirs(d, exist_ok=True)
        shutil.copyfile(src, os.path.join(d, name))

    _copy_asset(_logo_png, "drawable", "tartil_logo.png")
    _copy_asset(_fg_png, "drawable", "tartil_icon_fg.png")
    for _dens in ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi"):
        _copy_asset(_icon_png, "mipmap-" + _dens, "ic_launcher.png")
    print("brand logo + app icon copied from", _brand)
    write(os.path.join(dst, "src", "main", "res", "mipmap-anydpi-v26", "ic_launcher.xml"),
          """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/tartil_icon_bg" />
    <foreground android:drawable="@drawable/tartil_icon_fg" />
</adaptive-icon>
""")
    write(os.path.join(dst, "src", "main", "res", "values", "booleans.xml"),
          """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <bool name="use_tablet_interface_by_default">false</bool>
</resources>
""")
    write(os.path.join(dst, "src", "main", "res", "values-sw600dp", "booleans.xml"),
          """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <bool name="use_tablet_interface_by_default">true</bool>
</resources>
""")
    write(os.path.join(dst, "src", "main", "res", "drawable", "tartil_ic_book.xml"),
          """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp"
    android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#D6B36C" android:pathData="M11.2,6.5C8.9,5.1 5.6,4.8 2.7,5.6C2.28,5.71 2,6.09 2,6.52L2,18.2C2,18.78 2.55,19.2 3.12,19.06C5.85,18.4 8.72,18.66 11.2,19.9Z" />
    <path android:fillColor="#D6B36C" android:pathData="M12.8,6.5C15.1,5.1 18.4,4.8 21.3,5.6C21.72,5.71 22,6.09 22,6.52L22,18.2C22,18.78 21.45,19.2 20.88,19.06C18.15,18.4 15.28,18.66 12.8,19.9Z" />
</vector>
""")
    write(os.path.join(dst, "src", "main", "res", "drawable", "tartil_ic_audio.xml"),
          """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp"
    android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#D6B36C" android:pathData="M12,3a9,9 0 0 0 -9,9v5a4,4 0 0 0 4,4h1v-8H5v-1a7,7 0 0 1 14,0v1h-3v8h1a4,4 0 0 0 4,-4v-5a9,9 0 0 0 -9,-9Z" />
</vector>
""")
    write(os.path.join(dst, "src", "main", "java", "com", "tartilquran", "app", "HomeActivity.java"), _home_src)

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
    # الشاشة الأولى هي اللي بتفتح، والمصحف/التطبيق القديم شاشتين تحتها
    _main_re = re.compile(r'\s*<activity\s+android:name="\.MainActivity".*?</activity>', re.S)
    _home_activity = (
        '\n        <activity\n'
        '            android:name=".HomeActivity"\n'
        '            android:theme="@style/TartilTheme"\n'
        '            android:exported="true">\n'
        '            <intent-filter>\n'
        '                <action android:name="android.intent.action.MAIN"/>\n'
        '                <category android:name="android.intent.category.LAUNCHER"/>\n'
        '            </intent-filter>\n'
        '        </activity>\n'
        '        <activity\n'
        '            android:name=".MainActivity"\n'
        '            android:theme="@style/TartilTheme"\n'
        '            android:exported="false"\n'
        '            android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize"\n'
        '            android:launchMode="singleTask" />\n'
    )
    if _main_re.search(man):
        man = _main_re.sub(_home_activity, man, count=1)
        print("home activity wired as launcher")

    write(os.path.join(dst, "src", "main", "AndroidManifest.xml"), man)

print("patched:", QURAN)

# ---------- 6) تنزيل صفحات المصحف أوفلاين (حوار جوه تاب المصحف بس) ----------
# الهدف: 604 صفحة تتخزن على الجهاز عشان المصحف يفتح بدون نت، مع حجم تقريبي
# ونسبة تقدم وحذف، وبيكمل من مكانه لو اتقطع.
PATCHES_DIR = os.path.dirname(os.path.abspath(__file__))

# 6a) QuranFileUtils: رابط مجلد الصور للعرض الحالي (لازم getter عام للحوار)
_p = os.path.join(
    QURAN, "app", "src", "main", "java", "com", "quran", "labs", "androidquran",
    "util", "QuranFileUtils.kt")
if os.path.exists(_p):
    _s = read(_p)
    _old = (
        "  fun getZipFileUrl(widthParam: String): String {\n"
        "    var url = imageZipBaseUrl\n"
        "    url += \"images$widthParam.zip\"\n"
        "    return url\n"
        "  }\n"
    )
    _new = _old + (
        "\n"
        "  // ترتيل: رابط مجلد الصور، بيستخدمه حوار تنزيل المصحف أوفلاين\n"
        "  val tartilImagesBaseUrl: String\n"
        "    get() = imageBaseUrl\n"
    )
    if "tartilImagesBaseUrl" not in _s:
        _s = sub1(_s, _old, _new, "tartilImagesBaseUrl")
        write(_p, _s)
        print("tartilImagesBaseUrl added")

# 6b) عنصر في قائمة تاب المصحف يفتح الحوار ويعرض حالة التنزيل
_p = os.path.join(QURAN, "app", "src", "main", "res", "menu", "quran_menu.xml")
if os.path.exists(_p):
    _s = read(_p)
    if "tartil_offline" not in _s:
        _item = (
            "    <item android:id=\"@+id/tartil_offline\"\n"
            "          android:title=\"تنزيل المصحف أوفلاين\"\n"
            "          app:showAsAction=\"never\"/>\n"
            "</menu>"
        )
        _s = sub1(_s, "</menu>", _item, "offline menu item")
        write(_p, _s)
        print("offline menu item added")

# 6c) PagerActivity: فتح الحوار أول مرة + عنوان القائمة + معالجة عنصر القائمة
_p = os.path.join(
    QURAN, "app", "src", "main", "java", "com", "quran", "labs", "androidquran",
    "ui", "PagerActivity.kt")
if os.path.exists(_p):
    _s = read(_p)
    if "TartilMushafOffline.attach" not in _s:
        _old = "    setContentView(R.layout.quran_page_activity_slider)\n"
        _new = _old + (
            "    com.quran.labs.androidquran.tartil.TartilMushafOffline"
            ".attach(this, quranFileUtils, quranScreenInfo)\n"
        )
        _s = sub1(_s, _old, _new, "offline attach")
        print("offline attached")
    if "TartilMushafOffline.syncMenu" not in _s:
        _old = "    inflater.inflate(R.menu.quran_menu, menu)\n"
        _new = _old + (
            "    com.quran.labs.androidquran.tartil.TartilMushafOffline"
            ".syncMenu(menu)\n"
        )
        _s = sub1(_s, _old, _new, "offline menu sync")
        print("offline menu sync added")
    if "R.id.tartil_offline" not in _s:
        _old = "    } else if (itemId == android.R.id.home) {"
        _new = (
            "    } else if (itemId == R.id.tartil_offline) {\n"
            "      com.quran.labs.androidquran.tartil.TartilMushafOffline.showFromMenu(this)\n"
            "      return true\n"
            "    } else if (itemId == android.R.id.home) {"
        )
        _s = sub1(_s, _old, _new, "offline menu handler")
        print("offline menu handler added")
    write(_p, _s)

# 6d) الكلاس نفسه
_src = os.path.join(PATCHES_DIR, "tartil_offline.java")
if os.path.exists(_src):
    _dst = os.path.join(
        QURAN, "app", "src", "main", "java", "com", "quran", "labs", "androidquran",
        "tartil", "TartilMushafOffline.java")
    write(_dst, read(_src))
    print("TartilMushafOffline.java written")
else:
    print("WARNING: tartil_offline.java missing next to apply.py")
