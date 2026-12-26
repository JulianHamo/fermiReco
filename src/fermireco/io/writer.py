"""Run directories and run metadata."""

import json
from dataclasses import asdict
from pathlib import Path

import yaml

from .. import __version__
from ..request import RunRequest

SUBDIRS = ("data", "config", "stages", "sed", "photons", "figures", "logs")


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


def write_json(path: Path, content: dict) -> None:
    """Write a machine-readable result file."""
    path.write_text(json.dumps(content, indent=2))


def write_yaml(path: Path, content: dict) -> None:
    """Write a YAML configuration, keeping the order of the sections."""
    path.write_text(yaml.safe_dump(content, sort_keys=False))
