import json

import pytest

from mlops_team1.registry_gate import build_release_manifest

NAME = "team-1-flight-delay-classifier"
REQUIRED = {
    "schema_version",
    "model_name",
    "model_version",
    "previous_champion_version",
    "mlflow_run_id",
    "source_commit",
    "data_sha256",
    "resolved_model_uri",
    "quality_gate",
    "decision",
}


def make(**over):
    args = {
        "model_name": NAME,
        "model_version": "2",
        "previous_champion_version": "1",
        "mlflow_run_id": "run-123",
        "source_commit": "b" * 40,
        "data_sha256": "a" * 64,
        "quality_gate": {"passed": True, "minimum_roc_auc": 0.5, "roc_auc": 0.9},
        "decision": {"status": "approved", "approved_by": "reviewer"},
    }
    args.update(over)
    return build_release_manifest(**args)


def test_required_fields_present():
    m = make()
    assert set(m) == REQUIRED
    assert m["schema_version"] == "1.0.0"
    assert m["quality_gate"] == {"passed": True, "minimum_roc_auc": 0.5, "roc_auc": 0.9}
    assert m["decision"] == {"status": "approved", "approved_by": "reviewer"}
    json.dumps(m)


def test_manifest_is_strict_json():
    json.dumps(make(), allow_nan=False)


def test_first_release_previous_is_null():
    assert make(previous_champion_version=None)["previous_champion_version"] is None


def test_previous_champion_preserved():
    assert make(previous_champion_version="1")["previous_champion_version"] == "1"


def test_exact_uri():
    assert make()["resolved_model_uri"] == f"models:/{NAME}/2"


def test_rollback_decision_has_reason():
    m = make(decision={"status": "rolled_back", "approved_by": "op", "reason": "drill"})
    assert m["decision"] == {
        "status": "rolled_back",
        "approved_by": "op",
        "reason": "drill",
    }


def test_rollback_without_reason_rejected():
    with pytest.raises(ValueError):
        make(decision={"status": "rolled_back", "approved_by": "op"})


def test_secret_like_keys_not_copied():
    m = make(
        quality_gate={
            "passed": True,
            "minimum_roc_auc": 0.5,
            "roc_auc": 0.9,
            "token": "x",
        },
        decision={"status": "approved", "approved_by": "r", "api_key": "y"},
    )
    text = json.dumps(m).lower()
    assert "token" not in text
    assert "api_key" not in text
    assert "password" not in text


@pytest.mark.parametrize("commit", ["abc", "B" * 40, "b" * 39, "b" * 40 + "\n"])
def test_bad_commit_rejected(commit):
    with pytest.raises(ValueError):
        make(source_commit=commit)


@pytest.mark.parametrize("digest", ["a" * 63, "A" * 64, "", None, "a" * 64 + "\n"])
def test_bad_data_hash_rejected(digest):
    with pytest.raises(ValueError):
        make(data_sha256=digest)


@pytest.mark.parametrize("version", [2, "", None, "latest", "0", "-1", "01", "1.5", "2\n", " 2"])
def test_model_version_must_be_positive_number(version):
    with pytest.raises(ValueError):
        make(model_version=version)


@pytest.mark.parametrize("version", [1, "", "latest", "0", "-1", "01", "1\n"])
def test_previous_champion_must_be_positive_number_or_null(version):
    with pytest.raises(ValueError):
        make(previous_champion_version=version)


def test_failed_quality_gate_rejected():
    with pytest.raises(ValueError):
        make(quality_gate={"passed": False})


def test_metric_below_threshold_rejected():
    gate = {"passed": True, "minimum_roc_auc": 0.9, "roc_auc": 0.4}
    with pytest.raises(ValueError):
        make(quality_gate=gate)


def test_metric_equal_to_threshold_accepted():
    gate = {"passed": True, "minimum_roc_auc": 0.5, "roc_auc": 0.5}
    assert make(quality_gate=gate)["quality_gate"]["roc_auc"] == 0.5


@pytest.mark.parametrize(
    "value",
    [{"token": "x"}, float("nan"), float("inf"), -float("inf"), "0.5", None, True],
)
@pytest.mark.parametrize("key", ["minimum_roc_auc", "roc_auc"])
def test_non_finite_or_non_numeric_metric_rejected(key, value):
    gate = {"passed": True, "minimum_roc_auc": 0.5, "roc_auc": 0.9}
    gate[key] = value
    with pytest.raises(ValueError):
        make(quality_gate=gate)


def test_unknown_status_rejected():
    with pytest.raises(ValueError):
        make(decision={"status": "candidate", "approved_by": "r"})


def test_missing_approver_rejected():
    with pytest.raises(ValueError):
        make(decision={"status": "approved"})
