"""Specification of the Fink trigger (no Kafka, no Science Tools)."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from astropy.io import fits

from fermireco.exceptions import AlertError, ConfigurationError
from fermireco.io.fink import TOPIC, parse_alert
from fermireco.sources import match_source
from fermireco.trigger import worker
from fermireco.trigger.listener import handle_packet, listen
from fermireco.trigger.queue import TriggerQueue

NAME = "4FGL J1256.1-0547"
PACKET = json.loads((Path(__file__).parent / "alert_3c279.json").read_text())
NOW = datetime(2026, 12, 30, tzinfo=UTC)


def packet(candid, when=None):
    """The sample alert, observed at ``when`` (default: now)."""
    when = when or datetime.now(UTC)
    jd = when.timestamp() / 86400 + 2440587.5
    candidate = PACKET["candidate"] | {"candid": candid, "jd": jd}
    return PACKET | {"candidate": candidate}


@pytest.fixture
def catalog(tmp_path):
    columns = [
        fits.Column("Source_Name", "18A", array=[NAME, "4FGL J0000.0+0000"]),
        fits.Column("RA_Counterpart", "D", array=[194.046527, float("nan")]),
        fits.Column("DEC_Counterpart", "D", array=[-5.789313, float("nan")]),
    ]
    table = fits.BinTableHDU.from_columns(columns, name="LAT_Point_Source_Catalog")
    path = tmp_path / "cat.fits"
    fits.HDUList([fits.PrimaryHDU(), table]).writeto(path)
    return path


@pytest.fixture
def queue(tmp_path):
    return TriggerQueue(tmp_path / "state" / "queue.db")


def add(queue, candid, now=NOW, source=NAME, delay=0.0):
    return queue.add(parse_alert(packet(candid, NOW)), source, now, 24.0, delay)


def test_parse_and_topic():
    assert TOPIC == "fink_blazar_high_state_ztf"
    assert parse_alert(PACKET).candid == "1"
    with pytest.raises(AlertError):
        parse_alert({"objectId": "x"})


def test_match(catalog):
    assert match_source(catalog, 194.0466, -5.7893, 5.0) == NAME
    assert match_source(catalog, 194.0415, -5.7887, 5.0) is None


def test_one_analysis_per_source_per_cooldown(queue):
    assert add(queue, 1) == "pending"
    assert add(queue, 1) == "seen"
    assert add(queue, 2) == "duplicate"
    assert add(queue, 3, NOW + timedelta(hours=25)) == "pending"
    assert add(queue, 4, source=None) == "unmatched"


def test_delay_retry_and_recovery(queue):
    add(queue, 1, delay=2.0)
    assert queue.claim(NOW) is None
    later = NOW + timedelta(hours=3)
    first = queue.claim(later)
    queue.finish(first, False, later, 2, 1.0)
    assert queue.claim(later) is None  # waits before retrying
    second = queue.claim(later + timedelta(hours=2))
    queue.recover()  # as after a crash
    assert queue.rows()[0]["status"] == "pending"
    queue.finish(second, False, later, 2, 1.0)
    assert queue.rows()[0]["status"] == "failed"


def test_worker(queue, tmp_path, monkeypatch):
    monkeypatch.setattr(worker, "report_visibility", lambda *a: None)
    add(queue, 1, datetime.now(UTC))
    calls = []

    def runner(source, redshift, options):
        calls.append((source, redshift))
        return 0, "results/run"

    options = worker.WorkerOptions()
    assert worker.process_next(queue, options, {NAME: 0.536}, runner)
    assert not worker.process_next(queue, options, {}, runner)
    assert calls == [(NAME, 0.536)]
    assert queue.rows()[0]["status"] == "done"


def test_redshift_table(tmp_path):
    path = tmp_path / "z.csv"
    path.write_text(f"source,redshift\n{NAME},0.536\n")
    assert worker.load_redshifts(path) == {NAME: 0.536}
    path.write_text("name,z\na,1\n")
    with pytest.raises(ConfigurationError):
        worker.load_redshifts(path)


def test_listener_survives_a_bad_alert(queue, catalog):
    class Consumer:
        messages = [{"bad": 1}, None, packet(7)]
        closed = False

        def poll(self, timeout):
            if not self.messages:
                raise KeyboardInterrupt
            return TOPIC, self.messages.pop(0), ""

        def close(self):
            self.closed = True

    consumer = Consumer()
    listen(consumer, queue, catalog)
    assert consumer.closed
    assert [r["status"] for r in queue.rows()] == ["pending"]
    assert handle_packet(packet(8), queue, catalog) == "duplicate"


def test_old_alerts_are_not_analysed(queue):
    old = parse_alert(packet(1, NOW - timedelta(days=5)))
    assert queue.add(old, NAME, NOW, 24.0, 0.0) == "stale"
    assert queue.claim(NOW) is None
