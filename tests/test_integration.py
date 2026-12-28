"""Real end-to-end run: downloads data and needs the Fermitools.

FERMIRECO_INTEGRATION=1 pytest -m fermi
"""

import json
import os

import pytest

from fermireco.main import main

pytestmark = [
    pytest.mark.fermi,
    pytest.mark.skipif(
        not os.environ.get("FERMIRECO_INTEGRATION"),
        reason="set FERMIRECO_INTEGRATION=1 to run",
    ),
]


def test_geminga_end_to_end(tmp_path):
    args = [
        "analyze",
        "4FGL J0633.9+1746",
        "--tmax",
        "2026-12-27T00:00:00",
        "--output",
        str(tmp_path / "results"),
        "--data-dir",
        str(tmp_path / "data"),
    ]
    assert main(args) == 0
    run_dir = next((tmp_path / "results").glob("*/*"))
    result = json.loads((run_dir / "results.json").read_text())
    assert result["target"]["classification"] == "detection"
    assert result["target"]["ts"] > 500
    assert result["photons"]["n_associated"] > 50
    assert result["errors"] == {}
    for name in ("sed.png", "histogram_photon.png"):
        assert (run_dir / "figures" / name).stat().st_size > 0
