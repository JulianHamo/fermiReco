"""Specification of Phase 3: make these tests pass."""

import io
from datetime import UTC, datetime

import numpy as np
import pytest
from astropy.io import fits

import fermireco.io.fermi.transfer as transfer
import fermireco.io.fermi.weekly as weekly
from fermireco.exceptions import DataError
from fermireco.io.fermi.products import coverage, merge_spacecraft
from fermireco.io.fermi.transfer import download
from fermireco.io.fermi.weekly import fetch_weeks, mission_weeks
from fermireco.timeutils import utc_to_met


def utc(*args):
    return datetime(*args, tzinfo=UTC)


def test_met_counts_leap_seconds():
    assert utc_to_met(utc(2008, 8, 4, 15, 43, 36)) == pytest.approx(239557417, abs=0.01)


def test_weeks():
    assert mission_weeks(utc(2025, 12, 19), utc(2025, 12, 22)) == [916]
    assert mission_weeks(utc(2026, 12, 23), utc(2026, 12, 26)) == [968, 969]


def table(name, **columns):
    cols = [fits.Column(k, "D", array=np.array(v)) for k, v in columns.items()]
    return fits.HDUList(
        [fits.PrimaryHDU(), fits.BinTableHDU.from_columns(cols, name=name)]
    )


def test_merge_and_coverage(tmp_path):
    paths = [tmp_path / "a.fits", tmp_path / "b.fits"]
    table("SC_DATA", START=[30, 60], STOP=[60, 90]).writeto(paths[0])
    table("SC_DATA", START=[0, 30], STOP=[30, 60]).writeto(paths[1])
    merged = tmp_path / "sc.fits"
    merge_spacecraft(paths, merged)
    with fits.open(merged) as hdul:
        assert list(hdul["SC_DATA"].data["START"]) == [0, 30, 60]
        assert hdul[0].header["TSTOP"] == 90

    events = tmp_path / "ev.fits"
    table("EVENTS", TIME=[10, 50, 70]).writeto(events)
    info = coverage([events], merged, 0, 100)
    assert info["covered_fraction"] == pytest.approx(0.6)
    with pytest.raises(DataError):
        coverage([events], merged, 200, 300)


class Response(io.BytesIO):
    def __init__(self, body, size):
        super().__init__(body)
        self.headers = {"Content-Length": str(size), "Last-Modified": "x"}


def fake_server(monkeypatch, payload, sent):
    calls = []

    def request(url, method="GET"):
        calls.append(method)
        return Response(b"" if method == "HEAD" else sent, len(payload))

    monkeypatch.setattr(transfer, "_request", request)
    monkeypatch.setattr(transfer.time, "sleep", lambda s: None)
    return calls


def fits_bytes():
    buffer = io.BytesIO()
    table("EVENTS", TIME=[1.0]).writeto(buffer)
    return buffer.getvalue()


def test_download_then_cache(tmp_path, monkeypatch):
    payload = fits_bytes()
    calls = fake_server(monkeypatch, payload, payload)
    target = tmp_path / "f.fits"
    assert download("u", target, "EVENTS")
    assert download("u", target, "EVENTS")
    assert calls == ["HEAD", "GET", "HEAD"]


def test_truncated_download_leaves_nothing(tmp_path, monkeypatch):
    payload = fits_bytes()
    fake_server(monkeypatch, payload, payload[:-100])
    with pytest.raises(DataError):
        download("u", tmp_path / "f.fits", "EVENTS")
    assert not list(tmp_path.iterdir())


def test_only_newest_week_may_be_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(
        weekly,
        "download",
        lambda url, target, table: "w969" not in url,
    )
    files = fetch_weeks(tmp_path, [968, 969])
    assert len(files["photon"]) == len(files["spacecraft"]) == 1
    with pytest.raises(DataError):
        fetch_weeks(tmp_path, [969, 968])
