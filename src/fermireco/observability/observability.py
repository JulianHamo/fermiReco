"""Can a position be observed from a site during one night?"""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from astropy.coordinates import EarthLocation


def current_night(site: EarthLocation, now: datetime | None = None) -> date:
    """The evening date of the ongoing or next night at the site."""
    local = (now or datetime.now(UTC)).astimezone(ZoneInfo(site.info.meta["timezone"]))
    return (local - timedelta(hours=12)).date() if local.hour < 8 else local.date()
