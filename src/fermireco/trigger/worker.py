"""Take triggers from the queue and analyse them one at a time."""

import csv
import logging
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ..exceptions import ConfigurationError
from ..io.writer import slug
from ..observability.observability import Criteria, get_observatory
from ..observability.report import check_observability
from .queue import TriggerQueue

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


def load_redshifts(path: Path | None) -> dict[str, float]:
    """Read a CSV with the columns source and redshift."""
    if path is None:
        return {}
    try:
        with path.open(newline="") as handle:
            return {
                row["source"].strip(): float(row["redshift"])
                for row in csv.DictReader(handle)
            }
    except (OSError, KeyError, ValueError, AttributeError) as exc:
        raise ConfigurationError(f"Bad redshift table {path}: {exc}") from exc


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


def process_next(
    queue: TriggerQueue,
    options: WorkerOptions,
    redshifts: dict[str, float],
    runner: Callable = run_analysis,
) -> bool:
    """Handle one due trigger. Return False if there was none."""
    trigger = queue.claim(datetime.now(UTC))
    if trigger is None:
        return False
    source = trigger["source"]
    log.info("Analysing %s (alert %s)", source, trigger["candid"])
    report_visibility(trigger, options)
    if source not in redshifts:
        log.warning("No redshift for %s: no EBL correction", source)
    try:
        code, run_dir = runner(source, redshifts.get(source), options)
        message = "" if code == 0 else f"exit code {code}"
    except Exception as exc:
        code, run_dir, message = 1, None, str(exc)
    queue.finish(
        trigger,
        code == 0,
        datetime.now(UTC),
        options.max_attempts,
        options.retry_hours,
        run_dir,
        message,
    )
    log.info("%s: %s", source, message or "done")
    return True
