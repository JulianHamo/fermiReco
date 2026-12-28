"""Photon association probabilities and energy distributions."""

import logging
from pathlib import Path

import astropy.units as u
import numpy as np
from astropy.coordinates import SkyCoord
from astropy.io import Table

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
