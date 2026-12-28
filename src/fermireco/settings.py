"""Analysis settings: documented defaults, optionally overridden by TOML."""

import tomllib
from dataclasses import dataclass, replace
from pathlib import Path
from typing import get_type_hints

from .exceptions import ConfigurationError


@dataclass(frozen=True)
class Settings:
    """All tunable numbers. Energies are in MeV, angles in degrees."""

    window_days: float = 3.0  # days
    evclass: int = 128
    evtype: int = 3
    zmax: float = 90.0  # degrees
    emin: float = 100.0  # MeV
    emax: float = 1.0e6  # MeV
    binsz: float = 0.1
    bins_per_decade: int = 8
    data_radius: float = 20.0  # degrees
    roi_radius: float = 15.0  # degrees
    roi_width: float = 21.0  # degrees
    ts_fix: float = 9.0
    excess_fraction_min: float = 0.05
    excess_radius: float = 1.0  # degrees
    near_radius: float = 3.0  # degrees
    tol_stage_a: float = 1e-2
    tol_later: float = 1e-4
    ts_detection: float = 25.0
    sed_bins_per_decade: int = 2
    sed_bin_ts_min: float = 4.0
    ul_confidence: float = 0.95
    ebl_model: str = "dominguez"
    optimizer_stage_a: str = "NEWMINUIT"
    run_stage_a: bool = False
    ebl_plot_tau_max = 4.0
    srcprob_min: float = 0.95
    photon_bins_per_decade: int = 4

    def __post_init__(self) -> None:
        if not 0 < self.emin < self.emax:
            raise ConfigurationError("Need 0 < emin < emax")
        if self.window_days <= 0:
            raise ConfigurationError("window_days must be positive")
        if self.roi_width * 2**0.5 / 2 > self.data_radius:
            raise ConfigurationError("Square ROI exceeds the data circle")


def load_settings(path: Path | None = None) -> Settings:
    """Return the defaults, updated with the keys of a TOML file."""
    defaults = Settings()
    if path is None:
        return defaults
    try:
        with path.open("rb") as handle:
            values = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigurationError(f"Cannot read {path}: {exc}") from exc

    known = get_type_hints(Settings)
    for key, value in values.items():
        if key not in known:
            raise ConfigurationError(f"Unknown setting: {key}")
        expected = known[key]
        if expected is float and type(value) is int:
            values[key] = float(value)
        elif type(value) is not expected:
            raise ConfigurationError(f"{key} must be {expected.__name__}")
    return replace(defaults, **values)
