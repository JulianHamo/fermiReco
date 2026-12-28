"""Specification of Phase 10: make these tests pass (no Science Tools needed)."""

import json
import os
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from astropy.coordinates import SkyCoord

from fermireco import pipeline
from fermireco.exceptions import ConfigurationError
from fermireco.io.writer import create_run_dir, load_request
from fermireco.logging_setup import capture_console
from fermireco.main import parse_tmax
from fermireco.request import RunRequest
from fermireco.settings import Settings
from fermireco.sources import bodies_in_roi

GEMINGA = SkyCoord(98.476, 17.770, unit="deg")


def utc(*args):
    return datetime(*args, tzinfo=UTC)


def request(redshift=None):
    return RunRequest(
        "4FGL J0633.9+1746",
        utc(2026, 12, 24, 16),
        utc(2026, 12, 27, 16),
        None,
        None,
        Settings(),
        redshift,
    )


def test_request_round_trip_and_unique_folders(tmp_path):
    first = create_run_dir(tmp_path, request(0.5))
    second = create_run_dir(tmp_path, request(0.5))
    assert first != second
    assert load_request(first) == request(0.5)
    with pytest.raises(ConfigurationError):
        load_request(tmp_path)


def test_tmax():
    assert parse_tmax("2026-01-02T03:00:00") == utc(2026, 1, 2, 3)
    assert parse_tmax(None) is None
    for bad in ("yesterday", "2999-01-01", "2001-01-01"):
        with pytest.raises(ConfigurationError):
            parse_tmax(bad)


def test_moon_is_flagged():
    messages = bodies_in_roi(request().tmin, request().tmax, GEMINGA, 15.0)
    assert len(messages) == 1 and "Moon" in messages[0]
    pole = SkyCoord(0, 89, unit="deg")
    assert bodies_in_roi(request().tmin, request().tmax, pole, 15.0) == []


def fake_steps(monkeypatch, fail_sed=False):
    def sed(*args):
        if fail_sed:
            raise RuntimeError("boom")
        return {"points": []}

    fit = {"fit": {}, "target": {"classification": "detection"}}
    monkeypatch.setattr(pipeline, "fit_target", lambda *a: dict(fit))
    monkeypatch.setattr(pipeline, "make_sed", sed)
    monkeypatch.setattr(pipeline, "make_photons", lambda *a: {"n": 1})
    return SimpleNamespace(
        roi=SimpleNamespace(skydir=GEMINGA), load_roi=lambda name: None
    )


def read(run_dir):
    return json.loads((run_dir / "results.json").read_text())


def test_results_hold_everything(tmp_path, monkeypatch):
    gta = fake_steps(monkeypatch)
    assert pipeline.analyse(gta, tmp_path, request()) == []
    result = read(tmp_path)
    assert {"metadata", "fit", "target", "sed", "photons"} <= set(result)
    assert result["metadata"]["settings"]["evclass"] == 128
    assert result["metadata"]["warnings"]


def test_a_failed_sed_keeps_the_photons(tmp_path, monkeypatch):
    gta = fake_steps(monkeypatch, fail_sed=True)
    assert pipeline.analyse(gta, tmp_path, request()) == ["sed"]
    result = read(tmp_path)
    assert result["photons"] == {"n": 1} and "sed" not in result
    # Rerunning only the SED clears the error and keeps the rest.
    gta = fake_steps(monkeypatch)
    assert pipeline.analyse(gta, tmp_path, request(), "sed") == []
    assert read(tmp_path)["errors"] == {}


def test_rerun_needs_a_fit(tmp_path, monkeypatch):
    with pytest.raises(ConfigurationError):
        pipeline.analyse(fake_steps(monkeypatch), tmp_path, request(), "sed")


def test_console_capture(tmp_path):
    with capture_console(tmp_path / "console.log"):
        os.write(1, b"from C++\n")
        os.write(2, b"an error\n")
    text = (tmp_path / "console.log").read_text()
    assert "from C++" in text and "an error" in text
