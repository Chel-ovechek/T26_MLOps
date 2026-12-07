"""Команды выпуска и отката модели в MLflow Registry."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from mlops_team1.registry_gate import build_release_manifest
from mlops_team1.stages.reports import write_report
from mlops_team1.train import FEATURES
from mlops_team1.validate_data import sha256_of

REQUIRED_TAGS = {
    "validation_status",
    "source_commit",
    "data_sha256",
    "quality_report",
    "owner_team",
    "release_status",
}


class ReleaseError(ValueError):
    """Отказ выпуска или отката с диагностикой для оператора."""


def _positive_version(value: str) -> str:
    if re.fullmatch(r"[1-9][0-9]*", value) is None:
        raise argparse.ArgumentTypeError("Укажи положительный номер версии.")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    register = commands.add_parser("register", help="Зарегистрировать candidate")
    promote = commands.add_parser("promote", help="Выпустить проверенную версию")
    rollback = commands.add_parser("rollback", help="Восстановить указанную версию")

    for command in (register, promote, rollback):
        command.add_argument("--tracking-uri", required=True)
        command.add_argument("--model-name", required=True)
        command.add_argument("--data", type=Path, required=True)
        command.add_argument("--output", type=Path, required=True)

    register.add_argument("--owner-team", required=True)
    register.add_argument("--model", type=Path, required=True)
    register.add_argument("--summary", type=Path, required=True)
    register.add_argument("--source-commit", required=True)
    register.add_argument("--minimum-roc-auc", type=float, required=True)
    for command in (promote, rollback):
        command.add_argument("--approved-by", required=True)
    promote.add_argument("--reviewed-version", type=_positive_version, required=True)
    rollback.add_argument("--target-version", type=_positive_version, required=True)
    rollback.add_argument("--reason", required=True)
    return parser


def _smoke(uri: str, sample: pd.DataFrame) -> None:
    from mlflow.pyfunc import load_model

    model = load_model(uri)
    signature = model.metadata.signature
    if signature is None or signature.inputs is None or signature.outputs is None:
        raise ReleaseError(f"В модели {uri} отсутствует входная или выходная signature.")
    prediction = np.asarray(model.predict(sample), dtype=float)
    if (
        prediction.shape != (len(sample), 2)
        or not np.isfinite(prediction).all()
        or ((prediction < 0) | (prediction > 1)).any()
    ):
        raise ReleaseError(f"Модель {uri} не вернула две конечные вероятности из [0, 1] на строку.")


def _rollback_target(client, name: str, version: str):
    from mlflow.exceptions import MlflowException

    try:
        return client.get_model_version(name, version)
    except MlflowException as exc:
        if exc.error_code != "RESOURCE_DOES_NOT_EXIST":
            raise
        raise ReleaseError(f"Версия {version} модели {name} не найдена.") from exc


def _manifest(client, args: argparse.Namespace, version, previous_version: str | None) -> dict:
    tags = version.tags
    if tags.get("validation_status") != "passed":
        raise ReleaseError(f"Версия {version.version} не имеет validation_status=passed.")
    missing = sorted(key for key in REQUIRED_TAGS if not tags.get(key))
    if missing:
        raise ReleaseError(f"Нет обязательных тегов версии: {', '.join(missing)}.")
    if sha256_of(args.data) != tags["data_sha256"]:
        raise ReleaseError("SHA-256 подготовленных данных не совпадает с тегом версии.")
    run = client.get_run(version.run_id)
    try:
        gate = {
            "passed": True,
            "roc_auc": run.data.metrics["test_roc_auc"],
            "minimum_roc_auc": float(run.data.params["minimum_roc_auc"]),
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise ReleaseError("В MLflow run отсутствует корректная метрика или порог.") from exc
    decision = {"status": "approved", "approved_by": args.approved_by}
    if args.command == "rollback":
        decision.update(status="rolled_back", reason=args.reason)
    return build_release_manifest(
        model_name=args.model_name,
        model_version=str(version.version),
        previous_champion_version=previous_version,
        mlflow_run_id=version.run_id,
        source_commit=tags["source_commit"],
        data_sha256=tags["data_sha256"],
        quality_gate=gate,
        decision=decision,
    )


def _set_champion(client, args, version, previous_version, sample, manifest) -> None:
    name = args.model_name
    target = str(version.version)
    statuses = [(target, version.tags["release_status"], "approved")]
    if args.command == "rollback" and previous_version is not None and previous_version != target:
        previous = client.get_model_version(name, previous_version)
        statuses.append((previous_version, previous.tags.get("release_status"), "rolled_back"))

    if args.command == "promote":
        current_candidate = client.get_model_version_by_alias(name, "candidate")
        if str(current_candidate.version) != target:
            raise ReleaseError("Candidate изменился после ревью. Нужно одобрить новую версию.")

    client.set_registered_model_alias(name, "champion", target)
    updated_statuses = []
    try:
        champion = client.get_model_version_by_alias(name, "champion")
        if str(champion.version) != target:
            raise ReleaseError("После записи champion указывает на другую версию.")
        _smoke(f"models:/{name}@champion", sample)
        for changed_version, old_status, new_status in statuses:
            if old_status != new_status:
                client.set_model_version_tag(name, changed_version, "release_status", new_status)
                updated_statuses.append((changed_version, old_status))
        write_report(args.output, manifest)
    except Exception:
        for changed_version, old_status in reversed(updated_statuses):
            if old_status is None:
                client.delete_model_version_tag(name, changed_version, "release_status")
            else:
                client.set_model_version_tag(name, changed_version, "release_status", old_status)
        if client.get_registered_model(name).aliases.get("champion") == target:
            if previous_version is None:
                client.delete_registered_model_alias(name, "champion")
            else:
                client.set_registered_model_alias(name, "champion", previous_version)
        raise


def _release(client, args: argparse.Namespace) -> None:
    name = args.model_name
    if args.command == "promote":
        version = client.get_model_version_by_alias(name, "candidate")
        if str(version.version) != args.reviewed_version:
            raise ReleaseError("Текущий candidate отличается от одобренной версии.")
    else:
        version = _rollback_target(client, name, args.target_version)

    stored = client.get_model_version(name, version.version)
    previous = client.get_registered_model(name).aliases.get("champion")
    previous_version = str(previous) if previous is not None else None
    manifest = _manifest(client, args, stored, previous_version)
    sample = pd.read_csv(args.data, usecols=FEATURES, nrows=2)[FEATURES]
    if sample.empty:
        raise ReleaseError("Подготовленный CSV не содержит строк для контрольного предсказания.")
    _smoke(manifest["resolved_model_uri"], sample)
    _set_champion(client, args, stored, previous_version, sample, manifest)


def _register(args: argparse.Namespace) -> int:
    from mlops_team1.registry_registration import register_candidate

    return register_candidate(
        tracking_uri=args.tracking_uri,
        model_name=args.model_name,
        owner_team=args.owner_team,
        model_path=args.model,
        data_path=args.data,
        summary_path=args.summary,
        source_commit=args.source_commit,
        minimum_roc_auc=args.minimum_roc_auc,
        output_path=args.output,
    )


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    inputs = [args.data]
    if args.command == "register":
        inputs.extend((args.model, args.summary))
    if any(args.output.resolve() == source.resolve() for source in inputs):
        parser.error("--output должен отличаться от файлов входных данных.")
    if args.command == "register":
        return _register(args)

    import mlflow
    from mlflow import MlflowClient
    from mlflow.exceptions import MlflowException

    previous_tracking = mlflow.get_tracking_uri()
    previous_registry = mlflow.get_registry_uri()
    try:
        mlflow.set_tracking_uri(args.tracking_uri)
        mlflow.set_registry_uri(args.tracking_uri)
        client = MlflowClient(tracking_uri=args.tracking_uri, registry_uri=args.tracking_uri)
        _release(client, args)
    except (ValueError, OSError, MlflowException) as exc:
        print(f"Ошибка {args.command}: {exc}", file=sys.stderr)
        return 1
    finally:
        mlflow.set_tracking_uri(previous_tracking)
        mlflow.set_registry_uri(previous_registry)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
