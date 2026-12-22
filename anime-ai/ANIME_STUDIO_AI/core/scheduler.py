"""Once-a-day job. Runs only while the app is open; catches up on next launch."""
from __future__ import annotations
from datetime import datetime

def run_due(company, now: datetime | None = None, hour: int = 9) -> str | None:
    now = now or datetime.now()
    if now.hour < hour or company.data["last_meeting"] >= now.date().isoformat():
        return None
    return company.daily_meeting(now)
