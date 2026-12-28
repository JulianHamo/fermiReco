"""Command line and logging. Parses input and delegates; no science here."""

import argparse
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

from . import pipeline
from .exceptions import ConfigurationError, FermiMonitorError
from .io.writer import create_run_dir
from .logging_setup import setup_logging
from .request import RunRequest
from .settings import load_settings
from .sources import normalise_name
from .timeutils import time_window

log = logging.getLogger("fermireco.main")


def build_parser() -> argparse.ArgumentParser:
    """Define the command-line interface."""
    parser = argparse.ArgumentParser(prog="fermireco")
    commands = parser.add_subparsers(dest="command", required=True)
    analyze = commands.add_parser("analyze", help="analyse one source")
    analyze.add_argument("source", nargs="+", help="e.g. 4FGL J1256.1-0547")
    analyze.add_argument("--ra", type=float, help="ROI centre RA (deg)")
    analyze.add_argument("--dec", type=float, help="ROI centre Dec (deg)")
    analyze.add_argument("--settings", type=Path, help="TOML overrides")
    analyze.add_argument("--output", type=Path, default=Path("results"))
    analyze.add_argument("--data-dir", type=Path, default=Path("data"))
    analyze.add_argument("--catalog", type=Path, help="other 4FGL file")
    analyze.add_argument(
        "--redshift",
        type=float,
        help="for the EBL correction of the SED",
    )
    analyze.add_argument("-v", "--verbose", action="store_true")
    return parser


def parse_tmax(text: str | None) -> datetime | None:
    """Parse --tmax; a time without zone is taken as UTC."""
    if text is None:
        return None
    try:
        when = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ConfigurationError(f"Not an ISO date: {text}") from exc
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    start = datetime(2008, 8, 11, tzinfo=UTC)
    if not start < when <= datetime.now(UTC):
        raise ConfigurationError("--tmax must be in the past, after launch")
    return when


def _check_position(ra: float | None, dec: float | None) -> None:
    if (ra is None) != (dec is None):
        raise ConfigurationError("Give both --ra and --dec, or neither")
    if ra is not None and dec is not None:
        if not (0 <= ra < 360 and -90 <= dec <= 90):
            raise ConfigurationError("RA or Dec out of range")


def _new_run(args: argparse.Namespace) -> tuple[RunRequest, Path]:
    source = normalise_name(" ".join(args.source))
    _check_position(args.ra, args.dec)
    settings = load_settings(args.settings)
    tmin, tmax = time_window(settings.window_days, parse_tmax(args.tmax))
    request = RunRequest(source, tmin, tmax, args.ra, args.dec, settings, args.redshift)
    return request, create_run_dir(args.output, request)


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return the process exit code."""
    args = build_parser().parse_args(argv)
    try:
        source = normalise_name(" ".join(args.source))
        _check_position(args.ra, args.dec)
        if args.redshift is not None and not 0 < args.redshift < 10:
            raise ConfigurationError("Redshift must be between 0 and 10")
        settings = load_settings(args.settings)
        tmin, tmax = time_window(settings.window_days)
        request = RunRequest(
            source,
            tmin,
            tmax,
            args.ra,
            args.dec,
            settings,
            args.redshift,
        )
        run_dir = create_run_dir(args.output, request)
        setup_logging(run_dir / "logs" / "pipeline.log", args.verbose)
    except (FermiMonitorError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    log.info("Run directory: %s", run_dir)
    log.info("Window: %s to %s", tmin.isoformat(), tmax.isoformat())
    try:
        pipeline.run(request, run_dir, args.data_dir, args.catalog)
    except (FermiMonitorError, OSError) as exc:
        log.error("%s", exc)
        log.debug("Details", exc_info=True)
        return 1
    log.warning("Analysis stages are not implemented yet.")
    return 0
