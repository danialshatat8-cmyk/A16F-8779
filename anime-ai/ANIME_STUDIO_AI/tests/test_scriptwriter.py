"""SIMULATED model; validation and the FFmpeg demo episode are real."""
import json, tempfile, unittest
from pathlib import Path
from core.media import is_valid_clip
from core.pipeline import create_episode
from core.scriptwriter import write_script

GOOD = {"title": "t", "summary": "s", "characters": [{"name": "Sami", "look": "boy"}],
        "locations": [{"name": "المدينة", "look": "city"}],
        "shots": [{"seconds": 2, "visual": "v", "characters": ["Sami"], "location": "المدينة", "dialogue": "مرحبا"}]}

class Model:
    def __init__(self, *replies): self.replies = list(replies)
    def ask(self, system, user): return self.replies.pop(0)

class ScriptWriterTests(unittest.TestCase):
    def test_repair_then_produce(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = write_script(Model("لا", json.dumps(GOOD)), "بحر", 1, Path(tmp))
            video = create_episode("بحر", 1, Path(tmp), script=script)
            self.assertTrue(is_valid_clip(video, 2))

    def test_invalid_twice_fails(self):
        bad = json.dumps({**GOOD, "locations": []})
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            write_script(Model(bad, bad), "بحر", 1, Path(tmp))
