"""Time conversion functions"""

from datetime import UTC, datetime, timedelta

from astropy.time import Time

_MET_START = Time("2001-01-01 00:00:00", scale="utc")


def time_window(days: float, now: datetime | None = None) -> tuple[datetime, datetime]:
    """Return (tmin, tmax) in UTC, starting now unless specified otherwise."""
    tmax = now if now is not None else datetime.now(UTC)
    tmax.replace(microsecond=0)
    return tmax - timedelta(days=days), tmax


def utc_to_met(when: datetime) -> float:
    """Return the MET count, in seconds, from the UTC time."""
    utc = when.astimezone(UTC).replace(tzinfo=None)
    return float((Time(utc, scale="utc") - _MET_START).sec)
