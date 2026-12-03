from __future__ import annotations

import json
from pathlib import Path

import pytest

from mlops_team1.stages.preprocessing import TransientPreprocessingError, preprocess_stage
from mlops_team1.validate_data import read_table


def test_preprocess_stage_preserves_schema_order_and_idempotency(tmp_path: Path) -> None:
    src_csv = Path("tests/fixtures/flights_lr9_smoke.csv")
    run_dir = tmp_path / "run-01"

    first = preprocess_stage(src_csv, run_dir)
    prepared_path = Path(first["data_path"])

    assert prepared_path == run_dir / "prepared.csv"
    assert prepared_path.is_file()
    assert first["rows"] == 24
    assert len(first["sha256"]) == 64

    src_headers, src_rows = read_table(src_csv)
    prep_headers, prep_rows = read_table(prepared_path)
    assert prep_headers == src_headers
    assert prep_rows == src_rows
    assert len(prep_rows) == 24

    report_path = run_dir / "02-preprocessing.json"
    assert report_path.is_file()
    report_data = json.loads(report_path.read_text(encoding="utf-8"))
    assert report_data == first

    second = preprocess_stage(src_csv, run_dir)
    assert second == first
    assert prepared_path.read_bytes() == src_csv.read_bytes()
    assert list(run_dir.glob("*.tmp")) == []


def test_preprocess_stage_transient_failure_marker_and_recovery(tmp_path: Path) -> None:
    src_csv = Path("tests/fixtures/flights_lr9_smoke.csv")
    run_dir = tmp_path / "run-transient"

    with pytest.raises(TransientPreprocessingError):
        preprocess_stage(src_csv, run_dir, simulate_transient_failure=True)

    assert (run_dir / ".retry-once").is_file()
    assert not (run_dir / "prepared.csv").exists()

    recovered = preprocess_stage(src_csv, run_dir, simulate_transient_failure=True)
    assert recovered["rows"] == 24
    assert (run_dir / "prepared.csv").is_file()
    assert (run_dir / "02-preprocessing.json").is_file()
