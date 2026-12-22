"""FFmpeg helpers."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def _tool(name: str) -> str | None:
    """Resolve bundled Android binaries first, then normal PATH executables."""
    candidates = []
    configured = os.getenv("ANIME_STUDIO_BIN_DIR")
    if configured:
        candidates.append(Path(configured) / name)
    candidates.extend((Path(__file__).resolve().parent.parent / "bin" / name,
                       Path.cwd() / "bin" / name))
    for candidate in candidates:
        if candidate.is_file():
            try:
                candidate.chmod(candidate.stat().st_mode | 0o111)
            except OSError:
                pass
            return str(candidate)
    return shutil.which(name)


def require_ffmpeg() -> None:
    missing = [name for name in ("ffmpeg", "ffprobe") if not _tool(name)]
    if missing:
        raise RuntimeError(
            "أدوات الوسائط غير موجودة: " + ", ".join(missing) +
            ". يجب تضمين نسخ Android ARM64 داخل مجلد bin في التطبيق؛ "
            "إعداد Buildozer وحده لا يثبتها. لم يتم إرسال أي طلب مدفوع.")


def is_valid_clip(path: Path, seconds: float, tolerance: float = 0.25) -> bool:
    """True if the file fully decodes and its duration matches."""
    if not path.exists() or path.stat().st_size == 0:
        return False
    probe = subprocess.run(
        [_tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
         "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        duration = float(probe.stdout.strip())
    except ValueError:
        return False
    decode = subprocess.run([_tool("ffmpeg"), "-v", "error", "-i", str(path), "-f", "null", "-"],
                            capture_output=True, text=True)
    return decode.returncode == 0 and abs(duration - seconds) <= tolerance


def concat(clips: list[Path], output: Path) -> None:
    listing = output.parent / "ffmpeg_concat.txt"
    listing.write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
    partial = output.with_name(output.stem + ".part.mp4")
    subprocess.run(
        [_tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listing.name,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", partial.name], cwd=output.parent, check=True)
    partial.replace(output)
