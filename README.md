# Custom Shell

برنامج تجريبي يعمل بجانب ويندوز كواجهة تنظيم احترافية، وليس نظام تشغيل كامل. يحتوي على:

- مخزن ملفات مشفر بكلمة مرور.
- تحديد مساحة قصوى للمخزن الآمن.
- تنظيم البرامج في بلوكات / مجموعات قابلة للتعديل.
- تبويب AI Hub يجمع روابط أدوات الذكاء الاصطناعي المحلية مثل LM Studio وOllama وJan AI.

## التشغيل من Python

```bash
pip install -r requirements.txt
python custom_shell.py
```

## إنشاء نسخة EXE محليًا على ويندوز

شغّل الملف:

```bat
build_exe.bat
```

أو استخدم الأمر:

```bash
pyinstaller --onefile --noconsole --name CustomShell custom_shell.py
```

بعد البناء ستجد الملف هنا:

```text
dist/CustomShell.exe
```

## بناء EXE تلقائيًا على GitHub

يوجد Workflow جاهز في:

```text
.github/workflows/build-windows-exe.yml
```

بعد رفع الملفات إلى GitHub سيتم بناء نسخة Windows EXE تلقائيًا. عند انتهاء GitHub Actions، ستجد الملف في:

```text
release/CustomShell.exe
```

كما ستجده كـ Artifact باسم:

```text
CustomShell-Windows-EXE
```

## ملاحظة أمنية مهمة

هذا مشروع مبدئي للتجربة والتطوير. لا تستخدمه لحفظ ملفات شديدة الحساسية قبل مراجعته أمنيًا واختباره جيدًا.
