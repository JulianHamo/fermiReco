"""Specification of the observability phase (offline, real astronomy)."""

import json
import logging
from datetime import UTC, date, datetime

import numpy as np
import pytest
from astropy.coordinates import SkyCoord
from astropy.time import Time

from fermireco.exceptions import ConfigurationError
from fermireco.main import main
from fermireco.observability.observability import (
    Criteria,
    classify,
    compute_night,
    current_night,
    get_observatory,
    moon_state,
    summarise,
)

CTAON = get_observatory("Roque de los Muchachos")
EVENING = date(2026, 12, 29)


def night(ra, dec, criteria=None):
    target = SkyCoord(ra, dec, unit="deg")
    if criteria is None:
        criteria = Criteria()
    return summarise(compute_night(target, CTAON, EVENING, criteria), criteria)


def test_sites():
    assert CTAON.info.name == "Roque de los Muchachos, La Palma"
    assert get_observatory("veritas").info.name == "veritas"
    with pytest.raises(ConfigurationError):
        get_observatory("nowhere")


def test_no_timezone(caplog):
    with caplog.at_level(logging.WARNING):
        get_observatory("", lat=44.0, lon=1.2)
    assert "Timezone not filled in, assuming UTC" in caplog.text


def test_invalid_timezone(caplog):
    with caplog.at_level(logging.WARNING):
        get_observatory("", lat=44.0, lon=1.2, timezone="Invalid")
    assert "Timezone not found, assuming UTC" in caplog.text


def test_night_types():
    kinds = classify(np.array([10, -3, -9, -15, -30]))
    assert list(kinds) == ["day", "no-sun", "civil", "nautical", "astronomical"]


def test_after_midnight_belongs_to_the_previous_evening():
    early = datetime(2026, 12, 30, 3, tzinfo=UTC)
    assert current_night(CTAON, early) == EVENING


def test_moon():
    fraction, phase = moon_state(Time("2026-12-24T01:30:00"))
    assert fraction > 0.98 and phase == "full Moon"
    fraction, phase = moon_state(Time("2026-12-09T01:00:00"))
    assert fraction < 0.02 and phase == "new Moon"


def test_3c279_is_observable_before_dawn():
    result = night(194.04, -5.79)
    assert result["observable"] == "yes"
    assert 1 < result["hours"] < 5
    assert result["intervals_local"][0][0].startswith("2026-12-30T0")


def test_southern_source_is_not():
    result = night(100.0, -75.0)
    assert result["observable"] == "no"
    assert "below" in result["reason"]


def test_moon_cut_reduces_the_time():
    strict = Criteria(max_moon_illumination=0.1)
    assert night(194.04, -5.79, strict)["hours"] < night(194.04, -5.79)["hours"]


def test_command_writes_report(tmp_path, capsys):
    args = [
        "observe",
        "test",
        "--ra",
        "194.04",
        "--dec",
        "-5.79",
        "--date",
        "2026-12-29",
        "--output",
        str(tmp_path),
    ]
    assert main(args) == 0
    assert "Observable: yes" in capsys.readouterr().out
    folder = next(tmp_path.glob("*/*"))
    report = json.loads((folder / "observability.json").read_text())
    assert report["observatory"]["name"] == "Roque de los Muchachos, La Palma"
    for name in ("observability.png", "observability.pdf"):
        assert (folder / name).stat().st_size > 0
