# مشروع أندرويد ترتيل

هذا مجلد مشروع أندرويد حقيقي لتطبيق ترتيل، بدل أن كان المشروع يُولَّد من نصوص داخل ملف الوركفلو.

## ما هذا التطبيق

غلاف WebView يحمّل واجهة التطبيق من `app/src/main/assets/index.html` مع بيانات المكتبة من `app/src/main/assets/data/`، وخدمة تشغيل صوت في الخلفية (`PlaybackService`) مع إشعار ميديا.

- `applicationId`: `com.tartilquran.app`
- `versionCode`: 12، `versionName`: 1.3.5
- `minSdk` 24، `targetSdk` 34، `compileSdk` 34
- التوقيع: مفتاح `tartil.keystore` في جذر المستودع، الاسم المستعار `tartil`

## البناء

```bash
cd android
gradle assembleRelease
```

المخرجات: `app/build/outputs/apk/release/app-release.apk`.

على GitHub Actions يتولى `.github/workflows/android-apk.yml` البناء: ينزّل بيانات المكتبة من الموقع، يبني، ثم ينشر الـAPK في `builds/` باسم منفصل. لا يلمس `tartil.apk` المنشور أبدًا.

## البيانات

`app/src/main/assets/data/` تُنزَّل وقت البناء من `https://tartil-quran.github.io/data/` (وليست محفوظة في المستودع). `app/src/main/assets/index.html` محفوظ في المستودع لأنه واجهة التطبيق نفسها.

## مطابقة الإصدار 1.3.5

بُني هذا المشروع وقُورن بالـAPK المنشور للإصدار 1.3.5:

- نفس `applicationId` و`versionCode` و`versionName` و`minSdk` و`targetSdk`.
- نفس الأذونات ونفس عناصر المانيفست.
- `assets/index.html` مطابق بالبصمة `cb95b4e2076788cb53675ef8ee00576eb8e70e0075ef1ca30f40cfb5ba9ee92f`.
- ملفات بيانات المكتبة مطابقة.
- نفس شهادة التوقيع `774cf90a8fe3e9fd2eed4c36e0894f850f5dd5f3a31ef59d6e0460710b749ab0`.
- نفس أصناف الكود (753 صنفًا) مع فروق شكلية فقط في أصناف الوصول التركيبية.

## مفتاح التوقيع

ملف `tartil.keystore` لم يبقَ في المستودع. البناء يقرأ المفتاح من أسرار الوركفلو: `KEYSTORE_BASE64` (المفتاح نفسه بترميز base64) و`KS_PASS` (كلمة السر). الشهادة الناتجة هي نفسها `774cf90a8fe3e9fd2eed4c36e0894f850f5dd5f3a31ef59d6e0460710b749ab0`، فالتحديثات ما زالت تركّب فوق النسخة المثبتة عند المستخدم.
