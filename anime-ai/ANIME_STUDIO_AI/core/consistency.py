"""Compare each shot with the approved character image; redo only what a person chooses."""
from __future__ import annotations
import argparse, base64, json, os, subprocess, tempfile
from decimal import Decimal
from pathlib import Path
from core.audit import record
from core.engines import ChatModel
from core.media import _tool, concat
from core.pipeline import _ledger, shot_prompt
from core.refs import RefStore
from core.storage import load_bible, read_json, write_json
from core.wan import WanClient, generate_shot, make_payload

THRESHOLD, MAX_REDOS = 75, 2
SYSTEM = ('الصورة الأولى مرجع الشخصية والبقية إطارات من لقطة. قارن الوجه والشعر والملابس والألوان فقط. '
          'أعد JSON: {"visible": true/false, "score": 0-100, "differences": ".."}')

def _image(path: Path) -> dict:
    data = base64.b64encode(path.read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + data}}

def frames(clip: Path, seconds: float, folder: Path) -> list[Path]:
    result = []
    for i, part in enumerate((0.1, 0.5, 0.9)):
        target = folder / f"{i}.jpg"
        subprocess.run([_tool("ffmpeg"), "-y", "-loglevel", "error", "-ss", str(seconds * part),
                        "-i", str(clip), "-frames:v", "1", "-vf", "scale=512:-2", str(target)], check=True)
        result.append(target)
    return result

def check_episode(model, episode: Path) -> list[dict]:
    """status: ok / drift / absent / unchecked. A failed check never counts as ok."""
    episode = Path(episode)
    store = RefStore(episode.parent)
    rows = []
    for index, shot in enumerate(read_json(episode / "script.json")["shots"], 1):
        for name in shot["characters"]:
            row = {"shot": index, "character": name, "status": "unchecked", "note": ""}
            rows.append(row)
            try:
                item = store.data["characters"].get(name)
                if not item or not item["approved"]:
                    raise ValueError("لا توجد صورة مرجعية معتمدة")
                with tempfile.TemporaryDirectory() as tmp:
                    images = frames(episode / f"shot_{index:03d}.mp4", shot["seconds"], Path(tmp))
                    content = [_image(store.root / item["file"]), *map(_image, images)]
                    reply = model.ask(SYSTEM, content)
                data = json.loads(reply[reply.find("{"): reply.rfind("}") + 1])
                score = data["score"]
                if type(score) is not int or not 0 <= score <= 100 or type(data["visible"]) is not bool:
                    raise ValueError("رد غير صالح")
                row["status"] = "absent" if not data["visible"] else "ok" if score >= THRESHOLD else "drift"
                row.update(score=score, note=str(data.get("differences", ""))[:200])
            except Exception as exc:
                row["note"] = str(exc)[:200]
    write_json(episode / "consistency.json", rows)
    return rows

def redo_shot(client, episode: Path, index: int, budget: Decimal, resolution: str = "720P") -> Path:
    """Paid. Keeps the rejected clip and rebuilds episode.mp4."""
    episode = Path(episode)
    output = episode.parent
    shots = read_json(episode / "script.json")["shots"]
    if not 1 <= index <= len(shots):
        raise ValueError("رقم لقطة غير صحيح.")
    shot, clip = shots[index - 1], episode / f"shot_{index:03d}.mp4"
    rejected = episode / "rejected"
    rejected.mkdir(exist_ok=True)
    count = len(list(rejected.glob(f"{clip.stem}_*.mp4")))
    refs = RefStore(output)
    refs.check({"shots": [shot]})
    media, notes = refs.for_shot(shot)
    prompt = shot_prompt(shot, load_bible(output / "bible.json"), paid=True)
    payload = make_payload(f"{notes} {prompt}", shot["seconds"], resolution, media)
    if clip.exists():  # a missing clip means an interrupted redo: just resume it
        if count >= MAX_REDOS:
            raise RuntimeError("أعيدت اللقطة مرتين. عدّل الوصف أو الصورة المرجعية.")
        clip.replace(rejected / f"{clip.stem}_{count + 1}.mp4")
    generate_shot(client, payload, clip, _ledger(output, episode, budget))
    concat([episode / f"shot_{i:03d}.mp4" for i in range(1, len(shots) + 1)], episode / "episode.mp4")
    if (episode / "final.mp4").exists():  # outdated now
        (episode / "final.mp4").replace(rejected / "final_old.mp4")
    record(output, "redo_shot", f"{episode.name} #{index}")
    return episode / "episode.mp4"

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("episode", type=Path)
    p.add_argument("--url", help="vision model, OpenAI-compatible")
    p.add_argument("--model")
    p.add_argument("--redo", type=int, help="shot number (paid)")
    p.add_argument("--budget", type=Decimal)
    p.add_argument("--resolution", default="720P")
    p.add_argument("--yes", action="store_true")
    a = p.parse_args()
    if a.redo:
        if a.budget is None or not a.yes:
            p.error("إعادة التوليد مدفوعة: أضف --budget و --yes")
        print(redo_shot(WanClient(), a.episode, a.redo, a.budget, a.resolution))
    elif a.url and a.model:
        for row in check_episode(ChatModel(a.url, a.model, os.getenv("AI_API_KEY", "")), a.episode):
            print(row["shot"], row["character"], row["status"], row.get("score", ""), row["note"])
    else:
        p.error("حدد --url و --model للفحص، أو --redo")
