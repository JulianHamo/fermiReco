"""Source existence check"""

import re
from dataclasses import dataclass
from datetime import datetime
from importlib.util import find_spec
from pathlib import Path

import astropy.units as u
import numpy as np
import pandas as pd
from astropy.coordinates import SkyCoord, get_body
from astropy.io import fits
from astropy.time import Time

from .exceptions import CatalogError, SourceNameError

DR4_FILE = "gll_psc_v35.fit"
CORRESPONDENCE_TABLE_PATH = Path(__file__).parent / "catalogs"
CORRESPONDENCE_TABLE_PATH /= "CTAO_blazars_ztf_dr24_v09_2026.parquet"
_PATTERN = re.compile(
    r"(?:4FGL)?\s*J(\d{2})(\d{2}\.\d)([+-])(\d{2})(\d{2})([a-z]?)",
)


def normalise_name(text: str) -> str:
    """Return the formatted name under the format `4FGL JHHMM.m+DDMM[x]`."""
    match = _PATTERN.fullmatch(text.strip())
    if match is None:
        raise SourceNameError(f"Not a formattable 4FGL name: {text!r}")
    hours, minutes, sign, degrees, arcmin, suffix = match.groups()
    if int(hours) > 23 or float(minutes) >= 60 or int(degrees) > 90 or int(arcmin) > 59:
        raise SourceNameError(f"Impossible coordinates in name: {text!r}")
    return f"4FGL J{hours}{minutes}{sign}{degrees}{arcmin}{suffix}"


@dataclass(frozen=True)
class CatalogSource:
    """Information from catalog for the pipeline."""

    name: str
    ra: float
    dec: float
    spectrum_type: str


def default_catalog() -> Path:
    """Locate the 4FGL-DR4 file shipped with Fermipy."""
    spec = find_spec("fermipy")
    if spec is not None and spec.origin is not None:
        path = Path(spec.origin).parent / "data" / "catalogs" / DR4_FILE
        if path.is_file():
            return path
    raise CatalogError(f"{DR4_FILE} not found; use --catalog")


def lookup_source(catalog: Path, name: str) -> CatalogSource:
    """Return the catalogue entry called ``name``."""
    try:
        with fits.open(catalog) as hdul:
            for row in hdul["LAT_Point_Source_Catalog"].data:
                if row["Source_Name"].strip() == name:
                    return CatalogSource(
                        name,
                        float(row["RAJ2000"]),
                        float(row["DEJ2000"]),
                        row["SpectrumType"].strip(),
                    )
    except (OSError, KeyError) as exc:
        raise CatalogError(f"Cannot read {catalog}: {exc}") from exc
    raise CatalogError(f"{name} is not in {catalog}")


def bodies_in_roi(
    tmin: datetime, tmax: datetime, centre: SkyCoord, radius: float
) -> list[str]:
    """Warn if the Sun or Moon, absent from the model, crossed the ROI.

    Positions are geocentric; for the Moon they can be off by about 1 deg.
    """
    hours = (tmax - tmin).total_seconds() / 3600
    times = Time(tmin) + np.arange(0, hours + 1, 0.5) * u.hour
    messages = []
    for name in ("sun", "moon"):
        body = get_body(name, times)
        separation = SkyCoord(body.ra, body.dec).separation(centre).deg
        inside = int((separation <= radius).sum()) / 2
        if inside:
            messages.append(
                f"The {name.title()} was within {radius:g} deg of the ROI "
                f"centre for about {inside} h (closest "
                f"{separation.min():.1f} deg) and is not in the model"
            )
    return messages


def match_source(
    object_id: str,
    path: Path | None,
    ztf_key: str = "ZTF_name",
    fgl_key: str = "4FGL_name",
) -> str | None:
    """Match the ZTF source with its 4FGL counterpart.

    Run on `CORRESPONDENCE_TABLE_PATH`, a precomputed table.
    Return `None` if no correspondence is found.
    """
    if path is None:
        path = CORRESPONDENCE_TABLE_PATH
    catalog = pd.read_parquet(path)
    if np.any(catalog[ztf_key] == object_id):
        return str(catalog.loc[catalog[ztf_key] == object_id, fgl_key].iloc[0])
    return None
