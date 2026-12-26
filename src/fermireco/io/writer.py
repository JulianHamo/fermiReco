"""Run directories and run metadata."""

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from .. import __version__
from ..settings import Settings

SUBDIRS = ("config", "stages", "sed", "photons", "figures", "logs")


@dataclass(frozen=True)
class RunRequest:
    """User query for the run."""

    source: str
    tmin: datetime
    tmax: datetime
    ra: float | None
    dec: float | None
    settings: Settings


def slug(name: str) -> str:
    """Return a name that is safe to use as a directory."""
    return name.replace(" ", "_").replace("+", "p").replace("-", "m")


def create_run_dir(root: Path, request: RunRequest) -> Path:
    """Create a new, never-overwritten directory and record the request."""
    stamp = request.tmax.strftime("%Y%m%dT%H%M%SZ")
    run_dir = root / slug(request.source) / stamp
    run_dir.mkdir(parents=True, exist_ok=False)
    for name in SUBDIRS:
        (run_dir / name).mkdir()
    record = asdict(request) | {"package_version": __version__}
    (run_dir / "run.json").write_text(
        json.dumps(record, indent=2, default=lambda t: t.isoformat())
    )
    return run_dir
