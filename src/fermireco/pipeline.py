"""High-level function to run main"""

import os
import shutil
from datetime import datetime
from pathlib import Path

from .io.fermi.products import coverage, merge_spacecraft
from .io.fermi.weekly import fetch_weeks, mission_weeks
from .timeutils import utc_to_met


def _pin(source: Path, directory: Path) -> Path:
    """Keep this run's version of a cached file (hard link, else copy)."""
    target = directory / source.name
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)
    return target.resolve()


def acquire_data(cache: Path, run_data: Path, tmin: datetime, tmax: datetime) -> dict:
    """Produce Fermipy's inputs for one run and describe them."""
    weeks = mission_weeks(tmin, tmax)
    files = fetch_weeks(cache, weeks)
    events = [_pin(p, run_data) for p in files["photon"]]
    craft = [_pin(p, run_data) for p in files["spacecraft"]]
    event_list = (run_data / "events.txt").resolve()
    event_list.write_text("".join(f"{p}\n" for p in events))
    merged = (run_data / "spacecraft.fits").resolve()
    merge_spacecraft(craft, merged)
    info = coverage(events, merged, utc_to_met(tmin), utc_to_met(tmax))
    return {
        "weeks": weeks,
        "evfile": str(event_list),
        "scfile": str(merged),
        "coverage": info,
    }
