"""Configuration building with the required data for SED reconstruction"""

from ..request import RunRequest
from ..sources import CatalogSource


def build_config(
    request: RunRequest,
    source: CatalogSource,
    data: dict,
    catalog: str,
    outdir: str,
) -> dict:
    """ """
    s = request.settings
    override = request.ra is not None
    selection = {
        "emin": s.emin,
        "emax": s.emax,
        "zmax": s.zmax,
        "evclass": s.evclass,
        "evtype": s.evtype,
        "tmin": data["coverage"]["tmin_met"],
        "tmax": data["coverage"]["tmax_met"],
        "ra": request.ra if override else source.ra,
        "dec": request.dec if override else source.dec,
        "radius": s.data_radius,
        "filter": "(DATA_QUAL>0)&&(LAT_CONFIG==1)",
    }
    if not override:
        selection["target"] = source.name
    return {
        "data": {"evfile": data["evfile"], "scfile": data["scfile"]},
        "binning": {
            "roiwidth": s.roi_width,
            "binsz": s.binsz,
            "binsperdec": s.bins_per_decade,
        },
        "selection": selection,
        "gtlike": {
            "irfs": "P8R3_SOURCE_V3",
            "edisp": True,
            "edisp_disable": ["isodiff"],
        },
        "model": {
            "src_radius": s.data_radius,
            "catalogs": [catalog],
            "galdiff": "$FERMI_DIFFUSE_DIR/gll_iem_v07.fits",
            "isodiff": "iso_P8R3_SOURCE_V3_v1.txt",
        },
        "fileio": {"outdir": outdir},
    }
