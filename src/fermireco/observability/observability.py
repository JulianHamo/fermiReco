"""Can a position be observed from a site during one night?"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import astropy.units as u
import numpy as np
from astropy.coordinates import EarthLocation, GeocentricTrueEcliptic, get_body
from astropy.time import Time

# name: the Sun is below this altitude (degrees); ordered light to dark
NIGHT_LIMITS = {
    "day": 90.0,
    "no-sun": 0.0,
    "civil": -6.0,
    "nautical": -12.0,
    "astronomical": -18.0,
}


@dataclass(frozen=True)
class Night:
    """Sampled sky positions from local noon to the next local noon."""

    local: list[datetime]
    altitude: np.ndarray
    azimuth: np.ndarray
    sun_altitude: np.ndarray
    moon_altitude: np.ndarray
    moon_azimuth: np.ndarray
    moon_separation: np.ndarray
    moon_illumination: float
    moon_phase: str
    good: np.ndarray
    step_hours: float


def current_night(site: EarthLocation, now: datetime | None = None) -> date:
    """The evening date of the ongoing or next night at the site."""
    local = (now or datetime.now(UTC)).astimezone(ZoneInfo(site.info.meta["timezone"]))
    return (local - timedelta(hours=12)).date() if local.hour < 8 else local.date()


def classify(sun_altitude: np.ndarray) -> np.ndarray:
    """Name the kind of night for each Sun altitude."""
    kind = np.full(len(sun_altitude), "day", dtype="U12")
    for name, limit in list(NIGHT_LIMITS.items())[1:]:
        kind[sun_altitude < limit] = name
    return kind


def moon_state(when: Time) -> tuple[float, str]:
    """Illuminated fraction of the Moon and the name of its phase."""
    sun, moon = get_body("sun", when), get_body("moon", when)
    elongation = sun.separation(moon).rad
    phase_angle = np.arctan2(
        sun.distance.to_value(u.au) * np.sin(elongation),
        moon.distance.to_value(u.au) - sun.distance.to_value(u.au) * np.cos(elongation),
    )
    fraction = float((1 + np.cos(phase_angle)) / 2)
    frame = GeocentricTrueEcliptic(equinox=when)
    age = (
        (moon.transform_to(frame).lon - sun.transform_to(frame).lon)
        .wrap_at(360 * u.deg)
        .deg
    )
    if fraction < 0.02:
        return fraction, "new Moon"
    if fraction > 0.98:
        return fraction, "full Moon"
    shape = (
        "crescent" if fraction < 0.45 else "gibbous" if fraction > 0.55 else "quarter"
    )
    return fraction, f"{'waxing' if age < 180 else 'waning'} {shape}"


def intervals(night: Night) -> list[tuple[datetime, datetime]]:
    """Continuous stretches that satisfy the criteria."""
    edges = np.diff(np.concatenate(([0], night.good.astype(int), [0])))
    starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0] - 1
    n = min(len(starts), len(ends))
    return [
        (night.local[i], night.local[j])
        for i, j in zip(starts[:n], ends[:n], strict=True)
    ]
