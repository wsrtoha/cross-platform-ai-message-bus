"""Deterministic clock so every demonstration and test produces the same result."""
from datetime import datetime, timedelta, timezone


def parse(ts: str) -> datetime:
    """Parse YYYY-MM-DDTHH:MM:SSZ. Raises ValueError for any other shape and for impossible
    dates (2030-02-30), so callers must treat ValueError as invalid input, not as a crash."""
    if not isinstance(ts, str) or not ts.endswith("Z"):
        raise ValueError("timestamp must be ISO-8601 UTC ending in Z")
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def fmt(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, start: str = "2030-01-01T08:00:00Z"):
        self._now = parse(start)

    def now(self) -> datetime:
        return self._now

    def iso(self) -> str:
        return fmt(self._now)

    def advance(self, **kw) -> None:
        self._now += timedelta(**kw)
