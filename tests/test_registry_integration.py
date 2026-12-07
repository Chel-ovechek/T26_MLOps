from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

mlflow = pytest.importorskip("mlflow")

from mlflow import MlflowClient

from mlops_team1.registry_registration import register_candidate
from mlops_team1.train import train_model

MODEL_NAME = "team-1-flight-delay-classifier"
SOURCE_COMMIT = "a" * 40
SMOKE_CSV = Path(__file__).parent / "fixtures" / "flights_lr9_smoke.csv"
REQUIRED_TAGS = {
    "validation_status",
    "source_commit",
    "data_sha256",
    "quality_report",
    "owner_team",
    "release_status",
}


@pytest.fixture
def env(tmp_path: Path):
    import hashlib

    prepared = tmp_path / "run" / "prepared.csv"
    prepared.parent.mkdir()
    shutil.copy(SMOKE_CSV, prepared)
    model = tmp_path / "model.joblib"
    train_model(prepared, model, n_estimators=10)
    sha = hashlib.sha256(prepared.read_bytes()).hexdigest()
    summary = {
        "run_id": "00000000-0000-0000-0000-000000000001",
        "prepared_sha256": sha,
        "model_sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
        "test_metrics": {"roc_auc": 1.0},
        "quality_gate": {"passed": True, "minimum_roc_auc": 0.5},
    }
    summary_path = prepared.parent / "run-summary.json"
    summary_path.write_text(json.dumps(summary), encoding="utf-8")
    return {
        "tracking_uri": f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}",
        "artifacts": tmp_path / "artifacts",
        "prepared": prepared,
        "model": model,
        "summary": summary_path,
        "out": tmp_path / "out.json",
        "tmp": tmp_path,
    }


def _register(env, **overrides) -> int:
    args = {
        "tracking_uri": env["tracking_uri"],
        "model_name": MODEL_NAME,
        "owner_team": "team-1",
        "model_path": env["model"],
        "data_path": env["prepared"],
        "summary_path": env["summary"],
        "source_commit": SOURCE_COMMIT,
        "minimum_roc_auc": 0.5,
        "output_path": env["out"],
        "artifact_location": env["artifacts"],
    }
    args.update(overrides)
    return register_candidate(**args)


def _publish(env) -> None:
    target = os.environ.get("REGISTRY_SMOKE_REPORT_DIR")
    if target:
        Path(target).mkdir(parents=True, exist_ok=True)
        shutil.copy(env["out"], Path(target) / "registration.json")


def test_registration_version_signature_tags_and_exact_load(env, monkeypatch) -> None:
    create_model_version = MlflowClient.create_model_version
    logged_model_ids = []

    def create_with_logged_model_id(self, *args, **kwargs):
        logged_model_ids.append(kwargs.get("model_id"))
        return create_model_version(self, *args, **kwargs)

    monkeypatch.setattr(MlflowClient, "create_model_version", create_with_logged_model_id)
    before = mlflow.get_tracking_uri()
    assert _register(env) == 0
    assert mlflow.get_tracking_uri() == before
    result = json.loads(env["out"].read_text(encoding="utf-8"))
    _publish(env)

    assert result["model_name"] == MODEL_NAME
    assert result["resolved_model_uri"] == f"models:/{MODEL_NAME}/{result['model_version']}"
    assert result["prefect_run_id"] == "00000000-0000-0000-0000-000000000001"
    assert result["quality_gate"]["passed"] is True

    client = MlflowClient(tracking_uri=env["tracking_uri"], registry_uri=env["tracking_uri"])
    version = client.get_model_version(MODEL_NAME, result["model_version"])
    assert REQUIRED_TAGS <= set(version.tags)
    assert version.tags["validation_status"] == "passed"
    assert version.tags["release_status"] == "candidate"
    assert version.tags["source_commit"] == SOURCE_COMMIT
    assert version.tags["prefect_run_id"] == result["prefect_run_id"]
    assert version.run_id == result["mlflow_run_id"]
    assert result["mlflow_run_id"] != result["prefect_run_id"]

    alias = client.get_model_version_by_alias(MODEL_NAME, "candidate")
    assert str(alias.version) == str(version.version)

    mlflow.set_tracking_uri(env["tracking_uri"])
    mlflow.set_registry_uri(env["tracking_uri"])
    try:
        exact = mlflow.models.get_model_info(f"models:/{MODEL_NAME}/{version.version}")
        aliased = mlflow.models.get_model_info(f"models:/{MODEL_NAME}@candidate")
        assert exact.run_id == aliased.run_id == result["mlflow_run_id"]
        assert exact.model_id and logged_model_ids == [exact.model_id]
        names = [c.name for c in exact.signature.inputs.inputs]
        assert names == ["DepHour", "IsWeekend"]
        assert exact.signature.outputs is not None
        assert exact.saved_input_example_info is not None
        loaded = mlflow.pyfunc.load_model(f"models:/{MODEL_NAME}@candidate")
        example = mlflow.models.Model.load(exact.model_uri).load_input_example(exact.model_uri)
        out = loaded.predict(example)
        assert out.shape[1] == exact.signature.outputs.inputs[0].shape[1] == 2
    finally:
        mlflow.set_tracking_uri(before)


def test_repeat_returns_same_version_and_keeps_aliases(env) -> None:
    assert _register(env) == 0
    first = json.loads(env["out"].read_text(encoding="utf-8"))
    client = MlflowClient(tracking_uri=env["tracking_uri"], registry_uri=env["tracking_uri"])
    client.set_registered_model_alias(MODEL_NAME, "champion", first["model_version"])

    assert _register(env) == 0
    second = json.loads(env["out"].read_text(encoding="utf-8"))
    assert second["model_version"] == first["model_version"]
    assert second["mlflow_run_id"] == first["mlflow_run_id"]
    assert len(client.search_model_versions(f"name='{MODEL_NAME}'")) == 1
    champion = client.get_model_version_by_alias(MODEL_NAME, "champion")
    assert str(champion.version) == first["model_version"]


def test_repeat_with_other_provenance_is_conflict(env) -> None:
    assert _register(env) == 0
    summary = json.loads(env["summary"].read_text(encoding="utf-8"))
    summary["run_id"] = "00000000-0000-0000-0000-000000000002"
    env["summary"].write_text(json.dumps(summary), encoding="utf-8")
    assert _register(env) == 1
    report = json.loads(env["out"].read_text(encoding="utf-8"))
    assert "prefect_run_id" in report["error"]
    client = MlflowClient(tracking_uri=env["tracking_uri"], registry_uri=env["tracking_uri"])
    assert len(client.search_model_versions(f"name='{MODEL_NAME}'")) == 1


def test_rejected_gate_does_not_touch_registry(env) -> None:
    assert _register(env, minimum_roc_auc=1.1) == 1
    report = json.loads(env["out"].read_text(encoding="utf-8"))
    assert report["status"] == "rejected"
    assert report["quality_gate"]["passed"] is False
    client = MlflowClient(tracking_uri=env["tracking_uri"], registry_uri=env["tracking_uri"])
    assert client.search_registered_models() == []


@pytest.mark.parametrize("content", [b"", b"not a joblib file"])
def test_broken_bundle_is_reported_and_registry_unchanged(env, content) -> None:
    broken = env["tmp"] / "broken.joblib"
    broken.write_bytes(content)
    assert _register(env, model_path=broken) == 1
    report = json.loads(env["out"].read_text(encoding="utf-8"))
    assert report["status"] == "rejected"
    assert "модел" in report["error"]
    client = MlflowClient(tracking_uri=env["tracking_uri"], registry_uri=env["tracking_uri"])
    assert client.search_registered_models() == []


def test_bundle_from_other_run_is_rejected_before_registry(env) -> None:
    import pandas as pd

    from mlops_team1.train import train_model

    other_csv = env["tmp"] / "other" / "prepared.csv"
    other_csv.parent.mkdir()
    frame = pd.read_csv(SMOKE_CSV)
    frame["ArrDelay"] = (frame["ArrDelay"] < 15).astype(int) * 30
    frame.to_csv(other_csv, index=False)
    foreign = env["tmp"] / "foreign.joblib"
    train_model(other_csv, foreign, n_estimators=10)

    code = _register(env, model_path=foreign)
    result = json.loads(env["out"].read_text(encoding="utf-8"))

    assert code == 1
    assert result["status"] == "rejected"
    assert "не относится к оценённому прогону" in result["error"]
    client = MlflowClient(tracking_uri=env["tracking_uri"], registry_uri=env["tracking_uri"])
    assert client.search_model_versions(f"name='{MODEL_NAME}'") == []


def test_other_run_with_same_metrics_is_rejected_by_model_sha(env) -> None:
    from mlops_team1.train import train_model

    other = env["tmp"] / "other-run.joblib"
    train_model(env["prepared"], other, n_estimators=25)
    assert other.read_bytes() != env["model"].read_bytes()

    code = _register(env, model_path=other)
    result = json.loads(env["out"].read_text(encoding="utf-8"))

    assert code == 1
    assert result["status"] == "rejected"
    assert "не относится к оценённому прогону" in result["error"]
    client = MlflowClient(tracking_uri=env["tracking_uri"], registry_uri=env["tracking_uri"])
    assert client.search_model_versions(f"name='{MODEL_NAME}'") == []
    with pytest.raises(Exception):  # noqa: B017 - alias не должен появиться
        client.get_model_version_by_alias(MODEL_NAME, "candidate")


def test_summary_without_model_sha_is_rejected(env) -> None:
    summary = json.loads(env["summary"].read_text(encoding="utf-8"))
    del summary["model_sha256"]
    env["summary"].write_text(json.dumps(summary), encoding="utf-8")

    assert _register(env) == 1
    result = json.loads(env["out"].read_text(encoding="utf-8"))
    assert result["status"] == "rejected"
    assert "model_sha256" in result["error"]
    client = MlflowClient(tracking_uri=env["tracking_uri"], registry_uri=env["tracking_uri"])
    assert client.search_model_versions(f"name='{MODEL_NAME}'") == []


def test_prefect_run_summary_registers_end_to_end(env) -> None:
    pytest.importorskip("prefect")
    import hashlib

    from prefect.testing.utilities import prefect_test_harness

    from mlops_team1.orchestration import flight_delay_training

    contract = Path(__file__).parent.parent / "data" / "contract.json"
    run_dir = env["tmp"] / "flow-run"
    model = env["tmp"] / "flow-model.joblib"
    with prefect_test_harness():
        flight_delay_training(SMOKE_CSV, contract, run_dir, model)

    summary = json.loads((run_dir / "run-summary.json").read_text(encoding="utf-8"))
    assert summary["model_sha256"] == hashlib.sha256(model.read_bytes()).hexdigest()

    code = _register(
        env,
        model_path=model,
        data_path=run_dir / "prepared.csv",
        summary_path=run_dir / "run-summary.json",
    )
    assert code == 0
    result = json.loads(env["out"].read_text(encoding="utf-8"))
    assert result["prefect_run_id"] == str(summary["run_id"])
