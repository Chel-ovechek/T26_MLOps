from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from mlops_team1.stages.validation import validate_stage
from mlops_team1.validate_data import ContractError

SMOKE_CSV = Path(__file__).parent / "fixtures" / "flights_lr9_smoke.csv"


@pytest.fixture
def csv_without_dephour(csv_factory) -> Path:
    frame = pd.read_csv(SMOKE_CSV).drop(columns=["DepHour"])
    return csv_factory(frame, "missing-dephour.csv")


def test_validate_stage_saves_report_before_contract_error(
    csv_without_dephour: Path, contract_path: Path, tmp_path: Path
) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    report_path = run_dir / "01-validation.json"

    with pytest.raises(ContractError) as excinfo:
        validate_stage(csv_without_dephour, contract_path, run_dir)

    message = str(excinfo.value)
    assert str(report_path) in message
    assert "DepHour" in message
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["passed"] is False
    failed = [check for check in report["checks"] if not check["passed"]]
    assert "required_columns" in {check["name"] for check in failed}
    assert any("DepHour" in check["details"] for check in failed)


def test_flow_stops_after_validation_failure(
    csv_without_dephour: Path, contract_path: Path, tmp_path: Path
) -> None:
    pytest.importorskip("prefect")
    from prefect.testing.utilities import prefect_test_harness

    from mlops_team1.orchestration import flight_delay_training

    run_dir = tmp_path / "flow-run"
    model = tmp_path / "model.joblib"
    with prefect_test_harness(), pytest.raises(ContractError):
        flight_delay_training(csv_without_dephour, contract_path, run_dir, model)

    assert (run_dir / "01-validation.json").is_file()
    for name in (
        "prepared.csv",
        "02-preprocessing.json",
        "03-training.json",
        "04-evaluation.json",
        "run-summary.json",
    ):
        assert not (run_dir / name).exists(), name
    assert not model.exists()
