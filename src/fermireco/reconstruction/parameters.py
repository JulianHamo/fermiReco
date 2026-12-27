"""Extract the target-source results from the final model."""

import logging
from typing import Any

import numpy as np

from .fitting import fill_source

log = logging.getLogger(__name__)

# Parameter holding the photon index, and the sign that makes it positive.
INDEX_PARAMETERS = {"Index": -1.0, "IndexS": -1.0, "alpha": 1.0}


def _number(value: Any) -> float | None:
    """Make a value JSON-safe (NaN and infinity become null)."""
    return float(value) if np.isfinite(value) else None


def spectral_parameters(gta: Any, target: str) -> dict:
    """Physical values of the target's parameters; fixed ones have no error."""
    found = {}
    for p in gta.get_params():
        if p["src_name"] == target:
            found[p["par_name"]] = {
                "value": _number(p["value"] * p["scale"]),
                "error": (_number(p["error"] * abs(p["scale"])) if p["free"] else None),
                "free": bool(p["free"]),
                "is_norm": bool(p["is_norm"]),
            }
    return found


def photon_index(parameters: dict) -> dict | None:
    """The index with the convention dN/dE proportional to E^-index."""
    for name, sign in INDEX_PARAMETERS.items():
        if name in parameters:
            p = parameters[name]
            value = None if p["value"] is None else sign * p["value"]
            return {
                "parameter": name,
                "value": value,
                "error": p["error"],
                "free": p["free"],
            }
    return None


def extract_parameters(gta: Any, target: str, ts: float, ts_detection: float) -> dict:
    """Report fluxes for a detection, upper limits otherwise."""
    fill_source(gta, target)
    source = gta.roi.get_source_by_name(target)
    detected = ts >= ts_detection
    measured = ("flux", "flux_err", "eflux", "eflux_err")
    limits = ("flux_ul95", "eflux_ul95")
    result = {
        "source": target,
        "spectrum_type": source["SpectrumType"],
        "classification": "detection" if detected else "upper_limit",
        "ts": float(ts),
        "npred": _number(source["npred"]),
        "parameters": spectral_parameters(gta, target),
        "units": {"flux": "ph cm-2 s-1", "eflux": "MeV cm-2 s-1"},
    }
    result["photon_index"] = photon_index(result["parameters"])
    for key in measured:
        result[key] = _number(source[key]) if detected else None
    for key in limits:
        result[key] = None if detected else _number(source[key])
    wanted = measured if detected else limits
    if any(result[key] is None for key in wanted):
        log.warning("Some %s values are unavailable", result["classification"])
    return result
