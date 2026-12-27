"""Likelihood fit of the spectral shape of the ROI's sources"""

import logging
from collections.abc import Callable
from typing import Any

import numpy as np

from ..exceptions import AnalysisError
from ..settings import Settings

log = logging.getLogger(__name__)

DIFFUSE = ("galdiff", "isodiff")


def snapshot(gta: Any) -> dict:
    """Remember every parameter as {(source, parameter): (value, scale)}."""
    return {
        (p["src_name"], p["par_name"]): (p["value"], p["scale"])
        for p in gta.get_params()
    }


def restore(
    gta: Any,
    saved: dict,
    *sources: str,
    keep_norm: bool = False,
) -> None:
    """Put sources back to their saved values (optionally not their norms).

    get_params() is slow with many sources, so it is called only once.
    """
    for p in gta.get_params():
        source = p["src_name"]
        if source not in sources or (keep_norm and p["is_norm"]):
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
    gta: Any,
    label: str,
    tol: float,
    save: Callable[[str, dict], None],
    optimizer: str = "MINUIT",
) -> dict:
    """Fit with the current free parameters and record the outcome."""
    n_free = len(gta.get_params(freeonly=True))
    log.info("Stage %s: %d free parameters, %s, tol=%g", label, n_free, optimizer, tol)
    if not np.isfinite(gta.like()):
        raise AnalysisError(f"Likelihood is not finite before stage {label}")
    result = gta.fit(tol=tol, optimizer=optimizer, update=False)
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
        "optimizer": optimizer,
        "n_free": n_free,
        "success": bool(result["fit_success"]),
        "quality": int(result["fit_quality"]),
        "status": int(result["fit_status"]),
        "edm": _number(result.get("edm", np.nan)),
        "loglike": (_number(result["loglike"]) if result["fit_success"] else None),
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


def read_ts(gta: Any, name: str) -> float:
    """TS at the current values: meaningful only if the norm is fitted."""
    ts = float(gta.like.Ts2(name, reoptimize=False))
    return ts if np.isfinite(ts) else 0.0


def fill_source(gta: Any, name: str) -> None:
    """Update Fermipy's flux and npred entries; a failure is not fatal."""
    try:
        gta.update_source(name)
    except RuntimeError as exc:
        log.warning("Could not update %s: %s", name, exc)


def measure_ts(gta: Any, name: str, tol: float) -> float:
    """Fit the norm (and the diffuse norms), read TS, then undo the fit."""
    before = snapshot(gta)
    free_only(gta, [], [name])
    gta.fit(tol=tol, update=False)
    ts = read_ts(gta, name)
    for changed in (name, *DIFFUSE):
        restore(gta, before, changed)
    return ts


def find_weak(gta: Any, names: list[str], settings: Settings) -> dict:
    """Return {name: {ts, excess}} for sources failing either criterion."""
    total = gta.model_counts_map()
    pixels = total.geom.to_image().get_coord().skycoord
    weak = {}
    for name in names:
        position = gta.roi.get_source_by_name(name).skydir
        separation = pixels.separation(position).deg
        excess = None
        if separation.min() <= settings.binsz:
            excess = excess_fraction(
                gta.model_counts_map(name).data,
                total.data,
                separation <= settings.excess_radius,
            )
        ts = measure_ts(gta, name, settings.tol_later)
        if ts < settings.ts_fix or (
            excess is not None and excess < settings.excess_fraction_min
        ):
            weak[name] = {"ts": ts, "excess": excess}
    return weak


def run_fit(
    gta: Any, target: str, settings: Settings, save: Callable[[str, dict], None]
) -> dict:
    """Run stages A to D and summarise them."""
    catalogue = snapshot(gta)
    inside = [
        s.name
        for s in gta.roi.sources
        if not s.diffuse and s.name != target and s["offset"] <= settings.roi_radius
    ]

    records = []
    if settings.run_stage_a:
        free_only(gta, [target, *inside], [])
        a = run_stage(
            gta,
            "A",
            settings.tol_stage_a,
            save,
            settings.optimizer_stage_a,
        )
        records.append(a)

        if not (a["success"] and a["status"] == 0):
            log.warning("Stage A is not clean: restarting from catalogue values")
            for name in [target, *inside, *DIFFUSE]:
                restore(gta, catalogue, name)

    weak = find_weak(gta, inside, settings)
    for name in weak:
        restore(gta, catalogue, name)
    strong = [n for n in inside if n not in weak]
    free_only(gta, [target, *strong], [])
    b = run_stage(gta, "B", settings.tol_later, save)

    centre = gta.roi.get_source_by_name(target).skydir
    near = [
        n
        for n in strong
        if centre.separation(gta.roi.get_source_by_name(n).skydir).deg
        <= settings.near_radius
    ]
    free_only(gta, [target], near)
    c = run_stage(gta, "C", settings.tol_later, save)

    shape_free = read_ts(gta, target) >= settings.ts_detection
    if not shape_free:
        restore(gta, catalogue, target, keep_norm=True)
    free_only(gta, [target] if shape_free else [], [] if shape_free else [target])
    d = run_stage(gta, "D", settings.tol_later, save)

    ts = read_ts(gta, target)
    if shape_free and ts < settings.ts_detection:
        restore(gta, catalogue, target, keep_norm=True)
        free_only(gta, [], [target])
        d = run_stage(gta, "D", settings.tol_later, save)
        ts, shape_free = read_ts(gta, target), False

    return {
        "stages": {
            r["stage"]: {
                k: r[k] for k in ("success", "status", "quality", "loglike", "n_free")
            }
            for r in (*records, b, c, d)
        },
        "weak_sources": weak,
        "near_sources": near,
        "target_ts": ts,
        "target_shape_free": shape_free,
    }
