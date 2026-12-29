"""Run directories and run metadata."""

import json
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path

import yaml

from .. import __version__
from ..exceptions import ConfigurationError
from ..request import RunRequest
from ..settings import Settings

SUBDIRS = ("data", "config", "stages", "sed", "photons", "figures", "logs")


def slug(name: str) -> str:
    """Return a name that is safe to use as a directory."""
    return name.replace(" ", "_").replace("+", "p").replace("-", "m")


def create_run_dir(root: Path, request: RunRequest) -> Path:
    """Create a new, never-overwritten directory and record the request."""
    stamp = request.tmax.strftime("%Y%m%dT%H%M%SZ")
    parent = root / slug(request.source) / "runs"
    run_dir, number = parent / stamp, 1
    while run_dir.exists():
        number += 1
        run_dir = parent / f"{stamp}_{number}"
    run_dir.mkdir(parents=True, exist_ok=False)
    for name in SUBDIRS:
        (run_dir / name).mkdir()
    record = asdict(request) | {"package_version": __version__}
    (run_dir / "run.json").write_text(
        json.dumps(record, indent=2, default=lambda t: t.isoformat())
    )
    return run_dir


def write_json(path: Path, content: dict) -> None:
    """Write a machine-readable result file."""
    path.write_text(json.dumps(content, indent=2))


def write_yaml(path: Path, content: dict) -> None:
    """Write a YAML configuration, keeping the order of the sections."""
    path.write_text(yaml.safe_dump(content, sort_keys=False))


def load_request(run_dir: Path) -> RunRequest:
    """Rebuild the request of an existing run from its run.json."""
    try:
        record = json.loads((run_dir / "run.json").read_text())
        known = {f.name for f in fields(Settings)}
        settings = Settings(
            **{k: v for k, v in record["settings"].items() if k in known}
        )
        return RunRequest(
            record["source"],
            datetime.fromisoformat(record["tmin"]),
            datetime.fromisoformat(record["tmax"]),
            record["ra"],
            record["dec"],
            settings,
            record.get("redshift"),
        )
    except (OSError, KeyError, ValueError) as exc:
        raise ConfigurationError(f"Not a run folder: {run_dir}") from exc
