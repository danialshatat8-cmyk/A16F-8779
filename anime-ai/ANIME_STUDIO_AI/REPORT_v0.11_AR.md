# ANIME STUDIO AI v0.11 (جزئي)
## التغييرات
- cli.py: إنتاج Wan بسقف ميزانية وموافقة --yes، وخيار --height للتصدير.
- core/export.py: الموسيقى تُمزج مع صوت المقاطع بدل أن تحذفه.
- GitHub Actions: تثبيت ffmpeg وpillow قبل الاختبارات.
## الاختبارات
- محلية بـFFmpeg حقيقي: `python -m unittest discover -s tests -v`.
- محاكاة: اختبارات ComfyUI والنموذج اللغوي.
## التكاملات الحقيقية المختبرة: لا يوجد (Wan، ComfyUI، النموذج اللغوي، GitHub Actions، Android).
## دليل Wan
1. اضبط DASHSCOPE_API_KEY وDASHSCOPE_WORKSPACE_ID.
2. `python refs.py generate --script script_example.json --budget 1 --yes` (مدفوع) ثم `python refs.py approve --all`.
3. `python cli.py "بحر" --script script_example.json --wan --budget 2` يعرض التكلفة فقط؛ أضف `--yes` للتنفيذ.
السقف لكل حلقة، وتكلفة الصور المرجعية منفصلة.
## النواقص
TTS وSTT وتوليد الموسيقى ومزامنة الشفاه، Timeline والانتقالات، RTL، الخلفية، FFmpeg ARM64، APK،
اختبار جهاز فعلي، الأقسام الأربعة عشر، قاعدة البيانات، الصلاحيات، سجل التدقيق.
