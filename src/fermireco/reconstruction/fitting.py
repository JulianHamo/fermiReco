"""Likelihood fit of the spectral shape of the ROI's sources"""

import logging
from collections.abc import Callable
from typing import Any

import numpy as np

from ..settings import Settings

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


def run_stage(
    gta: Any, label: str, tol: float, save: Callable[[str, dict], None]
) -> dict:
    """Fit with the current free parameters and record the outcome."""
    n_free = len(gta.get_params(freeonly=True))
    log.info("Stage %s: %d free parameters, tol=%g", label, n_free, tol)
    result = gta.fit(tol=tol)
    params, warnings = [], []
    for p in gta.get_params():
        params.append(
            {
                "source": p["src_name"],
                "name": p["par_name"],
                "value": _number(p["value"] * p["scale"]),
                "error": (_number(p["error"] * abs(p["scale"])) if p["free"] else None),
                "free": bool(p["free"]),
            }
        )
        margin = 1e-3 * (p["max"] - p["min"])
        if p["free"] and not (p["min"] + margin < p["value"] < p["max"] - margin):
            warnings.append(f"{p['src_name']} {p['par_name']} is at a bound")
    if not result["fit_success"]:
        warnings.append("Fit failed; previous values were restored")
        log.warning("Stage %s did not converge", label)
    record = {
        "stage": label,
        "tol": tol,
        "n_free": n_free,
        "success": bool(result["fit_success"]),
        "quality": int(result["fit_quality"]),
        "status": int(result["fit_status"]),
        "edm": _number(result.get("edm", np.nan)),
        "loglike": _number(result["loglike"]),
        "warnings": warnings,
        "parameters": params,
    }
    gta.write_roi(f"stage_{label.lower()}")
    save(f"stage_{label.lower()}", record)
    return record


def excess_fraction(source: np.ndarray, total: np.ndarray, mask: np.ndarray) -> float:
    """Source counts over all other model counts inside the mask."""
    own = float(source[:, mask].sum())
    others = float(total[:, mask].sum()) - own
    return own / others if others > 0 else 0.0


def source_ts(gta: Any, name: str) -> float:
    """Recompute and return the TS; an undefined value counts as zero."""
    gta.update_source(name)
    ts = float(gta.roi.get_source_by_name(name)["ts"])
    return ts if np.isfinite(ts) else 0.0


def find_weak(gta: Any, names: list[str], settings: Settings) -> dict:
    """Return {name: {ts, excess}} for sources failing either criterion."""
    total = gta.model_counts_map()
    pixels = total.geom.to_image().get_coord().skycoord
    weak = {}
    for name in names:
        position = gta.roi.get_source_by_name(name).skydir
        mask = pixels.separation(position).deg <= settings.excess_radius
        excess = excess_fraction(gta.model_counts_map(name).data, total.data, mask)
        ts = source_ts(gta, name)
        if ts < settings.ts_fix or excess < settings.excess_fraction_min:
            weak[name] = {"ts": ts, "excess": excess}
    return weak
