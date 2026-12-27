"""Extragalactic background light absorption."""

from collections.abc import Callable

import numpy as np

# (redshift, energies in MeV) -> optical depths
OpticalDepth = Callable[[float, np.ndarray], np.ndarray]


def optical_depth(model: str) -> OpticalDepth:
    """Return the optical depth function of an ebltable model."""
    from ebltable.tau_from_model import OptDepth

    table = OptDepth.readmodel(model=model)

    def tau(redshift: float, energies: np.ndarray) -> np.ndarray:
        return np.ravel(table.opt_depth(redshift, energies / 1e6))  # TeV

    return tau


def bin_transmission(
    tau: OpticalDepth, redshift: float, emin: float, emax: float
) -> float:
    """Fraction of an E^-2 spectrum's photons that survive in one bin."""
    energies = np.geomspace(emin, emax, 50)
    weights = 1.0 / energies
    return float(np.average(np.exp(-tau(redshift, energies)), weights=weights))
