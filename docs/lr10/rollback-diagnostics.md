# Проверка отказа rollback при отсутствии целевой версии

Цель — убедиться, что ошибочный положительный номер версии вызывает отказ до изменения действующего `@champion`. Использовать отдельный локальный сервер MLflow с SQLite, уже выпущенным champion и подготовленным CSV именно этой версии. [Задача #148](https://github.com/GundosCore/T26_MLOps/issues/148)

## Зафиксировать исходное состояние

Из корня клона в Bash активировать окружение проекта. Указать адрес личного сервера, путь к подготовленным данным и логин фактического проверяющего. В новом каталоге сохранить снимок версии и выбрать отсутствующую цель по всем страницам выдачи:

```bash
export MLFLOW_TRACKING_URI=http://127.0.0.1:5000
export MODEL_NAME=team-1-flight-delay-classifier
: "${PREPARED_CSV:?Укажите prepared.csv текущего champion}" "${APPROVER:?Укажите логин проверяющего}"
export PREPARED_CSV
mkdir -p reports/releases
DRILL=$(mktemp -d reports/releases/missing-target-XXXXXX)
cat > "$DRILL/snapshot.py" <<'PY'
import hashlib
import json
import os
from pathlib import Path
from mlflow import MlflowClient

client = MlflowClient(tracking_uri=os.environ["MLFLOW_TRACKING_URI"])
name = os.environ["MODEL_NAME"]
champion = client.get_model_version_by_alias(name, "champion")
versions = []
token = None
while True:
    page = client.search_model_versions(f"name = '{name}'", page_token=token)
    versions.extend(int(v.version) for v in page)
    token = page.token
    if not token:
        break
print(json.dumps(dict(model_name=name, version=champion.version, mlflow_run_id=champion.run_id,
                      source_commit=champion.tags["source_commit"],
                      prefect_run_id=champion.tags["prefect_run_id"],
                      data_sha256=champion.tags["data_sha256"], missing=max(versions) + 1)))
assert hashlib.sha256(Path(os.environ["PREPARED_CSV"]).read_bytes()).hexdigest() == champion.tags["data_sha256"]
PY
python "$DRILL/snapshot.py" > "$DRILL/before.json" || exit 1
TARGET_MISSING=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["missing"])' "$DRILL/before.json")
```

## Выполнить один откат и перечитать alias

```bash
code=0
python -m mlops_team1.registry rollback --tracking-uri "$MLFLOW_TRACKING_URI" \
  --model-name "$MODEL_NAME" --target-version "$TARGET_MISSING" --data "$PREPARED_CSV" \
  --reason missing-target-drill --approved-by "$APPROVER" --output "$DRILL/failure.json" \
  > "$DRILL/rollback.log" 2>&1 || code=$?
printf '%s\n' "$code" > "$DRILL/exit-code.txt"
python "$DRILL/snapshot.py" > "$DRILL/after.json" || exit 1
cat "$DRILL/exit-code.txt" "$DRILL/rollback.log"
python - "$DRILL" <<'PY'
import json, sys
from pathlib import Path
folder = Path(sys.argv[1])
before, after = [json.loads((folder / f"{side}.json").read_text()) for side in ("before", "after")]
for key in ("model_name", "version", "mlflow_run_id"):
    print(key, before[key], after[key])
    assert before[key] == after[key], key
assert int((folder / "exit-code.txt").read_text()) != 0
PY
```

Для зачёта в журнале или failure JSON должна быть причина, указывающая на отсутствие запрошенной версии. Ошибка доступа к серверу, чтения CSV или загрузки bundle не подтверждает этот сценарий. Если версия или run ID у alias изменились, сохранить оба снимка и сообщить тимлиду до следующей попытки.

## Состояние прогона

Личный [PR #151](https://github.com/GundosCore/T26_MLOps/pull/151). Подготовка данных выполнена на `e476a964969d59f57d4335d0c13e94aafc075d0d`, Prefect run `362bfc87-98eb-48ce-9e5f-3918571bf223`. Файл `reports/prefect/lr10-148-a/prepared.csv` имеет SHA-256 `586bf386a156998c11ff98ce85910e9c9d6f2115a2e544456585b029bd57bb93`, test ROC AUC 1.0.

В базовом коммите ЛР10 `e476a96` опубликован контракт Registry. Эксперимент с alias ожидает CLI rollback и первого выпуска в личной SQLite. Код выхода и результат отката заполняются по реальному запуску.
