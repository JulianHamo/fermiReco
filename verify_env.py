"""Check that the Fermitools and Fermipy environment is usable."""

import os
import shutil
import sys
from importlib import import_module
from importlib.metadata import version
from pathlib import Path

TOOLS = [
    "gtselect",
    "gtmktime",
    "gtbin",
    "gtltcube",
    "gtexpcube2",
    "gtsrcmaps",
    "gtdiffrsp",
    "gtsrcprob",
]
MODULES = ["pyLikelihood", "BinnedAnalysis", "GtApp", "fermipy.gtanalysis"]
DIFFUSE = ["gll_iem_v07.fits", "iso_P8R3_SOURCE_V3_v1.txt"]

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"[{'OK' if ok else 'FAIL'}] {label} {detail}")
    if not ok:
        failures.append(label)


prefix = Path(os.environ.get("CONDA_PREFIX", sys.prefix))
check("Python 3.12", sys.version_info[:2] == (3, 12), sys.version.split()[0])
check("FERMI_DIR is set", "FERMI_DIR" in os.environ, os.environ.get("FERMI_DIR", ""))

for name in MODULES:
    try:
        import_module(name)
        check(f"import {name}", True)
    except Exception as exc:  # report every broken import, not just the first
        check(f"import {name}", False, repr(exc))

for tool in TOOLS:
    path = shutil.which(tool)
    check(tool, path is not None and path.startswith(str(prefix)), path or "")

for filename in DIFFUSE:
    found = next(prefix.rglob(filename), None)
    check(filename, found is not None, str(found or ""))

catalogs = sorted(p.name for p in prefix.rglob("gll_psc_v*.fit*"))
print("4FGL catalogue files found:", catalogs or "none (handled in Phase 4)")

try:
    print("fermipy", version("fermipy"))
except Exception as exc:
    check("fermipy metadata", False, repr(exc))

print(f"\n{len(failures)} failure(s): {failures}")
sys.exit(1 if failures else 0)
