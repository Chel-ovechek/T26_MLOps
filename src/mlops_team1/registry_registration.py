"""Регистрация модели Prefect в MLflow Model Registry (ЛР10, владелец — Никита)."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import pandas as pd

from mlops_team1.evaluate import classification_metrics
from mlops_team1.model_io import load_bundle
from mlops_team1.registry_gate import evaluate_gate

EXPERIMENT_NAME = "team-1-flight-delay-registry"
FEATURES = ["DepHour", "IsWeekend"]
REPORT_NAME = "04-evaluation.json"
ROC_AUC_TOLERANCE = 1e-9


class RegistrationError(Exception):
    """Отказ регистрации, который не должен менять Registry."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_output(output_path: Path, payload: dict) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    output_path.write_text(text, encoding="utf-8", newline="\n")


def _read_summary(summary_path: Path) -> dict:
    try:
        summary = json.loads(Path(summary_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RegistrationError(f"Не удалось прочитать summary: {type(exc).__name__}") from exc
    if not isinstance(summary, dict):
        raise RegistrationError("Summary должен быть JSON-объектом")
    return summary


def _check_bundle(model_path: Path, data: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    try:
        bundle = load_bundle(model_path)
    except (ValueError, OSError) as exc:
        raise RegistrationError(f"Ошибка загрузки модели: {type(exc).__name__}: {exc}") from exc
    if list(bundle["features"]) != FEATURES:
        raise RegistrationError(f"Признаки модели {bundle['features']} не равны {FEATURES}")
    sample = data[FEATURES].head(5).reset_index(drop=True)
    try:
        proba = bundle["model"].predict_proba(sample)
    except Exception as exc:
        raise RegistrationError(f"predict_proba не выполнился: {type(exc).__name__}") from exc
    if not all(math.isfinite(float(v)) and 0.0 <= float(v) <= 1.0 for v in proba.ravel()):
        raise RegistrationError("predict_proba вернул значение вне [0, 1]")
    return bundle, sample


def _verify_model_sha256(model_sha256: str, summary: dict) -> None:
    """SHA-256 регистрируемого файла должен совпасть с SHA-256 оценённой модели в summary."""
    claimed = summary.get("model_sha256")
    if not isinstance(claimed, str) or not claimed:
        raise RegistrationError(
            "В summary нет model_sha256: связь модели с оценённым прогоном не доказана. "
            "Перезапусти flow, чтобы он записал model_sha256."
        )
    if claimed != model_sha256:
        raise RegistrationError(
            "Модель не относится к оценённому прогону: SHA-256 в summary "
            f"{claimed}, у переданной модели {model_sha256}"
        )


def _verify_bundle_matches_evaluation(bundle: dict, data_path: Path, summary: dict) -> None:
    """Сверяет bundle с оценённым прогоном: ROC AUC на тесте должен совпасть с summary.

    Считается тем же способом, что в evaluate_stage (сортировка по FlightDate, срез
    после validation_end, метка ArrDelay >= 15). Чужой, но корректный bundle даёт
    другой ROC AUC и отклоняется до записи в Registry.
    """
    try:
        frame = pd.read_csv(data_path, parse_dates=["FlightDate"])
        frame = frame.sort_values("FlightDate", kind="stable")
        test = frame.iloc[bundle["split"]["validation_end"] :]
        labels = (test["ArrDelay"] >= 15).astype(int).to_numpy()
        scores = bundle["model"].predict_proba(test[bundle["features"]])[:, 1]
        actual = classification_metrics(labels, scores)["roc_auc"]
    except Exception as exc:
        raise RegistrationError(
            f"Не удалось пересчитать ROC AUC модели на тесте: {type(exc).__name__}: {exc}"
        ) from exc
    claimed = (summary.get("test_metrics") or {}).get("roc_auc")
    if not isinstance(claimed, (int, float)) or abs(actual - float(claimed)) > ROC_AUC_TOLERANCE:
        raise RegistrationError(
            f"Модель не относится к оценённому прогону: ROC AUC в summary {claimed}, "
            f"пересчитанный по переданной модели {actual:.6f}"
        )


def _find_existing(client, model_name: str, model_sha256: str):
    from mlflow.exceptions import MlflowException

    try:
        versions = client.search_model_versions(f"name='{model_name}'")
    except MlflowException:
        return None
    for version in versions:
        if (version.tags or {}).get("model_sha256") == model_sha256:
            return version
    return None


def _result(model_name, version, run_id, tags, quality_gate) -> dict:
    return {
        "status": "registered",
        "model_name": model_name,
        "model_version": str(version),
        "mlflow_run_id": run_id,
        "prefect_run_id": tags["prefect_run_id"],
        "source_commit": tags["source_commit"],
        "data_sha256": tags["data_sha256"],
        "resolved_model_uri": f"models:/{model_name}/{version}",
        "quality_gate": quality_gate,
    }


def _register(
    *,
    tracking_uri,
    model_name,
    owner_team,
    model_path,
    data_path,
    summary_path,
    source_commit,
    minimum_roc_auc,
    artifact_location,
    gate,
    summary,
) -> dict:
    import mlflow
    import mlflow.sklearn
    from mlflow import MlflowClient
    from mlflow.exceptions import MlflowException
    from mlflow.models import infer_signature

    data = pd.read_csv(data_path)
    bundle, sample = _check_bundle(model_path, data)
    model_sha256 = _sha256(model_path)
    _verify_model_sha256(model_sha256, summary)
    _verify_bundle_matches_evaluation(bundle, data_path, summary)
    prepared_sha256 = _sha256(data_path)
    summary_dir = Path(summary_path).parent
    report_file = summary_dir / REPORT_NAME
    try:
        quality_report = report_file.relative_to(Path.cwd()).as_posix()
    except ValueError:
        quality_report = f"{summary_dir.name}/{REPORT_NAME}"
    tags = {
        "validation_status": "passed",
        "source_commit": source_commit,
        "data_sha256": prepared_sha256,
        "quality_report": quality_report,
        "owner_team": owner_team,
        "release_status": "candidate",
        "prefect_run_id": str(summary["run_id"]),
        "model_sha256": model_sha256,
    }

    client = MlflowClient(tracking_uri=tracking_uri, registry_uri=tracking_uri)
    existing = _find_existing(client, model_name, model_sha256)
    if existing is not None:
        old = existing.tags or {}
        for key in ("source_commit", "data_sha256", "prefect_run_id"):
            if old.get(key) != tags[key]:
                raise RegistrationError(
                    f"Конфликт происхождения для версии {existing.version}: тег {key} отличается"
                )
        return _result(model_name, existing.version, existing.run_id, tags, gate)

    old_tracking, old_registry = mlflow.get_tracking_uri(), mlflow.get_registry_uri()
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_registry_uri(tracking_uri)
    try:
        experiment = client.get_experiment_by_name(EXPERIMENT_NAME)
        if experiment is None:
            location = Path(artifact_location).resolve().as_uri() if artifact_location else None
            experiment_id = client.create_experiment(EXPERIMENT_NAME, artifact_location=location)
        else:
            experiment_id = experiment.experiment_id
        try:
            client.create_registered_model(model_name, tags={"owner_team": owner_team})
        except MlflowException:
            pass  # модель уже есть

        signature = infer_signature(sample, bundle["model"].predict_proba(sample))
        with mlflow.start_run(experiment_id=experiment_id, run_name="register-candidate") as run:
            mlflow.log_metric("test_roc_auc", float(gate["roc_auc"]))
            mlflow.log_param("minimum_roc_auc", float(minimum_roc_auc))
            mlflow.set_tags({"prefect_run_id": tags["prefect_run_id"]})
            info = mlflow.sklearn.log_model(
                bundle["model"],
                name="model",
                signature=signature,
                input_example=sample.head(2),
                pyfunc_predict_fn="predict_proba",
                serialization_format="cloudpickle",
            )
            version = client.create_model_version(
                model_name,
                source=info.model_uri,
                run_id=run.info.run_id,
                tags=tags,
                model_id=info.model_id,
            )
        stored = client.get_model_version(model_name, version.version)
        missing = [k for k, v in tags.items() if (stored.tags or {}).get(k) != v]
        if missing:
            raise RegistrationError(f"Теги не прочитались из Registry: {', '.join(missing)}")
        client.set_registered_model_alias(model_name, "candidate", version.version)
        return _result(model_name, version.version, run.info.run_id, tags, gate)
    finally:
        mlflow.set_tracking_uri(old_tracking)
        mlflow.set_registry_uri(old_registry)


def register_candidate(
    *,
    tracking_uri: str,
    model_name: str,
    owner_team: str,
    model_path: Path,
    data_path: Path,
    summary_path: Path,
    source_commit: str,
    minimum_roc_auc: float,
    output_path: Path,
    artifact_location: Path | None = None,
) -> int:
    """Регистрирует bundle Prefect как candidate. Возвращает код процесса (0 или 1)."""
    gate = None
    try:
        summary = _read_summary(summary_path)
        try:
            prepared_sha256 = _sha256(data_path)
        except OSError as exc:
            raise RegistrationError(f"prepared.csv недоступен: {type(exc).__name__}") from exc
        gate = evaluate_gate(
            summary,
            prepared_sha256=prepared_sha256,
            source_commit=source_commit,
            minimum_roc_auc=minimum_roc_auc,
        )
        if not gate["passed"]:
            raise RegistrationError("Quality gate не пройден: " + "; ".join(gate["errors"]))
        payload = _register(
            tracking_uri=tracking_uri,
            model_name=model_name,
            owner_team=owner_team,
            model_path=Path(model_path),
            data_path=Path(data_path),
            summary_path=Path(summary_path),
            source_commit=source_commit,
            minimum_roc_auc=minimum_roc_auc,
            artifact_location=artifact_location,
            gate=gate,
            summary=summary,
        )
        code = 0
    except RegistrationError as exc:
        payload = {"status": "rejected", "error": str(exc), "quality_gate": gate}
        code = 1
    except Exception as exc:  # noqa: BLE001 - отчёт и ненулевой код вместо трассировки
        payload = {
            "status": "error",
            "error": f"{type(exc).__name__}: {exc}",
            "quality_gate": gate,
        }
        code = 1
    _write_output(Path(output_path), payload)
    return code
