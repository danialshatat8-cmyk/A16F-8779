"""Desktop command line: demo or local ComfyUI -> finished MP4."""
from __future__ import annotations
import argparse, json
from decimal import Decimal
from pathlib import Path
from core.budget import PRICES, estimate_video
from core.engines import ComfyUI
from core.wan import WanClient
from core.validation import validate_script
from core.export import finish
from core.pipeline import create_episode
from core.storage import read_json

def main(argv=None) -> Path:
    p = argparse.ArgumentParser()
    p.add_argument("idea")
    p.add_argument("--shots", type=int, default=4)
    p.add_argument("--script", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--music", type=Path)
    p.add_argument("--workflow", type=Path, help="ComfyUI API-format JSON; omit for demo")
    p.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    p.add_argument("--height", type=int, choices=(480, 720, 1080), help="export height")
    p.add_argument("--wan", action="store_true", help="paid video via Wan 3.0 (keys from env)")
    p.add_argument("--resolution", choices=tuple(PRICES), default="720P")
    p.add_argument("--budget", type=Decimal, help="hard cap in USD per episode")
    p.add_argument("--yes", action="store_true", help="approve paid requests")
    a = p.parse_args(argv)
    if a.wan and a.workflow:
        p.error("اختر --wan أو --workflow")
    if a.wan and (not a.script or a.budget is None):
        p.error("--wan يتطلب --script و --budget")
    if not 1 <= a.shots <= 30:
        p.error("shots: 1-30")
    if a.music and not a.music.is_file():
        p.error("ملف الموسيقى غير موجود")
    output = a.output or Path("production" if a.wan else "production_comfy" if a.workflow else "production_demo")
    images = None
    if a.workflow:
        workflow = json.loads(a.workflow.read_text(encoding="utf-8"))
        comfy = ComfyUI(a.comfy_url)
        if not comfy.available():
            p.error("ComfyUI غير متاح على " + a.comfy_url)
        images = lambda prompt, folder, seed: comfy.generate(workflow, folder, prompt, seed)[0]
    script = read_json(a.script) if a.script else None
    client = None
    if a.wan:
        validate_script(script)
        once, worst = estimate_video(script["shots"], a.resolution)
        print(f"التكلفة التقديرية: {once}$ (الأقصى {worst}$)، السقف {a.budget}$")
        if not a.yes:
            p.error("لم يُرسل أي طلب. أضف --yes للموافقة.")
        client = WanClient()
    video = create_episode(a.idea, a.shots, output, script=script, images=images,
                           client=client, resolution=a.resolution, budget=a.budget)
    used = read_json(video.parent / "script.json")
    result = finish(video, used["shots"], video.with_name("final.mp4"), a.music, height=a.height)
    print(result)
    return result

if __name__ == "__main__":
    main()
