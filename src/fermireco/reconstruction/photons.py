"""Photon association probabilities and energy distributions."""

import logging
from pathlib import Path

from astropy.io import Table

log = logging.getLogger(__name__)


def read_events(path: Path) -> Table:
    """Read the EVENTS table of an event file."""
    return Table.read(path, hdu="EVENTS")
