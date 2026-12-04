from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("prefect")

from prefect import flow
from prefect.cache_policies import NO_CACHE
from prefect.states import Failed

from mlops_team1.orchestration import preprocess
from mlops_team1.stages.preprocessing import TransientPreprocessingError


def test_preprocess_task_retry_policy_and_cache() -> None:
    assert preprocess.retries == 2
    assert preprocess.cache_policy == NO_CACHE
    assert callable(preprocess.retry_condition_fn)

    transient_state = Failed(data=TransientPreprocessingError("transient"))
    permanent_os_state = Failed(data=OSError("permanent os error"))
    value_err_state = Failed(data=ValueError("bad value"))

    assert preprocess.retry_condition_fn(preprocess, None, transient_state) is True
    assert preprocess.retry_condition_fn(preprocess, None, permanent_os_state) is False
    assert preprocess.retry_condition_fn(preprocess, None, value_err_state) is False


def test_preprocess_task_retries_transient_error_and_recovers(tmp_path: Path) -> None:
    src_csv = Path("tests/fixtures/flights_lr9_smoke.csv")
    run_dir = tmp_path / "retry-run"

    @flow
    def _runner(csv_path: Path, target_dir: Path) -> dict:
        return preprocess(csv_path, target_dir, simulate_transient_failure=True)

    result = _runner(src_csv, run_dir)
    assert result["rows"] == 24
    assert (run_dir / ".retry-once").is_file()
    assert (run_dir / "prepared.csv").is_file()
