"""The observability figure: elevation against time, and the sky view."""

from datetime import UTC
from typing import Any
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import numpy as np  # noqa: E402

from .observability import Criteria, Night, classify, intervals  # noqa: E402

SHADES = {
    "no-sun": "#dbe9f6",
    "civil": "#aacbe8",
    "nautical": "#6f9fd0",
    "astronomical": "#3b6aa0",
}
TRACKS = {
    "day": "#e6a100",
    "no-sun": "#ff6b35",
    "civil": "#d1367a",
    "nautical": "#7b2cbf",
    "astronomical": "#06184d",
}


def _elevation_panel(
    axis: Any, night: Night, summary: dict, criteria: Criteria, zone: ZoneInfo
) -> None:
    time = mdates.date2num(night.local)
    kind = classify(night.sun_altitude)
    names = list(TRACKS)[1:]
    for index, name in enumerate(names):
        axis.fill_between(
            time,
            0,
            90,
            where=np.isin(kind, names[index:]),
            color=SHADES[name],
            linewidth=0,
            label=f"{name} night",
        )
    for start, end in intervals(night):
        axis.axvspan(
            mdates.date2num(start),
            mdates.date2num(end),
            ymin=0,
            ymax=0.025,
            color="limegreen",
        )
    axis.plot(time, night.altitude, color="black", linewidth=2.2, label="source")
    axis.plot(time, night.moon_altitude, color="white", linewidth=2.5)
    axis.plot(
        time,
        night.moon_altitude,
        color="grey",
        linewidth=1.4,
        linestyle="--",
        label="Moon",
    )
    axis.axhline(
        criteria.min_elevation,
        color="crimson",
        linewidth=1,
        linestyle=":",
        label="minimum elevation",
    )
    axis.set(
        xlim=(time[0], time[-1]),
        ylim=(0, 90),
        xlabel=f"Local time ({zone.key})",
        ylabel="Elevation [deg]",
    )
    axis.xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, 3), tz=zone))
    axis.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=zone))
    top = axis.secondary_xaxis("top")
    top.xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, 3), tz=UTC))
    top.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=UTC))
    top.set_xlabel("UTC")
    levels = [15, 20, 30, 45, 90]
    airmass = axis.twinx()
    airmass.set_ylim(0, 90)
    airmass.set_yticks(levels, [f"{1 / np.sin(np.radians(a)):.1f}" for a in levels])
    airmass.set_ylabel("Airmass")
    moon = summary["moon"]
    separation = moon["min_separation_when_up"]
    note = f"Moon: {moon['phase']}, {100 * moon['illumination']:.0f}% illuminated\n" + (
        "below the horizon in the window"
        if separation is None
        else f"closest {separation:.0f} deg while up"
    )
    axis.text(
        0.02,
        0.97,
        note,
        transform=axis.transAxes,
        va="top",
        fontsize=9,
        bbox={"facecolor": "white", "alpha": 0.9},
    )
