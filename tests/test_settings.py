import pytest

from fermireco.exceptions import ConfigurationError
from fermireco.settings import load_settings


def test_override(tmp_path):
    path = tmp_path / "s.toml"
    path.write_text("zmax = 100")
    assert load_settings(path).zmax == 100.0


@pytest.mark.parametrize(
    "text", ["zmaxx = 1", 'zmax = "90"', "emin = -1", "window_days = -1"]
)
def test_bad_settings(tmp_path, text):
    path = tmp_path / "s.toml"
    path.write_text(text)
    with pytest.raises(ConfigurationError):
        load_settings(path)
