"""Fermi-LAT download of data"""

import json
import logging
import os
import shutil
import time
import urllib.request
from pathlib import Path
from typing import Any

from astropy.io import fits

from ... import __version__
from ...exceptions import DataError

log = logging.getLogger(__name__)


def _request(url: str, method: str = "GET") -> Any:
    """Request url through `method` method."""
    version = ".".join(__version__.split(".")[:2])
    request = urllib.request.Request(
        url, method=method, headers={"User-Agent": f"fermireco/{version}"}
    )
    return urllib.request.urlopen(request, timeout=60)


def _download_once(url: str, target: Path, table: str) -> None:
    """Fetch ``url`` unless the cached copy still matches the server."""
    with _request(url, "HEAD") as response:
        remote = {
            "url": url,
            "size": int(response.headers["Content-Length"]),
            "modified": response.headers["Last-Modified"],
        }
    sidecar = target.with_suffix(".json")
    if (
        target.exists()
        and sidecar.exists()
        and target.stat().st_size == remote["size"]
        and json.loads(sidecar.read_text()) == remote
    ):
        log.info("Up to date: %s", target.name)
        return

    log.info("Downloading %s (%.0f MB)", target.name, remote["size"] / 1e6)
    partial = target.with_name(f"{target.name}.{os.getpid()}.part")
    try:
        with _request(url) as response, partial.open("wb") as handle:
            shutil.copyfileobj(response, handle, 1 << 20)
        if partial.stat().st_size != remote["size"]:
            raise OSError("size differs from the server's")
        with fits.open(partial, memmap=True) as hdul:
            len(hdul[table].data)
        partial.replace(target)
        sidecar.write_text(json.dumps(remote))
    finally:
        partial.unlink(missing_ok=True)


def download(url: str, target: Path, table: str, attempts: int = 3) -> bool:
    """Download with retries. Return False if the file does not exist."""
    target.parent.mkdir(parents=True, exist_ok=True)
    log.info("Creating directory %s", target.parent)
    for attempt in range(1, attempts + 1):
        try:
            _download_once(url, target, table)
            return True
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return False
            error: Exception = exc
        except (OSError, KeyError, TypeError, ValueError) as exc:
            error = exc
        log.warning("Attempt %d for %s failed: %s", attempt, url, error)
        if attempt < attempts:
            time.sleep(5 * attempt)
    raise DataError(f"Could not download {url}: {error}")
