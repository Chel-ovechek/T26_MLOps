from __future__ import annotations

import argparse
import hashlib
from math import isfinite
from pathlib import Path

from prefect import flow, get_run_logger, task
from prefect.cache_policies import NO_CACHE
from prefect.runtime import flow_run

from mlops_team1.stages.evaluation import evaluate_stage
from mlops_team1.stages.preprocessing import TransientPreprocessingError, preprocess_stage
from mlops_team1.stages.reports import write_report
from mlops_team1.stages.training import train_stage
from mlops_team1.stages.validation import validate_stage

RUN_OUTPUTS = (
    "01-validation.json",
    "prepared.csv",
    "02-preprocessing.json",
    "03-training.json",
    "04-evaluation.json",
    "run-summary.json",
)


def _retry_only_transient_preprocessing(task, task_run, state) -> bool:
    if state is None:
        return False
    exc = state.result(raise_on_failure=False)
    return isinstance(exc, TransientPreprocessingError)


@task(retries=0, cache_policy=NO_CACHE)
def validate(data: Path, contract: Path, run_dir: Path) -> dict:
    report = validate_stage(data, contract, run_dir)
    get_run_logger().info("Validated %s rows, SHA-256 %s", report["rows"], report["sha256"])
    return report


@task(
    retries=2,
    retry_delay_seconds=0.1,
    retry_condition_fn=_retry_only_transient_preprocessing,
    cache_policy=NO_CACHE,
)
def preprocess(
    data: Path,
    run_dir: Path,
    *,
    simulate_transient_failure: bool = False,
) -> dict:
    report = preprocess_stage(
        data,
        run_dir,
        simulate_transient_failure=simulate_transient_failure,
    )
    get_run_logger().info("Prepared %s rows, SHA-256 %s", report["rows"], report["sha256"])
    return report


@task(retries=0, cache_policy=NO_CACHE)
def train(
    prepared_path: Path,
    model: Path,
    run_dir: Path,
    *,
    n_estimators: int,
    max_depth: int,
    random_state: int,
) -> dict:
    report = train_stage(
        prepared_path,
        model,
        run_dir,
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=random_state,
    )
    get_run_logger().info("Validation ROC AUC %.4f", report["validation_roc_auc"])
    return report


@task(retries=0, cache_policy=NO_CACHE)
def evaluate(
    prepared_path: Path, model: Path, run_dir: Path, *, threshold: float, minimum_roc_auc: float
) -> dict:
    report = evaluate_stage(
        prepared_path, model, run_dir, threshold=threshold, minimum_roc_auc=minimum_roc_auc
    )
    get_run_logger().info("Evaluation metrics %s", report["metrics"])
    return report


@flow(name="flight-delay-training", retries=0)
def flight_delay_training(
    data: Path,
    contract: Path,
    run_dir: Path,
    model: Path,
    *,
    n_estimators: int = 80,
    max_depth: int = 4,
    random_state: int = 42,
    threshold: float = 0.5,
    minimum_roc_auc: float = 0.5,
    simulate_transient_failure: bool = False,
) -> dict:
    if not isfinite(minimum_roc_auc):
        raise ValueError("minimum_roc_auc must be finite")

    outputs = [run_dir / name for name in RUN_OUTPUTS]
    inputs = {path.resolve() for path in (data, contract)}
    model_target = model.resolve()
    if model_target in inputs or any(path.resolve() in inputs | {model_target} for path in outputs):
        raise ValueError("Input, model and run artifact paths must be distinct")

    try:
        run_dir.mkdir(parents=True)
    except FileExistsError as exc:
        raise FileExistsError(
            f"Run directory already exists: {run_dir}. Choose a new --run-dir."
        ) from exc

    get_run_logger().info("Flow run ID %s; reports in %s", flow_run.id, run_dir)
    validation_report = validate(data, contract, run_dir)
    preprocessing_report = preprocess(
        data,
        run_dir,
        simulate_transient_failure=simulate_transient_failure,
    )
    prepared_path = Path(preprocessing_report["data_path"])
    training_report = train(
        prepared_path,
        model,
        run_dir,
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=random_state,
    )
    model_sha256 = hashlib.sha256(Path(training_report["model_path"]).read_bytes()).hexdigest()
    evaluation_report = evaluate(
        prepared_path,
        Path(training_report["model_path"]),
        run_dir,
        threshold=threshold,
        minimum_roc_auc=minimum_roc_auc,
    )
    summary = {
        "flow": "flight-delay-training",
        "run_id": flow_run.id,
        "run_name": flow_run.name,
        "stages": ["validate", "preprocess", "train", "evaluate"],
        "data_path": data.as_posix(),
        "contract_path": contract.as_posix(),
        "data_sha256": validation_report["sha256"],
        "prepared_path": preprocessing_report["data_path"],
        "prepared_sha256": preprocessing_report["sha256"],
        "model_path": training_report["model_path"],
        "model_sha256": model_sha256,
        "parameters": training_report["parameters"],
        "test_metrics": evaluation_report["metrics"],
        "quality_gate": {
            "threshold": threshold,
            "minimum_roc_auc": minimum_roc_auc,
            "passed": evaluation_report["passed"],
        },
    }
    write_report(run_dir / "run-summary.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Prefect flight delay training flow")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True, help="New run directory")
    parser.add_argument("--model", type=Path, required=True, help="New model file path")
    parser.add_argument("--n-estimators", type=int, default=80)
    parser.add_argument("--max-depth", type=int, default=4)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--minimum-roc-auc", type=float, default=0.5)
    parser.add_argument(
        "--simulate-transient-failure",
        action="store_true",
        default=False,
        help="Simulate a transient I/O error on the first preprocessing attempt",
    )
    args = parser.parse_args()
    if not isfinite(args.minimum_roc_auc):
        parser.error("--minimum-roc-auc must be finite")
    flight_delay_training(**vars(args))


if __name__ == "__main__":
    main()
