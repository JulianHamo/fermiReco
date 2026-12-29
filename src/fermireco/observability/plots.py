"""The observability figure: elevation against time, and the sky view."""

from datetime import UTC, tzinfo
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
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


def get_zone(tz: tzinfo | None) -> ZoneInfo:
    """Transform abstract tzinfo into ZoneInfo. If tz is None, assume UTC."""
    if tz is None:
        return ZoneInfo("UTC")
    if isinstance(tz, ZoneInfo):
        return tz
    raise TypeError(f"Expected ZoneInfo or NoneType, got {type(tz).__name__}")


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


def _sky_panel(axis: Any, night: Night, criteria: Criteria) -> None:
    """Zenith at the centre, North up, East to the left (looking up)."""
    axis.set_theta_zero_location("N")
    theta = np.radians(night.azimuth)
    radius = np.where(night.altitude >= 0, 90 - night.altitude, np.nan)
    kind = classify(night.sun_altitude)
    for name, color in TRACKS.items():
        here = kind == name
        here[1:] |= here[:-1]
        axis.plot(
            theta, np.where(here, radius, np.nan), color=color, linewidth=3, label=name
        )
    moon = np.where(night.moon_altitude >= 0, 90 - night.moon_altitude, np.nan)
    axis.plot(
        np.radians(night.moon_azimuth),
        moon,
        color="grey",
        linestyle="--",
        linewidth=1,
        label="Moon",
    )
    for index, when in enumerate(night.local[:-1]):
        if when.minute == 0 and when.hour % 2 == 0 and night.altitude[index] > 0:
            axis.plot(theta[index], radius[index], "k.", markersize=5)
            axis.annotate(
                f"{when:%H}h",
                (theta[index], radius[index]),
                fontsize=8,
                xytext=(4, 4),
                textcoords="offset points",
            )
    axis.plot(
        np.linspace(0, 2 * np.pi, 200),
        np.full(200, 90 - criteria.min_elevation),
        color="crimson",
        linestyle=":",
        linewidth=1,
    )
    axis.set_ylim(0, 90)
    axis.set_yticks([30, 60, 90], ["60°", "30°", "0°"])
    axis.set_xticks(np.radians([0, 90, 180, 270]), ["N", "E", "S", "W"])
    axis.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.07),
        ncols=3,
        frameon=False,
        fontsize=8,
    )


def plot_observability(
    night: Night, summary: dict, criteria: Criteria, title: str, directory: Path
) -> matplotlib.figure.Figure:
    """Save the two panels as PNG and PDF."""
    zone = get_zone(night.local[0].tzinfo)
    figure = plt.figure(figsize=(13, 5.8), layout="constrained")
    grid = figure.add_gridspec(1, 2, width_ratios=(1.7, 1))
    left = figure.add_subplot(grid[0])
    _elevation_panel(left, night, summary, criteria, zone)
    left.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        ncols=4,
        frameon=False,
        fontsize=8,
    )
    _sky_panel(figure.add_subplot(grid[1], projection="polar"), night, criteria)
    verdict = summary["observable"].upper()
    figure.suptitle(f"{title}\nObservable: {verdict} ({summary['hours']:.1f} h)")
    return figure
