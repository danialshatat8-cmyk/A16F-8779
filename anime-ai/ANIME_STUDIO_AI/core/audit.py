"""Append-only decision log (SQLite), kept outside the folder that restore replaces."""
from __future__ import annotations
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

def _run(root: Path, sql: str, args=()) -> list:
    root = Path(root)
    root.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root.with_name(root.name + ".audit.db"), timeout=10)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY, at TEXT, action TEXT, detail TEXT)")
            return db.execute(sql, args).fetchall()
    finally:
        db.close()

def record(root: Path, action: str, detail: str = "") -> None:
    _run(root, "INSERT INTO log(at, action, detail) VALUES (?,?,?)",
         (datetime.now(timezone.utc).isoformat(timespec="seconds"), action, detail))

def recent(root: Path, limit: int = 50) -> list[tuple]:
    return _run(root, "SELECT at, action, detail FROM log ORDER BY id DESC LIMIT ?", (limit,))
