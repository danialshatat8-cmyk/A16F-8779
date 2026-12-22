"""Verified ZIP backup and restore of the production folder."""
from __future__ import annotations
import hashlib, json, shutil, zipfile
from datetime import datetime
from pathlib import Path

MANIFEST = "manifest.json"

def create_backup(source: Path, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"backup_{datetime.now():%Y%m%d_%H%M%S_%f}.zip"
    partial = target.with_suffix(".part")
    hashes = {}
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(source.rglob("*")):
            if f.is_file() and f.suffix not in (".tmp", ".part"):
                name, data = f.relative_to(source).as_posix(), f.read_bytes()
                hashes[name] = hashlib.sha256(data).hexdigest()
                z.writestr(name, data)
        z.writestr(MANIFEST, json.dumps(hashes))
    partial.replace(target)
    return target

def restore_backup(archive: Path, target: Path) -> int:
    """Verify everything first; the replaced folder is kept as <name>.old."""
    staging = target.with_name(target.name + ".restore")
    old = target.with_name(target.name + ".old")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    try:
        with zipfile.ZipFile(archive) as z:
            hashes = json.loads(z.read(MANIFEST))
            for name, digest in hashes.items():
                dest = (staging / name).resolve()
                if staging.resolve() not in dest.parents:
                    raise ValueError("مسار غير آمن داخل النسخة.")
                data = z.read(name)
                if hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError(f"ملف تالف: {name}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
        if target.exists():
            shutil.rmtree(old, ignore_errors=True)
            target.rename(old)
        staging.rename(target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return len(hashes)
