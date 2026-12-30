"""Take triggers from the queue and analyse them one at a time."""

import logging
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from ..io.writer import slug
from ..observability.observability import Criteria, get_observatory
from ..observability.report import check_observability

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class WorkerOptions:
    output: Path = Path("results")
    data_dir: Path = Path("data")
    observability_dir: Path = Path("results")
    observatory: str = "LST1"
    max_attempts: int = 2
    retry_hours: float = 1.0
    timeout_hours: float = 4.0


def run_analysis(
    source: str, redshift: float | None, options: WorkerOptions
) -> tuple[int, str | None]:
    """Run ``analyze`` in its own process, so a crash cannot stop the worker."""
    command = [
        sys.executable,
        "-m",
        "fermireco",
        "analyze",
        source,
        "--output",
        str(options.output),
        "--data-dir",
        str(options.data_dir),
    ]
    if redshift is not None:
        command += ["--redshift", str(redshift)]
    parent = options.output / slug(source)
    before = set(parent.glob("*"))
    code = subprocess.run(
        command, timeout=options.timeout_hours * 3600, check=False
    ).returncode
    created = sorted(set(parent.glob("*")) - before)
    return code, str(created[-1]) if created else None


def report_visibility(trigger: dict, options: WorkerOptions) -> None:
    """Log whether the source is observable tonight. Never blocks."""
    try:
        report, folder = check_observability(
            trigger["source"],
            trigger["ra"],
            trigger["dec"],
            get_observatory(options.observatory),
            Criteria(),
            options.observability_dir,
        )
    except Exception as exc:
        log.warning("Observability check failed: %s", exc)
        return
    log.info(
        "Observable from %s: %s (%s)", options.observatory, report["observable"], folder
    )
    moon = report["moon"]
    if moon["hours_up_in_window"] > 0:
        log.warning(
            "Moon: %.0f%% lit, closest %.0f deg while up",
            100 * moon["illumination"],
            moon["min_separation_when_up"],
        )
