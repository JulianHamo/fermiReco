"""The ``listen``, ``work`` and ``queue`` commands."""

import argparse
import json
import sys
import time
from pathlib import Path

from ..exceptions import FermiMonitorError
from ..io.fink import TOPIC, open_consumer
from ..logging_setup import setup_logging
from ..sources import default_catalog
from .listener import handle_packet, listen
from .queue import TriggerQueue
from .worker import WorkerOptions, load_redshifts, process_next

NAMES = ("listen", "work", "queue")


def add_parsers(commands: argparse._SubParsersAction) -> None:
    listener = commands.add_parser("listen", help="queue Fink alerts")
    listener.add_argument("--topic", default=TOPIC)
    listener.add_argument(
        "--from-file", type=Path, help="queue one alert from JSON, without Kafka"
    )
    listener.add_argument("--cooldown-hours", type=float, default=24.0)
    listener.add_argument("--delay-hours", type=float, default=0.0)
    listener.add_argument("--match-radius", type=float, default=5.0, help="arcsec")
    listener.add_argument(
        "--max-age-hours", type=float, default=72.0, help="ignore older observations"
    )
    listener.add_argument("--catalog", type=Path)

    worker = commands.add_parser("work", help="analyse queued alerts")
    worker.add_argument("--once", action="store_true", help="stop when nothing is due")
    worker.add_argument("--redshifts", type=Path, help="CSV: source,redshift")
    worker.add_argument("--observatory", default="MAGIC")
    worker.add_argument("--output", type=Path, default=Path("results"))
    worker.add_argument("--data-dir", type=Path, default=Path("data"))

    shown = commands.add_parser("queue", help="show the queue")
    for command in (listener, worker, shown):
        command.add_argument("--state", type=Path, default=Path("trigger/queue.db"))


def run(args: argparse.Namespace) -> int:
    try:
        queue = TriggerQueue(args.state)
        if args.command == "queue":
            for row in queue.rows():
                print(
                    f"{row['received'][:19]}  {row['status']:9s} "
                    f"{row['source'] or '-':20s} {row['object_id']}  "
                    f"{row['message'] or ''}"
                )
            return 0
        setup_logging(args.state.parent / f"{args.command}.log")
        if args.command == "listen":
            catalog = args.catalog or default_catalog()
            options = {
                "cooldown_hours": args.cooldown_hours,
                "delay_hours": args.delay_hours,
                "radius_arcsec": args.match_radius,
                "max_age_hours": args.max_age_hours,
            }
            if args.from_file:
                packet = json.loads(args.from_file.read_text())
                print(handle_packet(packet, queue, catalog, **options))
            else:
                listen(open_consumer(args.topic), queue, catalog, **options)
            return 0
        worker_options = WorkerOptions(
            args.output, args.data_dir, observatory=args.observatory
        )
        redshifts = load_redshifts(args.redshifts)
        queue.recover()
        try:
            while True:
                if not process_next(queue, worker_options, redshifts):
                    if args.once:
                        return 0
                    time.sleep(30)
        except KeyboardInterrupt:
            return 0
    except (FermiMonitorError, OSError, ValueError, ImportError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
