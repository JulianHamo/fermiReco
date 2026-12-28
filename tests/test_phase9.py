"""Specification of Phase 9: make these tests pass (no Science Tools needed)."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from astropy.coordinates import SkyCoord
from astropy.table import Table

from fermireco.plotting import plot_histogram, save_figure
from fermireco.reconstruction import photons
from fermireco.settings import Settings
from fermireco.timeutils import met_to_utc, utc_to_met

TARGET = "4FGL J0633.9+1746"


def events():
    table = Table(
        {
            "ENERGY": [150.0, 2000.0, 90000.0, 500000.0],
            "RA": [10.0, 10.5, 11.0, 40.0],
            "DEC": [0.0] * 4,
            "TIME": [8.0e8] * 4,
            TARGET: [0.99, 0.97, 0.5, 0.999],
        }
    )
    table.meta["EXTNAME"] = "EVENTS"
    return table


class FakeAnalysis:
    def __init__(self, stages):
        self.stages, self.calls = stages, []
        self.roi = SimpleNamespace(skydir=SkyCoord(10, 0, unit="deg"))

    def compute_srcprob(self, xmlfile=None, overwrite=False):
        self.calls.append((xmlfile, overwrite))
        events().write(self.stages / "ft1_srcprob_00.fits")


def analyse(tmp_path):
    events().write(tmp_path / "ft1_00.fits")
    fake = FakeAnalysis(tmp_path)
    return fake, photons.analyse_photons(fake, TARGET, Settings(), tmp_path)


def test_time_round_trip():
    when = datetime(2026, 12, 26, 12, 30, tzinfo=UTC)
    assert met_to_utc(utc_to_met(when)).startswith("2026-12-26T12:30:00")


def test_final_model_is_used(tmp_path):
    fake, _ = analyse(tmp_path)
    assert fake.calls == [("final", True)]


def test_selection_and_most_energetic(tmp_path):
    _, result = analyse(tmp_path)
    # The 500 GeV event is 30 degrees away, outside the ROI.
    assert (result["n_photons"], result["n_associated"]) == (3, 2)
    assert sum(result["counts_all"]) == 3
    assert sum(result["counts_associated"]) == 2
    assert len(result["edges_mev"]) == 17
    best = result["most_energetic"]
    assert best["energy_mev"] == 2000
    assert best["probability"] == pytest.approx(0.97)
    json.dumps(result, allow_nan=False)


def test_no_associated_photon():
    none = photons.associated(events(), TARGET, 0.9999)
    assert photons.most_energetic(none, TARGET) is None


def test_files(tmp_path):
    _, result = analyse(tmp_path)
    photons.save_photons(tmp_path, result)
    figure = plot_histogram(
        result["edges_mev"],
        result["counts_all"],
        "a",
        "black",
        "test",
    )
    save_figure(figure, tmp_path / "sed")
    for name in ("histograms.csv", "sed.png", "sed.pdf"):
        assert (tmp_path / name).stat().st_size > 0
