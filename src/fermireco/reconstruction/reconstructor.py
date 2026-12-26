"""SED reconstruction orchestrator from Fermi-LAT data."""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..exceptions import AnalysisError

log = logging.getLogger(__name__)


def create_analysis(config: Path) -> Any:
    """Build a GTAnalysis. Imported here so tests need no Science Tools."""
    from fermipy.gtanalysis import GTAnalysis

    return GTAnalysis(str(config))


def summarise_roi(gta: Any, target: str, roi_radius: float) -> dict:
    """Describe the data and the model in plain Python types."""
    sources = list(gta.roi.sources)
    points = [s for s in sources if not s.diffuse]
    found = next((s for s in points if s.name == target), None)
    if found is None:
        raise AnalysisError(f"{target} is not in the ROI model")
    brightest = sorted(points, key=lambda s: s["npred"], reverse=True)[:5]
    return {
        "counts_observed": float(gta.counts_map().data.sum()),
        "counts_predicted": float(sum(s["npred"] for s in sources)),
        "n_sources": len(points),
        "n_inside_roi": sum(bool(s["offset"] <= roi_radius) for s in points),
        "target": {
            "name": target,
            "npred": float(found["npred"]),
            "offset": float(found["offset"]),
        },
        "brightest": {s.name: float(s["npred"]) for s in brightest},
    }


def check_roi(summary: dict) -> list[str]:
    """Raise on unusable data; return warnings for suspicious values."""
    observed = summary["counts_observed"]
    if observed <= 0:
        raise AnalysisError("The counts cube is empty")
    warnings = []
    ratio = summary["counts_predicted"] / observed
    if not 0.5 <= ratio <= 2.0:
        warnings.append(f"Predicted/observed counts is {ratio:.2f}")
    if summary["target"]["npred"] < 1:
        warnings.append("Less than one photon predicted from the target")
    return warnings


def run_setup(
    config: Path,
    target: str,
    roi_radius: float,
    factory: Callable[[Path], Any] = create_analysis,
) -> tuple[Any, dict]:
    """Prepare the data products, save the initial state and check it."""
    try:
        gta = factory(config)
        gta.setup()
        gta.write_roi("setup")
    except Exception as exc:
        raise AnalysisError(f"Fermipy setup failed: {exc}") from exc
    summary = summarise_roi(gta, target, roi_radius)
    summary["warnings"] = check_roi(summary)
    for message in summary["warnings"]:
        log.warning(message)
    return gta, summary
