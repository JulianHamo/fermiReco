"""Can a position be observed from a site during one night?"""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
from astropy.coordinates import EarthLocation

# name: the Sun is below this altitude (degrees); ordered light to dark
NIGHT_LIMITS = {
    "day": 90.0,
    "no-sun": 0.0,
    "civil": -6.0,
    "nautical": -12.0,
    "astronomical": -18.0,
}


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
