"""Employee scoring is real; the reviewing model is SIMULATED."""
import tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
from core.company import Company
from core.departments import Departments
from core.evaluation import evaluate_employees, evaluate_if_due, review_agents

class Model:
    def __init__(self, reply): self.reply = reply
    def ask(self, system, user): return self.reply

class EvaluationTests(unittest.TestCase):
    def test_employee_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            c, today = Company(Path(tmp) / "p"), date.today()
            c.complete(c.add_task("a", "writer"))
            c.complete(c.add_task("b", "writer"), False)
            self.assertIn("65/100", evaluate_employees(c, today))
            self.assertIsNone(evaluate_if_due(c, today + timedelta(days=6)))
            self.assertIsNotNone(evaluate_if_due(c, today + timedelta(days=7)))

    def test_agent_feedback_loop(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Departments(Path(tmp))
            d.start("بحر")
            d.run(Model("نص"), max_calls=1)
            review_agents(d, Model('{"score": 60, "note": "اختصر"}'))
            self.assertEqual(d.agent("story")["scores"], [60])
            self.assertIn("اختصر", d._prompt({"idea": "x", "outputs": {}}, "story"))
            self.assertIn("لا توجد", review_agents(d, Model("")))
