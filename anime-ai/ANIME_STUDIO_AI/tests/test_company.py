import tempfile, time, unittest, zipfile
from datetime import datetime, timedelta
from pathlib import Path
from core.backup import create_backup, restore_backup
from core.company import Company
from core.scheduler import run_due

class CompanyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "production"
        self.c = Company(self.root)
    def tearDown(self):
        self.tmp.cleanup()

    def test_distribution_balances_and_reassigns(self):
        self.c.hire("ليلى", "writer")
        for i in range(4):
            self.c.add_task(f"t{i}", "writer")
        self.assertEqual(self.c._load("ليلى"), 2)
        self.c.deactivate("ليلى")
        self.assertEqual(self.c._load("وكيل كاتب"), 4)

    def test_scheduler_once_a_day_and_persists(self):
        day = datetime(2026, 12, 22, 10)
        self.assertIsNone(run_due(self.c, day.replace(hour=8)))
        self.assertIsNotNone(run_due(self.c, day))
        self.assertIsNone(run_due(Company(self.root), day))
        self.assertIsNotNone(run_due(self.c, day + timedelta(days=1)))

    def test_scheduler_real_clock_loop(self):
        results = []
        for _ in range(3):
            results.append(run_due(self.c, hour=0))
            time.sleep(1)
        self.assertEqual(sum(r is not None for r in results), 1)

    def test_backup_restore_roundtrip(self):
        self.c.add_task("مهمة", "editor")
        before = self.c.path.read_bytes()
        archive = create_backup(self.root, Path(self.tmp.name) / "b")
        self.c.path.write_text("broken")
        restore_backup(archive, self.root)
        self.assertEqual(self.c.path.read_bytes(), before)

    def test_corrupt_backup_keeps_current_data(self):
        self.c.save()
        bad = Path(self.tmp.name) / "bad.zip"
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("company.json", "x")
            z.writestr("manifest.json", '{"company.json": "0"}')
        before = self.c.path.read_bytes()
        with self.assertRaises(ValueError):
            restore_backup(bad, self.root)
        self.assertEqual(self.c.path.read_bytes(), before)
