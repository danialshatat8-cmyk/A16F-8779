"""Final MP4: dialogue subtitles and optional background music."""
from __future__ import annotations
import subprocess
from pathlib import Path
from core.media import _tool

def still_to_clip(image: Path, seconds: float, out: Path) -> None:
    """Turn one still image into a shot with a slow zoom (not character animation)."""
    frames = max(1, round(seconds * 24))
    vf = ("scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
          f"zoompan=z='min(zoom+0.0008,1.15)':d={frames}:s=1280x720:fps=24")
    subprocess.run([_tool("ffmpeg"), "-y", "-loglevel", "error", "-i", str(image), "-vf", vf,
                    "-frames:v", str(frames), "-pix_fmt", "yuv420p", str(out)], check=True)

def _stamp(seconds: float) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"

def write_srt(shots: list[dict], path: Path) -> int:
    start, blocks = 0.0, []
    for shot in shots:
        end, text = start + shot["seconds"], shot.get("dialogue", "").strip()
        if text.strip(". "):
            blocks.append(f"{len(blocks) + 1}\n{_stamp(start)} --> {_stamp(end)}\n{text}\n")
        start = end
    path.write_text("\n".join(blocks), encoding="utf-8")
    return len(blocks)

def has_audio(path: Path) -> bool:
    return bool(subprocess.run([_tool("ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries",
                                "stream=index", "-of", "csv=p=0", str(path)],
                               capture_output=True, text=True, check=True).stdout.strip())

def finish(video: Path, shots: list[dict], out: Path, music: Path | None = None,
           volume: float = 0.25, height: int | None = None) -> Path:
    srt = out.with_suffix(".srt")
    has_subs = write_srt(shots, srt) > 0
    command = [_tool("ffmpeg"), "-y", "-loglevel", "error", "-i", str(video)]
    if music:
        command += ["-stream_loop", "-1", "-i", str(music)]
    if has_subs:
        command += ["-i", str(srt)]
    mix = bool(music) and has_audio(video)
    if mix:  # keep the clips' own audio (dialogue) under the music
        command += ["-filter_complex", f"[1:a]volume={volume}[m];[0:a]apad[d];"
                    "[d][m]amix=inputs=2:duration=longest:normalize=0[a]"]
    command += ["-map", "0:v:0"]
    if mix:
        command += ["-map", "[a]", "-c:a", "aac"]
    elif music:
        command += ["-map", "1:a:0", "-af", f"volume={volume}", "-c:a", "aac"]
    else:
        command += ["-map", "0:a?", "-c:a", "copy"]
    if has_subs:
        command += ["-map", f"{2 if music else 1}:s:0", "-c:s", "mov_text"]
    seconds = sum(s["seconds"] for s in shots)
    video_codec = (["-vf", f"scale=-2:{height}", "-c:v", "libx264", "-pix_fmt", "yuv420p"]
                   if height else ["-c:v", "copy"])
    partial = out.with_name(out.stem + ".part.mp4")
    subprocess.run(command + [*video_codec, "-t", str(seconds), str(partial)], check=True)
    partial.replace(out)
    return out
