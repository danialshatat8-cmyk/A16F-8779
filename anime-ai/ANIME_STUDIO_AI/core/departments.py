"""One agent per department: own instructions, inbox, memory, log and report.
Model agents write TEXT deliverables only. HR and Finance are local code."""
from __future__ import annotations
import argparse, os, uuid
from datetime import datetime
from pathlib import Path
from core.engines import ChatModel
from core.storage import read_json, write_json

# key: (name, instructions). Order = handoff chain.
CHAIN = {
    "story": ("القصة", "ابنِ العالم وملخص الحلقة وأحداثها."),
    "script": ("السيناريو", "اكتب مشاهد وحواراً عربياً."),
    "characters": ("الشخصيات", "صف لكل شخصية الملامح والملابس والألوان والعمر والصوت والعلاقات."),
    "backgrounds": ("الخلفيات", "صف المواقع وألوانها وتفاصيلها الثابتة."),
    "storyboard": ("Storyboard", "قسّم المشاهد إلى لقطات بمدة وزاوية كاميرا."),
    "animation": ("التحريك", "اكتب لكل لقطة وصف حركة يصلح كموجّه لمحرك فيديو."),
    "voice": ("الأداء الصوتي", "حدد نبرة وسرعة كل سطر حوار."),
    "music": ("الموسيقى والصوت", "حدد الموسيقى والمؤثرات وتوقيتها."),
    "editing": ("المونتاج", "اكتب ترتيب اللقطات والقص والانتقالات."),
    "qa": ("الجودة", "افحص الاتساق. ابدأ السطر الأول بكلمة PASS أو FAIL ثم الأسباب."),
    "marketing": ("التسويق", "اكتب عنواناً ووصفاً للنشر. لا تنشر شيئاً."),
}
MAX_TRIES = 3

class Departments:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.path = self.root / "agents.json"
        self.data = read_json(self.path, None) or {"jobs": [], "agents": {}, "calls": 0}

    def agent(self, key: str) -> dict:
        return self.data["agents"].setdefault(key, {"memory": [], "log": [], "done": 0, "failed": 0})

    def save(self) -> None:
        write_json(self.path, self.data)

    def start(self, idea: str) -> str:
        if not idea.strip():
            raise ValueError("اكتب فكرة الحلقة.")
        if any(j["idea"] == idea.strip() and j["at"] for j in self.data["jobs"]):
            raise ValueError("هذه الفكرة قيد العمل.")
        job = {"id": uuid.uuid4().hex[:8], "idea": idea.strip(), "at": "story", "tries": 0, "outputs": {}}
        self.data["jobs"].append(job)
        write_json(self.path, self.data)
        return job["id"]

    def _hired(self, key: str) -> str:
        """Instructions of the newest hired agent for this department."""
        role = {"script": "writer", "backgrounds": "artist",
                "animation": "animator", "editing": "editor"}.get(key)
        staff = read_json(self.root / "company.json", {"employees": []})["employees"]
        extra = [e["instructions"] for e in staff
                 if e["active"] and e["role"] == role and e.get("instructions")]
        return f"\n{extra[-1]}" if extra else ""

    def _prompt(self, job: dict, key: str) -> str:
        keys = list(CHAIN)
        before = keys[:keys.index(key)]
        # QA sees everything; others see the core documents plus the previous handoff
        wanted = before if key == "qa" else [k for k in before
                 if k in ("story", "script", "characters") or k == before[-1]]
        parts = [f"الفكرة: {job['idea']}"]
        parts += [f"## {CHAIN[k][0]}\n{job['outputs'][k][:3000]}" for k in wanted]
        memory = self.agent(key)["memory"]
        if memory:
            parts.append("## ذاكرتك من حلقات سابقة (للاستمرارية)\n" + "\n---\n".join(memory))
        feedback = self.agent(key).get("feedback")
        if feedback:
            parts.append(f"## ملاحظة التقييم السابق، طبّقها\n{feedback}")
        return "\n\n".join(parts)

    def run(self, model: ChatModel, max_calls: int = len(CHAIN)) -> str:
        lines, calls = [], 0
        for job in self.data["jobs"]:
            while job["at"] and calls < max_calls and job["tries"] < MAX_TRIES:
                key = job["at"]
                name, task = CHAIN[key]
                agent = self.agent(key)
                stamp = datetime.now().isoformat(timespec="seconds")
                calls += 1
                self.data["calls"] += 1
                try:
                    text = model.ask(f"أنت وكيل قسم {name} في استوديو أنمي. {task}{self._hired(key)}", self._prompt(job, key))
                    if not text:
                        raise ValueError("رد فارغ")
                except Exception as exc:
                    job["tries"] += 1
                    agent["failed"] += 1
                    agent["log"] = (agent["log"] + [f"{stamp} {job['id']} خطأ: {exc}"])[-30:]
                    lines.append(f"✗ {name}: {exc}")
                    write_json(self.path, self.data)
                    break
                folder = self.root / "deliverables" / job["id"]
                folder.mkdir(parents=True, exist_ok=True)
                (folder / f"{key}.md").write_text(text, encoding="utf-8")
                job["outputs"][key], job["tries"] = text, 0
                agent["done"] += 1
                agent["memory"] = (agent["memory"] + [f"{job['idea']}: {text[:600]}"])[-3:]
                agent["log"] = (agent["log"] + [f"{stamp} {job['id']} سلّم"])[-30:]
                keys = list(CHAIN)
                after = keys[keys.index(key) + 1:]
                job["at"] = after[0] if after else ""
                if key == "qa" and not text.lstrip("*# \n").upper().startswith("PASS"):
                    job["at"], job["rejected"] = "", True
                    lines.append("✗ الجودة رفضت العمل؛ يحتاج مراجعتك.")
                else:
                    lines.append(f"✓ {name}")
                write_json(self.path, self.data)
        return "\n".join(lines or ["لا توجد أعمال قابلة للتنفيذ."])

    def retry_blocked(self) -> None:
        for job in self.data["jobs"]:
            job["tries"] = 0
        write_json(self.path, self.data)

    def report(self) -> str:
        jobs = self.data["jobs"]
        lines = []
        for key, (name, _) in CHAIN.items():
            a = self.agent(key)
            queued = sum(j["at"] == key for j in jobs)
            lines.append(f"{name}: بانتظاره {queued}، سلّم {a['done']}، أخطاء {a['failed']}")
        blocked = sum(bool(j["at"]) and j["tries"] >= MAX_TRIES for j in jobs)
        lines.append(f"الموارد البشرية: أعمال متوقفة {blocked}")
        lines.append(f"المالية: طلبات النموذج {self.data['calls']} (التكلفة حسب مزودك)")
        return "\n".join(lines)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("idea", nargs="?")
    p.add_argument("--url", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--output", default="production")
    a = p.parse_args()
    studio = Departments(Path(a.output))
    if a.idea:
        studio.start(a.idea)
    studio.retry_blocked()
    print(studio.run(ChatModel(a.url, a.model, os.getenv("AI_API_KEY", ""))))
    print(studio.report())
