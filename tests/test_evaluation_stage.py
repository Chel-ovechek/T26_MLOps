import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from mlops_team1.model_io import load_bundle
from mlops_team1.stages import evaluation
from mlops_team1.train import train_model

PERFECT = {"roc_auc": 1.0, "precision": 1.0, "recall": 1.0, "f1": 1.0}


@pytest.fixture
def smoke_inputs(tmp_path):
    source = Path(__file__).parent / "fixtures" / "flights_lr9_smoke.csv"
    prepared = tmp_path / "prepared.csv"
    shutil.copyfile(source, prepared)
    model = tmp_path / "model.joblib"
    train_model(prepared, model, n_estimators=80, max_depth=4, random_state=42)
    return prepared, model


def test_smoke_evaluates_four_held_out_rows(smoke_inputs, tmp_path):
    prepared, model = smoke_inputs
    assert load_bundle(model)["split"]["validation_end"] == 20
    result = evaluation.evaluate_stage(
        prepared, model, tmp_path, threshold=0.5, minimum_roc_auc=0.5
    )
    assert result["test_rows"] == 4
    assert result["metrics"] == PERFECT
    assert result["passed"] is True


def test_split_excludes_validation_row_and_threshold_changes_classification(tmp_path, monkeypatch):
    class HourScore:
        def predict_proba(self, features):
            scores = features["DepHour"].to_numpy() / 10
            return np.column_stack((1 - scores, scores))

    prepared = tmp_path / "prepared.csv"
    # The earliest row is a negative with the highest score. Including it lowers AUC.
    prepared.write_text(
        "FlightDate,DepHour,ArrDelay\n2026-01-03,8,15\n2026-01-01,9,0\n2026-01-02,6,0\n",
        encoding="utf-8",
    )
    bundle = {"model": HourScore(), "features": ["DepHour"], "split": {"validation_end": 1}}
    monkeypatch.setattr(evaluation, "load_bundle", lambda _: bundle)
    for threshold, expected in [(0.5, (0.5, 1.0, 2 / 3)), (0.85, (0.0, 0.0, 0.0))]:
        result = evaluation.evaluate_stage(
            prepared, tmp_path / "model.joblib", tmp_path, threshold=threshold, minimum_roc_auc=1.0
        )
        assert result["test_rows"] == 2
        assert result["metrics"] == pytest.approx(dict(zip(PERFECT, (1.0, *expected), strict=True)))


def test_failed_gate_writes_metrics_before_raising(smoke_inputs, tmp_path):
    prepared, model = smoke_inputs
    path = tmp_path / "04-evaluation.json"
    with pytest.raises(ValueError) as error:
        evaluation.evaluate_stage(prepared, model, tmp_path, threshold=0.5, minimum_roc_auc=1.1)
    assert str(path) in str(error.value)
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["passed"] is False
    assert report["minimum_roc_auc"] == 1.1
    assert report["metrics"] == PERFECT
