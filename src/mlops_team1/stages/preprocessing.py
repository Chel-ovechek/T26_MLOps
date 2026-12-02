from __future__ import annotations

from pathlib import Path
from shutil import copyfile

from mlops_team1.stages.reports import write_report
from mlops_team1.validate_data import read_table, sha256_of


def preprocess_stage(data_path: Path, run_dir: Path) -> dict:
    run_dir.mkdir(parents=True, exist_ok=True)
    prepared_path = run_dir / "prepared.csv"
    copyfile(data_path, prepared_path)
    _, rows = read_table(prepared_path)
    report = {
        "data_path": prepared_path.as_posix(),
        "rows": len(rows),
        "sha256": sha256_of(prepared_path),
    }
    write_report(run_dir / "02-preprocessing.json", report)
    return report
