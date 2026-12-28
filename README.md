# fermireco

Snapshot analysis of a 4FGL source over the last three days of Fermi-LAT data.

## Install (Linux x86_64)

    mamba env create -f environment.yml
    conda activate fermi-monitor
    pip install --no-deps -e .
    pytest

Use a shell without HEASoft or another ScienceTools setup loaded, and set
`conda config --set channel_priority flexible` beforehand. On a new machine
(e.g. AlmaLinux) run the tests and the integration test before relying on it.

## Use

    fermireco analyze 4FGL J1256.1-0547 --redshift 0.536
    fermireco analyze 4FGL J0633.9+1746 --tmax 2026-12-27T00:00:00
    fermireco rerun results/<source>/<run> --from sed --redshift 0.536

`rerun --from` takes `fit`, `sed` or `photons` and reuses the downloaded data,
source maps and recorded settings. It overwrites those products in the run.
Run folders cannot be moved: the configuration holds absolute paths.

Exit code: 0 success, 1 a step failed, 2 bad input.

## Outputs (per run)

| Path | Content |
|---|---|
| `results.json` | metadata, fit stages, target, SED, photons, errors |
| `config/` | Fermipy configuration |
| `stages/` | Fermipy products and one JSON per fit stage |
| `sed/`, `photons/` | numerical tables |
| `figures/` | SED and histograms (PNG; SED and histograms also PDF) |
| `logs/` | `pipeline.log` (this package), `console.log` (everything) |

## Settings

Override any field of `settings.py` with `--settings file.toml`, for example
`roi_width = 28.0` or `run_stage_a = true`.

## Method and limitations

- Binned likelihood, P8R3 SOURCE, front+back, 100 MeV to 1 TeV, 4FGL-DR4.
- Stage A is off by default: with about 250 free parameters it did not converge
  cleanly. Stages B to D start from catalogue values.
- "Excess" is the source's model counts over all others within 1 deg, applied
  only inside the data square.
- Below TS 25 the target shape is fixed and 95% upper limits are reported.
- SED: 2 bins per decade, only the target normalisation free. EBL (Dominguez
  2011) is a correction of the observed points, averaged over each bin for an
  E^-2 spectrum. Large corrections are not reliable.
- Photon probabilities depend on the fitted model; 0.95 favours high energies.
- The Sun and Moon are flagged in `results.json` but not modelled.
- LAT data lag by some hours; see `metadata.coverage`.
- Weekly file tags (p305, p310) need updating after a data reprocessing.

## Not yet implemented

Fink/Kafka trigger (`io/fink.py`) and observability (`observability/`).
