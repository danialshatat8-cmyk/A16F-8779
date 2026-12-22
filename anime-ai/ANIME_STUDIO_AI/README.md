# ANIME STUDIO AI — المرحلة 1

المتطلبات: Python 3.10+ و FFmpeg/ffprobe.

```bash
python -m unittest discover -s tests -v
python main.py "مدينة تحت البحر" --demo --shots 4
python main.py "مدينة تحت البحر" --estimate --shots 20 --budget 10
```

- `--demo` مجاني ومحلي.
- `--estimate` يعرض تكلفة الفيديو فقط (Wan 3.0) دون أي اتصال.
- الميزانية من `--budget` أو `ANIME_BUDGET_USD`.
- `core/budget.py`: السقف الصارم، وسيُستدعى قبل كل طلب مدفوع بدءاً من المرحلة 1.

## المرحلة 1: Wan 3.0
المتغيرات: `DASHSCOPE_API_KEY` و `DASHSCOPE_WORKSPACE_ID` (سنغافورة).

```bash
python arabic_trial.py --budget 1.5 --yes
python main.py "بحر" --script script_example.json --budget 2 --yes
```
بدون `--yes` لا يُرسل أي طلب. التالي: المرحلة 2 (الصور المرجعية).

## المرحلة 2: الصور المرجعية
```bash
python refs.py generate --script script_example.json --budget 1 --yes
python refs.py approve --all
python main.py "بحر" --script script_example.json --budget 2 --yes
```
الصور في `production/refs/` وتُستخدم في كل الحلقات. الإنتاج الحقيقي يتوقف إن نقصت صورة أو لم تُعتمد.


## Android v0.6
راجع `ANDROID_BUILD_AR.md` للبناء وخطوات تشغيل الواجهة. يتطلب إنتاج MP4 على Android تضمين نسخ Android ARM64 من `ffmpeg` و`ffprobe` داخل `bin/` قبل بناء APK؛ لا تُضمّن النسخة الحالية هذه الملفات.

## v0.7
- لوحة CEO/HR، توزيع تلقائي، تقرير اجتماع يومي (9 صباحاً)، نسخ احتياطي واستعادة.
- المجدول يعمل والتطبيق مفتوح فقط.
- لم تُختبر الواجهة أو APK على جهاز Android.

## v0.8
- تقارير الأقسام، المحاسبة، مهام يومية تلقائية، طلبات توظيف بموافقة بشرية.
- تعديل آمن على الحاسوب: `python -m tools.safe_update CANDIDATE_DIR`.

## v0.13: CEO AI ينفذ
إضافة مهمة، إعادة تعيين، طلب توظيف (بموافقتك). بحد أقصى 5 إجراءات، مع تسجيل وتراجع عن آخر دورة.
اختُبر بردود نموذج محاكاة فقط.

## v0.14: وكلاء الأقسام
`AI_API_KEY=... python -m core.departments "فكرة" --url https://.../v1 --model NAME`
المخرجات النصية في production/deliverables/. في التطبيق: اكتب الفكرة في حقل الاسم ثم "تشغيل الأقسام" مرتين.
اختُبر بنموذج محاكاة فقط.

## v0.15: تقييم الأداء
الدرجة = 70×نسبة النجاح + 30×الالتزام بالمهلة − 10 لكل مهمة متأخرة. أسبوعياً والتطبيق مفتوح.
تقييم الوكلاء يقوم به نموذج (مدفوع، بطلبك)، وملاحظته تدخل في عمل الوكيل التالي.

## v0.16: المالية
زر "المالية والرواتب". دفاتر فقط دون تحويل أموال. سقف الإنتاج الشهري يقيد لقطات Wan.
لا يشمل السقف توليد الصور المرجعية (تكلفتها تظهر في التقرير)، ولا تُحسب تكلفة نماذج AI تلقائياً.

## v0.17: التوظيف الآلي
زر "التوظيف الآلي": فرز، تجربة، درجة، توظيف، فترة تجربة 14 يوماً. دون موافقة فقط إذا فعّلته: حتى 10 موظفين، درجة 70+، وضمن ميزانية الرواتب. لا فصل تلقائي.

## v0.18: السيناريو بالذكاء الاصطناعي
`AI_API_KEY=... python -m core.scriptwriter "فكرة" --url https://.../v1 --model NAME --shots 4`
ثم `python cli.py "نفس الفكرة" --script script_ai.json`

## v0.19: التصميم التلقائي
`AI_API_KEY=... python -m core.design script_ai.json --url https://.../v1 --model NAME [--workflow wf.json]`
ثم عاين الصور في production/refs واعتمدها: `python refs.py approve --all`.

## v0.20: فحص ثبات الشخصيات (سطر الأوامر)
`AI_API_KEY=... python -m core.consistency production/episode_01 --url https://.../v1 --model VISION_MODEL`
إعادة لقطة (مدفوعة): أضف `--redo 2 --budget 3 --yes`. حدان: درجة 75، وإعادتان لكل لقطة.

## v0.21: أصوات الشخصيات (سطر الأوامر)
`AI_API_KEY=... python -m core.voice production/episode_01 --url https://.../v1 --model TTS_MODEL --voices v1,v2 --yes [--music m.mp3]`
يتطلب خدمة بواجهة OpenAI `/audio/speech`. الأصوات المحفوظة في production/voices.json.
صوت الحوار يحل محل صوت المقاطع. لا توجد مزامنة شفاه.
