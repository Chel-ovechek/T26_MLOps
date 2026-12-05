from __future__ import annotations

from pathlib import Path

from mlops_team1.stages.reports import write_report
from mlops_team1.validate_data import ContractError, validate_dataset


def validate_stage(data_path: Path, contract_path: Path, run_dir: Path) -> dict:
    report = validate_dataset(data_path, contract_path)
    report_path = run_dir / "01-validation.json"
    write_report(report_path, report)
    if not report["passed"]:
        failed = "; ".join(
            f"{check['name']}: {check['details']}"
            for check in report["checks"]
            if not check["passed"]
        )
        raise ContractError(f"Data contract failed ({failed}). See {report_path}")
    return report
