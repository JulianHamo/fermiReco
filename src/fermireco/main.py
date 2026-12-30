"""Command line and logging. Parses input and delegates; no science here."""

import argparse
import logging
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from . import pipeline
from .exceptions import ConfigurationError, FermiMonitorError
from .io.writer import create_run_dir, load_request
from .logging_setup import capture_console, setup_logging
from .observability.observability import Criteria, get_observatory
from .observability.report import check_observability
from .request import RunRequest
from .settings import load_settings
from .sources import default_catalog, lookup_source, normalise_name
from .timeutils import time_window
from .trigger import commands as trigger_commands

log = logging.getLogger("fermireco.main")


def build_parser() -> argparse.ArgumentParser:
    """Define the command-line interface."""
    parser = argparse.ArgumentParser(prog="fermireco")
    commands = parser.add_subparsers(dest="command", required=True)

    analyze = commands.add_parser("analyze", help="analyse one source")
    analyze.add_argument("source", nargs="+", help="e.g. 4FGL J1256.1-0547")
    analyze.add_argument("--tmax", help="end of window, ISO UTC (default now)")
    analyze.add_argument("--ra", type=float, help="ROI centre RA (deg)")
    analyze.add_argument("--dec", type=float, help="ROI centre Dec (deg)")
    analyze.add_argument("--settings", type=Path, help="TOML overrides")
    analyze.add_argument("--output", type=Path, default=Path("results"))
    analyze.add_argument("--data-dir", type=Path, default=Path("data"))
    analyze.add_argument("--catalog", type=Path, help="other 4FGL file")

    again = commands.add_parser("rerun", help="redo steps of an existing run")
    again.add_argument("run_dir", type=Path)
    again.add_argument(
        "--from", dest="start", default="fit", choices=("fit", "sed", "photons")
    )

    observe = commands.add_parser("observe", help="is it observable tonight?")
    observe.add_argument("source", nargs="*", help="4FGL name, or a label")
    observe.add_argument("--ra", type=float)
    observe.add_argument("--dec", type=float)
    observe.add_argument("--observatory", default="Roque de los Muchachos")
    observe.add_argument("--lat", type=float, default=None)
    observe.add_argument("--lon", type=float, default=None, help="degrees east")
    observe.add_argument("--height", type=float, default=0.0)
    observe.add_argument("--timezone", default="UTC", help="e.g. Europe/Paris")
    observe.add_argument(
        "--date", type=date.fromisoformat, help="evening of the night, YYYY-MM-DD"
    )
    observe.add_argument("--min-elevation", type=float, default=30.0)
    observe.add_argument("--min-hours", type=float, default=1.0)
    observe.add_argument("--max-sun-altitude", type=float, default=-18.0)
    observe.add_argument("--min-moon-separation", type=float, default=0.0)
    observe.add_argument("--max-moon-illumination", type=float, default=1.0)
    observe.add_argument("--output", type=Path, default=Path("results"))
    observe.add_argument("--catalog", type=Path, help="other 4FGL file")

    trigger_commands.add_parsers(commands)

    for command in (analyze, again):
        command.add_argument(
            "--redshift", type=float, help="for the EBL correction of the SED"
        )
        command.add_argument("-v", "--verbose", action="store_true")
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


def _observe(args: argparse.Namespace) -> int:
    try:
        _check_position(args.ra, args.dec)
        site = get_observatory(
            args.observatory, args.lat, args.lon, args.height, args.timezone
        )
        label, ra, dec = " ".join(args.source), args.ra, args.dec
        if ra is None:
            path = (args.catalog or default_catalog()).resolve()
            source = lookup_source(path, normalise_name(label))
            label, ra, dec = source.name, source.ra, source.dec
        criteria = Criteria(
            args.min_elevation,
            args.max_sun_altitude,
            args.min_hours,
            args.min_moon_separation,
            args.max_moon_illumination,
        )
        report, folder = check_observability(
            label or f"RA{ra:.3f}_Dec{dec:+.3f}",
            ra,
            dec,
            site,
            criteria,
            args.output,
            args.date,
        )
    except (FermiMonitorError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(f"Observable: {report['observable']}")
    if report["reason"]:
        print(f"Reason: {report['reason']}")
    for start, end in report["intervals_local"]:
        print(f"Window (local): {start[11:16]} to {end[11:16]}")
    moon = report["moon"]
    print(
        f"Moon: {moon['phase']}, {100 * moon['illumination']:.0f}% lit, "
        f"up for {moon['hours_up_in_window']:.1f} h of the window"
    )
    print(f"Written to {folder}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the CLI. Exit code: 0 success, 1 failure, 2 bad input."""
    args = build_parser().parse_args(argv)
    if args.command == "observe":
        return _observe(args)
    if args.command in trigger_commands.NAMES:
        return trigger_commands.run(args)
    try:
        if args.redshift is not None and not 0 < args.redshift < 10:
            raise ConfigurationError("Redshift must be between 0 and 10")
        if args.command == "analyze":
            request, run_dir = _new_run(args)
        else:
            run_dir = args.run_dir
            request = load_request(run_dir)
        (run_dir / "logs").mkdir(exist_ok=True)
    except (FermiMonitorError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    with capture_console(run_dir / "logs" / "console.log"):
        setup_logging(run_dir / "logs" / "pipeline.log", args.verbose)
        log.info("Run directory: %s", run_dir)
        log.info("Window: %s to %s", request.tmin.isoformat(), request.tmax.isoformat())
        try:
            if args.command == "analyze":
                failed = pipeline.run(request, run_dir, args.data_dir, args.catalog)
            else:
                failed = pipeline.rerun(run_dir, args.start, args.redshift)
        except Exception as exc:
            log.error("%s", exc)
            log.error("Details", exc_info=True)
            return 1
        if failed:
            log.error("Finished with failed steps: %s", ", ".join(failed))
            return 1
        log.info("Finished: %s", run_dir / "results.json")
        return 0
