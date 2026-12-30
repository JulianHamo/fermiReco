"""Time conversion functions"""

from datetime import UTC, datetime, timedelta

from astropy.time import Time, TimeDelta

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


def met_to_utc(met: float) -> str:
    """Convert Fermi MET to an ISO UTC string (leap seconds included)."""
    start = Time("2001-01-01T00:00:00", scale="utc").tai
    return str((start + TimeDelta(met, format="sec")).utc.isot)


def jd_to_mjd(jd: float) -> float:
    """Convert JD to MJD."""
    return jd - 2440587.5
