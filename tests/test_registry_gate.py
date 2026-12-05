import json
import math

import pytest

from mlops_team1.registry_gate import evaluate_gate

SHA = "a" * 64
COMMIT = "b" * 40


def make_summary(**over):
    summary = {
        "prepared_sha256": SHA,
        "test_metrics": {"roc_auc": 0.8},
        "quality_gate": {"passed": True, "minimum_roc_auc": 0.5},
    }
    summary.update(over)
    return summary


def run(summary=None, **kw):
    args = {"prepared_sha256": SHA, "source_commit": COMMIT, "minimum_roc_auc": 0.5}
    args.update(kw)
    return evaluate_gate(summary if summary is not None else make_summary(), **args)


def test_normal_case_passes():
    r = run()
    assert r == {"passed": True, "roc_auc": 0.8, "minimum_roc_auc": 0.5, "errors": []}
    json.dumps(r)


def test_upstream_passed_false_rejected():
    r = run(make_summary(quality_gate={"passed": False}))
    assert not r["passed"]
    assert any("upstream" in e for e in r["errors"])


@pytest.mark.parametrize("value", ["true", 1, None])
def test_passed_must_be_literal_true(value):
    assert not run(make_summary(quality_gate={"passed": value}))["passed"]


def test_prepared_sha_mismatch_rejected():
    r = run(prepared_sha256="c" * 64)
    assert not r["passed"]
    assert "prepared_sha256 mismatch" in r["errors"]


def test_summary_without_sha_rejected():
    summary = make_summary()
    del summary["prepared_sha256"]
    assert not run(summary)["passed"]


@pytest.mark.parametrize(
    "commit",
    ["abc123", "B" * 40, "b" * 39, "b" * 41, "", None, "b" * 40 + "\n"],
)
def test_bad_commit_rejected(commit):
    assert not run(source_commit=commit)["passed"]


def test_metric_below_threshold_keeps_values():
    r = run(make_summary(test_metrics={"roc_auc": 0.4}))
    assert not r["passed"]
    assert r["roc_auc"] == 0.4
    assert r["minimum_roc_auc"] == 0.5


def test_metric_equal_to_threshold_passes():
    r = run(make_summary(test_metrics={"roc_auc": 0.5}))
    assert r["passed"]


def test_threshold_1_1_rejects_with_actual_metric():
    r = run(make_summary(test_metrics={"roc_auc": 1.0}), minimum_roc_auc=1.1)
    assert not r["passed"]
    assert r["roc_auc"] == 1.0
    assert r["minimum_roc_auc"] == 1.1


@pytest.mark.parametrize("value", ["0.9", None, math.nan, math.inf, -math.inf, True])
def test_bad_metric_rejected(value):
    r = run(make_summary(test_metrics={"roc_auc": value}))
    assert not r["passed"]
    assert r["roc_auc"] is None


def test_missing_metrics_rejected():
    summary = make_summary()
    del summary["test_metrics"]
    assert not run(summary)["passed"]


@pytest.mark.parametrize("threshold", [math.nan, math.inf, "0.5", None])
def test_invalid_threshold_rejected(threshold):
    r = run(minimum_roc_auc=threshold)
    assert not r["passed"]
    assert r["minimum_roc_auc"] is None


def test_non_dict_summary_rejected():
    r = evaluate_gate([], prepared_sha256=SHA, source_commit=COMMIT, minimum_roc_auc=0.5)
    assert not r["passed"]
