"""SIMULATED model and image engine; design reuse and the reference store are real."""
import json, tempfile, unittest
from pathlib import Path
from PIL import Image
from core.design import FIELDS, design, render_comfy
from core.refs import RefStore

SCRIPT = {"summary": "s", "characters": [{"name": "Sami", "look": "boy"}],
          "locations": [{"name": "Sea", "look": "blue"}], "shots": []}

class Model:
    calls = 0
    def ask(self, system, user):
        self.calls += 1
        return json.dumps({k: [{"name": SCRIPT[k][0]["name"], **{f: "x" for f in FIELDS[k]}}] for k in FIELDS})

class Comfy:
    def generate(self, workflow, folder, prompt, seed):
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{seed}.png"
        Image.new("RGB", (64, 64), "red").save(path)
        return [path]

class DesignTests(unittest.TestCase):
    def test_design_reused_and_images_need_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            model, root = Model(), Path(tmp)
            first = design(model, SCRIPT, root)
            self.assertIn("hair: x", first["characters"][0]["look"])
            self.assertEqual(design(model, SCRIPT, root), first)
            self.assertEqual(model.calls, 1)
            store = RefStore(root)
            self.assertEqual(render_comfy(Comfy(), {}, store, first), ["Sami", "Sea"])
            self.assertFalse(store.data["characters"]["Sami"]["approved"])
            self.assertEqual(render_comfy(Comfy(), {}, store, first), [])
