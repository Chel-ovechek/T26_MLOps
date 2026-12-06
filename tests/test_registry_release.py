from argparse import Namespace
from json import loads
from types import SimpleNamespace

import pandas as pd
import pytest

from mlops_team1 import registry
from mlops_team1.validate_data import sha256_of

NAME = "team-1-flight-delay-classifier"


class FakeRegistry:
    def __init__(self, data):
        self.aliases = {"candidate": "1"}
        self.candidate_reads = []
        self.alias_updates = []
        self.versions = {
            number: SimpleNamespace(
                version=number,
                run_id=f"run-{number}",
                tags={
                    "validation_status": "passed",
                    "source_commit": "a" * 40,
                    "data_sha256": sha256_of(data),
                    "quality_report": "reports/prefect/run/04-evaluation.json",
                    "owner_team": "team-1",
                    "release_status": "candidate",
                },
            )
            for number in ("1", "2")
        }

    def get_registered_model(self, name):
        assert name == NAME
        return SimpleNamespace(aliases=self.aliases.copy())

    def get_model_version_by_alias(self, name, alias):
        number = self.aliases[alias]
        if alias == "candidate" and self.candidate_reads:
            number = self.candidate_reads.pop(0)
        return self.get_model_version(name, number)

    def get_model_version(self, name, version):
        assert name == NAME
        if version not in self.versions:
            from mlflow.exceptions import MlflowException
            from mlflow.protos.databricks_pb2 import RESOURCE_DOES_NOT_EXIST

            raise MlflowException("Model version not found", RESOURCE_DOES_NOT_EXIST)
        return self.versions[version]

    def get_run(self, run_id):
        assert run_id in {"run-1", "run-2"}
        return SimpleNamespace(
            data=SimpleNamespace(metrics={"test_roc_auc": 0.9}, params={"minimum_roc_auc": "0.5"})
        )

    def set_registered_model_alias(self, name, alias, version):
        assert name == NAME
        self.aliases[alias] = version
        self.alias_updates.append(version)

    def delete_registered_model_alias(self, name, alias):
        assert name == NAME
        del self.aliases[alias]

    def set_model_version_tag(self, name, version, key, value):
        self.get_model_version(name, version).tags[key] = value


@pytest.fixture
def release(tmp_path, monkeypatch):
    data = tmp_path / "prepared.csv"
    data.write_text("DepHour,IsWeekend,ArrDelay\n8,0,20\n", encoding="utf-8")
    args = Namespace(
        command="promote",
        model_name=NAME,
        reviewed_version="1",
        data=data,
        approved_by="reviewer",
        output=tmp_path / "manifest.json",
    )
    smoke_uris = []

    def smoke(uri, sample):
        assert list(sample.columns) == ["DepHour", "IsWeekend"]
        smoke_uris.append(uri)

    monkeypatch.setattr(registry, "_smoke", smoke)
    return FakeRegistry(data), args, smoke_uris


def test_promote_reads_alias_and_keeps_previous_champion(release):
    client, args, smoke = release
    registry._release(client, args)
    first = loads(args.output.read_text(encoding="utf-8"))
    assert first["model_version"] == "1"
    assert first["previous_champion_version"] is None

    client.aliases["candidate"] = "2"
    args.reviewed_version = "2"
    registry._release(client, args)
    second = loads(args.output.read_text(encoding="utf-8"))
    assert second["model_version"] == "2"
    assert second["previous_champion_version"] == "1"
    assert second["decision"] == {"status": "approved", "approved_by": "reviewer"}
    assert client.alias_updates == ["1", "2"]
    assert client.versions["2"].tags["release_status"] == "approved"
    assert smoke == [
        f"models:/{NAME}/1",
        f"models:/{NAME}@champion",
        f"models:/{NAME}/2",
        f"models:/{NAME}@champion",
    ]


def test_promote_requires_passed_validation_tag(release):
    client, args, _ = release
    client.versions["1"].tags["validation_status"] = "failed"
    with pytest.raises(registry.ReleaseError, match="validation_status=passed"):
        registry._release(client, args)
    assert not client.alias_updates
    assert not args.output.exists()


def test_promote_rechecks_candidate_after_smoke(release):
    client, args, smoke = release
    client.candidate_reads = ["1", "2"]
    with pytest.raises(registry.ReleaseError, match="Candidate изменился"):
        registry._release(client, args)
    assert smoke == [f"models:/{NAME}/1"]
    assert not client.alias_updates


def test_promote_rejects_mismatched_data_hash(release):
    client, args, _ = release
    args.data.write_text("DepHour,IsWeekend\n9,1\n", encoding="utf-8")
    with pytest.raises(registry.ReleaseError, match="SHA-256"):
        registry._release(client, args)
    assert not client.alias_updates


def test_rollback_restores_target_and_keeps_revoked_version(release):
    client, args, smoke = release
    client.aliases["champion"] = "2"
    client.versions["2"].tags["release_status"] = "approved"
    args.command = "rollback"
    args.target_version = "1"
    args.reason = "controlled drill"

    registry._release(client, args)
    manifest = loads(args.output.read_text(encoding="utf-8"))
    assert manifest["previous_champion_version"] == "2"
    assert manifest["model_version"] == "1"
    assert manifest["decision"] == {
        "status": "rolled_back",
        "approved_by": "reviewer",
        "reason": "controlled drill",
    }
    assert client.aliases["champion"] == "1"
    assert client.versions["1"].tags["release_status"] == "approved"
    assert client.versions["2"].tags["release_status"] == "rolled_back"
    assert smoke == [f"models:/{NAME}/1", f"models:/{NAME}@champion"]


def test_rollback_rejects_missing_version(release):
    pytest.importorskip("mlflow")
    client, args, _ = release
    client.aliases["champion"] = "2"
    args.command = "rollback"
    args.target_version = "3"
    args.reason = "controlled drill"
    with pytest.raises(registry.ReleaseError, match="Версия 3.*не найдена"):
        registry._release(client, args)
    assert client.aliases["champion"] == "2"
    assert not args.output.exists()


def test_failed_smoke_by_alias_restores_previous_champion(release, monkeypatch):
    client, args, _ = release
    client.aliases["champion"] = "2"

    def smoke(uri, sample):
        if uri.endswith("@champion"):
            raise registry.ReleaseError("Проба по alias не прошла.")

    monkeypatch.setattr(registry, "_smoke", smoke)
    with pytest.raises(registry.ReleaseError, match="Проба"):
        registry._release(client, args)
    assert client.aliases["champion"] == "2"
    assert not args.output.exists()


def test_smoke_requires_signature_and_finite_probabilities(monkeypatch):
    pyfunc = pytest.importorskip("mlflow.pyfunc")
    sample = pd.DataFrame({"DepHour": [8], "IsWeekend": [0]})
    model = SimpleNamespace(
        metadata=SimpleNamespace(signature=SimpleNamespace(inputs=object(), outputs=object())),
        predict=lambda frame: [[0.2, float("nan")]],
    )
    monkeypatch.setattr(pyfunc, "load_model", lambda uri: model)
    with pytest.raises(registry.ReleaseError, match="вероятности"):
        registry._smoke(f"models:/{NAME}/1", sample)
    model.metadata.signature = None
    with pytest.raises(registry.ReleaseError, match="signature"):
        registry._smoke(f"models:/{NAME}/1", sample)
