import pytest

from fermireco.exceptions import SourceNameError
from fermireco.io.writer import slug
from fermireco.sources import normalise_name

NAME = "4FGL J1256.1-0547"


@pytest.mark.parametrize("text", [NAME, "J1256.1-0547", " 4FGL  J1256.1-0547 "])
def test_normalise(text):
    assert normalise_name(text) == NAME


@pytest.mark.parametrize("text", ["3C 279", "4FGL J1234.5+6789", "4FGL J2500.0+0000"])
def test_rejects(text):
    with pytest.raises(SourceNameError):
        normalise_name(text)


def test_slug():
    assert slug(NAME) == "4FGL_J1256.1m0547"
