"""Fermi-LAT data retrieval and formatting"""

import re
from datetime import UTC, datetime, timedelta

from ..exceptions import SourceNameError

_PATTERN = re.compile(
    r"(?:4FGL)?\s*J(\d{2})(\d{2}\.\d)([+-])(\d{2})(\d{2})([a-z]?)",
)


def normalise_name(text: str) -> str:
    """Return the formatted name under the format `4FGL JHHMM.m+DDMM[x]`."""
    match = _PATTERN.fullmatch(text.strip())
    if match is None:
        raise SourceNameError(f"Not a formattable 4FGL name: {text!r}")
    hours, minutes, sign, degrees, arcmin, suffix = match.groups()
    if int(hours) > 23 or float(minutes) >= 60 or int(degrees) > 90 or int(arcmin) > 59:
        raise SourceNameError(f"Impossible coordinates in name: {text!r}")
    return f"4FGL J{hours}{minutes}{sign}{degrees}{arcmin}{suffix}"


def time_window(days: float, now: datetime | None = None) -> tuple[datetime, datetime]:
    """Return (tmin, tmax) in UTC, starting now unless specified otherwise."""
    tmax = now if now is not None else datetime.now(UTC)
    return tmax - timedelta(days=days), tmax
