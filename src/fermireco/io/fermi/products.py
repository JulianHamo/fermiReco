"""Build Fermi product from download outputs."""

from pathlib import Path

import numpy as np
from astropy.io import fits

from ...exceptions import DataError


def merge_spacecraft(paths: list[Path], output: Path) -> None:
    """Join weekly spacecraft files, sorted by time without duplicates."""
    hduls = [fits.open(path) for path in paths]
    try:
        tables = [h["SC_DATA"] for h in hduls]
        total = sum(len(t.data) for t in tables)
        merged = fits.BinTableHDU.from_columns(
            tables[0].columns, header=tables[0].header, nrows=total
        )
        for column in tables[0].columns.names:
            merged.data[column] = np.concatenate([t.data[column] for t in tables])
        _, keep = np.unique(merged.data["START"], return_index=True)
        merged.data = merged.data[keep]
        primary = hduls[0][0].copy()
        for header in (primary.header, merged.header):
            header["TSTART"] = float(merged.data["START"].min())
            header["TSTOP"] = float(merged.data["STOP"].max())
        fits.HDUList([primary, merged]).writeto(output, checksum=True)
    finally:
        for hdul in hduls:
            hdul.close()


def coverage(
    events: list[Path],
    spacecraft: Path,
    tmin_met: float,
    tmax_met: float,
) -> dict[str, float]:
    """Measure how much of the requested window the files contain."""
    times = []
    for path in events:
        with fits.open(path, memmap=True) as hdul:
            t = hdul["EVENTS"].data["TIME"]
            times.append(t[(t >= tmin_met) & (t <= tmax_met)].copy())
    selected = np.concatenate(times)
    if selected.size == 0:
        raise DataError("No photons in the requested time window yet")
    with fits.open(spacecraft) as hdul:
        sc_end = float(hdul["SC_DATA"].data["STOP"].max())
    end = min(float(selected.max()), sc_end, tmax_met)
    start = float(selected.min())
    return {
        "tmin_met": tmin_met,
        "tmax_met": tmax_met,
        "first_event_met": start,
        "last_event_met": float(selected.max()),
        "spacecraft_end_met": sc_end,
        "missing_at_end_hours": (tmax_met - end) / 3600,
        "covered_fraction": max(0.0, end - start) / (tmax_met - tmin_met),
    }
