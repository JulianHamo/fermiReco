"""Command line and logging. Parses input and delegates; no science here."""

import argparse
import logging
import sys
from pathlib import Path

from .exceptions import ConfigurationError, FermiMonitorError
from .io.fermi import normalise_name, time_window
from .io.writer import RunRequest, create_run_dir
from .settings import load_settings

log = logging.getLogger("fermireco.main")


def setup_logging(log_file: Path, verbose: bool = False) -> None:
    """Send package logs and Python warnings to the console and a file."""
    formatter = logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s")
    console = logging.StreamHandler()
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    to_file = logging.FileHandler(log_file)
    to_file.setLevel(logging.DEBUG)

    logging.captureWarnings(True)
    for name in ("fermireco", "py.warnings"):
        logger = logging.getLogger(name)
        for old in logger.handlers[:]:
            logger.removeHandler(old)
            old.close()
        logger.setLevel(logging.DEBUG)
        for handler in (console, to_file):
            handler.setFormatter(formatter)
            logger.addHandler(handler)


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
    analyze.add_argument("-v", "--verbose", action="store_true")
    return parser


def _check_position(ra: float | None, dec: float | None) -> None:
    if (ra is None) != (dec is None):
        raise ConfigurationError("Give both --ra and --dec, or neither")
    if ra is not None and dec is not None:
        if not (0 <= ra < 360 and -90 <= dec <= 90):
            raise ConfigurationError("RA or Dec out of range")


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return the process exit code."""
    args = build_parser().parse_args(argv)
    try:
        source = normalise_name(" ".join(args.source))
        _check_position(args.ra, args.dec)
        settings = load_settings(args.settings)
        tmin, tmax = time_window(settings.window_days)
        request = RunRequest(source, tmin, tmax, args.ra, args.dec, settings)
        run_dir = create_run_dir(args.output, request)
        setup_logging(run_dir / "logs" / "pipeline.log", args.verbose)
    except (FermiMonitorError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    log.info("Run directory: %s", run_dir)
    log.info("Window: %s to %s", tmin.isoformat(), tmax.isoformat())
    log.warning("Analysis stages are not implemented yet (Phase 2).")
    return 0
