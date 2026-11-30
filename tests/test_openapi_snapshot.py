import json
from pathlib import Path

from mlops_team1.api import create_app


def test_saved_openapi_matches_application(tmp_path):
    snapshot = Path(__file__).resolve().parents[1] / "reports" / "openapi" / "lr7-openapi.json"
    saved = json.loads(snapshot.read_text(encoding="utf-8"))
    generated = create_app(tmp_path / "no-model.joblib").openapi()

    assert saved == generated, (
        "Схема изменилась. Проверьте контракт и обновите снимок командой "
        "python scripts/export_openapi.py --output reports/openapi/lr7-openapi.json"
    )
