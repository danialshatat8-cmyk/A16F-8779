"""SIMULATED vision model and Wan; frames, reference store and video files are real."""
import json, subprocess, tempfile, unittest
from decimal import Decimal
from pathlib import Path
from PIL import Image
from core.consistency import check_episode, redo_shot
from core.media import is_valid_clip
from core.pipeline import create_episode
from core.refs import RefStore

class Vision:
    def __init__(self, reply): self.reply = reply
    def ask(self, system, content):
        assert len(content) == 4
        return self.reply

class Wan:
    def submit(self, payload): return "t"
    def wait(self, task): return {"task_status": "SUCCEEDED", "video_url": "u"}
    def download(self, url, path):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=s=320x180:d=2",
                        "-pix_fmt", "yuv420p", str(path)], check=True)

class ConsistencyTests(unittest.TestCase):
    def test_flags_drift_and_redoes_with_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = {"title": "t", "summary": "s", "characters": [{"name": "Sami", "look": "x"}], "locations": [{"name": "Sea", "look": "y"}],
                      "shots": [{"seconds": 2, "visual": "v", "characters": ["Sami"], "location": "Sea"}]}
            episode = create_episode("i", 1, root, script=script).parent
            Image.new("RGB", (64, 64), "red").save(root / "r.png")
            refs = RefStore(root)
            refs.add("characters", "Sami", root / "r.png")
            refs.add("locations", "Sea", root / "r.png")
            refs.approve()
            drift = check_episode(Vision('{"visible":true,"score":30}'), episode)
            self.assertEqual(drift[0]["status"], "drift")
            self.assertEqual(check_episode(Vision("?"), episode)[0]["status"], "unchecked")
            for _ in range(2):
                redo_shot(Wan(), episode, 1, Decimal("5"))
            self.assertTrue(is_valid_clip(episode / "episode.mp4", 2))
            with self.assertRaises(RuntimeError):
                redo_shot(Wan(), episode, 1, Decimal("5"))
