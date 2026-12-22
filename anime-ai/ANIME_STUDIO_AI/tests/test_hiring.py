"""SIMULATED model; policy, hiring, payroll limits and probation are real."""
import tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
from core import hiring
from core.company import Company

class Model:
    def __init__(self, score): self.replies = ['{"name":"نور","instructions":"اكتب بإيجاز"}', "عينة", f'{{"score":{score}}}']
    def ask(self, system, user): return self.replies.pop(0)

class HiringTests(unittest.TestCase):
    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            c, today = Company(Path(tmp) / "p"), date.today()
            c.data["hiring"] = ["writer"]
            count = len(c.data["employees"])
            self.assertIn("ينتظر", hiring.decide(c, "writer", hiring.screen(Model(90), "writer"), today))
            self.assertEqual((len(c.data["employees"]), hiring.needs(c, today)), (count, []))
            hiring.approve(c, today)
            self.assertEqual(len(c.data["employees"]), count + 1)
            self.assertIn("probation_until", c.data["employees"][-1])
            c.data["evaluations"] = [{"date": "x", "scores": {"نور": 40}}]
            self.assertIn("القرار لك", hiring.check_probation(c, today + timedelta(days=14))[0])
            self.assertTrue(c.data["employees"][-1]["active"])

    def test_auto_respects_budget_and_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            c, today = Company(Path(tmp) / "p"), date.today()
            c.data["hiring"] = ["writer"]
            hiring.set_auto(c, True, "100")
            self.assertIn("ميزانية", hiring.decide(c, "writer", hiring.screen(Model(90), "writer"), today))
            self.assertIn("مرفوض", hiring.decide(c, "writer", hiring.screen(Model(10), "writer"), today))
            hiring.set_auto(c, True, "0")
            c.data["candidates"] = []
            self.assertIn("تلقائياً", hiring.decide(c, "writer", hiring.screen(Model(90), "writer"), today))
            self.assertEqual(c.data["hiring"], [])
