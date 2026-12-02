from __future__ import annotations

from pathlib import Path

import pandas as pd

from mlops_team1.evaluate import classification_metrics
from mlops_team1.model_io import load_bundle
from mlops_team1.stages.reports import write_report


def evaluate_stage(
    prepared_path: Path,
    model_path: Path,
    run_dir: Path,
    *,
    threshold: float,
    minimum_roc_auc: float,
) -> dict:
    bundle = load_bundle(model_path)
    data = pd.read_csv(prepared_path, parse_dates=["FlightDate"])
    data = data.sort_values("FlightDate", kind="stable")
    test = data.iloc[bundle["split"]["validation_end"] :]
    labels = (test["ArrDelay"] >= 15).astype(int).to_numpy()
    scores = bundle["model"].predict_proba(test[bundle["features"]])[:, 1]
    metrics = classification_metrics(labels, scores, threshold=threshold)
    passed = metrics["roc_auc"] >= minimum_roc_auc

    report = {
        "test_rows": len(test),
        "metrics": metrics,
        "threshold": threshold,
        "minimum_roc_auc": minimum_roc_auc,
        "passed": passed,
    }
    report_path = run_dir / "04-evaluation.json"
    write_report(report_path, report)
    if not passed:
        raise ValueError(f"ROC AUC {metrics['roc_auc']:.4f} < {minimum_roc_auc}. See {report_path}")
    return report
