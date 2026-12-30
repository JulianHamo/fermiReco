"""Reading Fink alerts from the Kafka livestream."""

from dataclasses import dataclass
from typing import Any

import pandas as pd

from ..exceptions import AlertError

TOPIC = "fink_blazar_high_state_ztf"


@dataclass(frozen=True)
class Alert:
    """The parts of a ZTF alert that the trigger uses."""

    candid: str
    object_id: str
    ra: float
    dec: float
    jd: float
    score: float | None


def parse_alert(packet: pd.DataFrame) -> Alert:
    """Extract an Alert from a decoded Fink packet."""
    try:
        candidate = packet["candidate"]
        candid = packet.get("candid", candidate.get("candid"))
        if candid is None:
            raise KeyError("candid")
        return Alert(
            str(candid),
            str(packet["objectId"]),
            float(candidate["ra"]),
            float(candidate["dec"]),
            float(candidate["jd"]),
            None,  # Stub: Change for the right field
        )
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise AlertError(f"Incomplete alert: {exc!r}") from exc


def open_consumer(topic: str = TOPIC) -> Any:
    """Connect with the credentials saved by fink-client registration."""
    from fink_client.configuration import load_credentials
    from fink_client.consumer import AlertConsumer

    saved = load_credentials(survey="ztf")
    config = {"bootstrap.servers": saved["servers"], "group.id": saved["groupid"]}
    for key in ("username", "password"):
        if saved.get(key):
            config[key] = saved[key]
    return AlertConsumer(topics=[topic], config=config, survey="ztf")
