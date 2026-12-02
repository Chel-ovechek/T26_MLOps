import sys

import pytest


@pytest.mark.parametrize("minimum", ["nan", "inf", "-inf"])
def test_cli_rejects_nonfinite_minimum_before_starting_flow(tmp_path, minimum, monkeypatch, capsys):
    pytest.importorskip("prefect")
    from mlops_team1.orchestration import main

    run_dir = tmp_path / "run"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "orchestration",
            "--data",
            "unused.csv",
            "--contract",
            "unused.json",
            "--run-dir",
            str(run_dir),
            "--model",
            str(run_dir / "model.joblib"),
            f"--minimum-roc-auc={minimum}",
        ],
    )

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code == 2
    assert "--minimum-roc-auc must be finite" in capsys.readouterr().err
    assert not run_dir.exists()


def test_flow_preserves_artifacts_when_run_directory_already_exists(tmp_path):
    pytest.importorskip("prefect")
    from mlops_team1.orchestration import flight_delay_training

    run_dir = tmp_path / "previous-run"
    run_dir.mkdir()
    previous = {"run-summary.json": b"previous report", "model.joblib": b"previous model"}
    for name, content in previous.items():
        (run_dir / name).write_bytes(content)

    with pytest.raises(FileExistsError, match="Choose a new --run-dir"):
        flight_delay_training.fn(
            data=tmp_path / "input.csv",
            contract=tmp_path / "contract.json",
            run_dir=run_dir,
            model=run_dir / "model.joblib",
        )

    assert {path.name: path.read_bytes() for path in run_dir.iterdir()} == previous
