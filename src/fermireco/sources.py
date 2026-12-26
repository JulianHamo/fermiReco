"""Source existence check"""

import re
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path

from astropy.io import fits

from .exceptions import CatalogError, SourceNameError

DR4_FILE = "gll_psc_v35.fit"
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
