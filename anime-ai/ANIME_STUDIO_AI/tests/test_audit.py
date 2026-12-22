import tempfile, unittest
from pathlib import Path
from core import arabic
from core.audit import recent
from core.backup import create_backup, restore_backup
from core.company import Company

class AuditTests(unittest.TestCase):
    def test_log_survives_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "production"
            c = Company(root)
            c.save()
            archive = create_backup(root, Path(tmp) / "b")
            c.hire("نور", "writer")
            restore_backup(archive, root)
            self.assertEqual(recent(root)[0][1], "hire")

    @unittest.skipIf(arabic.reshape is None, "arabic libraries not installed")
    def test_shaping(self):
        self.assertNotEqual(arabic.shape("سلام"), "سلام")
