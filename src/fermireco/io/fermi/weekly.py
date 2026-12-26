"""Mission weekly data fetching"""

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ...exceptions import DataError
from .transfer import download

log = logging.getLogger(__name__)

BASE_URL = "https://heasarc.gsfc.nasa.gov/FTP/fermi/data/lat/weekly"
_FERMI_START = datetime(2008, 6, 5, 00, 00, 00, tzinfo=UTC)
PRODUCTS = {"photon": ("p305", "EVENTS"), "spacecraft": ("p310", "SC_DATA")}


def mission_weeks(tmin: datetime, tmax: datetime) -> list[int]:
    """Return the list of the weeks of observations between tmin and tmax."""

    def week(t: datetime, h_offset: int) -> int:
        delta = t - _FERMI_START - timedelta(hours=h_offset)
        return (delta // timedelta(weeks=1)) + 1

    starting_week = week(tmin, 1)
    ending_week = week(tmax, 0)
    return list(range(starting_week, ending_week + 1))


def file_name(kind: str, week: int) -> str:
    tag = PRODUCTS[kind][0]
    return f"lat_{kind}_weekly_w{week:03d}_{tag}_v001.fits"


def fetch_weeks(cache: Path, weeks: list[int]) -> dict[str, list[Path]]:
    """Download both products for each week.

    Only the newest week may be missing (not yet published).
    """
    files: dict[str, list[Path]] = {kind: [] for kind in PRODUCTS}
    for week in weeks:
        paths = {}
        for kind, (_, table) in PRODUCTS.items():
            name = file_name(kind, week)
            target = cache / kind / name
            if download(f"{BASE_URL}/{kind}/{name}", target, table):
                paths[kind] = target
        if len(paths) == len(PRODUCTS):
            for kind, path in paths.items():
                files[kind].append(path)
        elif week == weeks[-1] and len(weeks) > 1:
            log.warning("Week %d is not published yet", week)
        else:
            raise DataError(f"Files for mission week {week} are missing")
    return files
