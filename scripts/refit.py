"""Rerun only the four-stage fit of an existing run (no download, no setup).

Overwrites the stage files of that run.
Usage: python refit.py results/<source>/<timestamp> "4FGL J..."
"""

import sys
from pathlib import Path

from fermireco.io.writer import write_json
from fermireco.logging_setup import setup_logging
from fermireco.reconstruction.fitting import run_fit
from fermireco.reconstruction.parameters import extract_parameters
from fermireco.reconstruction.reconstructor import run_setup
from fermireco.settings import Settings

run = Path(sys.argv[1]).resolve()
target = sys.argv[2]
stages = run / "stages"
settings = Settings()
setup_logging(run / "logs" / "refit.log")

gta, _ = run_setup(run / "config" / "config.yaml", target, settings.roi_radius)
summary = run_fit(
    gta,
    target,
    settings,
    lambda name, record: write_json(stages / f"{name}.json", record),
)
write_json(stages / "fit_summary.json", summary)
result = extract_parameters(gta, target, summary["target_ts"], settings.ts_detection)
gta.write_roi("final")
write_json(run / "results.json", {"fit": summary["stages"], "target": result})
print("Target TS:", summary["target_ts"], result["classification"])
