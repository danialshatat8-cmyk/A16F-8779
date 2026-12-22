"""HR, task distribution, daily meeting and CEO report (local, no paid calls)."""
from __future__ import annotations
from datetime import date, datetime, timedelta
from pathlib import Path
from core.audit import record
from core.storage import read_json, write_json

ROLES = {"writer": "كاتب", "artist": "رسام", "animator": "محرك", "editor": "مونتير"}

class Company:
    def __init__(self, root: Path):
        self.path = Path(root) / "company.json"
        self.reload()

    def reload(self):
        self.data = read_json(self.path, None) or {
            "employees": [{"name": f"وكيل {ar}", "role": r, "active": True} for r, ar in ROLES.items()],
            "tasks": [], "reports": [], "last_meeting": ""}
        self.data.setdefault("hiring", [])

    def save(self):
        write_json(self.path, self.data)

    def hire(self, name: str, role: str):
        name = name.strip()
        if not name or role not in ROLES:
            raise ValueError("اكتب اسماً ودوراً صحيحاً: " + " / ".join(ROLES))
        if any(e["name"] == name for e in self.data["employees"]):
            raise ValueError("الاسم موجود مسبقاً.")
        self.data["employees"].append({"name": name, "role": role, "active": True})
        self.distribute()
        record(self.path.parent, "hire", f"{name} ({role})")

    def deactivate(self, name: str):
        for e in self.data["employees"]:
            if e["name"] == name:
                e["active"] = False
                for t in self.data["tasks"]:
                    if t["owner"] == name and not t["done"]:
                        t["owner"] = None
                self.distribute()
                record(self.path.parent, "deactivate", name)
                return
        raise ValueError("الموظف غير موجود.")

    def add_task(self, title: str, role: str, today: date | None = None):
        if not title.strip() or role not in ROLES:
            raise ValueError("اكتب عنوان المهمة ودوراً صحيحاً.")
        number = len(self.data["tasks"]) + 1
        self.data["tasks"].append({"id": number, "title": title.strip(), "role": role,
                                   "owner": None, "done": False,
                                   "due": ((today or date.today()) + timedelta(days=2)).isoformat()})
        self.distribute()
        record(self.path.parent, "add_task", f"#{number} {title.strip()}")
        return number

    def complete(self, number: int, success: bool = True):
        for t in self.data["tasks"]:
            if t["id"] == number:
                if t["done"]:
                    raise ValueError("المهمة مغلقة مسبقاً.")
                t["done"], t["success"] = True, success
                t["closed"] = date.today().isoformat()
                self.save()
                record(self.path.parent, "complete", f"#{number} success={success}")
                return
        raise ValueError("المهمة غير موجودة.")

    def _load(self, name: str) -> int:
        return sum(t["owner"] == name and not t["done"] for t in self.data["tasks"])

    def distribute(self):
        """Give each unowned task to the least loaded active employee of its role."""
        for t in self.data["tasks"]:
            if t["done"] or t["owner"]:
                continue
            team = [e["name"] for e in self.data["employees"] if e["active"] and e["role"] == t["role"]]
            if team:
                t["owner"] = min(team, key=self._load)
        self.save()

    def dashboard(self) -> str:
        tasks = self.data["tasks"]
        lines = [f"الموظفون النشطون: {sum(e['active'] for e in self.data['employees'])}",
                 f"مهام مفتوحة: {sum(not t['done'] for t in tasks)} | منجزة: {sum(t['done'] and not t.get('cancelled') for t in tasks)}",
                 f"بلا مسؤول: {sum(not t['owner'] and not t['done'] for t in tasks)}"]
        lines += [f"- {e['name']} ({ROLES[e['role']]}): {self._load(e['name'])}"
                  for e in self.data["employees"] if e["active"]]
        lines += [f"#{t['id']} {t['title']} ← {t['owner'] or 'بلا مسؤول'}" for t in tasks if not t["done"]]
        return "\n".join(lines)

    def _overdue(self, task: dict, today: date) -> bool:
        return not task["done"] and task.get("due", "9999") < today.isoformat()

    def department_reports(self, today: date) -> str:
        lines = ["تقارير الأقسام:"]
        for role, label in ROLES.items():
            tasks = [t for t in self.data["tasks"] if t["role"] == role]
            lines.append(f"{label}: مفتوحة {sum(not t['done'] for t in tasks)}، "
                         f"ناجحة {sum(t['done'] and not t.get('cancelled') and t.get('success', True) for t in tasks)}، "
                         f"فاشلة {sum(not t.get('success', True) for t in tasks)}، "
                         f"متأخرة {sum(self._overdue(t, today) for t in tasks)}")
        return "\n".join(lines)

    def accountability(self, today: date) -> str:
        lines = ["المحاسبة:"]
        for e in self.data["employees"]:
            mine = [t for t in self.data["tasks"] if t["owner"] == e["name"]]
            late = sum(self._overdue(t, today) for t in mine)
            failed = sum(not t.get("success", True) for t in mine)
            if late or failed:
                lines.append(f"- {e['name']}: متأخرة {late}، فاشلة {failed} ← يحتاج متابعة")
        return "\n".join(lines if len(lines) > 1 else lines + ["لا ملاحظات."])

    def request_hires(self):
        """A shortage only creates a request; a person approves it."""
        for role in ROLES:
            team = sum(e["active"] and e["role"] == role for e in self.data["employees"])
            open_count = sum(not t["done"] and t["role"] == role for t in self.data["tasks"])
            short = team == 0 or open_count > 3 * team
            if short and role not in self.data["hiring"]:
                self.data["hiring"].append(role)
            elif not short and role in self.data["hiring"]:
                self.data["hiring"].remove(role)

    def approve_hire(self, name: str):
        if not self.data["hiring"]:
            raise ValueError("لا توجد طلبات توظيف.")
        self.hire(name, self.data["hiring"][0])
        self.request_hires()
        self.save()

    def daily_meeting(self, now: datetime) -> str:
        today = now.date()
        for role, label in ROLES.items():
            if not any(t["role"] == role and not t["done"] for t in self.data["tasks"]):
                self.add_task(f"المهمة اليومية لقسم {label}", role, today)
        self.distribute()
        self.request_hires()
        needed = "، ".join(ROLES[r] for r in self.data["hiring"]) or "لا يوجد"
        report = "\n".join([f"تقرير اجتماع {today.isoformat()}", self.department_reports(today),
                            self.accountability(today), f"طلبات توظيف: {needed}", self.dashboard()])
        self.data["reports"] = (self.data["reports"] + [report])[-60:]
        self.data["last_meeting"] = today.isoformat()
        self.save()
        return report
