# TwinPilot v4 — بناء ملف `TwinPilot.exe` جاهز بدون تثبيت Python على جهازك

للحصول على ملف **`TwinPilot.exe`** يعمل مباشرة بدون تثبيت أي مكونات خارجية:

1. أنشئ مستودعاً (Repo) مجانياً (حتى لو Private) على **GitHub**.
2. ارفع جميع ملفات هذا المجلد إليه (بما فيها مجلد `.github`).
3. ادخل إلى تبويب **Actions** ← اختر **`Build TwinPilot Windows EXE`** ← اضغط **`Run workflow`**.
4. انتظر دقيقتين ثم حمّل ملف **`TwinPilot-Windows-EXE`** من قسم **Artifacts**.
5. فك الضغط وستجد **`TwinPilot.exe`** جاهزاً للعمل مباشرة بنقرة مزدوجة بدون Python أو أي تثبيت إضافي.

> النموذج الافتراضي تم تحديثه إلى **`gemini-3.8-flash`** مع إمكانية التبديل إلى **`gemini-4-hydrogen`** أو **`gemini-3.5-flash-lite`** أو جلب كل النماذج المتاحة بزر `↻ جلب`.
