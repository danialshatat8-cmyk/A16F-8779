"""ANIME STUDIO AI Android launcher (Kivy)."""
from __future__ import annotations

import json
import threading
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button as _Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label as _Label
from kivy.uix.popup import Popup as _Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from core.backup import create_backup, restore_backup
from core import ceo_agent, hiring
from core.arabic import shape
from core.company import Company
from core.departments import Departments
from core.finance import Finance
from core.evaluation import evaluate_employees, evaluate_if_due, review_agents
from core.engines import ChatModel, ceo_review
from core.scheduler import run_due
from core.budget import PRICES, Ledger, estimate_video
from core.design import design
from core.media import require_ffmpeg
from core.scriptwriter import check, write_script
from core.pipeline import _ledger, create_episode
from core.refs import RefStore, generate_missing
from core.wan import WanClient


def Label(**kw):
    return _Label(**{**kw, "text": shape(kw.get("text", ""))})


def Button(**kw):
    return _Button(**{**kw, "text": shape(kw.get("text", ""))})


def Popup(**kw):
    return _Popup(**{**kw, "title": shape(kw.get("title", "")), "title_font": "Roboto"})


# Arabic glyphs. Joining/RTL: core/arabic.py.
LabelBase.register("Roboto", str(Path(__file__).parent / "assets" / "DejaVuSans.ttf"))


class AnimeStudioApp(App):
    title = "ANIME STUDIO AI"

    def build(self):
        self.output = Path(self.user_data_dir) / "production"
        self.output.mkdir(parents=True, exist_ok=True)
        self.refs = RefStore(self.output)
        self.company = Company(self.output)
        self.backups = Path(self.user_data_dir) / "backups"
        self.producing = False
        self.agents_running = False
        self.hiring_running = False
        self.ceo_chat = None  # set by the user; the key is never saved
        run_due(self.company)
        Clock.schedule_interval(lambda _dt: self.tick(), 60)
        self.ai_script = None
        self.selected_character = None
        self.selected_location = None
        root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(8))
        root.add_widget(Label(text="ANIME STUDIO AI", font_size="24sp", bold=True,
                              size_hint_y=None, height=dp(42)))
        root.add_widget(Label(text="استوديو إنتاج الأنمي", font_size="16sp",
                              size_hint_y=None, height=dp(28)))
        scroll = ScrollView()
        form = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        form.bind(minimum_height=form.setter("height"))

        self.idea = self._field("فكرة الحلقة", "مدينة غامضة تحت البحر", 78)
        self.shots = self._field("عدد اللقطات (1–30)", "4", 48, False)
        self.resolution = self._field("الدقة: 480P / 720P / 1080P", "720P", 48, False)
        self.budget = self._field("سقف الميزانية بالدولار (إلزامي)", "5", 48, False)
        self.api_key = self._field("مفتاح Alibaba DashScope API", "", 54, False, True)
        self.workspace = self._field("Workspace ID", "", 48, False)
        for widget in (self.idea, self.shots, self.resolution, self.budget,
                       self.api_key, self.workspace):
            form.add_widget(widget)

        form.add_widget(Label(text="الصور المرجعية المطلوبة قبل الإنتاج المدفوع",
                              size_hint_y=None, height=dp(30), bold=True))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        character = Button(text="اختيار صورة الشخصية")
        character.bind(on_release=lambda *_: self.pick_reference("characters"))
        location = Button(text="اختيار صورة الموقع")
        location.bind(on_release=lambda *_: self.pick_reference("locations"))
        row.add_widget(character); row.add_widget(location); form.add_widget(row)
        self.ref_status = Label(text="لم يتم اختيار الصور المرجعية بعد.",
                                size_hint_y=None, height=dp(48))
        form.add_widget(self.ref_status)
        save_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        save = Button(text="حفظ الصور المرجعية")
        save.bind(on_release=lambda *_: self.save_references())
        approve = Button(text="اعتماد الصور")
        approve.bind(on_release=lambda *_: self.approve_references())
        save_row.add_widget(save); save_row.add_widget(approve); form.add_widget(save_row)

        writer = Button(text="كتابة السيناريو بالـ AI", size_hint_y=None, height=dp(48))
        writer.bind(on_release=lambda *_: self.open_writer())
        form.add_widget(writer)
        pictures = Button(text="توليد الصور المرجعية (مدفوع)", size_hint_y=None, height=dp(48))
        pictures.bind(on_release=lambda *_: self.run_task(self.do_references))
        form.add_widget(pictures)
        review = Button(text="معاينة الصور واعتمادها", size_hint_y=None, height=dp(48))
        review.bind(on_release=lambda *_: self.open_references())
        form.add_widget(review)
        estimate = Button(text="احسب التكلفة", size_hint_y=None, height=dp(48))
        estimate.bind(on_release=lambda *_: self.run_task(self.do_estimate))
        form.add_widget(estimate)
        self.confirm_paid = CheckBox(active=False, size_hint=(None, None), size=(dp(36), dp(36)))
        confirm_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        confirm_row.add_widget(self.confirm_paid)
        confirm_row.add_widget(Label(text="أوافق على إرسال طلبات مدفوعة إلى Wan 3.0 ضمن سقف الميزانية.",
                                     halign="right"))
        form.add_widget(confirm_row)
        produce = Button(text="بدء إنتاج الحلقة عبر Wan 3.0", size_hint_y=None, height=dp(54))
        produce.bind(on_release=lambda *_: self.run_task(self.do_paid_production))
        form.add_widget(produce)
        self.status = Label(text="جاهز. احسب التكلفة أولاً. لا يتم إرسال طلب مدفوع دون موافقتك.",
                            size_hint_y=None, height=dp(110), halign="right", valign="middle")
        self.status.bind(size=lambda w, *_: setattr(w, "text_size", (w.width, None)))
        form.add_widget(self.status)
        form.add_widget(Label(text="مهم: يتطلب دمج ملفات MP4 وجود ffmpeg وffprobe متوافقين مع Android ARM64.\nلا ترفع مفتاح API إلى GitHub ولا تشاركه.",
                              size_hint_y=None, height=dp(68), halign="right", valign="middle"))
        company = Button(text="لوحة CEO / HR", size_hint_y=None, height=dp(48))
        company.bind(on_release=lambda *_: self.open_company())
        form.add_widget(company)
        finance = Button(text="المالية والرواتب", size_hint_y=None, height=dp(48))
        finance.bind(on_release=lambda *_: self.open_finance())
        form.add_widget(finance)
        jobs = Button(text="التوظيف الآلي", size_hint_y=None, height=dp(48))
        jobs.bind(on_release=lambda *_: self.open_hiring())
        form.add_widget(jobs)
        scroll.add_widget(form); root.add_widget(scroll)
        return root

    def _field(self, hint, value, height, multiline=True, password=False):
        return TextInput(hint_text=shape(hint), text=value, multiline=multiline, password=password,
                         size_hint_y=None, height=dp(height), padding=(dp(10), dp(9)),
                         font_size="15sp")

    def tick(self):
        run_due(self.company)
        evaluate_if_due(self.company, datetime.now().date())
        hiring.check_probation(self.company, datetime.now().date())
        if self.ceo_chat and hiring.policy(self.company)["auto"]:
            self.run_hiring(self.ceo_chat, lambda _text: None)
        today = datetime.now().date().isoformat()
        if self.ceo_chat and self.company.data.get("last_ai") != today:
            self.company.data["last_ai"] = today  # one paid call a day, even on failure
            self.company.save()
            self.run_ceo(self.ceo_chat, lambda _text: None)

    def run_ceo(self, chat, show):
        request = ceo_agent.context(self.company)

        def work():
            try:
                actions, error = ceo_agent.parse(chat.ask(ceo_agent.SYSTEM, request)), None
            except Exception as exc:
                actions, error = None, f"خطأ: {exc}"

            def finish(_dt):
                try:
                    show(error or ceo_agent.apply(self.company, actions))
                except Exception as exc:
                    show(f"خطأ: {exc}")
            Clock.schedule_once(finish, 0)
        threading.Thread(target=work, daemon=True).start()

    def open_finance(self):
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        name = self._field("اسم الموظف / البند: salaries production ai other / رقم القيد", "", 44, False)
        amount = self._field("المبلغ بالدولار", "", 44, False)
        view = TextInput(readonly=True, text=shape(Finance(self.output).report()))
        for widget in (name, amount, view):
            box.add_widget(widget)
        armed = []

        def payroll():
            books = Finance(self.output)
            message = books.pay_salaries(bool(armed))
            if armed:
                armed.clear()
            else:
                armed.append(True)
                message += " اضغط مرة أخرى."
            return message

        def act(fn):
            try:
                self.company.save()
                result = fn()
                view.text = shape(result or Finance(self.output).report())
            except Exception as exc:
                view.text = shape(f"خطأ: {exc}")

        key = lambda: name.text.strip()
        actions = [
            ("تحديد راتب", lambda: Finance(self.output).set_salary(key(), amount.text)),
            ("ميزانية بند", lambda: Finance(self.output).set_budget(key(), amount.text)),
            ("مصروف", lambda: Finance(self.output).expense(key(), amount.text) and None),
            ("إيراد", lambda: Finance(self.output).income(amount.text, key()) and None),
            ("صرف الرواتب", payroll),
            ("عكس قيد", lambda: Finance(self.output).reverse(int(key()))),
            ("التقرير", lambda: None),
        ]
        for start in range(0, len(actions), 4):
            row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(4))
            for label, fn in actions[start:start + 4]:
                button = Button(text=label)
                button.bind(on_release=lambda _b, f=fn: act(f))
                row.add_widget(button)
            box.add_widget(row)
        popup = Popup(title="المالية والرواتب", content=box, size_hint=(.96, .94))
        close = Button(text="إغلاق", size_hint_y=None, height=dp(44))
        close.bind(on_release=popup.dismiss)
        box.add_widget(close)
        popup.open()

    def run_hiring(self, chat, show):
        roles = hiring.needs(self.company, datetime.now().date())[:2]
        if self.hiring_running or not roles:
            show("لا يوجد نقص جديد أو العملية جارية.")
            return
        self.hiring_running = True

        def work():
            results = []
            for role in roles:
                try:
                    results.append((role, hiring.screen(chat, role), None))
                except Exception as exc:
                    results.append((role, None, str(exc)))

            def finish(_dt):
                lines = []
                for role, result, error in results:
                    try:
                        if result is None:
                            # a failed screening also counts as today's attempt
                            result = {"name": "-", "instructions": "", "score": 0}
                            lines.append(f"خطأ: {error}")
                        lines.append(hiring.decide(self.company, role, result, datetime.now().date()))
                    except Exception as exc:
                        lines.append(f"خطأ: {exc}")
                self.hiring_running = False
                show("\n".join(lines))
            Clock.schedule_once(finish, 0)
        threading.Thread(target=work, daemon=True).start()

    def open_hiring(self):
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        url = self._field("رابط النموذج https://.../v1", "", 44, False)
        model = self._field("اسم النموذج", "", 44, False)
        key = self._field("مفتاح النموذج (لا يُحفظ)", "", 44, False, True)
        salary = self._field("راتب الموظف الجديد (0 بلا راتب)", "0", 44, False)
        view = TextInput(readonly=True, text=shape(self.company.dashboard()))
        for widget in (url, model, key, salary, view):
            box.add_widget(widget)

        def show(text):
            view.text = shape(text)

        def chat():
            return ChatModel(url.text.strip(), model.text.strip(), key.text.strip())

        def start():
            self.run_hiring(chat(), show)
            return "جارٍ الفرز… (حتى 6 طلبات قد تكون مدفوعة)"

        def toggle():
            enabled = not hiring.policy(self.company)["auto"]
            if enabled:
                self.ceo_chat = chat()
            hiring.set_auto(self.company, enabled, salary.text)
            return ("التوظيف دون موافقة: مفعّل (حتى 10 موظفين، درجة 70+)، ويشمل دورة CEO اليومية."
                    if enabled else "عاد التوظيف بموافقتك.")

        def act(fn):
            try:
                show(fn())
            except Exception as exc:
                show(f"خطأ: {exc}")

        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(4))
        for label, fn in (("فرز الآن", start),
                          ("موافقة", lambda: hiring.approve(self.company, datetime.now().date())),
                          ("آلي: تشغيل/إيقاف", toggle)):
            button = Button(text=label)
            button.bind(on_release=lambda _b, f=fn: act(f))
            row.add_widget(button)
        box.add_widget(row)
        popup = Popup(title="التوظيف", content=box, size_hint=(.96, .94))
        close = Button(text="إغلاق", size_hint_y=None, height=dp(44))
        close.bind(on_release=popup.dismiss)
        box.add_widget(close)
        popup.open()

    def do_references(self):
        if not self.confirm_paid.active:
            raise ValueError("فعّل مربع الموافقة أولاً.")
        if self.producing:
            raise ValueError("هناك إنتاج جارٍ.")
        script = self.ai_script
        if not script:
            raise ValueError("اعتمد سيناريو AI أولاً.")
        key, workspace = self.api_key.text.strip(), self.workspace.text.strip()
        if not key or not workspace:
            raise ValueError("أدخل مفتاح API وWorkspace ID.")
        limit = Decimal(self.budget.text.strip())
        if not limit.is_finite() or limit <= 0:
            raise ValueError("الميزانية يجب أن تكون أكبر من صفر.")
        self.producing = True
        try:
            made = generate_missing(WanClient(api_key=key, workspace_id=workspace), self.refs, script,
                                    _ledger(self.output, self.refs.root, limit))
        finally:
            self.producing = False
        return f"وُلّدت {len(made)} صور. عاينها ثم اعتمدها."

    def open_references(self):
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        column = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        column.bind(minimum_height=column.setter("height"))
        pending = []
        for items in self.refs.data.values():
            for ref_name, item in items.items():
                if not item["approved"]:
                    pending.append(ref_name)
                    column.add_widget(Label(text=ref_name, size_hint_y=None, height=dp(30)))
                    column.add_widget(KivyImage(source=str(self.refs.root / item["file"]),
                                                size_hint_y=None, height=dp(220)))
        if not pending:
            column.add_widget(Label(text="لا توجد صور تنتظر الاعتماد.", size_hint_y=None, height=dp(44)))
        scroll = ScrollView()
        scroll.add_widget(column)
        box.add_widget(scroll)
        popup = Popup(title="الصور المرجعية", content=box, size_hint=(.96, .94))

        def accept(*_):
            if pending:
                self.refs.approve(pending)
            popup.dismiss()

        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(4))
        for label, fn in (("اعتماد المعروض", accept), ("إغلاق", popup.dismiss)):
            button = Button(text=label)
            button.bind(on_release=fn)
            row.add_widget(button)
        box.add_widget(row)
        popup.open()

    def open_writer(self):
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        url = self._field("رابط النموذج https://.../v1", "", 44, False)
        model = self._field("اسم النموذج", "", 44, False)
        key = self._field("مفتاح النموذج (لا يُحفظ)", "", 44, False, True)
        info = Label(text="اكتب الفكرة وعدد اللقطات في الشاشة الرئيسية.", size_hint_y=None, height=dp(44))
        editor = TextInput(text=json.dumps(self.ai_script, ensure_ascii=False, indent=1) if self.ai_script else "")
        for widget in (url, model, key, info, editor):
            box.add_widget(widget)
        busy = []

        def generate(*_):
            if busy:
                return
            try:
                idea, shots, _res = self._values()
                chat = ChatModel(url.text.strip(), model.text.strip(), key.text.strip())
            except Exception as exc:
                info.text = shape(f"خطأ: {exc}")
                return
            busy.append(True)
            info.text = shape("جارٍ الكتابة… (طلب قد يكون مدفوعاً)")

            def work():
                try:
                    script = write_script(chat, idea, shots, self.output)
                    text, note = json.dumps(script, ensure_ascii=False, indent=1), "راجعه ثم اضغط اعتماد."
                except Exception as exc:
                    text, note = None, f"خطأ: {exc}"

                def finish(_dt):
                    busy.clear()
                    info.text = shape(note)
                    if text:
                        editor.text = text
                Clock.schedule_once(finish, 0)
            threading.Thread(target=work, daemon=True).start()

        def accept(*_):
            try:
                idea, shots, _res = self._values()
                script = check(json.loads(editor.text), shots)
                self.ai_script = {**script, "idea": idea}
                info.text = shape("اعتُمد. سيُستخدم في التكلفة والإنتاج.")
            except Exception as exc:
                info.text = shape(f"خطأ: {exc}")

        def auto_design(*_):
            if busy or not self.ai_script:
                info.text = shape("اعتمد السيناريو أولاً.")
                return
            try:
                chat = ChatModel(url.text.strip(), model.text.strip(), key.text.strip())
            except Exception as exc:
                info.text = shape(f"خطأ: {exc}")
                return
            busy.append(True)
            info.text = shape("جارٍ التصميم… (طلب قد يكون مدفوعاً)")
            current = self.ai_script

            def work():
                try:
                    result, note = design(chat, current, self.output), "تم التصميم. ولّد الصور من الشاشة الرئيسية."
                except Exception as exc:
                    result, note = None, f"خطأ: {exc}"

                def finish(_dt):
                    busy.clear()
                    info.text = shape(note)
                    if result:
                        self.ai_script = result
                        editor.text = json.dumps(result, ensure_ascii=False, indent=1)
                Clock.schedule_once(finish, 0)
            threading.Thread(target=work, daemon=True).start()

        design_button = Button(text="تصميم الشخصيات والمواقع", size_hint_y=None, height=dp(44))
        design_button.bind(on_release=auto_design)
        box.add_widget(design_button)
        popup = Popup(title="سيناريو AI", content=box, size_hint=(.96, .94))
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(4))
        for label, fn in (("توليد", generate), ("اعتماد", accept), ("إغلاق", popup.dismiss)):
            button = Button(text=label)
            button.bind(on_release=fn)
            row.add_widget(button)
        box.add_widget(row)
        popup.open()

    def open_company(self):
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        name = self._field("اسم الموظف / عنوان المهمة / رقم المهمة", "", 44, False)
        role = self._field("الدور: writer / artist / animator / editor", "writer", 44, False)
        view = TextInput(readonly=True, text=shape(self.company.dashboard()))
        box.add_widget(name); box.add_widget(role); box.add_widget(view)
        armed = []

        def restore():
            if self.producing or self.agents_running:
                raise ValueError("انتظر انتهاء الإنتاج.")
            files = sorted(self.backups.glob("backup_*.zip"))
            if not files:
                raise ValueError("لا توجد نسخة احتياطية.")
            if not armed:
                armed.append(True)
                return f"اضغط مرة أخرى لاستعادة {files[-1].name}"
            armed.clear()
            restore_backup(files[-1], self.output)
            self.company.reload()
            return "تمت الاستعادة.\n" + self.company.dashboard()

        def act(fn):
            try:
                result = fn()
                view.text = shape(result if isinstance(result, str) else self.company.dashboard())
            except Exception as exc:
                view.text = shape(f"خطأ: {exc}")

        actions = [
            ("توظيف", lambda: self.company.hire(name.text, role.text.strip())),
            ("إيقاف موظف", lambda: self.company.deactivate(name.text.strip())),
            ("إضافة مهمة", lambda: self.company.add_task(name.text, role.text.strip())),
            ("إنجاز مهمة", lambda: self.company.complete(int(name.text))),
            ("اجتماع الآن", lambda: self.company.daily_meeting(datetime.now())),
            ("آخر تقرير", lambda: (self.company.data["reports"] or ["لا توجد تقارير."])[-1]),
            ("نسخ احتياطي", lambda: f"حُفظت: {create_backup(self.output, self.backups).name}"),
            ("استعادة", restore),
            ("فشل مهمة", lambda: self.company.complete(int(name.text), False)),
            ("موافقة توظيف", lambda: self.company.approve_hire(name.text)),
        ]
        url = self._field("رابط النموذج https://.../v1", "", 44, False)
        model = self._field("اسم النموذج", "", 44, False)
        key = self._field("مفتاح النموذج (لا يُحفظ)", "", 44, False, True)
        for widget in (url, model, key):
            box.add_widget(widget)
        confirmed = []

        def review():
            target = (url.text.strip(), model.text.strip())
            chat = ChatModel(target[0], target[1], key.text.strip())
            if confirmed != [target]:
                confirmed[:] = [target]
                return "سيُرسل التقرير (بأسماء الموظفين) وقد يكلّف مالاً. اضغط مرة أخرى."
            confirmed.clear()
            report = self.company.dashboard()

            def work():
                try:
                    text = ceo_review(chat, report)
                except Exception as exc:
                    text = f"خطأ: {exc}"
                Clock.schedule_once(lambda _dt: setattr(view, "text", shape(text)), 0)
            threading.Thread(target=work, daemon=True).start()
            return "جارٍ التحليل…"

        actions.append(("مراجعة CEO AI", review))
        def show(text):
            view.text = shape(text)

        def execute():
            self.run_ceo(ChatModel(url.text.strip(), model.text.strip(), key.text.strip()), show)
            return "المدير يقرر وينفذ… (طلب قد يكون مدفوعاً)"

        def autonomous():
            if self.ceo_chat:
                self.ceo_chat = None
                return "أُوقف التنفيذ التلقائي."
            self.ceo_chat = ChatModel(url.text.strip(), model.text.strip(), key.text.strip())
            self.tick()
            return "فُعّل: طلب واحد يومياً (قد يكون مدفوعاً) والتطبيق مفتوح."

        actions += [("تنفيذ CEO AI", execute), ("تلقائي: تشغيل/إيقاف", autonomous),
                    ("تراجع CEO", lambda: ceo_agent.undo(self.company))]
        armed_agents = []

        def departments():
            if self.agents_running:
                raise ValueError("الأقسام تعمل الآن.")
            chat = ChatModel(url.text.strip(), model.text.strip(), key.text.strip())
            if not armed_agents:
                armed_agents.append(True)
                return "حتى 11 طلباً قد تكون مدفوعة. اضغط مرة أخرى."
            armed_agents.clear()
            studio = Departments(self.output)
            if name.text.strip():
                studio.start(name.text)
            studio.retry_blocked()
            self.agents_running = True

            def work():
                try:
                    text = studio.run(chat) + "\n" + studio.report()
                except Exception as exc:
                    text = f"خطأ: {exc}"
                finally:
                    self.agents_running = False
                Clock.schedule_once(lambda _dt: show(text), 0)
            threading.Thread(target=work, daemon=True).start()
            return "الأقسام تعمل…"

        actions += [("تشغيل الأقسام", departments),
                    ("تقارير الأقسام", lambda: Departments(self.output).report())]
        armed_review = []

        def rate_agents():
            if self.agents_running:
                raise ValueError("الأقسام تعمل الآن.")
            chat = ChatModel(url.text.strip(), model.text.strip(), key.text.strip())
            if not armed_review:
                armed_review.append(True)
                return "حتى 11 طلباً قد تكون مدفوعة. اضغط مرة أخرى."
            armed_review.clear()
            self.agents_running = True

            def work():
                try:
                    text = review_agents(Departments(self.output), chat)
                except Exception as exc:
                    text = f"خطأ: {exc}"
                finally:
                    self.agents_running = False
                Clock.schedule_once(lambda _dt: show(text), 0)
            threading.Thread(target=work, daemon=True).start()
            return "جارٍ التقييم…"

        actions += [("تقييم الموظفين", lambda: evaluate_employees(self.company, datetime.now().date())),
                    ("تقييم الوكلاء AI", rate_agents)]
        for start in range(0, len(actions), 4):
            row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(4))
            for label, fn in actions[start:start + 4]:
                button = Button(text=label)
                button.bind(on_release=lambda _b, f=fn: act(f))
                row.add_widget(button)
            box.add_widget(row)
        popup = Popup(title="لوحة CEO / HR", content=box, size_hint=(.96, .94))
        close = Button(text="إغلاق", size_hint_y=None, height=dp(44))
        close.bind(on_release=popup.dismiss)
        box.add_widget(close)
        popup.open()

    def pick_reference(self, kind):
        chooser = FileChooserListView(path="/storage/emulated/0", filters=["*.png", "*.jpg", "*.jpeg", "*.webp"])
        layout = BoxLayout(orientation="vertical", spacing=dp(6))
        layout.add_widget(chooser)
        buttons = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        popup = Popup(title="اختر صورة مرجعية", content=layout, size_hint=(.95, .9))
        cancel = Button(text="إلغاء")
        choose = Button(text="اختيار")
        cancel.bind(on_release=popup.dismiss)
        def accept(*_):
            if chooser.selection:
                if kind == "characters": self.selected_character = Path(chooser.selection[0])
                else: self.selected_location = Path(chooser.selection[0])
                self.ref_status.text = shape(f"الشخصية: {self.selected_character or '—'}\nالموقع: {self.selected_location or '—'}")
                popup.dismiss()
        choose.bind(on_release=accept)
        buttons.add_widget(cancel); buttons.add_widget(choose); layout.add_widget(buttons)
        popup.open()

    def save_references(self):
        try:
            if not self.selected_character or not self.selected_location:
                raise ValueError("اختر صورة الشخصية وصورة الموقع أولاً.")
            self.refs.add("characters", "Sami", self.selected_character)
            self.refs.add("locations", "المدينة", self.selected_location)
            self.ref_status.text = shape("تم حفظ الصورتين. اضغط اعتماد الصور قبل الإنتاج.")
        except Exception as exc:
            self.status.text = shape(f"تعذّر حفظ الصور: {exc}")

    def approve_references(self):
        try:
            count = self.refs.approve()
            self.ref_status.text = shape(f"تم اعتماد {count} صورة مرجعية.")
        except Exception as exc:
            self.status.text = shape(f"تعذّر اعتماد الصور: {exc}")

    def run_task(self, fn):
        self.status.text = shape("جارٍ التنفيذ…")
        threading.Thread(target=self._worker, args=(fn,), daemon=True).start()

    def _worker(self, fn):
        try:
            result = fn()
            Clock.schedule_once(lambda _dt: setattr(self.status, "text", shape(result)), 0)
        except Exception as exc:
            message = f"تعذّر التنفيذ: {exc}"
            Clock.schedule_once(lambda _dt: setattr(self.status, "text", shape(message)), 0)

    def _values(self):
        idea = self.idea.text.strip()
        if not idea: raise ValueError("اكتب فكرة الحلقة أولاً.")
        try: shots = int(self.shots.text.strip())
        except ValueError as exc: raise ValueError("عدد اللقطات يجب أن يكون رقماً صحيحاً.") from exc
        if not 1 <= shots <= 30: raise ValueError("عدد اللقطات يجب أن يكون بين 1 و30.")
        resolution = self.resolution.text.strip().upper()
        if resolution not in PRICES: raise ValueError("الدقة المتاحة: 480P أو 720P أو 1080P.")
        return idea, shots, resolution

    def _script(self, idea, shots):
        saved = self.ai_script
        if saved and saved["idea"] == idea and len(saved["shots"]) == shots:
            return saved  # reviewed AI script
        return {"title": "حلقة جديدة", "summary": idea,
                "characters": [{"name": "Sami", "look": "شخصية أنمي بشعر أسود ووشاح أحمر"}],
                "locations": [{"name": "المدينة", "look": "مدينة حجرية ليلية تحت البحر"}],
                "shots": [{"seconds": 5, "visual": f"{idea}، لقطة أنمي سينمائية رقم {i+1}",
                           "characters": ["Sami"], "location": "المدينة", "dialogue": ""}
                          for i in range(shots)]}

    def do_estimate(self):
        idea, shots, resolution = self._values()
        once, worst = estimate_video(self._script(idea, shots)["shots"], resolution)
        return f"تكلفة محاولة واحدة: {once}$\nالحد الأعلى النظري لثلاث محاولات: {worst}$\nلم يتم إرسال أي طلب مدفوع."

    def do_paid_production(self):
        if not self.confirm_paid.active:
            raise ValueError("فعّل مربع الموافقة قبل إرسال أي طلب مدفوع.")
        idea, shots, resolution = self._values()
        key, workspace = self.api_key.text.strip(), self.workspace.text.strip()
        if not key or not workspace: raise ValueError("أدخل مفتاح API وWorkspace ID.")
        try: limit = Decimal(self.budget.text.strip())
        except (InvalidOperation, ValueError) as exc: raise ValueError("أدخل ميزانية رقمية صحيحة.") from exc
        if not limit.is_finite() or limit <= 0: raise ValueError("الميزانية يجب أن تكون أكبر من صفر.")
        script = self._script(idea, shots)
        self.refs.check(script)  # Fail before any charge if references are missing/unapproved.
        require_ffmpeg()         # Fail before any paid request if Android media tools are absent.
        client = WanClient(api_key=key, workspace_id=workspace)
        self.producing = True
        try:
            final = create_episode(idea, shots, self.output, script=script, client=client,
                                   resolution=resolution, budget=limit)
        finally:
            self.producing = False
        return f"اكتمل إنتاج الحلقة: {final}"


if __name__ == "__main__":
    AnimeStudioApp().run()
