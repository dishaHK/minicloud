from datetime import datetime, timezone

# price per hour in USD (same as Linode's public pricing)
HOURLY_RATE = {
    "nano-1gb": 0.0075,
    "standard-2gb": 0.018,
    "standard-4gb": 0.036,
}
HOURS_PER_MONTH = 730


def as_utc(dt: datetime) -> datetime:
    # SQLite returns naive datetimes; treat them as UTC
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def running_seconds(events, now: datetime | None = None) -> float:
    """Add up the time an instance spent running, using its audit events.

    Running starts at 'status:running' and ends at 'stop'.
    If it is still running, count up to now.
    """
    now = now or datetime.now(timezone.utc)
    started = None
    total = 0.0
    for e in sorted(events, key=lambda e: as_utc(e.timestamp)):
        ts = as_utc(e.timestamp)
        if e.action == "status:running" and started is None:
            started = ts
        elif e.action == "stop" and started is not None:
            total += (ts - started).total_seconds()
            started = None
    if started is not None:
        total += (as_utc(now) - started).total_seconds()
    return total