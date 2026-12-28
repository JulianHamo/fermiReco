"""Logger instancier"""

import logging
import os
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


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


@contextmanager
def capture_console(log_file: Path) -> Iterator[None]:
    """Copy everything printed, including C++ output, into a file.

    Works on the file descriptors, so it also sees MINUIT and the gt tools.
    """
    sys.stdout.flush()
    sys.stderr.flush()
    saved = os.dup(1), os.dup(2)
    tee = subprocess.Popen(
        ["tee", "-a", str(log_file)],
        stdin=subprocess.PIPE,
        stdout=saved[0],
        start_new_session=True,
    )
    if tee.stdin is None:
        raise RuntimeError("Could not create tee stdin")
    os.dup2(tee.stdin.fileno(), 1)
    os.dup2(tee.stdin.fileno(), 2)
    try:
        yield
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os.dup2(saved[0], 1)
        os.dup2(saved[1], 2)
        tee.stdin.close()
        tee.wait()
        os.close(saved[0])
        os.close(saved[1])
