"""Likelihood fit of the spectral shape of the ROI's sources"""

import logging
from typing import Any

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
