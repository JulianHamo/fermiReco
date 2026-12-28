"""Show the likelihood and the parameters of one saved stage.

Usage: python inspect_stage.py results/<source>/<timestamp> stage_a
"""

import sys
from pathlib import Path

from fermipy.gtanalysis import GTAnalysis

SOURCES = (
    "4FGL J1256.1-0547",
    "4FGL J1229.0+0202",
    "4FGL J1231.1-1412",
    "4FGL J1225.0+0330",
    "galdiff",
    "isodiff",
)

run = Path(sys.argv[1]).resolve()
gta = GTAnalysis(str(run / "config" / "config.yaml"))
gta.setup()  # reuses the files already made
print("-logL, catalogue values:", -gta.like())
gta.load_roi(sys.argv[2])
print(f"-logL, {sys.argv[2]}:", -gta.like())
for p in gta.get_params():
    if p["src_name"] in SOURCES:
        print(
            f"{p['src_name']:20s} {p['par_name']:14s} {p['value']:12.5g} "
            f"[{p['min']:.3g}, {p['max']:.3g}] scale={p['scale']:.3g}"
        )
