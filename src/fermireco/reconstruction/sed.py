"""Spectral energy distribution of the target."""

from typing import Any, cast

from ..exceptions import AnalysisError
from ..settings import Settings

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
