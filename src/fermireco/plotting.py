"""Publication figures. No analysis happens here."""

from pathlib import Path
from typing import Any

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def _draw(
    axis: Any,
    points: list[dict],
    suffix: str,
    label: str,
    color: str,
    filled: bool,
) -> None:
    style = {
        "color": color,
        "linestyle": "none",
        "markerfacecolor": color if filled else "white",
    }
    for upper in (False, True):
        key = f"e2dnde{suffix}{'_ul' if upper else ''}"
        chosen = [
            p for p in points if p["is_upper_limit"] is upper and p.get(key) is not None
        ]
        if not chosen:
            continue
        x = [p["e_ctr"] for p in chosen]
        y = [p[key] for p in chosen]
        xerr = [
            [p["e_ctr"] - p["e_min"] for p in chosen],
            [p["e_max"] - p["e_ctr"] for p in chosen],
        ]
        if upper:
            axis.errorbar(
                x,
                y,
                xerr=xerr,
                yerr=[0.4 * v for v in y],
                uplims=True,
                marker="",
                label=f"{label}, 95% upper limit",
                **style,
            )
        else:
            axis.errorbar(
                x,
                y,
                xerr=xerr,
                marker="o",
                label=label,
                yerr=[p[f"e2dnde{suffix}_err"] or 0.0 for p in chosen],
                **style,
            )


def plot_sed(
    points: list[dict],
    title: str,
    tau_max: float,
    figure: Any | None = None,
) -> Any:
    """Plot the SED."""
    if figure is None:
        figure, axis = plt.subplots(figsize=(6.5, 4.5))
    else:
        axis = figure.gca()
    _draw(axis, points, "", "Observed", "black", True)
    corrected = [p for p in points if p.get("tau") is not None and p["tau"] <= tau_max]
    _draw(axis, corrected, "_int", "EBL corrected", "tab:red", False)
    axis.set(
        xscale="log",
        yscale="log",
        title=title,
        xlabel="Energy [MeV]",
        ylabel=r"$E^2\,dN/dE$ [MeV cm$^{-2}$ s$^{-1}$]",
    )
    if axis.get_legend_handles_labels()[0]:
        axis.legend(frameon=False, fontsize="small")
    figure.tight_layout()
    return figure


def plot_histogram(
    edges: list[float],
    counts: list[int],
    title: str,
    color: str,
    label: str,
    figure: Any = None,
) -> Any:
    """Plot a photon energy histogram."""
    if figure is None:
        figure, axis = plt.subplots(figsize=(6.5, 4.5))
    else:
        axis = figure.gca()
    axis.stairs(counts, edges, color=color, label=label, linewidth=1.5)
    axis.errorbar(
        (np.array(edges[:-1]) + np.array(edges[1:])) / 2,
        counts,
        yerr=np.sqrt(counts),
        ls="",
        marker="",
        color=color,
        alpha=0.7,
    )
    axis.set(
        xscale="log",
        title=title,
        xlabel="Reconstructed energy [MeV]",
        ylabel="Photons per bin",
    )
    axis.legend(loc="upper right")
    if sum(counts):
        axis.set_yscale("log")
        axis.set_ylim(bottom=0.5)
    else:
        axis.text(0.85, 0.75, f"No {label}", transform=axis.transAxes, ha="center")
    figure.tight_layout()
    return figure


def save_figure(
    figure: Any, path: Path, extensions: tuple[str, ...] = ("png", "pdf")
) -> None:
    for extension in extensions:
        figure.savefig(f"{path}.{extension}", dpi=300)
    plt.close(figure)
