"""Compare observed and predicted counts around the target of one run.

Usage: python diagnose_target.py results/<source>/<timestamp> "4FGL J..."
"""

import sys
from pathlib import Path

from fermipy.gtanalysis import GTAnalysis

run = Path(sys.argv[1]).resolve()
target = sys.argv[2]
gta = GTAnalysis(str(run / "config" / "config.yaml"))
gta.setup()  # reuses the files already made

counts = gta.counts_map()
pixels = counts.geom.to_image().get_coord().skycoord
separation = pixels.separation(gta.roi.get_source_by_name(target).skydir).deg
# (label, radius in degrees, first energy bin: 8 bins per decade)
regions = [("3 deg, > 100 MeV", 3.0, 0), ("1 deg, > 1 GeV", 1.0, 8)]


def report(state: str) -> None:
    total = gta.model_counts_map().data
    own = gta.model_counts_map(target).data
    npred = gta.roi.get_source_by_name(target)["npred"]
    print(f"\n{state}: target npred={npred:.1f}")
    for name in ("galdiff", "isodiff"):
        print(f"  {name} npred={gta.roi.get_source_by_name(name)['npred']:.1f}")
    for label, radius, first in regions:
        mask = separation <= radius
        print(
            f"  {label}: observed={counts.data[first:][:, mask].sum():.0f} "
            f"model={total[first:][:, mask].sum():.1f} "
            f"of which target={own[first:][:, mask].sum():.1f}"
        )


report("Catalogue model")
gta.load_roi("stage_d")
report("After stage D")
