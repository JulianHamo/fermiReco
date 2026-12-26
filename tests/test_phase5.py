"""Specification of Phase 5: make these tests pass (no Science Tools needed)."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from fermireco.exceptions import AnalysisError
from fermireco.reconstruction.reconstructor import check_roi, run_setup, summarise_roi

TARGET = "4FGL J1256.1-0547"


class Source(dict):
    def __init__(self, name, npred, offset=None, diffuse=False):
        super().__init__(npred=np.float32(npred), offset=offset)
        self.name, self.diffuse = name, diffuse


class FakeAnalysis:
    def __init__(self):
        self.calls = []
        self.roi = SimpleNamespace(
            sources=[
                Source(TARGET, 20, np.float64(0.0)),
                Source("near", 5, np.float64(14.0)),
                Source("far", 30, np.float64(18.0)),
                Source("galdiff", 800, diffuse=True),
            ]
        )

    def setup(self):
        self.calls.append("setup")

    def write_roi(self, name):
        self.calls.append(f"write_roi {name}")

    def counts_map(self):
        return SimpleNamespace(data=np.full((2, 3, 3), 50.0))


def test_summary():
    summary = summarise_roi(FakeAnalysis(), TARGET, 15.0)
    assert summary["counts_observed"] == 900
    assert summary["counts_predicted"] == 855
    assert (summary["n_sources"], summary["n_inside_roi"]) == (3, 2)
    assert summary["target"] == {"name": TARGET, "npred": 20, "offset": 0}
    assert list(summary["brightest"])[0] == "far"
    json.dumps(summary)  # no NumPy types left


def test_missing_target():
    with pytest.raises(AnalysisError):
        summarise_roi(FakeAnalysis(), "absent", 15.0)


def summary(observed=100.0, predicted=100.0, npred=10.0):
    return {
        "counts_observed": observed,
        "counts_predicted": predicted,
        "target": {"npred": npred},
    }


def test_checks():
    assert check_roi(summary()) == []
    assert len(check_roi(summary(predicted=300.0, npred=0.2))) == 2
    with pytest.raises(AnalysisError):
        check_roi(summary(observed=0.0))


def test_run_setup():
    fake = FakeAnalysis()
    gta, result = run_setup("c.yaml", TARGET, 15.0, factory=lambda c: fake)
    assert gta is fake
    assert fake.calls == ["setup", "write_roi setup"]
    assert result["warnings"] == []


def test_setup_errors_are_wrapped():
    def broken(config):
        raise RuntimeError("gtbin crashed")

    with pytest.raises(AnalysisError):
        run_setup("c.yaml", TARGET, 15.0, factory=broken)
