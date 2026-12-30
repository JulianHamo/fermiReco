"""Receive alerts and queue them. Never runs an analysis itself."""

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from ..exceptions import AlertError
from ..io.fink import parse_alert
from ..sources import match_source
from .queue import TriggerQueue

log = logging.getLogger(__name__)


def handle_packet(
    packet: pd.DataFrame,
    queue: TriggerQueue,
    catalog: Path,
    cooldown_hours: float = 24.0,
    delay_hours: float = 0.0,
    radius_arcsec: float = 5.0,
    max_age_hours: float = 72.0,
) -> str:
    """Match an alert to 4FGL and queue it; return the decision."""
    alert = parse_alert(packet)
    source = match_source(alert.object_id, catalog)
    status = queue.add(
        alert, source, datetime.now(UTC), cooldown_hours, delay_hours, max_age_hours
    )
    log.info(
        "Alert %s (%s): %s -> %s",
        alert.candid,
        alert.object_id,
        source or "no 4FGL match",
        status,
    )
    return status


def listen(consumer: Any, queue: TriggerQueue, catalog: Path, **options: float) -> None:
    """Poll until interrupted. A bad alert must not stop the listener."""
    try:
        while True:
            _, packet, _ = consumer.poll(timeout=10)
            if packet is None:
                continue
            try:
                handle_packet(packet, queue, catalog, **options)
            except AlertError as exc:
                log.error("%s", exc)
    except KeyboardInterrupt:
        log.info("Listener stopped")
    finally:
        consumer.close()
