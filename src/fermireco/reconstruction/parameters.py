"""Extract the target-source results from the final model."""

import logging
from typing import Any

import numpy as np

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
