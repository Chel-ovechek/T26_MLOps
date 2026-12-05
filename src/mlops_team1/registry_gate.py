"""Правила допуска модели в Registry (ЛР10)."""

from __future__ import annotations

import math
import re
from typing import Any

_GIT_SHA_RE = re.compile(r"[0-9a-f]{40}")
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
_VERSION_RE = re.compile(r"[1-9][0-9]*")
SCHEMA_VERSION = "1.0.0"
_STATUSES = ("approved", "rolled_back")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _finite_number(name: str, value: Any) -> float:
    if not _is_number(value) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def _require_str(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value


def _require_version(name: str, value: Any) -> str:
    if not isinstance(value, str) or not _VERSION_RE.fullmatch(value):
        raise ValueError(f"{name} must be a positive version number")
    return value


def evaluate_gate(
    summary: dict[str, Any],
    *,
    prepared_sha256: str,
    source_commit: str,
    minimum_roc_auc: float,
) -> dict[str, Any]:
    """Проверить summary Prefect. Чистая функция, без обращения к MLflow."""
    errors: list[str] = []

    threshold: float | None = None
    if _is_number(minimum_roc_auc) and math.isfinite(minimum_roc_auc):
        threshold = float(minimum_roc_auc)
    else:
        errors.append("minimum_roc_auc must be a finite number")

    if not isinstance(summary, dict):
        errors.append("summary must be an object")
        summary = {}

    upstream = summary.get("quality_gate")
    if not isinstance(upstream, dict) or upstream.get("passed") is not True:
        errors.append("upstream quality gate did not pass")

    expected_sha = summary.get("prepared_sha256")
    if not isinstance(expected_sha, str) or not expected_sha:
        errors.append("summary has no prepared_sha256")
    elif expected_sha != prepared_sha256:
        errors.append("prepared_sha256 mismatch")

    if not isinstance(source_commit, str) or not _GIT_SHA_RE.fullmatch(source_commit):
        errors.append("source_commit must be a full 40-character git SHA")

    roc_auc: float | None = None
    metrics = summary.get("test_metrics")
    raw = metrics.get("roc_auc") if isinstance(metrics, dict) else None
    if _is_number(raw) and math.isfinite(raw):
        roc_auc = float(raw)
    else:
        errors.append("test_metrics.roc_auc is missing or not finite")

    if roc_auc is not None and threshold is not None and roc_auc < threshold:
        errors.append(f"roc_auc {roc_auc} is below minimum_roc_auc {threshold}")

    return {
        "passed": not errors,
        "roc_auc": roc_auc,
        "minimum_roc_auc": threshold,
        "errors": errors,
    }


def build_release_manifest(
    *,
    model_name: str,
    model_version: str,
    previous_champion_version: str | None,
    mlflow_run_id: str,
    source_commit: str,
    data_sha256: str,
    quality_gate: dict[str, Any],
    decision: dict[str, Any],
) -> dict[str, Any]:
    """Собрать release manifest. Поля берутся только явно, лишние ключи отбрасываются."""
    _require_str("model_name", model_name)
    _require_version("model_version", model_version)
    _require_str("mlflow_run_id", mlflow_run_id)
    if previous_champion_version is not None:
        _require_version("previous_champion_version", previous_champion_version)
    if not isinstance(source_commit, str) or not _GIT_SHA_RE.fullmatch(source_commit):
        raise ValueError("source_commit must be a full 40-character git SHA")
    if not isinstance(data_sha256, str) or not _SHA256_RE.fullmatch(data_sha256):
        raise ValueError("data_sha256 must be a 64-character hex SHA-256")
    if not isinstance(quality_gate, dict) or quality_gate.get("passed") is not True:
        raise ValueError("quality_gate.passed must be true")
    if not isinstance(decision, dict):
        raise TypeError("decision must be an object")

    minimum_roc_auc = _finite_number(
        "quality_gate.minimum_roc_auc", quality_gate.get("minimum_roc_auc")
    )
    roc_auc = _finite_number("quality_gate.roc_auc", quality_gate.get("roc_auc"))
    if roc_auc < minimum_roc_auc:
        raise ValueError("quality_gate.roc_auc is below minimum_roc_auc")

    status = decision.get("status")
    if status not in _STATUSES:
        raise ValueError(f"decision.status must be one of {_STATUSES}")
    approved_by = _require_str("decision.approved_by", decision.get("approved_by"))

    out_decision: dict[str, Any] = {"status": status, "approved_by": approved_by}
    if status == "rolled_back":
        out_decision["reason"] = _require_str("decision.reason", decision.get("reason"))

    return {
        "schema_version": SCHEMA_VERSION,
        "model_name": model_name,
        "model_version": model_version,
        "previous_champion_version": previous_champion_version,
        "mlflow_run_id": mlflow_run_id,
        "source_commit": source_commit,
        "data_sha256": data_sha256,
        "resolved_model_uri": f"models:/{model_name}/{model_version}",
        "quality_gate": {
            "passed": True,
            "minimum_roc_auc": minimum_roc_auc,
            "roc_auc": roc_auc,
        },
        "decision": out_decision,
    }
