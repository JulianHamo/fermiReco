"""Compute the SED of an existing run that has a "final" model.

Usage: python sed_only.py results/<source>/<timestamp> [redshift]
"""

import json
import sys
from pathlib import Path

from fermireco.logging_setup import setup_logging
from fermireco.pipeline import make_sed
from fermireco.reconstruction.reconstructor import create_analysis
from fermireco.settings import Settings

run = Path(sys.argv[1]).resolve()
redshift = float(sys.argv[2]) if len(sys.argv) > 2 else None
target = json.loads((run / "results.json").read_text())["target"]
setup_logging(run / "logs" / "sed.log")

gta = create_analysis(run / "config" / "config.yaml")
gta.setup()  # reuses the files already made
gta.load_roi("final")
make_sed(
    gta,
    target["source"],
    target["classification"] == "detection",
    redshift,
    Settings(),
    run,
)
print("Written to", run / "sed", "and", run / "figures")
