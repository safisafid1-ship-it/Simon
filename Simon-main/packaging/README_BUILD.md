# بناء SimMon كبرنامج Windows

## الطريقة 1: على جهاز Windows
1. ثبّت Python 3.12 (64-bit) و Inno Setup 6.
2. من PowerShell داخل مجلد المشروع:  `./packaging/build.ps1 -Version 1.0.0`
3. الناتج: `dist\SimMon\SimMon.exe` و `dist\SimMon_Setup.exe`
   (احتياطي: `-Tool pyinstaller` — حماية أضعف).

## الطريقة 2: GitHub Actions
ارفع المشروع إلى مستودع **خاص**، ثم Actions ← build-windows ← Run workflow.
يبني ويختبر (تشغيل، parse، تثبيت وإلغاء تثبيت صامت) ثم يرفع الملفين كـ artifact.

## أين تُحفظ البيانات؟
`%LOCALAPPDATA%\SimMon\` ← `config\` و `data\` و `logs\`
- تُنسخ الإعدادات الافتراضية أول تشغيل فقط، ولا يُستبدل أي ملف عدّله المستخدم.
- التحديث/إعادة التثبيت/إلغاء التثبيت لا تمسّ هذا المجلد (إلا إن اختار المستخدم حذفه عند إلغاء التثبيت).
- للتجربة أو النسخة المحمولة: متغير البيئة `SIMMON_HOME`.

## قبل التوزيع (قرارات عليك)
- `packaging/defaults/config/settings.yaml`: المودم الافتراضي `type: fake`. بدّله إلى `hilink`/`serial` إن أردت أن يعمل للعميل مباشرة.
- `packaging/defaults/config/sims.yaml`: رقم الشريحة استُبدل بـ `0XXXXXXXXX`.
- لا تضع `sync.token` في الإعدادات الافتراضية؛ يُدخله كل عميل (أو `SIMMON_SYNC_TOKEN`).
