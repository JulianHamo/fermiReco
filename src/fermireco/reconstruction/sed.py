"""Spectral energy distribution of the target."""

import json
from pathlib import Path
from typing import Any, cast

import numpy as np
from astropy.table import Table

from ..exceptions import AnalysisError
from ..settings import Settings
from .ebl import OpticalDepth, bin_transmission

QUANTITIES = ("dnde", "e2dnde")


def sed_bins(
    log_energies: Any, analysis_per_decade: int, sed_per_decade: int
) -> list[float]:
    """Pick SED edges among the analysis edges, as Fermipy requires."""
    if analysis_per_decade % sed_per_decade:
        raise AnalysisError("SED bins must merge a whole number of bins")
    step = analysis_per_decade // sed_per_decade
    edges = [float(x) for x in log_energies[::step]]
    if edges[-1] < float(log_energies[-1]):
        edges.append(float(log_energies[-1]))
    return edges


def compute_sed(gta: Any, target: str, settings: Settings) -> dict:
    """Run Fermipy's SED with only the target normalisation free."""
    edges = sed_bins(
        gta.log_energies, settings.bins_per_decade, settings.sed_bins_per_decade
    )
    try:
        return cast(
            dict,
            gta.sed(
                target,
                loge_bins=edges,
                bin_index=2.0,
                use_local_index=False,
                free_background=False,
                free_radius=None,
                ul_confidence=settings.ul_confidence,
                write_fits=True,
                write_npy=True,
            ),
        )
    except Exception as exc:
        raise AnalysisError(f"SED failed: {exc}") from exc


def _number(value: float) -> float | None:
    return float(value) if np.isfinite(value) else None


def build_points(
    raw: dict,
    detected: bool,
    settings: Settings,
    redshift: float | None = None,
    tau: OpticalDepth | None = None,
) -> list[dict]:
    """Turn Fermipy's arrays into one record per energy bin.

    A bin is a flux point only if the source and the bin are significant;
    otherwise it is an upper limit. ``*_int`` values are de-absorbed.
    """
    points = []
    for i in range(len(raw["e_ctr"])):
        upper = not (detected and raw["ts"][i] >= settings.sed_bin_ts_min)
        point = {
            "e_min": float(raw["e_min"][i]),
            "e_ctr": float(raw["e_ctr"][i]),
            "e_max": float(raw["e_max"][i]),
            "ts": _number(raw["ts"][i]),
            "npred": _number(raw["npred"][i]),
            "is_upper_limit": upper,
        }
        for name in QUANTITIES:
            point[name] = None if upper else _number(raw[name][i])
            point[f"{name}_err"] = None if upper else _number(raw[f"{name}_err"][i])
            point[f"{name}_ul"] = _number(raw[f"{name}_ul95"][i]) if upper else None
        if (
            redshift is not None
            and tau is not None
            and point["e_min"] is not None
            and point["e_max"] is not None
        ):
            transmission = bin_transmission(
                tau, redshift, point["e_min"], point["e_max"]
            )
            point["tau"] = -np.log(transmission) if transmission > 0 else None
            for name in QUANTITIES:
                for suffix in ("", "_err", "_ul"):
                    value = point[name + suffix]
                    corrected = (
                        None
                        if value is None or transmission <= 0
                        else _number(value / transmission)
                    )
                    point[f"{name}_int{suffix}"] = corrected
        points.append(point)
    return points


def save_sed(directory: Path, result: dict) -> None:
    """Write the SED as JSON (with metadata) and as a CSV table."""
    (directory / "sed.json").write_text(json.dumps(result, indent=2))
    rows = [
        {k: (np.nan if v is None else v) for k, v in p.items()}
        for p in result["points"]
    ]
    Table(rows).write(directory / "sed.csv", format="ascii.csv", overwrite=True)
