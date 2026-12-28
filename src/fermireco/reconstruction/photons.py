"""Photon association probabilities and energy distributions."""

import logging
from pathlib import Path
from typing import Any

import astropy.units as u
import numpy as np
from astropy.coordinates import SkyCoord
from astropy.table import Table

from ..exceptions import AnalysisError
from ..settings import Settings
from ..timeutils import met_to_utc

log = logging.getLogger(__name__)


def read_events(path: Path) -> Table:
    """Read the EVENTS table of an event file."""
    return Table.read(path, hdu="EVENTS")


def within(events: Table, centre: SkyCoord, radius: float) -> Table:
    """Keep the events within ``radius`` degrees of the centre."""
    positions = SkyCoord(
        np.asarray(events["RA"]) * u.deg, np.asarray(events["DEC"]) * u.deg
    )
    return events[positions.separation(centre).deg <= radius]


def associated(events: Table, target: str, threshold: float) -> Table:
    """Events whose probability of coming from the target exceeds it."""
    if target not in events.colnames:
        raise AnalysisError(f"gtsrcprob wrote no column for {target}")
    return events[np.asarray(events[target]) > threshold]


def histogram(
    energies: np.ndarray, settings: Settings
) -> tuple[np.ndarray, np.ndarray]:
    """Counts in logarithmic energy bins between emin and emax (MeV)."""
    decades = np.log10(settings.emax / settings.emin)
    n_bins = round(decades * settings.photon_bins_per_decade)
    edges = np.geomspace(settings.emin, settings.emax, n_bins + 1)
    counts, _ = np.histogram(np.asarray(energies), bins=edges)
    return edges, counts


def most_energetic(events: Table, target: str) -> dict | None:
    """Describe the highest-energy event, or None if there is none."""
    if len(events) == 0:
        return None
    event = events[int(np.argmax(events["ENERGY"]))]
    return {
        "energy_mev": float(event["ENERGY"]),
        "probability": float(event[target]),
        "time_met": float(event["TIME"]),
        "time_utc": met_to_utc(float(event["TIME"])),
        "ra": float(event["RA"]),
        "dec": float(event["DEC"]),
    }


def analyse_photons(gta: Any, target: str, settings: Settings, stages: Path) -> dict:
    """Run gtsrcprob with the final model and summarise the photons."""
    try:
        gta.compute_srcprob(xmlfile="final", overwrite=True)
    except Exception as exc:
        raise AnalysisError(f"gtsrcprob failed: {exc}") from exc

    centre = gta.roi.skydir
    every = within(read_events(stages / "ft1_00.fits"), centre, settings.roi_radius)
    scored = within(
        read_events(stages / "ft1_srcprob_00.fits"), centre, settings.roi_radius
    )
    chosen = associated(scored, target, settings.srcprob_min)
    edges, n_all = histogram(every["ENERGY"], settings)
    _, n_target = histogram(chosen["ENERGY"], settings)
    log.info(
        "%d photons in the ROI, %d associated with the target",
        len(every),
        len(chosen),
    )
    return {
        "radius_deg": settings.roi_radius,
        "probability_threshold": settings.srcprob_min,
        "n_photons": len(every),
        "n_associated": len(chosen),
        "edges_mev": edges.tolist(),
        "counts_all": n_all.tolist(),
        "counts_associated": n_target.tolist(),
        "most_energetic": most_energetic(chosen, target),
    }


def save_photons(directory: Path, result: dict) -> None:
    """Write the numbers as a CSV table of the two histograms."""
    edges = result["edges_mev"]
    Table(
        {
            "e_min_mev": edges[:-1],
            "e_max_mev": edges[1:],
            "n_all": result["counts_all"],
            "n_associated": result["counts_associated"],
        }
    ).write(directory / "histograms.csv", format="ascii.csv", overwrite=True)
