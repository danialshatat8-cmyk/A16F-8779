import tempfile, unittest
from datetime import datetime
from pathlib import Path
from core.company import Company
from tools.safe_update import safe_update

class ManagementTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()

    def test_meeting_reports_accountability_and_hiring(self):
        c = Company(self.root)
        for i in range(4):
            c.add_task(f"t{i}", "writer", datetime(2026, 12, 1).date())
        report = c.daily_meeting(datetime(2026, 12, 22, 9))
        self.assertIn("يحتاج متابعة", report)
        self.assertEqual(c.data["hiring"], ["writer"])
        self.assertEqual(len(c.data["tasks"]), 7)
        c.approve_hire("نور")
        self.assertEqual(c.data["hiring"], [])

    def test_update_rejected_accepted_and_rolled_back(self):
        project, candidate = self.root / "p", self.root / "c"
        project.mkdir(); candidate.mkdir()
        (project / "a.py").write_text("old")
        (candidate / "a.py").write_text("new")
        self.assertFalse(safe_update(project, candidate, lambda p: False))
        self.assertFalse(safe_update(project, candidate, lambda p: p != project))
        self.assertEqual((project / "a.py").read_text(), "old")
        self.assertTrue(safe_update(project, candidate, lambda p: True))
        self.assertEqual((project / "a.py").read_text(), "new")
