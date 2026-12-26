"""Specification of Phase 4: make these tests pass."""

from datetime import UTC, datetime

import pytest
from astropy.io import fits

from fermireco.exceptions import CatalogError
from fermireco.reconstruction.config import build_config
from fermireco.request import RunRequest
from fermireco.settings import Settings
from fermireco.sources import CatalogSource, lookup_source

NAME = "4FGL J1256.1-0547"
SOURCE = CatalogSource(NAME, 194.04, -5.79, "PLSuperExpCutoff")
DATA = {
    "evfile": "/d/events.txt",
    "scfile": "/d/spacecraft.fits",
    "coverage": {"tmin_met": 100.0, "tmax_met": 200.0},
}


@pytest.fixture
def catalog(tmp_path):
    columns = [
        fits.Column("Source_Name", "18A", array=[NAME]),
        fits.Column("RAJ2000", "E", array=[194.04]),
        fits.Column("DEJ2000", "E", array=[-5.79]),
        fits.Column("SpectrumType", "18A", array=["PLSuperExpCutoff"]),
    ]
    table = fits.BinTableHDU.from_columns(columns, name="LAT_Point_Source_Catalog")
    path = tmp_path / "cat.fits"
    fits.HDUList([fits.PrimaryHDU(), table]).writeto(path)
    return path


def config(ra=None, dec=None):
    now = datetime(2026, 12, 26, tzinfo=UTC)
    request = RunRequest(NAME, now, now, ra, dec, Settings())
    return build_config(request, SOURCE, DATA, "4FGL-DR4", "/o")


def test_lookup(catalog):
    found = lookup_source(catalog, NAME)
    assert found.ra == pytest.approx(194.04, abs=1e-4)
    assert type(found.ra) is float
    assert found.spectrum_type == "PLSuperExpCutoff"


def test_unknown_source(catalog):
    with pytest.raises(CatalogError):
        lookup_source(catalog, "4FGL J0000.0+0000")


def test_selection():
    selection = config()["selection"]
    assert selection["target"] == NAME
    assert (selection["tmin"], selection["tmax"]) == (100.0, 200.0)
    assert (selection["ra"], selection["dec"]) == (194.04, -5.79)
    assert (selection["emin"], selection["emax"]) == (100.0, 1.0e6)
    assert (selection["radius"], selection["zmax"]) == (20.0, 90.0)
    assert (selection["evclass"], selection["evtype"]) == (128, 3)


def test_override_moves_the_centre():
    selection = config(ra=0.0, dec=0.0)["selection"]
    assert (selection["ra"], selection["dec"]) == (0.0, 0.0)
    # Fermipy would ignore ra/dec if a target were also given.
    assert "target" not in selection


def test_other_sections():
    result = config()
    assert result["data"] == {"evfile": DATA["evfile"], "scfile": DATA["scfile"]}
    assert result["binning"] == {"roiwidth": 21.0, "binsz": 0.1, "binsperdec": 8}
    assert result["gtlike"]["irfs"] == "P8R3_SOURCE_V3"
    assert result["gtlike"]["edisp_disable"] == ["isodiff"]
    assert result["model"]["catalogs"] == ["4FGL-DR4"]
    assert result["model"]["src_radius"] == 20.0
    assert result["model"]["galdiff"].endswith("gll_iem_v07.fits")
    assert result["fileio"]["outdir"] == "/o"
