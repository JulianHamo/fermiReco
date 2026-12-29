"""Run one observability check and write its products."""

import json
import logging
from dataclasses import asdict
from datetime import date
from pathlib import Path

from astropy import units as u
from astropy.coordinates import EarthLocation, SkyCoord

from ..exceptions import SourceNameError
from ..io.writer import slug
from ..plotting import save_figure
from ..sources import normalise_name
from .observability import Criteria, compute_night, current_night, summarise
from .plots import plot_observability

log = logging.getLogger(__name__)


def _observatory_to_dict(site: EarthLocation) -> dict:
    """Transform astropy.coordinates.EarthLocation into dictionary.

    Replicate the behaviour of dataclasses.asdict for an
    astropy.coordinates.EarthLocation observatory called from .of_site().
    """
    result = {
        "name": site.info.name,
        "lat": site.lat.value,
        "lon": site.lon.value,
        "height": site.height.value,
        "timezone": site.info.meta["timezone"],
    }
    return result


def check_observability(
    label: str,
    ra: float,
    dec: float,
    site: EarthLocation,
    criteria: Criteria,
    output: Path,
    evening: date | None = None,
) -> tuple[dict, Path]:
    """Return the report and the folder it was written to."""
    evening = evening or current_night(site)
    night = compute_night(SkyCoord(ra * u.deg, dec * u.deg), site, evening, criteria)
    report = {
        "source": label,
        "ra": ra,
        "dec": dec,
        "observatory": _observatory_to_dict(site),
        "evening": evening.isoformat(),
        "criteria": asdict(criteria),
        **summarise(night, criteria),
    }
    try:
        formatted_label = slug(normalise_name(label))
    except SourceNameError as exc:
        log.warning(f"{label} not formattable, using as such: {exc}")
        formatted_label = label.replace(" ", "_")
    folder = output / formatted_label / f"{evening}_{site.info.name}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "observability.json").write_text(json.dumps(report, indent=2))
    figure = plot_observability(
        night,
        report,
        criteria,
        f"{label} from {site.info.name}, night of {evening}",
    )
    save_figure(figure, folder / "observability")

    return report, folder
