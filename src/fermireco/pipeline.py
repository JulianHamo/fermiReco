"""High-level function to run main"""

import logging
import os
import shutil
from datetime import datetime
from pathlib import Path

from .io.fermi.products import coverage, merge_spacecraft
from .io.fermi.weekly import fetch_weeks, mission_weeks
from .io.writer import write_json, write_yaml
from .reconstruction.config import build_config
from .reconstruction.reconstructor import run_setup

# from .reconstruction.fitting import run_fit
from .request import RunRequest
from .sources import default_catalog, lookup_source
from .timeutils import utc_to_met

log = logging.getLogger(__name__)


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


def run(
    request: RunRequest, run_dir: Path, cache: Path, catalog: Path | None = None
) -> Path:
    """Run the implemented steps and return the configuration path."""
    path = (catalog or default_catalog()).resolve()
    # Look the source up first: a wrong name should not cost a download.
    source = lookup_source(path, request.source)

    data = acquire_data(cache, run_dir / "data", request.tmin, request.tmax)
    write_json(run_dir / "data.json", data)
    log.info(
        "Coverage: %.0f%% of the window, %.1f h missing at the end",
        100 * data["coverage"]["covered_fraction"],
        data["coverage"]["missing_at_end_hours"],
    )

    config = build_config(
        request,
        source,
        data,
        str(path) if catalog else "4FGL-DR4",
        str((run_dir / "stages").resolve()),
    )
    target = run_dir / "config" / "config.yaml"
    write_yaml(target, config)
    log.info("Configuration written to %s", target)
    _, summary = run_setup(target, source.name, request.settings.roi_radius)
    summary_target = run_dir / "stages" / "setup_summary.json"
    write_json(summary_target, summary)
    log.info("ROI initialized; summary written to %s", summary_target)
    return target
