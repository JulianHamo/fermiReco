"""Specification of Phase 6: make these tests pass (no Science Tools needed)."""

import json
from types import SimpleNamespace

import astropy.units as u
import numpy as np
import pytest
from astropy.coordinates import SkyCoord

from fermireco.exceptions import AnalysisError
from fermireco.reconstruction import fitting
from fermireco.settings import Settings


def sky(ra):
    return SkyCoord(ra * u.deg, 0 * u.deg)


class Source(dict):
    def __init__(self, name, offset, ts, counts, diffuse=False):
        super().__init__(offset=offset, ts=ts)
        self.name, self.diffuse, self.counts = name, diffuse, counts
        self.skydir = sky(offset or 0)


class FakeLike:
    def __init__(self, gta):
        self.gta = gta

    def __call__(self):
        return self.gta.value

    def Ts2(self, name, reoptimize=False):
        return self.gta._get(name)["ts"]


class FakeAnalysis:
    """Each source has a norm ("n") and a shape ("s") parameter."""

    def __init__(self, target_ts=100.0, fail=False):
        self.fail, self.saved, self.freed = fail, [], []
        self.fits = []
        self.value, self.status = 10.0, 0
        self.like = FakeLike(self)
        self.sources = [
            Source("target", 0.0, target_ts, 50),
            Source("near", 2.0, 30.0, 40),
            Source("middle", 8.0, 30.0, 40),
            Source("faint", 10.0, 2.0, 40),
            Source("outside", 18.0, 50.0, 40),
            Source("galdiff", None, 500.0, 100, diffuse=True),
            Source("isodiff", None, 500.0, 100, diffuse=True),
        ]
        self.pixel_ra = [s.skydir.ra.deg for s in self.sources[:5]]
        self.roi = SimpleNamespace(sources=self.sources, get_source_by_name=self._get)
        self.pars = {
            (s.name, p): {
                "src_name": s.name,
                "par_name": p,
                "value": 1.0,
                "scale": 2.0,
                "error": 0.1,
                "free": False,
                "min": 0.0,
                "max": 10.0,
                "is_norm": p == "n",
            }
            for s in self.sources
            for p in ("n", "s")
        }

    def _get(self, name):
        return next(s for s in self.sources if s.name == name)

    def get_params(self, freeonly=False):
        return [dict(p) for p in self.pars.values() if p["free"] or not freeonly]

    def free_parameter(self, name, par, free=True):
        self.pars[name, par]["free"] = free

    def free_source(self, name):
        self.free_parameter(name, "n")
        self.free_parameter(name, "s")

    def free_norm(self, name):
        self.free_parameter(name, "n")

    def set_parameter(self, name, par, value, **kwargs):
        self.pars[name, par]["value"] = value

    def _free(self):
        return {k for k, p in self.pars.items() if p["free"]}

    def fit(self, tol, optimizer="MINUIT", update=True):
        self.fits.append((self._free(), optimizer))
        if not self.fail:
            for p in self.pars.values():
                if p["free"]:
                    p["value"] = 3.0
        return {
            "fit_success": not self.fail,
            "fit_quality": 3,
            "fit_status": self.status,
            "loglike": -10.0,
        }

    def update_source(self, name):
        pass

    def write_roi(self, name):
        self.saved.append(name)
        self.freed.append(self._free())

    def model_counts_map(self, name=None):
        pixels = SkyCoord([self.pixel_ra], [[0.0] * 5], unit="deg")
        data = np.zeros((1, 1, 5))
        for i, source in enumerate(self.sources[:5]):
            if name in (None, source.name):
                data[0, 0, i] += source.counts
        if name is None:
            data += 100
        coords = SimpleNamespace(skycoord=pixels)
        image = SimpleNamespace(get_coord=lambda: coords)
        geom = SimpleNamespace(to_image=lambda: image)
        return SimpleNamespace(data=data, geom=geom)


def run(fake, stage_a=True):
    records = {}
    summary = fitting.run_fit(
        fake, "target", Settings(run_stage_a=stage_a), records.__setitem__
    )
    return summary, records


def names(free_set, par):
    return {source for source, p in free_set if p == par}


def test_excess_fraction():
    source = np.array([[[5.0, 9.0]]])
    total = np.array([[[105.0, 9.0]]])
    mask = np.array([[True, False]])
    assert fitting.excess_fraction(source, total, mask) == pytest.approx(0.05)


def test_who_is_free_at_each_stage():
    fake = FakeAnalysis()
    summary, _ = run(fake)
    a, b, c, d = fake.freed
    diffuse = {"galdiff", "isodiff"}
    assert names(a, "s") == {"target", "near", "middle", "faint"}
    assert names(a, "n") == names(a, "s") | diffuse
    assert names(b, "s") == {"target", "near", "middle"}
    assert names(c, "s") == {"target"}
    assert names(c, "n") == {"target", "near"} | diffuse
    assert names(d, "n") == {"target"} | diffuse
    assert names(d, "s") == {"target"}
    assert list(summary["weak_sources"]) == ["faint"]


def test_weak_source_returns_to_catalogue_value():
    fake = FakeAnalysis()
    run(fake)
    assert fake.pars["faint", "s"]["value"] == 1.0


def test_low_ts_target_keeps_catalogue_shape():
    fake = FakeAnalysis(target_ts=10.0)
    summary, _ = run(fake)
    assert names(fake.freed[-1], "s") == set()
    assert fake.pars["target", "s"]["value"] == 1.0
    assert summary["target_shape_free"] is False


def test_records_and_failed_fits():
    fake = FakeAnalysis(fail=True)
    summary, records = run(fake)
    assert list(records) == ["stage_a", "stage_b", "stage_c", "stage_d"]
    assert fake.saved == list(records)
    assert records["stage_a"]["success"] is False
    assert records["stage_a"]["warnings"]
    json.dumps([summary, records], allow_nan=False)


def test_stage_a_avoids_the_100_parameter_limit():
    fake = FakeAnalysis()
    _, records = run(fake)
    assert fake.fits[0][1] == "NEWMINUIT"
    assert records["stage_a"]["optimizer"] == "NEWMINUIT"


def test_ts_is_measured_after_fitting_the_norm():
    fake = FakeAnalysis()
    fitting.measure_ts(fake, "faint", 1e-4)
    free = fake.fits[-1][0]
    assert names(free, "n") == {"faint", "galdiff", "isodiff"}
    assert names(free, "s") == set()
    assert all(p["value"] == 1.0 for p in fake.pars.values())


def test_failed_fit_has_no_likelihood():
    _, records = run(FakeAnalysis(fail=True))
    assert records["stage_a"]["loglike"] is None


def test_unclean_stage_a_is_not_propagated():
    fake = FakeAnalysis()
    fake.status = 156
    summary, records = run(fake)
    # Stage A's values are recorded, but the weak source starts again.
    assert any(p["value"] == 6.0 for p in records["stage_a"]["parameters"])
    assert fake.pars["middle", "s"]["value"] == 3.0
    assert fake.pars["faint", "s"]["value"] == 1.0
    assert summary["stages"]["A"]["status"] == 156


def test_non_finite_likelihood_stops_the_fit():
    fake = FakeAnalysis()
    fake.value = float("nan")
    with pytest.raises(AnalysisError):
        run(fake)


def test_profile_failure_is_not_fatal():
    fake = FakeAnalysis()

    def broken(name):
        raise RuntimeError("infinite value")

    fake.update_source = broken
    summary, _ = run(fake)
    assert summary["target_ts"] == 100.0


def test_stage_a_is_off_by_default():
    assert Settings().run_stage_a is False
    fake = FakeAnalysis()
    summary, records = run(fake, stage_a=False)
    assert list(records) == ["stage_b", "stage_c", "stage_d"]
    assert list(summary["stages"]) == ["B", "C", "D"]


@pytest.mark.parametrize("ts, is_weak", [(30.0, False), (2.0, True)])
def test_outside_the_square_only_ts_counts(ts, is_weak):
    fake = FakeAnalysis()
    source = fake._get("middle")
    source.skydir, source["ts"] = sky(50), ts  # no data pixel there
    weak = fitting.find_weak(fake, ["middle"], Settings())
    assert ("middle" in weak) is is_weak
    if is_weak:
        assert weak["middle"]["excess"] is None
