"""Specification of Phase 8: make these tests pass (no Science Tools needed)."""

import json

import numpy as np
import pytest

from fermireco.main import main
from fermireco.plotting import plot_sed, save_figure
from fermireco.reconstruction import ebl, sed
from fermireco.settings import Settings


def constant_tau(redshift, energies):
    return np.full(len(energies), 1.0)


def raw_sed():
    raw = {
        "e_min": [100.0, 1000.0],
        "e_ctr": [316.0, 3160.0],
        "e_max": [1000.0, 10000.0],
        "ts": [30.0, 1.0],
        "npred": [9.0, 0.5],
    }
    for name in ("dnde", "e2dnde"):
        raw[name] = [2.0, 1.0]
        raw[f"{name}_err"] = [0.5, 0.5]
        raw[f"{name}_ul95"] = [3.0, 4.0]
    return {k: np.array(v) for k, v in raw.items()}


def test_bins_are_taken_from_the_analysis():
    edges = sed.sed_bins(np.linspace(2, 6, 33), 8, 2)
    assert edges == pytest.approx(np.linspace(2, 6, 9))


def test_transmission():
    value = ebl.bin_transmission(constant_tau, 0.5, 100.0, 1000.0)
    assert value == pytest.approx(np.exp(-1))


def test_points_and_limits():
    points = sed.build_points(raw_sed(), True, Settings())
    assert [p["is_upper_limit"] for p in points] == [False, True]
    assert points[0]["e2dnde"] == 2 and points[0]["e2dnde_ul"] is None
    assert points[1]["e2dnde"] is None and points[1]["e2dnde_ul"] == 4
    assert "tau" not in points[0]


def test_non_detection_gives_only_limits():
    points = sed.build_points(raw_sed(), False, Settings())
    assert all(p["is_upper_limit"] and p["dnde"] is None for p in points)


def test_ebl_correction():
    points = sed.build_points(raw_sed(), True, Settings(), 0.5, constant_tau)
    assert points[0]["tau"] == pytest.approx(1)
    assert points[0]["e2dnde_int"] == pytest.approx(2 * np.e)
    assert points[1]["e2dnde_int_ul"] == pytest.approx(4 * np.e)
    assert points[1]["e2dnde_int"] is None


def test_files(tmp_path):
    points = sed.build_points(raw_sed(), True, Settings(), 0.5, constant_tau)
    sed.save_sed(tmp_path, {"points": points})
    figure = plot_sed(points, "test", tau_max=4)
    save_figure(figure, tmp_path / "sed")
    for name in ("sed.json", "sed.csv", "sed.png", "sed.pdf"):
        assert (tmp_path / name).stat().st_size > 0
    json.loads((tmp_path / "sed.json").read_text())


def test_dominguez_table():
    pytest.importorskip("ebltable")
    energies = np.array([1e3, 1e5, 3e5])  # MeV
    low, mid, high = ebl.optical_depth("dominguez")(0.536, energies)
    assert low < 0.01
    assert 0.1 < mid < 3 and high > mid


def test_bad_redshift(tmp_path):
    args = ["analyze", "J1256.1-0547", "--redshift", "-1", "--output", str(tmp_path)]
    assert main(args) == 2
