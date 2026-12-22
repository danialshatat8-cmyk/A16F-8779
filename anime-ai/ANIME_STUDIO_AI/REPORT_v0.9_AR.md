# تقرير v0.9 (جزئي)
## الملفات المتغيرة
core/engines.py، tests/test_engines.py، assets/، main.py، buildozer.spec، هذا التقرير.
## ما أضيف
- محول ComfyUI (مكتبة فقط، غير موصول بالواجهة أو خط الإنتاج).
- مراجعة CEO بنموذج حقيقي قابل للتغيير، استشارية فقط.
- خط يحتوي الحروف العربية (دون وصل الحروف أو RTL).
## الاختبارات
- محلية: انظر ناتج `python -m unittest discover -s tests -v`.
- محاكاة: tests/test_engines.py (خادم وهمي).
- تكامل حقيقي مع ComfyUI أو Wan أو نموذج لغوي: لم يُنفذ.
- Android وAPK: لم يُنفذ (لا توجد أدوات بناء أو شبكة).
## لم يُنجز
الصوت ومزامنة الشفاه، محرر Timeline والترجمة والانتقالات، الأقسام الأربعة عشر، ذاكرة الاستمرارية الموسعة،
FFmpeg ARM64، الخدمة الخلفية، استعادة الإنتاج من الواجهة، تتبع تكلفة النموذج، توسيع التطوير الذاتي.
## الربط
- ComfyUI: `ComfyUI("http://HOST:8188").generate(workflow, folder, prompt)`، وسير العمل بصيغة API
  وفيه "{prompt}" و"{seed}" و"{width}" و"{height}". لا تعرض ComfyUI على الإنترنت دون حماية.
- CEO AI: من لوحة الشركة أدخل رابط خدمة متوافقة مع OpenAI واسم النموذج والمفتاح.
- Wan: كما في README.
- التشغيل: `pip install kivy pillow` ثم `python main.py` للواجهة؛ للإنتاج من سطر الأوامر استخدم cli.py.

# تحديث v0.10 (ليس v1.0)
- أضيف: cli.py، core/export.py، tests/test_e2e.py، وخيار images في core/pipeline.py.
- تجريبي: `python cli.py "مدينة تحت البحر" --shots 4 --music music.mp3` (يحتاج FFmpeg وPillow).
- ComfyUI: أضف `--workflow wf.json`. اللقطات صور ثابتة بتقريب بطيء، لا تحريك للشخصيات.
- اختبار e2e يستخدم FFmpeg حقيقياً؛ ComfyUI الحقيقي لم يُختبر.
- غير منجز من طلب v1.0: TTS/STT وتوليد الموسيقى، مزامنة الشفاه، Timeline، قاعدة بيانات، الأقسام الجديدة،
  الصلاحيات والتشفير، RTL والإنجليزية، الخلفية والإشعارات، FFmpeg ARM64، APK.
