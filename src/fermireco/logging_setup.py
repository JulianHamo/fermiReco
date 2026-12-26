"""Logger instancier"""

import logging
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
