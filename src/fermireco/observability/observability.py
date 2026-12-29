"""Can a position be observed from a site during one night?"""

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import astropy.units as u
import numpy as np
from astropy.coordinates import (
    AltAz,
    EarthLocation,
    GeocentricTrueEcliptic,
    SkyCoord,
    UnknownSiteException,
    get_body,
)
from astropy.time import Time
from astropy.utils import iers

from ..exceptions import ConfigurationError

log = logging.getLogger(__name__)

# name: the Sun is below this altitude (degrees); ordered light to dark
NIGHT_LIMITS = {
    "day": 90.0,
    "no-sun": 0.0,
    "civil": -6.0,
    "nautical": -12.0,
    "astronomical": -18.0,
}


@dataclass(frozen=True)
class Criteria:
    """What "observable" means."""

    min_elevation: float = 30.0
    max_sun_altitude: float = -18.0
    min_hours: float = 1.0
    min_moon_separation: float = 0.0
    max_moon_illumination: float = 1.0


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


def _add_custom_observatory(
    name: str,
    lat: float,
    lon: float,
    height: float,
    timezone: str,
) -> EarthLocation:
    """Add custom observatory to ADDITIONAL_SITES."""
    site = EarthLocation.from_geodetic(
        lon=lon * u.deg, lat=lat * u.deg, height=height * u.m
    )
    site.info.name = name.lower()
    site.info.meta = {}
    site.info.meta["timezone"] = timezone
    return {name.lower(): site}


_ADDITIONAL_SITES: dict[str, EarthLocation] = {}
for data in [
    ("MAGIC", 28.7619, -17.8899, 2200, "Atlantic/Canary"),
    ("VERITAS", 31.6750, -110.9521, 1268, "America/Phoenix"),
    ("HESS", -23.2718, 16.5002, 1800, "Africa/Windhoek"),
    ("H.E.S.S.", -23.2718, 16.5002, 1800, "Africa/Windhoek"),
    ("LST-1", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
    ("LST1", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
    ("LST", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
    ("CTAON", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
    ("CTAN", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
    ("CTAONORTH", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
    ("CTANORTH", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
    ("CTAO-N", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
    ("CTA-N", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
    ("CTAO-NORTH", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
    ("CTA-NORTH", 28.7615, -17.8914, 2180, "Atlantic/Canary"),
]:
    _ADDITIONAL_SITES |= _add_custom_observatory(*data)


def get_observatory(
    name: str,
    lat: float | None = None,
    lon: float | None = None,
    height: float = 0.0,
    timezone: str | None = None,
) -> EarthLocation:
    """Retrieve EarthLocation from known observatory or one filled in from CLI."""
    if lat is not None and lon is not None:
        if not (-90 <= lat <= 90 and -180 <= lon <= 360):
            raise ConfigurationError("Latitude or longitude out of range")
        site = EarthLocation.from_geodetic(
            lon=lon * u.deg, lat=lat * u.deg, height=height * u.m
        )
        site.info.name = name
        if timezone is None:
            log.warning("Timezone not filled in, assuming UTC")
            timezone = "UTC"
        try:
            ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            print("exc:", exc)
            log.warning(f"Timezone not found, assuming UTC: {exc}")
            timezone = "UTC"
        site.info.meta = {}
        site.info.meta["timezone"] = timezone
        return site
    if lat is None and lon is None:
        if name.lower() in _ADDITIONAL_SITES.keys():
            return _ADDITIONAL_SITES[name.lower()]
        try:
            return EarthLocation.of_site(name)
        except UnknownSiteException as exc:
            raise ConfigurationError(
                "Unknown site name, "
                "find either an available site of fill latitude and longitude fields."
            ) from exc
    else:
        raise ConfigurationError(
            "Both latitude and longitude must be filled in "
            "to initialize a custom observatory."
        )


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


def compute_night(
    target: SkyCoord,
    site: EarthLocation,
    evening: date,
    criteria: Criteria,
    step_minutes: int = 2,
) -> Night:
    """Sample the night that starts on the evening of ``evening``."""
    zone = ZoneInfo(site.info.meta["timezone"])
    noon = datetime(
        evening.year, evening.month, evening.day, 12, tzinfo=zone
    ).astimezone(UTC)
    utc = [noon + timedelta(minutes=m) for m in range(0, 24 * 60 + 1, step_minutes)]
    with (
        iers.conf.set_temp("auto_download", False),
        iers.conf.set_temp("iers_degraded_accuracy", "ignore"),
    ):
        times = Time([t.replace(tzinfo=None) for t in utc], scale="utc")
        frame = AltAz(obstime=times, location=site)
        source = target.transform_to(frame)
        sun = get_body("sun", times, site).transform_to(frame)
        moon = get_body("moon", times, site).transform_to(frame)
        separation = (
            SkyCoord(moon.az, moon.alt).separation(SkyCoord(source.az, source.alt)).deg
        )
        fraction, phase = moon_state(times[len(times) // 2])
    altitude = source.alt.deg
    sun_altitude, moon_altitude = sun.alt.deg, moon.alt.deg
    moon_up = moon_altitude > 0
    good = (
        (altitude >= criteria.min_elevation)
        & (sun_altitude < criteria.max_sun_altitude)
        & ~(moon_up & (separation < criteria.min_moon_separation))
    )
    if fraction > criteria.max_moon_illumination:
        good &= ~moon_up
    return Night(
        [t.astimezone(zone) for t in utc],
        altitude,
        source.az.deg,
        sun_altitude,
        moon_altitude,
        moon.az.deg,
        separation,
        fraction,
        phase,
        good,
        step_minutes / 60,
    )


def intervals(night: Night) -> list[tuple[datetime, datetime]]:
    """Continuous stretches that satisfy the criteria."""
    edges = np.diff(np.concatenate(([0], night.good.astype(int), [0])))
    starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0] - 1
    n = min(len(starts), len(ends))
    return [
        (night.local[i], night.local[j])
        for i, j in zip(starts[:n], ends[:n], strict=True)
    ]


def summarise(night: Night, criteria: Criteria) -> dict:
    """The verdict and the numbers behind it, ready for JSON."""
    hours = float(night.good.sum() * night.step_hours)
    observable = hours >= criteria.min_hours
    dark = night.sun_altitude < criteria.max_sun_altitude
    highest = float(night.altitude[dark].max()) if dark.any() else None
    chosen = night.good if night.good.any() else dark
    moon_up = chosen & (night.moon_altitude > 0)
    if observable:
        reason = None
    elif highest is None:
        reason = "the sky never gets dark enough"
    elif highest < criteria.min_elevation:
        reason = f"the source stays below {criteria.min_elevation:g} deg"
    else:
        reason = f"only {hours:.1f} h satisfy the criteria"
    return {
        "observable": "yes" if observable else "no",
        "reason": reason,
        "hours": round(hours, 2),
        "intervals_local": [
            [a.isoformat(), b.isoformat()] for a, b in intervals(night)
        ],
        "intervals_utc": [
            [a.astimezone(UTC).isoformat(), b.astimezone(UTC).isoformat()]
            for a, b in intervals(night)
        ],
        "max_elevation_dark": highest,
        "moon": {
            "illumination": night.moon_illumination,
            "phase": night.moon_phase,
            "hours_up_in_window": float(moon_up.sum() * night.step_hours),
            "min_separation_when_up": (
                float(night.moon_separation[moon_up].min()) if moon_up.any() else None
            ),
        },
    }
