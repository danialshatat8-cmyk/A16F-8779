"""SIMULATED model; queues, handoff, memory and files are real."""
import tempfile, unittest
from pathlib import Path
from core.departments import CHAIN, Departments

class Model:
    def __init__(self, fail_on=""):
        self.fail_on, self.prompts = fail_on, []
    def ask(self, system, user):
        self.prompts.append(user)
        if self.fail_on and self.fail_on in system:
            raise RuntimeError("down")
        return "PASS\nنص"

class DepartmentTests(unittest.TestCase):
    def test_chain_failure_resume_and_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Departments(Path(tmp))
            job = d.start("بحر")
            d.run(Model(fail_on=CHAIN["voice"][0]))
            self.assertEqual(d.data["jobs"][0]["at"], "voice")
            again = Departments(Path(tmp))
            model = Model()
            again.run(model)
            self.assertEqual(len(model.prompts), 5)
            self.assertEqual(len(list((Path(tmp) / "deliverables" / job).glob("*.md"))), len(CHAIN))
            again.start("جبل")
            again.run(model, max_calls=1)
            self.assertIn("ذاكرتك", model.prompts[-1])
