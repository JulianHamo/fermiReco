import json

from fermireco.main import main


def test_analyze_creates_run(tmp_path, monkeypatch):
    monkeypatch.setattr("fermireco.pipeline.run", lambda *args: None)
    args = ["analyze", "4FGL", "J1256.1-0547", "--output", str(tmp_path)]
    assert main(args) == 0
    record = json.loads(next(tmp_path.rglob("run.json")).read_text())
    assert record["source"] == "4FGL J1256.1-0547"
    assert next(tmp_path.rglob("pipeline.log")).stat().st_size > 0


def test_half_position_fails(tmp_path):
    args = ["analyze", "J1256.1-0547", "--ra", "1", "--output", str(tmp_path)]
    assert main(args) == 2
    assert not list(tmp_path.iterdir())
