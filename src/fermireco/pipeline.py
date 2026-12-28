"""High-level function to run main"""

import json
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .io.fermi.products import coverage, merge_spacecraft
from .io.fermi.weekly import fetch_weeks, mission_weeks
from .io.writer import write_json, write_yaml
from .plotting import plot_histogram, plot_sed, save_figure
from .reconstruction.config import build_config
from .reconstruction.ebl import optical_depth
from .reconstruction.fitting import run_fit
from .reconstruction.parameters import extract_parameters
from .reconstruction.photons import analyse_photons, save_photons
from .reconstruction.reconstructor import run_setup
from .reconstruction.sed import build_points, compute_sed, save_sed
from .request import RunRequest
from .settings import Settings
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


def make_sed(
    gta: Any,
    target: str,
    detected: bool,
    redshift: float | None,
    settings: Settings,
    run_dir: Path,
) -> None:
    """Compute, save and plot the SED of the final model."""
    raw = compute_sed(gta, target, settings)
    tau = None if redshift is None else optical_depth(settings.ebl_model)
    points = build_points(raw, detected, settings, redshift, tau)
    ebl = (
        None
        if redshift is None
        else {"model": settings.ebl_model, "redshift": redshift}
    )
    if ebl is None:
        log.info("No redshift: no EBL correction")
    save_sed(
        run_dir / "sed",
        {"source": target, "detected": detected, "ebl": ebl, "points": points},
    )
    figure = plot_sed(points, target, settings.ebl_plot_tau_max)
    save_figure(figure, run_dir / "figures" / "sed")


def make_photons(gta: Any, target: str, settings: Settings, run_dir: Path) -> None:
    """Histograms and the most energetic photon; adds to results.json."""
    result = analyse_photons(gta, target, settings, run_dir / "stages")
    save_photons(run_dir / "photons", result)
    figure = None
    for key, color, label in (
        ("all", "black", "all photons"),
        ("associated", "green", "target photons"),
    ):
        figure = plot_histogram(
            result["edges_mev"],
            result[f"counts_{key}"],
            target,
            color,
            label,
            figure,
        )
    save_figure(figure, run_dir / "figures" / "histogram_photon")
    path = run_dir / "results.json"
    content = json.loads(path.read_text())
    write_json(path, content | {"photons": result})


def run(
    request: RunRequest,
    run_dir: Path,
    cache: Path,
    catalog: Path | None = None,
) -> Path:
    """Run the implemented steps and return the configuration path."""
    path = (catalog or default_catalog()).resolve()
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
    gta, summary = run_setup(target, source.name, request.settings.roi_radius)
    write_json(run_dir / "stages" / "setup_summary.json", summary)
    log.info(
        "Counts: %.0f observed, %.0f predicted",
        summary["counts_observed"],
        summary["counts_predicted"],
    )

    fit = run_fit(
        gta,
        source.name,
        request.settings,
        lambda name, record: write_json(run_dir / "stages" / f"{name}.json", record),
    )
    write_json(run_dir / "stages" / "fit_summary.json", fit)
    log.info("Final TS of %s: %.1f", source.name, fit["target_ts"])

    result = extract_parameters(
        gta,
        source.name,
        fit["target_ts"],
        request.settings.ts_detection,
    )
    gta.write_roi("final")
    write_json(
        run_dir / "results.json",
        {
            "window": {
                "tmin": request.tmin.isoformat(),
                "tmax": request.tmax.isoformat(),
            },
            "coverage": data["coverage"],
            "fit": fit["stages"],
            "target": result,
        },
    )
    make_sed(
        gta,
        source.name,
        result["classification"] == "detection",
        request.redshift,
        request.settings,
        run_dir,
    )
    make_photons(gta, source.name, request.settings, run_dir)
    return target
