"""Likelihood fit of the spectral shape of the ROI's sources"""

import logging
from typing import Any

import numpy as np

log = logging.getLogger(__name__)

DIFFUSE = ("galdiff", "isodiff")


def snapshot(gta: Any) -> dict:
    """Remember every parameter as {(source, parameter): (value, scale)}."""
    return {
        (p["src_name"], p["par_name"]): (p["value"], p["scale"])
        for p in gta.get_params()
    }


def restore(gta: Any, saved: dict, source: str, keep_norm: bool = False) -> None:
    """Put a source back to its saved values (optionally not its norm)."""
    for p in gta.get_params():
        if p["src_name"] != source or (keep_norm and p["is_norm"]):
            continue
        value, scale = saved[source, p["par_name"]]
        gta.set_parameter(
            source,
            p["par_name"],
            value,
            true_value=False,
            scale=scale,
            update_source=False,
        )


def free_only(gta: Any, full: list[str], norm_only: list[str]) -> None:
    """Fix all, then free the requested sources and both diffuse norms."""
    for p in gta.get_params(freeonly=True):
        gta.free_parameter(p["src_name"], p["par_name"], free=False)
    for name in full:
        gta.free_source(name)
    for name in [*norm_only, *DIFFUSE]:
        gta.free_norm(name)


def _number(value: float) -> float | None:
    """Make a value JSON-safe (NaN and infinity become null)."""
    return float(value) if np.isfinite(value) else None
