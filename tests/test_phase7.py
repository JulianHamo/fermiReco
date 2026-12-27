"""Specification of Phase 7: make these tests pass (no Science Tools needed)."""

import json
from types import SimpleNamespace

import pytest

from fermireco.reconstruction.parameters import (
    extract_parameters,
    photon_index,
    spectral_parameters,
)


def parameter(source, name, value, scale, free, is_norm=False):
    return {
        "src_name": source,
        "par_name": name,
        "value": value,
        "scale": scale,
        "error": 0.1,
        "free": free,
        "is_norm": is_norm,
    }


class FakeAnalysis:
    def __init__(self, fail=False):
        self.fail, self.updated = fail, []
        self.entry = {
            "SpectrumType": "PowerLaw",
            "npred": 40.0,
            "flux": 2e-7,
            "flux_err": 3e-8,
            "flux_ul95": 4e-7,
            "eflux": 1e-4,
            "eflux_err": 2e-5,
            "eflux_ul95": float("nan"),
        }
        self.roi = SimpleNamespace(get_source_by_name=lambda n: self.entry)

    def update_source(self, name):
        self.updated.append(name)
        if self.fail:
            raise RuntimeError("infinite value")

    def get_params(self):
        return [
            parameter("t", "Prefactor", 2.0, 1e-12, True, True),
            parameter("t", "Index", 2.1, -1.0, False),
            parameter("other", "Index", 3.0, -1.0, True),
        ]


def test_parameters_are_physical_values():
    found = spectral_parameters(FakeAnalysis(), "t")
    assert set(found) == {"Prefactor", "Index"}
    assert found["Prefactor"]["value"] == pytest.approx(2e-12)
    assert found["Prefactor"]["error"] == pytest.approx(1e-13)
    assert found["Index"]["error"] is None
    assert photon_index(found)["value"] == pytest.approx(2.1)


def test_detection():
    fake = FakeAnalysis()
    result = extract_parameters(fake, "t", 30.0, 25.0)
    assert fake.updated == ["t"]
    assert result["classification"] == "detection"
    assert result["flux"] == 2e-7
    assert result["flux_ul95"] is None


def test_upper_limit_reports_no_flux():
    result = extract_parameters(FakeAnalysis(), "t", 0.3, 25.0)
    assert result["classification"] == "upper_limit"
    assert result["flux"] is None and result["eflux"] is None
    assert result["flux_ul95"] == 4e-7
    assert result["eflux_ul95"] is None
    json.dumps(result, allow_nan=False)


def test_update_failure_is_not_fatal():
    result = extract_parameters(FakeAnalysis(fail=True), "t", 30.0, 25.0)
    assert result["classification"] == "detection"
