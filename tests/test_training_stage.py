from pathlib import Path

import pytest

from mlops_team1.model_io import load_bundle
from mlops_team1.stages.training import train_stage

SMOKE_DATA = Path(__file__).parent / "fixtures" / "flights_lr9_smoke.csv"


def test_train_stage_records_requested_seed(tmp_path):
    model_path = tmp_path / "model.joblib"
    report = train_stage(
        SMOKE_DATA, model_path, tmp_path, n_estimators=80, max_depth=4, random_state=23
    )

    assert load_bundle(model_path)["parameters"]["random_state"] == 23
    assert report["parameters"]["random_state"] == 23
    assert (tmp_path / "03-training.json").is_file()


def test_train_stage_leaves_no_training_report_when_model_path_is_blocked(tmp_path):
    blocked_parent = tmp_path / "blocker"
    blocked_parent.write_text("A file cannot be a model directory.", encoding="utf-8")

    with pytest.raises(OSError):
        train_stage(
            SMOKE_DATA,
            blocked_parent / "model.joblib",
            tmp_path,
            n_estimators=80,
            max_depth=4,
            random_state=42,
        )

    assert not (tmp_path / "03-training.json").exists()


@pytest.mark.parametrize("existing_name", ["model.joblib", ".model.joblib.lock"])
def test_train_stage_keeps_existing_model_or_reservation(tmp_path, existing_name):
    model_path = tmp_path / "model.joblib"
    existing_path = tmp_path / existing_name
    existing_path.write_bytes(b"previous run")
    run_dir = tmp_path / "new-run"

    with pytest.raises(FileExistsError, match="Choose a new --model"):
        train_stage(
            SMOKE_DATA,
            model_path,
            run_dir,
            n_estimators=80,
            max_depth=4,
            random_state=42,
        )

    assert existing_path.read_bytes() == b"previous run"
    assert sorted(path.name for path in tmp_path.iterdir()) == [existing_name]
