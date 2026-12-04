from __future__ import annotations

import os
import tempfile
from pathlib import Path
from shutil import copyfileobj

from mlops_team1.stages.reports import write_report
from mlops_team1.validate_data import read_table, sha256_of

RETRY_MARKER_NAME = ".retry-once"


class TransientPreprocessingError(OSError):
    """Simulated or transient I/O failure during preprocessing."""


def preprocess_stage(
    data_path: Path,
    run_dir: Path,
    *,
    simulate_transient_failure: bool = False,
) -> dict:
    run_dir.mkdir(parents=True, exist_ok=True)

    if simulate_transient_failure:
        marker_path = run_dir / RETRY_MARKER_NAME
        if not marker_path.exists():
            marker_path.write_text("simulated transient failure\n", encoding="utf-8")
            raise TransientPreprocessingError(
                f"Simulated transient preprocessing failure; marker created at {marker_path}"
            )

    prepared_path = run_dir / "prepared.csv"
    fd, tmp_name = tempfile.mkstemp(dir=run_dir, prefix=".prepared-", suffix=".tmp")
    os.close(fd)
    tmp_path = Path(tmp_name)

    try:
        with data_path.open("rb") as src, tmp_path.open("wb") as dst:
            copyfileobj(src, dst)
            dst.flush()
            os.fsync(dst.fileno())
        os.replace(tmp_path, prepared_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise

    _, rows = read_table(prepared_path)
    report = {
        "data_path": prepared_path.as_posix(),
        "rows": len(rows),
        "sha256": sha256_of(prepared_path),
    }
    write_report(run_dir / "02-preprocessing.json", report)
    return report
