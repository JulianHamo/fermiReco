"""Request holder for the user inputs"""

from dataclasses import dataclass
from datetime import datetime

from .settings import Settings


@dataclass(frozen=True)
class RunRequest:
    """User query for the run."""

    source: str
    tmin: datetime
    tmax: datetime
    ra: float | None
    dec: float | None
    settings: Settings
    redshift: float | None = None
