"""SIMULATED speech engine (sine tones); audio placement and muxing use real FFmpeg."""
import json, subprocess, tempfile, unittest
from pathlib import Path
from core.media import is_valid_clip
from core.pipeline import create_episode
from core.voice import dub

class Speech:
    model, calls, length = "m", 0, 1.0
    def speak(self, text, voice):
        self.calls += 1
        return subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=d={self.length}",
                               "-f", "wav", "-"], capture_output=True, check=True).stdout

class VoiceTests(unittest.TestCase):
    def test_voices_persist_cache_timing_and_length_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = {"title": "t", "summary": "s",
                      "characters": [{"name": n, "look": "x"} for n in ("A", "B")],
                      "shots": [{"seconds": 2, "visual": "v", "characters": [n], "dialogue": "مرحبا " + n}
                                for n in ("A", "B")]}
            episode = create_episode("i", 2, Path(tmp), script=script).parent
            speech = Speech()
            out = dub(speech, episode, ["one", "two"])
            dub(speech, episode, [])
            self.assertEqual(speech.calls, 2)
            self.assertTrue(is_valid_clip(out, 4))
            self.assertEqual(json.loads((Path(tmp) / "voices.json").read_text()), {"A": "one", "B": "two"})
            second = subprocess.run(["ffmpeg", "-ss", "2.1", "-t", "0.5", "-i", str(out), "-af",
                                     "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
            self.assertGreater(float(second.split("mean_volume:")[1].split()[0]), -40)
            speech.model, speech.length = "other", 4.0
            with self.assertRaises(ValueError):
                dub(speech, episode, [])
