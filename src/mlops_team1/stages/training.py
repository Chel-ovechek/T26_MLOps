from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from mlops_team1.stages.reports import write_report
from mlops_team1.train import train_model


def train_stage(
    prepared_path: Path,
    model_path: Path,
    run_dir: Path,
    *,
    n_estimators: int,
    max_depth: int,
    random_state: int,
) -> dict:
    parameters = {
        "n_estimators": n_estimators,
        "max_depth": max_depth,
        "random_state": random_state,
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = model_path.with_name(f".{model_path.name}.lock")
    try:
        lock_path.touch(exist_ok=False)
    except FileExistsError as exc:
        raise FileExistsError(
            f"Model path is reserved: {model_path}. Choose a new --model."
        ) from exc

    try:
        if model_path.exists() or model_path.is_symlink():
            raise FileExistsError(f"Model path already exists: {model_path}. Choose a new --model.")
        with TemporaryDirectory(dir=model_path.parent) as temp_dir:
            temp_model = Path(temp_dir) / model_path.name
            validation_auc = train_model(prepared_path, temp_model, **parameters)
            temp_model.replace(model_path)
    finally:
        lock_path.unlink()

    report = {
        "model_path": model_path.as_posix(),
        "parameters": parameters,
        "validation_roc_auc": validation_auc,
    }
    write_report(run_dir / "03-training.json", report)
    return report
