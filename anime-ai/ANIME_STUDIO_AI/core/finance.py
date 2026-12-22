"""Operating books: salaries, monthly caps, expenses, income. Records only; moves no money."""
from __future__ import annotations
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from core.audit import record
from core.budget import BudgetExceeded
from core.storage import read_json, write_json

CATEGORIES = {"salaries": "الرواتب", "production": "الإنتاج", "ai": "نماذج AI", "other": "أخرى"}

def money(value) -> Decimal:
    try:
        amount = Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise ValueError("مبلغ غير صالح.") from exc
    if not amount.is_finite() or amount <= 0 or amount != amount.quantize(Decimal("0.01")):
        raise ValueError("المبلغ يجب أن يكون موجباً وبمنزلتين كحد أقصى.")
    return amount

class Finance:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.path = self.root / "finance.json"
        self.data = read_json(self.path, None) or {"salaries": {}, "budgets": {}, "entries": []}

    def _save(self, action: str, detail: str):
        write_json(self.path, self.data)
        record(self.root, "finance_" + action, detail)

    def set_salary(self, name: str, amount):
        staff = read_json(self.root / "company.json", {"employees": []})["employees"]
        if not any(e["name"] == name for e in staff):
            raise ValueError("الموظف غير موجود (احفظ بيانات الشركة أولاً).")
        self.data["salaries"][name] = str(money(amount))
        self._save("salary", f"{name}={amount}")

    def set_budget(self, category: str, amount):
        self._check(category)
        self.data["budgets"][category] = str(money(amount))
        self._save("budget", f"{category}={amount}")

    def _check(self, category):
        if category not in CATEGORIES:
            raise ValueError("البند: " + " / ".join(CATEGORIES))

    def production_costs(self, month: str = "") -> Decimal:
        """Committed Wan/reference costs from the production ledgers."""
        return sum((Decimal(e["usd"]) for f in self.root.rglob("*ledger*.json")
                    for e in read_json(f, []) if e.get("at", "").startswith(month)), Decimal(0))

    def spent(self, category: str, month: str) -> Decimal:
        total = sum((Decimal(e["usd"]) for e in self.data["entries"]
                     if e["category"] == category and e["month"] == month), Decimal(0))
        return total + (self.production_costs(month) if category == "production" else 0)

    def remaining(self, category: str, month: str) -> Decimal | None:
        cap = self.data["budgets"].get(category)
        return None if cap is None else Decimal(cap) - self.spent(category, month)

    def _add(self, category: str, amount: Decimal, note: str, today: date, **extra):
        month = today.strftime("%Y-%m")
        left = self.remaining(category, month) if category != "income" else None
        if left is not None and amount > left:
            raise BudgetExceeded(f"يتجاوز ميزانية {CATEGORIES[category]}: المتبقي {left}$")
        number = len(self.data["entries"]) + 1
        self.data["entries"].append({"id": number, "month": month, "category": category,
                                     "usd": str(amount), "note": note[:200], **extra})
        self._save("entry", f"#{number} {category} {amount}")
        return number

    def expense(self, category: str, amount, note: str = "", today: date | None = None):
        self._check(category)
        return self._add(category, money(amount), note, today or date.today())

    def income(self, amount, note: str = "", today: date | None = None):
        return self._add("income", money(amount), note, today or date.today())

    def reverse(self, number: int):
        """Corrections are new negative entries; nothing is erased."""
        entry = next((e for e in self.data["entries"] if e["id"] == number), None)
        if not entry or "reverses" in entry or any(e.get("reverses") == number for e in self.data["entries"]):
            raise ValueError("لا يمكن عكس هذا القيد.")
        self.data["entries"].append({**entry, "id": len(self.data["entries"]) + 1,
                                     "usd": str(-Decimal(entry["usd"])), "reverses": number})
        self._save("reverse", f"#{number}")

    def payroll_due(self) -> Decimal:
        staff = read_json(self.root / "company.json", {"employees": []})["employees"]
        return sum((Decimal(self.data["salaries"].get(e["name"], "0"))
                    for e in staff if e["active"]), Decimal(0))

    def pay_salaries(self, approved: bool, today: date | None = None) -> str:
        today = today or date.today()
        month, total = today.strftime("%Y-%m"), self.payroll_due()
        reversed_ids = {e.get("reverses") for e in self.data["entries"]}
        if any(e.get("payroll") == month and e["id"] not in reversed_ids and "reverses" not in e
               for e in self.data["entries"]):
            raise ValueError("رواتب هذا الشهر مسجلة مسبقاً.")
        if total <= 0:
            raise ValueError("لا توجد رواتب محددة.")
        if not approved:
            return f"رواتب {month}: {total}$. تحتاج موافقتك."
        self._add("salaries", total, "رواتب", today, payroll=month)
        return f"سُجلت رواتب {month}: {total}$"

    def report(self, today: date | None = None) -> str:
        month = (today or date.today()).strftime("%Y-%m")
        lines, total = [f"التقرير المالي {month} (دولار)"], Decimal(0)
        for key, label in CATEGORIES.items():
            spent, cap = self.spent(key, month), self.data["budgets"].get(key)
            total += spent
            warning = " ⚠" if cap and spent >= Decimal(cap) * Decimal("0.8") else ""
            lines.append(f"{label}: {spent} / {cap or 'بلا سقف'}{warning}")
        income = self.spent("income", month)
        lines += [f"المصروفات: {total} | الإيرادات: {income} | الصافي: {income - total}",
                  f"تكاليف إنتاج قديمة بلا تاريخ: {self.production_costs() - self.production_costs('20')}"]
        return "\n".join(lines)
