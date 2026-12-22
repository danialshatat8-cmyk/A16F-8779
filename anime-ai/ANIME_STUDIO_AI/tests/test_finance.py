import tempfile, unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from core.budget import BudgetExceeded, Ledger
from core.company import Company
from core.finance import Finance
from core.pipeline import _ledger

class FinanceTests(unittest.TestCase):
    def test_payroll_caps_reversal_and_production(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, today = Path(tmp) / "p", date.today()
            c = Company(root); c.save()
            f = Finance(root)
            f.set_salary("وكيل كاتب", "100")
            f.set_budget("salaries", "150")
            f.pay_salaries(False)
            self.assertEqual(f.data["entries"], [])
            f.pay_salaries(True)
            with self.assertRaises(ValueError):
                f.pay_salaries(True)
            with self.assertRaises(BudgetExceeded):
                f.expense("salaries", "60")
            f.reverse(1)
            f.pay_salaries(True)
            self.assertEqual(Finance(root).spent("salaries", today.strftime("%Y-%m")), Decimal("100"))
            f.set_budget("production", "1")
            Ledger(root / "episode_01" / "ledger.json", Decimal("5")).charge("shot", Decimal("0.8"))
            with self.assertRaises(BudgetExceeded):
                _ledger(root, root / "episode_02", Decimal("5")).charge("shot", Decimal("0.5"))
