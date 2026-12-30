"""Reading Fink alerts from the Kafka livestream."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Alert:
    """The parts of a ZTF alert that the trigger uses."""

    candid: str
    object_id: str
    ra: float
    dec: float
    jd: float
    score: float
