"""REAL FFmpeg end-to-end. The image "engine" is a local stand-in, not ComfyUI."""
import json, subprocess, tempfile, unittest
from pathlib import Path
from PIL import Image
import cli
from core.export import finish
from core.media import is_valid_clip
from core.pipeline import create_episode

def streams(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return sorted(s["codec_type"] for s in json.loads(out)["streams"])

class EndToEndTests(unittest.TestCase):
    def test_cli_exports_video_audio_subtitles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            music = root / "m.wav"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=1", str(music)], check=True)
            script = {"title": "t", "summary": "s", "characters": [{"name": "Sami", "look": "x"}],
                      "shots": [{"seconds": 2, "visual": "v", "characters": ["Sami"], "dialogue": "مرحبا"}] * 2}
            (root / "s.json").write_text(json.dumps(script), encoding="utf-8")
            final = cli.main(["بحر", "--script", str(root / "s.json"), "--output", str(root / "o"), "--music", str(music)])
            self.assertTrue(is_valid_clip(final, 4))
            self.assertEqual(streams(final), ["audio", "subtitle", "video"])

    def test_music_keeps_clip_audio_and_scales(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video, music = root / "v.mp4", root / "m.wav"
            run = lambda *a: subprocess.run(["ffmpeg", *a], capture_output=True, text=True, check=True)
            run("-f", "lavfi", "-i", "color=s=640x360:d=2", "-f", "lavfi", "-i", "sine=d=2", "-shortest", str(video))
            run("-f", "lavfi", "-i", "sine=f=900:d=1", str(music))
            out = finish(video, [{"seconds": 2}], root / "o.mp4", music, volume=0, height=480)
            level = run("-i", str(out), "-af", "volumedetect", "-f", "null", "-").stderr
            self.assertGreater(float(level.split("mean_volume:")[1].split()[0]), -40)

    def test_wan_needs_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "s.json"
            script.write_text(json.dumps({"title": "t", "summary": "s", "characters": [],
                "shots": [{"seconds": 2, "visual": "v", "characters": []}]}))
            with self.assertRaises(SystemExit):
                cli.main(["x", "--wan", "--script", str(script), "--budget", "1", "--output", tmp + "/o"])
            self.assertFalse(Path(tmp, "o").exists())

    def test_images_become_shots(self):
        with tempfile.TemporaryDirectory() as tmp:
            def images(prompt, folder, seed):
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / f"{seed}.png"
                Image.new("RGB", (640, 360), "navy").save(target)
                return target
            video = create_episode("بحر", 2, Path(tmp), images=images)
            self.assertTrue(is_valid_clip(video, 6))
