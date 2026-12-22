"""Character voices: one persistent voice per character, lines placed on their shots."""
from __future__ import annotations
import argparse, hashlib, os, subprocess
from pathlib import Path
from core.engines import ChatModel, EngineError, _http
from core.export import finish
from core.media import _tool
from core.storage import read_json, write_json

MAX_SPEEDUP = 1.25

class TTS:
    """OpenAI-compatible POST {base}/audio/speech returning audio bytes."""
    def __init__(self, base_url: str, model: str, key: str = ""):
        checked = ChatModel(base_url, model, key)  # same https and model checks
        self.url, self.model, self.key = base_url.rstrip("/") + "/audio/speech", checked.model, key

    def speak(self, text: str, voice: str) -> bytes:
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        return _http(self.url, {"model": self.model, "voice": voice, "input": text,
                                "response_format": "wav"}, headers, 120)

def assign_voices(output: Path, names: list[str], available: list[str]) -> dict:
    """Saved choices never change between episodes. Edit voices.json to override."""
    path = Path(output) / "voices.json"
    voices = read_json(path, {})
    for name in names:
        if name not in voices:
            if not available:
                raise ValueError("حدد قائمة الأصوات --voices")
            used = list(voices.values())
            voices[name] = min(available, key=used.count)
    write_json(path, voices)
    return voices

def duration(path: Path) -> float:
    out = subprocess.run([_tool("ffprobe"), "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError as exc:
        raise EngineError(f"ملف صوت غير صالح: {path.name}") from exc

def dub(tts, episode: Path, available: list[str]) -> Path:
    """Write dubbed.mp4; its dialogue track replaces the clips' own audio."""
    episode = Path(episode)
    shots = read_json(episode / "script.json")["shots"]
    speakers = [s.get("speaker") or (s["characters"] or ["الراوي"])[0] for s in shots]
    voices = assign_voices(episode.parent, speakers, available)
    cache = episode / "voices"
    cache.mkdir(exist_ok=True)
    start, lines, too_long = 0.0, [], []
    for number, (shot, who) in enumerate(zip(shots, speakers), 1):
        text, seconds = shot.get("dialogue", "").strip(), shot["seconds"]
        if text.strip(". "):
            key = hashlib.sha256(f"{tts.model}|{voices[who]}|{text}".encode()).hexdigest()[:16]
            audio = cache / f"{key}.wav"
            if not audio.exists():  # never pay twice for the same line
                partial = audio.with_suffix(".part")
                partial.write_bytes(tts.speak(text, voices[who]))
                duration(partial)
                partial.replace(audio)
            length = duration(audio)
            if length > seconds * MAX_SPEEDUP:
                too_long.append(f"اللقطة {number}: {length:.1f}ث في {seconds}ث")
            lines.append((audio, start, max(1.0, length / seconds)))
        start += seconds
    if too_long:
        raise ValueError("حوار أطول من لقطته، اختصره: " + "، ".join(too_long))
    if not lines:
        raise ValueError("لا يوجد حوار في السيناريو.")
    command = [_tool("ffmpeg"), "-y", "-loglevel", "error", "-i", str(episode / "episode.mp4")]
    chains = []
    for i, (audio, at, speed) in enumerate(lines, 1):
        command += ["-i", str(audio)]
        chains.append(f"[{i}:a]atempo={speed:.4f},aresample=48000,adelay={round(at * 1000)}:all=1[l{i}]")
    mixed = "".join(f"[l{i}]" for i in range(1, len(lines) + 1))
    chains.append(f"{mixed}amix=inputs={len(lines)}:duration=longest:normalize=0,apad[a]")
    out, partial = episode / "dubbed.mp4", episode / "dubbed.part.mp4"
    subprocess.run(command + ["-filter_complex", ";".join(chains), "-map", "0:v:0", "-map", "[a]",
                              "-c:v", "copy", "-c:a", "aac", "-t", str(start), str(partial)], check=True)
    partial.replace(out)
    return out

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("episode", type=Path)
    p.add_argument("--url", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--voices", default="", help="comma-separated provider voice names")
    p.add_argument("--music", type=Path)
    p.add_argument("--yes", action="store_true", help="approve possibly paid requests")
    a = p.parse_args()
    if not a.yes:
        p.error("قد تكون الطلبات مدفوعة: أضف --yes")
    video = dub(TTS(a.url, a.model, os.getenv("AI_API_KEY", "")), a.episode,
                [v.strip() for v in a.voices.split(",") if v.strip()])
    print(finish(video, read_json(a.episode / "script.json")["shots"], a.episode / "final.mp4", a.music))
