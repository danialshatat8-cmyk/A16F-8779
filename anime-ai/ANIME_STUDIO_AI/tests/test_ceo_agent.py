"""SIMULATED model replies; the actions run on real company data."""
import tempfile, unittest
from pathlib import Path
from core import ceo_agent
from core.company import Company

class CeoAgentTests(unittest.TestCase):
    def test_executes_rejects_and_undoes(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = Company(Path(tmp) / "p")
            c.hire("ليلى", "writer")
            c.add_task("a", "writer")
            owner = c.data["tasks"][0]["owner"]
            other = "ليلى" if owner != "ليلى" else "وكيل كاتب"
            reply = ('```json\n{"actions":[{"type":"add_task","title":"b","role":"editor"},'
                     f'{{"type":"reassign","task_id":1,"employee":"{other}"}},'
                     '{"type":"request_hire","role":"artist"},{"type":"delete_all"},'
                     '{"type":"add_task","title":"a","role":"writer"}]}\n```')
            staff = len(c.data["employees"])
            result = ceo_agent.apply(c, ceo_agent.parse(reply))
            self.assertEqual((result.count("✓"), result.count("✗")), (3, 2))
            self.assertEqual((c.data["tasks"][0]["owner"], len(c.data["employees"])), (other, staff))
            ceo_agent.undo(c)
            self.assertEqual((c.data["tasks"][0]["owner"], c.data["hiring"]), (owner, []))
            self.assertTrue(c.data["tasks"][1]["cancelled"])

    def test_bad_reply_does_nothing(self):
        with self.assertRaises(ValueError):
            ceo_agent.parse("سأفعل ذلك")
