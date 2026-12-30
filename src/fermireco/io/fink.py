"""Reading Fink alerts from the Kafka livestream."""

from dataclasses import dataclass

import pandas as pd

from ..exceptions import AlertError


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
