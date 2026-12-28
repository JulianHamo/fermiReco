"""Run photon estimation on an existing run that has results.json and a "final" model.

Usage: python photons_only.py results/<source>/<timestamp>
"""

import json
import sys
from pathlib import Path

from fermireco.logging_setup import setup_logging
from fermireco.pipeline import make_photons
from fermireco.reconstruction.reconstructor import create_analysis
from fermireco.settings import Settings

run = Path(sys.argv[1]).resolve()
target = json.loads((run / "results.json").read_text())["target"]["source"]
setup_logging(run / "logs" / "photons.log")

gta = create_analysis(run / "config" / "config.yaml")
gta.setup()  # reuses the files already made
make_photons(gta, target, Settings(), run)
photons = json.loads((run / "results.json").read_text())["photons"]
print(photons["n_photons"], "photons,", photons["n_associated"], "associated")
print("Most energetic:", photons["most_energetic"])
