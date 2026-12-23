"""The only place that reads the time, so tests can move it."""

from datetime import UTC, datetime, timedelta, timezone

# Always the same offset, as India has no summer time. Windows has no "Asia/Kolkata" to look up.
INDIA = timezone(timedelta(hours=5, minutes=30))


def now() -> datetime:
    return datetime.now(UTC)
