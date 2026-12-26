"""Specification of Phase 2: make these tests pass."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from fermireco.exceptions import ConfigurationError, SourceNameError
from fermireco.io.writer import slug
from fermireco.main import main
from fermireco.settings import load_settings
from fermireco.sources import normalise_name
from fermireco.timeutils import time_window

NAME = "4FGL J1256.1-0547"


# Step 1: names and time window (io/fermi.py, io/writer.py)
@pytest.mark.parametrize("text", [NAME, "J1256.1-0547", " 4FGL  J1256.1-0547 "])
def test_normalise(text):
    assert normalise_name(text) == NAME


@pytest.mark.parametrize("text", ["3C 279", "4FGL J1234.5+6789", "4FGL J2500.0+0000"])
def test_rejects(text):
    with pytest.raises(SourceNameError):
        normalise_name(text)


def test_slug():
    assert slug(NAME) == "4FGL_J1256.1m0547"


def test_window():
    now = datetime(2026, 1, 2, tzinfo=UTC)
    assert time_window(3, now) == (now - timedelta(days=3), now)


# Step 2: settings (settings.py)
def test_defaults_and_override(tmp_path):
    assert load_settings().zmax == 90.0
    path = tmp_path / "s.toml"
    path.write_text("zmax = 100")
    assert load_settings(path).zmax == 100.0


@pytest.mark.parametrize(
    "text", ["zmaxx = 1", 'zmax = "90"', "emin = -1", "window_days = -1"]
)
def test_bad_settings(tmp_path, text):
    path = tmp_path / "s.toml"
    path.write_text(text)
    with pytest.raises(ConfigurationError):
        load_settings(path)


# Step 3: command line, run folder and log (main.py, io/writer.py)
def test_analyze_creates_run(tmp_path):
    args = ["analyze", "4FGL", "J1256.1-0547", "--output", str(tmp_path)]
    assert main(args) == 0
    record = json.loads(next(tmp_path.rglob("run.json")).read_text())
    assert record["source"] == NAME
    assert next(tmp_path.rglob("pipeline.log")).stat().st_size > 0


def test_half_position_fails(tmp_path):
    args = ["analyze", "J1256.1-0547", "--ra", "1", "--output", str(tmp_path)]
    assert main(args) == 2
    assert not list(tmp_path.iterdir())
